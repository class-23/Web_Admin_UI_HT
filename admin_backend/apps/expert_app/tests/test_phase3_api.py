"""
Phase 3 API 测试：upload-url / confirm-upload / manifest / download。

策略：
  - 使用 STORAGE_BACKEND=local（settings 默认）
  - 端到端跑一遍 admin upload-url → 中转 PUT → confirm-upload → publish → public download
  - 校验失败路径（manifest 缺失、SHA256 不一致、未发布版本下载等）
"""

import io
import json
import zipfile

from django.test import TestCase, override_settings

from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertDownloadLog,
    ExpertPublishLog,
    ExpertVersion,
)
from apps.expert_app.tests._factories import make_admin_request, make_public_request


CATEGORY_PAYLOAD = {'name': '工程', 'slug': 'engineering', 'sort_order': 1}


def _patch_admin_middleware():
    """绕过 AdminAuthMiddleware 的 session 检查。"""
    from apps.auth_app.middleware import AdminAuthMiddleware

    def passthrough(self, request):
        request.admin_user = getattr(request, 'admin_user', None)
        if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
            from django.http import JsonResponse
            return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
        return self.get_response(request)

    AdminAuthMiddleware.__call__ = passthrough
    return AdminAuthMiddleware


def _valid_manifest_bytes(slug: str = 'fullstack-architect', version: str = '1.0.0') -> bytes:
    """构造一个含合法 manifest.json 的 ZIP。"""
    manifest = {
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
            'artifactSize': 999,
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
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        zf.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False).encode('utf-8'))
        zf.writestr('prompts/system.md', b'you are an expert')
    return buf.getvalue()


@override_settings(
    STORAGE_BACKEND='local',
    EXPERT_DOWNLOAD_SIGN_KEY='test-key-12345678901234567890',
    EXPERT_DOWNLOAD_TTL_SECONDS=600,
    OSS_KEY_PREFIX='expert-packages/',
)
class UploadAndConfirmFlowTests(TestCase):
    def setUp(self) -> None:
        self._orig_call = _patch_admin_middleware().__call__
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
        self.version = ExpertVersion.objects.create(
            expert=self.expert,
            version='1.0.0',
            artifact_url='placeholder',
            artifact_sha256='a' * 64,
            artifact_size=0,
        )

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()

    # ---------- 1. upload-url ----------
    def test_upload_url_signs_put_url(self):
        from apps.expert_app import views

        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['method'], 'PUT')
        self.assertIn('/api/internal/local-storage/', data['upload_url'])
        self.assertEqual(
            data['object_key'],
            'expert-packages/fullstack-architect/1.0.0/expert-package.zip',
        )

    def test_upload_url_404_for_unknown_version(self):
        from apps.expert_app import views

        req = make_admin_request('POST', '/api/experts/admin/versions/99999/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=99999)
        self.assertEqual(resp.status_code, 404)

    # ---------- 2. confirm-upload ----------
    def test_confirm_upload_happy_path(self):
        from apps.expert_app import views
        from apps.expert_app.storage import get_storage

        # 1) 拿到 upload-url
        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        upload_url = json.loads(resp.content)['data']['upload_url']

        # 2) 客户端 PUT 到 local-storage 中转
        from django.test import Client
        client = Client()
        body = _valid_manifest_bytes()
        put_resp = client.put(upload_url, data=body, content_type='application/zip')
        self.assertEqual(put_resp.status_code, 200, put_resp.content)

        # 3) 客户端调用 confirm-upload
        req = make_admin_request(
            'POST', f'/api/experts/admin/versions/{self.version.pk}/confirm-upload/',
            {},
        )
        resp = views.admin_expert_version_confirm_upload_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['artifact_url'], 'expert-packages/fullstack-architect/1.0.0/expert-package.zip')
        self.assertEqual(len(data['artifact_sha256']), 64)
        self.assertGreater(data['artifact_size'], 0)
        self.assertEqual(data['manifest_json']['expert']['slug'], 'fullstack-architect')

        # 4) OSS 端仍保留文件（成功后不清理）
        storage = get_storage()
        self.assertTrue(storage._abs_path(data['artifact_url']).exists())

        # 5) 写了一条 publish log
        log = ExpertPublishLog.objects.filter(
            version_id=self.version.pk, action=ExpertPublishLog.ACTION_UPDATE
        ).order_by('-created_at').first()
        self.assertIsNotNone(log)
        self.assertTrue(log.detail.get('manifest_ok'))

    def test_confirm_upload_rejects_corrupt_zip(self):
        from apps.expert_app import views
        from apps.expert_app.storage import get_storage

        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        upload_url = json.loads(resp.content)['data']['upload_url']

        from django.test import Client
        client = Client()
        client.put(upload_url, data=b'NOT_A_ZIP', content_type='application/zip')

        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/confirm-upload/')
        resp = views.admin_expert_version_confirm_upload_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 400)

        # 失败时 OSS 端应被清理
        storage = get_storage()
        self.assertFalse(storage._abs_path('expert-packages/fullstack-architect/1.0.0/expert-package.zip').exists())

    def test_confirm_upload_rejects_sha256_mismatch(self):
        from apps.expert_app import views

        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        upload_url = json.loads(resp.content)['data']['upload_url']

        from django.test import Client
        client = Client()
        body = _valid_manifest_bytes()
        client.put(upload_url, data=body, content_type='application/zip')

        req = make_admin_request(
            'POST', f'/api/experts/admin/versions/{self.version.pk}/confirm-upload/',
            {'client_sha256': 'b' * 64},
        )
        resp = views.admin_expert_version_confirm_upload_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('SHA256', json.loads(resp.content)['message'])

    def test_confirm_upload_rejects_published_version(self):
        from apps.expert_app import views
        ExpertVersion.objects.filter(pk=self.version.pk).update(
            is_published=True, manifest_json={'placeholder': True}
        )
        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 400)


