"""
Django settings for admin_backend project.

Generated for QuantClaw Admin Website.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 加载项目根目录的 .env 文件
load_dotenv(BASE_DIR.parent / '.env')

# ============================================================
# 安全与调试配置
# ============================================================
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-change-me-in-production-!@#$%^&*()'
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() == 'true'

ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# ============================================================
# 反代 / 代理信任
# ============================================================
# 反代跳数（启用后 get_client_ip 会从 X-Forwarded-For 头部取对应位置的 IP）
# 0 = 不信任任何反代，直接读 REMOTE_ADDR（默认）
# 1 = 取 X-Forwarded-For 第一个（单层 Nginx 反代）
# 2 = 取 X-Forwarded-For 第二个（双层反代，如 CloudFront + Nginx）
# 仅在部署反代位于受信任网络时设置 > 0，避免被恶意伪造 IP
NUM_PROXIES = int(os.environ.get('DJANGO_NUM_PROXIES', '0'))

# ============================================================
# CORS 配置
# ============================================================
# 跨域白名单：从环境变量读，逗号分隔。例如：DJANGO_CORS_ALLOWED_ORIGINS=https://user.example.com,https://www.example.com
# 默认允许 8083 端口同主机 / 用户端常见来源（开发态）
CORS_ALLOWED_ORIGINS = [
    o.strip() for o in os.environ.get(
        'DJANGO_CORS_ALLOWED_ORIGINS',
        'http://localhost:8083,http://127.0.0.1:8083'
    ).split(',') if o.strip()
]
# version-check.js 跨域请求不携带凭据（默认 fetch 跨域 credentials='omit'）
# 仅开放公开接口 /api/device-versions/latest-published/ 给跨域
CORS_ALLOW_METHODS = ['GET', 'OPTIONS']
CORS_ALLOW_HEADERS = ['accept', 'accept-language', 'content-language', 'content-type']
# 预检请求缓存 1 小时，减少 OPTIONS 负载
CORS_PREFLIGHT_MAX_AGE = 3600

# ============================================================
# 应用定义
# ============================================================
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'apps.auth_app',
    'apps.device_app',
    'apps.dashboard_app',
    'apps.expert_app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',  # 必须在 CommonMiddleware 之前
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'apps.common.middleware.GlobalExceptionMiddleware',  # 统一异常处理（防 stacktrace 泄漏）
    'apps.auth_app.middleware.AdminAuthMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'admin_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR.parent / 'frontend'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'admin_backend.wsgi.application'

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
        'CONN_MAX_AGE': 600,
        'CONN_HEALTH_CHECKS': True,
        'OPTIONS': {
            'connect_timeout': 10,
            'options': '-c search_path=public',
        },
    }
}

# ============================================================
# 认证与 Session 配置
# ============================================================
AUTHENTICATION_BACKENDS = [
    'apps.auth_app.backends.SuperAdminBackend',
    'apps.auth_app.backends.AdminUserBackend',
]

# 会话有效期：30 天（30 * 24 * 3600 = 2592000 秒）
SESSION_COOKIE_AGE = int(os.environ.get('DJANGO_SESSION_COOKIE_AGE', 2592000))
SESSION_COOKIE_HTTPONLY = True
# Cookie Secure 标志：
# - 默认 False，兼容生产环境 HTTP + Nginx 反代部署（浏览器不会发送 Secure cookie 给 HTTP）
# - 若上线 HTTPS，在 .env 设置 DJANGO_SESSION_COOKIE_SECURE=true 即可开启
SESSION_COOKIE_SECURE = os.environ.get('DJANGO_SESSION_COOKIE_SECURE', 'False').lower() == 'true'
SESSION_COOKIE_SAMESITE = 'Lax'
# 关浏览器不立即过期，依靠 SESSION_COOKIE_AGE 控制滑动窗口
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
# 每次请求刷新过期时间（活跃用户会话持续延长）
SESSION_SAVE_EVERY_REQUEST = True

LOGIN_URL = '/api/auth/login/'

# ============================================================
# CSRF 配置
# ============================================================
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'
# CSRF Cookie Secure 标志：默认 False（HTTP 反代部署），HTTPS 时设为 true
CSRF_COOKIE_SECURE = os.environ.get('DJANGO_CSRF_COOKIE_SECURE', 'False').lower() == 'true'
# CSRF 信任来源（Django 4.0+ HTTPS 强制）：默认从 DJANGO_ALLOWED_HOSTS 自动派生 http/https
_trusted_hosts = [
    h.strip() for h in os.environ.get(
        'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1'
    ).split(',') if h.strip() and h.strip() != '*'
]
CSRF_TRUSTED_ORIGINS = []
for _h in _trusted_hosts:
    for _proto in ('https://', 'http://'):
        _origin = f'{_proto}{_h}'
        if _origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(_origin)

# ============================================================
# 超级管理员配置（硬编码，不存入数据库）
# ============================================================
SUPER_ADMINS = {
    "quantadmin": "$2b$04$PDN0apR/3MAoSOJYh3ykCeW6U/ocnu4MDV3t9WH.bnYxq30D6kMQi",  # quantclaw12345678
}

# ============================================================
# 国际化
# ============================================================
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# ============================================================
# 静态文件
# ============================================================
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'static'

STATICFILES_DIRS = [
    BASE_DIR.parent / 'frontend' / 'css',
    BASE_DIR.parent / 'frontend' / 'js',
    BASE_DIR.parent / 'frontend' / 'assets',
    BASE_DIR.parent / 'frontend' / 'lib',
]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ============================================================
# 专家系统：对象存储 + 下载签名
# ============================================================
STORAGE_BACKEND = os.environ.get('STORAGE_BACKEND', 'local').lower()
if STORAGE_BACKEND not in ('local', 'oss'):
    raise RuntimeError(
        f"STORAGE_BACKEND 仅支持 local/oss，当前为: {STORAGE_BACKEND!r}"
    )

# local 模式：落本地目录
EXPERT_LOCAL_STORAGE_DIR = (
    Path(os.environ.get('EXPERT_LOCAL_STORAGE_DIR', './tmp/expert-packages'))
    .resolve()
)
if STORAGE_BACKEND == 'local':
    EXPERT_LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# oss 模式：必填项校验
OSS_ACCESS_KEY_ID = os.environ.get('OSS_ACCESS_KEY_ID', '')
OSS_ACCESS_KEY_SECRET = os.environ.get('OSS_ACCESS_KEY_SECRET', '')
OSS_ENDPOINT = os.environ.get('OSS_ENDPOINT', '')
OSS_BUCKET = os.environ.get('OSS_BUCKET', '')
OSS_CDN_DOMAIN = os.environ.get('OSS_CDN_DOMAIN', '')

if STORAGE_BACKEND == 'oss':
    _missing = [
        name for name, val in (
            ('OSS_ACCESS_KEY_ID', OSS_ACCESS_KEY_ID),
            ('OSS_ACCESS_KEY_SECRET', OSS_ACCESS_KEY_SECRET),
            ('OSS_ENDPOINT', OSS_ENDPOINT),
            ('OSS_BUCKET', OSS_BUCKET),
        ) if not val
    ]
    if _missing:
        raise RuntimeError(
            f"STORAGE_BACKEND=oss 时必须配置: {', '.join(_missing)}"
        )

# 下载签名：HMAC-SHA256 密钥 + TTL
# dev / test 环境也需要非空值；production 请配置 ≥ 32 字节的强随机 key
EXPERT_DOWNLOAD_SIGN_KEY = os.environ.get(
    'EXPERT_DOWNLOAD_SIGN_KEY',
    '',
)
if not EXPERT_DOWNLOAD_SIGN_KEY:
    raise RuntimeError(
        'EXPERT_DOWNLOAD_SIGN_KEY 不可为空，.env 中必须配置（dev/test 可用固定值，'
        'production 请用 `openssl rand -hex 32` 生成）'
    )
if len(EXPERT_DOWNLOAD_SIGN_KEY.encode('utf-8')) < 32:
    raise RuntimeError(
        f'EXPERT_DOWNLOAD_SIGN_KEY 长度不足 32 字节（当前 {len(EXPERT_DOWNLOAD_SIGN_KEY.encode("utf-8"))} 字节）'
    )

try:
    EXPERT_DOWNLOAD_TTL_SECONDS = int(os.environ.get('EXPERT_DOWNLOAD_TTL_SECONDS', '600'))
except ValueError as e:
    raise RuntimeError('EXPERT_DOWNLOAD_TTL_SECONDS 必须是整数') from e
if EXPERT_DOWNLOAD_TTL_SECONDS <= 0 or EXPERT_DOWNLOAD_TTL_SECONDS > 86400:
    raise RuntimeError('EXPERT_DOWNLOAD_TTL_SECONDS 必须在 (0, 86400] 区间内')

# 单个 expert ZIP 包最大尺寸（字节），防止恶意上传
EXPERT_PACKAGE_MAX_BYTES = 100 * 1024 * 1024  # 100 MiB

# 专家包 Object Key 前缀（同时作用于 local + oss 两套适配器）
# 默认 'expert-packages/'，强烈建议在生产中显式配置业务前缀以隔离共享 bucket
_OSS_KEY_PREFIX_RAW = os.environ.get('OSS_KEY_PREFIX', 'expert-packages/').strip().strip('/')
if not _OSS_KEY_PREFIX_RAW:
    raise RuntimeError('OSS_KEY_PREFIX 不可为空（不允许落到 bucket 根目录）')
OSS_KEY_PREFIX = _OSS_KEY_PREFIX_RAW + '/'  # 规范化：确保以单个 '/' 结尾
del _OSS_KEY_PREFIX_RAW

# ============================================================
# Logging 配置
# ============================================================
# 同时输出到 stdout（docker logs 可见）和 /app/logs/django.log（持久化）
# 文件日志便于事后查询与审计
import logging.config
LOGS_DIR = BASE_DIR / 'logs'
LOGS_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name} {process:d} {thread:d} | {message}',
            'style': '{',
        },
        'simple': {
            'format': '[{asctime}] {levelname} {name} | {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
            'level': 'INFO',
        },
        'file_general': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'django.log',
            'maxBytes': 10 * 1024 * 1024,  # 10MB
            'backupCount': 5,
            'encoding': 'utf-8',
            'formatter': 'verbose',
            'level': 'INFO',
        },
        'file_errors': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOGS_DIR / 'errors.log',
            'maxBytes': 10 * 1024 * 1024,  # 10MB
            'backupCount': 5,
            'encoding': 'utf-8',
            'formatter': 'verbose',
            'level': 'WARNING',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file_general', 'file_errors'],
            'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'apps': {
            'handlers': ['console', 'file_general', 'file_errors'],
            'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
    },
}

"""
Django settings for admin_backend project.

