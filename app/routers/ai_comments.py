"""
AI 评语草稿生成（本地规则引擎）

规则:
  1. 根据成绩趋势、成长事件、教师备注生成评语
  2. 输出标注 "AI 草稿，需教师确认"
  3. 不出现负面标签
  4. 不进行心理诊断
  5. 纯本地规则，不调用外部 API
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, Student, GradeRecord, GrowthEvent, Class
from ..schemas import AICommentRequest, AICommentResponse
from ..permissions import (
    require_roles, verify_student_access,
)

router = APIRouter(prefix="/api/ai", tags=["AI 评语"])

CATEGORY_LABELS = {
    "moral": "思想品德", "academic": "学业", "sports": "体育",
    "art": "美育", "labor": "劳动", "reading": "阅读", "practice": "社会实践",
}

POSITIVE_ADJECTIVES = [
    "认真", "积极", "努力", "踏实", "主动", "专注", "细致",
    "乐于思考", "善于合作", "有责任心", "有上进心", "有创造力",
]


def _generate_comment(student_name: str, grades: list, events: list,
                       teacher_notes: str | None, course: str | None) -> str:
    """基于规则生成学生评语草稿"""
    parts = []

    # 1. 开头
    parts.append(f"{student_name}同学：")

    # 2. 整体评价
    if teacher_notes:
        parts.append(f"老师对你的评价是：{teacher_notes}。")

    # 3. 成绩评述
    if grades:
        scores = [g.score for g in grades]
        avg = sum(scores) / len(scores)
        pct = avg / (grades[0].full_score or 100) * 100
        subject = course or "学业"

        if pct >= 90:
            parts.append(f"在{subject}方面，你表现非常优秀，成绩稳定在较高水平，值得肯定。")
        elif pct >= 75:
            parts.append(f"在{subject}方面，你表现良好，基础知识掌握扎实，继续保持！")
        elif pct >= 60:
            parts.append(f"在{subject}方面，你有一定基础，还有提升空间，相信通过努力可以取得更大进步。")
        else:
            parts.append(f"在{subject}方面，你已经迈出了学习的第一步，每天进步一点点，老师期待你的突破。")

        # 趋势
        if len(scores) >= 3:
            recent = scores[-3:]
            if recent[-1] > recent[0] * 1.05:
                parts.append("最近几次成绩呈上升趋势，你的努力看到了回报，继续加油！")
            elif recent[-1] < recent[0] * 0.95:
                parts.append("最近成绩有所波动，这是调整学习方法的好时机，相信你可以找到适合自己的节奏。")

    # 4. 成长事件
    if events:
        categories_used = set()
        for e in events:
            if e.category not in categories_used:
                categories_used.add(e.category)
                label = CATEGORY_LABELS.get(e.category, e.category)
                if e.title:
                    parts.append(f"在{label}方面，你参与了「{e.title}」活动，表现积极。")

    # 5. 期望
    import random
    adj = random.choice(POSITIVE_ADJECTIVES)
    parts.append(f"新学期，希望你继续保持{adj}的学习态度，在各方面取得更大进步！")

    comment = " ".join(parts)
    return comment


@router.post("/student-comment", response_model=AICommentResponse)
def generate_comment(
    data: AICommentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("system_admin", "school_admin", "teacher")),
):
    student = db.get(Student, data.student_id)
    if not student:
        raise HTTPException(404, "学生不存在")

    if current_user.role not in ("system_admin", "school_admin"):
        verify_student_access(current_user, student, db)

    # 获取成绩
    grade_query = db.query(GradeRecord).filter(
        GradeRecord.student_id == data.student_id,
    )
    if data.course:
        grade_query = grade_query.filter(GradeRecord.course == data.course)
    grades = grade_query.order_by(GradeRecord.exam_date.desc()).limit(10).all()

    # 获取成长事件
    events = db.query(GrowthEvent).filter(
        GrowthEvent.student_id == data.student_id,
    ).order_by(GrowthEvent.created_at.desc()).limit(20).all()

    comment = _generate_comment(
        student.name, grades, events,
        data.teacher_notes, data.course,
    )

    return AICommentResponse(
        student_name=student.name,
        comment=comment,
    )
