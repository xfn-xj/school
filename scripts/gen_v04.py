"""生成 v0.4 路由文件"""
import os

R = "app/routers"

files = {
    "attachments.py": '''"""附件上传管理"""
import os as _os, uuid, shutil
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Attachment
from ..permissions import require_roles, require_login, verify_school_access, log_audit

router = APIRouter(prefix="/api/attachments", tags=["附件管理"])
UPLOAD_DIR = _os.getenv("UPLOAD_DIR", "uploads")
MAX_SIZE = 10 * 1024 * 1024

@router.post("/upload")
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    content = await file.read()
    if len(content) > MAX_SIZE: raise HTTPException(413, "文件超过10MB限制")
    sid = current_user.school_id or 1
    date_dir = __import__('datetime').date.today().isoformat()
    save_dir = _os.path.join(UPLOAD_DIR, str(sid), date_dir)
    _os.makedirs(save_dir, exist_ok=True)
    ext = _os.path.splitext(file.filename)[1] if '.' in file.filename else ''
    savename = f"{uuid.uuid4().hex}{ext}"
    savepath = _os.path.join(save_dir, savename)
    with open(savepath, "wb") as f: f.write(content)
    att = Attachment(school_id=sid, filename=savename, original_name=file.filename, file_size=len(content), mime_type=file.content_type, storage_path=savepath, uploaded_by=current_user.id)
    db.add(att); db.flush()
    log_audit(db, current_user.id, "CREATE", "attachment", att.id, detail=f"上传文件: {file.filename}", request=request)
    db.commit(); db.refresh(att)
    return {"id": att.id, "filename": file.filename, "size": len(content), "url": f"/api/attachments/{att.id}"}

@router.get("/{att_id}")
def download_file(att_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    att = db.get(Attachment, att_id)
    if not att: raise HTTPException(404)
    if current_user.role != "system_admin" and att.school_id != current_user.school_id: raise HTTPException(403)
    if not _os.path.exists(att.storage_path): raise HTTPException(404, "文件不存在")
    return FileResponse(att.storage_path, filename=att.original_name)

@router.delete("/{att_id}")
def delete_file(att_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    att = db.get(Attachment, att_id)
    if not att: raise HTTPException(404)
    if current_user.role != "system_admin" and att.uploaded_by != current_user.id: raise HTTPException(403)
    if _os.path.exists(att.storage_path): _os.remove(att.storage_path)
    log_audit(db, current_user.id, "DELETE", "attachment", att_id, detail=f"删除文件: {att.original_name}", request=request)
    db.delete(att); db.commit(); return {"ok": True}
''',

    "academic.py": '''"""学年学期与校历"""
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
''',

    "approvals.py": '''"""校内审批中心"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, ApprovalRequest, ApprovalLog
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

class ApprCreate(BaseModel): request_type: str; title: str; description: str | None = None; approver_id: int | None = None
class ApprAction(BaseModel): action: str; comment: str | None = None

router = APIRouter(prefix="/api/approvals", tags=["审批中心"])

@router.post("", status_code=201)
def create_approval(data: ApprCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    sid = current_user.school_id or 1
    a = ApprovalRequest(school_id=sid, request_type=data.request_type, title=data.title, description=data.description, requester_id=current_user.id, approver_id=data.approver_id)
    db.add(a); db.flush()
    db.add(ApprovalLog(request_id=a.id, operator_id=current_user.id, action="submit"))
    log_audit(db, current_user.id, "CREATE", "approval", a.id, detail=f"提交审批: {data.title}", request=request)
    db.commit(); return a

@router.get("")
def list_approvals(status: str | None = Query(None), request_type: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(ApprovalRequest).filter(ApprovalRequest.requester_id == current_user.id) if current_user.role in ("guardian","student") else db.query(ApprovalRequest)
    if current_user.role != "system_admin": q = q.filter(ApprovalRequest.school_id == current_user.school_id)
    if status: q = q.filter(ApprovalRequest.status == status)
    if request_type: q = q.filter(ApprovalRequest.request_type == request_type)
    return q.order_by(ApprovalRequest.created_at.desc()).all()

@router.get("/pending")
def pending_approvals(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    q = db.query(ApprovalRequest).filter(ApprovalRequest.status == "pending", ApprovalRequest.approver_id == current_user.id)
    return q.order_by(ApprovalRequest.created_at.desc()).all()

@router.post("/{req_id}/action")
def approval_action(req_id: int, data: ApprAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    a = db.get(ApprovalRequest, req_id)
    if not a: raise HTTPException(404)
    if data.action == "approve":
        if a.approver_id and a.approver_id != current_user.id: raise HTTPException(403)
        a.status = "approved"; a.approved_at = datetime.now(timezone.utc)
    elif data.action == "reject":
        if a.approver_id and a.approver_id != current_user.id: raise HTTPException(403)
        a.status = "rejected"
    elif data.action == "recall":
        if a.requester_id != current_user.id: raise HTTPException(403)
        a.status = "recalled"
    else: raise HTTPException(422)
    db.add(ApprovalLog(request_id=req_id, operator_id=current_user.id, action=data.action, comment=data.comment))
    log_audit(db, current_user.id, data.action.upper(), "approval", req_id, detail=f"审批{data.action}: {a.title}", request=request)
    db.commit(); return a
''',

    "messages.py": '''"""站内消息与待办"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, Message, MessageRecipient, Todo
from ..permissions import require_login, require_roles, log_audit
from pydantic import BaseModel

class MsgCreate(BaseModel): title: str; content: str | None = None; recipient_ids: list[int] = []; message_type: str = "notice"
class TodoComplete(BaseModel): pass

router = APIRouter(prefix="/api", tags=["消息待办"])

@router.post("/messages", status_code=201)
def send_message(data: MsgCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1
    msg = Message(school_id=sid, sender_id=current_user.id, title=data.title, content=data.content, message_type=data.message_type)
    db.add(msg); db.flush()
    for rid in data.recipient_ids:
        db.add(MessageRecipient(message_id=msg.id, recipient_id=rid))
    log_audit(db, current_user.id, "CREATE", "message", msg.id, detail=f"发送消息: {data.title}", request=request)
    db.commit(); return msg

@router.get("/messages")
def inbox(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    return db.query(Message).join(MessageRecipient).filter(MessageRecipient.recipient_id == current_user.id).order_by(Message.created_at.desc()).all()

@router.get("/messages/unread-count")
def unread_count(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    count = db.query(MessageRecipient).filter(MessageRecipient.recipient_id == current_user.id, MessageRecipient.is_read == False).count()
    return {"unread": count}

@router.put("/messages/{msg_id}/read")
def mark_read(msg_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    r = db.query(MessageRecipient).filter(MessageRecipient.message_id == msg_id, MessageRecipient.recipient_id == current_user.id).first()
    if r: r.is_read = True; r.read_at = datetime.now(timezone.utc); db.commit()
    return {"ok": True}

@router.get("/todos")
def list_todos(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    return db.query(Todo).filter(Todo.user_id == current_user.id).order_by(Todo.created_at.desc()).all()

@router.get("/todos/count")
def todo_count(db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    c = db.query(Todo).filter(Todo.user_id == current_user.id, Todo.status == "pending").count()
    return {"pending": c}

@router.put("/todos/{todo_id}/done")
def complete_todo(todo_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    t = db.get(Todo, todo_id)
    if not t or t.user_id != current_user.id: raise HTTPException(404)
    t.status = "done"; t.completed_at = datetime.now(timezone.utc); db.commit()
    return t
''',

    "maintenance.py": '''"""报修与后勤"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, MaintenanceOrder
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

class MaintCreate(BaseModel): title: str; description: str | None = None; location: str | None = None; category: str = "other"; priority: str = "medium"
class MaintAction(BaseModel): action: str; resolution: str | None = None

router = APIRouter(prefix="/api/maintenance", tags=["报修工单"])

@router.post("", status_code=201)
def create_order(data: MaintCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    sid = current_user.school_id or 1
    o = MaintenanceOrder(school_id=sid, reporter_id=current_user.id, **data.model_dump())
    db.add(o); db.flush()
    log_audit(db, current_user.id, "CREATE", "maintenance", o.id, detail=f"报修: {data.title}", request=request)
    db.commit(); return o

@router.get("")
def list_orders(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(MaintenanceOrder)
    if current_user.role != "system_admin": q = q.filter(MaintenanceOrder.school_id == current_user.school_id)
    if status: q = q.filter(MaintenanceOrder.status == status)
    return q.order_by(MaintenanceOrder.created_at.desc()).all()

@router.post("/{order_id}/process")
def process_order(order_id: int, data: MaintAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    o = db.get(MaintenanceOrder, order_id)
    if not o: raise HTTPException(404)
    if data.action == "process": o.status = "processing"; o.handler_id = current_user.id
    elif data.action == "resolve": o.status = "resolved"; o.resolution = data.resolution; o.closed_at = datetime.now(timezone.utc)
    elif data.action == "close": o.status = "closed"; o.closed_at = datetime.now(timezone.utc)
    else: raise HTTPException(422)
    log_audit(db, current_user.id, "UPDATE", "maintenance", order_id, detail=f"处理报修: {data.action}", request=request)
    db.commit(); return o
''',

    "duty.py": '''"""教师值班值周"""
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
''',

    "backup.py": '''"""数据备份与恢复"""
import os, shutil, datetime, json
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..database import get_db, DATABASE_URL
from ..models import User
from ..permissions import require_roles, log_audit

router = APIRouter(prefix="/api/backup", tags=["数据备份"])
BACKUP_DIR = os.getenv("BACKUP_DIR", "backups")

def _ensure_dir():
    os.makedirs(BACKUP_DIR, exist_ok=True)

@router.post("/create")
def create_backup(request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin"))):
    _ensure_dir()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"hycampus_backup_{ts}.db"
    fpath = os.path.join(BACKUP_DIR, fname)
    if DATABASE_URL.startswith("sqlite"):
        db_path = DATABASE_URL.replace("sqlite:///", "")
        if os.path.exists(db_path):
            shutil.copy2(db_path, fpath)
    log_audit(db, current_user.id, "CREATE", "backup", None, detail=f"创建备份: {fname}", request=request)
    db.commit()
    return {"filename": fname, "path": fpath, "created_at": ts}

@router.get("/list")
def list_backups(current_user: User = Depends(require_roles("system_admin"))):
    _ensure_dir()
    files = []
    for f in sorted(os.listdir(BACKUP_DIR), reverse=True):
        fpath = os.path.join(BACKUP_DIR, f)
        if os.path.isfile(fpath):
            files.append({"filename": f, "size": os.path.getsize(fpath), "created_at": datetime.datetime.fromtimestamp(os.path.getmtime(fpath)).strftime("%Y-%m-%d %H:%M")})
    return files

@router.get("/download/{filename}")
def download_backup(filename: str, current_user: User = Depends(require_roles("system_admin"))):
    fpath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(fpath): raise HTTPException(404)
    return FileResponse(fpath, filename=filename)
''',

    "recycle.py": '''"""回收站管理"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, Student, Teacher, Class, Notice
from ..permissions import require_roles, log_audit

router = APIRouter(prefix="/api/recycle-bin", tags=["回收站"])

ALLOWED_TYPES = {"student": Student, "teacher": Teacher, "class": Class, "notice": Notice}

@router.get("")
def list_deleted(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    result = {}
    for name, model in ALLOWED_TYPES.items():
        q = db.query(model).filter(model.is_deleted == True)
        if current_user.role != "system_admin" and hasattr(model, "school_id"):
            q = q.filter(model.school_id == current_user.school_id)
        items = []
        for item in q.limit(50).all():
            items.append({"id": item.id, "name": getattr(item, "name", str(item)), "deleted_at": str(item.deleted_at or "")})
        if items: result[name] = items
    return result

@router.post("/{resource_type}/{resource_id}/restore")
def restore_item(resource_type: str, resource_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    model = ALLOWED_TYPES.get(resource_type)
    if not model: raise HTTPException(404, f"不支持的类型: {resource_type}")
    item = db.get(model, resource_id)
    if not item: raise HTTPException(404)
    item.is_deleted = False; item.deleted_at = None; item.deleted_by = None
    log_audit(db, current_user.id, "UPDATE", "recycle_restore", resource_id, detail=f"恢复{resource_type}: {getattr(item,'name','')}", request=request)
    db.commit(); return {"ok": True}

@router.delete("/{resource_type}/{resource_id}")
def permanent_delete(resource_type: str, resource_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin"))):
    model = ALLOWED_TYPES.get(resource_type)
    if not model: raise HTTPException(404)
    item = db.get(model, resource_id)
    if not item: raise HTTPException(404)
    log_audit(db, current_user.id, "DELETE", "recycle_permanent", resource_id, detail=f"永久删除{resource_type}: {getattr(item,'name','')}", request=request)
    db.delete(item); db.commit(); return {"ok": True}
''',
}

for fname, code in files.items():
    path = os.path.join(R, fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(code.lstrip('\n'))
    print(f"Created: {path}")
print("All v0.4 routers done")
