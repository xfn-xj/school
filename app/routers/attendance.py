"""
考勤管理 — 完整业务逻辑

核心流程：
  1. 班主任批量提交本班晨检 → 自动识别已审批请假 → 自动标记 leave
  2. 缺勤且无请假 → 自动生成工单(work_order)分配给班主任
  3. 按日期/班级/学生查询考勤
  4. 查询缺勤未请假名单（超期提醒用）
"""

from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from ..database import get_db
from ..models import (
    AttendanceRecord, Student, Class, User, Teacher,
    LeaveRequest, WorkOrder,
)
from ..schemas import (
    AttendanceCreate, AttendanceRecordResponse,
    AttendanceBatchCreate, AttendanceBatchItem,
)
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_student_access, filter_students_by_user,
    verify_school_access, log_audit,
)

router = APIRouter(prefix="/api/attendance", tags=["考勤管理"])

VALID_STATUSES = {"present", "late", "absent", "leave", "sick"}


def _has_approved_leave(db: Session, student_id: int, target_date: date) -> bool:
    """检查学生指定日期是否有已审批请假"""
    leave = db.query(LeaveRequest).filter(
        LeaveRequest.student_id == student_id,
        LeaveRequest.status == "approved",
        LeaveRequest.start_time <= datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59),
        LeaveRequest.end_time >= datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0),
    ).first()
    return leave is not None


def _create_work_order_for_absence(
    db: Session, student: Student, cls: Class | None,
    att_date: date, period: str, created_by: int,
):
    """缺勤无请假时自动生成工单"""
    wo = WorkOrder(
        school_id=student.school_id,
        type="attendance_followup",
        title=f"缺勤跟进: {student.name}",
        description=(
            f"学生 {student.name}({student.student_no}) "
            f"于 {att_date} ({period}) 无故缺勤。"
            f"请班主任及时联系家长确认原因。"
        ),
        status="open",
        priority="medium",
        owner_id=cls.head_teacher_id if cls else None,
    )
    db.add(wo)
    db.flush()
    return wo


# =================================================================
# 单条考勤录入
# =================================================================

@router.post("", response_model=AttendanceRecordResponse,
             status_code=status.HTTP_201_CREATED)
def create_attendance(
    data: AttendanceCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    if data.status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"无效考勤状态: {data.status}")

    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    # 检查是否有已审批请假 → 自动标记为 leave
    if _has_approved_leave(db, data.student_id, data.date):
        data.status = "leave"

    existing = db.query(AttendanceRecord).filter(
        AttendanceRecord.student_id == data.student_id,
        AttendanceRecord.date == data.date,
        AttendanceRecord.period == data.period,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="该时段已存在考勤记录")

    record = AttendanceRecord(
        **data.model_dump(),
        created_by=current_user.id,
    )
    db.add(record)
    db.flush()

    # 缺勤且无请假 → 生成工单
    if data.status == "absent" and not _has_approved_leave(db, data.student_id, data.date):
        class_ = db.get(Class, student.class_id) if student.class_id else None
        wo = _create_work_order_for_absence(db, student, class_, data.date, data.period, current_user.id)
        log_audit(db, current_user.id, "CREATE", "work_order", wo.id,
                  detail=f"缺勤工单: {student.name}", request=request)

    log_audit(db, current_user.id, "CREATE", "attendance", record.id,
              detail=f"考勤: student={data.student_id}, date={data.date}, status={data.status}",
              request=request)
    db.commit()
    db.refresh(record)
    return record


# =================================================================
# 批量晨检（班主任用）
# =================================================================

