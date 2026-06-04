"""教师值班值周"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import date
from ..database import get_db
from ..models import User, DutyRecord, WeeklyDuty, Teacher
from ..permissions import require_login, require_roles, log_audit
from pydantic import BaseModel

class DutyCreate(BaseModel): teacher_id: int; duty_type: str; duty_date: date; start_time: str | None = None; end_time: str | None = None
class WeeklyCreate(BaseModel): week_start: date; week_end: date; leader_id: int | None = None; teacher_ids: str | None = None

router = APIRouter(prefix="/api/duty", tags=["值班管理"])

@router.post("/records", status_code=201)
def create_duty(data: DutyCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1
    d = DutyRecord(school_id=sid, **data.model_dump())
    db.add(d); db.commit(); return d

@router.get("/records")
def list_duty(duty_date: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(DutyRecord)
    if current_user.role != "system_admin": q = q.filter(DutyRecord.school_id == current_user.school_id)
    if duty_date: q = q.filter(DutyRecord.duty_date == date.fromisoformat(duty_date))
    return q.order_by(DutyRecord.duty_date).all()

@router.post("/checkin")
def duty_checkin(request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    if current_user.role not in ("teacher", "school_admin"): raise HTTPException(403)
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: raise HTTPException(404, "教师档案不存在")
    today = date.today()
    existing = db.query(DutyRecord).filter(DutyRecord.teacher_id == teacher.id, DutyRecord.duty_date == today).first()
    if existing:
        existing.status = "checkin"; existing.start_time = __import__('datetime').datetime.now().strftime("%H:%M")
    else:
        dr = DutyRecord(school_id=teacher.school_id, teacher_id=teacher.id, duty_type="daily", duty_date=today, status="checkin", start_time=__import__('datetime').datetime.now().strftime("%H:%M"))
        db.add(dr)
    db.commit(); return {"ok": True, "teacher": teacher.name}

@router.post("/weekly")
def create_weekly(data: WeeklyCreate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1
    w = WeeklyDuty(school_id=sid, **data.model_dump())
    db.add(w); db.commit(); return w

@router.get("/weekly")
def list_weekly(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(WeeklyDuty)
    if current_user.role != "system_admin": q = q.filter(WeeklyDuty.school_id == current_user.school_id)
    return q.order_by(WeeklyDuty.week_start.desc()).all()
