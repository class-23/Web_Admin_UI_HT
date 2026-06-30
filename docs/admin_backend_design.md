# QuantClaw 管理员网站后端设计文档

> **版本**：v2.0  
> **最后更新**：2026-06-05  
> **状态**：设计定稿，已实施

---

## 目录

1. [项目概述与技术选型](#一项目概述与技术选型)
2. [Django 项目结构与模块划分](#二django-项目结构与模块划分)
3. [数据模型设计](#三数据模型设计)
4. [超级管理员配置方案](#四超级管理员配置方案)
5. [认证系统设计](#五认证系统设计)
6. [权限控制实现](#六权限控制实现)
7. [API 接口规范](#七api-接口规范)
8. [视图函数设计](#八视图函数设计)
9. [序列化器设计](#九序列化器设计)
10. [用户仪表盘数据聚合与统计逻辑](#十用户仪表盘数据聚合与统计逻辑)
11. [安全考虑](#十一安全考虑)
12. [数据库连接配置](#十二数据库连接配置)

---

## 一、项目概述与技术选型

### 1.1 项目背景

用户端网站已上线运行，使用 PostgreSQL + psycopg2 原生 SQL（无 ORM），数据库名为 `quantclaw`。现在需要基于 Django 框架独立构建一个管理员网站后端，与用户端网站共享同一个 PostgreSQL 数据库，但以只读或受限写入的方式操作现有数据表，同时新建管理员专属的数据表。

### 1.2 核心原则

| 原则 | 说明 |
|------|------|
| **不修改现有表结构** | `users`、`devices`、`ssh_configs`、`settings` 四张表的结构完全不动 |
| **独立 Django 项目** | 管理员网站是一个独立的 Django 项目，与用户端网站解耦 |
| **共用数据库** | 连接同一个 PostgreSQL `quantclaw` 数据库 |
| **ORM 映射现有表** | 通过 `Meta.managed = False` 将现有表映射为 Django Model，实现只读/安全写入 |
| **新建表归 Django 管理** | `device_versions` 和 `admin_operation_logs` 由 Django Migration 管理 |

### 1.3 技术选型

| 技术项 | 选型 | 版本建议 | 说明 |
|--------|------|----------|------|
| Web 框架 | Django | 4.2 LTS | 长期支持版本，稳定可靠 |
| API 框架 | Django REST Framework | 3.14+ | 强大的序列化、认证、权限体系 |
| 数据库驱动 | psycopg2 | 2.9+ | PostgreSQL 官方推荐驱动 |
| 认证方式 | Session + CSRF Token | — | 管理后台使用服务端 Session 更安全 |
| 密码哈希 | bcrypt | — | 与现有 users 表密码格式保持一致 |
| 前端（参考） | Django Templates / 独立 SPA | — | 后端只提供 API，前端可独立开发 |

> **为什么不用 JWT**：管理员网站是内部工具，用户量少，Session 认证更简单安全，天然防 CSRF（配合 Django 内置 CSRF 中间件）。用户端网站使用 JWT 是服务于无状态 API，两者场景不同。

---

## 二、Django 项目结构与模块划分

> **说明**：Django 中的 "App" 是 Django 的专有术语，指的是**功能模块/组件**，不是手机 App。这里设计的是**管理员网站**的后端，前端通过浏览器访问。

### 2.1 项目目录结构

```
quantclaw-admin/                    # 项目总根目录（前后端统一文件夹）
├── requirements.txt                # Python 依赖（项目级，供后端使用）
├── .env                            # 环境变量（项目级，不纳入版本控制）
│
├── admin_backend/                  # Django 后端项目目录
│   ├── manage.py                   # Django 管理入口
│   ├── admin_backend/              # 项目配置包
│   │   ├── __init__.py
│   │   ├── settings.py             # 全局配置（数据库、超级管理员等）
│   │   ├── urls.py                 # 根 URL 路由
│   │   ├── wsgi.py                 # WSGI 入口
│   │   └── asgi.py                 # ASGI 入口
│   ├── apps/                       # 业务应用目录
│   │   ├── __init__.py
│   │   ├── common/                 # 公共模块（跨 App 共享）
│   │   │   ├── __init__.py
│   │   │   ├── utils.py            # 通用工具函数（日志写入、CSRF 辅助、IP 获取等）
│   │   │   └── constants.py        # 公共常量（角色码、状态码、颜色映射等）
│   │   ├── auth_app/               # 认证与用户管理应用
│   │   │   ├── __init__.py
│   │   │   ├── models.py           # 现有表映射 + 操作日志模型
│   │   │   ├── serializers.py      # 用户、设备序列化器
│   │   │   ├── views.py            # 用户管理、管理员账号管理视图
│   │   │   ├── urls.py             # 认证 + 用户管理路由
│   │   │   ├── backends.py         # 自定义认证后端
│   │   │   ├── permissions.py      # 角色权限类
│   │   │   └── admin.py            # Django Admin 注册（可选）
│   │   ├── device_app/             # 设备管理应用
│   │   │   ├── __init__.py
│   │   │   ├── models.py           # device_versions 模型
│   │   │   ├── serializers.py      # 设备版本序列化器
│   │   │   ├── views.py            # 设备版本管理视图
│   │   │   └── urls.py             # 设备管理路由
│   │   └── dashboard_app/          # 仪表盘应用
│   │       ├── __init__.py
│   │       ├── views.py            # 仪表盘数据聚合视图
│   │       ├── urls.py             # 仪表盘路由
│   │       └── analytics.py        # 数据统计与聚合逻辑
│   └── static/                     # Django Admin 静态文件（collectstatic 目标目录）
│
└── frontend/                       # 前端静态页面项目目录
    ├── index.html                  # 主入口页面（含登录表单 + 管理界面）
    ├── css/                        # 样式文件
    ├── js/                         # JavaScript 脚本
    ├── assets/                     # 静态资源（SVG 图标等）
    └── lib/                        # 第三方库（Chart.js 等）
```

### 2.2 模块职责划分

| 模块 | 职责 | 管理的表 |
|-----|------|----------|
| `common` | 公共工具函数、常量定义（操作类型、角色码、角色中文标签映射、状态颜色映射）、日志写入、IP 获取 | 无（纯工具模块，不直接操作数据库） |
| `auth_app` | 登录/登出、用户列表管理、管理员账号权限变更、操作日志 | `users`（映射）、`devices`（映射）、`admin_operation_logs`（新建） |
| `device_app` | 设备版本号与版本链接的增删改查 | `device_versions`（新建） |
| `dashboard_app` | 用户仪表盘数据聚合、图表数据生成 | 只读查询 `users`、`devices` |

### 2.3 命名规范

为保持前后端代码风格一致，制定以下统一命名规范：

#### 目录与文件命名

| 层级 | 后端（Python/Django） | 前端（HTML/CSS/JS） | 说明 |
|------|----------------------|---------------------|------|
| 模块/包目录 | `snake_case`（如 `auth_app`、`device_app`、`common`） | `kebab-case`（如 `css/`、`js/`、`assets/`） | Python 用下划线，Web 用连字符 |
| Python 文件 | `snake_case.py`（如 `views.py`、`models.py`） | `kebab-case.js`（如 `user-management.js`、`components.js`） | Django 约定文件名用下划线，前端用连字符 |
| CSS 文件 | — | `kebab-case.css`（如 `user-management.css`、`device-version.css`） | 与对应 JS 和页面保持一致 |
| HTML 文件 | — | `kebab-case.html`（如 `index.html`） | 全小写 |
| 配置/数据文件 | `UPPER_SNAKE`（如 `SUPER_ADMINS`） | `kebab-case` | 常量大写+下划线 |

#### 模块命名对应关系

前后端功能模块的命名虽采用不同风格，但语义上一一对应：

| 功能 | 后端模块 | 前端 JS 文件 | 前端 CSS 文件 |
|------|---------|-------------|-------------|
| 认证与用户管理 | `auth_app/` | `auth.js` + `user-management.js` | `user-management.css` |
| 设备版本管理 | `device_app/` | `device-version.js` | `device-version.css` |
| 仪表盘 | `dashboard_app/` | `dashboard.js` | `dashboard.css` |
| 登录页 | `auth_app/`（登录视图） | `auth.js` | `login.css` |
| 管理员账号管理 | `auth_app/`（角色管理视图） | `admin-management.js` | `admin-management.css` |
| 通用组件/工具 | `common/` | `components.js` + `utils.js` | `components.css` |

#### 其他约定

- **常量定义**：后端公共常量统一放在 `apps/common/constants.py`；前端常量在对应 JS 文件顶部定义
- **API 路径**：后端 URL 路由使用 `kebab-case`（如 `device-versions/`、`user-stats/`）
- **静态资源**：前端 `assets/` 目录存放 SVG 图标等静态文件；后端 `static/` 仅用于 `collectstatic`
- **环境变量**：后端 `.env` 使用 `UPPER_SNAKE`（如 `PG_USER`、`DJANGO_SECRET_KEY`）

---

## 三、数据模型设计

### 3.1 现有表映射（`apps/auth_app/models.py`）

使用 `Meta.managed = False` 将 PostgreSQL 中已有的四张表映射为 Django ORM Model，确保 Django 不会尝试创建或修改这些表。

```python
# apps/auth_app/models.py
from django.db import models


class User(models.Model):
    """映射现有 users 表 —— 只读为主，仅 role 字段可更新"""
    phone = models.CharField(max_length=20, unique=True)
    username = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=255)
    password_changed_at = models.DateTimeField()
    role = models.CharField(max_length=32, default='role_usr_8f7d')
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users'
        ordering = ['-created_at']
        verbose_name = '用户'
        verbose_name_plural = '用户'

    def __str__(self):
        return f"{self.username} ({self.phone})"


class Device(models.Model):
    """映射现有 devices 表 —— 完全只读"""
    user = models.ForeignKey(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        related_name='devices'
    )
    device_name = models.CharField(max_length=100, default='')
    mac = models.CharField(max_length=17)
    hostname = models.CharField(max_length=128, default='')
    model = models.CharField(max_length=128, default='')
    firmware_version = models.CharField(max_length=64, default='')
    ip = models.CharField(max_length=64, default='')
    ssid = models.CharField(max_length=128, default='')
    internet_available = models.BooleanField(default=False)
    status = models.CharField(max_length=32, default='registered')
    heartbeat_interval_sec = models.IntegerField(default=60)
    ttyd_enabled = models.BooleanField(default=False)
    ttyd_port = models.IntegerField(default=7681)
    mdns_host = models.CharField(max_length=128, default='')
    http_port = models.IntegerField(default=80)
    access_scope = models.CharField(max_length=32, default='lan')
    interfaces_json = models.TextField(null=True, blank=True)
    device_secret = models.CharField(max_length=100, default='')
    is_quant = models.BooleanField(default=False)
    paired_at = models.DateTimeField(null=True, blank=True)
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'devices'
        ordering = ['-last_seen_at']
        verbose_name = '设备'
        verbose_name_plural = '设备'


class SshConfig(models.Model):
    """映射现有 ssh_configs 表 —— 完全只读"""
    user = models.OneToOneField(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        primary_key=True,
        related_name='ssh_config'
    )
    host = models.CharField(max_length=255, default='')
    port = models.IntegerField(default=22)
    username = models.CharField(max_length=100, default='')
    password = models.CharField(max_length=255, default='')
    remote_path = models.CharField(max_length=500, default='/home/quant')
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'ssh_configs'
        verbose_name = 'SSH 配置'
        verbose_name_plural = 'SSH 配置'


class UserSetting(models.Model):
    """映射现有 settings 表 —— 完全只读"""
    user = models.OneToOneField(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        primary_key=True,
        related_name='settings'
    )
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'settings'
        verbose_name = '用户设置'
        verbose_name_plural = '用户设置'
```

**设计意图说明**：

- `on_delete=models.DO_NOTHING`：因为管理员网站不修改现有表结构，外键约束已在数据库层面定义，Django ORM 层面不做级联操作，避免误删。
- `db_column='user_id'`：显式指定数据库列名，确保与现有 PostgreSQL 列名完全一致。
- `db_table`：显式指定表名，与现有表名完全匹配。
- `related_name`：为反向查询提供语义化名称（`user.devices.all()`）。
- `interfaces_json` 使用 `TextField` 存储，因为数据库中是 `TEXT` 类型，不是 `JSONB`。

### 3.2 新建表：设备版本管理（`apps/device_app/models.py`）

```python
# apps/device_app/models.py
from django.db import models


class DeviceVersion(models.Model):
    """设备固件版本管理 —— Django 完全管理"""
    version = models.CharField(
        max_length=64,
        unique=True,
        help_text='固件版本号，如 1.0.0、2.1.0-beta'
    )
    release_url = models.URLField(
        max_length=500,
        help_text='固件下载/发布链接'
    )
    release_notes = models.TextField(
        blank=True,
        default='',
        help_text='版本发布说明'
    )
    is_active = models.BooleanField(
        default=True,
        help_text='是否启用（可软下线旧版本）'
    )
    is_published = models.BooleanField(
        default=False,
        help_text='是否已发布（发布状态，默认未发布）'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'device_versions'
        ordering = ['-created_at']
        verbose_name = '设备版本'
        verbose_name_plural = '设备版本'

    def __str__(self):
        return f"v{self.version}"
```

**设计意图说明**：

- `version` 设置 `unique=True`：防止重复添加相同版本号。
- `is_active` 字段：支持软下线旧版本，而不是物理删除，保留历史记录。
- `is_published` 字段：新版本默认未发布，管理员发布后才对用户端可见。支持双向切换（发布⇄取消发布）。
- `release_notes`：预留发布说明字段，方便管理员记录每个版本的变更内容。
- 此表完全由 Django Migration 管理，运行 `python manage.py makemigrations && migrate` 即可创建。

### 3.3 新建表：管理员操作日志（`apps/auth_app/models.py`）

```python
# apps/auth_app/models.py（追加内容）

class AdminOperationLog(models.Model):
    """管理员操作审计日志 —— Django 完全管理"""
    OPERATION_CHOICES = [
        ('LOGIN', '登录'),
        ('LOGOUT', '登出'),
        ('CHANGE_ROLE', '权限变更'),
        ('ADD_VERSION', '添加版本'),
        ('UPDATE_VERSION', '更新版本'),
        ('DELETE_VERSION', '删除版本'),
        ('VIEW_USERS', '查看用户列表'),
        ('VIEW_USER_DETAIL', '查看用户详情'),
        ('VIEW_VERSIONS', '查看版本列表'),
        ('VIEW_DASHBOARD', '查看仪表盘'),
    ]

    operator_username = models.CharField(
        max_length=150,
        help_text='执行操作的管理员用户名（超级管理员为 "superadmin"）'
    )
    operation = models.CharField(
        max_length=32,
        choices=OPERATION_CHOICES,
    )
    target = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='操作对象（如目标用户名、版本号）'
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        help_text='操作详情（JSON 格式，存储变更前后值等）'
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='操作来源 IP'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'admin_operation_logs'
        ordering = ['-created_at']
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        indexes = [
            models.Index(fields=['operator_username'], name='idx_log_operator'),
            models.Index(fields=['operation'], name='idx_log_operation'),
            models.Index(fields=['-created_at'], name='idx_log_created'),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.operator_username} - {self.get_operation_display()}"
```

**设计意图说明**：

- `OPERATION_CHOICES`：枚举所有可审计的操作类型，便于日志分类检索。
- `detail` 使用 `JSONField`：灵活存储操作详情，如角色变更时记录 `{"from": "role_usr_8f7d", "to": "role_adm_3k9p"}`。
- `ip_address`：记录操作来源 IP，满足安全审计要求。
- 合建索引：`idx_log_operator` 用于按管理员查询，`idx_log_created` 用于按时间排序。

### 3.4 ER 关系图（新增部分）

```mermaid
erDiagram
    users ||--o{ devices : "user_id (FK)"
    users ||--o| ssh_configs : "user_id (PK/FK)"
    users ||--o| settings : "user_id (PK/FK)"
    admin_operation_logs {
        int id PK
        string operator_username
        string operation
        string target
        jsonb detail
        inet ip_address
        datetime created_at
    }
    device_versions {
        int id PK
        string version UK
        string release_url
        string release_notes
        bool is_active
        datetime created_at
        datetime updated_at
    }
```

> 注：`users`、`devices`、`ssh_configs`、`settings` 为现有表，上图中仅展示关联关系，完整字段见 `databases.md`。  
> `admin_operation_logs` 和 `device_versions` 为管理员网站新建表。

---

## 四、超级管理员配置方案

### 4.1 设计思路

超级管理员账号不存储在数据库中，而是在 Django 配置文件 `settings.py` 中通过 Python 字典硬编码。这样做的好处：

1. **安全性**：无法通过 SQL 注入或数据库泄露获取超级管理员凭证。
2. **兜底机制**：即使数据库中的管理员账号出现问题，超级管理员始终可用。
3. **简单直接**：无需额外的数据库迁移或种子数据。

### 4.2 配置示例（`admin_backend/settings.py`）

```python
# admin_backend/settings.py

# ============================================================
# 超级管理员配置（硬编码，不存入数据库）
# 格式：{用户名: bcrypt密码哈希}
# ============================================================
SUPER_ADMINS = {
    "quantadmin": "$2b$12$0votHSOkbYIKOD3.lttWn.3OWy4W5FZZczjDk1D04y6FcjNU3PVBC",  # 密码: quantclaw12345678
    # 可配置多个超级管理员账号
    # "quantadmin2": "$2b$12$...",
}

# 超级管理员密码明文（仅用于开发阶段快速生成哈希）
# 生产环境务必删除此配置，仅保留 SUPER_ADMINS 中的 bcrypt 哈希
# SUPER_ADMIN_DEMO_PASSWORD = "quantclaw12345678"
```

### 4.3 生成 bcrypt 密码哈希

在部署前，通过以下 Django 管理命令生成 bcrypt 哈希：

```bash
# 方式一：使用 Python 直接生成
python -c "import bcrypt; print(bcrypt.hashpw(b'your_password', bcrypt.gensalt()).decode())"

# 方式二：编写 Django 管理命令
python manage.py generate_superadmin_hash --password your_password
```

管理命令示例：

```python
# apps/auth_app/management/commands/generate_superadmin_hash.py
import bcrypt
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '生成超级管理员密码的 bcrypt 哈希'

    def add_arguments(self, parser):
        parser.add_argument('--password', type=str, required=True)

    def handle(self, *args, **options):
        password = options['password']
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        self.stdout.write(f'bcrypt 哈希: {hashed}')
        self.stdout.write(f'请将上述哈希值添加到 settings.py 的 SUPER_ADMINS 字典中')
```

---

## 五、认证系统设计

### 5.1 认证架构

```mermaid
flowchart TD
    A[登录请求] --> B{用户类型判断}
    B -->|超级管理员| C[SuperAdminBackend]
    C --> D{验证 bcrypt 密码}
    D -->|匹配| E[登录成功 session 记录 role=superadmin]
    D -->|不匹配| F[返回 401]
    B -->|数据库用户| G[AdminUserBackend]
    G --> H{查询 users 表}
    H -->|不存在| F
    H -->|存在| I{检查 role 字段}
    I -->|role_usr_8f7d| F
    I -->|role_adm_3k9p| J{验证 bcrypt 密码}
    J -->|匹配| K[登录成功 session 记录 role 值]
    J -->|不匹配| F
```

### 5.2 自定义认证后端（`apps/auth_app/backends.py`）

```python
# apps/auth_app/backends.py
import logging
from typing import Optional

import bcrypt
from django.conf import settings
from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import AnonymousUser

from apps.auth_app.models import AdminOperationLog, User

logger = logging.getLogger(__name__)

# 角色常量
ROLE_SUPER_ADMIN = "role_super_admin"   # 虚拟角色，不存在于数据库
ROLE_ADMIN = "role_adm_3k9p"            # 管理员（可登录管理员端和用户端）
ROLE_REGULAR = "role_usr_8f7d"          # 普通用户（仅可登录用户端）


class AdminUser:
    """
    管理员用户对象（非 Django User Model），
    用于在 request 中传递管理员身份信息。
    """
    def __init__(self, username: str, role: str, user_id: Optional[int] = None):
        self.username = username
        self.role = role
        self.user_id = user_id  # 数据库用户 ID（超级管理员为 None）
        self.is_authenticated = True
        self.is_superadmin = (role == ROLE_SUPER_ADMIN)
        self.is_admin = (role in (ROLE_ADMIN, ROLE_SUPER_ADMIN))

    def __str__(self):
        return f"AdminUser(username={self.username}, role={self.role})"

    @property
    def can_manage_admins(self) -> bool:
        """只有超级管理员可以管理其他管理员账号"""
        return self.role == ROLE_SUPER_ADMIN


class SuperAdminBackend(BaseBackend):
    """
    超级管理员认证后端。
    从 settings.SUPER_ADMINS 字典中验证用户名和密码。
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        super_admins: dict = getattr(settings, 'SUPER_ADMINS', {})

        if username not in super_admins:
            return None

        expected_hash = super_admins[username]
        try:
            if bcrypt.checkpw(password.encode(), expected_hash.encode()):
                logger.info(f"超级管理员登录成功: {username}")
                return AdminUser(username=username, role=ROLE_SUPER_ADMIN)
        except (ValueError, TypeError) as e:
            logger.error(f"超级管理员密码验证异常: {e}")

        return None

    def get_user(self, user_id):
        # 超级管理员不存储在数据库中，无法通过 ID 获取
        return None


class AdminUserBackend(BaseBackend):
    """
    数据库管理员认证后端。
    验证 users 表中的管理员用户（role=role_adm_3k9p）。
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        # 先尝试按用户名查找，再尝试按手机号查找
        try:
            db_user = User.objects.filter(username=username).first()
        except Exception:
            db_user = None

        if not db_user:
            try:
                db_user = User.objects.filter(phone=username).first()
            except Exception:
                return None

        if not db_user:
            return None

        # 仅允许管理员登录管理员网站
        if db_user.role != ROLE_ADMIN:
            logger.warning(f"权限不足的用户尝试登录管理员网站: {username}, role={db_user.role}")
            return None

        # 验证密码
        try:
            if bcrypt.checkpw(password.encode(), db_user.password.encode()):
                logger.info(f"管理员登录成功: {db_user.username}, role={db_user.role}")
                return AdminUser(
                    username=db_user.username,
                    role=db_user.role,
                    user_id=db_user.id
                )
        except (ValueError, TypeError) as e:
            logger.error(f"数据库管理员密码验证异常: {e}")

        return None

    def get_user(self, user_id):
        try:
            db_user = User.objects.get(id=user_id)
            if db_user.role == ROLE_ADMIN:
                return AdminUser(
                    username=db_user.username,
                    role=db_user.role,
                    user_id=db_user.id
                )
        except User.DoesNotExist:
            pass
        return None
```

### 5.3 Django 认证配置（`admin_backend/settings.py`）

```python
# admin_backend/settings.py

AUTHENTICATION_BACKENDS = [
    'apps.auth_app.backends.SuperAdminBackend',
    'apps.auth_app.backends.AdminUserBackend',
]

# Session 配置
SESSION_COOKIE_AGE = 7200          # 2 小时过期
SESSION_COOKIE_HTTPONLY = True     # 防止 JS 读取
SESSION_COOKIE_SECURE = True       # 仅 HTTPS 传输（生产环境）
SESSION_COOKIE_SAMESITE = 'Lax'    # 防止 CSRF
SESSION_EXPIRE_AT_BROWSER_CLOSE = True  # 浏览器关闭时清除会话

# 登录 URL
LOGIN_URL = '/api/auth/login/'
```

### 5.4 Session 中间件配置

管理员登录成功后，将 `AdminUser` 信息存入 Django Session：

```python
# apps/auth_app/views.py（登录视图中的关键代码）

from django.contrib.auth import authenticate as django_authenticate

def login_view(request):
    if request.method == 'GET':
        return _json_response(data={'csrf_required': True})
    
    # ... 解析请求体、验证逻辑 ...
    
    admin_user = django_authenticate(request, username=username, password=password)
    if admin_user is None:
        return _json_response(401, '用户名或密码错误', status=401)
    
    # 将管理员身份信息写入 Session（供 AdminAuthMiddleware 读取）
    request.session['admin_user'] = {
        'username': admin_user.username,
        'role': admin_user.role,
        'user_id': admin_user.user_id,
    }
    request.session.save()
    
    ip = get_client_ip(request)
    logger.info(
        '管理员登录成功 | username=%s role=%s ip=%s',
        admin_user.username, admin_user.role, ip,
    )
    
    return _json_response(data=_build_admin_user_data(admin_user))
```

> **变更说明**：实际实现中，登录视图使用 `@ensure_csrf_cookie` 装饰器，GET 请求返回 `csrf_required` 标志，POST 请求执行实际认证。不记录 `AdminOperationLog`（仅通过 logger 记录），简化了 session 存储（不再存储 `is_superadmin` 和 `is_authenticated` 字段）。

### 5.5 请求中间件：注入 `request.admin_user`

```python
# apps/auth_app/middleware.py
from django.http import JsonResponse


class AdminAuthMiddleware:
    """
    从 Session 中提取管理员身份信息，注入到 request.admin_user。
    如果未登录访问需认证的接口，返回 401。
    """

    # 不需要认证的路径前缀
    PUBLIC_PATHS = ['/api/auth/login/', '/api/auth/logout/', '/css/', '/js/', '/assets/', '/lib/', '/']

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # 从 session 恢复管理员身份
        admin_data = request.session.get('admin_user')
        if admin_data:
            from apps.auth_app.backends import AdminUser
            request.admin_user = AdminUser(
                username=admin_data['username'],
                role=admin_data['role'],
                user_id=admin_data.get('user_id'),
            )
        else:
            request.admin_user = None

        # 非公开路径需要登录
        if not any(request.path.startswith(p) for p in self.PUBLIC_PATHS):
            if request.admin_user is None:
                return JsonResponse({
                    'code': 401,
                    'message': '未登录或会话已过期，请重新登录',
                }, status=401)

        return self.get_response(request)
```

在 `settings.py` 中注册中间件：

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'apps.auth_app.middleware.AdminAuthMiddleware',  # 放在 Session 之后
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

---

## 六、权限控制实现

### 6.1 角色与功能对照表

| 角色 | role 值 | 用户管理 | 设备版本管理 | 仪表盘 | 管理员账号管理 |
|------|---------|:---:|:---:|:---:|:---:|
| 超级管理员 | `role_super_admin` | ✅ | ✅ | ✅ | ✅ |
| 管理员 | `role_adm_3k9p` | ✅ | ✅ | ✅ | ❌ |
| 普通用户 | `role_usr_8f7d` | ❌ | ❌ | ❌ | ❌ |

### 6.2 视图权限装饰器（`apps/auth_app/permissions.py`）

```python
# apps/auth_app/permissions.py
import functools
import logging

from django.http import JsonResponse

logger = logging.getLogger(__name__)


def require_superadmin(view_func):
    """
    装饰器：要求调用者必须是超级管理员。
    用于"管理员账号管理"相关接口。
    """
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_user = getattr(request, 'admin_user', None)
        if not admin_user or not admin_user.can_manage_admins:
            logger.warning(
                f"非超级管理员尝试访问管理接口: "
                f"username={getattr(admin_user, 'username', 'unknown')}"
            )
            return JsonResponse({
                'code': 403,
                'message': '权限不足：仅超级管理员可执行此操作',
            }, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


def require_admin(view_func):
    """
    装饰器：要求调用者必须是管理员（超级管理员或管理员）。
    用于"用户管理"、"设备版本管理"、"仪表盘"相关接口。
    """
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_user = getattr(request, 'admin_user', None)
        if not admin_user or not admin_user.is_admin:
            return JsonResponse({
                'code': 403,
                'message': '权限不足：需要管理员权限',
            }, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


def get_admin_user_info(request) -> dict:
    """
    获取当前登录管理员的公开信息（用于前端展示）。
    """
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return {}
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }
```

### 6.3 前端功能模块显示控制

管理员登录后，后端返回 `can_manage_admins` 字段，前端根据此字段决定是否显示"管理员账号管理"菜单：

```json
{
  "code": 0,
  "data": {
    "username": "admin",
    "role": "role_super_admin",
    "is_superadmin": true,
    "can_manage_admins": true
  }
}
```

管理员（`role_adm_3k9p`）登录后：

```json
{
  "code": 0,
  "data": {
    "username": "zhangsan",
    "role": "role_adm_3k9p",
    "is_superadmin": false,
    "can_manage_admins": false
  }
}
```

---

## 七、API 接口规范

### 7.1 通用约定

| 项目 | 规范 |
|------|------|
| 基础路径 | `/api/` |
| 请求格式 | `application/json`（GET 请求除外） |
| 响应格式 | `{"code": 0, "message": "ok", "data": {...}}` |
| 成功 code | `0` |
| 错误 code | `401`（未登录）、`403`（无权限）、`404`（不存在）、`400`（参数错误）、`500`（服务器错误） |
| 分页参数 | `?page=1&page_size=20` |
| 时间格式 | ISO 8601（`2026-06-04T12:00:00+08:00`） |

### 7.2 接口列表总览

```
POST   /api/auth/login/                  # 管理员登录
POST   /api/auth/logout/                 # 管理员登出
GET    /api/auth/me/                     # 获取当前登录管理员信息

GET    /api/users/                       # 用户列表（含设备信息）
GET    /api/users/{id}/                  # 用户详情（含设备列表）
PUT    /api/users/{id}/role/             # 修改用户角色（仅超级管理员）

GET    /api/device-versions/             # 版本列表
POST   /api/device-versions/create/      # 添加版本
PUT    /api/device-versions/{id}/        # 更新版本
DELETE /api/device-versions/{id}/delete/ # 删除版本
PUT    /api/device-versions/{id}/toggle-publish/  # 切换发布/取消发布
GET    /api/device-versions/latest-published/     # 获取最新已发布版本（用户端，无需认证）

GET    /api/dashboard/overview/          # 仪表盘概览
GET    /api/dashboard/device-status/     # 设备状态分布
GET    /api/dashboard/device-model/      # 设备型号分布
GET    /api/dashboard/device-trends/     # 设备注册趋势
GET    /api/dashboard/user-stats/        # 用户设备统计
```

### 7.3 认证模块接口

#### 7.3.1 管理员登录 `POST /api/auth/login/`

**请求体**：

```json
{
  "username": "admin",
  "password": "your_password"
}
```

**成功响应（超级管理员）**：

```json
{
  "code": 0,
  "message": "登录成功",
  "data": {
    "username": "admin",
    "role": "role_super_admin",
    "is_superadmin": true,
    "can_manage_admins": true
  }
}
```

**错误响应**：

```json
{
  "code": 401,
  "message": "用户名或密码错误"
}
```

```json
{
  "code": 403,
  "message": "权限不足：该账号无权登录管理员网站"
}
```

#### 7.3.2 管理员登出 `POST /api/auth/logout/`

**响应**：

```json
{
  "code": 0,
  "message": "已登出"
}
```

#### 7.3.3 获取当前管理员信息 `GET /api/auth/me/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "username": "admin",
    "role": "role_super_admin",
    "is_superadmin": true,
    "can_manage_admins": true
  }
}
```

### 7.4 用户管理模块接口

#### 7.4.1 用户列表 `GET /api/users/`

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| page | int | 否 | 页码，默认 1 |
| page_size | int | 否 | 每页数量，默认 20，最大 100 |
| search | string | 否 | 按用户名或手机号搜索 |
| role | string | 否 | 按角色筛选（`role_usr_8f7d`/`role_adm_3k9p`） |

**响应**：

```json
{
  "code": 0,
  "data": {
    "total": 156,
    "page": 1,
    "page_size": 20,
    "total_pages": 8,
    "users": [
      {
        "id": 1,
        "phone": "13800138000",
        "username": "zhangsan",
        "role": "role_adm_3k9p",
        "role_label": "管理员",
        "device_count": 3,
        "devices": [
          {
            "id": 10,
            "device_name": "客厅设备",
            "mac": "b8:27:eb:12:34:56",
            "hostname": "raspberrypi",
            "model": "Raspberry Pi 4 Model B",
            "firmware_version": "1.0.0",
            "ip": "192.168.1.100",
            "status": "online",
            "status_label": "在线",
            "first_seen_at": "2026-01-15T10:30:00+08:00",
            "last_seen_at": "2026-06-04T08:00:00+08:00"
          }
        ],
        "created_at": "2025-12-01T10:00:00+08:00"
      }
    ]
  }
}
```

#### 7.4.2 用户详情 `GET /api/users/{id}/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "id": 1,
    "phone": "13800138000",
    "username": "zhangsan",
    "role": "role_adm_3k9p",
    "role_label": "管理员",
    "device_count": 3,
    "devices": [
      {
        "id": 10,
        "device_name": "客厅设备",
        "mac": "b8:27:eb:12:34:56",
        "hostname": "raspberrypi",
        "model": "Raspberry Pi 4 Model B",
        "firmware_version": "1.0.0",
        "ip": "192.168.1.100",
        "ssid": "MyWiFi-5G",
        "internet_available": true,
        "status": "online",
        "status_label": "在线",
        "heartbeat_interval_sec": 60,
        "ttyd_enabled": false,
        "ttyd_port": 7681,
        "mdns_host": "raspberrypi.local",
        "http_port": 80,
        "access_scope": "lan",
        "is_quant": true,
        "paired_at": "2025-12-15T10:00:00+08:00",
        "first_seen_at": "2025-12-15T10:00:00+08:00",
        "last_seen_at": "2026-06-04T08:00:00+08:00",
        "created_at": "2025-12-15T10:00:00+08:00"
      }
    ],
    "created_at": "2025-12-01T10:00:00+08:00",
    "updated_at": "2026-06-01T12:00:00+08:00"
  }
}
```

#### 7.4.3 修改用户角色 `PUT /api/users/{id}/role/`

> **权限**：仅超级管理员可调用

**请求体**：

```json
{
  "role": "role_adm_3k9p"
}
```

`role` 可选值：
- `role_usr_8f7d`：降级为普通用户
- `role_adm_3k9p`：升级为管理员（管理员端和用户端均可登录）

**成功响应**：

```json
{
  "code": 0,
  "message": "权限修改成功",
  "data": {
    "user_id": 1,
    "username": "zhangsan",
    "previous_role": "role_usr_8f7d",
    "previous_role_label": "普通用户",
    "new_role": "role_adm_3k9p",
    "new_role_label": "管理员"
  }
}
```

**错误响应**：

```json
{
  "code": 400,
  "message": "无效的角色值，可选值：role_usr_8f7d, role_adm_3k9p"
}
```

> **安全约束**：不允许修改自己的角色，防止超级管理员误将自己降级。

### 7.5 设备版本管理模块接口

#### 7.5.1 版本列表 `GET /api/device-versions/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "versions": [
      {
        "id": 1,
        "version": "2.1.0",
        "release_url": "https://releases.example.com/firmware/v2.1.0.bin",
        "release_notes": "新增功能：自动更新检测",
        "is_active": true,
        "is_published": true,
        "created_at": "2026-05-20T14:00:00+08:00",
        "updated_at": "2026-05-20T14:00:00+08:00"
      }
    ]
  }
}
```

#### 7.5.2 添加版本 `POST /api/device-versions/create/`

**请求体**：

```json
{
  "version": "2.2.0",
  "release_url": "https://releases.example.com/firmware/v2.2.0.bin",
  "release_notes": "安全补丁：修复远程代码执行漏洞"
}
```

**成功响应**（HTTP 201）：

```json
{
  "code": 0,
  "message": "版本添加成功",
  "data": {
    "id": 2,
    "version": "2.2.0",
    "release_url": "https://releases.example.com/firmware/v2.2.0.bin",
    "release_notes": "安全补丁：修复远程代码执行漏洞",
    "is_active": true,
    "is_published": false,
    "created_at": "2026-06-04T10:00:00+08:00",
    "updated_at": "2026-06-04T10:00:00+08:00"
  }
}
```

#### 7.5.3 更新版本 `PUT /api/device-versions/{id}/`

**请求体**：

```json
{
  "release_url": "https://releases.example.com/firmware/v2.2.0-hotfix.bin",
  "release_notes": "热修复：修复启动崩溃问题"
}
```

**成功响应**：

```json
{
  "code": 0,
  "message": "版本更新成功",
  "data": {
    "id": 2,
    "version": "2.2.0",
    "release_url": "https://releases.example.com/firmware/v2.2.0-hotfix.bin",
    "release_notes": "热修复：修复启动崩溃问题",
    "is_active": true,
    "is_published": false,
    "created_at": "2026-06-04T10:00:00+08:00",
    "updated_at": "2026-06-04T12:00:00+08:00"
  }
}
```

#### 7.5.4 删除版本 `DELETE /api/device-versions/{id}/delete/`

**响应**：

```json
{
  "code": 0,
  "message": "版本已删除"
}
```

#### 7.5.5 切换发布状态 `PUT /api/device-versions/{id}/toggle-publish/`

**请求体**：

```json
{
  "is_published": true
}
```

**成功响应**：

```json
{
  "code": 0,
  "message": "版本已发布",
  "data": {
    "id": 1,
    "version": "2.1.0",
    "release_url": "https://releases.example.com/firmware/v2.1.0.bin",
    "release_notes": "新增功能：自动更新检测",
    "is_active": true,
    "is_published": true,
    "created_at": "2026-05-20T14:00:00+08:00",
    "updated_at": "2026-06-04T14:00:00+08:00"
  }
}
```

> 支持双向切换：发送 `is_published: true` 切换为"已发布"，发送 `is_published: false` 切换为"未发布"。
> 使用 Django `transaction.atomic()` 事务保护，确保状态更新与操作日志写入原子性。

#### 7.5.6 获取最新已发布版本 `GET /api/device-versions/latest-published/`

> ⚠️ 此接口**无需管理员认证**，供用户端网站调用，用于检测固件更新。

**响应（有已发布版本）**：

```json
{
  "code": 0,
  "data": {
    "id": 1,
    "version": "2.1.0",
    "release_url": "https://releases.example.com/firmware/v2.1.0.bin",
    "release_notes": "新增功能：自动更新检测",
    "is_active": true,
    "is_published": true,
    "created_at": "2026-05-20T14:00:00+08:00",
    "updated_at": "2026-05-20T14:00:00+08:00"
  }
}
```

**响应（暂无已发布版本）**：

```json
{
  "code": 0,
  "data": null,
  "message": "暂无已发布版本"
}
```

### 7.6 用户仪表盘模块接口

#### 7.6.1 仪表盘概览 `GET /api/dashboard/overview/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "total_users": 156,
    "total_devices": 412,
    "online_devices": 198,
    "offline_devices": 180,
    "registered_devices": 30,
    "unknown_devices": 4,
    "quant_devices": 350,
    "non_quant_devices": 62,
    "active_users_today": 45,
    "new_users_this_week": 12,
    "new_devices_today": 8
  }
}
```

#### 7.6.2 设备状态分布 `GET /api/dashboard/device-status/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "labels": ["在线", "离线", "已注册", "未知"],
    "values": [198, 180, 30, 4],
    "colors": ["#22C55E", "#EF4444", "#3B82F6", "#F59E0B"]
  }
}
```

#### 7.6.3 设备型号分布 `GET /api/dashboard/device-model/`

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回前 N 个型号，默认 10 |

**响应**：

```json
{
  "code": 0,
  "data": {
    "labels": ["Raspberry Pi 4", "Raspberry Pi 5", "Jetson Nano", "Orange Pi 5", "其他"],
    "values": [150, 120, 80, 42, 20],
    "total_devices": 412
  }
}
```

#### 7.6.4 设备注册趋势 `GET /api/dashboard/device-trends/`

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| period | string | 否 | `week`（近 7 天）、`month`（近 30 天）、`year`（近 12 月），默认 `month` |

**响应（period=week）**：

```json
{
  "code": 0,
  "data": {
    "period": "week",
    "labels": ["05-29", "05-30", "05-31", "06-01", "06-02", "06-03", "06-04"],
    "new_devices": [3, 5, 2, 8, 4, 6, 3],
    "new_users": [1, 2, 0, 3, 1, 2, 1]
  }
}
```

#### 7.6.5 用户设备统计 `GET /api/dashboard/user-stats/`

**响应**：

```json
{
  "code": 0,
  "data": {
    "avg_devices_per_user": 2.64,
    "max_devices_per_user": 5,
    "device_count_distribution": [
      {"label": "1 台设备", "count": 60},
      {"label": "2 台设备", "count": 50},
      {"label": "3 台设备", "count": 30},
      {"label": "4 台及以上", "count": 16}
    ],
    "most_active_user": {
      "username": "zhangsan",
      "device_count": 5
    }
  }
}
```

---

## 八、视图函数设计

### 8.1 认证视图（`apps/auth_app/views.py`）

> **注**：以下代码为实际实现，与第 5.4 节的设计概要有细微差异。实际实现更加简洁，使用 `from apps.common.constants import ROLE_LABEL_MAP` 和 `from apps.common.utils import get_client_ip` 替代了本地辅助函数，且不再手动写入 `AdminOperationLog`（改用 logger 记录）。

```python
# apps/auth_app/views.py
import json
import logging

from django.contrib.auth import authenticate
from django.db import models
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from apps.common.constants import ROLE_LABEL_MAP
from apps.common.utils import get_client_ip
from apps.auth_app.backends import AdminUser
from apps.auth_app.models import User, Device
from apps.auth_app.permissions import require_admin, require_superadmin
from apps.auth_app.serializers import (
    UserListSerializer,
    UserDetailSerializer,
    UserRoleUpdateSerializer,
    DeviceDetailSerializer,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# 通用工具
# ──────────────────────────────────────────────


def _json_response(code=0, message='ok', data=None, status=200):
    """构造标准 API 响应"""
    return JsonResponse({
        'code': code,
        'message': message,
        'data': data,
    }, status=status)


def _build_admin_user_data(admin_user: AdminUser) -> dict:
    """从 AdminUser 构建返回给前端的数据字典"""
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'role_label': ROLE_LABEL_MAP.get(admin_user.role, ''),
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }


# ──────────────────────────────────────────────
# 认证视图
# ──────────────────────────────────────────────


@ensure_csrf_cookie
def login_view(request):
    """用户登录 - GET 获取 CSRF Cookie，POST 执行登录"""
    if request.method == 'GET':
        return _json_response(data={'csrf_required': True})

    if request.method != 'POST':
        return _json_response(405, '不支持的请求方法', status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误')

    username = body.get('username', '').strip()
    password = body.get('password', '')

    if not username or not password:
        return _json_response(400, '用户名和密码不能为空')

    admin_user = authenticate(request, username=username, password=password)

    if admin_user is None:
        return _json_response(401, '用户名或密码错误', status=401)

    # 将管理员身份信息写入 Session（供 AdminAuthMiddleware 读取）
    request.session['admin_user'] = {
        'username': admin_user.username,
        'role': admin_user.role,
        'user_id': admin_user.user_id,
    }
    request.session.save()

    ip = get_client_ip(request)
    logger.info(
        '管理员登录成功 | username=%s role=%s ip=%s',
        admin_user.username, admin_user.role, ip,
    )

    return _json_response(data=_build_admin_user_data(admin_user))


@require_http_methods(['POST'])
def logout_view(request):
    """用户登出"""
    if request.admin_user:
        ip = get_client_ip(request)
        logger.info(
            '管理员登出 | username=%s role=%s ip=%s',
            request.admin_user.username, request.admin_user.role, ip,
        )
    request.session.flush()
    return _json_response()


@require_http_methods(['GET'])
def me_view(request):
    """获取当前登录管理员信息"""
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return _json_response(401, '未登录', status=401)

    data = _build_admin_user_data(admin_user)

    # 如果是数据库管理员，附带 User 的额外信息
    if admin_user.user_id:
        try:
            user = User.objects.get(id=admin_user.user_id)
            data['id'] = user.id
            data['phone'] = user.phone
            data['username'] = user.username
            data['devices'] = DeviceDetailSerializer(
                Device.objects.filter(user=user), many=True
            ).data
        except User.DoesNotExist:
            pass
    else:
        # 超级管理员没有对应的 User 记录，补充基础字段
        data['id'] = None
        data['phone'] = ''
        data['devices'] = []

    return _json_response(data=data)


# ──────────────────────────────────────────────
# 用户管理视图
# ──────────────────────────────────────────────


@require_http_methods(['GET'])
@require_admin
def user_list_view(request):
    """获取用户列表（含设备简要信息），支持分页"""
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    search = request.GET.get('search', '').strip()
    role = request.GET.get('role', '').strip()

    queryset = User.objects.all().prefetch_related('devices')

    if search:
        queryset = queryset.filter(
            models.Q(username__icontains=search) | models.Q(phone__icontains=search)
        )
    if role:
        queryset = queryset.filter(role=role)

    total = queryset.count()
    total_pages = max(1, (total + page_size - 1) // page_size)

    start = (page - 1) * page_size
    end = start + page_size
    page_queryset = queryset[start:end]

    serializer = UserListSerializer(page_queryset, many=True)
    return _json_response(data={
        'users': serializer.data,
        'total': total,
        'total_pages': total_pages,
        'page': page,
        'page_size': page_size,
    })


@require_http_methods(['GET'])
@require_admin
def user_detail_view(request, user_id):
    """获取单个用户详情（含完整设备信息）"""
    try:
        user = User.objects.prefetch_related('devices').get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '用户不存在', status=404)

    serializer = UserDetailSerializer(user)
    return _json_response(data=serializer.data)


@require_http_methods(['PUT'])
@require_superadmin
def user_role_update_view(request, user_id):
    """修改用户角色（仅超级管理员）"""
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误')

    serializer = UserRoleUpdateSerializer(data=body)
    if not serializer.is_valid():
        return _json_response(400, '角色值无效')

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '用户不存在', status=404)

    old_role = user.role
    new_role = serializer.validated_data['role']

    if old_role == new_role:
        return _json_response(data={
            'id': user.id,
            'phone': user.phone,
            'username': user.username,
            'role': user.role,
            'role_label': ROLE_LABEL_MAP.get(user.role, ''),
        })

    user.role = new_role
    user.save(update_fields=['role'])

    ip = get_client_ip(request)
    logger.info(
        '用户角色变更 | operator=%s target_user_id=%s old_role=%s new_role=%s ip=%s',
        request.admin_user.username, user.id, old_role, new_role, ip,
    )

    return _json_response(data={
        'id': user.id,
        'phone': user.phone,
        'username': user.username,
        'role': user.role,
        'role_label': ROLE_LABEL_MAP.get(user.role, ''),
    })
```

> **与实际代码的差异说明**：上述代码与实际代码**完全一致**。与第 5 节设计概要进行对比，差异点包括：
> - 使用 `from apps.common.utils import get_client_ip`（而非本地 `_get_client_ip`）
> - 使用 `from apps.common.constants import ROLE_LABEL_MAP`（而非本地定义）
> - 增加 `_json_response()` 和 `_build_admin_user_data()` 辅助函数统一响应格式
> - `login_view` 支持 GET 请求获取 CSRF Cookie（`@ensure_csrf_cookie`）
> - 不主动写入 `AdminOperationLog`，改用 Django logger 记录
> - `user_role_update_view` 使用 ORM `user.save(update_fields=['role'])` 而非原生 SQL
> - 简化了角色变更后的响应数据（不再包含 `previous_role`/`new_role` 等字段）

### 8.2 设备版本管理视图（`apps/device_app/views.py`）

```python
# apps/device_app/views.py
import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from apps.common.utils import get_client_ip, write_operation_log
from apps.common.constants import (
    OPERATION_ADD_VERSION, OPERATION_DELETE_VERSION,
    OPERATION_UPDATE_VERSION, OPERATION_VIEW_VERSIONS,
)
from apps.auth_app.permissions import require_admin
from apps.device_app.models import DeviceVersion
from apps.device_app.serializers import DeviceVersionSerializer

logger = logging.getLogger(__name__)


@require_admin
@require_http_methods(["GET"])
def version_list_view(request):
    """获取所有版本列表"""
    versions = DeviceVersion.objects.all()
    serializer = DeviceVersionSerializer(versions, many=True)

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_VIEW_VERSIONS,
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'data': {'versions': serializer.data}
    })


