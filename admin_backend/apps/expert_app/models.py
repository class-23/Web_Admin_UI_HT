# apps/expert_app/models.py
"""
专家系统领域模型。

模型清单（详见 docs/expert_marketplace_design.md §5）：
  - ExpertCategory            专家分类
  - Expert                    专家主体（含 kind=expert|team）
  - ExpertVersion             专家版本（显式版本化）
  - ExpertTeamMember          专家团成员
  - ExpertPublishLog          发布审计
  - ExpertDownloadLog         下载审计（Phase 3 启用）

约束要点：
  - Expert.slug 全局唯一；ExpertVersion.(expert, version) 唯一
  - Expert 与 ExpertTeamMember 自引用（team ↔ member）
  - manifest_json 使用 JSONField（Django 4.2+ 在 PostgreSQL 下映射为 jsonb）
"""

from django.db import models


# ============================================================
# 专家分类
# ============================================================
class ExpertCategory(models.Model):
    """专家分类（如 engineering / product / research / content）。"""

    name = models.CharField(
        max_length=64,
        help_text='分类展示名',
    )
    slug = models.CharField(
        max_length=64,
        unique=True,
        help_text='稳定标识，供客户端引用',
    )
    sort_order = models.IntegerField(
        default=0,
        help_text='排序权重，数值越小越靠前',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='是否启用；停用后不对客户端展示',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'expert_categories'
        ordering = ['sort_order', 'id']
        verbose_name = '专家分类'
        verbose_name_plural = '专家分类'

    def __str__(self) -> str:
        return f"{self.name}({self.slug})"


# ============================================================
# 专家主体
# ============================================================
class Expert(models.Model):
    """专家主体；同时承载「单专家」与「专家团」，由 kind 区分。"""

    KIND_EXPERT = 'expert'
    KIND_TEAM = 'team'
    KIND_CHOICES = (
        (KIND_EXPERT, '专家'),
        (KIND_TEAM, '专家团'),
    )

    STATUS_DRAFT = 'draft'
    STATUS_PUBLISHED = 'published'
    STATUS_ARCHIVED = 'archived'
    STATUS_CHOICES = (
        (STATUS_DRAFT, '草稿'),
        (STATUS_PUBLISHED, '已发布'),
        (STATUS_ARCHIVED, '已归档'),
    )

    slug = models.CharField(
        max_length=100,
        unique=True,
        help_text='稳定标识，供客户端引用',
    )
    name = models.CharField(
        max_length=100,
        help_text='名称',
    )
    kind = models.CharField(
        max_length=16,
        choices=KIND_CHOICES,
        default=KIND_EXPERT,
        help_text='主体类型：expert 单专家 / team 专家团',
    )
    category = models.ForeignKey(
        ExpertCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='experts',
        help_text='所属分类',
    )
    summary = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='一句话摘要',
    )
    description = models.TextField(
        blank=True,
        default='',
        help_text='详细说明（Markdown 文本）',
    )
    icon_url = models.CharField(
        max_length=500,
        blank=True,
        default='',
        help_text='图标资源 URL（OSS Object Key 或完整 URL）',
    )
    cover_url = models.CharField(
        max_length=500,
        blank=True,
        default='',
        help_text='封面资源 URL',
    )
    default_launch_target = models.CharField(
        max_length=32,
        blank=True,
        default='chat',
        help_text='默认启动目标，如 chat / group',
    )
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_DRAFT,
        help_text='主状态：draft / published / archived',
    )
    is_featured = models.BooleanField(
        default=False,
        help_text='是否精选（客户端可置顶展示）',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'experts'
        ordering = ['-is_featured', '-updated_at']
        verbose_name = '专家'
        verbose_name_plural = '专家'
        indexes = [
            models.Index(fields=['kind', 'status']),
            models.Index(fields=['status', '-updated_at']),
        ]

    def __str__(self) -> str:
        return f"{self.name}({self.slug})"


# ============================================================
# 专家版本
# ============================================================
class ExpertVersion(models.Model):
    """专家版本：每次发布/变更都产生新版本行，不修改既有版本。"""

    expert = models.ForeignKey(
        Expert,
        on_delete=models.CASCADE,
        related_name='versions',
        help_text='所属专家',
    )
    version = models.CharField(
        max_length=32,
        help_text='版本号（语义化版本或自定义）',
    )
    artifact_url = models.CharField(
        max_length=500,
        help_text='ZIP 包地址（OSS Object Key 或完整 URL）',
    )
    artifact_sha256 = models.CharField(
        max_length=128,
        help_text='ZIP 包 SHA256',
    )
    artifact_size = models.BigIntegerField(
        default=0,
        help_text='ZIP 包字节数',
    )
    manifest_json = models.JSONField(
        default=dict,
        blank=True,
        help_text='manifest 快照（Phase 3 上传时填充）',
    )
    release_notes = models.TextField(
        blank=True,
        default='',
        help_text='版本说明',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='是否有效（软下线开关）',
    )
    is_published = models.BooleanField(
        default=False,
        help_text='是否已发布',
    )
    published_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='发布时间',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'expert_versions'
        ordering = ['-created_at']
        verbose_name = '专家版本'
        verbose_name_plural = '专家版本'
        constraints = [
            models.UniqueConstraint(
                fields=['expert', 'version'],
                name='uniq_expert_version',
            ),
        ]
        indexes = [
            models.Index(fields=['expert', 'is_published']),
            models.Index(fields=['is_published', '-published_at']),
        ]

    def __str__(self) -> str:
        return f"{self.expert.slug}@{self.version}"


# ============================================================
# 专家团成员
# ============================================================
class ExpertTeamMember(models.Model):
    """专家团成员；仅在 Expert.kind == team 时使用。"""

    team_expert = models.ForeignKey(
        Expert,
        on_delete=models.CASCADE,
        related_name='team_memberships',
        help_text='专家团条目',
    )
    member_expert = models.ForeignKey(
        Expert,
        on_delete=models.PROTECT,
        related_name='member_of',
        help_text='成员专家条目（kind=expert）',
    )
    role_name = models.CharField(
        max_length=100,
        blank=True,
        default='',
        help_text='团内角色名',
    )
    sort_order = models.IntegerField(
        default=0,
        help_text='展示顺序',
    )
    is_captain = models.BooleanField(
        default=False,
        help_text='是否团长',
    )

    class Meta:
        db_table = 'expert_team_members'
        ordering = ['sort_order', 'id']
        verbose_name = '专家团成员'
        verbose_name_plural = '专家团成员'
        constraints = [
            models.UniqueConstraint(
                fields=['team_expert', 'member_expert'],
                name='uniq_team_member',
            ),
        ]

    def __str__(self) -> str:
        return f"{self.team_expert.slug}←{self.member_expert.slug}"


# ============================================================
# 发布审计
# ============================================================
class ExpertPublishLog(models.Model):
    """专家发布/更新/归档操作审计。"""

    ACTION_CREATE = 'create'
    ACTION_UPDATE = 'update'
    ACTION_PUBLISH = 'publish'
    ACTION_UNPUBLISH = 'unpublish'
    ACTION_ARCHIVE = 'archive'
    ACTION_CHOICES = (
        (ACTION_CREATE, '创建'),
        (ACTION_UPDATE, '更新'),
        (ACTION_PUBLISH, '发布'),
        (ACTION_UNPUBLISH, '取消发布'),
        (ACTION_ARCHIVE, '归档'),
    )

    expert = models.ForeignKey(
        Expert,
        on_delete=models.CASCADE,
        related_name='publish_logs',
        help_text='专家主体',
    )
    version = models.ForeignKey(
        ExpertVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='publish_logs',
        help_text='相关版本（归档时可为 null）',
    )
    action = models.CharField(
        max_length=32,
        choices=ACTION_CHOICES,
        help_text='动作类型',
    )
    operator_username = models.CharField(
        max_length=150,
        help_text='操作管理员用户名',
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        help_text='操作详情',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'expert_publish_logs'
        ordering = ['-created_at']
        verbose_name = '专家发布审计'
        verbose_name_plural = '专家发布审计'
        indexes = [
            models.Index(fields=['expert', '-created_at']),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.expert.slug} by {self.operator_username}"


# ============================================================
# 下载审计（Phase 3 启用）
# ============================================================
class ExpertDownloadLog(models.Model):
    """下载审计记录；首版字段精简。"""

    RESULT_GRANTED = 'granted'
    RESULT_REJECTED = 'rejected'
    RESULT_EXPIRED = 'expired'
    RESULT_CHOICES = (
        (RESULT_GRANTED, '签发成功'),
        (RESULT_REJECTED, '拒绝'),
        (RESULT_EXPIRED, '过期'),
    )

    expert = models.ForeignKey(
        Expert,
        on_delete=models.CASCADE,
        related_name='download_logs',
        help_text='专家主体',
    )
    version = models.ForeignKey(
        ExpertVersion,
        on_delete=models.CASCADE,
        related_name='download_logs',
        help_text='版本',
    )
    client_id = models.CharField(
        max_length=128,
        blank=True,
        default='',
        help_text='客户端标识',
    )
    download_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='来源 IP',
    )
    result = models.CharField(
        max_length=32,
        choices=RESULT_CHOICES,
        help_text='签发结果',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'expert_download_logs'
        ordering = ['-created_at']
        verbose_name = '专家下载审计'
        verbose_name_plural = '专家下载审计'
        indexes = [
            models.Index(fields=['expert', '-created_at']),
        ]

    def __str__(self) -> str:
        return f"{self.result} {self.expert.slug}@{self.version.version}"