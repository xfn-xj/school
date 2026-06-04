# 运维手册

## 系统架构
```
Nginx:80 → Vue 前端 (静态)
        → /api/* → FastAPI:8001 → PostgreSQL/SQLite
                                 → Redis (可选)
```

## 启动方式

### 本地开发
```bash
pip install -r requirements.txt
python -m app.seed
python -m scripts.init_demo_data
uvicorn app.main:app --reload
cd frontend && npm install && npm run dev
```

### Docker 部署
```bash
cp .env.example .env
docker compose up -d
```

## 环境变量
| 变量 | 默认值 | 说明 |
|------|--------|------|
| DATABASE_URL | sqlite:///./hycampus.db | 数据库连接 |
| SECRET_KEY | (内置默认) | JWT 密钥 |
| CORS_ORIGINS | * | 跨域来源 |
| UPLOAD_DIR | uploads | 附件存储目录 |
| BACKUP_DIR | backups | 备份目录 |

## 数据库管理

### PostgreSQL
```bash
# 备份
docker compose exec db pg_dump -U hycampus hycampus > backup.sql

# 恢复
cat backup.sql | docker compose exec -T db psql -U hycampus

# 进入控制台
docker compose exec db psql -U hycampus
```

### SQLite
```bash
# 备份
cp hycampus.db hycampus_backup.db

# 检查
sqlite3 hycampus.db ".tables"
```

## 日志查看
```bash
docker compose logs -f backend
docker compose logs -f nginx
```

## 健康检查
```bash
curl http://localhost:8001/api/school-ops/health
# 返回 {"status":"healthy","db_connected":true}
```

## 常见问题
| 问题 | 解决方案 |
|------|----------|
| 端口被占用 | `netstat -ano | grep :8001` → `taskkill //F //PID <pid>` |
| 数据库锁定 | 删除 hycampus.db 后重新 seed |
| 附件上传失败 | 检查 uploads/ 目录权限 |
