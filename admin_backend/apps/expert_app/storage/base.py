# apps/expert_app/storage/base.py
"""
Storage 抽象基类 + 公共数据结构。

具体实现：
  - LocalStorage：本地文件系统（dev / test）
  - OssStorage ：阿里云 OSS（prod）

约定：
  - object_key 在 OSS 模式下形如 'expert-packages/<slug>/<version>/expert-package.zip'
  - 上传 URL 默认为 HTTP PUT（直接传 ZIP 字节流）
  - 下载 URL 默认为 HTTP GET（带签名参数）
  - 所有方法抛 StorageError 子类以便 view 层统一捕获
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class StorageError(Exception):
    """存储层通用错误基类。"""


class ObjectNotFound(StorageError):
    """对象不存在。"""


class SignatureError(StorageError):
    """签名校验失败 / 过期。"""


@dataclass(frozen=True)
class SignedUrl:
    """存储后端签发的临时 URL。"""

    url: str
    method: str            # "PUT" / "GET"
    headers: dict          # 客户端必须携带的 header（Content-Type / x-oss-...）
    object_key: str
    expires_at: int        # unix timestamp（秒）


class BaseStorage(Protocol):
    """所有适配器必须实现的方法。"""

    backend_name: str

    # ---- 上传 ----
    def generate_upload_url(
        self,
        object_key: str,
        content_type: str = 'application/zip',
        ttl_seconds: int = 600,
    ) -> SignedUrl: ...

    # ---- 下载 ----
    def generate_download_url(
        self,
        object_key: str,
        ttl_seconds: int = 600,
        response_content_disposition: str | None = None,
    ) -> SignedUrl: ...

    # ---- 通用 ----
    def head_object(self, object_key: str) -> dict:  # 返回 size / etag / ...
        ...

    def get_object_bytes(self, object_key: str) -> bytes: ...

    def delete_object(self, object_key: str) -> None: ...