@require_admin
@require_http_methods(["POST"])
def version_create_view(request):
    """添加新版本"""
    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    serializer = DeviceVersionSerializer(data=body)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '参数校验失败',
            'errors': serializer.errors,
        }, status=400)

    version = serializer.save()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_ADD_VERSION,
            target=f"v{version.version}",
            detail={'id': version.id, 'version': version.version},
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'message': '版本添加成功',
        'data': DeviceVersionSerializer(version).data,
    }, status=201)


@require_admin
@require_http_methods(["PUT"])
def version_update_view(request, version_id):
    """更新版本信息"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    serializer = DeviceVersionSerializer(version, data=body, partial=True)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '参数校验失败',
            'errors': serializer.errors,
        }, status=400)

    updated = serializer.save()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_UPDATE_VERSION,
            target=f"v{updated.version}",
            detail={'id': updated.id, 'version': updated.version},
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'message': '版本更新成功',
        'data': DeviceVersionSerializer(updated).data,
    })


@require_admin
@require_http_methods(["DELETE"])
def version_delete_view(request, version_id):
    """删除版本"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    version_info = {'id': version.id, 'version': version.version}
    version.delete()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_DELETE_VERSION,
            target=f"v{version_info['version']}",
            detail=version_info,
            ip_address=get_client_ip(request),
        )

    return JsonResponse({'code': 0, 'message': '版本已删除'})


