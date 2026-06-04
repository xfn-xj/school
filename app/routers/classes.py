from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Class, School, User, Teacher
from ..schemas import ClassCreate, ClassUpdate, ClassResponse
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, filter_by_school, filter_classes_by_user,
    log_audit, verify_head_teacher,
)

router = APIRouter(prefix="/api/classes", tags=["班级管理"])


@router.get("", response_model=list[ClassResponse])
def list_classes(
    school_id: int | None = Query(None),
    grade: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(Class)
    # 根据角色过滤可见班级
    query = filter_by_school(query, Class.school_id, current_user)
    if current_user.role == "teacher":
        query = filter_classes_by_user(query, current_user, db)
    if school_id and current_user.role == "system_admin":
        query = query.filter(Class.school_id == school_id)
    if grade:
        query = query.filter(Class.grade == grade)
    return query.all()


@router.post("", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
def create_class(
    data: ClassCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    verify_school_access(current_user, data.school_id)
    school = db.get(School, data.school_id)
    if not school:
        raise HTTPException(status_code=404, detail="学校不存在")
    class_ = Class(**data.model_dump())
    db.add(class_)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "class", class_.id,
              detail=f"创建班级: {class_.grade}{class_.name}", request=request)
    db.commit()
    db.refresh(class_)
    return class_


@router.get("/{class_id}", response_model=ClassResponse)
def get_class(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    class_ = db.get(Class, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="班级不存在")
    verify_school_access(current_user, class_.school_id)
    if current_user.role == "teacher":
        filtered = filter_classes_by_user(db.query(Class).filter(Class.id == class_id), current_user, db).first()
        if not filtered:
            raise PermissionDenied("无权访问该班级")
    return class_


@router.put("/{class_id}", response_model=ClassResponse)
def update_class(
    class_id: int,
    data: ClassUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    class_ = db.get(Class, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="班级不存在")
    verify_school_access(current_user, class_.school_id)
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(class_, key, val)
    log_audit(db, current_user.id, "UPDATE", "class", class_id,
              detail=f"更新班级: {class_.grade}{class_.name}", request=request)
    db.commit()
    db.refresh(class_)
    return class_


@router.delete("/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class(
    class_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    class_ = db.get(Class, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="班级不存在")
    verify_school_access(current_user, class_.school_id)
    log_audit(db, current_user.id, "DELETE", "class", class_id,
              detail=f"删除班级: {class_.grade}{class_.name}", request=request)
    db.delete(class_)
    db.commit()
