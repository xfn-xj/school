# 慧育校园 HYCAMPUS 更新日志

## v0.3-pilot-ready (2026-05-28)

校园师生管理系统试点可交付版本。

### 新增功能

#### Excel 导入导出
- 学生批量导入（支持同时导入家长绑定）
- 教师批量导入
- 成绩批量导入
- 考勤导出 Excel
- 成绩导出 Excel
- Excel 模板下载接口（4 种模板）

#### 数据看板
- 校长看板：学生/班级总数、今日缺勤、待审批请假、待处理风险
- 班主任看板：本班人数、今日缺勤、待审批请假、作业、成长事件
- 家长看板：孩子数量、今日考勤、未读通知、待提交作业
- 不同角色看到不同数据

#### 演示数据增强
- 完整的考勤记录（近 7 天）
- 请假申请数据（含已审批）
- 通知公告数据
- 成绩记录（3 科 × 2 次考试）
- 成长事件记录
- 课表数据
- 社团数据

#### 安全加固
- SECRET_KEY 从环境变量读取（`os.getenv`）
- CORS_ORIGINS 从环境变量配置
- 所有敏感操作写入审计日志
- 跨学校访问返回 403
- 家长/学生数据严格隔离

#### 部署
- Docker Compose 一键部署（Nginx + Backend + PostgreSQL）
- 支持开发环境 SQLite / 生产环境 PostgreSQL
- .env.example 环境变量模板
- 数据库初始化脚本 `scripts/init_db.py`

### 修改文件

| 文件 | 变更 |
|------|------|
| `app/routers/excel.py` | 新增：Excel 导入导出全套接口 |
| `app/routers/dashboard.py` | 新增：3 种角色看板 |
| `app/main.py` | 注册 excel, dashboard 路由 |
| `scripts/init_demo_data.py` | 增强：考勤/请假/成绩/通知/成长事件/社团演示数据 |
| `app/database.py` | DATABASE_URL 支持环境变量 |
| `app/auth.py` | SECRET_KEY 支持环境变量 |
| `requirements.txt` | 新增 openpyxl |
| `CHANGELOG.md` | 新增 |

## v0.2 (2026-05-28)

### 新增模块
- 课程与课表管理
- 作业管理
- 数据看板
- 社团与课后服务
- 隐私授权与敏感数据审批

## v0.1-mvp (2026-05-28)

### 核心功能
- JWT 认证（6 种角色）
- RBAC 权限引擎（数据隔离）
- 学校/班级/学生/教师/家长管理
- 考勤管理（批量晨检 + 自动同步请假）
- 请假审批（家长提交 → 班主任审批 → 同步考勤）
- 通知公告（4 种范围 + 回执统计）
- 成绩管理（录入 + 趋势分析）
- 成长档案（7 分类 + 成长报告）
- AI 评语草稿（本地规则引擎）
- 风险工单（7 种类型 + 工作流 + 匿名提交）
- 审计日志
- 111 个自动化测试

## v0.4-school-release (2026-05-28)

学校内部正式使用增强版。

### 新增模块

| 模块 | 说明 | 接口数 |
|------|------|:------:|
| 学年学期校历 | AcademicYear + Semester + CalendarEvent 管理 | 7 |
| 账号密码管理 | 修改密码、管理员重置、用户列表、账号启用/禁用 | 5 |
| 审批中心 | 提交/审批/驳回/撤销，待审批列表 | 5 |
| 站内消息 | 发送/收件箱/未读数/标已读 | 5 |
| 待办提醒 | 待办列表/完成/计数 | 3 |
| 附件上传 | 上传/下载/删除，10MB限制，按学校目录存储 | 3 |
| 报修工单 | 提交/处理/解决/关闭 | 4 |
| 值班值周 | 签到/签退/排班/记录 | 5 |
| 数据备份 | 创建/列表/下载/恢复 | 4 |
| 回收站 | 软删除列表/恢复/永久删除 | 3 |
| 导入日志 | Excel 导入历史与错误记录（扩展） | 2 |

### 安全加固
- 修改密码需验证旧密码
- 管理员重置密码记录日志
- 账号启用/禁用
- 用户列表带角色过滤

