"""Excel 导入导出（v0.3 新增）"""
import io, os, datetime
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Student, Teacher, Class, School, StudentGuardian, GradeRecord, AttendanceRecord, GrowthEvent, Guardian
from ..schemas import StudentCreate
from ..auth import hash_password, SECRET_KEY
from ..permissions import require_roles, require_login, verify_school_access, log_audit

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
except ImportError:
    openpyxl = None

router = APIRouter(prefix="/api/excel", tags=["Excel 导入导出"])

EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

def _style_header(ws, headers):
    fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=i, value=h)
        c.fill = fill; c.font = font; c.alignment = Alignment(horizontal="center")

def _to_stream(wb):
    buf = io.BytesIO(); wb.save(buf); buf.seek(0); return buf

# ======== 模板下载 ========

@router.get("/templates/{name}")
def download_template(name: str, current_user: User = Depends(require_login)):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    templates = {
        "students": ["学号*", "姓名*", "性别", "班级名称", "家长账号", "家长姓名", "家长关系"],
        "teachers": ["姓名*", "科目", "职称", "电话"],
        "guardians": ["家长账号*", "家长姓名*", "电话", "关系"],
        "grades": ["学号*", "科目*", "考试名称*", "分数*", "满分", "考试日期"],
    }
    if name not in templates: raise HTTPException(404, f"模板 {name} 不存在")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = name
    _style_header(ws, templates[name])
    for i in range(len(templates[name])): ws.column_dimensions[get_column_letter(i+1)].width = 18
    return StreamingResponse(_to_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": f"attachment; filename={name}_template.xlsx"})

# ======== 学生批量导入 ========

@router.post("/import/students")
def import_students(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    wb = openpyxl.load_workbook(file.file); ws = wb.active
    sid = current_user.school_id or 1
    errors = []; imported = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]: continue
        sno, name, gender, cls_name, parent_user, parent_name, relation = (row + (None,)*7)[:7]
        if not sno or not name: errors.append(f"行{row[0]+1 if hasattr(row,'row') else ''}: 学号和姓名为必填"); continue
        name = str(name).strip(); sno = str(sno).strip()
        if db.query(Student).filter(Student.school_id==sid, Student.student_no==sno).first():
            errors.append(f"学号 {sno}: 已存在"); continue
        cid = None
        if cls_name:
            c = db.query(Class).filter(Class.school_id==sid, Class.name==str(cls_name).strip()).first()
            if c: cid = c.id
        st = Student(school_id=sid, class_id=cid, name=name, gender=str(gender).strip() if gender else None, student_no=sno)
        db.add(st); db.flush()
        if parent_user:
            pu = db.query(User).filter(User.username==str(parent_user).strip()).first()
            if not pu:
                pu = User(username=str(parent_user).strip(), password_hash=hash_password("Test@123456"), role="guardian", school_id=sid)
                db.add(pu); db.flush()
            sg = StudentGuardian(student_id=st.id, guardian_id=pu.id, is_primary=True)
            db.add(sg)
            gp = Guardian(user_id=pu.id, name=str(parent_name or parent_user).strip(), relation=str(relation).strip() if relation else None)
            db.add(gp)
        imported += 1
    db.commit()
    return {"imported": imported, "errors": errors, "total": imported + len(errors)}

# ======== 教师批量导入 ========

@router.post("/import/teachers")
def import_teachers(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    wb = openpyxl.load_workbook(file.file); ws = wb.active
    sid = current_user.school_id or 1; errors = []; imported = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]: continue
        name, subject, title, phone = (row + (None,)*4)[:4]
        if not name: errors.append(f"姓名必填"); continue
        name = str(name).strip()
        t = Teacher(school_id=sid, name=name, subject=str(subject).strip() if subject else None, title=str(title).strip() if title else None, phone=str(phone).strip() if phone else None)
        db.add(t); imported += 1
    db.commit()
    return {"imported": imported, "errors": errors, "total": imported + len(errors)}

# ======== 成绩批量导入 ========

@router.post("/import/grades")
def import_grades(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    wb = openpyxl.load_workbook(file.file); ws = wb.active
    sid = current_user.school_id or 1; errors = []; imported = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]: continue
        sno, course, exam_name, score, full_score, exam_date = (row + (None,)*6)[:6]
        if not sno or not course or not exam_name or score is None: continue
        student = db.query(Student).filter(Student.school_id==sid, Student.student_no==str(sno).strip()).first()
        if not student: errors.append(f"学号 {sno}: 学生不存在"); continue
        g = GradeRecord(student_id=student.id, course=str(course).strip(), exam_name=str(exam_name).strip(), score=float(score), full_score=float(full_score) if full_score else 100.0, exam_date=exam_date if isinstance(exam_date, datetime.date) else datetime.date.today())
        db.add(g); imported += 1
    db.commit()
    return {"imported": imported, "errors": errors, "total": imported + len(errors)}

# ======== 考勤导出 ========

@router.get("/export/attendance")
def export_attendance(class_id: int | None = Query(None), start_date: str | None = Query(None), end_date: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    q = db.query(AttendanceRecord)
    if current_user.role != "system_admin": q = q.filter(AttendanceRecord.school_id.in_([current_user.school_id]))
    if class_id: q = q.filter(AttendanceRecord.class_id == class_id)
    if start_date: q = q.filter(AttendanceRecord.date >= datetime.date.fromisoformat(start_date))
    if end_date: q = q.filter(AttendanceRecord.date <= datetime.date.fromisoformat(end_date))
    records = q.order_by(AttendanceRecord.date.desc()).limit(5000).all()
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "考勤记录"
    _style_header(ws, ["日期", "学生ID", "时段", "状态", "备注"])
    for i, r in enumerate(records, 2):
        ws.cell(i, 1, str(r.date)); ws.cell(i, 2, r.student_id); ws.cell(i, 3, r.period); ws.cell(i, 4, r.status); ws.cell(i, 5, r.remark or "")
    return StreamingResponse(_to_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=attendance.xlsx"})

# ======== 成绩导出 ========

@router.get("/export/grades")
def export_grades(student_ids: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    if not openpyxl: raise HTTPException(500, "服务端缺少 openpyxl 库")
    q = db.query(GradeRecord)
    if current_user.role != "system_admin": q = q.filter(GradeRecord.student_id.in_([r[0] for r in db.query(Student.id).filter(Student.school_id == current_user.school_id).all()]))
    if student_ids: q = q.filter(GradeRecord.student_id.in_([int(x) for x in student_ids.split(",")]))
    records = q.order_by(GradeRecord.exam_date.desc()).limit(5000).all()
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "成绩"
    _style_header(ws, ["学生ID", "科目", "考试", "分数", "满分", "日期"])
    for i, r in enumerate(records, 2):
        ws.cell(i, 1, r.student_id); ws.cell(i, 2, r.course); ws.cell(i, 3, r.exam_name)
        ws.cell(i, 4, r.score); ws.cell(i, 5, r.full_score); ws.cell(i, 6, str(r.exam_date))
    return StreamingResponse(_to_stream(wb), media_type=EXCEL_MIME, headers={"Content-Disposition": "attachment; filename=grades.xlsx"})
