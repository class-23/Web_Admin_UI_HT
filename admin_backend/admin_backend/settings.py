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
