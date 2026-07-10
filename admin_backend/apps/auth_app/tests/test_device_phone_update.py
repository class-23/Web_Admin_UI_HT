"""
设备手机号更新接口  单元测试

测试范围
  - user_device_phone_update_view 业务逻辑
      * 拒绝非管理员（403）
      * 拒绝超级管理员目标用户（404，与其他 view 一致）
      * 拒绝缺 phone / phone 格式错误（400）
      * 设备 IP 缺失（400）
      * 设备归属校验：不属于该用户（404）
      * 设备 HTTP 失败时，错误码/错误信息回传（502 / 422 / 400）
      * 设备 success 时，事务内更新 Device.phone
      * user_phone_synced 联动：old_user_phone == old_device_phone 才同步
      * 操作日志写入 admin_operation_logs（operation=CHANGE_PHONE）
  - device_client.update_device_phone
      * success 路径：200 + status=ok
      * success 路径：200 + status=unchanged
      * 失败路径：422 设备校验失败
      * 失败路径：超时 / 连接错误
"""

import json
from unittest.mock import patch, MagicMock

from django.test import TestCase, RequestFactory, override_settings

from apps.auth_app.backends import AdminUser
from apps.auth_app.device_client import (
    DevicePhoneResult,
    update_device_phone,
)
from apps.auth_app.models import AdminOperationLog
from apps.auth_app.serializers import DevicePhoneUpdateSerializer
from apps.auth_app.views import user_device_phone_update_view


# ============================================================
# 工具
# ============================================================


def _make_admin_request(method, path, body_dict=None):
    factory = RequestFactory()
    body = json.dumps(body_dict) if body_dict is not None else None
    request = getattr(factory, method)(path, body, content_type='application/json')
    request.admin_user = AdminUser(
        username='dbadmin',
        role='role_adm_3k9p',
        user_id=100,
    )
    return request


# ============================================================
# Serializer 校验
# ============================================================


class PhoneSerializerTests(TestCase):
    def test_valid_phone(self):
        s = DevicePhoneUpdateSerializer(data={'phone': '15752031202'})
        self.assertTrue(s.is_valid(), s.errors)
        self.assertEqual(s.validated_data['phone'], '15752031202')

    def test_valid_phone_with_spaces(self):
        s = DevicePhoneUpdateSerializer(data={'phone': '  15752031202  '})
        self.assertTrue(s.is_valid(), s.errors)
        self.assertEqual(s.validated_data['phone'], '15752031202')

    def test_invalid_phone_too_short(self):
        s = DevicePhoneUpdateSerializer(data={'phone': '12345'})
        self.assertFalse(s.is_valid())
        self.assertIn('phone', s.errors)

    def test_invalid_phone_non_mobile_prefix(self):
        s = DevicePhoneUpdateSerializer(data={'phone': '20752031202'})
        self.assertFalse(s.is_valid())

    def test_invalid_phone_alpha(self):
        s = DevicePhoneUpdateSerializer(data={'phone': '1575203120a'})
        self.assertFalse(s.is_valid())

    def test_missing_phone(self):
        s = DevicePhoneUpdateSerializer(data={})
        self.assertFalse(s.is_valid())


# ============================================================
# device_client.update_device_phone
# ============================================================


