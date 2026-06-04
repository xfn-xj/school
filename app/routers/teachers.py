from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Teacher, School, User
from ..schemas import TeacherCreate, TeacherUpdate, TeacherResponse
from ..permissions import (
    require_login, require_roles,
    verify_school_access, filter_by_school, log_audit,
)

router = APIRouter(prefix="/api/teachers", tags=["教师管理"])


@router.get("", response_model=list[TeacherResponse])
def list_teachers(
    school_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(Teacher)
    query = filter_by_school(query, Teacher.school_id, current_user)
    if school_id and current_user.role == "system_admin":
        query = query.filter(Teacher.school_id == school_id)
    return query.all()


@router.post("", response_model=TeacherResponse, status_code=status.HTTP_201_CREATED)
def create_teacher(
    data: TeacherCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    verify_school_access(current_user, data.school_id)
    school = db.get(School, data.school_id)
    if not school:
        raise HTTPException(status_code=404, detail="学校不存在")
    teacher = Teacher(**data.model_dump())
    db.add(teacher)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "teacher", teacher.id,
              detail=f"创建教师: {teacher.name}", request=request)
    db.commit()
    db.refresh(teacher)
    return teacher


@router.get("/{teacher_id}", response_model=TeacherResponse)
def get_teacher(
    teacher_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    teacher = db.get(Teacher, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="教师不存在")
    verify_school_access(current_user, teacher.school_id)
    return teacher


@router.put("/{teacher_id}", response_model=TeacherResponse)
def update_teacher(
    teacher_id: int,
    data: TeacherUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    teacher = db.get(Teacher, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="教师不存在")
    verify_school_access(current_user, teacher.school_id)
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(teacher, key, val)
    log_audit(db, current_user.id, "UPDATE", "teacher", teacher_id,
              detail=f"更新教师: {teacher.name}", request=request)
    db.commit()
    db.refresh(teacher)
    return teacher
