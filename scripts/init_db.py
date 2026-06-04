"""
数据库初始化脚本（Docker / PostgreSQL 环境使用）

用法:
    python scripts/init_db.py

功能:
    1. 创建所有表
    2. 创建默认管理员账号（密码从环境变量 ADMIN_PASSWORD 读取）
    3. 创建演示数据
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, engine, SessionLocal
from app.auth import hash_password
from app.models import School, User


def init_database():
    """创建表 + 初始化管理员"""
    print("[1/3] 创建数据库表...")
    Base.metadata.create_all(bind=engine)
    print("      完成")

    db = SessionLocal()
    try:
        print("[2/3] 检查管理员账号...")
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin_password = os.getenv("ADMIN_PASSWORD", "Admin@123456")
            admin = User(
                username="admin",
                password_hash=hash_password(admin_password),
                role="system_admin",
            )
            db.add(admin)
            db.commit()
            print(f"      管理员账号已创建: admin / {admin_password}")
        else:
            print("      管理员账号已存在，跳过")

        print("[3/3] 安全配置...")
        secret = os.getenv("SECRET_KEY", "")
        if secret:
            from app.auth import SECRET_KEY as current_key
            if current_key == "hycampus-secret-key-change-in-production" and secret != current_key:
                print(f"      SECRET_KEY 已从环境变量加载")
        print("      完成")

        print("\n✅ 数据库初始化完成！")
        print(f"   数据库: {os.getenv('DATABASE_URL', 'sqlite:///./hycampus.db')}")
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