Generated for QuantClaw Admin Website.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 加载项目根目录的 .env 文件
load_dotenv(BASE_DIR.parent / '.env')

# ============================================================
# 安全与调试配置
# ============================================================
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-change-me-in-production-!@#$%^&*()'
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() == 'true'

ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# ============================================================
# 应用定义
# ============================================================
INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'apps.auth_app',
    'apps.device_app',
    'apps.dashboard_app',
    'apps.expert_app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'apps.auth_app.middleware.AdminAuthMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'admin_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR.parent / 'frontend'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'admin_backend.wsgi.application'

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
        'CONN_MAX_AGE': 600,
        'CONN_HEALTH_CHECKS': True,
        'OPTIONS': {
            'connect_timeout': 10,
            'options': '-c search_path=public',
        },
    }
}

# ============================================================
# 认证与 Session 配置
# ============================================================
AUTHENTICATION_BACKENDS = [
    'apps.auth_app.backends.SuperAdminBackend',
    'apps.auth_app.backends.AdminUserBackend',
]

SESSION_COOKIE_AGE = 7200
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = False  # 开发环境设为 False，生产环境设为 True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

LOGIN_URL = '/api/auth/login/'

# ============================================================
# CSRF 配置
# ============================================================
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = False  # 开发环境设为 False，生产环境设为 True
CSRF_TRUSTED_ORIGINS = []

