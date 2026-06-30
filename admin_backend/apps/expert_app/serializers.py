# apps/expert_app/serializers.py
"""
专家系统序列化器。

分层：
  - AdminXxxSerializer   管理端使用，承载写操作
  - PublicXxxSerializer  公开端使用，只读且字段收敛
"""

from django.db import transaction
from rest_framework import serializers

from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertPublishLog,
    ExpertTeamMember,
    ExpertVersion,
)


# ============================================================
# 公共工具校验
# ============================================================
def _validate_slug(value: str) -> str:
    """统一 slug 校验：小写字母开头，仅含 [a-z0-9-_]。"""
    import re

    value = (value or '').strip()
    if not value:
        raise serializers.ValidationError('slug 不能为空')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_\-]{0,99}', value):
        raise serializers.ValidationError(
            'slug 必须以小写字母或数字开头，仅包含 a-z、0-9、_、-'
        )
    return value


def _validate_version(value: str) -> str:
    value = (value or '').strip()
    if not value:
        raise serializers.ValidationError('版本号不能为空')
    if len(value) > 32:
        raise serializers.ValidationError('版本号长度不能超过 32 字符')
    return value


def _validate_sha256(value: str) -> str:
    import re

    value = (value or '').strip().lower()
    if not value:
        raise serializers.ValidationError('SHA256 不能为空')
    if not re.fullmatch(r'[0-9a-f]{64}', value):
        raise serializers.ValidationError('SHA256 必须是 64 位十六进制字符串')
    return value


# ============================================================
# 分类
# ============================================================
class AdminCategorySerializer(serializers.ModelSerializer):
    slug = serializers.CharField(max_length=64, validators=[])

    class Meta:
        model = ExpertCategory
        fields = [
            'id', 'name', 'slug', 'sort_order', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_slug(self, value: str) -> str:
        return _validate_slug(value)


class PublicCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpertCategory
        fields = ['slug', 'name', 'sort_order']


# ============================================================
# 专家团成员
# ============================================================
class AdminTeamMemberSerializer(serializers.ModelSerializer):
    # team_expert 由父级 Expert 创建时自动注入；列表写入时不需要外部指定
    team_expert = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ExpertTeamMember
        fields = [
            'id', 'team_expert', 'member_expert', 'role_name',
            'sort_order', 'is_captain',
        ]
        read_only_fields = ['id', 'team_expert']

    def validate(self, attrs):
        team = attrs.get('team_expert') or getattr(self.instance, 'team_expert', None)
        member = attrs.get('member_expert') or getattr(self.instance, 'member_expert', None)
        if team and member and team.pk == member.pk:
            raise serializers.ValidationError('专家团不能引用自身作为成员')
        if team and team.kind != Expert.KIND_TEAM:
            raise serializers.ValidationError('team_expert 的 kind 必须为 team')
        if member and member.kind != Expert.KIND_EXPERT:
            raise serializers.ValidationError('member_expert 的 kind 必须为 expert')
        return attrs


# ============================================================
# 专家版本
# ============================================================
class AdminExpertVersionSerializer(serializers.ModelSerializer):
    version = serializers.CharField(max_length=32, validators=[])
    artifact_sha256 = serializers.CharField(
        max_length=128, required=False, allow_blank=True, validators=[]
    )

    class Meta:
        model = ExpertVersion
        fields = [
            'id', 'expert', 'version', 'artifact_url', 'artifact_sha256',
            'artifact_size', 'manifest_json', 'release_notes',
            'is_active', 'is_published', 'published_at',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'is_published', 'published_at', 'created_at', 'updated_at']

    def validate_version(self, value: str) -> str:
        return _validate_version(value)

    def validate_artifact_sha256(self, value: str) -> str:
        if not value:
            # Phase 3：confirm-upload 阶段才填充，允许为空
            return value
        return _validate_sha256(value)

    def validate_artifact_url(self, value: str) -> str:
        if not value:
            return value
        if len(value) > 500:
            raise serializers.ValidationError('artifact_url 长度不能超过 500 字符')
        return value

    def validate_artifact_size(self, value: int) -> int:
        if value is None:
            return 0
        if value < 0:
            raise serializers.ValidationError('artifact_size 不能为负')
        return value

    def validate(self, attrs):
        expert = attrs.get('expert') or getattr(self.instance, 'expert', None)
        version = attrs.get('version')
        if expert and version:
            qs = ExpertVersion.objects.filter(expert=expert, version=version)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'version': f'专家 {expert.slug} 已存在版本 {version}'}
                )
        return attrs


class PublicExpertVersionSerializer(serializers.ModelSerializer):
    """公开端使用的精简版本元数据。"""

    class Meta:
        model = ExpertVersion
        fields = [
            'version', 'artifact_sha256', 'artifact_size',
            'release_notes', 'published_at',
        ]


# ============================================================
# 专家主体
# ============================================================
class AdminExpertSerializer(serializers.ModelSerializer):
    slug = serializers.CharField(max_length=100, validators=[])
    team_members = AdminTeamMemberSerializer(
        source='team_memberships',
        many=True,
        required=False,
    )

    class Meta:
        model = Expert
        fields = [
            'id', 'slug', 'name', 'kind', 'category', 'summary',
            'description', 'icon_url', 'cover_url',
            'default_launch_target', 'status', 'is_featured',
            'team_members',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']

    def validate_slug(self, value: str) -> str:
        return _validate_slug(value)

    def validate(self, attrs):
        kind = attrs.get('kind') or getattr(self.instance, 'kind', None)
        members = attrs.get('team_memberships')
        if kind == Expert.KIND_EXPERT and members:
            raise serializers.ValidationError(
                {'team_members': 'kind=expert 不允许配置成员'}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        members = validated_data.pop('team_memberships', [])
        expert = super().create(validated_data)
        for member in members:
            ExpertTeamMember.objects.create(team_expert=expert, **member)
        return expert

    @transaction.atomic
    def update(self, instance, validated_data):
        # 暂不支持通过 PUT 整体替换成员列表，成员维护留 Phase 2 单独接口
        validated_data.pop('team_memberships', None)
        return super().update(instance, validated_data)


class PublicExpertSerializer(serializers.ModelSerializer):
    """公开端：列表 / 详情共用；不含 description 等大字段时由客户端按需拉。"""

    category = serializers.CharField(source='category.slug', read_only=True)
    latest_version = serializers.SerializerMethodField()

    class Meta:
        model = Expert
        fields = [
            'slug', 'name', 'kind', 'category', 'summary',
            'icon_url', 'cover_url', 'default_launch_target',
            'is_featured', 'latest_version',
        ]

    def get_latest_version(self, obj: Expert) -> dict | None:
        v = (
            obj.versions.filter(is_published=True, is_active=True)
            .order_by('-published_at', '-created_at')
            .first()
        )
        if not v:
            return None
        return PublicExpertVersionSerializer(v).data


class PublicExpertDetailSerializer(PublicExpertSerializer):
    """详情：附加 description。"""

    class Meta(PublicExpertSerializer.Meta):
        fields = PublicExpertSerializer.Meta.fields + ['description']


# ============================================================
# 发布审计
# ============================================================
class AdminPublishLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpertPublishLog
        fields = [
            'id', 'expert', 'version', 'action',
            'operator_username', 'detail', 'created_at',
        ]
        read_only_fields = fields