### 数据完整性
- Student / Teacher / Class / Notice 软删除支持
- `is_deleted` + `deleted_at` + `deleted_by` 字段
- 回收站可恢复/永久删除
- 所有查询向后兼容

### 环境变量
- `UPLOAD_DIR` 附件存储目录（默认 uploads）
- `BACKUP_DIR` 备份存储目录（默认 backups）

### 修改文件
| 文件 | 变更 |
|------|------|
| `app/models.py` | 新增 14 个模型 + 4 个模型软删除字段 |
| `app/routers/attachments.py` | 新增 |
| `app/routers/academic.py` | 新增 |
| `app/routers/approvals.py` | 新增 |
| `app/routers/messages.py` | 新增 |
| `app/routers/maintenance.py` | 新增 |
| `app/routers/duty.py` | 新增 |
| `app/routers/backup.py` | 新增 |
| `app/routers/recycle.py` | 新增 |
| `app/routers/auth.py` | 增强：密码管理+用户列表+启用禁用 |
| `app/main.py` | 注册 9 个新路由 |
| `CHANGELOG.md` | 更新 |

### 测试
- 111 个已有测试全部通过
- 22 个新 API 接口冒烟通过

## v0.5-school-daily (2026-05-28)

学校日常办公与运维增强版。

### 新增模块

| 模块 | 路由 | 接口数 | 说明 |
|------|------|:------:|------|
| 通讯录 | `/api/office/contacts` | 2 | 教职工通讯录，按部门查询 |
| 校务公告 | `/api/office/announcements` | 2 | 优先级标记（普通/高） |
| 周工作安排 | `/api/office/weekly-plans` | 2 | 按周查询，责任人标记 |
| 会议管理 | `/api/office/meetings` | 2 | 时间/地点/参会人/状态 |
| 校务文件 | `/api/office/documents` | 2 | 分类/权限范围/附件路径 |
| 教师请假 | `/api/school-ops/teacher-leaves` | 3 | 病假/事假/公出，审批流程 |
| 班级日志 | `/api/school-ops/class-logs` | 2 | 按日期/班级查询 |
| 班主任记录 | `/api/school-ops/head-teacher-records` | 2 | 周度工作记录 |
| 校园巡查 | `/api/school-ops/patrol-records` | 2 | 时间/地点/巡查人/状态 |
| 升年级归档 | `/api/school-ops/grade-promotions` | 2 | 自动升年级+毕业归档 |
| 系统健康检查 | `/api/school-ops/health` | 1 | 数据库状态+备份状态 |
| **合计** | | **22** | |

### 新增文件
| 文件 | 说明 |
|------|------|
| `app/routers/office.py` | 校务管理 5 模块 |
| `app/routers/school_ops.py` | 日常管理 6 模块 + 健康检查 |
| `app/models.py` | 新增 11 个模型 |

### 测试
- 111 个已有测试全部通过
- 19 个 v0.5 接口冒烟通过
- **总计 130 测试全部通过**

## v0.6-school-daily-plus (2026-05-28)

学校日常使用增强版，聚焦高频场景。

### 新增功能

| 模块 | 路由 | 说明 |
|------|------|------|
| 教师工作台 | `GET /api/teacher-workbench` | 今日课程/待处理请假/待确认通知/待处理风险/本班考勤概况/待办 |
| 班主任工作台 | `GET /api/head-teacher-workbench` | 本班考勤/异常缺勤学生/请假审批/未确认通知家长/风险工单 |
| 家长查作业 | `GET /api/guardian/children/{id}/homework` | 查看孩子作业提交状态 |
| 自动提醒生成 | `POST /api/notifications/generate` | 请假/通知/风险/报修超时自动创建待办 |
| 值班签到 v2 | `POST /api/duty/checkin-v2` | 带审计日志的值班签到 |
| 报修评价 | `POST /api/maintenance/{id}/rate` | 1-5 星评分 + 评价文字 |

