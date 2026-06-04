"""
请假管理 — 完整业务逻辑

核心流程：
  1. 家长/教师提交请假
  2. 班主任审批（审批通过 → 自动写入考勤标记为 leave）
  3. 查询超期未返校的请假（生成提醒工单）
  4. 所有审批操作写入 audit_logs
"""

from datetime import date, datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_

from ..database import get_db
from ..models import (
    LeaveRequest, Student, User, AttendanceRecord, Class, Teacher, WorkOrder,
)
from ..schemas import LeaveCreate, LeaveApprove, LeaveResponse
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_student_access, filter_students_by_user,
    log_audit,
)

router = APIRouter(prefix="/api/leave-requests", tags=["请假管理"])


def _sync_leave_to_attendance(db: Session, leave: LeaveRequest):
    """请假审批通过后，同步标记该时段考勤为 leave"""
    start = leave.start_time
    end = leave.end_time
    current = start.date()
    end_date = end.date()

    while current <= end_date:
        # 判断时段：上午(08:00前)算morning，下午(12:00后)算afternoon
        periods = ["morning", "afternoon"]
        for period in periods:
            existing = db.query(AttendanceRecord).filter(
                AttendanceRecord.student_id == leave.student_id,
                AttendanceRecord.date == current,
                AttendanceRecord.period == period,
            ).first()
            if existing:
                if existing.status not in ("leave", "sick"):
                    existing.status = "leave"
                    existing.remark = (existing.remark or "") + " [请假同步]"
            else:
                record = AttendanceRecord(
                    student_id=leave.student_id,
                    class_id=None,
                    date=current,
                    period=period,
                    status="leave",
                    source="leave_sync",
                    remark="请假同步",
                    created_by=leave.approver_id,
                )
                db.add(record)
        current += timedelta(days=1)
    db.flush()


def _check_overdue_leaves(db: Session, school_id: int) -> list[dict]:
    """检查超期未返校的请假，生成提醒工单"""
    now = datetime.now(timezone.utc)
    overdue = db.query(LeaveRequest).join(Student).filter(
        LeaveRequest.status == "approved",
        LeaveRequest.end_time < now,
        Student.school_id == school_id,
    ).all()

    results = []
    for leave in overdue:
        # 检查是否已生成过提醒
        existing_wo = db.query(WorkOrder).filter(
            WorkOrder.type == "leave_reminder",
            WorkOrder.description.contains(f"leave_id={leave.id}"),
        ).first()
        if existing_wo:
            continue

        student = db.get(Student, leave.student_id)
        if student:
            class_ = db.get(Class, student.class_id) if student.class_id else None
            wo = WorkOrder(
                school_id=school_id,
                type="leave_reminder",
                title=f"请假超期提醒: {student.name}",
                description=(
                    f"学生 {student.name} 请假(leave_id={leave.id}) "
                    f"结束时间 {leave.end_time} 已过，尚未返校，请跟进。"
                ),
                status="open",
                priority="high",
                owner_id=class_.head_teacher_id if class_ else None,
            )
            db.add(wo)
            db.flush()
            results.append({
                "leave_id": leave.id,
                "student_id": leave.student_id,
                "student_name": student.name,
                "end_time": leave.end_time,
                "work_order_id": wo.id,
            })
    if results:
        db.flush()
    return results


# =================================================================
# 提交请假
# =================================================================

@router.post("", response_model=LeaveResponse, status_code=status.HTTP_201_CREATED)
def create_leave(
    data: LeaveCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher", "guardian")),
):
    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    if current_user.role == "guardian":
        leave = LeaveRequest(
            student_id=data.student_id,
            guardian_id=current_user.id,
            start_time=data.start_time,
            end_time=data.end_time,
            reason=data.reason,
        )
    else:
        leave = LeaveRequest(
            student_id=data.student_id,
            guardian_id=data.guardian_id,
            start_time=data.start_time,
            end_time=data.end_time,
            reason=data.reason,
        )
    db.add(leave)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "leave", leave.id,
              detail=f"请假申请: student={data.student_id}, reason={data.reason[:50]}",
              request=request)
    db.commit()
    db.refresh(leave)
    return leave


