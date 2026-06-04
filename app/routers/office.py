"""校务管理（通讯录/公告/周计划/会议/文件）"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import date, datetime
from ..database import get_db
from ..models import User, School, Contact, SchoolAnnouncement, WeeklyPlan, Meeting, Document
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

router = APIRouter(prefix="/api/office", tags=["校务管理"])

class ContactCreate(BaseModel): name:str; phone:str|None=None; email:str|None=None; department:str|None=None; position:str|None=None; is_teacher:bool=True; user_id:int|None=None
class AnnounceCreate(BaseModel): title:str; content:str|None=None; priority:str="normal"
class PlanCreate(BaseModel): week_start:date; week_end:date; title:str; content:str|None=None; responsible:str|None=None
class MeetingCreate(BaseModel): title:str; content:str|None=None; location:str|None=None; start_time:datetime; end_time:datetime|None=None; organizer:str|None=None; attendees:str|None=None
class DocCreate(BaseModel): title:str; file_path:str|None=None; category:str="other"; access_scope:str="school"

# Contacts
@router.post("/contacts", status_code=201)
def create_contact(data:ContactCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; c = Contact(school_id=sid, **data.model_dump()); db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "contact", c.id, detail=f"通讯录: {data.name}", request=request); db.commit(); return c

@router.get("/contacts")
def list_contacts(dept:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Contact)
    if current_user.role != "system_admin": q = q.filter(Contact.school_id == current_user.school_id)
    if dept: q = q.filter(Contact.department == dept)
    return q.order_by(Contact.department, Contact.name).all()

# Announcements
@router.post("/announcements", status_code=201)
def create_announce(data:AnnounceCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; a = SchoolAnnouncement(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(a); db.flush()
    log_audit(db, current_user.id, "CREATE", "announcement", a.id, detail=f"校务公告: {data.title}", request=request); db.commit(); return a

@router.get("/announcements")
def list_announce(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(SchoolAnnouncement)
    if current_user.role != "system_admin": q = q.filter(SchoolAnnouncement.school_id == current_user.school_id)
    return q.order_by(SchoolAnnouncement.created_at.desc()).all()

# Weekly Plans
@router.post("/weekly-plans", status_code=201)
def create_plan(data:PlanCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; p = WeeklyPlan(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(p); db.flush()
    log_audit(db, current_user.id, "CREATE", "weekly_plan", p.id, detail=f"周计划: {data.title}", request=request); db.commit(); return p

@router.get("/weekly-plans")
def list_plans(week_start:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(WeeklyPlan)
    if current_user.role != "system_admin": q = q.filter(WeeklyPlan.school_id == current_user.school_id)
    if week_start: q = q.filter(WeeklyPlan.week_start >= date.fromisoformat(week_start))
    return q.order_by(WeeklyPlan.week_start.desc()).all()

# Meetings
@router.post("/meetings", status_code=201)
def create_meeting(data:MeetingCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; m = Meeting(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(m); db.flush()
    log_audit(db, current_user.id, "CREATE", "meeting", m.id, detail=f"会议: {data.title}", request=request); db.commit(); return m

@router.get("/meetings")
def list_meetings(status:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Meeting)
    if current_user.role != "system_admin": q = q.filter(Meeting.school_id == current_user.school_id)
    if status: q = q.filter(Meeting.status == status)
    return q.order_by(Meeting.start_time.desc()).all()

# Documents
@router.post("/documents", status_code=201)
def create_document(data:DocCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; d = Document(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(d); db.flush()
    log_audit(db, current_user.id, "CREATE", "document", d.id, detail=f"文件: {data.title}", request=request); db.commit(); return d

@router.get("/documents")
def list_documents(category:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Document)
    if current_user.role != "system_admin": q = q.filter(Document.school_id == current_user.school_id)
    if category: q = q.filter(Document.category == category)
    return q.order_by(Document.created_at.desc()).all()
