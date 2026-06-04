"""站内消息与待办"""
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

@router.get("/messages/{msg_id}")
def message_detail(msg_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    msg = db.get(Message, msg_id)
    if not msg: raise HTTPException(404)
    receipt = db.query(MessageRecipient).filter(MessageRecipient.message_id == msg_id, MessageRecipient.recipient_id == current_user.id).first()
    if not receipt and current_user.role not in ("system_admin", "school_admin"): raise HTTPException(403)
    return msg

@router.delete("/messages/{msg_id}", status_code=204)
def delete_message(msg_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    receipt = db.query(MessageRecipient).filter(MessageRecipient.message_id == msg_id, MessageRecipient.recipient_id == current_user.id).first()
    if receipt: db.delete(receipt); db.commit()
    return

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
