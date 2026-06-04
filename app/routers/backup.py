"""数据备份与恢复"""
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
