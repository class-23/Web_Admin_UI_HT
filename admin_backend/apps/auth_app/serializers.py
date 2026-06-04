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
    """用户列表序列化器（含设备简要信息）"""
    devices = DeviceBriefSerializer(many=True, read_only=True)
    device_count = serializers.IntegerField(source='devices.count', read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role', 'device_count',
            'devices', 'created_at',
        ]


class UserDetailSerializer(serializers.ModelSerializer):
    """用户详情序列化器（含完整设备信息）"""
    devices = DeviceDetailSerializer(many=True, read_only=True)
    device_count = serializers.IntegerField(source='devices.count', read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role', 'device_count',
            'devices', 'created_at', 'updated_at',
        ]


class UserRoleUpdateSerializer(serializers.Serializer):
    """角色变更请求校验"""
    role = serializers.ChoiceField(
        choices=[
            ('role_usr_8f7d', '普通用户'),
            ('role_adm_3k9p', '管理员'),
        ],
        help_text='目标角色值'
    )
