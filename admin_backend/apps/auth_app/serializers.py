# apps/auth_app/serializers.py
from rest_framework import serializers
from apps.auth_app.models import Device, User


_STATUS_LABELS = {
    'online': '在线',
    'offline': '离线',
    'registered': '已注册',
    'unknown': '未知',
}


class DeviceBriefSerializer(serializers.ModelSerializer):
    """Device brief info (for inline display in user list)."""
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'mac', 'hostname', 'model',
            'firmware_version', 'ip', 'status', 'status_label',
            'first_seen_at', 'last_seen_at',
        ]

    def get_status_label(self, obj) -> str:
        return _STATUS_LABELS.get(obj.status, obj.status)


class DeviceDetailSerializer(serializers.ModelSerializer):
    """Device full info (used for user detail page)."""
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'mac', 'hostname', 'model',
            'firmware_version', 'ip', 'ssid',
            'internet_available', 'status', 'status_label',
            'heartbeat_interval_sec', 'ttyd_enabled', 'ttyd_port',
            'mdns_host', 'http_port', 'access_scope',
            'is_quant', 'paired_at',
            'first_seen_at', 'last_seen_at', 'created_at',
        ]

    def get_status_label(self, obj) -> str:
        return _STATUS_LABELS.get(obj.status, obj.status)


class UserListSerializer(serializers.ModelSerializer):
    """User list serializer (includes device brief info).

    Device ownership is matched via devices.phone == users.phone (enforced at
    the app layer), not devices.user_id -- the latter is corrupt in legacy data.
    """
    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role',
            'created_at',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Prefer the view-layer batch-fetched device list to avoid N+1.
        devices = self._get_real_devices(instance)
        data['device_count'] = len(devices)
        data['devices'] = DeviceBriefSerializer(devices, many=True).data
        return data

    @staticmethod
    def _get_real_devices(instance):
        """Return the list of devices actually owned by this user.

        The view layer may pre-batch this and stash the result on
        `_prefetched_real_devices` so we avoid hitting the DB per user.
        """
        cached = getattr(instance, '_prefetched_real_devices', None)
        if cached is not None:
            return cached
        return instance.real_devices


class UserDetailSerializer(serializers.ModelSerializer):
    """User detail serializer (includes full device info).

    Device ownership is matched via devices.phone == users.phone (enforced at
    the app layer).
    """
    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role',
            'created_at', 'updated_at',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        devices = self._get_real_devices(instance)
        data['device_count'] = len(devices)
        data['devices'] = DeviceDetailSerializer(devices, many=True).data
        return data

    @staticmethod
    def _get_real_devices(instance):
        cached = getattr(instance, '_prefetched_real_devices', None)
        if cached is not None:
            return cached
        return instance.real_devices


class UserRoleUpdateSerializer(serializers.Serializer):
    """Role change request validator."""
    role = serializers.ChoiceField(
        choices=[
            ('role_usr_8f7d', 'Regular User'),
            ('role_adm_3k9p', 'Admin'),
        ],
        help_text='Target role value.',
    )


def _validate_mac(value: str) -> str:
    """Validate MAC address format (XX:XX:XX:XX:XX:XX or XX-XX-...); return lowercase colon format."""
    if not value:
        return value
    cleaned = value.strip().replace('-', ':').lower()
    parts = cleaned.split(':')
    if len(parts) != 6 or not all(len(p) == 2 and all(c in '0123456789abcdef' for c in p) for p in parts):
        from rest_framework import serializers as _s
        raise _s.ValidationError(
            'Invalid MAC address format; expected 6 groups of 2 hex digits (XX:XX:XX:XX:XX:XX).'
        )
    return cleaned


class DeviceCreateSerializer(serializers.Serializer):
    """Device create request validator (admin adds device for a user)."""
    device_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    mac = serializers.CharField(max_length=17, validators=[_validate_mac])
    hostname = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    model = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    firmware_version = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    ip = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    ssid = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    status = serializers.ChoiceField(
        choices=[
            ('registered', '已注册'),
            ('online', '在线'),
            ('offline', '离线'),
            ('unknown', '未知'),
        ],
        required=False,
        default='registered',
    )
    is_quant = serializers.BooleanField(required=False, default=False)
    ttyd_enabled = serializers.BooleanField(required=False, default=False)
    ttyd_port = serializers.IntegerField(required=False, default=7681, min_value=1, max_value=65535)
    http_port = serializers.IntegerField(required=False, default=80, min_value=1, max_value=65535)
    heartbeat_interval_sec = serializers.IntegerField(required=False, default=60, min_value=1, max_value=86400)


class DeviceUpdateSerializer(serializers.Serializer):
    """Device update request validator (partial fields allowed)."""
    device_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    mac = serializers.CharField(max_length=17, required=False, validators=[_validate_mac])
    hostname = serializers.CharField(max_length=128, required=False, allow_blank=True)
    model = serializers.CharField(max_length=128, required=False, allow_blank=True)
    firmware_version = serializers.CharField(max_length=64, required=False, allow_blank=True)
    ip = serializers.CharField(max_length=64, required=False, allow_blank=True)
    ssid = serializers.CharField(max_length=128, required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[
            ('registered', '已注册'),
            ('online', '在线'),
            ('offline', '离线'),
            ('unknown', '未知'),
        ],
        required=False,
    )
    is_quant = serializers.BooleanField(required=False)
    ttyd_enabled = serializers.BooleanField(required=False)
    ttyd_port = serializers.IntegerField(required=False, min_value=1, max_value=65535)
    http_port = serializers.IntegerField(required=False, min_value=1, max_value=65535)
    heartbeat_interval_sec = serializers.IntegerField(required=False, min_value=1, max_value=86400)


import re as _re

# 兼容中国大陆 11 位手机号（与设备端 /api/phone 校验保持一致）
_PHONE_RE = _re.compile(r'^1[3-9]\d{9}$')


def _validate_phone(value: str) -> str:
    """校验手机号格式，返回去空格后的字符串。"""
    if value is None:
        from rest_framework import serializers as _s
        raise _s.ValidationError('手机号不能为空')
    v = str(value).strip()
    if not _PHONE_RE.match(v):
        from rest_framework import serializers as _s
        raise _s.ValidationError('手机号格式不合法（需为 11 位、以 1[3-9] 开头的数字）')
    return v


class DevicePhoneUpdateSerializer(serializers.Serializer):
    """设备手机号更新请求校验。

    字段:
        phone: 新的手机号（11 位、1[3-9] 开头）
    """
    phone = serializers.CharField(
        max_length=20,
        validators=[_validate_phone],
    )