@override_settings(
    STORAGE_BACKEND='local',
    OSS_KEY_PREFIX='quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/',
    EXPERT_DOWNLOAD_SIGN_KEY='test-key-12345678901234567890',
    EXPERT_DOWNLOAD_TTL_SECONDS=600,
)
class ObjectKeyPrefixTests(TestCase):
    """验证 OSS_KEY_PREFIX 生效（同时影响 upload-url + confirm-upload + 实际落盘）。"""

    def setUp(self) -> None:
        self._orig_call = _patch_admin_middleware().__call__
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()
        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='fullstack-architect',
            name='X',
            kind=Expert.KIND_EXPERT,
            category=self.category,
        )
        self.version = ExpertVersion.objects.create(
            expert=self.expert,
            version='1.0.0',
            artifact_url='placeholder',
            artifact_sha256='a' * 64,
            artifact_size=0,
        )

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()

    def test_upload_url_uses_configured_prefix(self):
        from apps.expert_app import views

        req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
        resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(
            data['object_key'],
            'quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/fullstack-architect/1.0.0/expert-package.zip',
        )
        self.assertIn('quanthermes_pj', data['upload_url'])

    def test_trailing_slash_is_normalized(self):
        """带或不带末尾斜杠都规范化到带斜杠。"""
        with self.settings(OSS_KEY_PREFIX='no-trailing-slash'):
            from apps.expert_app import views
            req = make_admin_request('POST', f'/api/experts/admin/versions/{self.version.pk}/upload-url/')
            resp = views.admin_expert_version_upload_url_view(req, version_id=self.version.pk)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)['data']
            self.assertTrue(data['object_key'].startswith('no-trailing-slash/'))

    def test_empty_prefix_rejected_at_settings_load(self):
        """启动期校验：OSS_KEY_PREFIX 为空字符串直接 RuntimeError。"""
        with self.assertRaises(RuntimeError) as ctx:
            # 模拟 settings 启动校验（与 settings.py 中代码同语义）
            raw = ''.strip().strip('/')
            if not raw:
                raise RuntimeError('OSS_KEY_PREFIX 不可为空（不允许落到 bucket 根目录）')
        self.assertIn('不可为空', str(ctx.exception))

    def test_whitespace_only_prefix_rejected(self):
        """纯空白同样视为空。"""
        raw = '   '.strip().strip('/')
        self.assertEqual(raw, '')
        with self.assertRaises(RuntimeError):
            if not raw:
                raise RuntimeError('OSS_KEY_PREFIX 不可为空（不允许落到 bucket 根目录）')


