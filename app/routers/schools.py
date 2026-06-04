from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import School, User
from ..schemas import SchoolCreate, SchoolUpdate, SchoolResponse
from ..permissions import require_roles, verify_school_access, filter_by_school, log_audit

router = APIRouter(prefix="/api/schools", tags=["学校管理"])


@router.get("", response_model=list[SchoolResponse])
def list_schools(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    query = db.query(School)
    return filter_by_school(query, School.id, current_user).all()


@router.post("", response_model=SchoolResponse, status_code=status.HTTP_201_CREATED)
def create_school(
    data: SchoolCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin")),
):
    school = School(**data.model_dump())
    db.add(school)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "school", school.id,
              detail=f"创建学校: {school.name}", request=request)
    db.commit()
    db.refresh(school)
    return school


@router.get("/{school_id}", response_model=SchoolResponse)
def get_school(
    school_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    school = db.get(School, school_id)
    if not school:
        raise HTTPException(status_code=404, detail="学校不存在")
    verify_school_access(current_user, school.id)
    return school


@router.put("/{school_id}", response_model=SchoolResponse)
def update_school(
    school_id: int,
    data: SchoolUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin")),
):
    school = db.get(School, school_id)
    if not school:
        raise HTTPException(status_code=404, detail="学校不存在")
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(school, key, val)
    log_audit(db, current_user.id, "UPDATE", "school", school_id,
              detail=f"更新学校: {school.name}", request=request)
    db.commit()
    db.refresh(school)
    return school
