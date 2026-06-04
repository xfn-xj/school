from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, PasswordChange
from ..auth import verify_password, create_access_token, get_current_user, hash_password
from ..schemas import LoginRequest, LoginResponse, UserInfo
from ..permissions import log_audit, require_roles
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账户已被禁用",
        )
    token = create_access_token({"sub": user.id})
    log_audit(db, user.id, "LOGIN", "auth", detail=f"用户登录: {user.username}", request=request)
    db.commit()
    return LoginResponse(
        access_token=token,
        user=UserInfo.model_validate(user),
    )


@router.get("/me", response_model=UserInfo)
def get_me(current_user: User = Depends(get_current_user)):
    return UserInfo.model_validate(current_user)

class PasswordChangeReq(BaseModel):
    old_password: str; new_password: str

@router.post("/change-password")
def change_password(data: PasswordChangeReq, request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not verify_password(data.old_password, current_user.password_hash):
        raise HTTPException(400, "原密码错误")
    if len(data.new_password) < 6: raise HTTPException(400, "新密码至少6位")
    current_user.password_hash = hash_password(data.new_password)
    db.add(PasswordChange(user_id=current_user.id, changed_by=current_user.id, change_type="self"))
    log_audit(db, current_user.id, "UPDATE", "password", None, detail="修改密码", request=request)
    db.commit(); return {"ok": True}

class ResetPasswordReq(BaseModel): user_id: int; new_password: str

@router.post("/reset-password")
def reset_password(data: ResetPasswordReq, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    user = db.get(User, data.user_id)
    if not user: raise HTTPException(404)
    if len(data.new_password) < 6: raise HTTPException(400, "密码至少6位")
    user.password_hash = hash_password(data.new_password)
    db.add(PasswordChange(user_id=user.id, changed_by=current_user.id, change_type="admin_reset"))
    log_audit(db, current_user.id, "RESET_PASSWORD", "user", user.id, detail=f"重置密码: {user.username}", request=request)
    db.commit(); return {"ok": True}

@router.get("/users")
def list_users(role: str | None = Query(None), keyword: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    from sqlalchemy.orm import load_only
    q = db.query(User).options(load_only(User.id, User.username, User.role, User.school_id, User.is_active, User.created_at))
    if current_user.role != "system_admin": q = q.filter(User.school_id == current_user.school_id)
    if role: q = q.filter(User.role == role)
    if keyword: q = q.filter(User.username.contains(keyword))
    return [{"id":u.id,"username":u.username,"role":u.role,"school_id":u.school_id,"is_active":u.is_active,"created_at":str(u.created_at or "")} for u in q.all()]

@router.post("/users", status_code=201)
def create_user(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    from ..auth import hash_password as hp
    username = data.get("username")
    password = data.get("password", "Test@123456")
    role = data.get("role", "guardian")
    if not username: raise HTTPException(422, "用户名必填")
    if db.query(User).filter(User.username == username).first(): raise HTTPException(409, "用户名已存在")
    u = User(username=username, password_hash=hp(password), role=role, school_id=data.get("school_id") or current_user.school_id or 1)
    db.add(u); db.flush()
    log_audit(db, current_user.id, "CREATE", "user", u.id, detail=f"创建用户: {username}({role})", request=request)
    db.commit(); return {"id": u.id, "username": u.username, "role": u.role}

@router.put("/users/{user_id}/toggle-active")
def toggle_active(user_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin","school_admin"))):
    user = db.get(User, user_id)
    if not user: raise HTTPException(404)
    user.is_active = not user.is_active
    log_audit(db, current_user.id, "UPDATE", "user_active", user_id, detail=f"{'启用' if user.is_active else '禁用'}账号: {user.username}", request=request)
    db.commit(); return {"ok": True, "is_active": user.is_active}