# ============================================================
# 超级管理员配置（硬编码，不存入数据库）
# ============================================================
SUPER_ADMINS = {
    "quantadmin": "$2b$12$0votHSOkbYIKOD3.lttWn.3OWy4W5FZZczjDk1D04y6FcjNU3PVBC",
}

# ============================================================
# 国际化
# ============================================================
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# ============================================================
# 静态文件
# ============================================================
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'static'

STATICFILES_DIRS = [
    BASE_DIR.parent / 'frontend' / 'css',
    BASE_DIR.parent / 'frontend' / 'js',
    BASE_DIR.parent / 'frontend' / 'assets',
    BASE_DIR.parent / 'frontend' / 'lib',
]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ============================================================
# 专家系统：对象存储 + 下载签名
# ============================================================
STORAGE_BACKEND = os.environ.get('STORAGE_BACKEND', 'local').lower()
if STORAGE_BACKEND not in ('local', 'oss'):
    raise RuntimeError(
        f"STORAGE_BACKEND 仅支持 local/oss，当前为: {STORAGE_BACKEND!r}"
    )

# local 模式：落本地目录
EXPERT_LOCAL_STORAGE_DIR = (
    Path(os.environ.get('EXPERT_LOCAL_STORAGE_DIR', './tmp/expert-packages'))
    .resolve()
)
if STORAGE_BACKEND == 'local':
    EXPERT_LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# oss 模式：必填项校验
