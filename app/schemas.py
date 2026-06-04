from datetime import date, datetime
from pydantic import BaseModel


# ====== Auth ======
class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserInfo"


class UserInfo(BaseModel):
    id: int
    username: str
    role: str
    school_id: int | None
    is_active: bool

    model_config = {"from_attributes": True}


# ====== School ======
class SchoolBase(BaseModel):
    name: str
    province: str | None = None
    city: str | None = None
    district: str | None = None
    type: str | None = None


class SchoolCreate(SchoolBase):
    pass


class SchoolUpdate(SchoolBase):
    name: str | None = None


class SchoolResponse(SchoolBase):
    id: int
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ====== Class ======
class ClassBase(BaseModel):
    school_id: int
    grade: str
    name: str
    head_teacher_id: int | None = None
    academic_year: str | None = None


class ClassCreate(ClassBase):
    pass


class ClassUpdate(BaseModel):
    grade: str | None = None
    name: str | None = None
    head_teacher_id: int | None = None
    academic_year: str | None = None


class ClassResponse(ClassBase):
    id: int
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ====== Student ======
class StudentBase(BaseModel):
    school_id: int
    class_id: int | None = None
    name: str
    gender: str | None = None
    student_no: str
    birth_date: date | None = None
    status: str = "active"


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    class_id: int | None = None
    name: str | None = None
    gender: str | None = None
    student_no: str | None = None
    birth_date: date | None = None
    status: str | None = None


class StudentResponse(StudentBase):
    id: int
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ====== Teacher ======
class TeacherBase(BaseModel):
    school_id: int
    user_id: int | None = None
    name: str
    subject: str | None = None
    title: str | None = None
    phone: str | None = None


class TeacherCreate(TeacherBase):
    pass


class TeacherUpdate(BaseModel):
    name: str | None = None
    subject: str | None = None
    title: str | None = None
    phone: str | None = None


class TeacherResponse(TeacherBase):
    id: int
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ====== Attendance ======
class AttendanceCreate(BaseModel):
    student_id: int
    class_id: int | None = None
    date: date
    period: str = "morning"
    status: str  # normal/late/absent/early_leave
    source: str = "manual"
    remark: str | None = None


class AttendanceRecordResponse(BaseModel):
    id: int
    student_id: int
    class_id: int | None
    date: date
    period: str
    status: str
    source: str
    remark: str | None
    created_by: int | None
    created_at: datetime | None

    model_config = {"from_attributes": True}


class AttendanceQuery(BaseModel):
    class_id: int | None = None
    student_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None


# ====== Leave ======
class LeaveCreate(BaseModel):
    student_id: int
    guardian_id: int | None = None
    start_time: datetime
    end_time: datetime
    reason: str


class LeaveApprove(BaseModel):
    action: str  # approve / reject
    comment: str | None = None


class LeaveResponse(BaseModel):
    id: int
    student_id: int
    guardian_id: int | None
    start_time: datetime
    end_time: datetime
    reason: str
    status: str
    approver_id: int | None
    created_at: datetime | None

    model_config = {"from_attributes": True}


# ====== Guardian ======
class GuardianCreate(BaseModel):
    user_id: int
    name: str
    phone: str | None = None
    relation: str | None = None


class GuardianResponse(BaseModel):
    id: int
    user_id: int
    name: str
    phone: str | None
    relation: str | None
    created_at: datetime | None
    model_config = {"from_attributes": True}


class GuardianBindingCreate(BaseModel):
    guardian_user_id: int | None = None
    student_id: int
    is_primary: bool = True
    name: str | None = None
    phone: str | None = None
    relation: str | None = None


class GuardianBindingResponse(BaseModel):
    id: int
    guardian_user_id: int
    student_id: int
    is_primary: bool
    student_name: str | None = None
    student_no: str | None = None
    class_name: str | None = None
    model_config = {"from_attributes": True}


class ChildInfo(BaseModel):
    student_id: int
    name: str
    student_no: str
    gender: str | None
    class_name: str | None
    grade: str | None
    school_name: str | None
    relation: str | None
    model_config = {"from_attributes": True}


# ====== Notice ======
class NoticeCreate(BaseModel):
    school_id: int
    title: str
    content: str
    target_type: str = "school"  # school / grade / class / student
    target_id: int | None = None
    attachment_url: str | None = None


