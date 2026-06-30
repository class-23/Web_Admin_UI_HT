# QuantClaw 管理端 - Docker 部署指南

## 📦 架构概览

本项目使用 Docker Compose 部署 **2 个服务**：

| 服务 | 镜像 | 作用 | 暴露端口 |
|------|------|------|----------|
| `web` | 自建（基于 `python:3.11-slim`） | Django + Gunicorn 后端 | 仅内网 |
| `nginx` | `nginx:1.25-alpine` | 反向代理 + 静态文件 | 80（443 备选） |

> ⚠️ **数据库使用 1Panel / 宝塔 部署的远程 PostgreSQL**（容器连接名 `postgresql`，外部地址 `6.6.6.66`），不部署在本项目容器内。连接信息在 `.env` 的 `PG_HOST` / `PG_PORT` / `PG_USER` / `PG_PASSWORD` / `PG_DBNAME` 中配置。

---

## 🚀 快速开始

### 1. 准备环境

服务器要求：
- **Docker** 20.10+ 且 **Docker Compose v2**（即 `docker compose` 命令）
- 服务器能访问远程 PostgreSQL（IP/端口可达）
- 开放 80（HTTP）端口

### 2. 上传项目

将项目所有文件上传到服务器（任一目录），例如 `/opt/quantclaw-admin/`。

**必须上传的文件**（其余可忽略）：
- `Dockerfile`
- `docker-compose.yml`
- `docker-entrypoint.sh`
- `nginx.conf`
- `.dockerignore`
- `requirements.txt`
- `admin_backend/` 整个目录
- `frontend/` 整个目录

### 3. 配置环境变量

```bash
cd /opt/quantclaw-admin
cp .env.example .env
nano .env   # 或 vi .env
```

**必填字段**（其他保持默认即可）：

```env
DJANGO_SECRET_KEY=<用 openssl rand -hex 50 生成>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=<你的域名,127.0.0.1,localhost>
PG_HOST=<远程 PG 地址，如 6.6.6.66>
PG_PORT=5432
PG_USER=<远程 PG 用户名>
PG_PASSWORD=<远程 PG 密码>
PG_DBNAME=quantclaw
```

### 4. 启动

```bash
docker compose up -d --build
```

### 5. 验证

```bash
# 查看容器状态
docker compose ps

# 实时查看日志
docker compose logs -f web      # 只看 web 服务
docker compose logs -f nginx    # 只看 nginx

# 健康检查
curl http://localhost/healthz
# 应返回 ok
```

浏览器访问 `http://<服务器IP>/`，默认超级管理员账号：`quantadmin`（密码在 Django 配置中硬编码）。

---

## 🔧 常用命令

| 命令 | 说明 |
|------|------|
| `docker compose up -d --build` | 构建并后台启动 |
| `docker compose down` | 停止并删除容器（保留数据卷） |
| `docker compose down -v` | **完全清理**（删除数据卷，慎用） |
| `docker compose restart web` | 重启 web 服务 |
| `docker compose logs -f` | 实时查看所有日志 |
| `docker compose exec web bash` | 进入 web 容器调试 |
| `docker compose exec web python manage.py createsuperuser` | Django 命令行操作 |
| `docker system prune -a` | 清理无用镜像/缓存 |

---

## 📁 数据持久化

| 数据 | 存储位置 | 备注 |
|------|----------|------|
| PostgreSQL 数据 | **1Panel / 宝塔 容器 `postgresql`** | 通过 6.6.6.66:5432 外部连接 |
| Django 静态文件 | `quantclaw-static` Docker 卷 | 由 `collectstatic` 自动生成 |
| 容器日志 | Docker 日志驱动 | 默认本地，重启可配置 |

---

## 🔌 1Panel / 宝塔 数据库集成

本项目使用 1Panel 部署的 PostgreSQL，1Panel 面板会同时显示**两个连接地址**：

| 类型 | 地址 | 用途 |
|------|------|------|
| 容器连接 | `postgresql` | 仅在 1Panel 内部 Docker 网络中可解析（容器名） |
| 外部连接 | `6.6.6.66` | 跨主机/跨容器访问时使用 |

**本项目 web 容器采用外部连接方式**，`.env` 中配置：

```env
PG_HOST=6.6.6.66
PG_PORT=5432
PG_USER=postgresql
PG_PASSWORD=123postgresql
PG_DBNAME=quantclaw
```

> 💡 **进阶**：如果想让 web 容器直接通过 `postgresql` 主机名访问（无需经过 6.6.6.66），需将 web 容器的网络加入 1Panel 的 Docker 网络。配置较复杂，不推荐。

---

## 🌐 反向代理 / HTTPS（可选）

如需 HTTPS（Nginx 内置）：

1. 准备证书文件 `cert.pem` 和 `key.pem`，放到 `./certs/` 目录
2. 编辑 `docker-compose.yml`，取消注释：
   ```yaml
   ports:
     - "443:443"
   volumes:
     - ./certs:/etc/nginx/certs:ro
   ```
3. 编辑 `nginx.conf`，添加 `listen 443 ssl;` 段（参考官方 nginx 文档）
4. `docker compose restart nginx`

如需用 **外部 Nginx / CDN / 宝塔面板** 反代 80 端口：直接反代到本机 80 即可。

---

## 🐛 故障排查

### 容器启动失败

```bash
docker compose logs web
```

| 报错 | 原因 | 解决 |
|------|------|------|
| `PostgreSQL 在 60 次重试后仍不可用` | 远程 PG 不可达 | 检查 `.env` 中 PG 连接信息；检查服务器能否 `ping` 远程 PG |
| `psycopg2.OperationalError: could not translate host name` | DNS 问题 | PG_HOST 应填 IP，非域名 |
| `django.db.utils.ProgrammingError: relation does not exist` | 数据库表未创建 | `docker compose exec web python manage.py migrate` |
| `DisallowedHost at /` | ALLOWED_HOSTS 未配置域名 | 在 `.env` 加 `DJANGO_ALLOWED_HOSTS=<你的域名>` |
| 前端 CSS/JS 404 | 静态文件未收集 | `docker compose restart web` 重跑 collectstatic |

### 重置静态文件

```bash
docker compose exec web rm -rf /app/admin_backend/static/*
docker compose restart web
```

### 完全重建（保留数据卷）

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

### 完全重建（清空数据）

```bash
docker compose down -v     # 会删除 quantclaw-static 卷
docker compose build --no-cache
docker compose up -d
```

---

## 🔐 安全建议

1. **生产环境务必修改 `DJANGO_SECRET_KEY`**：用 `openssl rand -hex 50` 生成
2. **生产环境务必设置 `DJANGO_DEBUG=False`**
3. **不要将 `.env` 提交到 git**（已在 `.gitignore` 中）
4. **数据库密码使用强密码**（建议 16+ 字符、含大小写数字符号）
5. **启用 HTTPS**：参考上文"HTTPS"章节
6. **定期更新镜像**：
   ```bash
   docker compose pull nginx
   docker compose build --pull web
   docker compose up -d
   ```

---

## 📊 资源建议

| 用户量 | CPU | 内存 | 磁盘 |
|--------|-----|------|------|
| < 100 | 1 核 | 1 GB | 10 GB |
| 100-1000 | 2 核 | 2 GB | 20 GB |
| > 1000 | 4 核+ | 4 GB+ | 50 GB+ |

Gunicorn workers 默认 4，可通过 `.env` 中 `GUNICORN_WORKERS` 调整（建议 = CPU 核数 × 2 + 1）。