@router.post("/batch", status_code=status.HTTP_201_CREATED)
def batch_attendance(
    data: AttendanceBatchCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    class_ = db.get(Class, data.class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="班级不存在")

    if current_user.role != "system_admin":
        verify_school_access(current_user, class_.school_id)
        # 班主任只能提交本班
        if current_user.role == "teacher":
            teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
            if not teacher or class_.head_teacher_id != teacher.id:
                raise PermissionDenied("仅班主任可提交本班晨检")

    results = {"created": 0, "skipped": 0, "work_orders": 0, "details": []}

    for item in data.records:
        if item.status not in VALID_STATUSES:
            results["details"].append({
                "student_id": item.student_id,
                "error": f"无效状态: {item.status}",
            })
            continue

        student = db.get(Student, item.student_id)
        if not student or student.class_id != data.class_id:
            results["details"].append({
                "student_id": item.student_id,
                "error": "学生不存在或不属于本班",
            })
            continue

        # 已审批请假 → 自动 leave
        final_status = item.status
        if _has_approved_leave(db, item.student_id, data.date):
            final_status = "leave"

        # 查重
        existing = db.query(AttendanceRecord).filter(
            AttendanceRecord.student_id == item.student_id,
            AttendanceRecord.date == data.date,
            AttendanceRecord.period == data.period,
        ).first()
        if existing:
            results["skipped"] += 1
            results["details"].append({
                "student_id": item.student_id,
                "status": "skipped",
                "reason": "已存在记录",
            })
            continue

        record = AttendanceRecord(
            student_id=item.student_id,
            class_id=data.class_id,
            date=data.date,
            period=data.period,
            status=final_status,
            remark=item.remark,
            created_by=current_user.id,
        )
        db.add(record)
        db.flush()
        results["created"] += 1

        # 缺勤无请假 → 工单
        if final_status == "absent" and not _has_approved_leave(db, item.student_id, data.date):
            wo = _create_work_order_for_absence(
                db, student, class_, data.date, data.period, current_user.id,
            )
            results["work_orders"] += 1
            log_audit(db, current_user.id, "CREATE", "work_order", wo.id,
                      detail=f"缺勤工单(批量): {student.name}", request=request)

    log_audit(db, current_user.id, "CREATE", "attendance_batch", None,
              detail=f"批量晨检: class={data.class_id}, date={data.date}, "
                     f"created={results['created']}",
              request=request)
    db.commit()
    return results


# =================================================================
# 今日考勤
# =================================================================

@router.get("/today", response_model=list[AttendanceRecordResponse])
def today_attendance(
    class_id: int | None = Query(None),
    period: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(AttendanceRecord).filter(
        AttendanceRecord.date == date.today()
    )
    student_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
    query = query.filter(AttendanceRecord.student_id.in_(db.query(student_ids.c.id)))
    if class_id:
        query = query.filter(AttendanceRecord.class_id == class_id)
    if period:
        query = query.filter(AttendanceRecord.period == period)
    return query.all()


# =================================================================
# 考勤记录查询
# =================================================================

@router.get("/records", response_model=list[AttendanceRecordResponse])
def query_attendance(
    class_id: int | None = Query(None),
    student_id: int | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    status: str | None = Query(None),
    period: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(AttendanceRecord)
    student_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
    query = query.filter(AttendanceRecord.student_id.in_(db.query(student_ids.c.id)))
    if class_id:
        query = query.filter(AttendanceRecord.class_id == class_id)
    if student_id:
        query = query.filter(AttendanceRecord.student_id == student_id)
    if start_date:
        query = query.filter(AttendanceRecord.date >= start_date)
    if end_date:
        query = query.filter(AttendanceRecord.date <= end_date)
    if status:
        query = query.filter(AttendanceRecord.status == status)
    if period:
        query = query.filter(AttendanceRecord.period == period)
    return query.order_by(AttendanceRecord.date.desc()).all()


# =================================================================
# 缺勤未请假名单（供班主任/管理员跟进）
# =================================================================

@router.get("/absent-without-leave")
def absent_without_leave(
    class_id: int | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    q = db.query(AttendanceRecord).filter(
        AttendanceRecord.status == "absent",
    )
    # 数据隔离
    student_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
    q = q.filter(AttendanceRecord.student_id.in_(db.query(student_ids.c.id)))
    if class_id:
        q = q.filter(AttendanceRecord.class_id == class_id)
    if start_date:
        q = q.filter(AttendanceRecord.date >= start_date)
    if end_date:
        q = q.filter(AttendanceRecord.date <= end_date)

    records = q.order_by(AttendanceRecord.date.desc()).all()
    result = []
    for r in records:
        has_leave = _has_approved_leave(db, r.student_id, r.date)
        if not has_leave:
            student = db.get(Student, r.student_id)
            result.append({
                "record_id": r.id,
                "student_id": r.student_id,
                "student_name": student.name if student else None,
                "date": r.date,
                "period": r.period,
            })
    return result


# =================================================================
# 考勤统计概览
# =================================================================

@router.get("/summary")
def attendance_summary(
    class_id: int | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    q = db.query(AttendanceRecord)
    student_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
    q = q.filter(AttendanceRecord.student_id.in_(db.query(student_ids.c.id)))
    if class_id:
        q = q.filter(AttendanceRecord.class_id == class_id)
    if start_date:
        q = q.filter(AttendanceRecord.date >= start_date)
    if end_date:
        q = q.filter(AttendanceRecord.date <= end_date)

    records = q.all()
    total = len(records)
    counts = {"present": 0, "late": 0, "absent": 0, "leave": 0, "sick": 0}
    for r in records:
        if r.status in counts:
            counts[r.status] += 1
    return {
        "total_records": total,
        "summary": counts,
        "attendance_rate": round(counts.get("present", 0) / total * 100, 1) if total else 0,
    }