class NoticeResponse(BaseModel):
    id: int
    school_id: int
    title: str
    content: str
    target_type: str
    target_id: int | None
    attachment_url: str | None
    created_by: int
    created_at: datetime | None
    model_config = {"from_attributes": True}


class NoticeConfirmResponse(BaseModel):
    id: int
    notice_id: int
    user_id: int
    status: str
    confirmed_at: datetime | None
    model_config = {"from_attributes": True}


class NoticeReceiptStats(BaseModel):
    total_target: int = 0
    read_count: int = 0
    confirmed_count: int = 0
    unconfirmed_list: list[dict] = []


# ====== WorkOrder ======
class WorkOrderResponse(BaseModel):
    id: int
    school_id: int
    type: str
    title: str
    description: str | None
    status: str
    priority: str
    owner_id: int | None
    deadline: datetime | None
    created_at: datetime | None
    model_config = {"from_attributes": True}


# ====== Attendance Batch ======
class AttendanceBatchItem(BaseModel):
    student_id: int
    status: str  # present / late / absent / leave / sick
    remark: str | None = None


class AttendanceBatchCreate(BaseModel):
    class_id: int
    date: date
    period: str = "morning"
    records: list[AttendanceBatchItem]


# ====== Grade ======
class GradeCreate(BaseModel):
    student_id: int
    course: str
    exam_name: str
    score: float
    full_score: float = 100.0
    exam_date: date
    remark: str | None = None


class GradeResponse(BaseModel):
    id: int
    student_id: int
    course: str
    exam_name: str
    score: float
    full_score: float
    exam_date: date
    teacher_id: int | None
    remark: str | None
    created_at: datetime | None
    model_config = {"from_attributes": True}


class GradeTrendPoint(BaseModel):
    exam_name: str
    exam_date: date
    score: float
    full_score: float


class GradeTrendResponse(BaseModel):
    student_id: int
    course: str
    records: list[GradeTrendPoint]
    trend: str = "stable"  # improving / declining / stable
    average_score: float = 0


# ====== GrowthEvent Update ======
class GrowthEventCreate(BaseModel):
    student_id: int
    category: str  # moral / academic / sports / art / labor / reading / practice
    title: str
    description: str | None = None
    teacher_notes: str | None = None
    evidence_url: str | None = None


_G_VALID_CATEGORIES = {"moral", "academic", "sports", "art", "labor", "reading", "practice"}


class GrowthEventUpdate(BaseModel):
    category: str | None = None
    title: str | None = None
    description: str | None = None
    teacher_notes: str | None = None
    evidence_url: str | None = None


class GrowthEventResponse(BaseModel):
    id: int
    student_id: int
    category: str
    title: str
    description: str | None
    teacher_notes: str | None
    evidence_url: str | None
    created_by: int
    created_at: datetime | None
    model_config = {"from_attributes": True}


# ====== Growth Report ======
class GrowthReportResponse(BaseModel):
    student_id: int
    student_name: str
    class_name: str | None
    period: str
    events: list[GrowthEventResponse] = []
    event_summary: dict = {}
    teacher_comment: str | None = None


# ====== AI Comment ======
class AICommentRequest(BaseModel):
    student_id: int
    teacher_notes: str | None = None
    course: str | None = None  # 可选，只看某科成绩


class AICommentResponse(BaseModel):
    student_name: str
    comment: str
    disclaimer: str = "（AI 草稿，需教师确认后发布）"


# ====== Risk Alert ======
class RiskAlertCreate(BaseModel):
    school_id: int
    risk_type: str  # attendance_absent / bullying_report / health_issue / ...
    title: str
    description: str | None = None
    severity: str = "medium"
    student_id: int | None = None
    is_anonymous: bool = False


class RiskAlertResponse(BaseModel):
    id: int
    school_id: int
    risk_type: str
    title: str
    description: str | None
    severity: str
    status: str
    reporter_id: int | None
    reporter_role: str | None
    is_anonymous: bool
    student_id: int | None
    assignee_id: int | None
    resolution: str | None
    closed_at: datetime | None
    created_at: datetime | None
    updated_at: datetime | None
    model_config = {"from_attributes": True}