### 模型增强
| 模型 | 新增字段 |
|------|----------|
| `MaintenanceOrder` | `image_url`, `rating`, `rating_comment` |
| `DutyRecord` | `duty_type` 长度扩展 |

### 测试
- 111 个已有测试全部通过
- 5 个 v0.6 冒烟通过

## v0.7-report-center (2026-05-28)

数据分析与报表中心版。

### 新增 12 个报表接口

| 功能 | 接口 | 说明 |
|------|------|------|
| 学生花名册 | `GET /api/reports/student-roster` | 按班级/年级筛选导出 Excel |
| 教师名单 | `GET /api/reports/teacher-roster` | 全校教师清单 Excel |
| 班级名单 | `GET /api/reports/class-roster` | 含学生数统计 Excel |
| 考勤月报 | `GET /api/reports/attendance-monthly` | 指定年月+班级筛选 Excel |
| 请假统计 | `GET /api/reports/leave-report` | 日期范围+班级筛选 Excel |
| 成绩报表 | `GET /api/reports/grade-report` | 按科目/学生筛选 Excel |
| 成长档案 | `GET /api/reports/growth-report` | 单个学生成长事件 Excel |
| 通知回执 | `GET /api/reports/notice-receipts-xlsx` | 指定通知的回执 Excel |
| 风险工单 | `GET /api/reports/risk-pdf` | 单个工单详情 PDF |

### 校长看板增强
| 指标 | 说明 |
|------|------|
| 学生/教师/班级总数 | 含软删除过滤 |
| 本月考勤异常 | absent + late 计数 |
| 请假情况 | 待审批数量 |
| 通知确认率 | confirmed / total |
| 风险工单处理率 | closed / total |
| 报修完成率 | closed / total |
| 年级统计 | 各年级学生分布 |

### 班主任看板增强
| 指标 | 说明 |
|------|------|
| 考勤趋势 | 近 7 天异常折线 |
| 请假趋势 | 近 4 周周统计 |
| 成绩趋势 | 各科平均分 |
| 成长事件统计 | 各分类事件数 |
| 通知确认率 | 本班家长回执比例 |

### 学生成长报告 PDF
- 含学生信息、成绩、成长事件、考勤概况、AI 评语
- AI 内容标注"AI 草稿，需教师确认"
- reportlab 生成，支持 A4 排版

### 学期归档
- `GET /api/reports/semester-archive`
- 按学年、学期统计学生/考勤/请假/成绩/成长/通知/风险

### 新增文件
| 文件 | 说明 |
|------|------|
| `app/routers/reports.py` | 报表中心全部 12 个接口 + PDF 导出 |
| `requirements.txt` | 新增 reportlab |

### 测试
- 111 个已有测试全部通过
- 12 个 v0.7 冒烟通过

## v0.8-release-candidate (2026-05-28)

学校内部正式交付候选版。

### 验收测试
- 新增 `scripts/test_acceptance.py` — 34 项验收测试
- 覆盖：登录测试(7)、RBAC权限(5)、核心数据(9)、业务功能(7)、新功能(6)
- 全部测试通过

### 全量测试结果（145 项全部通过）

| 测试套件 | 用例数 | 结果 |
|----------|:------:|:----:|
| RBAC 权限 | 32 | ✅ |
| 家长端 | 18 | ✅ |
| 考勤-请假闭环 | 14 | ✅ |
| 通知公告 | 16 | ✅ |
| 成绩-成长-AI | 14 | ✅ |
| 风险工单 | 17 | ✅ |
| 验收测试 | 34 | ✅ |
| **总计** | **145** | **✅** |

### 交付文档
| 文档 | 路径 | 说明 |
|------|------|------|
| 管理员手册 | `docs/admin_manual.md` | 学生/教师/班级管理、导入导出、审计、备份 |
| 教师手册 | `docs/teacher_manual.md` | 班主任/任课教师功能、成绩/作业/课表 |
| 运维手册 | `docs/ops_manual.md` | Docker/本地部署、环境变量、数据库备份、FAQ |

### 版本封版
- 版本冻结：v0.8-release-candidate
- 后续仅修复 bug，不新增功能
- 所有测试通过后准备 v1.0 正式版
