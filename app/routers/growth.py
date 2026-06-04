"""
成长档案管理

功能:
  - 教师记录学生成长事件（7分类）
  - 按角色数据隔离
  - 班主任生成阶段性成长报告
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from datetime import date

from ..database import get_db
from ..models import User, Student, GrowthEvent, Class, Teacher
from ..schemas import (
    GrowthEventCreate, GrowthEventUpdate, GrowthEventResponse,
    GrowthReportResponse,
)
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, verify_student_access,
    filter_students_by_user, log_audit,
)

router = APIRouter(prefix="/api/growth", tags=["成长档案"])

VALID_CATEGORIES = {"moral", "academic", "sports", "art", "labor", "reading", "practice"}


# =================================================================
# 记录成长事件（教师）
# =================================================================

@router.post("", response_model=GrowthEventResponse, status_code=201)
def create_growth_event(
    data: GrowthEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    if data.category not in VALID_CATEGORIES:
        raise HTTPException(422, f"无效分类: {data.category}，支持: {', '.join(sorted(VALID_CATEGORIES))}")

    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(404, "学生不存在")

    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    event = GrowthEvent(
        student_id=data.student_id,
        category=data.category,
        title=data.title,
        description=data.description,
        teacher_notes=data.teacher_notes,
        evidence_url=data.evidence_url,
        created_by=current_user.id,
    )
    db.add(event)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "growth_event", event.id,
              detail=f"记录成长事件: {data.title}", request=request)
    db.commit()
    db.refresh(event)
    return event


# =================================================================
# 查询成长事件
# =================================================================

@router.get("", response_model=list[GrowthEventResponse])
def list_growth_events(
    student_id: int | None = Query(None),
    category: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(GrowthEvent)

    # 数据隔离
    if current_user.role == "system_admin":
        pass
    elif current_user.role == "school_admin":
        student_ids = [r[0] for r in db.query(Student.id).filter(
            Student.school_id == current_user.school_id).all()]
        query = query.filter(GrowthEvent.student_id.in_(student_ids))
    elif current_user.role == "teacher":
        visible = filter_students_by_user(db.query(Student), current_user, db).subquery()
        query = query.filter(GrowthEvent.student_id.in_(db.query(visible.c.id)))
    elif current_user.role == "guardian":
        visible = filter_students_by_user(db.query(Student), current_user, db).subquery()
        query = query.filter(GrowthEvent.student_id.in_(db.query(visible.c.id)))
    elif current_user.role == "student":
        student = db.query(Student).filter(Student.user_id == current_user.id).first()
        if student:
            query = query.filter(GrowthEvent.student_id == student.id)
        else:
            query = query.filter(False)
    else:
        query = query.filter(False)

    if student_id:
        query = query.filter(GrowthEvent.student_id == student_id)
    if category:
        query = query.filter(GrowthEvent.category == category)
    return query.order_by(GrowthEvent.created_at.desc()).all()


# =================================================================
# 成长报告（班主任用）
# =================================================================

@router.get("/report/{student_id}", response_model=GrowthReportResponse)
def growth_report(
    student_id: int,
    period: str = "本学期",
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "学生不存在")

    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    q = db.query(GrowthEvent).filter(GrowthEvent.student_id == student_id)
    if start_date:
        q = q.filter(GrowthEvent.created_at >= start_date)
    if end_date:
        q = q.filter(GrowthEvent.created_at <= end_date)
    events = q.order_by(GrowthEvent.created_at.desc()).all()

    # 分类统计
    summary = {}
    for e in events:
        summary[e.category] = summary.get(e.category, 0) + 1

    class_ = db.get(Class, student.class_id) if student.class_id else None
    class_name = f"{class_.grade}{class_.name}" if class_ else None

    return GrowthReportResponse(
        student_id=student_id,
        student_name=student.name,
        class_name=class_name,
        period=period,
        events=[GrowthEventResponse.model_validate(e) for e in events],
        event_summary=summary,
    )
