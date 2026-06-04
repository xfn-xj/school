"""社团与课后服务管理"""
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
