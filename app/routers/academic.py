"""学年学期与校历"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, AcademicYear, Semester, CalendarEvent
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from ..schemas import BaseModel
from datetime import date

router = APIRouter(prefix="/api", tags=["学年校历"])

# Schemas inline (keep schemas.py clean)
from pydantic import BaseModel as BM
class AYCreate(BM): year_name: str; start_date: date; end_date: date
class SemCreate(BM): academic_year_id: int; name: str; start_date: date; end_date: date
class CalCreate(BM): school_id: int; semester_id: int | None = None; title: str; event_type: str; start_date: date; end_date: date; description: str | None = None; color: str | None = None

@router.post("/academic-years")
def create_ay(data: AYCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    ay = AcademicYear(school_id=current_user.school_id or 1, **data.model_dump())
    db.add(ay); db.flush()
    log_audit(db, current_user.id, "CREATE", "academic_year", ay.id, detail=f"创建学年: {data.year_name}", request=request)
    db.commit(); db.refresh(ay); return ay

@router.get("/academic-years")
def list_ay(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(AcademicYear)
    if current_user.role != "system_admin": q = q.filter(AcademicYear.school_id == current_user.school_id)
    return q.order_by(AcademicYear.start_date.desc()).all()

@router.post("/academic-years/{ay_id}/set-current")
def set_current_ay(ay_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    ay = db.get(AcademicYear, ay_id)
    if not ay: raise HTTPException(404)
    old = db.query(AcademicYear).filter(AcademicYear.school_id == ay.school_id, AcademicYear.is_current == True).all()
    for o in old: o.is_current = False
    ay.is_current = True; db.commit(); return ay

@router.post("/semesters")
def create_sem(data: SemCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    s = Semester(**data.model_dump())
    db.add(s); db.flush()
    log_audit(db, current_user.id, "CREATE", "semester", s.id, detail=f"创建学期: {data.name}", request=request)
    db.commit(); db.refresh(s); return s

@router.get("/semesters")
def list_sem(academic_year_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Semester)
    if academic_year_id: q = q.filter(Semester.academic_year_id == academic_year_id)
    return q.order_by(Semester.start_date).all()

@router.post("/calendar-events")
def create_cal(data: CalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    e = CalendarEvent(**data.model_dump(), created_by=current_user.id)
    db.add(e); db.flush()
    log_audit(db, current_user.id, "CREATE", "calendar_event", e.id, detail=f"校历: {data.title}", request=request)
    db.commit(); db.refresh(e); return e

@router.get("/calendar-events")
def list_cal(start: str | None = Query(None), end: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(CalendarEvent)
    if current_user.role != "system_admin": q = q.filter(CalendarEvent.school_id == current_user.school_id)
    if start: q = q.filter(CalendarEvent.end_date >= __import__('datetime').date.fromisoformat(start))
    if end: q = q.filter(CalendarEvent.start_date <= __import__('datetime').date.fromisoformat(end))
    return q.order_by(CalendarEvent.start_date).all()
