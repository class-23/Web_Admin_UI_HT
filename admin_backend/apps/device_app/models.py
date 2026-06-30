from django.db import models


class DeviceVersion(models.Model):
    """设备固件版本管理"""
    version = models.CharField(
        max_length=64,
        unique=True,
        help_text='固件版本号，如 1.0.0、2.1.0-beta'
    )
    release_url = models.URLField(
        max_length=500,
        help_text='固件下载/发布链接'
    )
    release_notes = models.TextField(
        blank=True,
        default='',
        help_text='版本发布说明'
    )
    is_active = models.BooleanField(
        default=True,
        help_text='是否启用（可软下线旧版本）'
    )
    is_published = models.BooleanField(
        default=False,
        help_text='是否已发布（发布状态，默认未发布）'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'device_versions'
        ordering = ['-created_at']
        verbose_name = '设备版本'
        verbose_name_plural = '设备版本'

    def __str__(self):
        return f"v{self.version}"