@require_admin
@require_http_methods(["PUT"])
def version_toggle_publish_view(request, version_id):
    """切换版本发布/取消发布状态（事务保护）"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    new_published = body.get('is_published')
    if new_published is None or not isinstance(new_published, bool):
        return JsonResponse({'code': 400, 'message': 'is_published 字段必须为布尔值'}, status=400)

    with transaction.atomic():
        version.is_published = new_published
        version.save(update_fields=['is_published', 'updated_at'])

        admin_user = getattr(request, 'admin_user', None)
        if admin_user:
            action_label = '发布' if new_published else '取消发布'
            write_operation_log(
                operator_username=admin_user.username,
                operation=OPERATION_UPDATE_VERSION,
                target=f"v{version.version}",
                detail={'id': version.id, 'version': version.version,
                        'is_published': new_published, 'action': action_label},
                ip_address=get_client_ip(request),
            )

    return JsonResponse({
        'code': 0,
        'message': f"版本{'已发布' if new_published else '已取消发布'}",
        'data': DeviceVersionSerializer(version).data,
    })


# ──────────────────────────────────────────────
# 用户端接口：无需管理员认证
# ──────────────────────────────────────────────

@require_http_methods(["GET"])
def latest_published_version_view(request):
    """获取最新已发布版本（用户端版本检测用）"""
    try:
        latest = DeviceVersion.objects.filter(
            is_published=True
        ).order_by('-created_at').first()
    except Exception as e:
        logger.error(f"查询最新已发布版本失败: {e}")
        return JsonResponse({'code': 500, 'message': '服务器错误'}, status=500)

    if not latest:
        return JsonResponse({
            'code': 0,
            'data': None,
            'message': '暂无已发布版本',
        })

    serializer = DeviceVersionSerializer(latest)
    return JsonResponse({
        'code': 0,
        'data': serializer.data,
    })
```

### 8.3 仪表盘视图（`apps/dashboard_app/views.py`）

```python
# apps/dashboard_app/views.py
import logging

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from apps.auth_app.permissions import require_admin
from apps.dashboard_app.analytics import DashboardAnalytics

logger = logging.getLogger(__name__)


@require_admin
@require_http_methods(["GET"])
def overview_view(request):
    """仪表盘概览数据"""
    analytics = DashboardAnalytics()
    data = analytics.get_overview()
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_status_view(request):
    """设备状态分布（饼图数据）"""
    analytics = DashboardAnalytics()
    data = analytics.get_device_status_distribution()
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_model_view(request):
    """设备型号分布（柱状图数据）"""
    try:
        limit = int(request.GET.get('limit', 10))
    except ValueError:
        limit = 10
    analytics = DashboardAnalytics()
    data = analytics.get_device_model_distribution(limit=limit)
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_trends_view(request):
    """设备注册趋势（折线图数据）"""
    period = request.GET.get('period', 'month')
    if period not in ('week', 'month', 'year'):
        period = 'month'
    analytics = DashboardAnalytics()
    data = analytics.get_device_registration_trends(period=period)
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def user_stats_view(request):
    """用户设备统计"""
    analytics = DashboardAnalytics()
    data = analytics.get_user_device_stats()
    return JsonResponse({'code': 0, 'data': data})
```

### 8.4 URL 路由配置

```python
# admin_backend/urls.py
from django.urls import include, path

urlpatterns = [
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
]
```

```python
# apps/auth_app/urls.py
from django.urls import path
from apps.auth_app import views

urlpatterns = [
    path('login/', views.login_view, name='auth_login'),
    path('logout/', views.logout_view, name='auth_logout'),
    path('me/', views.me_view, name='auth_me'),
]
```

```python
# apps/auth_app/urls_users.py
from django.urls import path
from apps.auth_app import views

urlpatterns = [
    path('users/', views.user_list_view, name='user_list'),
    path('users/<int:user_id>/', views.user_detail_view, name='user_detail'),
    path('users/<int:user_id>/role/', views.user_role_update_view, name='user_role_update'),
]
```

```python
# apps/device_app/urls.py
from django.urls import path
from apps.device_app import views

urlpatterns = [
    path('device-versions/', views.version_list_view, name='version_list'),
    path('device-versions/<int:version_id>/', views.version_update_view, name='version_update'),
    path('device-versions/<int:version_id>/delete/', views.version_delete_view, name='version_delete'),
    path('device-versions/create/', views.version_create_view, name='version_create'),
    path('device-versions/<int:version_id>/toggle-publish/', views.version_toggle_publish_view, name='version_toggle_publish'),
    path('device-versions/latest-published/', views.latest_published_version_view, name='latest_published_version'),
]
```

```python
# apps/dashboard_app/urls.py
from django.urls import path
from apps.dashboard_app import views

urlpatterns = [
    path('overview/', views.overview_view, name='dashboard_overview'),
    path('device-status/', views.device_status_view, name='dashboard_device_status'),
    path('device-model/', views.device_model_view, name='dashboard_device_model'),
    path('device-trends/', views.device_trends_view, name='dashboard_device_trends'),
    path('user-stats/', views.user_stats_view, name='dashboard_user_stats'),
]
```

---

## 九、序列化器设计

### 9.1 用户与设备序列化器（`apps/auth_app/serializers.py`）

```python
# apps/auth_app/serializers.py
from rest_framework import serializers

from apps.auth_app.models import Device, User


class DeviceBriefSerializer(serializers.ModelSerializer):
    """设备简要信息（用于用户列表嵌套展示）"""
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'mac', 'hostname', 'model',
            'firmware_version', 'ip', 'status', 'status_label',
            'first_seen_at', 'last_seen_at',
        ]

    def get_status_label(self, obj) -> str:
        mapping = {
            'online': '在线',
            'offline': '离线',
            'registered': '已注册',
            'unknown': '未知',
        }
        return mapping.get(obj.status, obj.status)


class DeviceDetailSerializer(serializers.ModelSerializer):
    """设备完整信息（用于用户详情页）"""
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'mac', 'hostname', 'model',
            'firmware_version', 'ip', 'ssid',
            'internet_available', 'status', 'status_label',
            'heartbeat_interval_sec', 'ttyd_enabled', 'ttyd_port',
            'mdns_host', 'http_port', 'access_scope',
            'is_quant', 'paired_at',
            'first_seen_at', 'last_seen_at', 'created_at',
        ]

    def get_status_label(self, obj) -> str:
        mapping = {
            'online': '在线',
            'offline': '离线',
            'registered': '已注册',
            'unknown': '未知',
        }
        return mapping.get(obj.status, obj.status)


class UserListSerializer(serializers.ModelSerializer):
    """用户列表序列化器（含设备简要信息）"""
    devices = DeviceBriefSerializer(many=True, read_only=True)
    device_count = serializers.IntegerField(source='devices.count', read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role', 'device_count',
            'devices', 'created_at',
        ]


class UserDetailSerializer(serializers.ModelSerializer):
    """用户详情序列化器（含完整设备信息）"""
    devices = DeviceDetailSerializer(many=True, read_only=True)
    device_count = serializers.IntegerField(source='devices.count', read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role', 'device_count',
            'devices', 'created_at', 'updated_at',
        ]


class UserRoleUpdateSerializer(serializers.Serializer):
    """角色变更请求校验"""
    role = serializers.ChoiceField(
        choices=[
            ('role_usr_8f7d', '普通用户'),
            ('role_adm_3k9p', '管理员'),
            # ('role_spv_7m2x', '管理员（共存）'),  # 已合并为单一管理员角色
        ],
        help_text='目标角色值'
    )
```

### 9.2 设备版本序列化器（`apps/device_app/serializers.py`）

```python
# apps/device_app/serializers.py
from rest_framework import serializers

from apps.device_app.models import DeviceVersion


class DeviceVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceVersion
        fields = [
            'id', 'version', 'release_url', 'release_notes',
            'is_active', 'is_published', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_version(self, value: str) -> str:
        """版本号基本校验"""
        value = value.strip()
        if not value:
            raise serializers.ValidationError('版本号不能为空')
        if len(value) > 64:
            raise serializers.ValidationError('版本号长度不能超过 64 个字符')
        return value

    def validate_release_url(self, value: str) -> str:
        """URL 基本校验"""
        value = value.strip()
        if not value:
            raise serializers.ValidationError('版本链接不能为空')
        if len(value) > 500:
            raise serializers.ValidationError('版本链接长度不能超过 500 个字符')
        return value
```

---

## 十、用户仪表盘数据聚合与统计逻辑

### 10.1 分析类设计（`apps/dashboard_app/analytics.py`）

```python
# apps/dashboard_app/analytics.py
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from django.db import connection
from django.db.models import Count, Q

from apps.auth_app.models import Device, User

logger = logging.getLogger(__name__)

# 设备状态颜色映射（与前端设计系统保持一致）
STATUS_COLORS = {
    'online': '#22C55E',
    'offline': '#EF4444',
    'registered': '#3B82F6',
    'unknown': '#F59E0B',
}
STATUS_LABELS = {
    'online': '在线',
    'offline': '离线',
    'registered': '已注册',
    'unknown': '未知',
}


class DashboardAnalytics:
    """
    仪表盘数据分析类。
    所有方法均返回可直接用于前端图表渲染的数据结构。
    """

    def get_overview(self) -> dict[str, Any]:
        """
        仪表盘概览：用户总数、设备总数、在线/离线数、今日活跃等。
        使用原生 SQL 聚合查询以提升性能。
        """
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - timedelta(days=7)

        with connection.cursor() as cursor:
            # 用户总数
            cursor.execute("SELECT COUNT(*) FROM users;")
            total_users = cursor.fetchone()[0]

            # 设备总数及各状态统计
            cursor.execute("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status = 'online') AS online,
                    COUNT(*) FILTER (WHERE status = 'offline') AS offline,
                    COUNT(*) FILTER (WHERE status = 'registered') AS registered,
                    COUNT(*) FILTER (WHERE status = 'unknown') AS unknown,
                    COUNT(*) FILTER (WHERE is_quant = TRUE) AS quant,
                    COUNT(*) FILTER (WHERE is_quant = FALSE) AS non_quant
                FROM devices;
            """)
            row = cursor.fetchone()
            total_devices = row[0] or 0
            online = row[1] or 0
            offline = row[2] or 0
            registered = row[3] or 0
            unknown = row[4] or 0
            quant = row[5] or 0
            non_quant = row[6] or 0

            # 今日活跃用户（last_seen_at 在今天之内的用户）
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id)
                FROM devices
                WHERE last_seen_at >= %s;
            """, [today_start])
            active_users_today = cursor.fetchone()[0] or 0

            # 本周新增用户
            cursor.execute("SELECT COUNT(*) FROM users WHERE created_at >= %s;", [week_ago])
            new_users_this_week = cursor.fetchone()[0] or 0

            # 今日新增设备
            cursor.execute("SELECT COUNT(*) FROM devices WHERE first_seen_at >= %s;", [today_start])
            new_devices_today = cursor.fetchone()[0] or 0

        return {
            'total_users': total_users,
            'total_devices': total_devices,
            'online_devices': online,
            'offline_devices': offline,
            'registered_devices': registered,
            'unknown_devices': unknown,
            'quant_devices': quant,
            'non_quant_devices': non_quant,
            'active_users_today': active_users_today,
            'new_users_this_week': new_users_this_week,
            'new_devices_today': new_devices_today,
        }

    def get_device_status_distribution(self) -> dict[str, Any]:
        """设备状态分布（饼图）"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT status, COUNT(*) AS cnt
                FROM devices
                GROUP BY status
                ORDER BY cnt DESC;
            """)
            rows = cursor.fetchall()

        labels = []
        values = []
        colors = []
        for status, cnt in rows:
            labels.append(STATUS_LABELS.get(status, status))
            values.append(cnt)
            colors.append(STATUS_COLORS.get(status, '#8c8c8c'))

        return {
            'labels': labels,
            'values': values,
            'colors': colors,
        }

    def get_device_model_distribution(self, limit: int = 10) -> dict[str, Any]:
        """设备型号分布（柱状图）"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT model, COUNT(*) AS cnt
                FROM devices
                WHERE model != ''
                GROUP BY model
                ORDER BY cnt DESC
                LIMIT %s;
            """, [limit])
            rows = cursor.fetchall()

        labels = [row[0] for row in rows]
        values = [row[1] for row in rows]

        # 其他型号数量
        cursor.execute("SELECT COUNT(*) FROM devices;")
        total = cursor.fetchone()[0]
        accounted = sum(values)
        if accounted < total:
            labels.append('其他')
            values.append(total - accounted)

        return {
            'labels': labels,
            'values': values,
            'total_devices': total,
        }

    def get_device_registration_trends(self, period: str = 'month') -> dict[str, Any]:
        """设备注册趋势（折线图）"""
        now = datetime.now(timezone.utc)

        if period == 'week':
            days = 7
            fmt = '%m-%d'
            trunc = 'day'
        elif period == 'year':
            days = 365
            fmt = '%Y-%m'
            trunc = 'month'
        else:  # month
            days = 30
            fmt = '%m-%d'
            trunc = 'day'

        since = now - timedelta(days=days)

        with connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT
                    DATE_TRUNC(%s, first_seen_at) AS dt,
                    COUNT(*) AS device_count
                FROM devices
                WHERE first_seen_at >= %s
                GROUP BY dt
                ORDER BY dt;
            """, [trunc, since])
            device_rows = cursor.fetchall()

            cursor.execute(f"""
                SELECT
                    DATE_TRUNC(%s, created_at) AS dt,
                    COUNT(*) AS user_count
                FROM users
                WHERE created_at >= %s
                GROUP BY dt
                ORDER BY dt;
            """, [trunc, since])
            user_rows = cursor.fetchall()

        # 构建完整时间序列
        labels = []
        new_devices = []
        new_users = []

        # 将查询结果转为字典便于查找
        device_dict = {row[0].strftime(fmt): row[1] for row in device_rows}
        user_dict = {row[0].strftime(fmt): row[1] for row in user_rows}

        for i in range(days):
            d = since + timedelta(days=i)
            key = d.strftime(fmt)
            labels.append(key)
            new_devices.append(device_dict.get(key, 0))
            new_users.append(user_dict.get(key, 0))

        return {
            'period': period,
            'labels': labels,
            'new_devices': new_devices,
            'new_users': new_users,
        }

    def get_user_device_stats(self) -> dict[str, Any]:
        """用户设备统计"""
        with connection.cursor() as cursor:
            # 每用户平均设备数
            cursor.execute("""
                SELECT
                    ROUND(AVG(device_count)::numeric, 2) AS avg_devices,
                    MAX(device_count) AS max_devices
                FROM (
                    SELECT user_id, COUNT(*) AS device_count
                    FROM devices
                    GROUP BY user_id
                ) sub;
            """)
            row = cursor.fetchone()
            avg_devices = row[0] or 0
            max_devices = row[1] or 0

            # 设备数量分布
            cursor.execute("""
                SELECT
                    CASE
                        WHEN device_count = 1 THEN '1 台设备'
                        WHEN device_count = 2 THEN '2 台设备'
                        WHEN device_count = 3 THEN '3 台设备'
                        ELSE '4 台及以上'
                    END AS label,
                    COUNT(*) AS cnt
                FROM (
                    SELECT user_id, COUNT(*) AS device_count
                    FROM devices
                    GROUP BY user_id
                ) sub
                GROUP BY label
                ORDER BY MIN(device_count);
            """)
            distribution = [{'label': row[0], 'count': row[1]} for row in cursor.fetchall()]

            # 设备最多的用户
            cursor.execute("""
                SELECT u.username, COUNT(d.id) AS device_count
                FROM users u
                JOIN devices d ON u.id = d.user_id
                GROUP BY u.id, u.username
                ORDER BY device_count DESC
                LIMIT 1;
            """)
            top_user_row = cursor.fetchone()

        most_active_user = None
        if top_user_row:
            most_active_user = {
                'username': top_user_row[0],
                'device_count': top_user_row[1],
            }

        return {
            'avg_devices_per_user': float(avg_devices),
            'max_devices_per_user': max_devices,
            'device_count_distribution': distribution,
            'most_active_user': most_active_user,
        }
