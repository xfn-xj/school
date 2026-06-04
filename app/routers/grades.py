"""
成绩管理

功能:
  - 任课教师录入任教课程成绩
  - 按角色数据隔离（班主任/家长/学生）
  - 成绩趋势分析
  - 默认不展示公开排名
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..database import get_db
from ..models import (
    GradeRecord, Student, User, Teacher, TeacherClass, Class,
    StudentGuardian,
)
from ..schemas import GradeCreate, GradeResponse, GradeTrendResponse, GradeTrendPoint
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, filter_students_by_user,
    verify_student_access, log_audit,
)

router = APIRouter(prefix="/api/grades", tags=["成绩管理"])


def _get_teacher(db, user_id: int):
    return db.query(Teacher).filter(Teacher.user_id == user_id).first()


def _get_teacher_courses(db, user_id: int) -> list[str]:
    """获取教师教授的课程列表"""
    teacher = _get_teacher(db, user_id)
    if not teacher:
        return []
    courses = [teacher.subject] if teacher.subject else []
    return [c for c in courses if c]


def _verify_grade_write_permission(user: User, student_id: int, course: str, db: Session):
    """验证教师是否有权录入该学生该课程成绩"""
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "学生不存在")

    if user.role == "system_admin":
        return

    if user.role == "school_admin":
        verify_school_access(user, student.school_id)
        return

    if user.role == "teacher":
        verify_school_access(user, student.school_id)
        teacher = _get_teacher(db, user.id)
        if not teacher:
            raise PermissionDenied("教师档案不存在")
        # 课程匹配
        if teacher.subject and teacher.subject != course:
            raise PermissionDenied(f"您无权录入 {course} 成绩")
        # 班级匹配
        class_ids = [r[0] for r in db.query(Class.id).filter(
            Class.head_teacher_id == teacher.id
        ).all()]
        subject_class_ids = [r[0] for r in db.query(TeacherClass.class_id).filter(
            TeacherClass.teacher_id == teacher.id
        ).all()]
        if student.class_id not in set(class_ids + subject_class_ids):
            raise PermissionDenied("您无权录入该学生成绩")
        return

    raise PermissionDenied


# =================================================================
# 录入成绩（任课教师）
# =================================================================

@router.post("", response_model=GradeResponse, status_code=201)
def create_grade(
    data: GradeCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    _verify_grade_write_permission(current_user, data.student_id, data.course, db)

    teacher = _get_teacher(db, current_user.id) if current_user.role == "teacher" else None
    grade = GradeRecord(
        **data.model_dump(),
        teacher_id=teacher.id if teacher else None,
    )
    db.add(grade)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "grade", grade.id,
              detail=f"录入成绩: student={data.student_id}, course={data.course}, score={data.score}",
              request=request)
    db.commit()
    db.refresh(grade)
    return grade


# =================================================================
# 成绩列表（数据隔离）
# =================================================================

@router.get("", response_model=list[GradeResponse])
def list_grades(
    student_id: int | None = Query(None),
    student_ids: str | None = Query(None),
    course: str | None = Query(None),
    exam_name: str | None = Query(None),
    limit: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(GradeRecord)

    # 数据隔离
    if current_user.role == "system_admin":
        pass
    elif current_user.role == "school_admin":
        student_ids = [r[0] for r in db.query(Student.id).filter(
            Student.school_id == current_user.school_id).all()]
        query = query.filter(GradeRecord.student_id.in_(student_ids))
    elif current_user.role == "teacher":
        visible_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
        query = query.filter(GradeRecord.student_id.in_(db.query(visible_ids.c.id)))
    elif current_user.role == "guardian":
        visible_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
        query = query.filter(GradeRecord.student_id.in_(db.query(visible_ids.c.id)))
    elif current_user.role == "student":
        student = db.query(Student).filter(Student.user_id == current_user.id).first()
        if student:
            query = query.filter(GradeRecord.student_id == student.id)
        else:
            query = query.filter(False)
    else:
        query = query.filter(False)

    if student_id:
        query = query.filter(GradeRecord.student_id == student_id)
    if student_ids:
        ids = [int(x) for x in student_ids.split(",") if x.strip().isdigit()]
        if ids: query = query.filter(GradeRecord.student_id.in_(ids))
    if course:
        query = query.filter(GradeRecord.course == course)
    if exam_name:
        query = query.filter(GradeRecord.exam_name == exam_name)
    q = query.order_by(GradeRecord.exam_date.desc())
    if limit: q = q.limit(limit)
    return q.all()


# =================================================================
# 成绩趋势分析
# =================================================================

@router.get("/trend", response_model=GradeTrendResponse)
def grade_trend(
    student_id: int,
    course: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    # 验证权限
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "学生不存在")
    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    records = db.query(GradeRecord).filter(
        GradeRecord.student_id == student_id,
        GradeRecord.course == course,
    ).order_by(GradeRecord.exam_date).all()

    if not records:
        return GradeTrendResponse(
            student_id=student_id, course=course,
            records=[], trend="stable", average_score=0,
        )

    points = [
        GradeTrendPoint(exam_name=r.exam_name, exam_date=r.exam_date,
                        score=r.score, full_score=r.full_score)
        for r in records
    ]

    scores = [r.score for r in records]
    avg = sum(scores) / len(scores)

    # 趋势判断：最后三次
    if len(scores) >= 3:
        recent = scores[-3:]
        if recent[-1] > recent[0] * 1.05:
            trend = "improving"
        elif recent[-1] < recent[0] * 0.95:
            trend = "declining"
        else:
            trend = "stable"
    else:
        trend = "stable"

    return GradeTrendResponse(
        student_id=student_id, course=course,
        records=points, trend=trend, average_score=round(avg, 1),
    )
