"""
风险预警与工单闭环

风险类型:
  attendance_absent  异常缺勤
  bullying_report    欺凌线索（支持匿名）
  health_issue       健康异常
  psychological_care 心理关怀
  safety_incident    安全事件
  device_hazard      设备隐患
  family_support     家庭支持

权限:
  - 教师/家长/学生均可提交
  - 学生可匿名提交欺凌线索
  - 敏感类型（bullying/psychological/safety）仅授权角色查看
  - 班主任可处理本班风险
  - 德育主任/管理员可分派工单
  - 心理教师处理心理关怀类
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..database import get_db
from ..models import (
    User, RiskAlert, WorkOrder, WorkOrderLog, Student, Class, Teacher,
)
from ..schemas import (
    RiskAlertCreate, RiskAlertResponse, RiskAlertAssign, RiskAlertProcess,
    WorkOrderLogResponse, RISK_TYPES,
)
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, filter_students_by_user,
    log_audit,
)

router = APIRouter(prefix="/api/risk-alerts", tags=["风险预警"])

RISK_STATUSES = {"open", "assigned", "processing", "resolved", "closed"}
SENSITIVE_TYPES = {"bullying_report", "psychological_care", "safety_incident"}


def _get_teacher(db, user_id: int):
    return db.query(Teacher).filter(Teacher.user_id == user_id).first()


def _can_view_risk(user: User, risk: RiskAlert, db: Session) -> bool:
    """判断用户是否有权查看该风险"""
    if user.role == "system_admin":
        return True
    if user.role == "school_admin":
        return risk.school_id == user.school_id
    # 敏感类型仅授权角色
    if risk.risk_type in SENSITIVE_TYPES and user.role not in ("system_admin", "school_admin"):
        teacher = _get_teacher(db, user.id)
        if not teacher or not (teacher.moral_education_lead or teacher.grade_leader):
            if risk.assignee_id != user.id and risk.reporter_id != user.id:
                return False
    # 教师：可看本班相关
    if user.role == "teacher":
        teacher = _get_teacher(db, user.id)
        if teacher:
            class_ids = [r[0] for r in db.query(Class.id).filter(
                Class.head_teacher_id == teacher.id).all()]
            if risk.student_id:
                student = db.get(Student, risk.student_id)
                if student and student.class_id in class_ids:
                    return True
        if risk.assignee_id == user.id or risk.reporter_id == user.id:
            return True
        return False
    # 家长/学生：仅自己提交的
    if user.role in ("guardian", "student"):
        return risk.reporter_id == user.id
    return False


def _can_manage_risk(user: User, risk: RiskAlert, db: Session) -> bool:
    """判断用户是否有权处理该风险"""
    if user.role == "system_admin":
        return True
    if user.role == "school_admin":
        return risk.school_id == user.school_id
    if user.role == "teacher":
        teacher = _get_teacher(db, user.id)
        if not teacher:
            return False
        # 德育主任可处理所有
        if teacher.moral_education_lead:
            return True
        # 心理教师可处理心理关怀
        if risk.risk_type == "psychological_care" and teacher.subject == "心理":
            return True
        # 班主任可处理本班风险
        if risk.student_id:
            student = db.get(Student, risk.student_id)
            if student:
                is_head = db.query(Class).filter(
                    Class.id == student.class_id,
                    Class.head_teacher_id == teacher.id,
                ).first()
                if is_head:
                    return True
        # 分派给自己可处理
        if risk.assignee_id == user.id:
            return True
    return False


def _log(db, risk_alert_id, operator_id, action, comment=None):
    log = WorkOrderLog(
        risk_alert_id=risk_alert_id,
        operator_id=operator_id,
        action=action,
        comment=comment,
    )
    db.add(log)
    db.flush()


# =================================================================
# 提交风险线索
# =================================================================

@router.post("", response_model=RiskAlertResponse, status_code=201)
def create_risk_alert(
    data: RiskAlertCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    if data.risk_type not in RISK_TYPES:
        raise HTTPException(422, f"无效风险类型: {data.risk_type}")

    # 仅学生可匿名提交
    if data.is_anonymous and current_user.role != "student":
        raise HTTPException(403, "仅学生可匿名提交")

    if current_user.role != "system_admin":
        verify_school_access(current_user, data.school_id)

    risk = RiskAlert(
        school_id=data.school_id,
        risk_type=data.risk_type,
        title=data.title,
        description=data.description,
        severity=data.severity,
        student_id=data.student_id,
        is_anonymous=data.is_anonymous,
        reporter_id=current_user.id,
        reporter_role=current_user.role,
    )
    db.add(risk)
    db.flush()
    _log(db, risk.id, current_user.id, "create", "提交风险线索")
    log_audit(db, current_user.id, "CREATE", "risk_alert", risk.id,
              detail=f"提交风险: {data.risk_type} - {data.title}", request=request)
    db.commit()
    db.refresh(risk)
    return risk


# =================================================================
# 风险列表
# =================================================================

@router.get("", response_model=list[RiskAlertResponse])
def list_risk_alerts(
    risk_type: str | None = Query(None),
    status: str | None = Query(None),
    severity: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    query = db.query(RiskAlert)

    if current_user.role == "system_admin":
        pass
    elif current_user.role == "school_admin":
        query = query.filter(RiskAlert.school_id == current_user.school_id)
    else:
        # 非管理员：只看自己有权限的
        all_risks = query.all()
        visible_ids = [r.id for r in all_risks if _can_view_risk(current_user, r, db)]
        query = db.query(RiskAlert).filter(RiskAlert.id.in_(visible_ids))

    if risk_type:
        query = query.filter(RiskAlert.risk_type == risk_type)
    if status:
        query = query.filter(RiskAlert.status == status)
    if severity:
        query = query.filter(RiskAlert.severity == severity)
    return query.order_by(RiskAlert.created_at.desc()).all()


# =================================================================
# 风险详情
# =================================================================

@router.get("/{risk_id}", response_model=RiskAlertResponse)
def get_risk_alert(
    risk_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    risk = db.get(RiskAlert, risk_id)
    if not risk:
        raise HTTPException(404, "风险不存在")
    if not _can_view_risk(current_user, risk, db):
        raise PermissionDenied("无权查看该风险")
    return risk


# =================================================================
# 处理风险（工作流）
# =================================================================

@router.post("/{risk_id}/process", response_model=RiskAlertResponse)
def process_risk_alert(
    risk_id: int,
    data: RiskAlertProcess,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    risk = db.get(RiskAlert, risk_id)
    if not risk:
        raise HTTPException(404, "风险不存在")
    if not _can_manage_risk(current_user, risk, db):
        raise PermissionDenied("无权处理该风险")

    action = data.action
    if action not in ("assign", "process", "resolve", "close", "reopen"):
        raise HTTPException(422, f"无效操作: {action}")

    # 状态机
    transitions = {
        "open": {"assign", "process"},
        "assigned": {"process", "assign"},
        "processing": {"process", "resolve"},
        "resolved": {"close", "reopen"},
        "closed": {"reopen"},
    }
    if action not in transitions.get(risk.status, set()):
        raise HTTPException(400, f"当前状态 {risk.status} 不允许执行 {action} 操作")

    # 执行操作
    if action == "assign":
        if not data.assignee_id:
            raise HTTPException(422, "分派必须指定处理人")
        risk.assignee_id = data.assignee_id
        risk.status = "assigned"
        # 同步创建工单
        wo = WorkOrder(
            school_id=risk.school_id,
            risk_alert_id=risk.id,
            type=risk.risk_type,
            title=risk.title,
            description=risk.description,
            status="assigned",
            priority="high" if risk.severity in ("high", "critical") else "medium",
            owner_id=data.assignee_id,
            handler_id=data.assignee_id,
        )
        db.add(wo)

    elif action == "process":
        risk.status = "processing"

    elif action == "resolve":
        risk.status = "resolved"
        if data.resolution:
            risk.resolution = data.resolution

    elif action == "close":
        risk.status = "closed"
        risk.closed_at = datetime.now(timezone.utc)
        if data.resolution:
            risk.resolution = data.resolution

    elif action == "reopen":
        risk.status = "open"
        risk.closed_at = None

    _log(db, risk.id, current_user.id, action, data.comment)
    log_audit(db, current_user.id, action.upper(), "risk_alert", risk.id,
              detail=f"风险{action}: {risk.title}", request=request)
    db.commit()
    db.refresh(risk)
    return risk


# =================================================================
# 处理日志
# =================================================================

@router.get("/{risk_id}/logs", response_model=list[WorkOrderLogResponse])
def risk_logs(
    risk_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_login),
):
    risk = db.get(RiskAlert, risk_id)
    if not risk:
        raise HTTPException(404, "风险不存在")
    if not _can_view_risk(current_user, risk, db):
        raise PermissionDenied("无权查看")

    logs = db.query(WorkOrderLog).filter(
        WorkOrderLog.risk_alert_id == risk_id
    ).order_by(WorkOrderLog.created_at).all()
    return logs


# =================================================================
# 统计
# =================================================================

@router.get("/stats/summary")
def risk_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    q = db.query(RiskAlert)
    if current_user.role != "system_admin":
        q = q.filter(RiskAlert.school_id == current_user.school_id)

    total = q.count()
    by_status = {}
    by_type = {}
    for r in q.all():
        by_status[r.status] = by_status.get(r.status, 0) + 1
        by_type[r.risk_type] = by_type.get(r.risk_type, 0) + 1

    return {
        "total": total,
        "by_status": by_status,
        "by_type": by_type,
    }