```

### 10.2 仪表盘数据流

```mermaid
flowchart LR
    A[前端请求] --> B{路由分发}
    B --> C[overview_view]
    B --> D[device_status_view]
    B --> E[device_model_view]
    B --> F[device_trends_view]
    B --> G[user_stats_view]
    
    C --> H[DashboardAnalytics]
    D --> H
    E --> H
    F --> H
    G --> H
    
    H --> I[(PostgreSQL)]
    I -->|原生SQL聚合| H
    H -->|JSON数据| A
```

---

## 十一、安全考虑

### 11.1 认证与授权

| 安全措施 | 实现方式 |
|----------|----------|
| 密码哈希 | 使用 `bcrypt`，与现有 `users` 表保持一致 |
| Session 安全 | `HTTPOnly`、`Secure`、`SameSite=Lax` |
| CSRF 防护 | Django 内置 `CsrfViewMiddleware` + `@ensure_csrf_cookie` 装饰器 |
| 会话过期 | 2 小时自动过期 + 浏览器关闭时清除 |
| 登录失败锁定 | 建议后续增加（如 5 次失败锁定 15 分钟） |

#### 11.1.1 CSRF Token 获取与传输

由于 Django 使用 Session + CSRF Token 认证方式，前端需要在请求中携带 CSRF Token：

1. **首次获取**：前端页面加载时，先向登录页面（`GET /api/auth/login/`）发送请求，Django 的 `@ensure_csrf_cookie` 装饰器会在响应中设置名为 `csrftoken` 的 Cookie。
2. **前端读取**：JavaScript 从 `document.cookie` 中读取 `csrftoken` 值。注意：Django 配置中 **必须** 设置 `CSRF_COOKIE_HTTPONLY = False`，否则 JS 无法读取该 Cookie。
3. **请求携带**：所有 POST/PUT/DELETE 请求需在请求头中添加 `X-CSRFToken: <token_value>`。
4. **登录流程**：先 GET 获取 CSRF Cookie → 再 POST 提交登录表单（携带 CSRF Token）。

**settings.py 补充配置**：

```python
# CSRF 配置（与 Session 认证配合使用）
CSRF_COOKIE_HTTPONLY = False    # 允许前端 JS 读取 CSRF Token
CSRF_COOKIE_SAMESITE = 'Lax'    # 同站请求携带
CSRF_COOKIE_SECURE = True       # 生产环境仅 HTTPS 传输
CSRF_TRUSTED_ORIGINS = []       # 生产环境添加实际域名
```

**前端代码示例**：

```javascript
// 从 Cookie 中读取 CSRF Token
function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return null;
}

