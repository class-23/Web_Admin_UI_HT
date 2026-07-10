# apps/auth_app/models.py
from django.db import models


class User(models.Model):
    """Maps the existing users table. Read-only; only the role field is updatable."""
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
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.username} ({self.phone})"

    @property
    def real_devices(self):
        """
        Look up devices actually owned by this user via the phone field.
        The devices.user_id column contains stale data in legacy rows
        (the app layer did not always write it correctly), so by default
        we fall back to user_id=1. The devices.phone field, however, was
        always written correctly by the app layer on device registration.
        To avoid mutating the already-online production database, this
        property uses phone as the real-ownership identifier in the ORM
        layer and returns the list of devices this user actually owns.
        """
        if not self.phone:
            return Device.objects.none()
        return Device.objects.filter(phone=self.phone)

    @property
    def real_device_count(self):
        return self.real_devices.count()


class Device(models.Model):
    """Maps the existing devices table. Fully read-only."""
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
    # The database already has the phone column (default ''), used by the app layer to look up real ownership.
    phone = models.CharField(max_length=20, default='', blank=True)

    class Meta:
        managed = False
        db_table = 'devices'
        ordering = ['-last_seen_at']
        verbose_name = 'Device'
        verbose_name_plural = 'Devices'


class SshConfig(models.Model):
    """Maps the existing ssh_configs table. Fully read-only."""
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
        verbose_name = 'SSH Config'
        verbose_name_plural = 'SSH Configs'


class UserSetting(models.Model):
    """Maps the existing settings table. Fully read-only."""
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
        verbose_name = 'User Setting'
        verbose_name_plural = 'User Settings'


class AdminOperationLog(models.Model):
    """Admin operation log. Fully managed by Django."""
    operator_username = models.CharField(
        max_length=150,
        help_text='Admin username who performed the operation (super admin uses "superadmin").',
    )
    operation = models.CharField(
        max_length=32,
        choices=[
            ('LOGIN', 'Login'),
            ('LOGOUT', 'Logout'),
            ('CHANGE_ROLE', 'Change Role'),
            ('ADD_VERSION', 'Add Version'),
            ('UPDATE_VERSION', 'Update Version'),
            ('DELETE_VERSION', 'Delete Version'),
            ('VIEW_USERS', 'View User List'),
            ('VIEW_USER_DETAIL', 'View User Detail'),
            ('VIEW_VERSIONS', 'View Version List'),
            ('VIEW_DASHBOARD', 'View Dashboard'),
            ('ADD_DEVICE', 'Add Device'),
            ('UPDATE_DEVICE', 'Update Device'),
            ('DELETE_DEVICE', 'Delete Device'),
            ('CHANGE_PHONE', 'Change Device Phone'),
        ],
    )
    target = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Operation target (e.g. target username, version number).',
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        help_text='Operation detail (JSON format, e.g. before/after role changes).',
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='Source IP of the operation.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'admin_operation_logs'
        ordering = ['-created_at']
        verbose_name = 'Operation Log'
        verbose_name_plural = 'Operation Logs'
        indexes = [
            models.Index(fields=['operator_username'], name='idx_log_operator'),
            models.Index(fields=['operation'], name='idx_log_operation'),
            models.Index(fields=['-created_at'], name='idx_log_created'),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.operator_username} - {self.get_operation_display()}"
