"""生成 AI 班主任工作台 + 护航计划 + 风险闭环 + 家庭行动卡 + 合规中心"""
import os

code = '''"""
产品：中小学学生成长与风险护航 AI 工作台
模块：AI 班主任工作台 · 学生成长护航计划 · 风险闭环 · 家庭行动卡 · 合规中心
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta, timezone
from ..database import get_db
from ..models import (
    User, Student, Teacher, Class, AttendanceRecord, LeaveRequest,
    Notice, NoticeReceipt, RiskAlert, WorkOrder, SupportPlan,
    InterventionRecord, ConsentRecord, SensitiveAccessLog, StudentGuardian,
)
from ..permissions import require_login, require_roles, verify_student_access, log_audit, PermissionDenied

router = APIRouter(prefix="/api", tags=["AI 工作台·护航·合规"])

# ── 辅助 ──
def _teacher(db, uid): return db.query(Teacher).filter(Teacher.user_id == uid).first()
def _head_class_ids(db, tid): return [r[0] for r in db.query(Class.id).filter(Class.head_teacher_id == tid).all()]
def _student_ids(db, cids): return [r[0] for r in db.query(Student.id).filter(Student.class_id.in_(cids), Student.is_deleted == False).all()]


# ════════════════════════════════════════════════════════════
# 一、AI 班主任工作台
# ════════════════════════════════════════════════════════════

@router.get("/copilot/daily-briefing")
def daily_briefing(db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher"))):
    """AI 班主任工作台 · 每日简报"""
    teacher = _teacher(db, current_user.id)
    if not teacher: raise HTTPException(404, "教师档案不存在")
    cids = _head_class_ids(db, teacher.id)
    sids = _student_ids(db, cids)
    today = date.today()

    # 未到校
    absent = db.query(AttendanceRecord).filter(
        AttendanceRecord.student_id.in_(sids), AttendanceRecord.date == today,
        AttendanceRecord.status.in_(["absent", "late"])
    ).count()

    # 待审批请假
    pending_leaves = db.query(LeaveRequest).filter(
        LeaveRequest.student_id.in_(sids), LeaveRequest.status == "pending"
    ).count()

    # 未确认通知
    unconfirmed = db.query(NoticeReceipt).filter(
        NoticeReceipt.user_id == current_user.id, NoticeReceipt.status == "unread"
    ).count()

    # 待处理风险
    risks = db.query(RiskAlert).filter(
        RiskAlert.student_id.in_(sids), RiskAlert.status.in_(["open", "assigned", "processing"])
    ).count()

    # 活跃护航计划
    plans = db.query(SupportPlan).filter(
        SupportPlan.student_id.in_(sids), SupportPlan.status == "active"
    ).count()

    # 需要关注的学生（缺勤≥3次/月 或 有未处理风险）
    month_start = today.replace(day=1)
    freq_absent = [r[0] for r in db.query(AttendanceRecord.student_id).filter(
        AttendanceRecord.student_id.in_(sids), AttendanceRecord.date >= month_start,
        AttendanceRecord.status.in_(["absent", "late"])
    ).group_by(AttendanceRecord.student_id).having(db.func.count() >= 3).all()]
    risk_students = [r[0] for r in db.query(RiskAlert.student_id).filter(
        RiskAlert.student_id.in_(sids), RiskAlert.status.in_(["open", "assigned"])
    ).all()]
    watch_ids = set(freq_absent + risk_students)
    watch_students = [{"id": s.id, "name": s.name} for s in db.query(Student).filter(Student.id.in_(watch_ids)).all()] if watch_ids else []

    # 工作建议（AI 规则生成，不含心理诊断、无负面标签）
    suggestions = []
    if absent > 0: suggestions.append(f"今日有 {absent} 名学生缺勤/迟到，建议早自习后逐一联系家长确认原因。")
    if pending_leaves > 0: suggestions.append(f"有 {pending_leaves} 条请假待审批，建议在上午完成审批以便同步考勤。")
    if risks > 0: suggestions.append(f"有 {risks} 条进行中的风险工单，建议本周内完成跟进。")
    if plans > 0: suggestions.append(f"有 {plans} 条活跃的成长护航计划，建议本周安排一次阶段复盘。")
    if watch_students: suggestions.append(f"{len(watch_students)} 名学生近期需关注，建议安排个别谈话。")
    if not suggestions: suggestions.append("今日暂无特别事项，建议按课表正常开展教学。")

    return {
        "date": str(today),
        "summary": {"absent": absent, "pending_leaves": pending_leaves, "unconfirmed_notices": unconfirmed,
                     "open_risks": risks, "active_plans": plans, "watch_students_count": len(watch_students)},
        "watch_students": watch_students,
        "suggestions": suggestions,
        "disclaimer": "（AI 生成建议，需教师确认后执行）"
    }


# ════════════════════════════════════════════════════════════
# 二、学生成长护航计划
# ════════════════════════════════════════════════════════════

@router.post("/support/plans", status_code=201)
def create_support_plan(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    student = db.get(Student, data.get("student_id"))
    if not student: raise HTTPException(404, "学生不存在")
    plan = SupportPlan(
        school_id=current_user.school_id or 1, student_id=data["student_id"],
        title=data["title"], goal=data.get("goal"), action_items=data.get("action_items"),
        priority=data.get("priority", "medium"), ai_draft=data.get("ai_draft", False),
        start_date=data.get("start_date"), end_date=data.get("end_date"),
        created_by=current_user.id,
    )
    db.add(plan); db.flush()
    log_audit(db, current_user.id, "CREATE", "support_plan", plan.id, detail=f"创建护航计划: {data['title']}", request=request)
    db.commit(); return plan

@router.get("/support/plans")
def list_support_plans(student_id: int | None = Query(None), status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(SupportPlan)
    if current_user.role != "system_admin": q = q.filter(SupportPlan.school_id == current_user.school_id)
    if student_id: q = q.filter(SupportPlan.student_id == student_id)
    if status: q = q.filter(SupportPlan.status == status)
    return q.order_by(SupportPlan.created_at.desc()).all()

@router.put("/support/plans/{plan_id}/confirm")
def confirm_support_plan(plan_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    plan = db.get(SupportPlan, plan_id)
    if not plan: raise HTTPException(404)
    plan.confirmed_by = current_user.id
    plan.ai_draft = False
    log_audit(db, current_user.id, "CONFIRM", "support_plan", plan_id, detail=f"确认护航计划: {plan.title}", request=request)
    db.commit(); return {"ok": True, "confirmed": True}

# 干预记录
@router.post("/support/interventions", status_code=201)
def create_intervention(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    r = InterventionRecord(**data, school_id=current_user.school_id or 1, created_by=current_user.id)
    db.add(r); db.flush()
    log_audit(db, current_user.id, "CREATE", "intervention", r.id, detail=f"干预记录: {data.get('record_type')}", request=request)
    db.commit(); return r

@router.get("/support/interventions")
def list_interventions(student_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(InterventionRecord)
    if current_user.role != "system_admin": q = q.filter(InterventionRecord.school_id == current_user.school_id)
    if student_id: q = q.filter(InterventionRecord.student_id == student_id)
    return q.order_by(InterventionRecord.created_at.desc()).all()


# ════════════════════════════════════════════════════════════
# 三、风险闭环增强
# ════════════════════════════════════════════════════════════

@router.get("/risk/overdue")
def risk_overdue_reminder(db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    """超时未处理风险（创建超过3天仍 open/assigned）"""
    deadline = datetime.now(timezone.utc) - timedelta(days=3)
    q = db.query(RiskAlert).filter(RiskAlert.status.in_(["open", "assigned"]), RiskAlert.created_at < deadline)
    if current_user.role != "system_admin": q = q.filter(RiskAlert.school_id == current_user.school_id)
    risks = q.all()
    return [{"id": r.id, "risk_type": r.risk_type, "title": r.title, "severity": r.severity,
             "created_at": str(r.created_at or ""), "overdue_days": (datetime.now(timezone.utc) - r.created_at).days if r.created_at else 0}
            for r in risks]


# ════════════════════════════════════════════════════════════
# 四、家庭行动卡
# ════════════════════════════════════════════════════════════

@router.get("/guardian/children/{student_id}/weekly-action-card")
def weekly_action_card(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    """家长每周行动卡——3 条可执行家庭陪伴建议"""
    student = db.get(Student, student_id)
    if not student: raise HTTPException(404)
    verify_student_access(current_user, student, db)
    today = date.today(); week_start = today - timedelta(days=today.weekday())

    # 本周考勤
    att = db.query(AttendanceRecord).filter(
        AttendanceRecord.student_id == student_id, AttendanceRecord.date >= week_start
    ).all()
    absent_count = sum(1 for a in att if a.status in ("absent", "late"))
    present_count = sum(1 for a in att if a.status == "present")

    # 本周成长事件
    events = db.query(InterventionRecord).filter(
        InterventionRecord.student_id == student_id, InterventionRecord.created_at >= week_start
    ).count()

    # 活跃护航计划
    plans = db.query(SupportPlan).filter(
        SupportPlan.student_id == student_id, SupportPlan.status == "active"
    ).all()

    # 生成 3 条行动建议（非诊断、非排名、不制造焦虑）
    suggestions = []
    if absent_count > 0:
        suggestions.append(f"本周有 {absent_count} 次缺勤/迟到，建议和孩子一起制定早起计划，确保按时到校。")
    else:
        suggestions.append(f"本周出勤良好（{present_count} 次正常到校），请肯定孩子的坚持。")
    if events > 0:
        suggestions.append(f"本周学校记录了 {events} 次成长事件，建议晚饭时听孩子分享学校生活。")
    if plans:
        for p in plans[:1]:
            suggestions.append(f"孩子正在参与「{p.title}」成长支持计划，建议每周至少 3 次陪孩子阅读或运动。")
    if len(suggestions) < 3:
        suggestions.append("建议每天安排 15 分钟与孩子交流当日感受，持续关注情绪变化。")

    return {
        "student_name": student.name, "week": str(week_start),
        "summary": {"attendance_normal": present_count, "absent": absent_count, "growth_events": events},
        "action_card": [{"suggestion": s} for s in suggestions[:3]],
        "disclaimer": "（AI 生成建议，仅供参考，不构成专业评估）"
    }


# ════════════════════════════════════════════════════════════
# 五、合规中心
# ════════════════════════════════════════════════════════════

@router.post("/compliance/consent", status_code=201)
def create_consent(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("guardian"))):
    c = ConsentRecord(**data, school_id=current_user.school_id or 1)
    if data.get("is_consented"): c.consented_at = datetime.now(timezone.utc)
    db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "consent", c.id, detail=f"授权: {data.get('consent_type')}={data.get('is_consented')}", request=request)
    db.commit(); return c

@router.get("/compliance/consent")
def list_consent(student_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(ConsentRecord)
    if current_user.role != "system_admin": q = q.filter(ConsentRecord.school_id == current_user.school_id)
    if student_id: q = q.filter(ConsentRecord.student_id == student_id)
    return q.order_by(ConsentRecord.created_at.desc()).all()

@router.post("/compliance/access-log", status_code=201)
def log_sensitive_access(data: dict, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    """记录敏感数据访问（合规审计）"""
    if not data.get("reason"): raise HTTPException(422, "必须填写访问原因")
    log = SensitiveAccessLog(**data, school_id=current_user.school_id or 1, accessor_id=current_user.id)
    db.add(log); db.flush()
    log_audit(db, current_user.id, "ACCESS", "sensitive_data", log.id, detail=f"敏感数据访问: {data.get('data_category')}", request=request)
    db.commit(); return log

@router.get("/compliance/access-log")
def list_access_logs(student_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    q = db.query(SensitiveAccessLog)
    if current_user.role != "system_admin": q = q.filter(SensitiveAccessLog.school_id == current_user.school_id)
    if student_id: q = q.filter(SensitiveAccessLog.student_id == student_id)
    return q.order_by(SensitiveAccessLog.created_at.desc()).all()
'''

with open("app/routers/copilot.py", 'w', encoding='utf-8') as f:
    f.write(code.lstrip('\n'))
print("Created copilot.py")