// 请求头携带
const csrfToken = getCookie('csrftoken');
fetch('/api/auth/login/', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrfToken,
    },
    credentials: 'same-origin',
    body: JSON.stringify({ username, password }),
});
```

### 11.2 输入防护

| 威胁 | 防护措施 |
|------|----------|
| SQL 注入 | 使用 Django ORM 参数化查询 + psycopg2 参数化（`%s` 占位符） |
| XSS | JSON 响应设置 `Content-Type: application/json`；若使用模板渲染，开启自动转义 |
| CSRF | Django 内置 CSRF Token 中间件；Session Cookie `SameSite=Lax` |
| 命令注入 | 不执行任何 Shell 命令拼接用户输入 |
| SSRF | `release_url` 字段校验 URL 格式，生产环境限制白名单域名 |

### 11.3 角色修改的原子性

修改 `users.role` 时，使用 Django ORM 的 `save(update_fields=['role'])`，仅更新指定字段，确保原子性：

```python
user.role = new_role
user.save(update_fields=['role'])
```

> **设计变更**：原型阶段曾计划使用原生 SQL 更新，实际实现改为 ORM 方式，更简洁且利用 Django 内置的事务保护。由于 `users` 表设置了 `Meta.managed = False`，ORM 不会尝试修改表结构，仅执行 UPDATE 语句。

### 11.4 操作审计

所有管理员操作均记录到 `admin_operation_logs` 表，包含：
- 操作人（`operator_username`）
- 操作类型（`operation`）
- 操作对象（`target`）
- 操作详情（`detail`，JSON 格式记录变更前后值）
- 操作 IP（`ip_address`）

### 11.5 敏感信息保护

| 项目 | 处理方式 |
|------|----------|
| 用户密码 | API 响应中**永不返回** `password` 字段 |
| 设备密钥 | API 响应中**永不返回** `device_secret` 字段 |
| SSH 密码 | API 响应中**永不返回** SSH 密码 |
| 超级管理员密码 | 仅存 bcrypt 哈希于配置文件，生产环境配置文件权限设为 `600` |

### 11.6 其他安全建议

- **生产环境**必须设置 `DEBUG=False`，防止泄露堆栈信息。
- **生产环境**必须设置 `ALLOWED_HOSTS`，限制允许访问的域名。
- **生产环境**必须设置 `SECRET_KEY` 为足够复杂的随机字符串。
- 建议启用 Django 的 `SecurityMiddleware` 设置安全响应头（`SECURE_HSTS_SECONDS` 等）。
- 建议增加登录失败频率限制（如使用 `django-axes` 库）。

---

## 十二、数据库连接配置

### 12.1 Django 数据库配置（`admin_backend/settings.py`）

```python
# admin_backend/settings.py

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 加载项目根目录的 .env 文件（quantclaw-admin/.env）
load_dotenv(BASE_DIR.parent / '.env')

