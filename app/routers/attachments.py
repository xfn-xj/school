"""附件上传管理"""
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
async def upload_file(file: UploadFile = File(...), request: Request = None, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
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
def download_file(att_id: int, preview: bool = False, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    att = db.get(Attachment, att_id)
    if not att: raise HTTPException(404)
    if current_user.role != "system_admin" and att.school_id != current_user.school_id: raise HTTPException(403)
    if not _os.path.exists(att.storage_path): raise HTTPException(404, "文件不存在")
    content_type = att.mime_type or "application/octet-stream"
    if preview:
        return FileResponse(att.storage_path, filename=att.original_name, media_type=content_type, headers={"Content-Disposition": f"inline; filename*=UTF-8''{att.original_name}"})
    return FileResponse(att.storage_path, filename=att.original_name, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{att.original_name}"})

@router.delete("/{att_id}")
def delete_file(att_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    att = db.get(Attachment, att_id)
    if not att: raise HTTPException(404)
    if current_user.role != "system_admin" and att.uploaded_by != current_user.id: raise HTTPException(403)
    if _os.path.exists(att.storage_path): _os.remove(att.storage_path)
    log_audit(db, current_user.id, "DELETE", "attachment", att_id, detail=f"删除文件: {att.original_name}", request=request)
    db.delete(att); db.commit(); return {"ok": True}
