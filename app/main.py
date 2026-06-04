import os
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import User
from .permissions import require_roles
from .routers import (
    auth, schools, classes, students, teachers, attendance, leave,
    guardian, notices, grades, growth, ai_comments, risk,
    courses, homework, dashboard, clubs, privacy, excel, advanced, copilot,
    attachments, academic, approvals, messages, maintenance, duty, backup, recycle,
    office, school_ops, workbench, reports,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="慧育校园 HYCAMPUS",
    description="中小学师生管理系统 API",
    version="1.0.0",
)

_cors_origins = os.getenv("CORS_ORIGINS", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins.split(",") if _cors_origins != "*" else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(schools.router)
app.include_router(classes.router)
app.include_router(students.router)
app.include_router(teachers.router)
app.include_router(attendance.router)
app.include_router(leave.router)
app.include_router(guardian.router)
app.include_router(notices.router)
app.include_router(grades.router)
app.include_router(growth.router)
app.include_router(ai_comments.router)
app.include_router(risk.router)
app.include_router(courses.router)
app.include_router(homework.router)
app.include_router(dashboard.router)
app.include_router(clubs.router)
app.include_router(privacy.router)
app.include_router(excel.router)
app.include_router(advanced.router)
app.include_router(copilot.router)
app.include_router(attachments.router)
app.include_router(academic.router)
app.include_router(approvals.router)
app.include_router(messages.router)
app.include_router(maintenance.router)
app.include_router(duty.router)
app.include_router(backup.router)
app.include_router(recycle.router)
app.include_router(office.router)
app.include_router(school_ops.router)
app.include_router(workbench.router)
app.include_router(reports.router)


@app.get("/api/audit-logs")
def audit_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin")),
):
    from .models import AuditLog
    q = db.query(AuditLog)
    if current_user.role != "system_admin":
        q = q.filter(AuditLog.user_id.in_(
            db.query(User.id).filter(User.school_id == current_user.school_id)
        ))
    return q.order_by(AuditLog.created_at.desc()).limit(200).all()


@app.get("/")
def root():
    return {
        "name": "慧育校园 HYCAMPUS",
        "version": "1.0.0",
        "docs": "/docs",
    }
