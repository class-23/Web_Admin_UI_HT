# apps/expert_app/storage/oss.py
"""
阿里云 OSS 适配器（prod 使用）。

使用 `oss2` SDK：
  - bucket = oss2.Bucket(auth, endpoint, bucket_name)
  - 上传 URL：bucket.sign_url('PUT', key, expires)  →  PUT 直传
  - 下载 URL：bucket.sign_url('GET', key, expires, params={...})  →  GET 直传
  - get_object / head_object / delete_object 由 SDK 提供

注意：
  - endpoint 形如 'https://oss-cn-hangzhou.aliyuncs.com'
  - 若配置 OSS_CDN_DOMAIN，则下载 URL 替换 host（不替换签名参数）
"""

from __future__ import annotations

import logging
import time
from typing import Any

from .base import ObjectNotFound, SignedUrl, StorageError

logger = logging.getLogger(__name__)


class OssStorage:
    """Aliyun OSS 适配器。"""

    backend_name = 'oss'

    def __init__(
        self,
        access_key_id: str,
        access_key_secret: str,
        endpoint: str,
        bucket_name: str,
        cdn_domain: str = '',
    ) -> None:
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.endpoint = endpoint
        self.bucket_name = bucket_name
        self.cdn_domain = cdn_domain.strip() if cdn_domain else ''
        self._bucket: Any = None  # lazy init

    @property
    def bucket(self) -> Any:
        if self._bucket is None:
            import oss2  # 延迟 import，dev/test 不需要
            auth = oss2.Auth(self.access_key_id, self.access_key_secret)
            self._bucket = oss2.Bucket(auth, self.endpoint, self.bucket_name)
        return self._bucket

    # -------- URL 生成 --------
    def _replace_cdn(self, url: str) -> str:
        if not self.cdn_domain:
            return url
        # 把 host 替换为 CDN domain
        from urllib.parse import urlparse, urlunparse
        parsed = urlparse(url)
        netloc = self.cdn_domain
        # CDN 一般仍走 https
        if '://' not in netloc:
            scheme = parsed.scheme or 'https'
            netloc = f"{scheme}://{netloc}"
        return urlunparse(parsed._replace(netloc=netloc))

    def generate_upload_url(
        self,
        object_key: str,
        content_type: str = 'application/zip',
        ttl_seconds: int = 600,
    ) -> SignedUrl:
        try:
            url = self.bucket.sign_url('PUT', object_key, ttl_seconds, headers={'Content-Type': content_type})
        except Exception as e:  # noqa: BLE001
            raise StorageError(f"OSS 上传 URL 签发失败: {e}") from e
        return SignedUrl(
            url=url,
            method='PUT',
            headers={'Content-Type': content_type},
            object_key=object_key,
            expires_at=int(time.time()) + ttl_seconds,
        )

    def generate_download_url(
        self,
        object_key: str,
        ttl_seconds: int = 600,
        response_content_disposition: str | None = None,
    ) -> SignedUrl:
        params: dict[str, str] = {}
        if response_content_disposition:
            # OSS 约定参数：response-content-disposition
            params['response-content-disposition'] = response_content_disposition
        try:
            url = self.bucket.sign_url('GET', object_key, ttl_seconds, params=params)
        except Exception as e:  # noqa: BLE001
            raise StorageError(f"OSS 下载 URL 签发失败: {e}") from e
        url = self._replace_cdn(url)
        return SignedUrl(
            url=url,
            method='GET',
            headers={},
            object_key=object_key,
            expires_at=int(time.time()) + ttl_seconds,
        )

    # -------- 通用 --------
    def head_object(self, object_key: str) -> dict:
        try:
            result = self.bucket.head_object(object_key)
        except Exception as e:  # noqa: BLE001
            # oss2.exceptions.NoSuchKey 等
            if getattr(e, 'status', 404) == 404 or 'NoSuchKey' in repr(e):
                raise ObjectNotFound(object_key) from e
            raise StorageError(f"OSS head_object 失败: {e}") from e
        return {
            'size': getattr(result, 'content_length', 0),
            'etag': getattr(result, 'etag', ''),
            'last_modified': int(getattr(result, 'last_modified', 0)),
        }

    def get_object_bytes(self, object_key: str) -> bytes:
        try:
            result = self.bucket.get_object(object_key)
            return result.read()
        except Exception as e:  # noqa: BLE001
            if getattr(e, 'status', 404) == 404 or 'NoSuchKey' in repr(e):
                raise ObjectNotFound(object_key) from e
            raise StorageError(f"OSS get_object 失败: {e}") from e

    def delete_object(self, object_key: str) -> None:
        try:
            self.bucket.delete_object(object_key)
        except Exception as e:  # noqa: BLE001
            logger.warning("OSS delete_object 失败: %s", e)
            raise StorageError(f"OSS delete_object 失败: {e}") from e

    # -------- 非生产用：服务端直接 PUT --------
    # 生产流程是"客户端 PUT 到签名 URL"，本方法仅供管理命令（seed / 运维脚本）使用。
    # 大文件请走 generate_upload_url() 流程。
    def put_object(self, object_key: str, body: bytes, content_type: str = 'application/octet-stream') -> None:
        try:
            import oss2
            self.bucket.put_object(
                object_key, body,
                headers={'Content-Type': content_type},
            )
        except Exception as e:  # noqa: BLE001
            raise StorageError(f"OSS put_object 失败: {e}") from e
