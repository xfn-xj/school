"""生成 v0.5 路由"""
import os

# ====== 校务管理：通讯录/公告/周计划/会议/文件 ======
office_code = '''"""校务管理（通讯录/公告/周计划/会议/文件）"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import date
from ..database import get_db
from ..models import User, School, Contact, SchoolAnnouncement, WeeklyPlan, Meeting, Document
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

router = APIRouter(prefix="/api/office", tags=["校务管理"])

class ContactCreate(BaseModel): name:str; phone:str|None=None; email:str|None=None; department:str|None=None; position:str|None=None; is_teacher:bool=True; user_id:int|None=None
class AnnounceCreate(BaseModel): title:str; content:str|None=None; priority:str="normal"
class PlanCreate(BaseModel): week_start:date; week_end:date; title:str; content:str|None=None; responsible:str|None=None
class MeetingCreate(BaseModel): title:str; content:str|None=None; location:str|None=None; start_time:datetime; end_time:datetime|None=None; organizer:str|None=None; attendees:str|None=None
class DocCreate(BaseModel): title:str; file_path:str|None=None; category:str="other"; access_scope:str="school"

# Contacts
@router.post("/contacts", status_code=201)
def create_contact(data:ContactCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; c = Contact(school_id=sid, **data.model_dump()); db.add(c); db.flush()
    log_audit(db, current_user.id, "CREATE", "contact", c.id, detail=f"通讯录: {data.name}", request=request); db.commit(); return c

@router.get("/contacts")
def list_contacts(dept:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Contact)
    if current_user.role != "system_admin": q = q.filter(Contact.school_id == current_user.school_id)
    if dept: q = q.filter(Contact.department == dept)
    return q.order_by(Contact.department, Contact.name).all()

# Announcements
@router.post("/announcements", status_code=201)
def create_announce(data:AnnounceCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; a = SchoolAnnouncement(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(a); db.flush()
    log_audit(db, current_user.id, "CREATE", "announcement", a.id, detail=f"校务公告: {data.title}", request=request); db.commit(); return a

@router.get("/announcements")
def list_announce(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(SchoolAnnouncement)
    if current_user.role != "system_admin": q = q.filter(SchoolAnnouncement.school_id == current_user.school_id)
    return q.order_by(SchoolAnnouncement.created_at.desc()).all()

# Weekly Plans
@router.post("/weekly-plans", status_code=201)
def create_plan(data:PlanCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; p = WeeklyPlan(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(p); db.flush()
    log_audit(db, current_user.id, "CREATE", "weekly_plan", p.id, detail=f"周计划: {data.title}", request=request); db.commit(); return p

@router.get("/weekly-plans")
def list_plans(week_start:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(WeeklyPlan)
    if current_user.role != "system_admin": q = q.filter(WeeklyPlan.school_id == current_user.school_id)
    if week_start: q = q.filter(WeeklyPlan.week_start >= date.fromisoformat(week_start))
    return q.order_by(WeeklyPlan.week_start.desc()).all()

# Meetings
@router.post("/meetings", status_code=201)
def create_meeting(data:MeetingCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; m = Meeting(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(m); db.flush()
    log_audit(db, current_user.id, "CREATE", "meeting", m.id, detail=f"会议: {data.title}", request=request); db.commit(); return m

@router.get("/meetings")
def list_meetings(status:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Meeting)
    if current_user.role != "system_admin": q = q.filter(Meeting.school_id == current_user.school_id)
    if status: q = q.filter(Meeting.status == status)
    return q.order_by(Meeting.start_time.desc()).all()

# Documents
@router.post("/documents", status_code=201)
def create_document(data:DocCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; d = Document(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(d); db.flush()
    log_audit(db, current_user.id, "CREATE", "document", d.id, detail=f"文件: {data.title}", request=request); db.commit(); return d

@router.get("/documents")
def list_documents(category:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(Document)
    if current_user.role != "system_admin": q = q.filter(Document.school_id == current_user.school_id)
    if category: q = q.filter(Document.category == category)
    return q.order_by(Document.created_at.desc()).all()
'''

