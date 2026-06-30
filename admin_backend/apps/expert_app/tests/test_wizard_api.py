"""
Phase 4: 向导一键发布 API 测试。

覆盖：
  - asset-upload-url：成功 / 错误 purpose
  - wizard-publish：成功路径（mock asset 已经落 local storage），返回 version
  - wizard-publish：缺少 system_prompt / 缺少资源 / 版本号已存在 → 400

策略：直接调用 view 函数（与 test_phase3_api 一致），避免 CSRF + middleware 复杂路径。
"""

import io
import json
import zipfile
import hashlib

from django.test import TestCase, override_settings

from apps.expert_app import views
from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertVersion,
)
from apps.expert_app.tests._factories import make_admin_request


CATEGORY_PAYLOAD = {'name': '工程', 'slug': 'engineering', 'sort_order': 1}


def _put_asset(storage, key: str, body: bytes) -> None:
    """直接落 local storage（用 put_object 接口）。"""
    storage.put_object(key, body, content_type='image/png')


@override_settings(
    STORAGE_BACKEND='local',
    EXPERT_DOWNLOAD_SIGN_KEY='test-key-12345678901234567890',
    EXPERT_DOWNLOAD_TTL_SECONDS=600,
    OSS_KEY_PREFIX='expert-packages/',
)
class WizardAssetUploadUrlTests(TestCase):
    def setUp(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()
        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='fullstack-architect',
            name='全栈架构专家',
            kind=Expert.KIND_EXPERT,
            category=self.category,
            status=Expert.STATUS_DRAFT,
        )

    def tearDown(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()

    def test_icon_upload_url_ok(self):
        req = make_admin_request('POST', f'/api/experts/admin/{self.expert.id}/asset-upload-url/',
                                 data={'purpose': 'icon', 'content_type': 'image/png'})
        resp = views.admin_expert_asset_upload_url_view(req, expert_id=self.expert.id)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['method'], 'PUT')
        self.assertIn('expert-packages/fullstack-architect/assets/icon.png', data['object_key'])

    def test_invalid_purpose(self):
        req = make_admin_request('POST', f'/api/experts/admin/{self.expert.id}/asset-upload-url/',
                                 data={'purpose': 'avatar'})
        resp = views.admin_expert_asset_upload_url_view(req, expert_id=self.expert.id)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(json.loads(resp.content)['code'], 400)


@override_settings(
    STORAGE_BACKEND='local',
    EXPERT_DOWNLOAD_SIGN_KEY='test-key-12345678901234567890',
    EXPERT_DOWNLOAD_TTL_SECONDS=600,
    OSS_KEY_PREFIX='expert-packages/',
)
class WizardPublishTests(TestCase):
    def setUp(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton, get_storage
        reset_storage_singleton()
        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='fullstack-architect',
            name='全栈架构专家',
            kind=Expert.KIND_EXPERT,
            category=self.category,
            status=Expert.STATUS_DRAFT,
        )
        self.storage = get_storage()
        self.icon_key = 'expert-packages/fullstack-architect/assets/icon.png'
        self.cover_key = 'expert-packages/fullstack-architect/assets/cover.png'
        _put_asset(self.storage, self.icon_key, b'\x89PNG\r\n\x1a\n' + b'fake-icon-bytes')
        _put_asset(self.storage, self.cover_key, b'\x89PNG\r\n\x1a\n' + b'fake-cover-bytes')

    def tearDown(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()

    def _post(self, payload):
        req = make_admin_request('POST', f'/api/experts/admin/{self.expert.id}/wizard-publish/',
                                 data=payload)
        return views.admin_expert_wizard_publish_view(req, expert_id=self.expert.id)

    def test_publish_ok(self):
        resp = self._post({
            'version': '1.0.0',
            'system_prompt': 'You are a senior architect.',
            'release_notes': 'first release',
            'icon_asset_key': self.icon_key,
            'cover_asset_key': self.cover_key,
            'starter_prompts': ['帮我评审架构'],
            'default_skills': ['architecture-review'],
        })
        self.assertEqual(resp.status_code, 200, resp.content)
        j = json.loads(resp.content)
        self.assertEqual(j['code'], 0)
        data = j['data']
        self.assertEqual(data['version']['version'], '1.0.0')
        self.assertTrue(data['version']['is_published'])
        self.assertIn('expert-packages/fullstack-architect/1.0.0/expert-package.zip', data['object_key'])
        self.assertEqual(len(data['sha256']), 64)
        self.assertGreater(data['size'], 0)

        body = self.storage.get_object_bytes(data['object_key'])
        zf = zipfile.ZipFile(io.BytesIO(body))
        names = set(zf.namelist())
        self.assertIn('manifest.json', names)
        self.assertIn('prompts/system.md', names)
        self.assertIn('assets/icon.png', names)
        self.assertIn('assets/cover.png', names)
        self.assertEqual(hashlib.sha256(body).hexdigest(), data['sha256'])

    def test_publish_missing_system_prompt(self):
        resp = self._post({
            'version': '1.0.0',
            'system_prompt': '',
            'icon_asset_key': self.icon_key,
            'cover_asset_key': self.cover_key,
        })
        self.assertEqual(resp.status_code, 400)

    def test_publish_missing_icon(self):
        resp = self._post({
            'version': '1.0.0',
            'system_prompt': 'x',
            'icon_asset_key': '',
            'cover_asset_key': self.cover_key,
        })
        self.assertEqual(resp.status_code, 400)

    def test_publish_duplicate_version(self):
        ExpertVersion.objects.create(
            expert=self.expert, version='1.0.0', artifact_url='x',
            artifact_sha256='a' * 64, artifact_size=1,
        )
        resp = self._post({
            'version': '1.0.0',
            'system_prompt': 'x',
            'icon_asset_key': self.icon_key,
            'cover_asset_key': self.cover_key,
        })
        self.assertEqual(resp.status_code, 400)
        self.assertIn('已存在', json.loads(resp.content)['message'])