class RiskAlertAssign(BaseModel):
    assignee_id: int
    comment: str | None = None


class RiskAlertProcess(BaseModel):
    action: str  # assign / process / resolve / close / reopen
    comment: str | None = None
    resolution: str | None = None
    assignee_id: int | None = None


class WorkOrderLogResponse(BaseModel):
    id: int
    work_order_id: int | None
    risk_alert_id: int | None
    operator_id: int
    action: str
    comment: str | None
    created_at: datetime | None
    model_config = {"from_attributes": True}


RISK_TYPES = {
    "attendance_absent", "bullying_report", "health_issue",
    "psychological_care", "safety_incident", "device_hazard", "family_support",
}


# ====== Course & Schedule ======
class CourseCreate(BaseModel):
    school_id: int; name: str; code: str | None = None; description: str | None = None
class CourseResponse(BaseModel):
    id: int; school_id: int; name: str; code: str | None; description: str | None; created_at: datetime | None
    model_config = {'from_attributes': True}

class ScheduleCreate(BaseModel):
    school_id: int; class_id: int; course_id: int; teacher_id: int
    day_of_week: int; period_number: int; week_type: str = 'all'
    semester: str | None = None; academic_year: str | None = None
class ScheduleResponse(BaseModel):
    id: int; school_id: int; class_id: int; course_id: int; teacher_id: int
    day_of_week: int; period_number: int; week_type: str
    semester: str | None; academic_year: str | None; created_at: datetime | None
    model_config = {'from_attributes': True}

class ScheduleChangeCreate(BaseModel):
    schedule_id: int | None = None; original_date: date; original_period: int
    original_teacher_id: int; new_date: date | None = None; new_period: int | None = None
    new_teacher_id: int | None = None; reason: str

# ====== Homework ======
class HomeworkCreate(BaseModel):
    school_id: int; class_ids: list[int] = []; course_id: int; title: str
    content: str | None = None; deadline: datetime | None = None; attachment_url: str | None = None
    class_id: int | None = None  # 向后兼容
class HomeworkResponse(BaseModel):
    id: int; school_id: int; class_id: int; course_id: int; teacher_id: int
    title: str; content: str | None; deadline: datetime | None; attachment_url: str | None
    status: str = "draft"; approver_id: int | None = None; approved_at: datetime | None = None
    created_at: datetime | None
    model_config = {'from_attributes': True}

class HomeworkSubmissionUpdate(BaseModel):
    status: str = 'submitted'; content: str | None = None; attachment_url: str | None = None

class HomeworkSubmissionGrade(BaseModel):
    score: float | None = None; feedback: str | None = None

# ====== Club ======
class ClubCreate(BaseModel):
    school_id: int; name: str; description: str | None = None
    teacher_id: int; max_students: int | None = None; schedule_info: str | None = None
class ClubResponse(BaseModel):
    id: int; school_id: int; name: str; description: str | None
    teacher_id: int; max_students: int | None; schedule_info: str | None; status: str; created_at: datetime | None
    model_config = {'from_attributes': True}

class ClubRegistrationCreate(BaseModel):
    club_id: int; student_id: int; guardian_id: int | None = None

class ClubAttendanceCreate(BaseModel):
    club_id: int; student_id: int; date: date; status: str = 'present'

class ClubFeedbackCreate(BaseModel):
    club_id: int; student_id: int; content: str | None = None; rating: int | None = None

# ====== Privacy ======
class PrivacyConsentCreate(BaseModel):
    student_id: int; guardian_id: int; consent_type: str; is_consented: bool = True
class PrivacyConsentResponse(BaseModel):
    id: int; school_id: int; student_id: int; guardian_id: int
    consent_type: str; is_consented: bool; consented_at: datetime | None; created_at: datetime | None
    model_config = {'from_attributes': True}

class DataAccessApprovalCreate(BaseModel):
    resource_type: str; resource_id: int | None = None; reason: str
class DataAccessApprovalResponse(BaseModel):
    id: int; school_id: int; requester_id: int; approver_id: int | None
    resource_type: str; resource_id: int | None; reason: str; status: str; created_at: datetime | None
    model_config = {'from_attributes': True}

class DataExportApprovalCreate(BaseModel):
    data_scope: str; reason: str
