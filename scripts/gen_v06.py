"""v0.6: 教师工作台 + 班主任工作台 + 消息中心增强 + 家长作业查看"""
import os

# ====== 工作台 + 消息中心 + 作业家长端 ======
code = '''"""v0.6 教师/班主任工作台 + 消息中心 + 家长作业"""
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from datetime import date, datetime, timezone, timedelta
from ..database import get_db
from ..models import (
    User, Class, Student, Teacher, TeacherClass, AttendanceRecord, LeaveRequest,
    Notice, NoticeReceipt, RiskAlert, WorkOrder, GrowthEvent, Homework,
    HomeworkSubmission, Schedule, Course, MaintenanceOrder, Message,
    MessageRecipient, Todo, StudentGuardian, School
)
from ..permissions import require_login, require_roles, verify_student_access, log_audit

router = APIRouter(prefix="/api", tags=["v0.6 工作台与消息中心"])


def _get_teacher(db, uid):
    return db.query(Teacher).filter(Teacher.user_id == uid).first()


def _get_head_teacher_class_ids(db, tid):
    return [r[0] for r in db.query(Class.id).filter(Class.head_teacher_id == tid).all()]


def _get_teacher_class_ids(db, uid):
    t = _get_teacher(db, uid)
    if not t: return [], t
    head_ids = _get_head_teacher_class_ids(db, t.id)
    subject_ids = [r[0] for r in db.query(TeacherClass.class_id).filter(TeacherClass.teacher_id == t.id).all()]
    return list(set(head_ids + subject_ids)), t


# =================================================================
# 1. 教师工作台
# =================================================================
@router.get("/teacher-workbench")
def teacher_workbench(db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher"))):
    today = date.today()
    now = datetime.now()
    class_ids, teacher = _get_teacher_class_ids(db, current_user.id)
    student_ids = []
    if class_ids:
        student_ids = [r[0] for r in db.query(Student.id).filter(Student.class_id.in_(class_ids), Student.is_deleted==False).all()]

    # 今日课程
    today_schedules = []
    if class_ids and teacher:
        today_schedules = db.query(Schedule).join(Course).filter(
            Schedule.class_id.in_(class_ids), Schedule.teacher_id == teacher.id,
            Schedule.day_of_week == today.isoweekday()
        ).all()

    # 待处理请假（本班）
    pending_leaves = db.query(LeaveRequest).filter(
        LeaveRequest.student_id.in_(student_ids), LeaveRequest.status == "pending"
    ).count() if student_ids else 0

    # 待确认通知
    unread_notices = db.query(NoticeReceipt).filter(
        NoticeReceipt.user_id == current_user.id, NoticeReceipt.status == "unread"
    ).count()

    # 待处理风险
    open_risks = db.query(RiskAlert).filter(
        RiskAlert.status.in_(["open", "assigned"]),
        RiskAlert.assignee_id == current_user.id
    ).count()

    # 本班考勤概况
    absent_today = 0
    if student_ids:
        absent_today = db.query(AttendanceRecord).filter(
            AttendanceRecord.student_id.in_(student_ids),
            AttendanceRecord.date == today,
            AttendanceRecord.status.in_(["absent", "late"])
        ).count()

    # 待办
    pending_todos = db.query(Todo).filter(
        Todo.user_id == current_user.id, Todo.status == "pending"
    ).count()

    return {
        "today_courses": [{"course":c.course_id,"day":c.day_of_week,"period":c.period_number} for c in today_schedules],
        "pending_leaves": pending_leaves,
        "unread_notices": unread_notices,
        "open_risks": open_risks,
        "absent_today": absent_today,
        "pending_todos": pending_todos,
        "my_classes": len(class_ids),
        "my_students": len(student_ids),
    }


# =================================================================
# 2. 班主任工作台
# =================================================================
@router.get("/head-teacher-workbench")
def head_teacher_workbench(db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher"))):
    today = date.today()
    teacher = _get_teacher(db, current_user.id)
    if not teacher: return {"error": "教师档案不存在"}
    class_ids = _get_head_teacher_class_ids(db, teacher.id)
    student_ids = []
    if class_ids:
        student_ids = [r[0] for r in db.query(Student.id).filter(Student.class_id.in_(class_ids), Student.is_deleted==False).all()]

    # 今日考勤
    attendance_today = []
    if student_ids:
        attendance_today = db.query(AttendanceRecord).filter(
            AttendanceRecord.student_id.in_(student_ids), AttendanceRecord.date == today
        ).all()

    # 异常缺勤
    absent_students = []
    if student_ids:
        absent_ids = [r.student_id for r in db.query(AttendanceRecord).filter(
            AttendanceRecord.student_id.in_(student_ids), AttendanceRecord.date == today,
            AttendanceRecord.status.in_(["absent", "late"])
        ).all()]
        absent_students = db.query(Student).filter(Student.id.in_(absent_ids)).all() if absent_ids else []

    # 待审批请假
    pending_leaves = db.query(LeaveRequest).filter(
        LeaveRequest.student_id.in_(student_ids), LeaveRequest.status == "pending"
    ).all() if student_ids else []

    # 未确认通知家长
    unconfirmed_parents = 0
    if class_ids:
        notices = db.query(Notice).filter(Notice.target_type == "school").all()
        for n in notices:
            unconfirmed_parents += db.query(NoticeReceipt).filter(
                NoticeReceipt.notice_id == n.id, NoticeReceipt.status == "unread"
            ).count()

    # 风险工单
    open_risks = db.query(RiskAlert).filter(
        RiskAlert.status.in_(["open", "assigned"]), RiskAlert.student_id.in_(student_ids)
    ).count() if student_ids else 0

    return {
        "class_ids": class_ids,
        "student_count": len(student_ids),
        "attendance_recorded": len(attendance_today),
        "absent_students": [{"id":s.id,"name":s.name} for s in absent_students],
        "pending_leaves": [{"id":l.id,"student_id":l.student_id,"reason":l.reason} for l in pending_leaves],
        "unconfirmed_parents": unconfirmed_parents,
        "open_risks": open_risks,
    }


# =================================================================
# 3. 家长查看孩子作业
# =================================================================
@router.get("/guardian/children/{student_id}/homework")
def child_homework(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    from ..permissions import verify_student_access
    student = db.get(Student, student_id)
    if not student: raise Exception("学生不存在")
    verify_student_access(current_user, student, db)
    hws = db.query(Homework).filter(Homework.class_id == student.class_id).order_by(Homework.created_at.desc()).limit(20).all()
    result = []
    for hw in hws:
        sub = db.query(HomeworkSubmission).filter(
            HomeworkSubmission.homework_id == hw.id, HomeworkSubmission.student_id == student_id
        ).first()
        result.append({
            "id": hw.id, "title": hw.title, "course_id": hw.course_id,
            "deadline": str(hw.deadline or ""), "status": sub.status if sub else "pending",
        })
    return result


# =================================================================
# 4. 消息中心增强 - 系统自动生成待办/提醒
# =================================================================
@router.post("/notifications/generate")
def generate_notifications(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin"))):
    today = date.today()
    generated = {"leaves": 0, "notices": 0, "risks": 0, "maintenance": 0, "total": 0}

    # 待审批请假提醒 -> 给班主任创建待办
    pending_leaves = db.query(LeaveRequest).join(Student).filter(
        LeaveRequest.status == "pending"
    ).all()
    seen_teachers = set()
    for lv in pending_leaves:
        student = db.get(Student, lv.student_id)
        if student and student.class_id:
            cls = db.get(Class, student.class_id)
            if cls and cls.head_teacher_id:
                teacher = db.get(Teacher, cls.head_teacher_id)
                if teacher and teacher.user_id not in seen_teachers:
                    seen_teachers.add(teacher.user_id)
                    todo = Todo(
                        school_id=student.school_id, user_id=teacher.user_id,
                        title=f"有 {pending_leaves.count(lv)} 条请假待审批",
                        description="学生请假申请待处理",
                        related_type="leave", status="pending"
                    )
                    db.add(todo); generated["leaves"] += 1

    # 风险工单超时提醒
    overdue_risks = db.query(RiskAlert).filter(
        RiskAlert.status.in_(["open", "assigned", "processing"]),
        RiskAlert.created_at < datetime.now(timezone.utc) - timedelta(days=3)
    ).all()
    for risk in overdue_risks:
        if risk.assignee_id:
            existing = db.query(Todo).filter(
                Todo.user_id == risk.assignee_id, Todo.related_type == "risk",
                Todo.related_id == risk.id, Todo.status == "pending"
            ).first()
            if not existing:
                db.add(Todo(
                    school_id=risk.school_id, user_id=risk.assignee_id,
                    title=f"风险工单超时: {risk.title[:30]}",
                    description="已超过3天未处理", related_type="risk",
                    related_id=risk.id, status="pending"
                ))
                generated["risks"] += 1

    # 未确认通知提醒 -> 给未确认用户创建待办
    unread = db.query(NoticeReceipt).filter(NoticeReceipt.status == "unread").all()
    for r in unread:
        existing = db.query(Todo).filter(
            Todo.user_id == r.user_id, Todo.related_type == "notice",
            Todo.related_id == r.notice_id, Todo.status == "pending"
        ).first()
        if not existing:
            notice = db.get(Notice, r.notice_id)
            if notice:
                db.add(Todo(
                    school_id=notice.school_id, user_id=r.user_id,
                    title=f"请确认通知: {notice.title[:30]}",
                    description="通知未确认", related_type="notice",
                    related_id=notice.id, status="pending"
                ))
                generated["notices"] += 1

    # 报修处理提醒 -> 给管理员
    pending_maint = db.query(MaintenanceOrder).filter(MaintenanceOrder.status == "pending").count()
    if pending_maint:
        admins = db.query(User).filter(User.role == "school_admin", User.is_active == True).all()
        for adm in admins:
            db.add(Todo(
                school_id=adm.school_id or 1, user_id=adm.id,
                title=f"有 {pending_maint} 条报修待处理",
                description="报修工单待分配处理人",
                related_type="maintenance", status="pending"
            ))
            generated["maintenance"] += 1

    generated["total"] = sum(generated.values())
    db.commit()
    return generated


# =================================================================
# 5. 值班签到增强 + 课间巡查
# =================================================================
@router.post("/duty/checkin-v2")
def duty_checkin_v2(request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher","school_admin"))):
    from datetime import date as ddate
    from ..models import DutyRecord, Teacher
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: raise Exception("教师档案不存在")
    today = ddate.today()
    existing = db.query(DutyRecord).filter(DutyRecord.teacher_id == teacher.id, DutyRecord.duty_date == today).first()
    if existing:
        existing.status = "checkin"
        existing.start_time = datetime.now().strftime("%H:%M")
    else:
        dr = DutyRecord(school_id=teacher.school_id, teacher_id=teacher.id, duty_type="daily", duty_date=today, status="checkin", start_time=datetime.now().strftime("%H:%M"))
        db.add(dr)
    db.commit()
    log_audit(db, current_user.id, "CHECKIN", "duty", teacher.id, detail=f"值班签到: {teacher.name}", request=request)
    return {"ok": True, "teacher": teacher.name}

# 报修评价
from pydantic import BaseModel
class MaintRating(BaseModel): rating: int; comment: str | None = None

@router.post("/maintenance/{order_id}/rate")
def rate_maintenance(order_id: int, data: MaintRating, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    o = db.get(MaintenanceOrder, order_id)
    if not o: raise Exception("工单不存在")
    if o.reporter_id != current_user.id and current_user.role not in ("system_admin", "school_admin"):
        raise Exception("无权评价")
    if data.rating < 1 or data.rating > 5: raise Exception("评分1-5")
    o.rating = data.rating; o.rating_comment = data.comment
    log_audit(db, current_user.id, "RATE", "maintenance", order_id, detail=f"评价报修: {data.rating}星", request=request)
    db.commit(); return {"ok": True, "rating": data.rating}
'''

with open("app/routers/workbench.py", 'w', encoding='utf-8') as f:
    f.write(code.lstrip('\n'))
print("Created workbench.py")
