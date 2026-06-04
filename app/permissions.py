"""
RBAC 权限控制与数据隔离系统

角色层级:
  system_admin      超级管理员 - 跨学校全权限
  school_admin      学校管理员 - 本校全权限
  head_teacher      班主任     - 本班管理权（由 Class.head_teacher_id 界定）
  subject_teacher   任课教师   - 任教班级查看权（由 TeacherClass 界定）
  teacher           通用教师   - 兼容未指定班级的教师
  guardian          家长       - 自己孩子数据
  student           学生       - 自己数据
  psychology_teacher 心理教师  - 授权学生心理记录

数据隔离原则:
  - 超级管理员: 所有学校所有数据
  - 学校管理员: 本校所有数据
  - 班主任:    本班学生管理 + 本校其他数据查看
  - 任课教师:  任教班级学生数据查看 + 本校基础数据查看
  - 家长:      绑定学生数据
  - 学生:      自己数据
  - 心理教师:  授权学生的心理记录
"""

from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_

from .auth import get_current_user
from .database import get_db
from .models import User, Student, Teacher, Class, TeacherClass, StudentGuardian, AuditLog, PsychologicalRecord


class PermissionDenied(HTTPException):
    def __init__(self, detail="权限不足"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


class Unauthorized(HTTPException):
    def __init__(self, detail="请先登录"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


# =========================================================================
# 认证与角色检查
# =========================================================================

def require_login(current_user: User = Depends(get_current_user)):
    """仅要求登录，不限制角色"""
    return current_user


def require_roles(*roles: str):
    """要求指定的角色之一"""
    def checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in roles:
            allowed = " | ".join(roles)
            raise PermissionDenied(f"需要 {allowed} 角色权限")
        return current_user
    return checker


# =========================================================================
# 学校级数据隔离
# =========================================================================

def verify_school_access(user: User, resource_school_id: int):
    """验证用户是否有权访问指定学校的数据"""
    if user.role == "system_admin":
        return
    if user.school_id != resource_school_id:
        raise PermissionDenied("无权访问该学校的数据")


def filter_by_school(query, model_school_column, user: User):
    """为查询附加学校过滤条件"""
    if user.role == "system_admin":
        return query  # 超级管理员不限学校
    return query.filter(model_school_column == user.school_id)


# =========================================================================
# 学生级数据隔离
# =========================================================================

def get_accessible_student_ids(user: User, db: Session) -> list[int]:
    """获取当前用户有权限访问的学生 ID 列表"""
    # 超级管理员: 不限（返回空列表表示不过滤）
    if user.role == "system_admin":
        return []

    # 学校管理员: 本校所有学生
    if user.role == "school_admin":
        rows = db.query(Student.id).filter(Student.school_id == user.school_id).all()
        return [r[0] for r in rows]

    # 教师: 班主任看本班，任课教师看任教班级
    if user.role == "teacher":
        teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
        if not teacher:
            return []
        # 获取该教师管辖/任教的班级 ID
        managed_class_ids = db.query(Class.id).filter(
            Class.head_teacher_id == teacher.id
        ).all()
        taught_class_ids = db.query(TeacherClass.class_id).filter(
            TeacherClass.teacher_id == teacher.id
        ).all()
        class_ids = set(r[0] for r in managed_class_ids + taught_class_ids)
        if not class_ids:
            return []
        rows = db.query(Student.id).filter(
            Student.class_id.in_(class_ids),
            Student.school_id == user.school_id,
        ).all()
        return [r[0] for r in rows]

    # 心理教师: 有授权的学生
    if user.role == "psychology_teacher":
        teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
        if not teacher:
            return []
        rows = db.query(PsychologicalRecord.student_id).filter(
            PsychologicalRecord.teacher_id == teacher.id,
            PsychologicalRecord.is_authorized == True,
        ).all()
        return [r[0] for r in rows]

    # 家长: 绑定的孩子
    if user.role == "guardian":
        rows = db.query(StudentGuardian.student_id).filter(
            StudentGuardian.guardian_id == user.id
        ).all()
        return [r[0] for r in rows]

    # 学生: 自己
    if user.role == "student":
        student = db.query(Student).filter(Student.user_id == user.id).first()
        return [student.id] if student else []

    return []


def filter_students_by_user(query, user: User, db: Session):
    """对学生查询附加数据隔离过滤"""
    allowed_ids = get_accessible_student_ids(user, db)
    if allowed_ids == [] and user.role == "system_admin":
        return query  # 不过滤
    if not allowed_ids:
        return query.filter(False)  # 无权限
    return query.filter(Student.id.in_(allowed_ids))


def verify_student_access(user: User, student: Student, db: Session):
    """验证用户是否有权访问该学生"""
    if user.role == "system_admin":
        return
    if user.role == "school_admin":
        if student.school_id == user.school_id:
            return
        raise PermissionDenied("无权访问该学生")
    if user.role == "teacher":
        teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
        if not teacher:
            raise PermissionDenied("无权访问该学生")
        # 班主任检查
        is_head = db.query(Class).filter(
            Class.id == student.class_id,
            Class.head_teacher_id == teacher.id,
        ).first()
        if is_head:
            return
        # 任课教师检查
        is_subject = db.query(TeacherClass).filter(
            TeacherClass.teacher_id == teacher.id,
            TeacherClass.class_id == student.class_id,
        ).first()
        if is_subject:
            return
        raise PermissionDenied("无权访问该学生")
    if user.role == "guardian":
        bound = db.query(StudentGuardian).filter(
            StudentGuardian.guardian_id == user.id,
            StudentGuardian.student_id == student.id,
        ).first()
        if bound:
            return
        raise PermissionDenied("无权访问该学生")
    if user.role == "student":
        if student.user_id == user.id:
            return
        raise PermissionDenied("无权访问该学生")
    raise PermissionDenied()


# =========================================================================
# 班级级数据隔离
# =========================================================================

def filter_classes_by_user(query, user: User, db: Session):
    """对班级查询附加数据隔离"""
    if user.role == "system_admin":
        return query
    # 学校管理员: 本校班级
    if user.role == "school_admin":
        return query.filter(Class.school_id == user.school_id)
    # 教师: 管辖或任教的班级
    if user.role in ("teacher", "psychology_teacher"):
        teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
        if not teacher:
            return query.filter(False)
        head_ids = db.query(Class.id).filter(Class.head_teacher_id == teacher.id).subquery()
        subject_ids = db.query(TeacherClass.class_id).filter(
            TeacherClass.teacher_id == teacher.id
        ).subquery()
        return query.filter(
            or_(Class.id.in_(head_ids), Class.id.in_(subject_ids))
        )
    # 家长/学生: 无权限查看班级
    return query.filter(False)


# =========================================================================
# 审计日志
# =========================================================================

def log_audit(
    db: Session,
    user_id: int,
    action: str,
    resource_type: str,
    resource_id: int | None = None,
    detail: str | None = None,
    request: Request | None = None,
):
    """写入审计日志"""
    ip = request.client.host if request and request.client else None
    log = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        detail=detail,
        ip_address=ip,
    )
    db.add(log)
    db.flush()


# =========================================================================
# 敏感操作审计装饰器（便捷用法）
# =========================================================================

def audit(action: str, resource_type: str):
    """审计日志装饰器

    用法:
        @router.post("/students")
        @audit("CREATE", "student")
        def create_student(...):
            ...
    """
    def decorator(func):
        func._audit_action = action
        func._audit_resource = resource_type
        return func
    return decorator


# =========================================================================
# 班主任验证
# =========================================================================

def verify_head_teacher(user: User, class_id: int, db: Session):
    """验证用户是否为指定班级的班主任"""
    teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
    if not teacher:
        raise PermissionDenied("教师档案不存在")
    class_ = db.get(Class, class_id)
    if not class_:
        raise PermissionDenied("班级不存在")
    if class_.head_teacher_id != teacher.id:
        raise PermissionDenied("仅班主任可执行此操作")
    return teacher
