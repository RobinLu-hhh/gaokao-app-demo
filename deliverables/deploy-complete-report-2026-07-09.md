# 高考志愿填报 · 云部署完成报告

## 项目概况

| 组件 | 技术栈 | 端口 |
|------|--------|------|
| 前端 | Vue 3 + Vite + Pinia + Vant | 80 (对外) |
| 后端 | FastAPI + SQLAlchemy + DeepSeek LLM | 8000 (内网) |
| 数据库 | MySQL 8.0 | 3306 (内网) |

## 创建的文件清单

| 文件 | 用途 |
|------|------|
| `docker-compose.yml` | 一键编排 MySQL + Backend + Frontend |
| `.env` | 生产环境变量（内含真实密钥，已自动生成 JWT secret） |
| `.env.docker` | 环境变量模板（无密钥，可安全分享） |
| `deploy.sh` | 一键部署脚本 |
| `backend/Dockerfile` | Python 后端镜像（多阶段构建，非 root 运行） |
| `backend/.dockerignore` | 排除 .env、.venv、缓存文件 |
| `backend/app/db/init.sql` | 数据库 7 张表初始化 SQL |
| `frontend/Dockerfile` | Vue 前端镜像（Node 构建 + Nginx 服务） |
| `frontend/.dockerignore` | 排除 node_modules、dist |
| `frontend/nginx.conf` | Nginx 反向代理 + 静态文件服务 |

## 安全措施

- **.env 已加入 .gitignore** — 真实密钥不会进入版本控制
- **JWT_SECRET 已重新生成** — 通过 `openssl rand -hex 32` 生成 64 位随机串
- **MySQL root 密码已重新生成** — 随机 32 位 hex
- **MySQL 端口仅绑定 127.0.0.1** — 不对外暴露
- **Backend 以非 root 用户运行**
- **.dockerignore 排除 .env** — 密钥不会打包进 Docker 镜像

## 部署步骤

### 前置条件
- 一台 Linux 服务器（腾讯云 Lighthouse/CVM 推荐，Ubuntu 22.04+）
- 已安装 Docker & Docker Compose V2
- 开放防火墙端口 80（HTTP）

### 1. 上传项目到服务器
```bash
rsync -avz --exclude 'node_modules' --exclude '.venv' --exclude '.workbuddy' \
  ./ root@<服务器IP>:/opt/gaokao-zhiyuan/
```

### 2. 一键部署
```bash
cd /opt/gaokao-zhiyuan
bash deploy.sh
```

### 3. 验证
- 访问 `http://<服务器IP>` — 前端页面
- 访问 `http://<服务器IP>/api/v1/health` — 后端健康检查

## 架构图

```
用户浏览器 (HTTP/80)
      │
      ▼
┌──────────────┐      /api/*      ┌──────────────┐
│   Frontend   │ ─── reverse ───▶ │   Backend    │
│  Nginx :80   │     proxy        │  FastAPI :8000│
│  (Vue SPA)   │                  │  + DeepSeek   │
└──────────────┘                  └──────┬───────┘
                                        │
                                        ▼
                                 ┌──────────────┐
                                 │   MySQL 8.0  │
                                 │   :3306      │
                                 │ (仅内网访问)  │
                                 └──────────────┘
```

## 后续优化建议

1. **HTTPS** — 添加 SSL 证书（Let's Encrypt + Nginx）
2. **域名** — 绑定域名后修改 `CORS_ORIGINS` 环境变量
3. **备份** — 定期备份 `mysql_data` 卷
4. **监控** — 接入 Prometheus + Grafana 或腾讯云监控
5. **CI/CD** — GitHub Actions / 腾讯云 CODING 自动构建推送
