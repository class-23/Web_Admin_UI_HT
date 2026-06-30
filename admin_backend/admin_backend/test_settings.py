"""
测试专用配置 — 使用 SQLite 作为测试数据库
避免对 PostgreSQL 的依赖和权限问题
"""
import os

# 测试环境变量兜底（确保 EXPERT_DOWNLOAD_SIGN_KEY 等通过 fail-fast 校验）
os.environ.setdefault('EXPERT_DOWNLOAD_SIGN_KEY', 'test-expert-download-sign-key-32bytes1234567890')

from .settings import *  # noqa: F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}
