# apps/auth_app/serializers.py
from rest_framework import serializers
from apps.auth_app.models import Device, User


class DeviceBriefSerializer(serializers.ModelSerializer):
    """设备简要信息（用于用户列表嵌套展示）"""
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            'id', 'device_name', 'mac', 'hostname', 'model',
            'firmware_version', 'ip', 'status', 'status_label',
            'first_seen_at', 'last_seen_at',
        ]

    def get_status_label(self, obj) -> str:
        mapping = {
            'online': '在线',
            'offline': '离线',
            'registered': '已注册',
            'unknown': '未知',
        }
        return mapping.get(obj.status, obj.status)


class DeviceDetailSerializer(serializers.ModelSerializer):
    """设备完整信息（用于用户详情页）"""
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
        mapping = {
            'online': '在线',
            'offline': '离线',
            'registered': '已注册',
            'unknown': '未知',
        }
        return mapping.get(obj.status, obj.status)


class UserListSerializer(serializers.ModelSerializer):
    """用户列表序列化器（含设备简要信息）

    设备归属依据 devices.phone 与 users.phone 匹配（应用层纠正），
    不依赖 devices.user_id——后者在历史数据中已存在错乱。
    """
    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role',
            'created_at',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # 优先使用视图层预取的设备列表，避免 N+1
        devices = self._get_real_devices(instance)
        data['device_count'] = len(devices)
        data['devices'] = DeviceBriefSerializer(devices, many=True).data
        return data

    @staticmethod
    def _get_real_devices(instance):
        """获取用户真实归属的设备列表。

        视图层可在序列化前批量预取，并将结果通过 `_prefetched_real_devices`
        属性附加到每个 instance 上，避免逐用户查询。
        """
        cached = getattr(instance, '_prefetched_real_devices', None)
        if cached is not None:
            return cached
        return instance.real_devices


class UserDetailSerializer(serializers.ModelSerializer):
    """用户详情序列化器（含完整设备信息）

    设备归属依据 devices.phone 与 users.phone 匹配（应用层纠正）。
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
    """角色变更请求校验"""
    role = serializers.ChoiceField(
        choices=[
            ('role_usr_8f7d', '普通用户'),
            ('role_adm_3k9p', '管理员'),
        ],
        help_text='目标角色值'
    )


def _validate_mac(value: str) -> str:
    """校验 MAC 地址格式（XX:XX:XX:XX:XX:XX 或 XX-XX-...），统一返回小写冒号格式"""
    if not value:
        return value
    cleaned = value.strip().replace('-', ':').lower()
    parts = cleaned.split(':')
    if len(parts) != 6 or not all(len(p) == 2 and all(c in '0123456789abcdef' for c in p) for p in parts):
        from rest_framework import serializers as _s
        raise _s.ValidationError('MAC 地址格式无效，应为 6 组十六进制（XX:XX:XX:XX:XX:XX）')
    return cleaned


class DeviceCreateSerializer(serializers.Serializer):
    """设备创建请求校验（管理员代用户添加）"""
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
    """设备更新请求校验（部分字段可选）"""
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
