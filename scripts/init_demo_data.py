"""
演示数据初始化脚本

运行方式:
    python -m scripts.init_demo_data

功能:
    - 创建 1 所示例学校
    - 创建 3 个年级、6 个班级
    - 创建校长、教务管理员、班主任、任课教师、心理教师账号
    - 创建 40 名学生（含学生登录账号）和 40 位家长
    - 每个学生绑定一位家长
    - 设定任课教师的任教班级（TeacherClass）
    - 创建心理关怀记录
    - 支持重复执行（检测到数据已存在则跳过）
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, engine, SessionLocal
from app.models import (
    School, User, Class, Student, Teacher, StudentGuardian,
    TeacherClass, PsychologicalRecord, SupportPlan, InterventionRecord,
    ConsentRecord, SensitiveAccessLog,
)
from app.auth import hash_password

SCHOOL_NAME = "慧育实验中学"


def create_school(db):
    school = db.query(School).filter(School.name == SCHOOL_NAME).first()
    if school:
        return school
    school = School(
        name=SCHOOL_NAME,
        province="广东省",
        city="广州市",
        district="天河区",
        type="初中",
    )
    db.add(school)
    db.flush()
    return school


def create_users(db, school):
    """创建所有用户账号，返回 (user_list, teacher_list_for_config)"""
    users_data = []
    password = "Test@123456"

    # --- 超级管理员 ---
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        admin = User(username="admin", password_hash=hash_password("Admin@123456"), role="system_admin")
        db.add(admin); db.flush()

    # --- 学校管理层 ---
    for u in [("principal", "school_admin", "刘校长"),
              ("academic_admin", "school_admin", "陈主任")]:
        users_data.append({"username": u[0], "role": u[1], "realname": u[2]})

    # --- 6 位班主任（3年级×2班） ---
    for uname, realname in [("headteacher_zhang", "张老师"), ("headteacher_li", "李老师"),
                             ("headteacher_wang", "王老师"), ("headteacher_zhao", "赵老师"),
                             ("headteacher_sun", "孙老师"), ("headteacher_zhou", "周老师")]:
        users_data.append({"username": uname, "role": "teacher", "realname": realname})

    # --- 8 位任课教师 ---
    for uname, realname in [("teacher_wu", "吴老师"), ("teacher_liu", "刘老师"),
                             ("teacher_chen", "陈老师"), ("teacher_yang", "杨老师"),
                             ("teacher_huang", "黄老师"), ("teacher_zhou", "周老师"),
                             ("teacher_xu", "许老师"), ("teacher_lin", "林老师")]:
        users_data.append({"username": uname, "role": "teacher", "realname": realname})

    # --- 心理教师 ---
    users_data.append({"username": "psych_teacher", "role": "psychology_teacher", "realname": "林老师"})

    created = []
    for u in users_data:
        user = User(
            username=u["username"],
            password_hash=hash_password(password),
            role=u["role"],
            school_id=school.id,
        )
        db.add(user)
        db.flush()
        created.append({**u, "user_obj": user})
    return created


def create_teachers(db, school, user_list):
    """创建教师档案（班主任 + 任课教师 + 心理教师）"""
    user_map = {u["username"]: u["user_obj"] for u in user_list}
    teacher_configs = [
        ("headteacher_zhang", "语文", "高级教师", "13800001001"),
        ("headteacher_li",    "数学", "高级教师", "13800001002"),
        ("headteacher_wang",  "英语", "一级教师", "13800001003"),
        ("headteacher_zhao",  "数学", "一级教师", "13800001004"),
        ("headteacher_sun",   "物理", "一级教师", "13800001005"),
        ("headteacher_zhou",  "化学", "一级教师", "13800001006"),
        ("teacher_wu",  "英语", "二级教师", "13800001005"),
        ("teacher_liu", "物理", "一级教师", "13800001006"),
        ("teacher_chen","化学", "二级教师", "13800001007"),
        ("teacher_yang","历史", "二级教师", "13800001008"),
        ("teacher_huang","地理","一级教师", "13800001009"),
        ("teacher_zhou","生物", "二级教师", "13800001010"),
        ("teacher_xu",  "政治", "一级教师", "13800001011"),
        ("teacher_lin", "体育", "二级教师", "13800001012"),
        ("psych_teacher", "心理", "一级教师", "13800001013"),
    ]
    teachers = []
    for uname, subject, title, phone in teacher_configs:
        user_obj = user_map[uname]
        display_name = {
            "headteacher_zhang": "张老师", "headteacher_li": "李老师",
            "headteacher_wang": "王老师", "headteacher_zhao": "赵老师",
            "headteacher_sun": "孙老师", "headteacher_zhou": "周老师",
            "teacher_wu": "吴老师", "teacher_liu": "刘老师",
            "teacher_chen": "陈老师", "teacher_yang": "杨老师",
            "teacher_huang": "黄老师", "teacher_zhou": "周老师",
            "teacher_xu": "许老师", "teacher_lin": "林老师",
            "psych_teacher": "林心理老师",
        }[uname]
        teacher = Teacher(
            school_id=school.id,
            user_id=user_obj.id,
            name=display_name,
            subject=subject,
            title=title,
            phone=phone,
        )
        db.add(teacher)
        db.flush()
        teachers.append(teacher)
    return teachers


def create_classes(db, school, teachers):
    """创建班级，班主任绑定。teachers 前 6 位是班主任"""
    classes_data = [
        {"grade": "初一", "name": "1班", "head_teacher_id": teachers[0].id},
        {"grade": "初一", "name": "2班", "head_teacher_id": teachers[1].id},
        {"grade": "初二", "name": "1班", "head_teacher_id": teachers[2].id},
        {"grade": "初二", "name": "2班", "head_teacher_id": teachers[3].id},
        {"grade": "初三", "name": "1班", "head_teacher_id": teachers[4].id},
        {"grade": "初三", "name": "2班", "head_teacher_id": teachers[5].id},
    ]
    classes = []
    for c in classes_data:
        class_ = Class(
            school_id=school.id,
            grade=c["grade"],
            name=c["name"],
            head_teacher_id=c["head_teacher_id"],
            academic_year="2025-2026",
        )
        db.add(class_)
        db.flush()
        classes.append(class_)
    return classes


def create_teacher_classes(db, classes, teachers):
    """设定任课教师任教班级"""
    # teachers 索引: 0-5=headteacher, 6=wu,7=liu,8=chen,9=yang,10=huang,11=zhou,12=xu,13=lin,14=psych
    # class 索引: 0=初一1, 1=初一2, 2=初二1, 3=初二2, 4=初三1, 5=初三2
    mappings = [
        # (teacher_index, [class_indices])
        (6,  [0, 1, 2, 3, 4, 5]),  # teacher_wu 英语 -> 所有班
        (7,  [2, 3, 4, 5]),         # teacher_liu 物理 -> 初二、初三
        (8,  [4, 5]),                # teacher_chen 化学 -> 初三
        (9,  [0, 1, 2, 3, 4, 5]),  # teacher_yang 历史 -> 所有班
        (10, [2, 3]),               # teacher_huang 地理 -> 初二
        (11, [2, 3]),               # teacher_zhou 生物 -> 初二
        (12, [0, 1, 2, 3, 4, 5]),  # teacher_xu 政治 -> 所有班
        (13, [0, 1, 2, 3, 4, 5]),  # teacher_lin 体育 -> 所有班
    ]
    for ti, cis in mappings:
        for ci in cis:
            tc = TeacherClass(teacher_id=teachers[ti].id, class_id=classes[ci].id)
            db.add(tc)


def create_students_and_guardians(db, school, classes):
    """创建 40 名学生账号 + 学生本人登录账号 + 家长账号 + 绑定"""
    students_data = [
        # 初一1班（20人）
        [("张明","男"),("李华","女"),("王强","男"),("赵伟","男"),("刘芳","女"),
         ("陈娜","女"),("杨敏","女"),("黄静","女"),("周磊","男"),("吴洋","男"),
         ("孙浩","男"),("朱琳","女"),("马超","男"),("胡婷","女"),("郭峰","男"),
         ("林雪","女"),("何涛","男"),("高远","男"),("罗琴","女"),("梁宇","男")],
        # 初一2班（20人）
        [("张晨","男"),("李曦","女"),("王宇","男"),("赵轩","男"),("刘涵","女"),
         ("陈彤","女"),("杨琳","女"),("黄博","男"),("周文","女"),("吴婷","女"),
         ("郑浩","男"),("冯雪","女"),("程龙","男"),("曹颖","女"),("彭涛","男"),
         ("田甜","女"),("谭杰","男"),("邓超","男"),("崔敏","女"),("任浩","男")],
        # 初二1班（20人）
        [("张伟","男"),("李芳","女"),("王娜","女"),("赵敏","女"),("刘静","女"),
         ("陈强","男"),("杨洋","男"),("黄明","男"),("周华","女"),("吴磊","男"),
         ("徐凯","男"),("孙莉","女"),("朱峰","男"),("马丽","女"),("胡军","男"),
         ("郭娟","女"),("林涛","男"),("何晶","女"),("高翔","男"),("罗敏","女")],
        # 初二2班（20人）
        [("张轩","男"),("李涵","女"),("王彤","女"),("赵琳","女"),("刘博","男"),
         ("陈文","男"),("杨婷","女"),("黄晨","男"),("周曦","女"),("吴宇","男"),
         ("许强","男"),("肖婷","女"),("宋磊","男"),("邹丽","女"),("范杰","男"),
         ("侯丹","女"),("邱浩","男"),("廖洋","男"),("龚雪","女"),("谢宇","男")],
        # 初三1班（20人）
        [("郑凯","男"),("冯敏","女"),("程浩","男"),("曹雪","女"),("彭娟","女"),
         ("田杰","男"),("谭欣","女"),("邓婷","女"),("崔浩","男"),("任雪","女"),
         ("钟磊","男"),("邵琳","女"),("万超","男"),("常丽","女"),("武峰","男"),
         ("乔娜","女"),("贺涛","男"),("顾晶","女"),("沈翔","男"),("金敏","女")],
        # 初三2班（20人）
        [("魏轩","男"),("苏涵","女"),("潘彤","女"),("戴琳","女"),("范博","男"),
         ("方文","男"),("石婷","女"),("姚晨","男"),("谭曦","女"),("贾宇","男"),
         ("蔡强","男"),("叶婷","女"),("阎磊","男"),("余丽","女"),("姜杰","男"),
         ("潘丹","女"),("魏浩","男"),("苏洋","男"),("卢雪","女"),("范宇","男")],
    ]
    password = "Test@123456"
    student_no_start = 2025101
    count = 0
    students = []
    parent_users = []

    for ci, (class_students, class_obj) in enumerate(zip(students_data, classes)):
        for sname, sgender in class_students:
            sid = student_no_start + count

            # 学生登录账号
            student_user = User(
                username=f"student_{sname}",
                password_hash=hash_password(password),
                role="student",
                school_id=school.id,
            )
            db.add(student_user)
            db.flush()

            # 学生档案
            student = Student(
                school_id=school.id,
                class_id=class_obj.id,
                user_id=student_user.id,
                name=sname,
                gender=sgender,
                student_no=str(sid),
            )
            db.add(student)
            db.flush()
            students.append(student)

            # 家长账号
            parent_user = User(
                username=f"guardian_{sname}",
                password_hash=hash_password(password),
                role="guardian",
                school_id=school.id,
            )
            db.add(parent_user)
            db.flush()
            parent_users.append(parent_user)

            # 绑定学生-家长
            sg = StudentGuardian(
                student_id=student.id,
                guardian_id=parent_user.id,
                is_primary=True,
            )
            db.add(sg)
            count += 1

    return students, parent_users


def create_psychological_records(db, students, teachers):
    """心理教师为部分学生创建心理关怀记录"""
    psych_teacher = [t for t in teachers if t.subject == "心理"][0]
    # 选 6 个学生创建记录
    for i in [0, 5, 10, 15, 20, 25]:
        if i < len(students):
            record = PsychologicalRecord(
                student_id=students[i].id,
                teacher_id=psych_teacher.id,
                content=f"定期心理关怀访谈 - {students[i].name}",
                is_authorized=True,
            )
            db.add(record)
    db.flush()


def create_additional_demo_data(db, school, students, teachers, classes, users):
    """创建考勤、请假、成绩、通知、课表、社团等业务演示数据"""
    from datetime import date, datetime, timedelta
    import random as _r
    from app.models import (
        AttendanceRecord, LeaveRequest, Course, Schedule, Homework, HomeworkSubmission,
        Notice, GradeRecord, Club, ClubRegistration, GrowthEvent,
    )

    # ---- 课程 ----
    if db.query(Course).count() == 0:
        for cname in ["语文", "数学", "英语", "物理", "化学", "历史", "地理", "生物", "政治", "体育"]:
            db.add(Course(school_id=school.id, name=cname))
    db.flush()
    courses = db.query(Course).all()

    # ---- 课表 ----
    if db.query(Schedule).count() == 0:
        for ci, cl in enumerate(classes):
            for dow in range(1, 6):
                for pn in range(1, 7):
                    cid = courses[(ci * 6 + pn + dow) % len(courses)].id
                    tid = teachers[(ci + dow + pn) % 14].id  # 前 14 位教师
                    db.add(Schedule(school_id=school.id, class_id=cl.id, course_id=cid, teacher_id=tid, day_of_week=dow, period_number=pn))
    db.flush()

    # ---- 考勤 ----
    today = date.today()
    if db.query(AttendanceRecord).count() == 0:
        for si, s in enumerate(students[:20]):
            for day_offset in range(7):
                d = today - timedelta(days=day_offset)
                status = "present" if (si + day_offset) % 7 != 3 else "absent"
                if day_offset == 1 and si == 0: status = "late"
                db.add(AttendanceRecord(student_id=s.id, class_id=s.class_id, date=d, period="morning", status=status, created_by=1))
    db.flush()

    # ---- 请假（已移至底部按班级分配） ----

    # ---- 成绩 ----
    if db.query(GradeRecord).count() == 0:
        import random
        for si, s in enumerate(students[:10]):
            for ci, c in enumerate(courses[:3]):
                db.add(GradeRecord(student_id=s.id, course=c.name, exam_name="期中", score=random.randint(60, 100), exam_date=today - timedelta(days=30)))
                db.add(GradeRecord(student_id=s.id, course=c.name, exam_name="月考", score=random.randint(60, 100), exam_date=today - timedelta(days=7)))
    db.flush()

    # ---- 通知 ----
    if db.query(Notice).count() == 0:
        notices_data = [
            ("家长会通知", "本周六上午 9:00 召开家长会，请准时参加。", "school"),
            ("期中考试安排", "期中考试将于下周进行，请同学们做好准备。", "school"),
            ("社团招新", "新学期社团招新开始，欢迎报名！", "school"),
        ]
        for title, content, target_type in notices_data:
            db.add(Notice(school_id=school.id, title=title, content=content, target_type=target_type, created_by=1))
    db.flush()

    # ---- 社团 ----
    if db.query(Club).count() == 0:
        clubs_data = [
            ("篮球队", teachers[11].id, "每周三下午 16:00-17:30", 20),
            ("合唱团", teachers[12].id, "每周四下午 16:00-17:30", 30),
            ("编程社", teachers[13].id, "每周五下午 16:00-17:30", 25),
        ]
        for name, tid, info, maxs in clubs_data:
            c = Club(school_id=school.id, name=name, teacher_id=tid, schedule_info=info, max_students=maxs)
            db.add(c)
            db.flush()
            for i in range(5):
                db.add(ClubRegistration(club_id=c.id, student_id=students[i].id, status="approved", guardian_authorized=True))
    db.flush()

    # ---- 成长事件 ----
    if db.query(GrowthEvent).count() == 0:
        events = [
            ("moral", "拾金不昧", "在校园内捡到钱包主动上交"),
            ("reading", "阅读之星", "本月阅读量全班第一"),
            ("sports", "运动会获奖", "在校运会上获得百米赛跑第二名"),
        ]
        for cat, title, desc in events:
            for i in range(3):
                db.add(GrowthEvent(student_id=students[i].id, category=cat, title=title, description=desc, created_by=1))
    db.flush()

    # ---- 作业 ----
    if db.query(Homework).count() == 0:
        import random as _r
        hw_configs = [
            ("语文作文", "以'我的校园'为题写一篇500字作文", teachers[0].id, "approved"),
            ("数学练习册", "完成练习册第30-35页", teachers[1].id, "approved"),
            ("英语单词", "背诵第5单元单词，下周听写", teachers[6].id, "approved"),
            ("物理实验报告", "撰写浮力实验报告", teachers[7].id, "pending"),
            ("历史小组作业", "分组制作历史手抄报", teachers[9].id, "draft"),
            ("政治时事评论", "收集一周时事新闻并写下评论", teachers[12].id, "pending"),
        ]
        for ci, (title, content, tid, status) in enumerate(hw_configs):
            for cl in classes[:2]:
                cid = courses[ci % len(courses)].id
                hw = Homework(school_id=school.id, class_id=cl.id, course_id=cid, teacher_id=tid, title=title, content=content, deadline=datetime(2026, 6, 10+ci), status=status)
                db.add(hw)
                db.flush()
                # 已发布的作业添加提交记录
                if status == "approved":
                    for i in range(5):
                        sid = students[i].id
                        sub_status = "submitted" if i < 3 else "pending"
                        sub = HomeworkSubmission(homework_id=hw.id, student_id=sid, status=sub_status, content=f"{students[i].name}的作业内容" if i < 3 else None)
                        db.add(sub)
                        if i == 0:
                            sub.score = _r.randint(80, 98)
                            sub.feedback = "完成得很好，继续保持！"
                            sub.status = "graded"
    db.flush()

    # ---- 护航计划（每个学生2-3条） ----
    if db.query(SupportPlan).count() == 0:
        plan_templates = [
            ("数学提升计划", "提高数学计算能力和应用题解题能力", "每日练习20分钟计算题\n每周完成一套综合练习\n错题本整理", "high"),
            ("语文阅读计划", "培养阅读习惯，提高阅读理解", "每天阅读30分钟\n每周写一篇读书笔记\n课堂积极发言", "medium"),
            ("英语强化计划", "提升英语词汇量和口语表达", "每日背诵10个单词\n每周一次英语对话练习\n观看英语短片", "medium"),
            ("注意力训练计划", "改善课堂注意力集中问题", "课前做好预习\n课堂坐前排\n每15分钟做一次专注练习", "high"),
            ("社交融入计划", "帮助适应集体生活，建立同伴关系", "每天主动与一位同学交流\n参加一次小组活动\n每周与班主任谈话一次", "medium"),
            ("家校协同计划", "加强家庭与学校的沟通配合", "家长每日签字确认作业\n每周与班主任沟通一次\n制定家庭作息时间表", "low"),
            ("体育锻炼计划", "增强体质，培养运动习惯", "每天晨跑15分钟\n参加一项体育活动\n保证充足睡眠", "medium"),
            ("时间管理计划", "培养良好的时间管理习惯", "制定每日学习计划表\n按时完成作业\n减少电子设备使用时间", "medium"),
            ("心理健康关注计划", "关注情绪变化，培养积极心态", "每周与心理老师谈心一次\n记录每日心情\n参与团体活动", "high"),
            ("作业习惯养成计划", "培养按时独立完成作业的习惯", "放学后先做作业再玩\n作业前复习当天内容\n完成后自查一遍", "low"),
        ]
        for sid in [s.id for s in students]:
            # 每个学生随机选2-3条计划
            chosen = _r.sample(plan_templates, _r.randint(2, 3))
            for title, goal, actions, priority in chosen:
                db.add(SupportPlan(
                    school_id=school.id, student_id=sid, title=title, goal=goal, action_items=actions,
                    priority=priority,
                    status=_r.choice(["active", "active", "active", "paused", "completed"]),
                    created_by=users[0]["user_obj"].id, ai_draft=True,
                ))
    db.flush()

    # ---- 干预记录 ----
    if db.query(InterventionRecord).count() == 0:
        iv_data = [
            ("conversation", "与学生进行个别谈话，了解近期学习困难"),
            ("home_visit", "家访，与家长沟通学生在校表现"),
            ("reward", "课堂积极发言，给予表扬和奖励"),
            ("review", "第一阶段复盘：目标完成60%，调整后续计划"),
            ("conversation", "考前心理疏导，缓解焦虑情绪"),
            ("group_activity", "组织小组合作学习，促进同伴互助"),
        ]
        plans_list = db.query(SupportPlan).limit(4).all()
        for i, (rtype, content) in enumerate(iv_data):
            pid = plans_list[i % len(plans_list)].id if plans_list else None
            plan = db.get(SupportPlan, pid) if pid else None
            sid = plan.student_id if plan else students[i % 10].id
            db.add(InterventionRecord(school_id=school.id, student_id=sid, plan_id=pid, record_type=rtype, content=content, created_by=users[0]["user_obj"].id))
    db.flush()

    # ---- 合规授权 ----
    if db.query(ConsentRecord).count() == 0:
        consent_types = ["photo_use", "data_share", "health_info", "academic_record", "behavior_record", "ai_analysis"]
        for i, ct in enumerate(consent_types):
            sid = students[i % 10].id
            # 找该学生的家长
            sg = db.query(StudentGuardian).filter(StudentGuardian.student_id == sid).first()
            gid = sg.guardian_id if sg else parents[i % len(parents)].id
            db.add(ConsentRecord(school_id=school.id, student_id=sid, guardian_id=gid,
                                consent_type=ct, is_consented=True, consent_version="v1.0",
                                consented_at=datetime(2026, 5, min(28 + i, 31))))
    db.flush()

    # ---- 敏感数据访问日志 ----
    if db.query(SensitiveAccessLog).count() == 0:
        from datetime import timedelta
        access_data = [
            ("behavior_record", "班主任查看行为记录用于家长会准备", False),
            ("health_info", "校医查看健康档案进行体检统计", True),
            ("psychological_record", "心理教师查看心理筛查结果", True),
            ("academic_record", "教务查看成绩进行学业分析", True),
            ("family_info", "班主任家访前查看家庭信息", False),
        ]
        for i, (cat, reason, anon) in enumerate(access_data):
            db.add(SensitiveAccessLog(school_id=school.id, accessor_id=users[0]["user_obj"].id,
                                     student_id=students[i % 10].id, data_category=cat,
                                     reason=reason, is_anonymized=anon,
                                     created_at=datetime.now() - timedelta(days=i)))
    db.flush()

    # ---- 补齐所有无班主任的班级（含seed遗留） ----
    from app.models import Class as ClassModel
    all_classes = db.query(ClassModel).filter(ClassModel.head_teacher_id == None).all()
    if all_classes:
        ht_configs = [
            ("headteacher_liu", "刘老师", "语文", "一级教师", "13800003001"),
            ("headteacher_chen", "陈老师", "数学", "一级教师", "13800003002"),
            ("headteacher_yang", "杨老师", "英语", "一级教师", "13800003003"),
            ("headteacher_zhao2", "赵老师", "体育", "二级教师", "13800003004"),
        ]
        for i, cl in enumerate(all_classes):
            if i >= len(ht_configs): break
            uname, dname, subject, title, phone = ht_configs[i]
            u = db.query(User).filter(User.username == uname).first()
            if not u:
                u = User(username=uname, password_hash=hash_password("Test@123456"), role="teacher", school_id=school.id)
                db.add(u); db.flush()
            t = db.query(Teacher).filter(Teacher.user_id == u.id).first()
            if not t:
                t = Teacher(school_id=school.id, user_id=u.id, name=dname, subject=subject, title=title, phone=phone)
                db.add(t); db.flush()
            cl.head_teacher_id = t.id
        db.flush()

    # 每个班1-2个学生创建请假记录
    from datetime import timedelta
    if db.query(LeaveRequest).count() == 0:
        for ci, cl in enumerate(classes):
            cls_students = [s for s in students if s.class_id == cl.id]
            for si in range(min(2, len(cls_students))):
                s = cls_students[si]
                leave_date = date.today() - timedelta(days=1 + si)
                db.add(LeaveRequest(
                    student_id=s.id,
                    start_time=datetime.combine(leave_date, datetime.min.time()).replace(hour=8),
                    end_time=datetime.combine(leave_date, datetime.min.time()).replace(hour=16),
                    reason="身体不适" if si == 0 else "家庭事务",
                    status=_r.choice(["pending", "pending", "approved"]),
                ))
    db.flush()


def init_demo_data():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        if db.query(User).filter(User.username == "principal").first():
            print("[SKIP] 演示数据已存在，跳过初始化")
            return

        print("=" * 60)
        print("  慧育校园 - 演示数据初始化")
        print("=" * 60)

        school = create_school(db)
        print(f"\n[1] 学校: {school.name}")

        users = create_users(db, school)
        print(f"[2] 用户账号: {len(users)} 个")

        teachers = create_teachers(db, school, users)
        print(f"[3] 教师档案: {len(teachers)} 个 (含心理教师)")

        classes = create_classes(db, school, teachers)
        print(f"[4] 班级: {len(classes)} 个")

        create_teacher_classes(db, classes, teachers)
        print(f"[5] 任课关系: 已设定 8 位教师的任教班级")

        students, parents = create_students_and_guardians(db, school, classes)
        print(f"[6] 学生: {len(students)} 人 (含学生登录账号)")
        print(f"[7] 家长: {len(parents)} 人")

        create_psychological_records(db, students, teachers)
        print(f"[8] 心理关怀记录: 已创建 6 条")

        create_additional_demo_data(db, school, students, teachers, classes, users)
        print(f"[9] 考勤/请假/成绩/通知/课表/社团: 已创建演示业务数据")

        db.commit()

        # ====== 输出 ======
        print("\n" + "=" * 60)
        print("  测试账号列表（统一密码: Test@123456）")
        print("=" * 60)

        print(f"\n{'用户名':<24} {'角色':<20} {'说明'}")
        print("-" * 64)

        print(f"{'principal':<24} {'school_admin':<20} 校长")
        print(f"{'academic_admin':<24} {'school_admin':<20} 教务管理员")
        print(f"{'psych_teacher':<24} {'psychology_teacher':<20} 心理教师")

        print(f"\n{'--- 班主任 ---':<64}")
        print(f"{'headteacher_zhang':<24} {'teacher':<20} 初一(1)班班主任")
        print(f"{'headteacher_li':<24} {'teacher':<20} 初一(2)班班主任")
        print(f"{'headteacher_wang':<24} {'teacher':<20} 初二(1)班班主任")
        print(f"{'headteacher_zhao':<24} {'teacher':<20} 初二(2)班班主任")

        print(f"\n{'--- 任课教师 ---':<64}")
        print(f"{'teacher_wu':<24} {'teacher':<20} 英语（所有班）")
        print(f"{'teacher_liu':<24} {'teacher':<20} 物理（初二）")
        print(f"{'teacher_chen':<24} {'teacher':<20} 化学（初二）")
        print(f"{'teacher_yang':<24} {'teacher':<20} 历史（所有班）")
        print(f"{'teacher_huang':<24} {'teacher':<20} 地理（初二）")
        print(f"{'teacher_zhou':<24} {'teacher':<20} 生物（初二）")
        print(f"{'teacher_xu':<24} {'teacher':<20} 政治（所有班）")
        print(f"{'teacher_lin':<24} {'teacher':<20} 体育（所有班）")

        print(f"\n{'--- 学生账号（可登录查看自己数据）---':<64}")
        for s in students[:5]:
            print(f"  student_{s.name:<6}  student")
        print(f"  ... 共 {len(students)} 个学生账号")

        print(f"\n{'--- 家长账号 ---':<64}")
        for s in students[:5]:
            print(f"  guardian_{s.name:<6}  guardian  -- {s.name} 的家长")
        print(f"  ... 共 {len(parents)} 个家长账号")

        print(f"\n{'--- 原有系统账号（来自 app.seed）---':<64}")
        print(f"{'admin':<24} {'system_admin':<20} 超级管理员")
        print(f"{'school_admin':<24} {'school_admin':<20} 原有学校管理员")

        print(f"\n{'初始化完成！所有密码: Test@123456':^60}")
        print("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    init_demo_data()
