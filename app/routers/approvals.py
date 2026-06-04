"""校内审批中心"""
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
