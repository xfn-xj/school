"""数据看板"""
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
