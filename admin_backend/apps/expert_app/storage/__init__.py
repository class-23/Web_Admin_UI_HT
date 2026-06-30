# apps/expert_app/storage/__init__.py
"""
对象存储适配层（Phase 3）。

对外只暴露 `get_storage()` 一个工厂；view 层不直接 import local/oss，
避免出现 if-STORAGE_BACKEND 散落。
"""

from django.conf import settings

from .base import BaseStorage, SignedUrl, StorageError  # noqa: F401


_storage_singleton: BaseStorage | None = None


def get_storage() -> BaseStorage:
    """根据 settings.STORAGE_BACKEND 返回对应适配器（单例）。"""
    global _storage_singleton
    if _storage_singleton is None:
        backend = settings.STORAGE_BACKEND
        if backend == 'local':
            from .local import LocalStorage
            _storage_singleton = LocalStorage(
                root_dir=settings.EXPERT_LOCAL_STORAGE_DIR,
                sign_key=settings.EXPERT_DOWNLOAD_SIGN_KEY,
            )
        elif backend == 'oss':
            from .oss import OssStorage
            _storage_singleton = OssStorage(
                access_key_id=settings.OSS_ACCESS_KEY_ID,
                access_key_secret=settings.OSS_ACCESS_KEY_SECRET,
                endpoint=settings.OSS_ENDPOINT,
                bucket_name=settings.OSS_BUCKET,
                cdn_domain=settings.OSS_CDN_DOMAIN,
            )
        else:
            raise RuntimeError(f"未知 STORAGE_BACKEND: {backend!r}")
    return _storage_singleton


def reset_storage_singleton() -> None:
    """仅供测试使用：清空单例以便切换 STORAGE_BACKEND。"""
    global _storage_singleton
    _storage_singleton = None
