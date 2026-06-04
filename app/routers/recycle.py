"""回收站管理"""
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
    from sqlalchemy import text
    result = {}
    sid = current_user.school_id
    for name, model in ALLOWED_TYPES.items():
        tbl = model.__tablename__
        try:
            rows = db.execute(text(f"SELECT id, name, deleted_at FROM {tbl} WHERE is_deleted=1")).fetchall()
            items = [{"id": r[0], "name": r[1], "deleted_at": str(r[2] or "")} for r in rows]
            if items: result[name] = items
        except: pass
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