# =================================================================
# 请假列表
# =================================================================

@router.get("", response_model=list[LeaveResponse])
def list_leaves(
    status_filter: str | None = Query(None, alias="status"),
    class_id: int | None = Query(None),
    student_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(LeaveRequest)
    student_ids = filter_students_by_user(db.query(Student), current_user, db).subquery()
    query = query.filter(LeaveRequest.student_id.in_(db.query(student_ids.c.id)))
    if status_filter:
        query = query.filter(LeaveRequest.status == status_filter)
    if class_id:
        query = query.filter(LeaveRequest.student_id.in_(
            db.query(Student.id).filter(Student.class_id == class_id)
        ))
    if student_id:
        query = query.filter(LeaveRequest.student_id == student_id)
    return query.order_by(LeaveRequest.created_at.desc()).all()


# =================================================================
# 请假详情
# =================================================================

@router.get("/{leave_id}", response_model=LeaveResponse)
def get_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    leave = db.get(LeaveRequest, leave_id)
    if not leave:
        raise HTTPException(status_code=404, detail="请假申请不存在")
    student = db.get(Student, leave.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="关联学生不存在")
    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)
    elif current_user.role == "school_admin" and student.school_id != current_user.school_id:
        raise PermissionDenied("无权查看该请假申请")
    return leave


# =================================================================
# 审批请假（核心业务逻辑）
# =================================================================

@router.post("/{leave_id}/approve", response_model=LeaveResponse)
def approve_leave(
    leave_id: int,
    data: LeaveApprove,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    leave = db.get(LeaveRequest, leave_id)
    if not leave:
        raise HTTPException(status_code=404, detail="请假申请不存在")

    student = db.get(Student, leave.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="关联学生不存在")

    if current_user.role == "teacher":
        # 仅班主任可审批本班请假
        teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
        if not teacher: raise PermissionDenied("教师档案不存在")
        class_ = db.get(Class, student.class_id) if student.class_id else None
        if not class_ or class_.head_teacher_id != teacher.id:
            raise PermissionDenied("仅班主任可审批本班请假")
    elif current_user.role == "school_admin":
        if student.school_id != current_user.school_id:
            raise PermissionDenied("无权审批该请假申请")

    if leave.status != "pending":
        raise HTTPException(status_code=400, detail="该申请已被处理")

    if data.action == "approve":
        leave.status = "approved"
        leave.approver_id = current_user.id
        # 核心业务逻辑：审批通过 → 同步考勤
        _sync_leave_to_attendance(db, leave)
    elif data.action == "reject":
        leave.status = "rejected"
        leave.approver_id = current_user.id
    else:
        raise HTTPException(status_code=400, detail="操作无效，请使用 approve 或 reject")

    log_audit(db, current_user.id, "APPROVE", "leave", leave_id,
              detail=f"审批请假: action={data.action}, student={student.name}",
              request=request)
    db.commit()
    db.refresh(leave)
    return leave


# =================================================================
# 超期未返校提醒（手动触发检查）
# =================================================================

@router.post("/check-overdue")
def check_overdue_leaves(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    school_id = current_user.school_id
    if current_user.role == "system_admin" and not school_id:
        # 没有指定学校时检查所有学校
        from ..models import School
        schools = db.query(School.id).all()
        all_results = []
        for (sid,) in schools:
            all_results.extend(_check_overdue_leaves(db, sid))
        db.commit()
        return {"overdue_found": len(all_results), "details": all_results}

    if not school_id:
        return {"overdue_found": 0, "details": []}

    results = _check_overdue_leaves(db, school_id)
    log_audit(db, current_user.id, "CHECK", "leave_overdue", None,
              detail=f"超期请假检查: found={len(results)}", request=request)
    db.commit()
    return {"overdue_found": len(results), "details": results}
