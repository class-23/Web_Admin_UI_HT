# apps/expert_app/manifest.py
"""
Manifest 解析与 schema 校验（Phase 3）。

约束（见 design §6.2 / §6.3）：
  - ZIP 包根目录必须存在 `manifest.json`
  - 不允许多个 `manifest.json`
  - manifest.json 走 JSON Schema (draft 2020-12) 严格校验
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import Draft202012Validator

from apps.expert_app.storage.base import ObjectNotFound, StorageError
from apps.expert_app.storage import get_storage


MANIFEST_FILENAME = 'manifest.json'
_SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9_\-]{0,99}$')


# ============================================================
# 异常
# ============================================================
class ManifestError(Exception):
    """Manifest 校验或解析失败。"""


class ManifestNotFound(ManifestError):
    pass


class ManifestInvalid(ManifestError):
    """schema 校验失败 / 类型错误 / 必填缺失。"""


# ============================================================
# Schema 单例加载
# ============================================================
_SCHEMA_PATH = Path(__file__).resolve().parent / 'schemas' / 'expert_manifest.schema.json'
_VALIDATOR: Draft202012Validator | None = None


def _get_validator() -> Draft202012Validator:
    global _VALIDATOR
    if _VALIDATOR is None:
        with open(_SCHEMA_PATH, 'r', encoding='utf-8') as f:
            schema = json.load(f)
        _VALIDATOR = Draft202012Validator(schema)
    return _VALIDATOR


# ============================================================
# 校验逻辑
# ============================================================
def validate_manifest(data: Any) -> None:
    """对已经反序列化的 dict 做 schema 校验，失败抛 ManifestInvalid。"""
    validator = _get_validator()
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
    if errors:
        # 只暴露前 5 条错误信息，避免日志被淹没
        msgs = []
        for err in errors[:5]:
            path = '/'.join(str(p) for p in err.absolute_path) or '<root>'
            msgs.append(f"{path}: {err.message}")
        raise ManifestInvalid('; '.join(msgs))


def _read_manifest_from_bytes(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ManifestInvalid(f'manifest.json 不是合法 UTF-8 JSON: {e}') from e
    if not isinstance(data, dict):
        raise ManifestInvalid('manifest.json 顶层必须是 object')
    return data


def extract_manifest_from_zip_bytes(zip_bytes: bytes) -> dict:
    """从 ZIP 字节流抽取并校验 manifest.json。"""
    import io
    import zipfile

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise ManifestInvalid(f'ZIP 包格式损坏: {e}') from e
    if zf.testzip() is not None:
        raise ManifestInvalid('ZIP 包 CRC 校验失败')

    manifest_names = [n for n in zf.namelist() if n.endswith(MANIFEST_FILENAME)]
    # 只接受 ZIP 根目录的 manifest.json
    root_candidates = [n for n in manifest_names if n == MANIFEST_FILENAME or n == f'./{MANIFEST_FILENAME}']
    if not root_candidates:
        raise ManifestNotFound(f'ZIP 根目录缺少 {MANIFEST_FILENAME}')
    if len(root_candidates) > 1:
        raise ManifestInvalid(f'ZIP 根目录存在多个 {MANIFEST_FILENAME}')
    name = root_candidates[0]
    with zf.open(name) as f:
        raw = f.read()
    data = _read_manifest_from_bytes(raw)
    validate_manifest(data)
    return data


# ============================================================
# Storage 一站式抽取（confirm-upload 阶段使用）
# ============================================================
@dataclass
class ExtractedManifest:
    manifest: dict
    zip_size: int
    zip_sha256: str


def _sha256_hex(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def extract_manifest_from_storage(object_key: str) -> ExtractedManifest:
    """从存储后端拉取 ZIP，校验并提取 manifest。"""
    storage = get_storage()
    try:
        body = storage.get_object_bytes(object_key)
    except ObjectNotFound as e:
        raise ManifestNotFound(str(e)) from e
    except StorageError:
        raise
    if not body:
        raise ManifestInvalid('ZIP 包为空')
    data = extract_manifest_from_zip_bytes(body)
    return ExtractedManifest(
        manifest=data,
        zip_size=len(body),
        zip_sha256=_sha256_hex(body),
    )


# ============================================================
# 一致性校验（manifest 内容 vs DB 现有元数据）
# ============================================================
def check_manifest_consistency(
    manifest: dict,
    *,
    expected_slug: str,
    expected_version: str,
) -> None:
    """确保 manifest 中的 expert.slug / version.name 与 URL 一致。"""
    if not _SLUG_RE.fullmatch(expected_slug or ''):
        raise ManifestInvalid(f'URL slug 不合法: {expected_slug!r}')
    if not (expected_version or '').strip():
        raise ManifestInvalid('URL version 不能为空')
    expert = manifest.get('expert') or {}
    version = manifest.get('version') or {}
    if expert.get('slug') != expected_slug:
        raise ManifestInvalid(
            f"manifest.expert.slug={expert.get('slug')!r} 与 URL slug={expected_slug!r} 不一致"
        )
    if version.get('name') != expected_version:
        raise ManifestInvalid(
            f"manifest.version.name={version.get('name')!r} 与 URL version={expected_version!r} 不一致"
        )


# ============================================================
# 服务端从 Expert 模型自动构建 manifest（向导发布用）
# ============================================================
def build_manifest_from_expert(
    *,
    expert,
    version_name: str,
    icon_path: str,
    cover_path: str,
    starter_prompts: list[str] | None = None,
    default_skills: list[str] | None = None,
) -> dict:
    """从 Expert ORM 实例构建一份 manifest.json（不再走 schema 校验，因为
    sha256/size 由后端在打包时计算，调用方在打包完成后无需再 validate）。

    返回结构与 schema 完全一致（除了 version.artifactSha256/Size 占位为 0，
    由调用方覆盖）。
    """
    return {
        'expert': {
            'slug': expert.slug,
            'name': expert.name,
            'kind': expert.kind,
            'category': expert.category.slug,
            'summary': expert.summary or '',
            'defaultLaunchTarget': expert.default_launch_target or 'chat',
        },
        'version': {
            'name': version_name,
            'artifactSha256': '',  # 占位 - 调用方在打包后回填
            'artifactSize': 0,
        },
        'profileTemplate': {
            'displayName': expert.name,
            'systemPromptPath': 'prompts/system.md',
            'avatarPath': icon_path,
            'starterPrompts': list(starter_prompts or []),
            'defaultSkills': list(default_skills or []),
        },
    }
