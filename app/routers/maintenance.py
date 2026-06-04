"""报修与后勤"""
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
