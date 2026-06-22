# apps/auth_app/models.py
from django.db import models


class User(models.Model):
    """映射现有 users 表 —— 只读为主，仅 role 字段可更新"""
    phone = models.CharField(max_length=20, unique=True)
    username = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=255)
    password_changed_at = models.DateTimeField()
    role = models.CharField(max_length=32, default='role_usr_8f7d')
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'users'
        ordering = ['-created_at']
        verbose_name = '用户'
        verbose_name_plural = '用户'

    def __str__(self):
        return f"{self.username} ({self.phone})"

    @property
    def real_devices(self):
        """通过 phone 字段反推真实归属的设备集合。

        数据库 devices.user_id 在历史数据中已存在错乱（应用层未正确写入，
        回退到默认值 1），而 devices.phone 在设备注册时由应用层正确写入。
        为不在已上线的数据库上直接修改数据，本属性在 ORM 层以 phone 作为
        真实归属标识，返回该用户实际拥有的设备列表。
        """
        if not self.phone:
            return Device.objects.none()
        return Device.objects.filter(phone=self.phone)

    @property
    def real_device_count(self):
        return self.real_devices.count()


class Device(models.Model):
    """映射现有 devices 表 —— 完全只读"""
    user = models.ForeignKey(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        related_name='devices'
    )
    device_name = models.CharField(max_length=100, default='')
    mac = models.CharField(max_length=17)
    hostname = models.CharField(max_length=128, default='')
    model = models.CharField(max_length=128, default='')
    firmware_version = models.CharField(max_length=64, default='')
    ip = models.CharField(max_length=64, default='')
    ssid = models.CharField(max_length=128, default='')
    internet_available = models.BooleanField(default=False)
    status = models.CharField(max_length=32, default='registered')
    heartbeat_interval_sec = models.IntegerField(default=60)
    ttyd_enabled = models.BooleanField(default=False)
    ttyd_port = models.IntegerField(default=7681)
    mdns_host = models.CharField(max_length=128, default='')
    http_port = models.IntegerField(default=80)
    access_scope = models.CharField(max_length=32, default='lan')
    interfaces_json = models.TextField(null=True, blank=True)
    device_secret = models.CharField(max_length=100, default='')
    is_quant = models.BooleanField(default=False)
    paired_at = models.DateTimeField(null=True, blank=True)
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    # 数据库已存在 phone 列（默认 ''），用于应用层 phone 反推真实归属
    phone = models.CharField(max_length=20, default='', blank=True)

    class Meta:
        managed = False
        db_table = 'devices'
        ordering = ['-last_seen_at']
        verbose_name = '设备'
        verbose_name_plural = '设备'


class SshConfig(models.Model):
    """映射现有 ssh_configs 表 —— 完全只读"""
    user = models.OneToOneField(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        primary_key=True,
        related_name='ssh_config'
    )
    host = models.CharField(max_length=255, default='')
    port = models.IntegerField(default=22)
    username = models.CharField(max_length=100, default='')
    password = models.CharField(max_length=255, default='')
    remote_path = models.CharField(max_length=500, default='/home/quant')
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'ssh_configs'
        verbose_name = 'SSH 配置'
        verbose_name_plural = 'SSH 配置'


class UserSetting(models.Model):
    """映射现有 settings 表 —— 完全只读"""
    user = models.OneToOneField(
        User,
        on_delete=models.DO_NOTHING,
        db_column='user_id',
        primary_key=True,
        related_name='settings'
    )
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'settings'
        verbose_name = '用户设置'
        verbose_name_plural = '用户设置'


class AdminOperationLog(models.Model):
    """管理员操作审计日志 —— Django 完全管理"""
    operator_username = models.CharField(
        max_length=150,
        help_text='执行操作的管理员用户名（超级管理员为 "superadmin"）'
    )
    operation = models.CharField(
        max_length=32,
        choices=[
            ('LOGIN', '登录'),
            ('LOGOUT', '登出'),
            ('CHANGE_ROLE', '权限变更'),
            ('ADD_VERSION', '添加版本'),
            ('UPDATE_VERSION', '更新版本'),
            ('DELETE_VERSION', '删除版本'),
            ('VIEW_USERS', '查看用户列表'),
            ('VIEW_USER_DETAIL', '查看用户详情'),
            ('VIEW_VERSIONS', '查看版本列表'),
            ('VIEW_DASHBOARD', '查看仪表盘'),
            ('ADD_DEVICE', '添加设备'),
            ('UPDATE_DEVICE', '修改设备'),
            ('DELETE_DEVICE', '删除设备'),
        ],
    )
    target = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='操作对象（如目标用户名、版本号）'
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        help_text='操作详情（JSON 格式，存储变更前后值等）'
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='操作来源 IP'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'admin_operation_logs'
        ordering = ['-created_at']
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        indexes = [
            models.Index(fields=['operator_username'], name='idx_log_operator'),
            models.Index(fields=['operation'], name='idx_log_operation'),
            models.Index(fields=['-created_at'], name='idx_log_created'),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.operator_username} - {self.get_operation_display()}"
