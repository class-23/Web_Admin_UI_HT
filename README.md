﻿# QuantClaw 管理端

> QuantClaw 设备管理系统的独立管理后台。
> Django 4.2 LTS + DRF + PostgreSQL + 原生 HTML/CSS/JS 单页应用。

---

## 目录

- [项目概述](#项目概述)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [快速开始（本地开发）](#快速开始本地开发)
- [Docker 部署](#docker-部署)
- [API 端点一览](#api-端点一览)
- [角色与权限](#角色与权限)
- [设计原则](#设计原则)
- [常见运维命令](#常见运维命令)
- [环境变量说明](#环境变量说明)

---

## 项目概述

QuantClaw 管理端是 QuantClaw 设备管理系统的**管理员网站**，与用户端网站**共享同一个 PostgreSQL 数据库**，但以只读或受限写入的方式操作现有数据表，同时新建管理员专属的数据表。

### 核心原则

| 原则 | 说明 |
|------|------|
| **不修改现有表结构** | `users`、`devices`、`ssh_configs`、`settings` 四张表的结构完全不动 |
| **独立 Django 项目** | 管理端网站是一个独立的 Django 项目，与用户端网站解耦 |
| **共用数据库** | 连接同一个 PostgreSQL `quantclaw` 数据库 |
| **ORM 映射现有表** | 通过 `Meta.managed = False` 将现有表映射为 Django Model，实现只读/安全写入 |
| **新建表归 Django 管理** | `device_versions` 和 `admin_operation_logs` 由 Django Migration 管理 |

---

## 技术栈

| 层 | 技术 | 版本 | 说明 |
|---|---|---|---|
| 后端框架 | Django | 4.2 LTS | 长期支持版本 |
| API 框架 | Django REST Framework | 3.14+ | 序列化、认证、权限体系 |
| 数据库 | PostgreSQL | — | 远程 PG，1Panel / 宝塔 部署 |
| 数据库驱动 | psycopg2-binary | 2.9+ | — |
| 认证方式 | Session + CSRF Token | — | 管理员后台使用 Session 认证 |
| 密码哈希 | bcrypt | 4.0+ | 与现有 users 表密码格式一致 |
| CORS | django-cors-headers | 4.0+ | 跨域安全配置 |
| 队列 | Redis | 7+ | 手机号变更临时队列、云端 API 队列 |
| 前端 | 原生 HTML/CSS/JS（无框架） | — | 单页面应用 SPA |
| 图表 | Chart.js | — | 饼图/柱状图/折线图 |
| 字体 | Inter | — | 现代无衬线字体 |
| 图标 | SVG 内联（Heroicons 风格） | — | — |
| WSGI 服务器 | Gunicorn | 22.0+ | 生产环境部署 |
| 容器编排 | Docker + Docker Compose | — | 单服务编排 |

---

## 项目结构

```
Web_Admin_UI_HT/
├── main.py                     # 一键启动脚本（本地开发）
├── requirements.txt            # Python 依赖
├── Dockerfile                  # 多阶段构建（builder + 运行阶段）
├── docker-compose.yml          # 单服务编排（web + redis，DB 在外部）
├── docker-entrypoint.sh        # 容器入口：等 PG → collectstatic → migrate → gunicorn
├── .env.example                # 环境变量模板
├── admin_backend/              # Django 项目
│   ├── manage.py
│   ├── admin_backend/          # 项目配置包
│   │   ├── settings.py         # 全局配置
│   │   ├── urls.py             # 根路由
│   │   ├── views.py            # index / healthz
│   │   └── wsgi.py / asgi.py
│   ├── apps/                   # 业务模块
│   │   ├── common/             # 公共工具与常量
│   │   │   ├── utils.py        # get_client_ip / write_operation_log
│   │   │   ├── constants.py    # 角色码、状态码、颜色映射
│   │   │   └── middleware.py   # GlobalExceptionMiddleware
│   │   ├── auth_app/           # 认证 + 用户/设备管理
│   │   │   ├── models.py       # User/Device/SshConfig/UserSetting/AdminOperationLog
│   │   │   ├── views.py        # login/logout/me + 用户/设备 CRUD
│   │   │   ├── cloud_views.py  # 云端手机号更新 API
│   │   │   ├── backends.py     # SuperAdminBackend / AdminUserBackend
│   │   │   ├── middleware.py   # AdminAuthMiddleware
│   │   │   ├── permissions.py  # require_admin / require_superadmin 装饰器
│   │   │   ├── serializers.py  # 用户/设备序列化器
│   │   │   ├── device_client.py        # 设备端 HTTP 客户端
│   │   │   └── redis_phone_queue.py    # Redis 手机号更新队列
│   │   ├── device_app/         # 设备版本管理
│   │   │   ├── models.py       # DeviceVersion（Django 全管）
│   │   │   ├── views.py        # 版本 CRUD + 发布切换
│   │   │   └── serializers.py
│   │   └── dashboard_app/      # 仪表盘
│   │       ├── views.py        # 5 个图表视图
│   │       └── analytics.py    # 原生 SQL 聚合查询
│   └── logs/                   # 日志目录（运行时生成）
├── frontend/                   # 前端静态资源
│   ├── index.html              # 单页面 SPA
│   ├── css/                    # 11 个 CSS 文件
│   │   ├── variables.css       # 设计令牌（颜色、间距、阴影、圆角）
│   │   ├── reset.css           # CSS Reset
│   │   ├── layout.css          # 布局样式
│   │   ├── login.css           # 登录页样式
│   │   ├── sidebar.css         # 侧边栏样式
│   │   ├── components.css      # 通用组件（按钮、表单、模态框、Toast）
│   │   ├── user-management.css # 用户管理面板样式
│   │   ├── admin-management.css# 管理员管理样式
│   │   ├── device-version.css  # 设备版本面板样式
│   │   ├── dashboard.css       # 仪表盘面板样式
│   │   └── responsive.css      # 响应式断点
│   ├── js/                     # JS 文件
│   │   ├── utils.js            # 工具函数
│   │   ├── _pure_utils.js      # 纯函数库（可 Node 测试）
│   │   ├── api.js              # 全部 API 封装 + 统一拦截
│   │   ├── auth.js             # 认证管理
│   │   ├── router.js           # 路由与导航
│   │   ├── components.js       # 通用组件（Toast/Modal）
│   │   ├── user-management.js  # 用户列表 + 设备 CRUD
│   │   ├── device-version.js   # 设备版本管理
│   │   ├── dashboard.js        # Chart.js 图表渲染
│   │   └── version-check.js    # 用户端版本检测（可被外部嵌入）
│   ├── assets/icons/           # SVG 图标
│   └── test/                   # Vitest 单元测试
└── docs/                       # 设计文档
    ├── admin_backend_design.md
    ├── admin_frontend_design.md
    └── docker_deployment.md
```

---

## 快速开始（本地开发）

### 前置条件

- Python 3.11+
- 可访问的 PostgreSQL 数据库（`quantclaw`）

### 步骤

```bash
# 1. 克隆项目
git clone <repo-url> Web_Admin_UI_HT
cd Web_Admin_UI_HT

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 PostgreSQL 连接信息

# 3. 创建虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\activate    # Windows
source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt

# 4. 一键启动
python main.py
```

启动后访问 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)。

### 手动启动（无 main.py）

```bash
cd admin_backend
python manage.py migrate
python manage.py runserver 8000
```

### 生成超级管理员密码哈希

```bash
python admin_backend/manage.py generate_superadmin_hash --password=your_password
# 将生成的哈希填入 settings.py 的 SUPER_ADMINS 中
```

### 运行测试

```bash
python admin_backend/manage.py test --settings=admin_backend.test_settings
```

---

## Docker 部署

### 构建与启动

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env，填入 PostgreSQL 连接信息

# 2. 构建并启动
docker compose up -d --build

# 3. 查看日志
docker compose logs -f

# 4. 停止
docker compose down
```

容器启动后访问 [http://localhost:8083/](http://localhost:8083/)（宿主机端口映射）。

### 启动流程（docker-entrypoint.sh）

1. 等待 PostgreSQL 就绪（最多 120 秒）
2. 收集 Django 静态文件（`collectstatic --noinput --clear`）
3. 复制前端资源（css/js/assets/lib）到 `STATIC_ROOT`
4. 执行数据库迁移（`migrate --noinput`）
5. 启动 Gunicorn（workers × 2 threads）

### 一键部署脚本

```bash
# Windows → 服务器 scp 上传
powershell -File deploy-upload.ps1

# 服务器端部署（需 SSH 登录后执行）
bash deploy-server.sh
```

---

## 功能模块

系统按业务划分为以下核心模块，详细的接口与权限信息请参考源码及内部设计文档。

- **认证模块**：基于 Session 的管理员登录、登出、当前用户信息
- **用户管理**：用户列表、详情、角色变更、设备增删改查
- **设备版本管理**：固件版本的增删改查与发布状态切换
- **仪表盘**：用户/设备总量、状态分布、注册趋势等多维度统计图表
- **云端对接**：与用户端服务器协同处理设备手机号更新等异步任务
- **审计日志**：关键操作记录（操作人、IP、详情）

接口响应统一采用 `{ code, message, data }` 结构，便于前后端约定与异常处理。

---

## 安全说明

系统采用最小化暴露原则：

- 内部接口细节（路由、字段、权限判断逻辑）不公开，统一在源码与内部文档中维护
- 关键操作均记录审计日志，可追溯到操作人与来源 IP
- 生产环境强制关闭调试模式、屏蔽异常堆栈，避免内部信息泄露
- 跨域访问通过环境变量配置白名单进行严格控制
- 敏感配置（如超级管理员账号）采用硬编码方式，不通过接口暴露或修改

详细的安全设计请阅读 [后端架构设计](docs/admin_backend_design.md)。

---

## 设计原则

### 前端

- 单页面 SPA 结构，纯原生 JS 实现，无前端框架依赖
- 通过 CSS 设计令牌统一管理颜色、间距、阴影、圆角等风格变量
- 数据密集型仪表盘布局，多图表/卡片组合，信息密度高
- 响应式适配，移动端使用折叠式侧栏

### 后端

- 标准化响应结构 `{ code, message, data }`
- 中间件链统一处理跨域、会话、安全、异常等横切关注点
- 关键操作落库审计日志，便于事后追溯
- 与用户端系统解耦，独立部署、可独立演进

### 业务说明

本系统面向内部管理员使用，主要承担用户管理、设备管理、固件版本发布与系统数据可视化等职责。具体的业务流程在内部设计文档中详细描述。

---

## 常见运维命令

```bash
# 数据库迁移
python admin_backend/manage.py migrate --noinput

# 查看迁移计划
python admin_backend/manage.py showmigrations --plan

# 创建新迁移
python admin_backend/manage.py makemigrations

# 收集静态文件
python admin_backend/manage.py collectstatic --noinput

# 生成超级管理员密码哈希
python admin_backend/manage.py generate_superadmin_hash --password=<your_password>

# Django Shell
python admin_backend/manage.py shell

# 运行测试
python admin_backend/manage.py test --settings=admin_backend.test_settings

# 前端单元测试（vitest）
cd frontend && npm test
```

---

## 环境变量说明

| 变量名 | 默认值 | 说明 |
|---|---|---|
| `DJANGO_SECRET_KEY` | — | Django 密钥 |
| `DJANGO_DEBUG` | `False` | 调试模式 |
| `DJANGO_ALLOWED_HOSTS` | `localhost` | 允许的主机名 |
| `PG_HOST` | `localhost` | PostgreSQL 地址 |
| `PG_PORT` | `5432` | PostgreSQL 端口 |
| `PG_USER` | — | PostgreSQL 用户名 |
| `PG_PASSWORD` | — | PostgreSQL 密码 |
| `PG_DBNAME` | — | PostgreSQL 数据库名 |
| `DJANGO_SESSION_COOKIE_AGE` | `2592000` | Session 有效期（秒，默认 30 天） |
| `DJANGO_SESSION_COOKIE_SECURE` | `false` | Session Cookie Secure 标志 |
| `DJANGO_CSRF_COOKIE_SECURE` | `false` | CSRF Cookie Secure 标志 |
| `DJANGO_CORS_ALLOWED_ORIGINS` | `http://localhost:8083,http://127.0.0.1:8083` | CORS 跨域白名单 |
| `DJANGO_NUM_PROXIES` | `0` | 反代跳数（用于 IP 获取） |
| `GUNICORN_WORKERS` | `4` | Gunicorn worker 数 |
| `GUNICORN_THREADS` | `2` | Gunicorn 线程数 |
| `GUNICORN_LOG_LEVEL` | `info` | Gunicorn 日志级别 |
| `REDIS_HOST` | `redis` | Redis 地址 |
| `REDIS_PORT` | `6379` | Redis 端口 |
| `REDIS_DB` | `0` | Redis 数据库编号 |
| `REDIS_PASSWORD` | — | Redis 密码 |
| `PHONE_UPDATE_REDIS_TTL` | `604800` | 手机号更新队列 TTL（秒，默认 7 天） |
| `DEVICE_PHONE_API_TIMEOUT` | `5.0` | 设备 API 调用超时（秒） |

---

## 关联文档

- [后端架构设计](docs/admin_backend_design.md)
- [前端架构设计](docs/admin_frontend_design.md)
- [Docker 部署指南](docs/docker_deployment.md)
- [云端手机号更新 API 文档](docs/cloud-phone-update-api.md)
- [手机号更新云 API 文档](phone-update-cloud-api.md)

---

## License

本项目为 QuantClaw 设备管理系统的内部管理工具。
