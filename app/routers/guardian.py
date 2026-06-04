"""家长端接口：绑定、查看孩子信息、考勤、请假、成长事件"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..database import get_db
from ..models import (
    User, Student, Class, School, StudentGuardian, Guardian,
    AttendanceRecord, LeaveRequest, GrowthEvent,
)
from ..schemas import (
    GuardianBindingCreate, GuardianBindingResponse, ChildInfo,
    LeaveCreate, LeaveResponse, GrowthEventResponse,
)
from ..permissions import (
    require_login, require_roles, PermissionDenied,
    verify_school_access, log_audit, get_accessible_student_ids,
)

router = APIRouter(prefix="/api/guardian", tags=["家长端"])


def _verify_guardian(user: User):
    """确保当前用户是家长角色"""
    if user.role != "guardian":
        raise PermissionDenied("仅家长可执行此操作")
    return user


def _get_guardian_children_ids(user: User, db: Session) -> list[int]:
    """获取当前家长绑定的孩子 ID 列表"""
    rows = db.query(StudentGuardian.student_id).filter(
        StudentGuardian.guardian_id == user.id
    ).all()
    return [r[0] for r in rows]


def _verify_child_access(user: User, student_id: int, db: Session):
    """验证家长是否有权访问该学生"""
    bound_ids = _get_guardian_children_ids(user, db)
    if student_id not in bound_ids:
        raise PermissionDenied("无权访问该学生信息")


# =================================================================
# 绑定管理（管理员/班主任）
# =================================================================

@router.post("/bindings", response_model=GuardianBindingResponse,
             status_code=status.HTTP_201_CREATED)
def bind_guardian(
    data: GuardianBindingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    guardian_user = db.get(User, data.guardian_user_id)
    if not guardian_user or guardian_user.role != "guardian":
        raise HTTPException(status_code=404, detail="家长用户不存在或角色不正确")

    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    if current_user.role != "system_admin":
        verify_school_access(current_user, student.school_id)

    existing = db.query(StudentGuardian).filter(
        StudentGuardian.guardian_id == data.guardian_user_id,
        StudentGuardian.student_id == data.student_id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="该绑定关系已存在")

    # 创建或更新家长档案
    if data.name:
        gp = db.query(Guardian).filter(Guardian.user_id == data.guardian_user_id).first()
        if gp:
            gp.name = data.name
            if data.phone: gp.phone = data.phone
            if data.relation: gp.relation = data.relation
        else:
            gp = Guardian(
                user_id=data.guardian_user_id,
                name=data.name,
                phone=data.phone,
                relation=data.relation,
            )
            db.add(gp)
        db.flush()

    binding = StudentGuardian(
        guardian_id=data.guardian_user_id,
        student_id=data.student_id,
        is_primary=data.is_primary,
    )
    db.add(binding)
    db.flush()

    # 返回时带上学生姓名和班级
    cls = db.get(Class, student.class_id) if student.class_id else None
    detail = f"绑定家长 {data.guardian_user_id}({data.name or ''}) -> 学生 {student.name}({student.student_no})"
    log_audit(db, current_user.id, "CREATE", "guardian_binding", binding.id,
              detail=detail, request=request)
    db.commit()
    db.refresh(binding)

    # 构造含学生信息的响应
    from ..schemas import GuardianBindingResponse as Resp
    return Resp(
        id=binding.id,
        guardian_user_id=binding.guardian_id,
        student_id=binding.student_id,
        is_primary=binding.is_primary,
        student_name=student.name,
        student_no=student.student_no,
        class_name=f"{cls.grade}{cls.name}" if cls else None,
    )


# =================================================================
# 修改绑定关系（管理员用）
# =================================================================

@router.put("/bindings/{binding_id}")
def update_binding(
    binding_id: int,
    data: GuardianBindingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    binding = db.get(StudentGuardian, binding_id)
    if not binding:
        raise HTTPException(404, "绑定关系不存在")

    # 更新学生
    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(404, "学生不存在")
    binding.student_id = data.student_id

    # 更新家长档案
    if data.name:
        gp = db.query(Guardian).filter(Guardian.user_id == binding.guardian_id).first()
        if gp:
            gp.name = data.name
            if data.phone is not None: gp.phone = data.phone
            if data.relation is not None: gp.relation = data.relation
        else:
            db.add(Guardian(user_id=binding.guardian_id, name=data.name, phone=data.phone, relation=data.relation))

    binding.is_primary = data.is_primary
    log_audit(db, current_user.id, "UPDATE", "guardian_binding", binding_id,
              detail=f"修改绑定: 家长{binding.guardian_id} -> 学生{data.student_id}", request=request)
    db.commit()
    db.refresh(binding)

    cls = db.get(Class, student.class_id) if student.class_id else None
    return {
        "id": binding.id, "guardian_user_id": binding.guardian_id,
        "student_id": binding.student_id, "is_primary": binding.is_primary,
        "student_name": student.name, "student_no": student.student_no,
        "class_name": f"{cls.grade}{cls.name}" if cls else None,
    }


@router.delete("/bindings/{binding_id}", status_code=204)
def delete_binding(
    binding_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    binding = db.get(StudentGuardian, binding_id)
    if not binding:
        raise HTTPException(404, "绑定关系不存在")
    log_audit(db, current_user.id, "DELETE", "guardian_binding", binding_id,
              detail=f"删除绑定: 家长{binding.guardian_id} -> 学生{binding.student_id}", request=request)
    db.delete(binding)
    db.commit()


# =================================================================
# 家长列表（含绑定学生信息，管理员用）
# =================================================================

@router.get("/list")
def list_guardians(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    """返回所有家长账号及绑定的学生信息"""
    from sqlalchemy import or_
    guardians = db.query(User).filter(
        User.role == "guardian",
        or_(User.school_id == current_user.school_id, current_user.role == "system_admin")
    ).all()
    result = []
    for g in guardians:
        gp = db.query(Guardian).filter(Guardian.user_id == g.id).first()
        bindings = db.query(StudentGuardian).filter(StudentGuardian.guardian_id == g.id).all()
        students_info = []
        for b in bindings:
            stu = db.get(Student, b.student_id)
            if stu:
                cls = db.get(Class, stu.class_id) if stu.class_id else None
                students_info.append({
                    "binding_id": b.id,
                    "student_id": stu.id,
                    "student_name": stu.name,
                    "student_no": stu.student_no,
                    "class_name": f"{cls.grade}{cls.name}" if cls else None,
                })
        result.append({
            "user_id": g.id,
            "username": g.username,
            "guardian_name": gp.name if gp else "",
            "phone": gp.phone if gp else "",
            "relation": gp.relation if gp else "",
            "is_active": g.is_active,
            "students": students_info,
        })
    return result


# =================================================================
# 我的孩子列表
# =================================================================

@router.get("/my-children", response_model=list[ChildInfo])
def my_children(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    rows = db.query(
        StudentGuardian, Student, Class, School, Guardian
    ).join(
        Student, StudentGuardian.student_id == Student.id
    ).join(
        Class, Student.class_id == Class.id, isouter=True
    ).join(
        School, Student.school_id == School.id, isouter=True
    ).join(
        Guardian, Guardian.user_id == current_user.id, isouter=True
    ).filter(
        StudentGuardian.guardian_id == current_user.id
    ).all()

    result = []
    for sg, stu, cls, sch, gua in rows:
        result.append(ChildInfo(
            student_id=stu.id,
            name=stu.name,
            student_no=stu.student_no,
            gender=stu.gender,
            class_name=f"{cls.grade}{cls.name}" if cls else None,
            grade=cls.grade if cls else None,
            school_name=sch.name if sch else None,
            relation=gua.relation if gua else None,
        ))
    return result


# =================================================================
# 孩子基本信息
# =================================================================

@router.get("/children/{student_id}/profile")
def child_profile(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    _verify_child_access(current_user, student_id, db)
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    class_ = db.get(Class, student.class_id) if student.class_id else None
    school = db.get(School, student.school_id) if student.school_id else None
    guardian_rel = db.query(Guardian).filter(
        Guardian.user_id == current_user.id
    ).first()

    return {
        "student_id": student.id,
        "name": student.name,
        "student_no": student.student_no,
        "gender": student.gender,
        "birth_date": student.birth_date,
        "status": student.status,
        "class_name": f"{class_.grade}{class_.name}" if class_ else None,
        "grade": class_.grade if class_ else None,
        "school_name": school.name if school else None,
        "relation": guardian_rel.relation if guardian_rel else None,
    }


# =================================================================
# 孩子考勤记录
# =================================================================

@router.get("/children/{student_id}/attendance")
def child_attendance(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    _verify_child_access(current_user, student_id, db)
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.student_id == student_id
    ).order_by(AttendanceRecord.date.desc()).limit(30).all()

    return [
        {
            "id": r.id,
            "date": r.date,
            "period": r.period,
            "status": r.status,
            "remark": r.remark,
        }
        for r in records
    ]


# =================================================================
# 孩子请假记录
# =================================================================

@router.get("/children/{student_id}/leave-requests")
def child_leave_requests(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    _verify_child_access(current_user, student_id, db)
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    records = db.query(LeaveRequest).filter(
        LeaveRequest.student_id == student_id
    ).order_by(LeaveRequest.created_at.desc()).limit(20).all()

    return [
        {
            "id": r.id,
            "start_time": r.start_time,
            "end_time": r.end_time,
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in records
    ]


# =================================================================
# 孩子成长事件
# =================================================================

@router.get("/children/{student_id}/growth-events")
def child_growth_events(
    student_id: int,
    category: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    _verify_child_access(current_user, student_id, db)
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    query = db.query(GrowthEvent).filter(
        GrowthEvent.student_id == student_id
    )
    if category:
        query = query.filter(GrowthEvent.category == category)
    records = query.order_by(GrowthEvent.created_at.desc()).all()
    return records


# =================================================================
# 家长替孩子提交请假
# =================================================================

@router.post("/children/{student_id}/leave-requests",
             response_model=LeaveResponse, status_code=status.HTTP_201_CREATED)
def guardian_create_leave(
    student_id: int,
    data: LeaveCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("guardian")),
):
    _verify_child_access(current_user, student_id, db)
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="学生不存在")

    leave = LeaveRequest(
        student_id=student_id,
        guardian_id=current_user.id,
        start_time=data.start_time,
        end_time=data.end_time,
        reason=data.reason,
    )
    db.add(leave)
    db.flush()
    log_audit(db, current_user.id, "CREATE", "leave", leave.id,
              detail=f"家长代请假: student={student_id}", request=request)
    db.commit()
    db.refresh(leave)
    return leave
