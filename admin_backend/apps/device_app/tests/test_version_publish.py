"""
设备版本发布状态切换功能单元测试

测试范围：
  - version_toggle_publish_view 的切换功能
  - 事务回滚（数据一致性）
  - 权限验证
  - 输入验证
  - latest_published_version_view 接口
"""

import json

from django.test import TestCase, RequestFactory
from django.test.utils import setup_test_environment

from apps.auth_app.backends import AdminUser
from apps.device_app.models import DeviceVersion
from apps.device_app.views import (
    latest_published_version_view,
    version_toggle_publish_view,
)

# ============================================================
# 工具：模拟管理员认证的请求
# ============================================================


def _make_admin_request(method, path, data=None, content_type='application/json'):
    """构造一个带有管理员认证信息的请求"""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
    return request


def _make_public_request(method, path, data=None, content_type='application/json'):
    """构造一个无认证的公开请求"""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    return request


# ============================================================
# 测试用例
# ============================================================


class VersionTogglePublishTest(TestCase):
    """版本发布状态切换功能测试"""

    def setUp(self):
        """每个测试用例执行前创建测试数据"""
        self.version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/firmware/v1.0.0.bin',
            release_notes='初始版本',
            is_active=True,
            is_published=False,  # 默认未发布
        )
        self.version_id = self.version.id

    # ── 基本切换功能 ─────────────────────────────────────

    def test_publish_version(self):
        """测试将版本从"未发布"切换为"已发布" """
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], '版本已发布')

        # 验证数据库已更新
        self.version.refresh_from_db()
        self.assertTrue(self.version.is_published)

    def test_unpublish_version(self):
        """测试将版本从"已发布"切换回"未发布" """
        # 先设置为已发布
        self.version.is_published = True
        self.version.save()

        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': False,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], '版本已取消发布')

        # 验证数据库已更新
        self.version.refresh_from_db()
        self.assertFalse(self.version.is_published)

    def test_toggle_multiple_times(self):
        """测试多次切换状态，验证状态一致性 """
        states = [True, False, True, False]
        for expected in states:
            request = _make_admin_request(
                'put',
                f'/api/device-versions/{self.version_id}/toggle-publish/',
                {'is_published': expected},
            )
            response = version_toggle_publish_view(request, self.version_id)
            self.assertEqual(response.status_code, 200)
            self.version.refresh_from_db()
            self.assertEqual(self.version.is_published, expected)

    # ── 输入验证 ─────────────────────────────────────────

    def test_toggle_without_admin(self):
        """测试非管理员请求应返回权限错误 """
        request = _make_public_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        # 注意：require_admin 装饰器会返回 403
        self.assertIn(response.status_code, [302, 403])

    def test_toggle_nonexistent_version(self):
        """测试切换不存在的版本应返回 404 """
        request = _make_admin_request('put', '/api/device-versions/99999/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, 99999)
        self.assertEqual(response.status_code, 404)
        data = json.loads(response.content)
        self.assertEqual(data['message'], '版本不存在')

    def test_toggle_without_body(self):
        """测试不带请求体应返回 400 """
        factory = RequestFactory()
        request = factory.put(f'/api/device-versions/{self.version_id}/toggle-publish/', content_type='application/json')
        request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
        response = version_toggle_publish_view(request, self.version_id)
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content)
        self.assertIn('格式错误', data['message'])

    def test_toggle_with_invalid_type(self):
        """测试 is_published 不为布尔值应返回 400 """
        for invalid_value in ['true', 1, 'yes', None, '']:
            body = json.dumps({'is_published': invalid_value}) if invalid_value is not None else '{}'
            factory = RequestFactory()
            request = factory.put(
                f'/api/device-versions/{self.version_id}/toggle-publish/',
                body,
                content_type='application/json',
            )
            request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)

            # 对于 None（空字典）的情况
            if invalid_value is None:
                request = factory.put(
                    f'/api/device-versions/{self.version_id}/toggle-publish/',
                    json.dumps({}),
                    content_type='application/json',
                )
                request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)

            response = version_toggle_publish_view(request, self.version_id)
            self.assertEqual(response.status_code, 400)
            data = json.loads(response.content)
            self.assertIn('布尔值', data['message'])

    # ── 数据一致性 ───────────────────────────────────────

    def test_publish_does_not_affect_other_fields(self):
        """测试发布状态切换不影响其他字段值 """
        original_version = self.version.version
        original_url = self.version.release_url
        original_notes = self.version.release_notes
        original_active = self.version.is_active

        # 切换发布状态
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        version_toggle_publish_view(request, self.version_id)
        self.version.refresh_from_db()

        # 验证其他字段不变
        self.assertEqual(self.version.version, original_version)
        self.assertEqual(self.version.release_url, original_url)
        self.assertEqual(self.version.release_notes, original_notes)
        self.assertEqual(self.version.is_active, original_active)

    def test_response_contains_serialized_data(self):
        """测试响应中包含序列化后的版本数据 """
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertIn('data', data)
        self.assertEqual(data['data']['id'], self.version_id)
        self.assertEqual(data['data']['version'], '1.0.0')
        self.assertTrue(data['data']['is_published'])


class LatestPublishedVersionTest(TestCase):
    """最新已发布版本查询接口测试"""

    def setUp(self):
        """创建测试数据"""
        # 创建多个版本，部分已发布
        self.v1 = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
            is_published=False,  # 未发布
        )
        self.v2 = DeviceVersion.objects.create(
            version='1.1.0',
            release_url='https://example.com/fw/v1.1.0.bin',
            is_published=True,  # 已发布
        )
        self.v3 = DeviceVersion.objects.create(
            version='2.0.0',
            release_url='https://example.com/fw/v2.0.0.bin',
            is_published=True,  # 已发布（最新的）
        )

    def test_get_latest_published(self):
        """测试获取最新的已发布版本 """
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['data']['version'], '2.0.0')  # 最新的已发布版本
        self.assertTrue(data['data']['is_published'])

    def test_no_published_version(self):
        """测试没有已发布版本时返回 None """
        # 将所有版本设为未发布
        DeviceVersion.objects.all().update(is_published=False)

        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertIsNone(data['data'])
        self.assertEqual(data['message'], '暂无已发布版本')

    def test_public_access_no_auth_required(self):
        """测试该接口无需认证即可访问 """
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        self.assertEqual(response.status_code, 200)

    def test_only_published_versions_returned(self):
        """测试未发布版本不会出现在结果中 """
        DeviceVersion.objects.all().delete()
        # 只创建一个未发布版本
        DeviceVersion.objects.create(
            version='3.0.0',
            release_url='https://example.com/fw/v3.0.0.bin',
            is_published=False,
        )

        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertIsNone(data['data'])


class DeviceVersionModelTest(TestCase):
    """DeviceVersion 模型测试"""

    def test_default_is_published_is_false(self):
        """测试新建版本默认 is_published 为 False """
        version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        self.assertFalse(version.is_published)

    def test_string_representation(self):
        """测试 __str__ 方法 """
        version = DeviceVersion(version='1.0.0')
        self.assertEqual(str(version), 'v1.0.0')

    def test_unique_version_constraint(self):
        """测试版本号唯一约束 """
        DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        with self.assertRaises(Exception):
            DeviceVersion.objects.create(
                version='1.0.0',  # 重复版本号
                release_url='https://example.com/fw/v1.0.0-duplicate.bin',
            )
