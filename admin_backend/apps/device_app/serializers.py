from rest_framework import serializers
from apps.device_app.models import DeviceVersion


class DeviceVersionSerializer(serializers.ModelSerializer):
    release_url = serializers.CharField(max_length=500)

    class Meta:
        model = DeviceVersion
        fields = [
            'id', 'version', 'release_url', 'release_notes',
            'is_active', 'is_published', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_version(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError('版本号不能为空')
        if len(value) > 64:
            raise serializers.ValidationError('版本号长度不能超过 64 个字符')
        return value

    def validate_release_url(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError('版本链接不能为空')
        if len(value) > 500:
            raise serializers.ValidationError('版本链接长度不能超过 500 个字符')
        return value