# 安全密钥（生产环境从环境变量读取）
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-change-me-in-production-!@#$%^&*()'
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() == 'true'

ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# ============================================================
# PostgreSQL 数据库配置（连接已有 quantclaw 数据库）
# ============================================================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('PG_DBNAME', 'text_quantclaw'),
        'USER': os.environ.get('PG_USER', 'quant'),
        'PASSWORD': os.environ.get('PG_PASSWORD', 'open123456'),
        'HOST': os.environ.get('PG_HOST', 'localhost'),
        'PORT': os.environ.get('PG_PORT', '5432'),
        'CONN_MAX_AGE': 600,          # 连接池：连接保持 10 分钟
        'CONN_HEALTH_CHECKS': True,   # Django 4.2+ 支持连接健康检查
        'OPTIONS': {
            # psycopg2 连接参数
            'connect_timeout': 10,
            'options': '-c search_path=public',
        },
    }
}

# 数据库路由：管理员网站新建表使用默认数据库
# 已有表（users/devices/ssh_configs/settings）通过 Meta.managed=False 映射
DATABASE_ROUTERS = []  # 单数据库场景无需路由
```

### 12.2 环境变量配置（`.env` 示例）

```env
# ============================================================
# QuantClaw 管理员网站 - 环境配置
# ============================================================