OSS_ACCESS_KEY_ID = os.environ.get('OSS_ACCESS_KEY_ID', '')
OSS_ACCESS_KEY_SECRET = os.environ.get('OSS_ACCESS_KEY_SECRET', '')
OSS_ENDPOINT = os.environ.get('OSS_ENDPOINT', '')
OSS_BUCKET = os.environ.get('OSS_BUCKET', '')
OSS_CDN_DOMAIN = os.environ.get('OSS_CDN_DOMAIN', '')

if STORAGE_BACKEND == 'oss':
    _missing = [
        name for name, val in (
            ('OSS_ACCESS_KEY_ID', OSS_ACCESS_KEY_ID),
            ('OSS_ACCESS_KEY_SECRET', OSS_ACCESS_KEY_SECRET),
            ('OSS_ENDPOINT', OSS_ENDPOINT),
            ('OSS_BUCKET', OSS_BUCKET),
        ) if not val
    ]
    if _missing:
        raise RuntimeError(
            f"STORAGE_BACKEND=oss 时必须配置: {', '.join(_missing)}"
        )

# 下载签名：HMAC-SHA256 密钥 + TTL
# dev / test 环境也需要非空值；production 请配置 ≥ 32 字节的强随机 key
EXPERT_DOWNLOAD_SIGN_KEY = os.environ.get(
    'EXPERT_DOWNLOAD_SIGN_KEY',
    '',
)
if not EXPERT_DOWNLOAD_SIGN_KEY:
    raise RuntimeError(
        'EXPERT_DOWNLOAD_SIGN_KEY 不可为空，.env 中必须配置（dev/test 可用固定值，'
        'production 请用 `openssl rand -hex 32` 生成）'
    )
if len(EXPERT_DOWNLOAD_SIGN_KEY.encode('utf-8')) < 32:
    raise RuntimeError(
        f'EXPERT_DOWNLOAD_SIGN_KEY 长度不足 32 字节（当前 {len(EXPERT_DOWNLOAD_SIGN_KEY.encode("utf-8"))} 字节）'
    )

try:
    EXPERT_DOWNLOAD_TTL_SECONDS = int(os.environ.get('EXPERT_DOWNLOAD_TTL_SECONDS', '600'))
except ValueError as e:
    raise RuntimeError('EXPERT_DOWNLOAD_TTL_SECONDS 必须是整数') from e
if EXPERT_DOWNLOAD_TTL_SECONDS <= 0 or EXPERT_DOWNLOAD_TTL_SECONDS > 86400:
    raise RuntimeError('EXPERT_DOWNLOAD_TTL_SECONDS 必须在 (0, 86400] 区间内')

# 单个 expert ZIP 包最大尺寸（字节），防止恶意上传
EXPERT_PACKAGE_MAX_BYTES = 100 * 1024 * 1024  # 100 MiB

# 专家包 Object Key 前缀（同时作用于 local + oss 两套适配器）
# 默认 'expert-packages/'，强烈建议在生产中显式配置业务前缀以隔离共享 bucket
_OSS_KEY_PREFIX_RAW = os.environ.get('OSS_KEY_PREFIX', 'expert-packages/').strip().strip('/')
if not _OSS_KEY_PREFIX_RAW:
    raise RuntimeError('OSS_KEY_PREFIX 不可为空（不允许落到 bucket 根目录）')
OSS_KEY_PREFIX = _OSS_KEY_PREFIX_RAW + '/'  # 规范化：保证以单个 '/' 结尾
del _OSS_KEY_PREFIX_RAW
