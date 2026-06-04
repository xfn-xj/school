"""隐私授权与敏感数据审批"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from ..database import get_db
from ..models import User, PrivacyConsent, DataAccessApproval, DataExportApproval
from ..schemas import PrivacyConsentCreate, DataAccessApprovalCreate, DataExportApprovalCreate, DataAccessApprovalResponse
from ..permissions import require_login, require_roles, verify_school_access, log_audit

router = APIRouter(prefix="/api/privacy", tags=["隐私与审批"])

@router.post("/consents", status_code=201)
def create_consent(data: PrivacyConsentCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    c = PrivacyConsent(**data.model_dump(), school_id=current_user.school_id, consented_at=datetime.now(timezone.utc) if data.is_consented else None)
    db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "privacy_consent", c.id, detail=f"授权: {data.consent_type}={data.is_consented}", request=request)
    db.commit(); db.refresh(c); return c

@router.get("/consents")
def list_consents(student_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(PrivacyConsent)
    if current_user.role != "system_admin": q = q.filter(PrivacyConsent.school_id == current_user.school_id)
    if student_id: q = q.filter(PrivacyConsent.student_id == student_id)
    return q.all()

@router.post("/access-requests", status_code=201)
def request_access(data: DataAccessApprovalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    sid = current_user.school_id
    if sid is None: sid = 1  # system_admin 默认学校
    a = DataAccessApproval(**data.model_dump(), school_id=sid, requester_id=current_user.id)
    db.add(a); db.flush()
    log_audit(db, current_user.id, "CREATE", "data_access_request", a.id, detail=f"申请访问: {data.resource_type}", request=request)
    db.commit(); db.refresh(a); return a

@router.post("/export-requests", status_code=201)
def request_export(data: DataExportApprovalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    sid = current_user.school_id
    if sid is None: sid = 1
    e = DataExportApproval(**data.model_dump(), school_id=sid, requester_id=current_user.id)
    db.add(e); db.flush()
    log_audit(db, current_user.id, "CREATE", "data_export_request", e.id, detail="申请导出数据", request=request)
    db.commit(); db.refresh(e); return e

@router.get("/access-requests")
def list_access_requests(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    q = db.query(DataAccessApproval)
    if current_user.role != "system_admin": q = q.filter(DataAccessApproval.school_id == current_user.school_id)
    if status: q = q.filter(DataAccessApproval.status == status)
    return q.order_by(DataAccessApproval.created_at.desc()).all()

@router.get("/export-requests")
def list_export_requests(status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    q = db.query(DataExportApproval)
    if current_user.role != "system_admin": q = q.filter(DataExportApproval.school_id == current_user.school_id)
    if status: q = q.filter(DataExportApproval.status == status)
    return q.order_by(DataExportApproval.created_at.desc()).all()
