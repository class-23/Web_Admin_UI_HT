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
# Redis 配置（手机号变更临时存储 + 云端 API 队列）
# ============================================================
REDIS_HOST = os.environ.get('REDIS_HOST', 'redis')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
REDIS_DB = int(os.environ.get('REDIS_DB', 0))
REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', None)
# Redis 手机号更新队列 TTL（秒），默认 7 天
PHONE_UPDATE_REDIS_TTL = int(os.environ.get('PHONE_UPDATE_REDIS_TTL', 604800))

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