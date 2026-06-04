from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..database import get_db
from ..models import Student, Class, School, User
from ..schemas import StudentCreate, StudentUpdate, StudentResponse
from ..permissions import (
    require_login, require_roles,
    verify_school_access, verify_student_access,
    filter_students_by_user, log_audit,
)

router = APIRouter(prefix="/api/students", tags=["学生管理"])


@router.get("", response_model=list[StudentResponse])
def list_students(
    class_id: int | None = Query(None),
    keyword: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(Student)
    # 数据隔离：按角色过滤可见学生
    query = filter_students_by_user(query, current_user, db)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if status:
        query = query.filter(Student.status == status)
    if keyword:
        query = query.filter(
            or_(
                Student.name.contains(keyword),
                Student.student_no.contains(keyword),
            )
        )
    return query.all()


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    data: StudentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    verify_school_access(current_user, data.school_id)
    school = db.get(School, data.school_id)
    if not school:
        raise HTTPException(status_code=404, detail="学校不存在")
    existing = db.query(Student).filter(
        Student.school_id == data.school_id,
        Student.student_no == data.student_no,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="学号已存在")
    if data.class_id:
        class_ = db.get(Class, data.class_id)
        if not class_ or class_.school_id != data.school_id:
            raise HTTPException(status_code=404, detail="班级不存在或不属于该学校")
    student = Student(**data.model_dump())
    db.add(student)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "student", student.id,
              detail=f"创建学生: {student.name}({student.student_no})", request=request)
    db.commit()
    db.refresh(student)
    return student


@router.get("/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")
    verify_student_access(current_user, student, db)
    return student


@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    data: StudentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")
    verify_school_access(current_user, student.school_id)
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(student, key, val)
    log_audit(db, current_user.id, "UPDATE", "student", student_id,
              detail=f"更新学生: {student.name}", request=request)
    db.commit()
    db.refresh(student)
    return student


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")
    verify_school_access(current_user, student.school_id)
    log_audit(db, current_user.id, "DELETE", "student", student_id,
              detail=f"删除学生: {student.name}", request=request)
    db.delete(student)
    db.commit()
