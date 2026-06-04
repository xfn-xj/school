"""生成 v0.2 路由文件"""
import os

routers = {
    "courses.py": '''"""课程、课表、调课管理"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Course, Schedule, ScheduleChange, School, Class, Teacher
from ..schemas import CourseCreate, CourseResponse, ScheduleCreate, ScheduleResponse, ScheduleChangeCreate
from ..permissions import require_login, require_roles, PermissionDenied, verify_school_access, log_audit

router = APIRouter(prefix="/api", tags=["课程与课表"])

@router.post("/courses", response_model=CourseResponse, status_code=201)
def create_course(data: CourseCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    verify_school_access(current_user, data.school_id)
    c = Course(**data.model_dump()); db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "course", c.id, detail=f"创建课程: {c.name}", request=request)
    db.commit(); db.refresh(c); return c

@router.get("/courses", response_model=list[CourseResponse])
def list_courses(school_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Course)
    if current_user.role != "system_admin": q = q.filter(Course.school_id == current_user.school_id)
    elif school_id: q = q.filter(Course.school_id == school_id)
    return q.all()

@router.post("/schedules", response_model=ScheduleResponse, status_code=201)
def create_schedule(data: ScheduleCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    verify_school_access(current_user, data.school_id)
    s = Schedule(**data.model_dump()); db.add(s); db.flush()
    log_audit(db, current_user.id, "CREATE", "schedule", s.id, detail=f"排课: class={s.class_id} course={s.course_id}", request=request)
    db.commit(); db.refresh(s); return s

@router.get("/schedules", response_model=list[ScheduleResponse])
def list_schedules(class_id: int | None = Query(None), teacher_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Schedule)
    if current_user.role != "system_admin": q = q.filter(Schedule.school_id == current_user.school_id)
    if class_id: q = q.filter(Schedule.class_id == class_id)
    if teacher_id: q = q.filter(Schedule.teacher_id == teacher_id)
    return q.order_by(Schedule.day_of_week, Schedule.period_number).all()

@router.post("/schedule-changes", status_code=201)
def create_schedule_change(data: ScheduleChangeCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    sc = ScheduleChange(**data.model_dump()); db.add(sc); db.flush()
    log_audit(db, current_user.id, "CREATE", "schedule_change", sc.id, detail=f"调课: {data.reason[:50]}", request=request)
    db.commit(); db.refresh(sc); return sc

@router.get("/schedule-changes")
def list_schedule_changes(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(ScheduleChange)
    if current_user.role != "system_admin": q = q.filter(ScheduleChange.school_id == current_user.school_id)
    if status: q = q.filter(ScheduleChange.status == status)
    return q.order_by(ScheduleChange.created_at.desc()).all()
''',

    "homework.py": '''"""作业管理"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Homework, HomeworkSubmission, Student, Teacher, Class
from ..schemas import HomeworkCreate, HomeworkResponse, HomeworkSubmissionUpdate, HomeworkSubmissionGrade
from ..permissions import require_login, require_roles, verify_school_access, filter_students_by_user, log_audit

router = APIRouter(prefix="/api/homework", tags=["作业管理"])

@router.post("", response_model=HomeworkResponse, status_code=201)
def create_homework(data: HomeworkCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    verify_school_access(current_user, data.school_id)
    teacher_id = None
    if current_user.role == "teacher":
        t = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
        if t: teacher_id = t.id
    hw = Homework(**data.model_dump(), teacher_id=teacher_id or 0)
    db.add(hw); db.flush()
    log_audit(db, current_user.id, "CREATE", "homework", hw.id, detail=f"发布作业: {data.title}", request=request)
    db.commit(); db.refresh(hw); return hw

@router.get("", response_model=list[HomeworkResponse])
def list_homework(class_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Homework)
    if current_user.role != "system_admin": q = q.filter(Homework.school_id == current_user.school_id)
    if class_id: q = q.filter(Homework.class_id == class_id)
    return q.order_by(Homework.created_at.desc()).all()

@router.post("/{hw_id}/submit", status_code=201)
def submit_homework(hw_id: int, data: HomeworkSubmissionUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("student"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student: raise HTTPException(403)
    sub = HomeworkSubmission(homework_id=hw_id, student_id=student.id, status="submitted", content=data.content)
    db.add(sub); db.commit(); db.refresh(sub); return sub

@router.get("/{hw_id}/submissions")
def list_submissions(hw_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    return db.query(HomeworkSubmission).filter(HomeworkSubmission.homework_id == hw_id).all()

@router.get("/{hw_id}/stats")
def homework_stats(hw_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    total = db.query(Student).filter(Student.class_id == hw.class_id, Student.status == "active").count()
    submitted = db.query(HomeworkSubmission).filter(HomeworkSubmission.homework_id == hw_id).count()
    return {"total_students": total, "submitted": submitted, "unsubmitted": total - submitted, "homework_id": hw_id}
''',

    "dashboard.py": '''"""数据看板"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import date
from ..database import get_db
from ..models import User, Student, Class, AttendanceRecord, LeaveRequest, NoticeReceipt, RiskAlert, GrowthEvent, Homework, Teacher
from ..permissions import require_roles

router = APIRouter(prefix="/api/dashboard", tags=["数据看板"])

@router.get("/principal")
def principal_dashboard(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    sid = current_user.school_id
    def q(m):
        qb = db.query(m)
        if current_user.role != "system_admin" and hasattr(m, "school_id"):
            qb = qb.filter(m.school_id == sid)
        return qb
    return {
        "total_students": q(Student).count(),
        "total_classes": q(Class).count(),
        "today_absent": q(AttendanceRecord).filter(AttendanceRecord.date == date.today(), AttendanceRecord.status == "absent").count(),
        "pending_leaves": q(LeaveRequest).filter(LeaveRequest.status == "pending").count(),
        "open_risks": q(RiskAlert).filter(RiskAlert.status.in_(["open", "assigned", "processing"])).count(),
    }

@router.get("/head-teacher")
def head_teacher_dashboard(db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher"))):
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: return {}
    class_ids = [r[0] for r in db.query(Class.id).filter(Class.head_teacher_id == teacher.id).all()]
    student_ids = [r[0] for r in db.query(Student.id).filter(Student.class_id.in_(class_ids)).all()]
    return {
        "my_classes": len(class_ids), "my_students": len(student_ids),
        "today_absent": db.query(AttendanceRecord).filter(AttendanceRecord.date == date.today(), AttendanceRecord.student_id.in_(student_ids), AttendanceRecord.status == "absent").count(),
        "pending_leaves": db.query(LeaveRequest).filter(LeaveRequest.student_id.in_(student_ids), LeaveRequest.status == "pending").count(),
        "pending_homework": db.query(Homework).filter(Homework.class_id.in_(class_ids)).count(),
        "growth_events": db.query(GrowthEvent).filter(GrowthEvent.student_id.in_(student_ids)).count(),
    }

@router.get("/guardian")
def guardian_dashboard(db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    from ..models import StudentGuardian
    child_ids = [r[0] for r in db.query(StudentGuardian.student_id).filter(StudentGuardian.guardian_id == current_user.id).all()]
    return {
        "children": len(child_ids),
        "today_attendance": db.query(AttendanceRecord).filter(AttendanceRecord.date == date.today(), AttendanceRecord.student_id.in_(child_ids)).count(),
        "unread_notices": db.query(NoticeReceipt).filter(NoticeReceipt.user_id == current_user.id, NoticeReceipt.status == "unread").count(),
    }
''',

    "clubs.py": '''"""社团与课后服务管理"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Club, ClubRegistration, ClubAttendance, ClubFeedback
from ..schemas import ClubCreate, ClubResponse, ClubRegistrationCreate, ClubAttendanceCreate, ClubFeedbackCreate
from ..permissions import require_login, require_roles, verify_school_access, log_audit

router = APIRouter(prefix="/api/clubs", tags=["社团活动"])

@router.post("", response_model=ClubResponse, status_code=201)
def create_club(data: ClubCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    verify_school_access(current_user, data.school_id)
    c = Club(**data.model_dump()); db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "club", c.id, detail=f"创建社团: {c.name}", request=request)
    db.commit(); db.refresh(c); return c

@router.get("", response_model=list[ClubResponse])
def list_clubs(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Club)
    if current_user.role != "system_admin": q = q.filter(Club.school_id == current_user.school_id)
    return q.all()

@router.post("/register", status_code=201)
def register_club(data: ClubRegistrationCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    cr = ClubRegistration(**data.model_dump()); db.add(cr); db.flush()
    log_audit(db, current_user.id, "CREATE", "club_registration", cr.id, detail="社团报名", request=request)
    db.commit(); db.refresh(cr); return cr

@router.post("/attendance", status_code=201)
def club_attendance(data: ClubAttendanceCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    ca = ClubAttendance(**data.model_dump()); db.add(ca); db.flush()
    db.commit(); db.refresh(ca); return ca

@router.post("/feedback", status_code=201)
def club_feedback(data: ClubFeedbackCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian", "student"))):
    cf = ClubFeedback(**data.model_dump()); db.add(cf); db.flush()
    db.commit(); db.refresh(cf); return cf

@router.get("/{club_id}/members")
def club_members(club_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    return db.query(ClubRegistration).filter(ClubRegistration.club_id == club_id).all()
''',

    "privacy.py": '''"""隐私授权与敏感数据审批"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, PrivacyConsent, DataAccessApproval, DataExportApproval
from ..schemas import PrivacyConsentCreate, DataAccessApprovalCreate, DataExportApprovalCreate, DataAccessApprovalResponse
from ..permissions import require_login, require_roles, verify_school_access, log_audit

router = APIRouter(prefix="/api/privacy", tags=["隐私与审批"])

@router.post("/consents", status_code=201)
def create_consent(data: PrivacyConsentCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    c = PrivacyConsent(**data.model_dump(), school_id=current_user.school_id, consented_at=datetime.now(timezone.utc) if data.is_consented else None)
    db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "privacy_consent", c.id, detail=f"授权: {data.consent_type}={data.is_consented}", request=request)
    db.commit(); db.refresh(c); return c

@router.get("/consents")
def list_consents(student_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(PrivacyConsent)
    if current_user.role != "system_admin": q = q.filter(PrivacyConsent.school_id == current_user.school_id)
    if student_id: q = q.filter(PrivacyConsent.student_id == student_id)
    return q.all()

@router.post("/access-requests", status_code=201)
def request_access(data: DataAccessApprovalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    a = DataAccessApproval(**data.model_dump(), school_id=current_user.school_id, requester_id=current_user.id)
    db.add(a); db.flush()
    log_audit(db, current_user.id, "CREATE", "data_access_request", a.id, detail=f"申请访问: {data.resource_type}", request=request)
    db.commit(); db.refresh(a); return a

@router.post("/export-requests", status_code=201)
def request_export(data: DataExportApprovalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    e = DataExportApproval(**data.model_dump(), school_id=current_user.school_id, requester_id=current_user.id)
    db.add(e); db.flush()
    log_audit(db, current_user.id, "CREATE", "data_export_request", e.id, detail="申请导出数据", request=request)
    db.commit(); db.refresh(e); return e

@router.get("/access-requests")
def list_access_requests(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    q = db.query(DataAccessApproval)
    if current_user.role != "system_admin": q = q.filter(DataAccessApproval.school_id == current_user.school_id)
    if status: q = q.filter(DataAccessApproval.status == status)
    return q.order_by(DataAccessApproval.created_at.desc()).all()

@router.get("/export-requests")
def list_export_requests(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    q = db.query(DataExportApproval)
    if current_user.role != "system_admin": q = q.filter(DataExportApproval.school_id == current_user.school_id)
    if status: q = q.filter(DataExportApproval.status == status)
    return q.order_by(DataExportApproval.created_at.desc()).all()
''',
}

base = "app/routers"
for fname, code in routers.items():
    path = os.path.join(base, fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(code.lstrip('\n'))
    print(f"Created: {path}")
print("Done")
