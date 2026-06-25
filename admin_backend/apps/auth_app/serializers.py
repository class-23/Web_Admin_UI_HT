# apps/auth_app/serializers.py
from rest_framework import serializers
from apps.auth_app.models import Device, User


class DeviceBriefSerializer(serializers.ModelSerializer):
    """璁惧绠€瑕佷俊鎭紙鐢ㄤ簬鐢ㄦ埛鍒楄〃宓屽灞曠ず锛?""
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
            'online': '鍦ㄧ嚎',
            'offline': '绂荤嚎',
            'registered': '宸叉敞鍐?,
            'unknown': '鏈煡',
        }
        return mapping.get(obj.status, obj.status)


class DeviceDetailSerializer(serializers.ModelSerializer):
    """璁惧瀹屾暣淇℃伅锛堢敤浜庣敤鎴疯鎯呴〉锛?""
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
            'online': '鍦ㄧ嚎',
            'offline': '绂荤嚎',
            'registered': '宸叉敞鍐?,
            'unknown': '鏈煡',
        }
        return mapping.get(obj.status, obj.status)


class UserListSerializer(serializers.ModelSerializer):
    """鐢ㄦ埛鍒楄〃搴忓垪鍖栧櫒锛堝惈璁惧绠€瑕佷俊鎭級

    璁惧褰掑睘渚濇嵁 devices.phone 涓?users.phone 鍖归厤锛堝簲鐢ㄥ眰绾犳锛夛紝
    涓嶄緷璧?devices.user_id鈥斺€斿悗鑰呭湪鍘嗗彶鏁版嵁涓凡瀛樺湪閿欎贡銆?    """
    class Meta:
        model = User
        fields = [
            'id', 'phone', 'username', 'role',
            'created_at',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # 浼樺厛浣跨敤瑙嗗浘灞傞鍙栫殑璁惧鍒楄〃锛岄伩鍏?N+1
        devices = self._get_real_devices(instance)
        data['device_count'] = len(devices)
        data['devices'] = DeviceBriefSerializer(devices, many=True).data
        return data

    @staticmethod
    def _get_real_devices(instance):
        """鑾峰彇鐢ㄦ埛鐪熷疄褰掑睘鐨勮澶囧垪琛ㄣ€?
        瑙嗗浘灞傚彲鍦ㄥ簭鍒楀寲鍓嶆壒閲忛鍙栵紝骞跺皢缁撴灉閫氳繃 `_prefetched_real_devices`
        灞炴€ч檮鍔犲埌姣忎釜 instance 涓婏紝閬垮厤閫愮敤鎴锋煡璇€?        """
        cached = getattr(instance, '_prefetched_real_devices', None)
        if cached is not None:
            return cached
        return instance.real_devices


class UserDetailSerializer(serializers.ModelSerializer):
    """鐢ㄦ埛璇︽儏搴忓垪鍖栧櫒锛堝惈瀹屾暣璁惧淇℃伅锛?
    璁惧褰掑睘渚濇嵁 devices.phone 涓?users.phone 鍖归厤锛堝簲鐢ㄥ眰绾犳锛夈€?    """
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
    """瑙掕壊鍙樻洿璇锋眰鏍￠獙"""
    role = serializers.ChoiceField(
        choices=[
            ('role_usr_8f7d', '鏅€氱敤鎴?),
            ('role_adm_3k9p', '绠＄悊鍛?),
        ],
        help_text='鐩爣瑙掕壊鍊?
    )


def _validate_mac(value: str) -> str:
    """鏍￠獙 MAC 鍦板潃鏍煎紡锛圶X:XX:XX:XX:XX:XX 鎴?XX-XX-...锛夛紝缁熶竴杩斿洖灏忓啓鍐掑彿鏍煎紡"""
    if not value:
        return value
    cleaned = value.strip().replace('-', ':').lower()
    parts = cleaned.split(':')
    if len(parts) != 6 or not all(len(p) == 2 and all(c in '0123456789abcdef' for c in p) for p in parts):
        from rest_framework import serializers as _s
        raise _s.ValidationError('MAC 鍦板潃鏍煎紡鏃犳晥锛屽簲涓?6 缁勫崄鍏繘鍒讹紙XX:XX:XX:XX:XX:XX锛?)
    return cleaned


class DeviceCreateSerializer(serializers.Serializer):
    """璁惧鍒涘缓璇锋眰鏍￠獙锛堢鐞嗗憳浠ｇ敤鎴锋坊鍔狅級"""
    device_name = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    mac = serializers.CharField(max_length=17, validators=[_validate_mac])
    hostname = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    model = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    firmware_version = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    ip = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    ssid = serializers.CharField(max_length=128, required=False, allow_blank=True, default='')
    status = serializers.ChoiceField(
        choices=[
            ('registered', '宸叉敞鍐?),
            ('online', '鍦ㄧ嚎'),
            ('offline', '绂荤嚎'),
            ('unknown', '鏈煡'),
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
    """璁惧鏇存柊璇锋眰鏍￠獙锛堥儴鍒嗗瓧娈靛彲閫夛級"""
    device_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    mac = serializers.CharField(max_length=17, required=False, validators=[_validate_mac])
    hostname = serializers.CharField(max_length=128, required=False, allow_blank=True)
    model = serializers.CharField(max_length=128, required=False, allow_blank=True)
    firmware_version = serializers.CharField(max_length=64, required=False, allow_blank=True)
    ip = serializers.CharField(max_length=64, required=False, allow_blank=True)
    ssid = serializers.CharField(max_length=128, required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[
            ('registered', '宸叉敞鍐?),
            ('online', '鍦ㄧ嚎'),
            ('offline', '绂荤嚎'),
            ('unknown', '鏈煡'),
        ],
        required=False,
    )
    is_quant = serializers.BooleanField(required=False)
    ttyd_enabled = serializers.BooleanField(required=False)
    ttyd_port = serializers.IntegerField(required=False, min_value=1, max_value=65535)
    http_port = serializers.IntegerField(required=False, min_value=1, max_value=65535)
    heartbeat_interval_sec = serializers.IntegerField(required=False, min_value=1, max_value=86400)
