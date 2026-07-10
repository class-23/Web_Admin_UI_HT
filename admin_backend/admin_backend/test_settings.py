"""
测试专用配置 — 使用 SQLite 作为测试数据库
避免对 PostgreSQL 的依赖和权限问题
"""
import os

# 测试环境变量兜底
from .settings import *  # noqa: F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}