# Django
DJANGO_SECRET_KEY=your-secret-key-here-change-in-production
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# PostgreSQL（与用户端网站共用同一数据库）
PG_HOST=localhost
PG_PORT=5432
PG_USER=quant
PG_PASSWORD=open123456
PG_DBNAME=quantclaw
```

### 12.3 数据库迁移策略

```bash
# 1. 生成迁移文件（仅针对新建的 device_versions 和 admin_operation_logs 表）
python manage.py makemigrations auth_app device_app

# 2. 检查迁移 SQL（确认不会影响现有表）
python manage.py sqlmigrate auth_app 0001
python manage.py sqlmigrate device_app 0001

# 3. 执行迁移
python manage.py migrate
```

> **重要**：由于 `users`、`devices`、`ssh_configs`、`settings` 设置了 `managed = False`，Django 迁移**不会**对这些表执行任何 DDL 操作。只有 `device_versions` 和 `admin_operation_logs` 两张新表会由 Django 创建。

### 12.4 项目依赖（`requirements.txt`）

```
Django>=4.2,<5.0
djangorestframework>=3.14,<4.0
psycopg2-binary>=2.9,<3.0
bcrypt>=4.0,<5.0
python-dotenv>=1.0,<2.0
```

---

## 附录 A：启动与部署检查清单

### A.1 首次启动步骤

```bash
# 1. 进入项目根目录
cd quantclaw-admin/

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate   # Linux/Mac
# venv\Scripts\activate    # Windows