# ====== 教师请假 + 班级日志 + 班主任记录 + 巡查 + 升级归档 + 健康检查 ======
ops_code = '''"""日常管理（教师请假/班级日志/班主任记录/巡查/升级/健康检查）"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from datetime import date, datetime, timezone
from ..database import get_db
from ..models import User, TeacherLeave, ClassLog, HeadTeacherRecord, PatrolRecord, GradePromotion, AcademicYear, Class, Student, Teacher, School
from ..permissions import require_login, require_roles, verify_school_access, log_audit
from pydantic import BaseModel

router = APIRouter(prefix="/api/school-ops", tags=["学校日常"])

# Teacher Leave
class TLeaveCreate(BaseModel): teacher_id:int; leave_type:str; start_time:datetime; end_time:datetime; reason:str|None=None; substitute_id:int|None=None

@router.post("/teacher-leaves", status_code=201)
def create_tleave(data:TLeaveCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin","teacher"))):
    sid = current_user.school_id or 1; tl = TeacherLeave(school_id=sid, **data.model_dump()); db.add(tl); db.flush()
    log_audit(db, current_user.id, "CREATE", "teacher_leave", tl.id, detail=f"教师请假: {data.leave_type}", request=request); db.commit(); return tl

@router.get("/teacher-leaves")
def list_tleaves(status:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(TeacherLeave)
    if current_user.role != "system_admin": q = q.filter(TeacherLeave.school_id == current_user.school_id)
    if status: q = q.filter(TeacherLeave.status == status)
    return q.order_by(TeacherLeave.created_at.desc()).all()

@router.post("/teacher-leaves/{tl_id}/approve")
def approve_tleave(tl_id:int, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    tl = db.get(TeacherLeave, tl_id)
    if not tl: raise HTTPException(404)
    tl.status = "approved"; tl.approver_id = current_user.id
    log_audit(db, current_user.id, "APPROVE", "teacher_leave", tl_id, detail="审批教师请假", request=request); db.commit(); return tl

# Class Logs
class ClassLogCreate(BaseModel): class_id:int; log_date:date; content:str|None=None; summary:str|None=None

@router.post("/class-logs", status_code=201)
def create_classlog(data:ClassLogCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin","teacher"))):
    sid = current_user.school_id or 1
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    cl = ClassLog(school_id=sid, teacher_id=teacher.id if teacher else 1, **data.model_dump()); db.add(cl); db.flush()
    log_audit(db, current_user.id, "CREATE", "class_log", cl.id, detail=f"班级日志: class={data.class_id}", request=request); db.commit(); return cl

@router.get("/class-logs")
def list_classlogs(class_id:int|None=Query(None), log_date:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(ClassLog)
    if current_user.role != "system_admin": q = q.filter(ClassLog.school_id == current_user.school_id)
    if class_id: q = q.filter(ClassLog.class_id == class_id)
    if log_date: q = q.filter(ClassLog.log_date == date.fromisoformat(log_date))
    return q.order_by(ClassLog.log_date.desc()).all()

# Head Teacher Records
class HTRecordCreate(BaseModel): week_start:date; content:str|None=None

@router.post("/head-teacher-records", status_code=201)
def create_htrecord(data:HTRecordCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("teacher"))):
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not teacher: raise HTTPException(404)
    r = HeadTeacherRecord(school_id=teacher.school_id, teacher_id=teacher.id, **data.model_dump()); db.add(r); db.flush()
    log_audit(db, current_user.id, "CREATE", "head_teacher_record", r.id, detail="班主任工作记录", request=request); db.commit(); return r

@router.get("/head-teacher-records")
def list_htrecords(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(HeadTeacherRecord)
    if current_user.role != "system_admin": q = q.filter(HeadTeacherRecord.school_id == current_user.school_id)
    return q.order_by(HeadTeacherRecord.week_start.desc()).all()

# Patrol Records
class PatrolCreate(BaseModel): patrol_date:date; location:str|None=None; inspector:str; content:str|None=None

@router.post("/patrol-records", status_code=201)
def create_patrol(data:PatrolCreate, request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1; p = PatrolRecord(school_id=sid, **data.model_dump(), created_by=current_user.id); db.add(p); db.flush()
    log_audit(db, current_user.id, "CREATE", "patrol", p.id, detail=f"巡查: {data.location}", request=request); db.commit(); return p

@router.get("/patrol-records")
def list_patrols(patrol_date:str|None=Query(None), db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(PatrolRecord)
    if current_user.role != "system_admin": q = q.filter(PatrolRecord.school_id == current_user.school_id)
    if patrol_date: q = q.filter(PatrolRecord.patrol_date == date.fromisoformat(patrol_date))
    return q.order_by(PatrolRecord.patrol_date.desc()).all()

# Grade Promotion
@router.post("/grade-promotions", status_code=201)
def create_promotion(request:Request, db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin","school_admin"))):
    sid = current_user.school_id or 1
    ay = db.query(AcademicYear).filter(AcademicYear.school_id == sid, AcademicYear.is_current == True).first()
    if not ay: raise HTTPException(400, "请先设置当前学年")
    grades = {"初一":"初二","初二":"初三"}
    for from_g, to_g in grades.items():
        students = db.query(Student).join(Class).filter(Student.school_id==sid, Student.is_deleted==False, Class.grade==from_g).all()
        if students:
            gp = GradePromotion(school_id=sid, academic_year_id=ay.id, from_grade=from_g, to_grade=to_g, promoted_count=len(students), created_by=current_user.id, status="completed")
            db.add(gp)
            for s in students: s.status = "active"  # keep active
    # Graduation (初三)
    grads = db.query(Student).join(Class).filter(Student.school_id==sid, Student.is_deleted==False, Class.grade=="初三").all()
    for s in grads: s.status = "graduated"
    if grads:
        gp = GradePromotion(school_id=sid, academic_year_id=ay.id, from_grade="初三", to_grade="已毕业", graduated_count=len(grads), created_by=current_user.id, status="completed")
        db.add(gp)
    log_audit(db, current_user.id, "CREATE", "grade_promotion", 0, detail=f"升年级: {len(students) if 'students' in dir() else 0}人升级, {len(grads)}人毕业", request=request)
    db.commit(); return {"promoted": len(students) if 'students' in dir() else 0, "graduated": len(grads)}

@router.get("/grade-promotions")
def list_promotions(db:Session=Depends(get_db), current_user:User=Depends(require_login)):
    q = db.query(GradePromotion)
    if current_user.role != "system_admin": q = q.filter(GradePromotion.school_id == current_user.school_id)
    return q.order_by(GradePromotion.created_at.desc()).all()

# System Health + Backup Status
@router.get("/health")
def system_health(db:Session=Depends(get_db), current_user:User=Depends(require_roles("system_admin"))):
    from ..database import DATABASE_URL
    import os
    db_ok = True
    try: db.execute(db.query(School).statement); db_ok = True
    except: db_ok = False
    backup_dir = os.getenv("BACKUP_DIR", "backups")
    backups = []
    if os.path.exists(backup_dir):
        for f in sorted(os.listdir(backup_dir), reverse=True)[:5]:
            fpath = os.path.join(backup_dir, f)
            backups.append({"filename":f, "size":os.path.getsize(fpath)})
    return {"status": "healthy" if db_ok else "degraded", "database": DATABASE_URL[:30]+"...", "db_connected": db_ok, "backup_count": len(backups), "recent_backups": backups, "model_count": len(Base.metadata.tables) if hasattr(__import__("..database",fromlist=['Base']),'Base') else 0}
'''

# Write files
with open("app/routers/office.py", 'w', encoding='utf-8') as f:
    f.write(office_code.lstrip('\n'))
with open("app/routers/school_ops.py", 'w', encoding='utf-8') as f:
    f.write(ops_code.lstrip('\n'))
print("Created office.py + school_ops.py")
