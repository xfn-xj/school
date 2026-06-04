"""作业管理"""
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Homework, HomeworkSubmission, Student, Teacher, Class
from ..schemas import HomeworkCreate, HomeworkResponse, HomeworkSubmissionUpdate, HomeworkSubmissionGrade
from ..permissions import require_login, require_roles, verify_school_access, filter_students_by_user, log_audit
from datetime import datetime, timezone

router = APIRouter(prefix="/api/homework", tags=["作业管理"])

@router.post("", response_model=HomeworkResponse, status_code=201)
def create_homework(data: HomeworkCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    verify_school_access(current_user, data.school_id)
    teacher_id = None
    if current_user.role == "teacher":
        t = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
        if t: teacher_id = t.id
    # 支持多班级：如果传了 class_ids 则为每个班级创建一条作业
    target_classes = data.class_ids if data.class_ids else ([data.class_id] if data.class_id else [])
    if not target_classes: raise HTTPException(422, "请指定至少一个班级")
    first_hw = None
    for cid in target_classes:
        hw = Homework(school_id=data.school_id, class_id=cid, course_id=data.course_id, teacher_id=teacher_id or 0,
                      title=data.title, content=data.content, deadline=data.deadline, attachment_url=data.attachment_url, status="draft")
        db.add(hw); db.flush()
        if first_hw is None: first_hw = hw
        log_audit(db, current_user.id, "CREATE", "homework", hw.id, detail=f"创建作业草稿: {data.title} -> 班级{cid}", request=request)
    db.commit()
    if first_hw: db.refresh(first_hw)
    return first_hw

@router.get("", response_model=list[HomeworkResponse])
def list_homework(class_id: int | None = Query(None), status: str | None = Query(None), db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    q = db.query(Homework)
    if current_user.role != "system_admin": q = q.filter(Homework.school_id == current_user.school_id)
    # 学生只能看到自己班级的作业
    if current_user.role == "student":
        student = db.query(Student).filter(Student.user_id == current_user.id).first()
        if student and student.class_id: q = q.filter(Homework.class_id == student.class_id)
    # 家长只能看到孩子班级的作业
    if current_user.role == "guardian":
        from ..models import StudentGuardian
        child_ids = [r[0] for r in db.query(StudentGuardian.student_id).filter(StudentGuardian.guardian_id == current_user.id).all()]
        child_classes = [r[0] for r in db.query(Student.class_id).filter(Student.id.in_(child_ids)).all()]
        if child_classes: q = q.filter(Homework.class_id.in_(child_classes))
    if class_id: q = q.filter(Homework.class_id == class_id)
    if status: q = q.filter(Homework.status == status)
    return q.order_by(Homework.created_at.desc()).all()

@router.post("/{hw_id}/submit", status_code=201)
def submit_homework(hw_id: int, data: HomeworkSubmissionUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_roles("student"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student: raise HTTPException(403)
    # 验证学生属于该作业的班级
    if hw.class_id and student.class_id != hw.class_id: raise HTTPException(403, "你不在该作业的班级中")
    # 检查是否已有提交，有则更新
    existing = db.query(HomeworkSubmission).filter(HomeworkSubmission.homework_id == hw_id, HomeworkSubmission.student_id == student.id).first()
    if existing:
        existing.content = data.content
        existing.attachment_url = data.attachment_url
        existing.status = "submitted"
        existing.submitted_at = datetime.now(timezone.utc)
        db.commit(); return existing
    sub = HomeworkSubmission(homework_id=hw_id, student_id=student.id, status="submitted", content=data.content, attachment_url=data.attachment_url)
    db.add(sub); db.commit(); db.refresh(sub); return sub

@router.get("/{hw_id}/submissions")
def list_submissions(hw_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    return db.query(HomeworkSubmission).filter(HomeworkSubmission.homework_id == hw_id).all()

@router.get("/{hw_id}", response_model=HomeworkResponse)
def get_homework(hw_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_login)):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    return hw

@router.put("/{hw_id}", response_model=HomeworkResponse)
def update_homework(hw_id: int, data: HomeworkCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    # 教师只能编辑自己发布的作业
    if current_user.role == "teacher":
        teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
        if not teacher or hw.teacher_id != teacher.id: raise HTTPException(403, "仅能编辑自己发布的作业")
    for key, val in data.model_dump(exclude_unset=True).items(): setattr(hw, key, val)
    log_audit(db, current_user.id, "UPDATE", "homework", hw_id, detail=f"编辑作业: {hw.title}", request=request)
    db.commit(); db.refresh(hw); return hw

@router.put("/submissions/{sub_id}")
def grade_submission(sub_id: int, data: HomeworkSubmissionGrade, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    sub = db.get(HomeworkSubmission, sub_id)
    if not sub: raise HTTPException(404)
    hw = db.get(Homework, sub.homework_id)
    if not hw: raise HTTPException(404)
    # 仅该作业的发布教师可以批改
    if current_user.role == "teacher":
        teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
        if not teacher or hw.teacher_id != teacher.id: raise HTTPException(403, "仅该作业的发布教师可以批改")
    if data.score is not None: sub.score = data.score
    if data.feedback is not None: sub.feedback = data.feedback
    sub.status = "graded"
    log_audit(db, current_user.id, "GRADE", "homework_submission", sub_id, detail=f"批改作业: score={data.score}", request=request)
    db.commit(); return sub

@router.post("/{hw_id}/submit-approval")
def submit_for_approval(hw_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    if hw.status != "draft": raise HTTPException(400, "仅草稿状态可提交审批")
    hw.status = "pending"
    log_audit(db, current_user.id, "SUBMIT", "homework", hw_id, detail=f"提交作业审批: {hw.title}", request=request)
    db.commit(); return {"ok": True, "status": "pending"}

@router.post("/{hw_id}/approve")
def approve_homework(hw_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    if hw.status != "pending": raise HTTPException(400, "仅待审批状态可操作")
    hw.status = "approved"
    hw.approver_id = current_user.id
    hw.approved_at = datetime.now(timezone.utc)
    log_audit(db, current_user.id, "APPROVE", "homework", hw_id, detail=f"审批通过作业: {hw.title}", request=request)
    db.commit(); return {"ok": True, "status": "approved"}

@router.post("/{hw_id}/reject")
def reject_homework(hw_id: int, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    if hw.status != "pending": raise HTTPException(400, "仅待审批状态可操作")
    hw.status = "rejected"
    hw.approver_id = current_user.id
    log_audit(db, current_user.id, "REJECT", "homework", hw_id, detail=f"驳回作业: {hw.title}", request=request)
    db.commit(); return {"ok": True, "status": "rejected"}

@router.get("/{hw_id}/stats")
def homework_stats(hw_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher"))):
    hw = db.get(Homework, hw_id)
    if not hw: raise HTTPException(404)
    total = db.query(Student).filter(Student.class_id == hw.class_id, Student.status == "active").count()
    submitted = db.query(HomeworkSubmission).filter(HomeworkSubmission.homework_id == hw_id).count()
    return {"total_students": total, "submitted": submitted, "unsubmitted": total - submitted, "homework_id": hw_id}