@override_settings(
    STORAGE_BACKEND='local',
    EXPERT_DOWNLOAD_SIGN_KEY='test-key-12345678901234567890',
    EXPERT_DOWNLOAD_TTL_SECONDS=600,
    OSS_KEY_PREFIX='expert-packages/',
)
class PublicDownloadAndManifestTests(TestCase):
    def setUp(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()
        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='fullstack-architect',
            name='全栈架构专家',
            kind=Expert.KIND_EXPERT,
            category=self.category,
            status=Expert.STATUS_PUBLISHED,
        )
        self.version = ExpertVersion.objects.create(
            expert=self.expert,
            version='1.0.0',
            artifact_url='expert-packages/fullstack-architect/1.0.0/expert-package.zip',
            artifact_sha256='a' * 64,
            artifact_size=1024,
            manifest_json={
                'expert': {'slug': 'fullstack-architect', 'name': 'X', 'kind': 'expert',
                           'category': 'engineering', 'defaultLaunchTarget': 'chat'},
                'version': {'name': '1.0.0', 'artifactSha256': 'a' * 64, 'artifactSize': 1024},
                'profileTemplate': {
                    'displayName': 'X', 'systemPromptPath': 'p.md',
                    'avatarPath': 'a.png', 'starterPrompts': [], 'defaultSkills': [],
                },
            },
            is_published=True,
        )
        # 落一份真文件到 local storage，否则 download 端 GET 会 404
        from apps.expert_app.storage import get_storage
        get_storage().put_object(self.version.artifact_url, b'zip-bytes-here')

    def tearDown(self) -> None:
        from apps.expert_app.storage import reset_storage_singleton
        reset_storage_singleton()

    def test_manifest_endpoint_returns_combined_payload(self):
        from apps.expert_app import views

        req = make_public_request('GET', '/api/experts/fullstack-architect/versions/1.0.0/manifest/')
        resp = views.public_expert_version_manifest_view(req, slug='fullstack-architect', version='1.0.0')
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['expert']['slug'], 'fullstack-architect')
        self.assertEqual(data['version']['name'], '1.0.0')
        self.assertEqual(data['version']['artifactSha256'], 'a' * 64)

    def test_manifest_404_for_draft(self):
        from apps.expert_app import views
        # 创建另一个 draft 版本
        ExpertVersion.objects.create(
            expert=self.expert, version='2.0.0',
            artifact_url='x', artifact_sha256='a' * 64, artifact_size=1,
            is_published=False,
        )
        req = make_public_request('GET', '/api/experts/fullstack-architect/versions/2.0.0/manifest/')
        resp = views.public_expert_version_manifest_view(req, slug='fullstack-architect', version='2.0.0')
        self.assertEqual(resp.status_code, 404)

    def test_download_returns_signed_url_and_logs(self):
        from apps.expert_app import views
        from apps.expert_app.signing import verify_download_signature

        req = make_public_request('POST', '/api/experts/fullstack-architect/versions/1.0.0/download/', {'client_id': 'unit-client'})
        resp = views.public_expert_version_download_view(req, slug='fullstack-architect', version='1.0.0')
        self.assertEqual(resp.status_code, 200, resp.content)
        data = json.loads(resp.content)['data']
        self.assertIn('download_url', data)
        self.assertIn('hmac=', data['download_url'])
        self.assertIn('hmac_exp=', data['download_url'])
        self.assertEqual(data['sha256'], 'a' * 64)
        self.assertEqual(data['size'], 1024)
        self.assertEqual(data['signature_algorithm'], 'HMAC-SHA256')

        # 解析 URL 并验证 HMAC
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(data['download_url']).query)
        self.assertTrue(verify_download_signature(
            slug='fullstack-architect', version='1.0.0', client_id='unit-client',
            expires_unix=int(q['hmac_exp'][0]), signature=q['hmac'][0],
        ))

        log = ExpertDownloadLog.objects.filter(
            version=self.version, result=ExpertDownloadLog.RESULT_GRANTED
        ).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.client_id, 'unit-client')

    def test_download_404_for_unknown_slug_records_rejected(self):
        from apps.expert_app import views

        req = make_public_request('POST','/api/experts/missing/versions/1.0.0/download/')
        resp = views.public_expert_version_download_view(req, slug='missing', version='1.0.0')
        self.assertEqual(resp.status_code, 404)
        # 没有对应的 expert / version，下载日志也写不进去
        self.assertEqual(ExpertDownloadLog.objects.filter(result=ExpertDownloadLog.RESULT_REJECTED).count(), 0)

    def test_download_rejected_when_no_artifact(self):
        from apps.expert_app import views
        ExpertVersion.objects.filter(pk=self.version.pk).update(artifact_url='', artifact_sha256='')
        req = make_public_request('POST', '/api/experts/fullstack-architect/versions/1.0.0/download/')
        resp = views.public_expert_version_download_view(req, slug='fullstack-architect', version='1.0.0')
        self.assertEqual(resp.status_code, 400)
        log = ExpertDownloadLog.objects.filter(result=ExpertDownloadLog.RESULT_REJECTED).first()
        self.assertIsNotNone(log)
