"""课程、课表、调课管理"""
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

@router.put("/schedules/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(schedule_id: int, data: ScheduleCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    s = db.get(Schedule, schedule_id)
    if not s: raise HTTPException(404)
    for key, val in data.model_dump(exclude_unset=True).items(): setattr(s, key, val)
    log_audit(db, current_user.id, "UPDATE", "schedule", schedule_id, detail=f"修改课表: class={s.class_id} course={s.course_id}", request=request)
    db.commit(); db.refresh(s); return s

@router.delete("/schedules/{schedule_id}", status_code=204)
def delete_schedule(schedule_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    s = db.get(Schedule, schedule_id)
    if not s: raise HTTPException(404)
    log_audit(db, current_user.id, "DELETE", "schedule", schedule_id, detail=f"删除课表记录", request=request)
    db.delete(s); db.commit()

@router.get("/schedule-changes")
def list_schedule_changes(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(ScheduleChange)
    if current_user.role != "system_admin": q = q.filter(ScheduleChange.school_id == current_user.school_id)
    if status: q = q.filter(ScheduleChange.status == status)
    return q.order_by(ScheduleChange.created_at.desc()).all()