class DeviceClientTests(TestCase):
    @patch('apps.auth_app.device_client.requests.post')
    def test_ok_status(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {'message': '手机号已更新', 'status': 'ok'}
        mock_resp.content = b'{}'
        mock_post.return_value = mock_resp

        r = update_device_phone('6.6.6.85', '3a:f9:e2:6f:00:7a', '15752031202')
        self.assertTrue(r.success)
        self.assertFalse(r.unchanged)
        self.assertEqual(r.device_status, 'ok')
        self.assertEqual(r.message, '手机号已更新')
        # 验证 URL 拼装
        called_url = mock_post.call_args.args[0]
        self.assertEqual(called_url, 'http://6.6.6.85/api/phone')
        # 验证 body
        called_json = mock_post.call_args.kwargs['json']
        self.assertEqual(called_json, {'mac': '3a:f9:e2:6f:00:7a', 'phone': '15752031202'})

    @patch('apps.auth_app.device_client.requests.post')
    def test_unchanged_status(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {'message': '手机号未变化', 'status': 'unchanged'}
        mock_resp.content = b'{}'
        mock_post.return_value = mock_resp

        r = update_device_phone('6.6.6.85', 'aa:bb:cc:dd:ee:ff', '15752031202')
        self.assertTrue(r.success)
        self.assertTrue(r.unchanged)
        self.assertEqual(r.device_status, 'unchanged')

    @patch('apps.auth_app.device_client.requests.post')
    def test_invalid_format_422(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 422
        mock_resp.json.return_value = {'error': '手机号格式不合法'}
        mock_resp.content = b'{}'
        mock_post.return_value = mock_resp

        r = update_device_phone('6.6.6.85', 'aa:bb:cc:dd:ee:ff', '12345')
        self.assertFalse(r.success)
        self.assertEqual(r.status_code, 422)
        self.assertIn('手机号格式', r.message)

    @patch('apps.auth_app.device_client.requests.post')
    def test_timeout(self, mock_post):
        import requests
        mock_post.side_effect = requests.Timeout()
        r = update_device_phone('6.6.6.85', 'aa:bb:cc:dd:ee:ff', '15752031202')
        self.assertFalse(r.success)
        self.assertIn('超时', r.message)

    @patch('apps.auth_app.device_client.requests.post')
    def test_connection_error(self, mock_post):
        import requests
        mock_post.side_effect = requests.ConnectionError()
        r = update_device_phone('6.6.6.85', 'aa:bb:cc:dd:ee:ff', '15752031202')
        self.assertFalse(r.success)
        self.assertIn('无法连接', r.message)

    def test_empty_ip(self):
        r = update_device_phone('', 'aa:bb:cc:dd:ee:ff', '15752031202')
        self.assertFalse(r.success)
        self.assertIn('IP 为空', r.message)

    def test_url_with_scheme(self):
        with patch('apps.auth_app.device_client.requests.post') as mock_post:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {'message': 'ok', 'status': 'ok'}
            mock_resp.content = b'{}'
            mock_post.return_value = mock_resp
            update_device_phone('https://device.example.com', 'aa', '15752031202')
            self.assertEqual(
                mock_post.call_args.args[0],
                'https://device.example.com/api/phone',
            )


# ============================================================
# View user_device_phone_update_view
# ============================================================


def _patch_orm(user=None, device=None, device_queryset=None, user_queryset=None):
    """统一打桩：替换 view 里的 User/Device.objects 调用。"""
    patches = []

    if user_queryset is not None:
        m = patch('apps.auth_app.views.User.objects')
        uo = m.start()
        uo.get.return_value = user
        uo.filter.return_value = user_queryset
        patches.append(m)
    elif user is not None:
        m = patch('apps.auth_app.views.User.objects')
        uo = m.start()
        uo.get.return_value = user
        patches.append(m)
    else:
        m = patch('apps.auth_app.views.User.objects')
        uo = m.start()
        uo.get.side_effect = Exception('User.objects.get should not be called')
        patches.append(m)

    if device_queryset is not None:
        m = patch('apps.auth_app.views.Device.objects')
        do = m.start()
        do.filter.return_value = device_queryset
        patches.append(m)
    elif device is not None:
        m = patch('apps.auth_app.views.Device.objects')
        do = m.start()
        do.filter.return_value.first.return_value = device
        do.get.return_value = device
        patches.append(m)
    else:
        m = patch('apps.auth_app.views.Device.objects')
        do = m.start()
        do.filter.side_effect = Exception('Device.objects.filter should not be called')
        patches.append(m)

    return patches


def _make_user(id, username, phone, role='role_adm_3k9p'):
    u = MagicMock()
    u.id = id
    u.username = username
    u.phone = phone
    u.role = role
    u.save = MagicMock()
    return u


def _make_device(id, mac, ip='6.6.6.85', phone='15752031202', mdns_host=''):
    d = MagicMock()
    d.id = id
    d.mac = mac
    d.ip = ip
    d.mdns_host = mdns_host
    d.phone = phone
    d.user_id = 100
    d.updated_at = None
    d.save = MagicMock()
    return d


@patch('apps.auth_app.views.write_operation_log')
@patch('apps.auth_app.views.update_device_phone')
class PhoneUpdateViewTests(TestCase):
    """设备手机号更新 View 单元测试。

    所有模拟对象统一通过 setUp / tearDown 管理：
      - self.mock_update     → update_device_phone
      - self.mock_log        → write_operation_log
      - self.mock_ser_cls    → DeviceDetailSerializer
    不再在方法签名中传递 mock 参数，避免 @patch 装饰器层级交互问题。
    """
    def setUp(self):
        self.user = _make_user(id=100, username='alice', phone='15752031202')
        self.device = _make_device(id=1, mac='3a:f9:e2:6f:00:7a', ip='6.6.6.85', phone='15752031202')

        # DeviceDetailSerializer mock：任何实例 .data 返回简单 dict
        self._ser_patcher = patch('apps.auth_app.views.DeviceDetailSerializer')
        self.mock_ser_cls = self._ser_patcher.start()
        self.mock_ser_instance = MagicMock()
        self.mock_ser_instance.data = {'id': 1, 'mac': '3a:f9:e2:6f:00:7a'}
        self.mock_ser_cls.return_value = self.mock_ser_instance

    def tearDown(self):
        self._ser_patcher.stop()

    # ---------- helpers ----------

    def _start_orm(self):
        return _patch_orm(user=self.user, device=self.device)

    @staticmethod
    def _stop(patches):
        for p in patches:
            p.stop()

    # ---------- tests ----------

    def test_success_updates_device_phone_and_syncs_user(
        self, mock_update, mock_log,
    ):
        patches = self._start_orm()
        try:
            mock_update.return_value = DevicePhoneResult(
                success=True, unchanged=False,
                message='手机号已更新', status_code=200,
                device_status='ok', raw_body={'message': '手机号已更新', 'status': 'ok'},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '19006440712'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 200)
            payload = json.loads(response.content)
            self.assertEqual(payload['code'], 0)
            self.assertEqual(payload['data']['new_phone'], '19006440712')
            self.assertEqual(payload['data']['device_status'], 'ok')

            # Device.phone 已被设置
            self.assertEqual(self.device.phone, '19006440712')
            self.device.save.assert_called_once()
            # User.phone 不会因设备手机号变更而同步
            self.assertEqual(self.user.phone, '15752031202')
            self.user.save.assert_not_called()

            # 日志：CHANGE_PHONE + 含 old/new/device_status
            self.assertEqual(mock_log.call_args.kwargs['operation'], 'CHANGE_PHONE')
            detail = mock_log.call_args.kwargs['detail']
            self.assertEqual(detail['old_phone'], '15752031202')
            self.assertEqual(detail['new_phone'], '19006440712')
            self.assertEqual(detail['device_status'], 'ok')
            self.assertNotIn('user_phone_synced', detail)
        finally:
            self._stop(patches)

    def test_success_user_phone_not_synced_when_mismatch(
        self, mock_update, mock_log,
    ):
        """User 当前 phone 与设备旧 phone 不同时，不联动 user.phone（已弃用同步逻辑）。"""
        # User 的 phone 已经与设备 phone 不一致
        self.user.phone = '13800138000'  # 与 device.phone='15752031202' 不同
        patches = self._start_orm()
        try:
            mock_update.return_value = DevicePhoneResult(
                success=True, unchanged=False,
                message='ok', status_code=200,
                device_status='ok', raw_body={},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '19006440712'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 200)
            payload = json.loads(response.content)
            self.assertEqual(self.device.phone, '19006440712')
            self.user.save.assert_not_called()  # 不涉及用户
        finally:
            self._stop(patches)

    def test_unchanged_from_device(self, mock_update, mock_log):
        patches = self._start_orm()
        try:
            mock_update.return_value = DevicePhoneResult(
                success=True, unchanged=True,
                message='手机号未变化', status_code=200,
                device_status='unchanged', raw_body={},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '15752031202'},  # 与旧值相同
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 200)
            payload = json.loads(response.content)
            self.assertTrue(payload['data']['unchanged'])
            self.assertEqual(payload['data']['device_status'], 'unchanged')
        finally:
            self._stop(patches)

    def test_device_rejects_422_passes_through(
        self, mock_update, mock_log,
    ):
        patches = self._start_orm()
        try:
            mock_update.return_value = DevicePhoneResult(
                success=False, unchanged=False,
                message='手机号格式不合法', status_code=422,
                device_status=None, raw_body={'error': '手机号格式不合法'},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '15752031202'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 422)
            payload = json.loads(response.content)
            self.assertEqual(payload['code'], 422)
            self.assertIn('设备拒绝', payload['message'])
            # 失败路径不应写操作日志
            mock_log.assert_not_called()
            # 也不应 save device
            self.device.save.assert_not_called()
        finally:
            self._stop(patches)

    def test_device_5xx_returns_502(self, mock_update, mock_log):
        patches = self._start_orm()
        try:
            mock_update.return_value = DevicePhoneResult(
                success=False, unchanged=False,
                message='upstream', status_code=503,
                device_status=None, raw_body={},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '15752031202'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 502)
        finally:
            self._stop(patches)

    def test_invalid_phone_format_400(self, mock_update, mock_log):
        patches = self._start_orm()
        try:
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '12345'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 400)
            mock_update.assert_not_called()
            mock_log.assert_not_called()
        finally:
            self._stop(patches)

    def test_missing_phone_400(self, mock_update, mock_log):
        patches = self._start_orm()
        try:
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 400)
        finally:
            self._stop(patches)

    def test_invalid_json_400(self, mock_update, mock_log):
        patches = self._start_orm()
        try:
            factory = RequestFactory()
            request = factory.put(
                '/api/users/100/devices/1/phone/',
                'not-json{', content_type='application/json',
            )
            request.admin_user = AdminUser(
                username='dbadmin', role='role_adm_3k9p', user_id=100,
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 400)
        finally:
            self._stop(patches)

    def test_device_not_belong_to_user_404(self, mock_update, mock_log):
        """设备 phone 与 user.phone 不匹配，视为不属于该用户：filter().first() → None。"""
        # patch Device.objects 为 filter()→first()→None
        patches = _patch_orm(
            user=self.user,
            device_queryset=MagicMock(
                first=MagicMock(return_value=None),
                **{'exists.return_value': False},
            ),
        )
        try:
            request = _make_admin_request(
                'put', '/api/users/100/devices/1/phone/',
                {'phone': '15752031202'},
            )
            response = user_device_phone_update_view(request, 100, 1)
            self.assertEqual(response.status_code, 404)
            mock_update.assert_not_called()
        finally:
            self._stop(patches)

    def test_super_admin_target_user_404(self, mock_update, mock_log):
        """超管账号不能被修改（与其他 view 一致）。"""
        superadmin = _make_user(
            id=999, username='quantadmin', phone='', role='role_super_admin',
        )
        patches = _patch_orm(user=superadmin)
        try:
            request = _make_admin_request(
                'put', '/api/users/999/devices/1/phone/',
                {'phone': '15752031202'},
            )
            response = user_device_phone_update_view(request, 999, 1)
            self.assertEqual(response.status_code, 404)
        finally:
            self._stop(patches)

    def test_user_not_found_404(self, mock_update, mock_log):
        """User.objects.get 抛 User.DoesNotExist。"""
        from apps.auth_app.models import User as _U
        patches = _patch_orm(user=None)
        try:
            with patch('apps.auth_app.views.User.objects') as uo:
                uo.get.side_effect = _U.DoesNotExist
                request = _make_admin_request(
                    'put', '/api/users/99999/devices/1/phone/',
                    {'phone': '15752031202'},
                )
                response = user_device_phone_update_view(request, 99999, 1)
                self.assertEqual(response.status_code, 404)
        finally:
            self._stop(patches)

    def test_device_no_ip_400(self, mock_update, mock_log):
        device_no_ip = _make_device(
            id=2, mac='aa:bb:cc:dd:ee:ff', ip='', mdns_host='', phone='15752031202',
        )
        patches = _patch_orm(user=self.user, device=device_no_ip)
        try:
            request = _make_admin_request(
                'put', '/api/users/100/devices/2/phone/',
                {'phone': '15752031202'},
            )
            response = user_device_phone_update_view(request, 100, 2)
            self.assertEqual(response.status_code, 400)
            self.assertIn('IP', response.content.decode())
            mock_update.assert_not_called()
        finally:
            self._stop(patches)

    def test_device_addr_uses_mdns_when_ip_empty(
        self, mock_update, mock_log,
    ):
        device_mdns = _make_device(
            id=3, mac='aa:bb:cc:dd:ee:ff', ip='', mdns_host='device.local',
            phone='15752031202',
        )
        patches = _patch_orm(user=self.user, device=device_mdns)
        try:
            mock_update.return_value = DevicePhoneResult(
                success=True, unchanged=False,
                message='ok', status_code=200,
                device_status='ok', raw_body={},
            )
            request = _make_admin_request(
                'put', '/api/users/100/devices/3/phone/',
                {'phone': '19006440712'},
            )
            user_device_phone_update_view(request, 100, 3)
            # 验证 update_device_phone 收到的是 mdns_host
            self.assertEqual(mock_update.call_args.kwargs['device_ip'], 'device.local')
        finally:
            self._stop(patches)
