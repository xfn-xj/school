"""日常管理（教师请假/班级日志/班主任记录/巡查/升级/健康检查）"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import date, datetime, timezone
from ..database import get_db
from ..models import User, TeacherLeave, ClassLog, HeadTeacherRecord, PatrolRecord, GradePromotion, AcademicYear, Class, Student, Teacher, School
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

router = APIRouter(prefix="/api/school-ops", tags=["学校日常"])

# Teacher Leave
class TLeaveCreate(BaseModel): teacher_id:int; leave_type:str; start_time:datetime; end_time:datetime; reason:str|None=None; substitute_id:int|None=None

@router.post("/teacher-leaves", status_code=201)
def create_tleave(data:TLeaveCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin","teacher"))):
    sid = current_user.school_id or 1; tl = TeacherLeave(school_id=sid, **data.model_dump()); db.add(tl); db.flush()
    log_audit(db, current_user.id, "CREATE", "teacher_leave", tl.id, detail=f"教师请假: {data.leave_type}", request=request); db.commit(); return tl

@router.get("/teacher-leaves")
def list_tleaves(status:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(TeacherLeave)
    if current_user.role != "system_admin": q = q.filter(TeacherLeave.school_id == current_user.school_id)
    if status: q = q.filter(TeacherLeave.status == status)
    return q.order_by(TeacherLeave.created_at.desc()).all()

@router.post("/teacher-leaves/{tl_id}/approve")
def approve_tleave(tl_id:int, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    tl = db.get(TeacherLeave, tl_id)
    if not tl: raise HTTPException(404)
    tl.status = "approved"; tl.approver_id = current_user.id
    log_audit(db, current_user.id, "APPROVE", "teacher_leave", tl_id, detail="审批教师请假", request=request); db.commit(); return tl

# Class Logs
class ClassLogCreate(BaseModel): class_id:int; log_date:date; content:str|None=None; summary:str|None=None

@router.post("/class-logs", status_code=201)
def create_classlog(data:ClassLogCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin","teacher"))):
    sid = current_user.school_id or 1
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    cl = ClassLog(school_id=sid, teacher_id=teacher.id if teacher else 1, **data.model_dump()); db.add(cl); db.flush()
    log_audit(db, current_user.id, "CREATE", "class_log", cl.id, detail=f"班级日志: class={data.class_id}", request=request); db.commit(); return cl

@router.get("/class-logs")
def list_classlogs(class_id:int|None=Query(None), log_date:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(ClassLog)
    if current_user.role != "system_admin": q = q.filter(ClassLog.school_id == current_user.school_id)
    if class_id: q = q.filter(ClassLog.class_id == class_id)
    if log_date: q = q.filter(ClassLog.log_date == date.fromisoformat(log_date))
    return q.order_by(ClassLog.log_date.desc()).all()

# Head Teacher Records
class HTRecordCreate(BaseModel): week_start:date; content:str|None=None

@router.post("/head-teacher-records", status_code=201)
def create_htrecord(data:HTRecordCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("teacher"))):
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: raise HTTPException(404)
    r = HeadTeacherRecord(school_id=teacher.school_id, teacher_id=teacher.id, **data.model_dump()); db.add(r); db.flush()
    log_audit(db, current_user.id, "CREATE", "head_teacher_record", r.id, detail="班主任工作记录", request=request); db.commit(); return r

@router.get("/head-teacher-records")
def list_htrecords(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(HeadTeacherRecord)
    if current_user.role != "system_admin": q = q.filter(HeadTeacherRecord.school_id == current_user.school_id)
    return q.order_by(HeadTeacherRecord.week_start.desc()).all()

# Patrol Records
class PatrolCreate(BaseModel): patrol_date:date; location:str|None=None; inspector:str; content:str|None=None

@router.post("/patrol-records", status_code=201)
def create_patrol(data:PatrolCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; p = PatrolRecord(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(p); db.flush()
    log_audit(db, current_user.id, "CREATE", "patrol", p.id, detail=f"巡查: {data.location}", request=request); db.commit(); return p

@router.get("/patrol-records")
def list_patrols(patrol_date:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(PatrolRecord)
    if current_user.role != "system_admin": q = q.filter(PatrolRecord.school_id == current_user.school_id)
    if patrol_date: q = q.filter(PatrolRecord.patrol_date == date.fromisoformat(patrol_date))
    return q.order_by(PatrolRecord.patrol_date.desc()).all()

# Grade Promotion
@router.post("/grade-promotions", status_code=201)
def create_promotion(request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1
    ay = db.query(AcademicYear).filter(AcademicYear.school_id == sid, AcademicYear.is_current == True).first()
    if not ay: raise HTTPException(400, "请先设置当前学年")
    grades = {"初一":"初二","初二":"初三"}
    for from_g, to_g in grades.items():
        students = db.query(Student).join(Class).filter(Student.school_id==sid, Student.is_deleted==False, Class.grade==from_g).all()
        if students:
            gp = GradePromotion(school_id=sid, academic_year_id=ay.id, from_grade=from_g, to_grade=to_g, promoted_count=len(students), created_by=current_user.id, status="completed")
            db.add(gp)
            for s in students: s.status = "active"  # keep active
    # Graduation (初三)
    grads = db.query(Student).join(Class).filter(Student.school_id==sid, Student.is_deleted==False, Class.grade=="初三").all()
    for s in grads: s.status = "graduated"
    if grads:
        gp = GradePromotion(school_id=sid, academic_year_id=ay.id, from_grade="初三", to_grade="已毕业", graduated_count=len(grads), created_by=current_user.id, status="completed")
        db.add(gp)
    log_audit(db, current_user.id, "CREATE", "grade_promotion", 0, detail=f"升年级: {len(students) if 'students' in dir() else 0}人升级, {len(grads)}人毕业", request=request)
    db.commit(); return {"promoted": len(students) if 'students' in dir() else 0, "graduated": len(grads)}

@router.get("/grade-promotions")
def list_promotions(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(GradePromotion)
    if current_user.role != "system_admin": q = q.filter(GradePromotion.school_id == current_user.school_id)
    return q.order_by(GradePromotion.created_at.desc()).all()

# System Health + Backup Status
@router.get("/health")
def system_health(db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin"))):
    from ..database import DATABASE_URL
    import os
    db_ok = True
    try: db.execute(db.query(School).statement); db_ok = True
    except: db_ok = False
    return {"status": "healthy" if db_ok else "degraded", "db_connected": db_ok}
