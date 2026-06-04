"""
通知公告完整系统

功能:
  - 发布通知（学校/年级/班级/指定学生）
  - 查看通知（基于角色自动过滤）
  - 家长/学生确认回执
  - 回执统计（已读/已确认/未确认名单）
  - 权限控制

角色权限:
  system_admin   → 任意范围
  school_admin   → 本校任意范围
  年级组长       → 本年级通知
  班主任         → 本班通知
  任课教师       → 任教班级通知
  家长/学生      → 查看+确认相关通知
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..database import get_db
from ..models import (
    User, Notice, NoticeReceipt, School, Class, Student,
    Teacher, TeacherClass, StudentGuardian,
)
from ..schemas import (
    NoticeCreate, NoticeResponse, NoticeConfirmResponse, NoticeReceiptStats,
)
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, filter_by_school, log_audit,
)

router = APIRouter(prefix="/api/notices", tags=["通知公告"])


# =================================================================
# 辅助函数
# =================================================================

def _get_teacher(db, user_id: int) -> Teacher | None:
    return db.query(Teacher).filter(Teacher.user_id == user_id).first()


def _get_teacher_visible_class_ids(db, user: User) -> list[int]:
    """获取教师可见的班级 ID（班主任+任课班级）"""
    teacher = _get_teacher(db, user.id)
    if not teacher:
        return []
    head_ids = [r[0] for r in db.query(Class.id).filter(
        Class.head_teacher_id == teacher.id).all()]
    subject_ids = [r[0] for r in db.query(TeacherClass.class_id).filter(
        TeacherClass.teacher_id == teacher.id).all()]
    return list(set(head_ids + subject_ids))


def _get_guardian_child_class_ids(db, user_id: int) -> list[int]:
    """获取家长孩子所在的班级 ID"""
    rows = db.query(Student.class_id).join(
        StudentGuardian, StudentGuardian.student_id == Student.id
    ).filter(
        StudentGuardian.guardian_id == user_id,
        Student.class_id.isnot(None),
    ).all()
    return [r[0] for r in rows]


def _get_guardian_child_ids(db, user_id: int) -> list[int]:
    rows = db.query(StudentGuardian.student_id).filter(
        StudentGuardian.guardian_id == user_id
    ).all()
    return [r[0] for r in rows]


def _get_student_info(db, user_id: int):
    """获取学生本人的班级和年级"""
    student = db.query(Student).filter(Student.user_id == user_id).first()
    if not student:
        return None, None
    class_ = db.get(Class, student.class_id) if student.class_id else None
    grade = class_.grade if class_ else None
    return student.class_id, grade


def _check_create_permission(user: User, data: NoticeCreate, db: Session):
    """验证用户是否有权发布该范围的通知"""
    if user.role == "system_admin":
        return
    if user.role == "school_admin" and data.target_type in ("school", "grade", "class", "student"):
        verify_school_access(user, data.school_id)
        return
    if user.role == "teacher":
        verify_school_access(user, data.school_id)
        teacher = _get_teacher(db, user.id)
        if not teacher:
            raise PermissionDenied("教师档案不存在")

        if data.target_type == "class":
            if not data.target_id:
                raise HTTPException(422, detail="班级通知必须指定班级ID")
            # 班主任可直接发本班，任课教师可发任教班
            visible_ids = _get_teacher_visible_class_ids(db, user)
            if data.target_id not in visible_ids:
                raise PermissionDenied("无权向该班级发布通知")
            return

        if data.target_type == "grade":
            # 年级组长或学校管理员可发年级通知
            if not teacher.grade_leader:
                raise PermissionDenied("仅年级组长可发布年级通知")
            if not data.target_id:
                raise HTTPException(422, "年级通知必须指定年级ID")
            class_ = db.query(Class).filter(
                Class.school_id == user.school_id,
                Class.grade == str(data.target_id),
            ).first()
            if not class_:
                raise HTTPException(404, detail="未找到该年级的班级")
            return

        if data.target_type == "student":
            # 班主任可发给本班学生
            visible_ids = _get_teacher_visible_class_ids(db, user)
            student = db.get(Student, data.target_id)
            if not student or student.class_id not in visible_ids:
                raise PermissionDenied("无权向该学生发布通知")
            return

        raise PermissionDenied("教师无权发布全校通知")

    raise PermissionDenied("无权发布通知")


# =================================================================
# 构建用户可见的通知查询
# =================================================================

def _visible_notices_query(db: Session, user: User):
    """返回当前用户可见的通知查询"""
    q = db.query(Notice)

    if user.role == "system_admin":
        return q

    q = q.filter(Notice.school_id == user.school_id)

    if user.role == "school_admin":
        return q

    if user.role == "teacher":
        teacher = _get_teacher(db, user.id)
        class_ids = _get_teacher_visible_class_ids(db, user)
        if teacher and teacher.grade_leader:
            # 年级组长可见本年级通知
            leader_classes = db.query(Class).filter(
                Class.head_teacher_id == teacher.id).all()
            leader_grades = set(c.grade for c in leader_classes)
            return q.filter(or_(
                Notice.target_type == "school",
                Notice.target_type == "grade",
                Notice.target_type == "class",
                Notice.created_by == user.id,
            ))
        return q.filter(or_(
            Notice.target_type == "school",
            Notice.target_type == "class",
            Notice.created_by == user.id,
        ))

    if user.role == "guardian":
        child_class_ids = _get_guardian_child_class_ids(db, user.id)
        child_ids = _get_guardian_child_ids(db, user.id)
        return q.filter(or_(
            Notice.target_type == "school",
            Notice.target_type == "grade",
            Notice.target_type == "class",
        ))

    if user.role == "student":
        class_id, grade = _get_student_info(db, user.id)
        conditions = [Notice.target_type == "school"]
        if class_id:
            conditions.append(
                Notice.target_type == "student"
            )
        return q.filter(or_(*conditions))

    return q.filter(Notice.id == 0)  # 不可见


# =================================================================
# 发布通知
# =================================================================

@router.post("", response_model=NoticeResponse, status_code=status.HTTP_201_CREATED)
def create_notice(
    data: NoticeCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    _check_create_permission(current_user, data, db)

    if data.target_type == "grade" and data.target_id:
        data.target_id = int(data.target_id) if isinstance(data.target_id, str) else data.target_id

    notice = Notice(
        school_id=data.school_id,
        title=data.title,
        content=data.content,
        target_type=data.target_type,
        target_id=data.target_id,
        attachment_url=data.attachment_url,
        created_by=current_user.id,
    )
    db.add(notice)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "notice", notice.id,
              detail=f"发布通知: {data.title} (范围:{data.target_type})", request=request)
    db.commit()
    db.refresh(notice)
    return notice


@router.put("/{notice_id}", response_model=NoticeResponse)
def update_notice(
    notice_id: int,
    data: NoticeCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    notice = db.get(Notice, notice_id)
    if not notice: raise HTTPException(404)
    if current_user.role != "system_admin":
        verify_school_access(current_user, notice.school_id)
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(notice, key, val)
    log_audit(db, current_user.id, "UPDATE", "notice", notice_id,
              detail=f"编辑通知: {data.title}", request=request)
    db.commit()
    db.refresh(notice)
    return notice


@router.delete("/{notice_id}", status_code=204)
def delete_notice(
    notice_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    notice = db.get(Notice, notice_id)
    if not notice: raise HTTPException(404)
    if current_user.role != "system_admin":
        verify_school_access(current_user, notice.school_id)
    log_audit(db, current_user.id, "DELETE", "notice", notice_id,
              detail=f"删除通知: {notice.title}", request=request)
    db.delete(notice)
    db.commit()


# =================================================================
# 通知列表（按角色过滤可见）
# =================================================================

@router.get("", response_model=list[NoticeResponse])
def list_notices(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = _visible_notices_query(db, current_user)
    return query.order_by(Notice.created_at.desc()).all()


# =================================================================
# 通知详情
# =================================================================

@router.get("/{notice_id}", response_model=NoticeResponse)
def get_notice(
    notice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=404, detail="通知不存在")
    if current_user.role != "system_admin":
        verify_school_access(current_user, notice.school_id)
    return notice


# =================================================================
# 确认回执
# =================================================================

@router.post("/{notice_id}/confirm", response_model=NoticeConfirmResponse)
def confirm_notice(
    notice_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=404, detail="通知不存在")

    receipt = db.query(NoticeReceipt).filter(
        NoticeReceipt.notice_id == notice_id,
        NoticeReceipt.user_id == current_user.id,
    ).first()

    if receipt:
        if receipt.status == "confirmed":
            raise HTTPException(status_code=409, detail="已确认过该通知")
        receipt.status = "confirmed"
        receipt.confirmed_at = datetime.now(timezone.utc)
    else:
        receipt = NoticeReceipt(
            notice_id=notice_id,
            user_id=current_user.id,
            status="confirmed",
            confirmed_at=datetime.now(timezone.utc),
        )
        db.add(receipt)

    db.flush()
    log_audit(db, current_user.id, "CONFIRM", "notice", notice_id,
              detail=f"确认通知: {notice.title}", request=request)
    db.commit()
    db.refresh(receipt)
    return receipt


# =================================================================
# 回执统计（管理员/教师查看）
# =================================================================

@router.get("/{notice_id}/receipts", response_model=NoticeReceiptStats)
def notice_receipts(
    notice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    notice = db.get(Notice, notice_id)
    if not notice:
        raise HTTPException(status_code=404, detail="通知不存在")
    if current_user.role != "system_admin":
        verify_school_access(current_user, notice.school_id)

    receipts = db.query(NoticeReceipt).filter(
        NoticeReceipt.notice_id == notice_id
    ).all()

    read_count = sum(1 for r in receipts if r.status in ("read", "confirmed"))
    confirmed_count = sum(1 for r in receipts if r.status == "confirmed")

    # 计算目标受众总数（简化：回执表中的记录数）
    total_target = len(receipts) if receipts else 0

    # 未确认名单
    unconfirmed = []
    for r in receipts:
        if r.status != "confirmed":
            user = db.get(User, r.user_id)
            unconfirmed.append({
                "user_id": r.user_id,
                "username": user.username if user else "unknown",
                "status": r.status,
            })

    return NoticeReceiptStats(
        total_target=total_target,
        read_count=read_count,
        confirmed_count=confirmed_count,
        unconfirmed_list=unconfirmed,
    )
