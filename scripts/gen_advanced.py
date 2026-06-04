"""生成高级功能路由：行为德育、教师评教、健康上报、教学资源"""
import os

code = '''"""高级校园功能：行为德育、评教、健康上报、教学资源"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from datetime import date as ddate, datetime
from ..database import get_db
from ..models import (
    User, Student, Teacher, BehaviorRecord, TeacherEvaluation,
    HealthCheck, TeachingResource, Course, Class
)
from ..permissions import require_login, require_roles, verify_school_access, filter_students_by_user, log_audit

router = APIRouter(prefix="/api/school", tags=["高级校园功能"])


# ====== 1. 行为德育记录 ======
@router.post("/behaviors", status_code=201)
def create_behavior(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin","teacher"))):
    b = BehaviorRecord(**data, school_id=current_user.school_id or 1, created_by=current_user.id)
    db.add(b); db.flush()
    log_audit(db, current_user.id, "CREATE", "behavior", b.id, detail=f"行为记录: {data.get('title')}", request=request)
    db.commit(); return b

@router.get("/behaviors")
def list_behaviors(student_id: int | None = Query(None), record_type: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(BehaviorRecord)
    if current_user.role != "system_admin": q = q.filter(BehaviorRecord.school_id == current_user.school_id)
    if student_id: q = q.filter(BehaviorRecord.student_id == student_id)
    if record_type: q = q.filter(BehaviorRecord.record_type == record_type)
    return q.order_by(BehaviorRecord.created_at.desc()).all()

@router.get("/behaviors/stats")
def behavior_stats(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    records = db.query(BehaviorRecord).filter(BehaviorRecord.student_id == student_id).all()
    total_score = sum(r.score for r in records)
    rewards = sum(1 for r in records if r.record_type == "reward")
    punishments = sum(1 for r in records if r.record_type == "punishment")
    return {"student_id": student_id, "total_score": total_score, "rewards": rewards, "punishments": punishments}


# ====== 2. 教师评教 ======
@router.post("/evaluations", status_code=201)
def create_evaluation(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin","teacher","guardian","student"))):
    e = TeacherEvaluation(**data, school_id=current_user.school_id or 1, evaluator_id=current_user.id, evaluator_role=current_user.role)
    db.add(e); db.flush()
    log_audit(db, current_user.id, "CREATE", "evaluation", e.id, detail=f"评教: teacher={data.get('teacher_id')}", request=request)
    db.commit(); return e

@router.get("/evaluations")
def list_evaluations(teacher_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    q = db.query(TeacherEvaluation)
    if current_user.role != "system_admin": q = q.filter(TeacherEvaluation.school_id == current_user.school_id)
    if teacher_id: q = q.filter(TeacherEvaluation.teacher_id == teacher_id)
    return q.order_by(TeacherEvaluation.created_at.desc()).all()

@router.get("/evaluations/stats")
def evaluation_stats(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    from sqlalchemy import func
    q = db.query(TeacherEvaluation.teacher_id, func.avg(TeacherEvaluation.score_teaching), func.avg(TeacherEvaluation.score_attitude), func.avg(TeacherEvaluation.score_interaction), func.count(TeacherEvaluation.id))
    if current_user.role != "system_admin": q = q.filter(TeacherEvaluation.school_id == current_user.school_id)
    q = q.group_by(TeacherEvaluation.teacher_id).all()
    result = []
    for tid, st, sa, si, cnt in q:
        t = db.get(Teacher, tid)
        result.append({"teacher_id": tid, "teacher_name": t.name if t else "", "avg_teaching": round(st,1), "avg_attitude": round(sa,1), "avg_interaction": round(si,1), "count": cnt})
    return result


# ====== 3. 晨午检健康上报 ======
@router.post("/health-checks", status_code=201)
def create_health_check(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin","teacher"))):
    h = HealthCheck(**data, school_id=current_user.school_id or 1, created_by=current_user.id)
    db.add(h); db.flush()
    log_audit(db, current_user.id, "CREATE", "health_check", h.id, detail=f"健康上报: student={data.get('student_id')}", request=request)
    db.commit(); return h

@router.get("/health-checks")
def list_health_checks(student_id: int | None = Query(None), check_date: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(HealthCheck)
    if current_user.role != "system_admin": q = q.filter(HealthCheck.school_id == current_user.school_id)
    if student_id: q = q.filter(HealthCheck.student_id == student_id)
    if check_date: q = q.filter(HealthCheck.check_date == ddate.fromisoformat(check_date))
    return q.order_by(HealthCheck.check_date.desc()).all()

@router.get("/health-checks/today")
def today_health_checks(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin","teacher"))):
    today = ddate.today()
    abnormal = db.query(HealthCheck).filter(HealthCheck.check_date == today, HealthCheck.is_normal == False).count()
    total = db.query(HealthCheck).filter(HealthCheck.check_date == today).count()
    return {"date": str(today), "total": total, "abnormal": abnormal}


# ====== 4. 教学资源 ======
@router.post("/resources", status_code=201)
def create_resource(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin","teacher"))):
    r = TeachingResource(**data, school_id=current_user.school_id or 1, created_by=current_user.id)
    db.add(r); db.flush()
    log_audit(db, current_user.id, "CREATE", "resource", r.id, detail=f"上传资源: {data.get('title')}", request=request)
    db.commit(); return r

@router.get("/resources")
def list_resources(course_id: int | None = Query(None), resource_type: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(TeachingResource)
    if current_user.role != "system_admin": q = q.filter(TeachingResource.school_id == current_user.school_id)
    if course_id: q = q.filter(TeachingResource.course_id == course_id)
    if resource_type: q = q.filter(TeachingResource.resource_type == resource_type)
    return q.order_by(TeachingResource.created_at.desc()).all()


# ====== 5. 数据看板 ECharts 数据 ======
@router.get("/dashboard-charts")
def dashboard_charts(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    from sqlalchemy import func
    sid = current_user.school_id or 1

    # 考勤趋势（近7天）
    from datetime import timedelta
    today = ddate.today()
    attendance_trend = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        absent = db.query(AttendanceRecord).filter(AttendanceRecord.school_id.in_([sid]) if hasattr(AttendanceRecord,'school_id') else True, AttendanceRecord.date == d, AttendanceRecord.status.in_(["absent","late"])).count() if current_user.role != "system_admin" else db.query(AttendanceRecord).filter(AttendanceRecord.date == d, AttendanceRecord.status.in_(["absent","late"])).count()
        attendance_trend.append({"date": str(d), "abnormal": absent})

    # 年级分布
    from ..models import AttendanceRecord as AR
    grade_dist = []
    grades = db.query(Class.grade, func.count(Student.id)).join(Student, Student.class_id == Class.id, isouter=True).filter(Class.school_id == sid).group_by(Class.grade).all()
    for g, cnt in grades:
        grade_dist.append({"name": g, "value": cnt})

    return {
        "attendance_trend": attendance_trend,
        "grade_distribution": grade_dist,
    }
'''

with open("app/routers/advanced.py", 'w', encoding='utf-8') as f:
    f.write(code.lstrip('\n'))
print("Created advanced.py")
