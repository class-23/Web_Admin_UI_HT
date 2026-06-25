"""
璁惧鐗堟湰鍙戝竷鐘舵€佸垏鎹㈠姛鑳藉崟鍏冩祴璇?
娴嬭瘯鑼冨洿锛?  - version_toggle_publish_view 鐨勫垏鎹㈠姛鑳?  - 浜嬪姟鍥炴粴锛堟暟鎹竴鑷存€э級
  - 鏉冮檺楠岃瘉
  - 杈撳叆楠岃瘉
  - latest_published_version_view 鎺ュ彛
"""

import json

from django.test import TestCase, RequestFactory

from apps.auth_app.backends import AdminUser
from apps.device_app.models import DeviceVersion
from apps.device_app.views import (
    latest_published_version_view,
    version_toggle_publish_view,
)

# ============================================================
# 宸ュ叿锛氭ā鎷熺鐞嗗憳璁よ瘉鐨勮姹?# ============================================================


def _make_admin_request(method, path, data=None, content_type='application/json'):
    """鏋勯€犱竴涓甫鏈夌鐞嗗憳璁よ瘉淇℃伅鐨勮姹?""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
    return request


def _make_public_request(method, path, data=None, content_type='application/json'):
    """鏋勯€犱竴涓棤璁よ瘉鐨勫叕寮€璇锋眰"""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method)(path, body, content_type=content_type)
    return request


# ============================================================
# 娴嬭瘯鐢ㄤ緥
# ============================================================


class VersionTogglePublishTest(TestCase):
    """鐗堟湰鍙戝竷鐘舵€佸垏鎹㈠姛鑳芥祴璇?""

    def setUp(self):
        """姣忎釜娴嬭瘯鐢ㄤ緥鎵ц鍓嶅垱寤烘祴璇曟暟鎹?""
        self.version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/firmware/v1.0.0.bin',
            release_notes='鍒濆鐗堟湰',
            is_active=True,
            is_published=False,  # 榛樿鏈彂甯?        )
        self.version_id = self.version.id

    # 鈹€鈹€ 鍩烘湰鍒囨崲鍔熻兘 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

    def test_publish_version(self):
        """娴嬭瘯灏嗙増鏈粠"鏈彂甯?鍒囨崲涓?宸插彂甯? """
        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], '鐗堟湰宸插彂甯?)

        # 楠岃瘉鏁版嵁搴撳凡鏇存柊
        self.version.refresh_from_db()
        self.assertTrue(self.version.is_published)

    def test_unpublish_version(self):
        """娴嬭瘯灏嗙増鏈粠"宸插彂甯?鍒囨崲鍥?鏈彂甯? """
        # 鍏堣缃负宸插彂甯?        self.version.is_published = True
        self.version.save()

        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': False,
        })
        response = version_toggle_publish_view(request, self.version_id)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['message'], '鐗堟湰宸插彇娑堝彂甯?)

        # 楠岃瘉鏁版嵁搴撳凡鏇存柊
        self.version.refresh_from_db()
        self.assertFalse(self.version.is_published)

    def test_toggle_multiple_times(self):
        """娴嬭瘯澶氭鍒囨崲鐘舵€侊紝楠岃瘉鐘舵€佷竴鑷存€?"""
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

    # 鈹€鈹€ 杈撳叆楠岃瘉 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

    def test_toggle_without_admin(self):
        """娴嬭瘯闈炵鐞嗗憳璇锋眰搴旇繑鍥炴潈闄愰敊璇?"""
        request = _make_public_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, self.version_id)
        # 娉ㄦ剰锛歳equire_admin 瑁呴グ鍣ㄤ細杩斿洖 403
        self.assertIn(response.status_code, [302, 403])

    def test_toggle_nonexistent_version(self):
        """娴嬭瘯鍒囨崲涓嶅瓨鍦ㄧ殑鐗堟湰搴旇繑鍥?404 """
        request = _make_admin_request('put', '/api/device-versions/99999/toggle-publish/', {
            'is_published': True,
        })
        response = version_toggle_publish_view(request, 99999)
        self.assertEqual(response.status_code, 404)
        data = json.loads(response.content)
        self.assertEqual(data['message'], '鐗堟湰涓嶅瓨鍦?)

    def test_toggle_without_body(self):
        """娴嬭瘯涓嶅甫璇锋眰浣撳簲杩斿洖 400 """
        factory = RequestFactory()
        request = factory.put(f'/api/device-versions/{self.version_id}/toggle-publish/', content_type='application/json')
        request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)
        response = version_toggle_publish_view(request, self.version_id)
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content)
        self.assertIn('鏍煎紡閿欒', data['message'])

    def test_toggle_with_invalid_type(self):
        """娴嬭瘯 is_published 涓嶄负甯冨皵鍊煎簲杩斿洖 400 """
        for invalid_value in ['true', 1, 'yes', None, '']:
            body = json.dumps({'is_published': invalid_value}) if invalid_value is not None else '{}'
            factory = RequestFactory()
            request = factory.put(
                f'/api/device-versions/{self.version_id}/toggle-publish/',
                body,
                content_type='application/json',
            )
            request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=1)

            # 瀵逛簬 None锛堢┖瀛楀吀锛夌殑鎯呭喌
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
            self.assertIn('甯冨皵鍊?, data['message'])

    # 鈹€鈹€ 鏁版嵁涓€鑷存€?鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

    def test_publish_does_not_affect_other_fields(self):
        """娴嬭瘯鍙戝竷鐘舵€佸垏鎹笉褰卞搷鍏朵粬瀛楁鍊?"""
        original_version = self.version.version
        original_url = self.version.release_url
        original_notes = self.version.release_notes
        original_active = self.version.is_active

        # 鍒囨崲鍙戝竷鐘舵€?        request = _make_admin_request('put', f'/api/device-versions/{self.version_id}/toggle-publish/', {
            'is_published': True,
        })
        version_toggle_publish_view(request, self.version_id)
        self.version.refresh_from_db()

        # 楠岃瘉鍏朵粬瀛楁涓嶅彉
        self.assertEqual(self.version.version, original_version)
        self.assertEqual(self.version.release_url, original_url)
        self.assertEqual(self.version.release_notes, original_notes)
        self.assertEqual(self.version.is_active, original_active)

    def test_response_contains_serialized_data(self):
        """娴嬭瘯鍝嶅簲涓寘鍚簭鍒楀寲鍚庣殑鐗堟湰鏁版嵁 """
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
    """鏈€鏂板凡鍙戝竷鐗堟湰鏌ヨ鎺ュ彛娴嬭瘯"""

    def setUp(self):
        """鍒涘缓娴嬭瘯鏁版嵁"""
        # 鍒涘缓澶氫釜鐗堟湰锛岄儴鍒嗗凡鍙戝竷
        self.v1 = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
            is_published=False,  # 鏈彂甯?        )
        self.v2 = DeviceVersion.objects.create(
            version='1.1.0',
            release_url='https://example.com/fw/v1.1.0.bin',
            is_published=True,  # 宸插彂甯?        )
        self.v3 = DeviceVersion.objects.create(
            version='2.0.0',
            release_url='https://example.com/fw/v2.0.0.bin',
            is_published=True,  # 宸插彂甯冿紙鏈€鏂扮殑锛?        )

    def test_get_latest_published(self):
        """娴嬭瘯鑾峰彇鏈€鏂扮殑宸插彂甯冪増鏈?"""
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertEqual(data['data']['version'], '2.0.0')  # 鏈€鏂扮殑宸插彂甯冪増鏈?        self.assertTrue(data['data']['is_published'])

    def test_no_published_version(self):
        """娴嬭瘯娌℃湁宸插彂甯冪増鏈椂杩斿洖 None """
        # 灏嗘墍鏈夌増鏈涓烘湭鍙戝竷
        DeviceVersion.objects.all().update(is_published=False)

        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        data = json.loads(response.content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['code'], 0)
        self.assertIsNone(data['data'])
        self.assertEqual(data['message'], '鏆傛棤宸插彂甯冪増鏈?)

    def test_public_access_no_auth_required(self):
        """娴嬭瘯璇ユ帴鍙ｆ棤闇€璁よ瘉鍗冲彲璁块棶 """
        request = _make_public_request('get', '/api/device-versions/latest-published/')
        response = latest_published_version_view(request)
        self.assertEqual(response.status_code, 200)

    def test_only_published_versions_returned(self):
        """娴嬭瘯鏈彂甯冪増鏈笉浼氬嚭鐜板湪缁撴灉涓?"""
        DeviceVersion.objects.all().delete()
        # 鍙垱寤轰竴涓湭鍙戝竷鐗堟湰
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
    """DeviceVersion 妯″瀷娴嬭瘯"""

    def test_default_is_published_is_false(self):
        """娴嬭瘯鏂板缓鐗堟湰榛樿 is_published 涓?False """
        version = DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        self.assertFalse(version.is_published)

    def test_string_representation(self):
        """娴嬭瘯 __str__ 鏂规硶 """
        version = DeviceVersion(version='1.0.0')
        self.assertEqual(str(version), 'v1.0.0')

    def test_unique_version_constraint(self):
        """娴嬭瘯鐗堟湰鍙峰敮涓€绾︽潫 """
        DeviceVersion.objects.create(
            version='1.0.0',
            release_url='https://example.com/fw/v1.0.0.bin',
        )
        with self.assertRaises(Exception):
            DeviceVersion.objects.create(
                version='1.0.0',  # 閲嶅鐗堟湰鍙?                release_url='https://example.com/fw/v1.0.0-duplicate.bin',
            )
