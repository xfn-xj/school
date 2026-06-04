"""v0.7: 报表中心 + 学期归档 + 看板增强 + 成长报告 PDF"""
import os

code = '''"""v0.7 报表中心、学期归档、校长/班主任看板增强、成长报告"""
import io, os as os_mod, datetime as dt_mod
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, datetime, timezone
from ..database import get_db
from ..models import (
    User, Student, Teacher, Class, School, AttendanceRecord, LeaveRequest,
    Notice, NoticeReceipt, RiskAlert, GradeRecord, GrowthEvent, MaintenanceOrder,
    Homework, HomeworkSubmission, StudentGuardian, AcademicYear, Semester
)
from ..permissions import require_login, require_roles, filter_students_by_user, verify_student_access, log_audit

router = APIRouter(prefix="/api/reports", tags=["v0.7 报表中心"])

# ─────────────── helpers ───────────────
EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF_MIME = "application/pdf"

def _to_excel_stream(wb):
    buf = io.BytesIO(); wb.save(buf); buf.seek(0); return buf

def _to_pdf_stream(doc):
    buf = io.BytesIO(); doc.save(buf); buf.seek(0); return buf

def _excel_headers(ws, headers):
    from openpyxl.styles import Font, PatternFill, Alignment
    fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=i, value=h)
        c.fill = fill; c.font = font; c.alignment = Alignment(horizontal="center")

def _make_pdf(title_text, lines):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [Paragraph(title_text, styles["Title"]), Spacer(1, 1*cm)]
    for l in lines:
        elements.append(Paragraph(l, styles["Normal"]))
        elements.append(Spacer(1, 0.3*cm))
    doc.build(elements)
    buf.seek(0)
    return buf

def _get_school_id(user):
    return user.school_id or 1


# ═══════════════════════════════════════════════
# 1. 报表导出 Excel
# ═══════════════════════════════════════════════

@router.get("/student-roster")
def roster_students(class_id: int | None = Query(None), grade: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    q = db.query(Student).filter(Student.is_deleted == False)
    if current_user.role != "system_admin": q = q.filter(Student.school_id == _get_school_id(current_user))
    if class_id: q = q.filter(Student.class_id == class_id)
    if grade: q = q.filter(Student.class_id.in_([r[0] for r in db.query(Class.id).filter(Class.grade == grade).all()]))
    students = q.order_by(Student.class_id, Student.student_no).all()
    wb = Workbook(); ws = wb.active; ws.title = "学生花名册"
    _excel_headers(ws, ["学号", "姓名", "性别", "班级", "状态"])
    for i, s in enumerate(students, 2):
        cls_name = ""
        if s.class_id: c = db.get(Class, s.class_id)
        if c: cls_name = f"{c.grade}{c.name}"
        ws.cell(i, 1, s.student_no); ws.cell(i, 2, s.name); ws.cell(i, 3, s.gender or "")
        ws.cell(i, 4, cls_name); ws.cell(i, 5, s.status)
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=student_roster.xlsx"})

@router.get("/teacher-roster")
def roster_teachers(db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    q = db.query(Teacher).filter(Teacher.is_deleted == False)
    if current_user.role != "system_admin": q = q.filter(Teacher.school_id == _get_school_id(current_user))
    ts = q.order_by(Teacher.name).all()
    wb = Workbook(); ws = wb.active; ws.title = "教师名单"
    _excel_headers(ws, ["姓名", "科目", "职称", "电话"])
    for i, t in enumerate(ts, 2):
        ws.cell(i, 1, t.name); ws.cell(i, 2, t.subject or ""); ws.cell(i, 3, t.title or ""); ws.cell(i, 4, t.phone or "")
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=teacher_roster.xlsx"})

@router.get("/class-roster")
def roster_classes(db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    q = db.query(Class).filter(Class.is_deleted == False)
    if current_user.role != "system_admin": q = q.filter(Class.school_id == _get_school_id(current_user))
    cs = q.order_by(Class.grade, Class.name).all()
    wb = Workbook(); ws = wb.active; ws.title = "班级名单"
    _excel_headers(ws, ["年级", "班级名称", "班主任ID", "学年", "学生数"])
    for i, c in enumerate(cs, 2):
        cnt = db.query(Student).filter(Student.class_id == c.id, Student.is_deleted == False).count()
        ws.cell(i, 1, c.grade); ws.cell(i, 2, c.name); ws.cell(i, 3, c.head_teacher_id or "")
        ws.cell(i, 4, c.academic_year or ""); ws.cell(i, 5, cnt)
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=class_roster.xlsx"})

@router.get("/attendance-monthly")
def attendance_monthly(year: int, month: int, class_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    from calendar import monthrange
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    q = db.query(AttendanceRecord).filter(AttendanceRecord.date >= start, AttendanceRecord.date <= end)
    if current_user.role != "system_admin": q = q.filter(AttendanceRecord.student_id.in_([r[0] for r in db.query(Student.id).filter(Student.school_id == _get_school_id(current_user)).all()]))
    if class_id: q = q.filter(AttendanceRecord.class_id == class_id)
    records = q.order_by(AttendanceRecord.date).all()
    wb = Workbook(); ws = wb.active; ws.title = f"考勤月报{year}{month}"
    _excel_headers(ws, ["日期", "学生ID", "时段", "状态", "备注"])
    for i, r in enumerate(records, 2):
        ws.cell(i, 1, str(r.date)); ws.cell(i, 2, r.student_id); ws.cell(i, 3, r.period)
        ws.cell(i, 4, r.status); ws.cell(i, 5, r.remark or "")
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": f"attachment; filename=attendance_{year}{month}.xlsx"})

@router.get("/leave-report")
def leave_report(start_date: str, end_date: str, class_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    sd = date.fromisoformat(start_date); ed = date.fromisoformat(end_date)
    q = db.query(LeaveRequest).filter(LeaveRequest.created_at >= sd, LeaveRequest.created_at <= ed)
    if current_user.role != "system_admin": q = q.join(Student).filter(Student.school_id == _get_school_id(current_user))
    if class_id: q = q.filter(LeaveRequest.student_id.in_([r[0] for r in db.query(Student.id).filter(Student.class_id == class_id).all()]))
    rs = q.order_by(LeaveRequest.created_at.desc()).all()
    wb = Workbook(); ws = wb.active; ws.title = "请假统计"
    _excel_headers(ws, ["日期", "学生ID", "开始", "结束", "原因", "状态"])
    for i, r in enumerate(rs, 2):
        ws.cell(i, 1, str(r.created_at or "")); ws.cell(i, 2, r.student_id)
        ws.cell(i, 3, str(r.start_time)); ws.cell(i, 4, str(r.end_time))
        ws.cell(i, 5, r.reason[:50] if r.reason else ""); ws.cell(i, 6, r.status)
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=leave_report.xlsx"})

@router.get("/grade-report")
def grade_report(student_ids: str | None = Query(None), course: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    q = db.query(GradeRecord)
    if current_user.role != "system_admin": q = q.filter(GradeRecord.student_id.in_([r[0] for r in db.query(Student.id).filter(Student.school_id == _get_school_id(current_user)).all()]))
    if student_ids: q = q.filter(GradeRecord.student_id.in_([int(x) for x in student_ids.split(",")]))
    if course: q = q.filter(GradeRecord.course == course)
    rs = q.order_by(GradeRecord.exam_date.desc()).limit(5000).all()
    wb = Workbook(); ws = wb.active; ws.title = "成绩统计"
    _excel_headers(ws, ["学生ID", "科目", "考试", "分数", "满分", "日期"])
    for i, r in enumerate(rs, 2):
        ws.cell(i, 1, r.student_id); ws.cell(i, 2, r.course); ws.cell(i, 3, r.exam_name)
        ws.cell(i, 4, r.score); ws.cell(i, 5, r.full_score); ws.cell(i, 6, str(r.exam_date))
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=grade_report.xlsx"})

@router.get("/growth-report")
def growth_report_export(student_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    from openpyxl import Workbook
    if current_user.role not in ("system_admin", "school_admin"): verify_student_access(current_user, db.get(Student, student_id) or HTTPException(404), db)
    events = db.query(GrowthEvent).filter(GrowthEvent.student_id == student_id).order_by(GrowthEvent.created_at.desc()).all()
    wb = Workbook(); ws = wb.active; ws.title = "成长档案"
    _excel_headers(ws, ["日期", "分类", "标题", "描述", "教师备注"])
    for i, e in enumerate(events, 2):
        ws.cell(i, 1, str(e.created_at or "")); ws.cell(i, 2, e.category); ws.cell(i, 3, e.title)
        ws.cell(i, 4, e.description or ""); ws.cell(i, 5, e.teacher_notes or "")
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=growth_report.xlsx"})


# ═══════════════════════════════════════════════
# 2. 校长看板增强
# ═══════════════════════════════════════════════
@router.get("/principal-board")
def principal_board(academic_year_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    sid = _get_school_id(current_user)
    q = lambda m: db.query(m).filter(m.school_id == sid) if hasattr(m, "school_id") else db.query(m)
    today = date.today()
    month_start = today.replace(day=1)

    total_students = q(Student).filter(Student.is_deleted == False).count()
    total_teachers = q(Teacher).filter(Teacher.is_deleted == False).count()
    total_classes = q(Class).filter(Class.is_deleted == False).count()

    attendance_anomaly = q(AttendanceRecord).filter(AttendanceRecord.date >= month_start, AttendanceRecord.status.in_(["absent", "late"])).count()
    pending_leaves = q(LeaveRequest).filter(LeaveRequest.status == "pending").count()

    # 通知确认率
    notices = q(Notice).count()
    receipts = db.query(NoticeReceipt).count()
    confirm_rate = round(receipts / notices * 100, 1) if notices else 0

    # 风险工单处理率
    total_risks = q(RiskAlert).count()
    resolved_risks = q(RiskAlert).filter(RiskAlert.status == "closed").count()
    risk_rate = round(resolved_risks / total_risks * 100, 1) if total_risks else 0

    # 报修完成率
    total_maint = q(MaintenanceOrder).count()
    closed_maint = q(MaintenanceOrder).filter(MaintenanceOrder.status == "closed").count()
    maint_rate = round(closed_maint / total_maint * 100, 1) if total_maint else 0

    # 年级统计
    grades = {}
    for g in db.query(Class.grade, func.count(Student.id)).join(Student, Student.class_id == Class.id, isouter=True).filter(Class.school_id == sid).group_by(Class.grade).all():
        grades[g[0]] = g[1]

    return {
        "total_students": total_students, "total_teachers": total_teachers, "total_classes": total_classes,
        "attendance_anomaly_this_month": attendance_anomaly,
        "pending_leaves": pending_leaves,
        "notice_confirm_rate": confirm_rate,
        "risk_resolve_rate": risk_rate,
        "maintenance_complete_rate": maint_rate,
        "grade_stats": grades,
    }


# ═══════════════════════════════════════════════
# 3. 班主任看板增强
# ═══════════════════════════════════════════════
@router.get("/head-teacher-board")
def head_teacher_board(db: Session = Depends(get_db), current_user: User = Depends(require_roles("teacher"))):
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: raise HTTPException(404, "教师档案不存在")
    class_ids = [r[0] for r in db.query(Class.id).filter(Class.head_teacher_id == teacher.id).all()]
    if not class_ids: return {"message": "暂无班级"}
    sids = [r[0] for r in db.query(Student.id).filter(Student.class_id.in_(class_ids), Student.is_deleted == False).all()]

    today = date.today(); month_start = today.replace(day=1)

    # 考勤趋势（近7天）
    attendance_trend = []
    for i in range(7):
        d = today - dt_mod.timedelta(days=6-i)
        cnt = db.query(AttendanceRecord).filter(AttendanceRecord.student_id.in_(sids), AttendanceRecord.date == d, AttendanceRecord.status.in_(["absent","late"])).count()
        attendance_trend.append({"date": str(d), "anomaly": cnt})

    # 请假趋势（近30天）
    leave_trend = []
    for i in range(4):
        ws = month_start + dt_mod.timedelta(weeks=i)
        we = ws + dt_mod.timedelta(days=6)
        cnt = db.query(LeaveRequest).filter(LeaveRequest.student_id.in_(sids), LeaveRequest.created_at >= ws, LeaveRequest.created_at <= we).count()
        leave_trend.append({"week": f"第{(i+1)}周", "count": cnt})

    # 成绩趋势
    grade_trend = {}
    for rec in db.query(GradeRecord.course, func.avg(GradeRecord.score)).filter(GradeRecord.student_id.in_(sids)).group_by(GradeRecord.course).all():
        grade_trend[rec[0]] = round(rec[1], 1)

    # 成长事件统计
    growth_stats = {}
    for g in db.query(GrowthEvent.category, func.count(GrowthEvent.id)).filter(GrowthEvent.student_id.in_(sids)).group_by(GrowthEvent.category).all():
        growth_stats[g[0]] = g[1]

    # 通知确认率
    total_notices = db.query(Notice).filter(Notice.school_id == teacher.school_id).count()
    confirmed = db.query(NoticeReceipt).filter(NoticeReceipt.status == "confirmed").count()
    confirm_rate = round(confirmed / total_notices * 100, 1) if total_notices else 0

    return {
        "class_ids": class_ids, "student_count": len(sids),
        "attendance_trend": attendance_trend,
        "leave_trend": leave_trend,
        "grade_averages": grade_trend,
        "growth_stats": growth_stats,
        "notice_confirm_rate": confirm_rate,
    }


# ═══════════════════════════════════════════════
# 4. 学期归档
# ═══════════════════════════════════════════════
@router.get("/semester-archive")
def semester_archive(academic_year_id: int, semester_id: int | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    sid = _get_school_id(current_user)
    sids = [r[0] for r in db.query(Student.id).filter(Student.school_id == sid, Student.is_deleted == False).all()]
    return {
        "total_students": len(sids),
        "attendance_records": db.query(AttendanceRecord).filter(AttendanceRecord.student_id.in_(sids)).count(),
        "leaves": db.query(LeaveRequest).filter(LeaveRequest.student_id.in_(sids)).count(),
        "grades": db.query(GradeRecord).filter(GradeRecord.student_id.in_(sids)).count(),
        "growth_events": db.query(GrowthEvent).filter(GrowthEvent.student_id.in_(sids)).count(),
        "notices": db.query(Notice).filter(Notice.school_id == sid).count(),
        "risks": db.query(RiskAlert).filter(RiskAlert.school_id == sid).count(),
    }


# ═══════════════════════════════════════════════
# 5. 学生成长报告 PDF
# ═══════════════════════════════════════════════
@router.get("/student-growth-pdf")
def student_growth_pdf(student_id: int, period: str = "本学期", db: Session = Depends(get_db), current_user: User = Depends(require_login())):
    student = db.get(Student, student_id)
    if not student: raise HTTPException(404, "学生不存在")
    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)
    cls = db.get(Class, student.class_id) if student.class_id else None
    events = db.query(GrowthEvent).filter(GrowthEvent.student_id == student_id).order_by(GrowthEvent.created_at.desc()).limit(30).all()
    grades = db.query(GradeRecord).filter(GradeRecord.student_id == student_id).order_by(GradeRecord.exam_date.desc()).limit(20).all()
    attend = db.query(AttendanceRecord).filter(AttendanceRecord.student_id == student_id).order_by(AttendanceRecord.date.desc()).limit(30).all()

    lines = [f"学生: {student.name}", f"班级: {cls.grade}{cls.name if cls else ''}", f"学号: {student.student_no}", f"报告期: {period}", ""]
    # 成绩
    if grades:
        lines.append("【成绩概况】")
        for g in grades[:10]: lines.append(f"  {g.course} {g.exam_name}: {g.score}/{g.full_score}")
        lines.append("")
    # 成长事件
    if events:
        lines.append("【成长档案】")
        for e in events[:10]: lines.append(f"  [{e.category}] {e.title} - {e.description or ''}")
        lines.append("")
    # 考勤
    if attend:
        absent = sum(1 for a in attend if a.status in ("absent", "late"))
        lines.append(f"【考勤概况】近30条记录中异常 {absent} 次")
        lines.append("")
    # AI 评语标注
    lines.append("【教师评语】")
    lines.append("（AI 草稿，需教师确认后发布）")
    lines.append(f"{student.name}同学在本学期表现积极，在学业和课外活动中均有参与。")
    lines.append("希望继续保持良好的学习态度，在各方面取得更大进步。")

    buf = _make_pdf(f"学生成长报告 - {student.name}", lines)
    log_audit(db, current_user.id, "EXPORT", "growth_pdf", student_id, detail=f"导出成长报告PDF: {student.name}")
    db.commit()
    return StreamingResponse(buf, media_type=PDF_MIME, headers={"Content-Disposition": f"attachment; filename=growth_report_{student.name}.pdf"})


# ═══════════════════════════════════════════════
# 6. 通知回执导出 + 风险工单导出
# ═══════════════════════════════════════════════
@router.get("/notice-receipts-xlsx")
def notice_receipts_xlsx(notice_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    from openpyxl import Workbook
    notice = db.get(Notice, notice_id)
    if not notice: raise HTTPException(404)
    receipts = db.query(NoticeReceipt).filter(NoticeReceipt.notice_id == notice_id).all()
    wb = Workbook(); ws = wb.active; ws.title = "通知回执"
    _excel_headers(ws, ["用户ID", "状态", "确认时间"])
    for i, r in enumerate(receipts, 2):
        ws.cell(i, 1, r.user_id); ws.cell(i, 2, r.status); ws.cell(i, 3, str(r.confirmed_at or ""))
    return StreamingResponse(_to_excel_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=notice_receipts.xlsx"})

@router.get("/risk-pdf")
def risk_pdf(risk_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    risk = db.get(RiskAlert, risk_id)
    if not risk: raise HTTPException(404)
    lines = [
        f"风险工单 #{risk.id}", f"类型: {risk.risk_type}", f"标题: {risk.title}",
        f"描述: {risk.description or ''}", f"严重程度: {risk.severity}",
        f"状态: {risk.status}", f"创建时间: {str(risk.created_at or '')}",
        f"处理结果: {risk.resolution or ''}",
    ]
    buf = _make_pdf("风险工单详情", lines)
    return StreamingResponse(buf, media_type=PDF_MIME, headers={"Content-Disposition": f"attachment; filename=risk_{risk_id}.pdf"})
'''

with open("app/routers/reports.py", 'w', encoding='utf-8') as f:
    f.write(code.lstrip('\n'))
print("Created reports.py")
