"""初始化种子数据脚本：创建测试学校和账号"""

from .database import Base, engine, SessionLocal
from .models import School, User, Class, Student, Teacher
from .auth import hash_password


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 检查是否已有数据
        if db.query(School).count() > 0:
            print("数据库已有数据，跳过初始化")
            return

        # 1. 创建学校
        school = School(
            name="慧育实验中学",
            province="广东省",
            city="广州市",
            district="天河区",
            type="初中",
        )
        db.add(school)
        db.flush()

        # 2. 创建用户
        users_data = [
            {"username": "admin", "password": "Admin@123456", "role": "system_admin", "school_id": None},
            {"username": "school_admin", "password": "Admin@123456", "role": "school_admin", "school_id": school.id},
            {"username": "zhang_teacher", "password": "Admin@123456", "role": "teacher", "school_id": school.id},
            {"username": "li_teacher", "password": "Admin@123456", "role": "teacher", "school_id": school.id},
        ]
        users = []
        for u in users_data:
            user = User(
                username=u["username"],
                password_hash=hash_password(u["password"]),
                role=u["role"],
                school_id=u["school_id"],
            )
            db.add(user)
            db.flush()
            users.append(user)

        # 3. 创建教师
        teachers_data = [
            {"user_id": users[2].id, "name": "张老师", "subject": "语文", "title": "高级教师", "phone": "13800138001"},
            {"user_id": users[3].id, "name": "李老师", "subject": "数学", "title": "一级教师", "phone": "13800138002"},
        ]
        teachers = []
        for t in teachers_data:
            teacher = Teacher(
                school_id=school.id,
                user_id=t["user_id"],
                name=t["name"],
                subject=t["subject"],
                title=t["title"],
                phone=t["phone"],
            )
            db.add(teacher)
            db.flush()
            teachers.append(teacher)

        # 4. 创建班级
        classes_data = [
            {"grade": "初一", "name": "一班", "head_teacher_id": teachers[0].id, "academic_year": "2025-2026"},
            {"grade": "初一", "name": "二班", "head_teacher_id": teachers[1].id, "academic_year": "2025-2026"},
            {"grade": "初二", "name": "一班", "head_teacher_id": None, "academic_year": "2025-2026"},
        ]
        classes = []
        for c in classes_data:
            class_ = Class(
                school_id=school.id,
                grade=c["grade"],
                name=c["name"],
                head_teacher_id=c["head_teacher_id"],
                academic_year=c["academic_year"],
            )
            db.add(class_)
            db.flush()
            classes.append(class_)

        # 5. 创建学生
        students_data = [
            {"name": "张三", "gender": "男", "student_no": "2025001", "class_id": classes[0].id},
            {"name": "李四", "gender": "女", "student_no": "2025002", "class_id": classes[0].id},
            {"name": "王五", "gender": "男", "student_no": "2025003", "class_id": classes[0].id},
            {"name": "赵六", "gender": "女", "student_no": "2025004", "class_id": classes[1].id},
            {"name": "孙七", "gender": "男", "student_no": "2025005", "class_id": classes[1].id},
            {"name": "周八", "gender": "女", "student_no": "2025006", "class_id": classes[2].id},
        ]
        for s in students_data:
            student = Student(
                school_id=school.id,
                class_id=s["class_id"],
                name=s["name"],
                gender=s["gender"],
                student_no=s["student_no"],
            )
            db.add(student)

        db.commit()
        print("=" * 50)
        print("[OK] 种子数据初始化完成！")
        print("=" * 50)
        print(f"\n学校: {school.name}")
        print(f"班级: {len(classes_data)} 个")
        print(f"教师: {len(teachers_data)} 人")
        print(f"学生: {len(students_data)} 人")
        print(f"\n测试账号:")
        print(f"  系统管理员: admin / Admin@123456")
        print(f"  学校管理员: school_admin / Admin@123456")
        print(f"  张老师:     zhang_teacher / Admin@123456")
        print(f"  李老师:     li_teacher / Admin@123456")
        print(f"\n启动命令: uvicorn app.main:app --reload")
        print(f"API 文档: http://127.0.0.1:8001/docs")
        print("=" * 50)

    finally:
        db.close()


if __name__ == "__main__":
    seed()
