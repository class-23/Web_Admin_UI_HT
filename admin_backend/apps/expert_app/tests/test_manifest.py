"""
Manifest 解析 / Schema 校验测试（Phase 3）。

覆盖：
  - 合法 manifest 通过
  - 缺少必填字段 → ManifestInvalid
  - slug pattern 不匹配 → ManifestInvalid
  - ZIP 缺 manifest.json → ManifestNotFound
  - ZIP 多个 manifest.json → ManifestInvalid
  - ZIP 损坏 → ManifestInvalid
  - 一致性校验 (slug/version 与 URL 不一致)
"""

import io
import json
import zipfile

from django.test import SimpleTestCase

from apps.expert_app.manifest import (
    ManifestInvalid,
    ManifestNotFound,
    check_manifest_consistency,
    extract_manifest_from_zip_bytes,
    validate_manifest,
)


def _build_zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


def _valid_manifest(slug: str = 'fullstack-architect', version: str = '1.0.0') -> dict:
    return {
        'expert': {
            'slug': slug,
            'name': '全栈架构专家',
            'kind': 'expert',
            'category': 'engineering',
            'summary': '架构评审',
            'defaultLaunchTarget': 'chat',
        },
        'version': {
            'name': version,
            'artifactSha256': 'a' * 64,
            'artifactSize': 123,
            'releaseNotes': 'init',
        },
        'profileTemplate': {
            'displayName': '全栈架构专家',
            'systemPromptPath': 'prompts/system.md',
            'avatarPath': 'assets/avatar.png',
            'starterPrompts': ['帮我评审架构'],
            'defaultSkills': ['architecture-review'],
        },
    }


class ValidateManifestTests(SimpleTestCase):
    def test_valid_manifest_passes(self):
        validate_manifest(_valid_manifest())

    def test_missing_required_field_rejected(self):
        bad = _valid_manifest()
        del bad['profileTemplate']
        with self.assertRaises(ManifestInvalid):
            validate_manifest(bad)

    def test_invalid_slug_pattern_rejected(self):
        bad = _valid_manifest()
        bad['expert']['slug'] = 'Bad Slug'
        with self.assertRaises(ManifestInvalid):
            validate_manifest(bad)

    def test_invalid_kind_rejected(self):
        bad = _valid_manifest()
        bad['expert']['kind'] = 'god'
        with self.assertRaises(ManifestInvalid):
            validate_manifest(bad)

    def test_invalid_sha256_pattern_rejected(self):
        bad = _valid_manifest()
        bad['version']['artifactSha256'] = 'not-hex'
        with self.assertRaises(ManifestInvalid):
            validate_manifest(bad)

    def test_additional_property_rejected(self):
        bad = _valid_manifest()
        bad['expert']['unexpected'] = 'x'
        with self.assertRaises(ManifestInvalid):
            validate_manifest(bad)


class ExtractManifestTests(SimpleTestCase):
    def test_extract_root_manifest(self):
        m = _valid_manifest()
        body = _build_zip({
            'manifest.json': json.dumps(m, ensure_ascii=False).encode('utf-8'),
            'prompts/system.md': b'you are an expert',
        })
        out = extract_manifest_from_zip_bytes(body)
        self.assertEqual(out, m)

    def test_missing_manifest_raises_not_found(self):
        body = _build_zip({'other.txt': b'x'})
        with self.assertRaises(ManifestNotFound):
            extract_manifest_from_zip_bytes(body)

    def test_duplicate_root_manifest_raises_invalid(self):
        body = _build_zip({
            'manifest.json': b'{}',
            './manifest.json': b'{}',
        })
        with self.assertRaises(ManifestInvalid):
            extract_manifest_from_zip_bytes(body)

    def test_corrupt_zip_raises_invalid(self):
        with self.assertRaises(ManifestInvalid):
            extract_manifest_from_zip_bytes(b'NOT_A_ZIP')

    def test_manifest_in_nested_dir_ignored(self):
        # 只允许 ZIP 根目录的 manifest.json
        body = _build_zip({'nested/manifest.json': b'{}'})
        with self.assertRaises(ManifestNotFound):
            extract_manifest_from_zip_bytes(body)

    def test_invalid_manifest_content_raises_invalid(self):
        body = _build_zip({'manifest.json': b'{"expert": "not-an-object"}'})
        with self.assertRaises(ManifestInvalid):
            extract_manifest_from_zip_bytes(body)


class ConsistencyTests(SimpleTestCase):
    def test_consistent_passes(self):
        m = _valid_manifest(slug='fullstack-architect', version='1.0.0')
        check_manifest_consistency(m, expected_slug='fullstack-architect', expected_version='1.0.0')

    def test_slug_mismatch_rejected(self):
        m = _valid_manifest(slug='other', version='1.0.0')
        with self.assertRaises(ManifestInvalid):
            check_manifest_consistency(m, expected_slug='fullstack-architect', expected_version='1.0.0')

    def test_version_mismatch_rejected(self):
        m = _valid_manifest(slug='fullstack-architect', version='0.9.0')
        with self.assertRaises(ManifestInvalid):
            check_manifest_consistency(m, expected_slug='fullstack-architect', expected_version='1.0.0')