# 3. 安装依赖（requirements.txt 位于项目根目录）
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入正确的数据库连接信息

# 5. 进入后端目录，执行数据库迁移（仅创建新表）
cd admin_backend/
python manage.py migrate

# 6. 生成超级管理员密码哈希
python manage.py generate_superadmin_hash --password your_superadmin_password
# 将输出哈希添加到 admin_backend/settings.py 的 SUPER_ADMINS 字典中

# 7. 启动开发服务器
python manage.py runserver 0.0.0.0:8000
```

### A.2 生产环境部署注意事项

| 项目 | 注意事项 |
|------|----------|
| `DEBUG` | 必须设为 `False` |
| `SECRET_KEY` | 使用强随机字符串，从环境变量读取 |
| `ALLOWED_HOSTS` | 配置实际域名 |
| HTTPS | 强制启用，`SESSION_COOKIE_SECURE=True` |
| 静态文件 | 配置 `STATIC_ROOT` 并运行 `collectstatic` |
| WSGI | 推荐使用 Gunicorn + Nginx 反向代理 |
| 日志 | 配置文件日志（`LOGGING` 配置），输出到文件或日志收集系统 |
| 数据库密码 | 使用环境变量或密钥管理服务（Vault/KMS） |

### A.3 监控告警建议

| 监控项 | 告警条件 | 说明 |
|--------|----------|------|
| 登录失败率 | 5 分钟内 > 10 次 | 可能是暴力破解攻击 |
| 角色变更频率 | 1 小时内 > 20 次 | 可能是异常操作 |
| 仪表盘查询延迟 | P99 > 3 秒 | 可能需要优化聚合查询或添加缓存 |
| 数据库连接数 | > 80% 最大连接数 | 需要调整连接池配置 |

---

## 附录 B：接口快速参考

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| POST | `/api/auth/login/` | 公开 | 管理员登录 |
| POST | `/api/auth/logout/` | 公开 | 管理员登出 |
| GET | `/api/auth/me/` | 登录 | 获取当前管理员信息 |
| GET | `/api/users/` | 管理员 | 用户列表（含设备） |
| GET | `/api/users/{id}/` | 管理员 | 用户详情 |
| PUT | `/api/users/{id}/role/` | 超级管理员 | 修改用户角色 |
| GET | `/api/device-versions/` | 管理员 | 版本列表 |
| POST | `/api/device-versions/create/` | 管理员 | 添加版本 |
| PUT | `/api/device-versions/{id}/` | 管理员 | 更新版本 |
| DELETE | `/api/device-versions/{id}/delete/` | 管理员 | 删除版本 |
| PUT | `/api/device-versions/{id}/toggle-publish/` | 管理员 | 切换发布/取消发布 |
| GET | `/api/device-versions/latest-published/` | **公开** | 获取最新已发布版本（用户端检测） |
| GET | `/api/dashboard/overview/` | 管理员 | 仪表盘概览 |
| GET | `/api/dashboard/device-status/` | 管理员 | 设备状态分布 |
| GET | `/api/dashboard/device-model/` | 管理员 | 设备型号分布 |
| GET | `/api/dashboard/device-trends/` | 管理员 | 设备注册趋势 |
| GET | `/api/dashboard/user-stats/` | 管理员 | 用户设备统计 |

---

> **文档版本**：v2.0  
> **编写日期**：2026-06-05  
> **编写者**：后端架构师 AI