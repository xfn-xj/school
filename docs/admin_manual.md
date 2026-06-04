# 管理员手册

## 角色权限
| 角色 | 权限范围 |
|------|----------|
| system_admin | 跨校全权限 |
| school_admin | 本校管理 |
| teacher | 本班/任教班 |
| guardian | 自己孩子 |
| student | 自己 |

## 常用操作

### 学生管理
- 新增：`POST /api/students`
- 导入：`POST /api/excel/import/students`（先下载模板）
- 软删除：自动进入回收站

### 教师管理
- 新增教师档案 + 用户账号
- 任课关系：通过 TeacherClass 绑定

### 班级管理
- 创建班级时指定班主任
- 升年级操作：`POST /api/school-ops/grade-promotions`

### 考勤与请假
- 班主任批量晨检：`POST /api/attendance/batch`
- 审批请假：`POST /api/leave-requests/{id}/approve`

### 数据导出
| 报表 | 接口 |
|------|------|
| 学生花名册 | GET /api/reports/student-roster |
| 教师名单 | GET /api/reports/teacher-roster |
| 考勤月报 | GET /api/reports/attendance-monthly |
| 成绩报表 | GET /api/reports/grade-report |

### 审计日志
所有敏感操作自动记录在 audit_logs 表。
查看：`GET /api/audit-logs`

### 数据备份
```bash
# 创建备份
curl -X POST http://localhost:8001/api/backup/create -H "Authorization: Bearer <token>"

# 查看备份列表
curl http://localhost:8001/api/backup/list -H "Authorization: Bearer <token>"
```

### Excel 导入
1. 下载模板：`GET /api/excel/templates/students`
2. 填写数据
3. 上传导入：`POST /api/excel/import/students`
4. 检查导入结果（含错误行号）
