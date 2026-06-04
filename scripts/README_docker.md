# 慧育校园 Docker 部署指南

## 环境要求

- Docker Engine 24+
- Docker Compose V2
- Git（可选）

## 快速部署

```bash
# 1. 克隆项目
git clone <repo-url> hycampus
cd hycampus

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，修改 SECRET_KEY 为随机字符串

# 3. 一键启动
docker compose up -d

# 4. 查看日志
docker compose logs -f

# 5. 访问系统
# http://localhost
```

首次启动会自动完成：
1. 创建 PostgreSQL 数据库和表
2. 创建管理员账号 `admin`
3. 初始化演示数据

## 服务架构

```
                                  ┌──────────────┐
                                  │   Nginx:80    │
                                  │  Vue 静态文件  │
                                  └──────┬───────┘
                                         │
                         ┌───────────────┴───────────────┐
                         │          /api/*                │
                         ▼                               │
                  ┌──────────────┐                       │
                  │  FastAPI:8001 │                       │
                  │   (Backend)   │                       │
                  └───────┬───────┘                       │
                          │                               │
              ┌───────────┴───────────┐                   │
              ▼                       ▼                   │
      ┌──────────────┐       ┌──────────────┐             │
      │ PostgreSQL:5432│      │  Redis:6379   │            │
      │   (数据库)    │      │ (可选缓存)    │             │
      └──────────────┘       └──────────────┘             │
```

## 环境变量说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATABASE_URL` | `postgresql://hycampus:hycampus123@db:5432/hycampus` | 数据库连接 |
| `SECRET_KEY` | `hycampus-secret-key-change-in-production` | JWT 签名密钥 |
| `ADMIN_PASSWORD` | `Admin@123456` | 初始管理员密码 |
| `CORS_ORIGINS` | `*` | 允许的跨域来源 |
| `REDIS_URL` | `redis://redis:6379/0` | Redis 连接 |

## 部署模式

### 生产部署（PostgreSQL）

```bash
# 完整生产部署
docker compose up -d
```

### 开发部署（SQLite + 本地启动）

```bash
# 后端
cd backend
python -m venv .venv
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload

# 前端
cd frontend
npm install
npm run dev
```

### 启用 Redis

```bash
docker compose --profile with-redis up -d
```

## 常用命令

```bash
# 启动所有服务
docker compose up -d

# 停止所有服务
docker compose down

# 停止并删除数据卷（⚠️ 会清除数据库）
docker compose down -v

# 查看日志
docker compose logs -f backend
docker compose logs -f nginx

# 进入容器
docker compose exec backend bash
docker compose exec db psql -U hycampus

# 重建特定服务
docker compose build backend
docker compose up -d backend

# 数据备份（PostgreSQL）
docker compose exec db pg_dump -U hycampus hycampus > backup.sql

# 数据恢复
cat backup.sql | docker compose exec -T db psql -U hycampus
```

## 数据库迁移

当前系统使用 SQLAlchemy ORM，数据库表在启动时自动创建（`Base.metadata.create_all`）。

如需手动管理迁移，可集成 Alembic：

```bash
# 初始化 Alembic
pip install alembic
alembic init alembic

# 创建迁移
alembic revision --autogenerate -m "migration description"

# 执行迁移
alembic upgrade head
```

## 安全建议

1. **务必修改** `.env` 中的 `SECRET_KEY` 为足够长的随机字符串
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
2. **务必修改** `ADMIN_PASSWORD` 为强密码
3. 生产环境使用非 root 用户运行容器
4. 配置防火墙，仅暴露 80 端口
5. 定期备份数据库
6. 使用 HTTPS（推荐通过反向代理如 Caddy / Traefik 自动管理证书）

## 测试账号（演示环境）

| 角色 | 用户名 | 密码 |
|------|--------|------|
| 超级管理员 | `admin` | `Admin@123456` |
| 校长 | `principal` | `Test@123456` |
| 教务管理员 | `academic_admin` | `Test@123456` |
| 班主任(初一1班) | `headteacher_zhang` | `Test@123456` |
| 任课教师(英语) | `teacher_wu` | `Test@123456` |
| 家长(张明) | `guardian_张明` | `Test@123456` |
| 学生(张明) | `student_张明` | `Test@123456` |
| 心理教师 | `psych_teacher` | `Test@123456` |
