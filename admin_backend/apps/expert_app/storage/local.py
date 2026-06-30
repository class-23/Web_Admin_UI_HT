# apps/expert_app/storage/local.py
"""
本地文件系统存储适配器（仅 dev / test 使用）。

URL 形态：
  PUT  http://<host>/api/internal/local-storage/<key>?expires=<unix>&sig=<hmac>
  GET  http://<host>/api/internal/local-storage/<key>?expires=<unix>&sig=<hmac>&disposition=...

实现要点：
  - 文件落在 settings.EXPERT_LOCAL_STORAGE_DIR 下，目录结构与 OSS 保持一致
  - HMAC 签名 payload = f"local-storage|{method}|{key}|{expires_unix}"
  - 收到 PUT 时立即写入 .tmp → rename 到正式路径，保证原子性
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from pathlib import Path
from urllib.parse import quote

from .base import ObjectNotFound, SignatureError, SignedUrl, StorageError


_LOCAL_SIGN_PREFIX = 'local-storage'


def _sign(method: str, key: str, expires_unix: int, sign_key: str) -> str:
    payload = f"{_LOCAL_SIGN_PREFIX}|{method.upper()}|{key}|{expires_unix}"
    digest = hmac.new(
        sign_key.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()
    return digest


class LocalStorage:
    """Local filesystem 适配器。"""

    backend_name = 'local'

    def __init__(self, root_dir: Path, sign_key: str) -> None:
        self.root_dir = Path(root_dir)
        self.sign_key = sign_key
        self.root_dir.mkdir(parents=True, exist_ok=True)

    # -------- 路径解析 --------
    def _abs_path(self, object_key: str) -> Path:
        # 防止 key 中包含 .. 越权
        clean = object_key.replace('\\', '/').lstrip('/')
        if '..' in clean.split('/'):
            raise StorageError(f"非法 object_key: {object_key!r}")
        return self.root_dir / clean

    # -------- 对外 API --------
    def generate_upload_url(
        self,
        object_key: str,
        content_type: str = 'application/zip',
        ttl_seconds: int = 600,
    ) -> SignedUrl:
        return self._generate_url('PUT', object_key, ttl_seconds, content_type)

    def generate_download_url(
        self,
        object_key: str,
        ttl_seconds: int = 600,
        response_content_disposition: str | None = None,
    ) -> SignedUrl:
        # disposition 通过 query 传递，view 层在收到 GET 时处理
        return self._generate_url(
            'GET',
            object_key,
            ttl_seconds,
            extra_query={'disposition': response_content_disposition} if response_content_disposition else None,
        )

    def _generate_url(
        self,
        method: str,
        object_key: str,
        ttl_seconds: int,
        content_type: str | None = None,
        extra_query: dict | None = None,
    ) -> SignedUrl:
        expires_at = int(time.time()) + int(ttl_seconds)
        sig = _sign(method, object_key, expires_at, self.sign_key)
        from django.conf import settings
        base = getattr(settings, 'LOCAL_STORAGE_URL_BASE', '/api/internal/local-storage')
        url = f"{base}/{quote(object_key, safe='/')}?expires={expires_at}&sig={sig}"
        if method == 'PUT' and content_type:
            url += f'&ct={quote(content_type)}'
        if extra_query:
            for k, v in extra_query.items():
                if v is None:
                    continue
                url += f'&{quote(k)}={quote(str(v))}'
        return SignedUrl(
            url=url,
            method=method,
            headers={'Content-Type': content_type} if content_type and method == 'PUT' else {},
            object_key=object_key,
            expires_at=expires_at,
        )

    # -------- 通用 --------
    def head_object(self, object_key: str) -> dict:
        p = self._abs_path(object_key)
        if not p.exists():
            raise ObjectNotFound(object_key)
        st = p.stat()
        return {
            'size': st.st_size,
            'etag': hashlib.md5(p.read_bytes()).hexdigest(),
            'last_modified': int(st.st_mtime),
        }

    def get_object_bytes(self, object_key: str) -> bytes:
        p = self._abs_path(object_key)
        if not p.exists():
            raise ObjectNotFound(object_key)
        return p.read_bytes()

    def delete_object(self, object_key: str) -> None:
        p = self._abs_path(object_key)
        try:
            p.unlink()
        except FileNotFoundError:
            return
        except OSError as e:
            raise StorageError(f"delete_object 失败: {e}") from e

    # -------- 内部写 --------
    def put_object(self, object_key: str, body: bytes, content_type: str = 'application/octet-stream') -> None:
        """仅供 local-storage 中转 view 调用：原子写入。"""
        p = self._abs_path(object_key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + '.tmp')
        try:
            with open(tmp, 'wb') as f:
                f.write(body)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, p)
        except Exception:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise

    # -------- 签名校验（供中转 view 使用） --------
    def verify_signature(self, method: str, object_key: str, expires: int, signature: str) -> None:
        if int(expires) < int(time.time()):
            raise SignatureError('签名已过期')
        expected = _sign(method, object_key, int(expires), self.sign_key)
        if not hmac.compare_digest(expected, signature or ''):
            raise SignatureError('签名校验失败')
