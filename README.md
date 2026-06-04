# 🌿 慧育校园 HYCAMPUS

**中小学师生管理系统** — v0.8-release-candidate

一站式校园管理平台，覆盖学校日常办公、教务管理、家校互通、数据分析等核心场景。

---

## 目录

- [技术栈](#技术栈)
- [快速启动](#快速启动)
- [演示账号](#演示账号)
- [功能总览](#功能总览)
- [分角色使用指南](#分角色使用指南)
- [模块清单](#模块清单)
- [API 文档](#api-文档)
- [测试](#测试)
- [项目结构](#项目结构)
- [部署](#部署)
- [常见问题](#常见问题)

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 后端 | Python 3.11+ / FastAPI | RESTful API，自动生成 Swagger 文档 |
| ORM | SQLAlchemy 2.x | 支持 PostgreSQL / SQLite 切换 |
| 校验 | Pydantic v2 | 请求/响应数据校验 |
| 认证 | JWT (python-jose) | Bearer Token，8 小时过期 |
| 权限 | RBAC 自研引擎 | 角色 + 数据双层隔离 |
| 前端 | Vue 3 + Element Plus | 后台管理 SPA |
| 构建 | Vite | 开发服务器 + 生产构建 |
| 部署 | Docker Compose | Nginx + FastAPI + PostgreSQL |

---

## 快速启动

### 💻 直接启动（无需 Docker）

确保已安装 Python 3.11+，然后：

```bash
# 1. 后端
pip install -r requirements.txt
python -m app.seed                    # 初始化种子数据
python -m scripts.init_demo_data      # 初始化完整演示数据
uvicorn app.main:app --reload         # 启动后端 :8001

# 2. 打开浏览器访问
# API 地址:   http://127.0.0.1:8001
# API 文档:   http://127.0.0.1:8001/docs
# 前端页面需另外启动（见下方）
```

**如果只需要 API 做调试或对接**，后端启动后直接用 Swagger 文档操作即可。

### 🖥️ 启动前端界面

```bash
cd frontend
npm install
npm run dev                           # 启动前端 :5173
# 浏览器访问 http://localhost:5173
# 使用演示账号登录（用户名见下方表格）
```

### 🐳 使用 Docker 部署（可选）

如果安装了 Docker，也可以一键部署：

```bash
cp .env.example .env
docker compose up -d
# 访问 http://localhost
```

---

## 演示账号

### 超级管理员（密码: `Admin@123456`）

| 用户名 | 角色 | 说明 |
|--------|------|------|
| `admin` | system_admin | 全平台最高权限，跨学校管理 |

### 学校管理层（密码: `Test@123456`）

| 用户名 | 角色 | 说明 |
|--------|------|------|
| `principal` | school_admin | 校长，查看全校看板 |
| `academic_admin` | school_admin | 教务管理员 |

### 班主任（密码: `Test@123456`）

| 用户名 | 班级 | 科目 |
|--------|------|:----:|
| `headteacher_zhang` | 初一1班 | 语文 |
| `headteacher_li` | 初一2班 | 数学 |
| `headteacher_wang` | 初二1班 | 英语 |
| `headteacher_zhao` | 初二2班 | 数学 |
| `headteacher_sun` | 初三1班 | 物理 |
| `headteacher_zhou` | 初三2班 | 化学 |

每个班级一位班主任，每位班主任兼任一门学科教学。

### 任课教师（密码: `Test@123456`）

| 用户名 | 科目 | 任教班级 |
|--------|------|----------|
| `teacher_wu` | 英语 | 所有班级 |
| `teacher_liu` | 物理 | 初二、初三 |
| `teacher_chen` | 化学 | 初三 |
| `teacher_yang` | 历史 | 所有班级 |
| `teacher_huang` | 地理 | 初二 |
| `teacher_zhou` | 生物 | 初二 |
| `teacher_xu` | 政治 | 所有班级 |
| `teacher_lin` | 体育 | 所有班级 |

### 家长（密码: `Test@123456`）

共 120 位家长账号，命名规则：`guardian_学生姓名`
示例：`guardian_张明`（张明的家长）、`guardian_李华`（李华的家长）

### 学生（密码: `Test@123456`）

共 120 个学生账号（每班 20 人），命名规则：`student_学生姓名`
示例：`student_张明`（初一1班）、`student_李华`（初一1班）

### 其他角色

| 用户名 | 角色 | 密码 |
|--------|------|------|
| `psych_teacher` | psychology_teacher | Test@123456 |
| `school_admin` | school_admin | Admin@123456 |

---

## 功能总览

### 按角色

| 功能 | 超级管理员 | 学校管理员 | 班主任 | 任课教师 | 家长 | 学生 |
|------|:----------:|:----------:|:------:|:--------:|:----:|:----:|
| 学校管理 | ✅ | ✅ | - | - | - | - |
| 班级管理 | ✅ | ✅ | ✅ 本班 | - | - | - |
| 学生管理 | ✅ | ✅ | ✅ 本班 | - | - | - |
| 教师管理 | ✅ | ✅ | - | - | - | - |
| 考勤录入 | ✅ | ✅ | ✅ 本班 | ✅ 任教班 | - | - |
| 考勤查看 | ✅ | ✅ | ✅ 本班 | ✅ 任教班 | ✅ 孩子 | ✅ 自己 |
| 提交请假 | ✅ | ✅ | ✅ | ✅ | ✅ 代孩 | - |
| 审批请假 | ✅ | ✅ | ✅ 本班 | - | - | - |
| 成绩录入 | ✅ | ✅ | - | ✅ 任教班 | - | - |
| 成绩查看 | ✅ | ✅ | ✅ 本班 | ✅ 任教班 | ✅ 孩子 | ✅ 自己 |
| 发布通知 | ✅ | ✅ | ✅ 本班 | ✅ 任教班 | - | - |
| 确认回执 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 成长档案 | ✅ | ✅ | ✅ | ✅ | ✅ 孩子 | ✅ 自己 |
| AI 评语 | ✅ | ✅ | ✅ | ✅ | - | - |
| 🤖 AI 工作台 | ✅ | ✅ | ✅ 本班 | - | - | - |
| 🌱 护航计划 | ✅ | ✅ | ✅ | ✅ | ✅ 查看 | - |
| ⚖️ 合规中心 | ✅ | ✅ | ✅ | ✅ 授权 | ✅ 授权 | - |
| 🏠 家庭行动卡 | - | - | - | - | ✅ | - |
| 风险工单 | ✅ | ✅ | ✅ 本班 | ✅ | ✅ | ✅ 匿名 |
| 课程课表 | ✅ | ✅ | ✅ | ✅ | - | - |
| 作业管理 | ✅ | ✅ | ✅ 发布 | ✅ 发布 | ✅ 查看 | ✅ 提交 |
| 数据看板 | ✅ | ✅ | ✅ 本班 | ✅ 任教班 | ✅ 孩子 | - |
| 报表导出 | ✅ | ✅ | ✅ 本班 | - | - | - |
| 审批中心 | ✅ | ✅ | ✅ | ✅ | ✅ | - |
| 学年校历 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 通讯录 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 系统备份 | ✅ | - | - | - | - | - |
| 审计日志 | ✅ | ✅ | - | - | - | - |

---

## 分角色使用指南

### 👤 超级管理员
1. 登录后台 → 首页看板查看全局统计
2. 学校管理 → 创建/编辑学校
3. 用户管理 → 查看所有账号、重置密码、启用/禁用
4. 审计日志 → 查看所有敏感操作记录
5. 数据备份 → 创建/下载数据库备份
6. 系统健康检查 → 验证数据库连接状态

### 👨‍🏫 学校管理员 / 校长
1. 首页看板 → 全校统计数据（学生/教师/班级/考勤异常）
2. 班级管理 → 创建班级、指定班主任
3. 学生管理 → 新增/导入/编辑/软删除学生
4. 教师管理 → 新增教师、设定任课关系
5. 考勤管理 → 查看全校考勤概况
6. 请假审批 → 审批全校请假
7. 通知公告 → 发布全校通知、查看回执统计
8. 报表中心 → 导出学生花名册/教师名单/考勤月报/成绩报表
9. 学年管理 → 创建学年学期、校历事件
10. 升年级操作 → 初一→初二→初三自动升级

### 🧑‍🏫 班主任
1. **班主任工作台** → 今日考勤、异常缺勤、待审批请假、未确认通知家长
2. 晨检考勤 → 批量提交本班考勤
3. 请假审批 → 审批本班学生请假（通过后自动同步考勤）
4. 成长档案 → 记录成长事件、查看成长报告
5. AI 评语 → 自动生成学生评语草稿
6. 成绩查看 → 本班成绩趋势
7. 通知发布 → 发布本班通知
8. 风险工单 → 查看本班风险、处理跟进
9. 班级日志 → 每日班级情况记录
10. 值班签到 → 每日值班打卡

### 👨‍🏫 任课教师
1. 教师工作台 → 今日课程、待办提醒
2. 成绩录入 → 录入任教班级成绩
3. 作业发布 → 布置课后作业
4. 课表查看 → 本人课表
5. 调课申请 → 提交调课/代课

### 👪 家长
1. **我的孩子** → 查看绑定的孩子列表
2. 孩子信息 → 基本信息/考勤记录/请假记录/成长档案
3. 成绩查看 → 孩子成绩 + 趋势分析
4. 作业查看 → 孩子作业提交状态
5. 提交请假 → 代替孩子提交请假申请
6. 通知确认 → 确认学校通知回执
7. 家长看板 → 孩子数量/今日考勤/未读通知

### 👨‍🎓 学生
1. **个人中心** → 查看自己的信息
2. 成绩查看 → 自己的成绩和趋势
3. 成长档案 → 查看自己的成长事件
4. 作业提交 → 提交作业
5. 匿名举报 → 匿名提交欺凌线索
6. 通知确认 → 确认通知

---

## 模块清单

### 核心业务（18 模块，90+ 接口）
| 模块 | 路由前缀 | 主要功能 |
|------|----------|----------|
| 认证 | `/api/auth` | 登录、修改密码、用户管理 |
| 学校 | `/api/schools` | CRUD |
| 班级 | `/api/classes` | CRUD、班主任绑定 |
| 学生 | `/api/students` | CRUD、搜索、软删除 |
| 教师 | `/api/teachers` | CRUD、任课关系 |
| 考勤 | `/api/attendance` | 批量晨检、自动同步、工单生成 |
| 请假 | `/api/leave-requests` | 家长提交→班主任审批→同步考勤 |
| 通知 | `/api/notices` | 发布(4范围)、回执确认、统计 |
| 成绩 | `/api/grades` | 录入、查询、趋势分析 |
| 成长档案 | `/api/growth` | 7 分类、成长报告 |
| AI 评语 | `/api/ai` | 规则引擎生成评语草稿 |
| 风险工单 | `/api/risk-alerts` | 7 类型、匿名提交、处理工作流 |
| 课程课表 | `/api/courses`, `/api/schedules` | 排课、调课 |
| 作业 | `/api/homework` | 发布、提交、统计 |
| 社团 | `/api/clubs` | 创建、报名、签到 |
| 家长 | `/api/guardian` | 绑定、孩子数据查看 |
| Excel | `/api/excel` | 导入导出、模板下载 |
| 审批 | `/api/approvals` | 提交、审批、驳回 |

### v0.4-v0.7 增强模块（12 模块，50+ 接口）
| 模块 | 路由前缀 | 主要功能 |
|------|----------|----------|
| 附件 | `/api/attachments` | 上传/下载/删除 |
| 学年校历 | `/api/academic-years` | 学年学期、校历事件 |
| 消息待办 | `/api/messages`, `/api/todos` | 站内消息、待办提醒 |
| 报修 | `/api/maintenance` | 报修、维修、评价 |
| 值班 | `/api/duty` | 签到、排班、记录 |
| 备份 | `/api/backup` | 创建、下载备份 |
| 回收站 | `/api/recycle-bin` | 软删除恢复 |
| 通讯录 | `/api/office/contacts` | 教职工通讯录 |
| 校务公告 | `/api/office/announcements` | 校内公告 |
| 周计划 | `/api/office/weekly-plans` | 周工作安排 |
| 会议 | `/api/office/meetings` | 会议管理 |
| 文件 | `/api/office/documents` | 校务文件 |
| 教师请假 | `/api/school-ops/teacher-leaves` | 教师请假审批 |
| 班级日志 | `/api/school-ops/class-logs` | 每日班级记录 |
| 巡查 | `/api/school-ops/patrol-records` | 校园巡查 |
| 升年级 | `/api/school-ops/grade-promotions` | 自动升级归档 |
| 健康检查 | `/api/school-ops/health` | 系统状态 |
| 工作台 | `/api/teacher-workbench` | 教师首页聚合 |
| 报表 | `/api/reports` | Excel/PDF 报表导出 |

---

## API 文档

启动后端后访问：**[http://localhost:8001/docs](http://localhost:8001/docs)**

Swagger UI 自动列出所有接口，支持在线测试。

### 常用 API 速查

```bash
# 登录
curl -X POST http://localhost:8001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin@123456"}'

# 获取学生列表
curl http://localhost:8001/api/students \
  -H "Authorization: Bearer <token>"

# 批量考勤
curl -X POST http://localhost:8001/api/attendance/batch \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"class_id":1,"date":"2026-06-01","period":"morning","records":[{"student_id":7,"status":"present"}]}'

# 审批请假
curl -X POST http://localhost:8001/api/leave-requests/1/approve \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"action":"approve"}'

# 下载学生花名册
curl http://localhost:8001/api/reports/student-roster \
  -H "Authorization: Bearer <token>" \
  -o 学生花名册.xlsx
```

---

## 测试

### 运行全部测试
```bash
# 确保服务运行中
uvicorn app.main:app --reload

# 运行各个测试套件
python scripts/test_rbac.py              # RBAC 权限 (32)
python scripts/test_guardian.py           # 家长端 (18)
python scripts/test_attendance_leave_workflow.py  # 考勤请假 (14)
python scripts/test_notices.py            # 通知 (16)
python scripts/test_grades_growth_ai.py   # 成绩成长AI (14)
python scripts/test_risk.py               # 风险 (17)
python scripts/test_acceptance.py         # 验收测试 (34)

# 总计: 145 测试
```

### 测试覆盖
| 测试维度 | 用例数 |
|----------|:------:|
| RBAC 权限校验 | 32 |
| 家长端数据隔离 | 18 |
| 考勤-请假闭环 | 14 |
| 通知公告 | 16 |
| 成绩-成长-AI | 14 |
| 风险工单 | 17 |
| 验收测试 | 34 |

---

## 项目结构

```
hycampus/
├── app/                          # FastAPI 后端
│   ├── main.py                   # 应用入口
│   ├── database.py               # 数据库配置
│   ├── models.py                 # 30+ 数据模型
│   ├── schemas.py                # Pydantic v2 校验
│   ├── auth.py                   # JWT 认证
│   ├── permissions.py            # RBAC 权限引擎
│   ├── seed.py                   # 种子数据
│   └── routers/                  # 20+ 路由模块
│       ├── auth.py / schools.py / classes.py
│       ├── students.py / teachers.py / attendance.py
│       ├── leave.py / guardian.py / notices.py
│       ├── grades.py / growth.py / ai_comments.py
│       ├── risk.py / courses.py / homework.py
│       ├── dashboard.py / clubs.py / excel.py
│       ├── attachments.py / academic.py / approvals.py
│       ├── messages.py / maintenance.py / duty.py
│       ├── backup.py / recycle.py / office.py
│       ├── school_ops.py / workbench.py / reports.py
├── scripts/                      # 工具脚本
│   ├── init_demo_data.py         # 演示数据
│   ├── init_db.py                # Docker 初始化
│   └── test_*.py                 # 测试套件 (7 个)
├── frontend/                     # Vue 3 前端
│   └── src/
│       ├── api/ / stores/ / router/
│       ├── components/
│       └── views/                # 14+ 业务页面
├── docs/                         # 文档
│   ├── admin_manual.md           # 管理员手册
│   ├── teacher_manual.md         # 教师手册
│   └── ops_manual.md             # 运维手册
├── Dockerfile.backend            # 后端容器
├── Dockerfile.frontend           # 前端构建
├── docker-compose.yml            # 部署编排
├── nginx.conf                    # 反向代理
├── .env.example                  # 环境变量模板
├── requirements.txt
├── CHANGELOG.md
└── README.md
```

---

## 部署

### Docker Compose
```bash
docker compose up -d              # 启动全部服务
docker compose logs -f backend    # 查看后端日志
docker compose down               # 停止服务
docker compose down -v            # 停止并删除数据
```

### 环境变量
| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATABASE_URL` | `sqlite:///./hycampus.db` | 数据库连接 |
| `SECRET_KEY` | 内置默认 | JWT 签名密钥 |
| `CORS_ORIGINS` | `*` | 跨域来源 |
| `UPLOAD_DIR` | `uploads` | 附件存储 |
| `BACKUP_DIR` | `backups` | 备份存储 |

### 数据库备份
```bash
# PostgreSQL
docker compose exec db pg_dump -U hycampus hycampus > backup.sql

# SQLite
cp hycampus.db backup.db
```

---

## 常见问题

| 问题 | 解决 |
|------|------|
| 端口被占用 | `taskkill //F //PID $(netstat -ano \| grep :8001 \| awk '{print $NF}')` |
| 数据库锁定 | 删除 hycampus.db → 重新 seed |
| 前端连不上后端 | 检查 Vite proxy 配置（`vite.config.js`） |
| Token 过期 | 重新登录获取新 token |
| 附件上传失败 | 检查 `uploads/` 目录权限 |
| Docker 构建慢 | 初次构建较慢，后续使用缓存 |

---

## 许可证

本项目仅供教育机构内部使用。
