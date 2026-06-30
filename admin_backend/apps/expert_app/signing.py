# apps/expert_app/signing.py
"""
下载签名模块（Phase 3）。

设计（参考 docs/expert_marketplace_design.md §7.3 / §9.2）：
  payload  = "{slug}|{version}|{expires_unix}|{client_id or '-'}"
  signature = base64(HMAC_SHA256(EXPERT_DOWNLOAD_SIGN_KEY, payload))

  下载 URL 由存储适配器签发（OSS GET 签名 / 本地 HMAC GET 签名），
  本模块额外生成"审计用"HMAC，客户端拼到 query：
    hmac=<sig>&hmac_exp=<unix>&client_id=<id>
  客户端目前不强制校验，服务端主要用它做审计与未来撤销。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Any

from django.conf import settings


SIGNATURE_ALGORITHM = 'HMAC-SHA256'


@dataclass(frozen=True)
class DownloadSignature:
    signature: str          # base64 编码
    expires_at: int         # unix timestamp
    client_id: str          # 透传，可能为 '-'
    payload: str            # 待签字符串


def sign_download_payload(
    slug: str,
    version: str,
    client_id: str = '',
    ttl_seconds: int | None = None,
    now_unix: int | None = None,
) -> DownloadSignature:
    """生成下载签名。"""
    key: Any = settings.EXPERT_DOWNLOAD_SIGN_KEY
    if not key:
        raise ValueError('EXPERT_DOWNLOAD_SIGN_KEY 未配置')
    ttl = int(ttl_seconds if ttl_seconds is not None else settings.EXPERT_DOWNLOAD_TTL_SECONDS)
    if ttl <= 0:
        raise ValueError('ttl_seconds 必须 > 0')
    now = int(now_unix if now_unix is not None else time.time())
    expires = now + ttl
    cid = (client_id or '').strip() or '-'
    payload = f"{slug}|{version}|{expires}|{cid}"
    digest = hmac.new(
        key.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256,
    ).digest()
    return DownloadSignature(
        signature=base64.urlsafe_b64encode(digest).decode('ascii').rstrip('='),
        expires_at=expires,
        client_id=cid,
        payload=payload,
    )


def verify_download_signature(
    slug: str,
    version: str,
    client_id: str,
    expires_unix: int,
    signature: str,
    now_unix: int | None = None,
) -> bool:
    """校验下载签名是否有效（含过期判断）。

    注意：使用常量时间比较防止 timing attack。
    """
    if not signature or not expires_unix:
        return False
    now = int(now_unix if now_unix is not None else time.time())
    if int(expires_unix) < now:
        return False
    key = settings.EXPERT_DOWNLOAD_SIGN_KEY
    if not key:
        return False
    cid = (client_id or '').strip() or '-'
    payload = f"{slug}|{version}|{int(expires_unix)}|{cid}"
    digest = hmac.new(
        key.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256,
    ).digest()
    expected = base64.urlsafe_b64encode(digest).decode('ascii').rstrip('=')
    return hmac.compare_digest(expected, signature)


def build_signed_query(slug: str, version: str, client_id: str = '') -> dict[str, str]:
    """辅助：生成附加到下载 URL 的 query 字典（不负责合并存储 URL 自身的参数）。"""
    sig = sign_download_payload(slug=slug, version=version, client_id=client_id)
    return {
        'hmac': sig.signature,
        'hmac_exp': str(sig.expires_at),
        'client_id': sig.client_id,
    }
