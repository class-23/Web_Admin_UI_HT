# apps/auth_app/models.py
from django.db import models


class User(models.Model):
    """鏄犲皠鐜版湁 users 琛?鈥斺€?鍙涓轰富锛屼粎 role 瀛楁鍙洿鏂?""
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
        verbose_name = '鐢ㄦ埛'
        verbose_name_plural = '鐢ㄦ埛'

    def __str__(self):
        return f"{self.username} ({self.phone})"

    @property
    def real_devices(self):
        """閫氳繃 phone 瀛楁鍙嶆帹鐪熷疄褰掑睘鐨勮澶囬泦鍚堛€?
        鏁版嵁搴?devices.user_id 鍦ㄥ巻鍙叉暟鎹腑宸插瓨鍦ㄩ敊涔憋紙搴旂敤灞傛湭姝ｇ‘鍐欏叆锛?        鍥為€€鍒伴粯璁ゅ€?1锛夛紝鑰?devices.phone 鍦ㄨ澶囨敞鍐屾椂鐢卞簲鐢ㄥ眰姝ｇ‘鍐欏叆銆?        涓轰笉鍦ㄥ凡涓婄嚎鐨勬暟鎹簱涓婄洿鎺ヤ慨鏀规暟鎹紝鏈睘鎬у湪 ORM 灞備互 phone 浣滀负
        鐪熷疄褰掑睘鏍囪瘑锛岃繑鍥炶鐢ㄦ埛瀹為檯鎷ユ湁鐨勮澶囧垪琛ㄣ€?        """
        if not self.phone:
            return Device.objects.none()
        return Device.objects.filter(phone=self.phone)

    @property
    def real_device_count(self):
        return self.real_devices.count()


class Device(models.Model):
    """鏄犲皠鐜版湁 devices 琛?鈥斺€?瀹屽叏鍙"""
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
    # 鏁版嵁搴撳凡瀛樺湪 phone 鍒楋紙榛樿 ''锛夛紝鐢ㄤ簬搴旂敤灞?phone 鍙嶆帹鐪熷疄褰掑睘
    phone = models.CharField(max_length=20, default='', blank=True)

    class Meta:
        managed = False
        db_table = 'devices'
        ordering = ['-last_seen_at']
        verbose_name = '璁惧'
        verbose_name_plural = '璁惧'


class SshConfig(models.Model):
    """鏄犲皠鐜版湁 ssh_configs 琛?鈥斺€?瀹屽叏鍙"""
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
        verbose_name = 'SSH 閰嶇疆'
        verbose_name_plural = 'SSH 閰嶇疆'


class UserSetting(models.Model):
    """鏄犲皠鐜版湁 settings 琛?鈥斺€?瀹屽叏鍙"""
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
        verbose_name = '鐢ㄦ埛璁剧疆'
        verbose_name_plural = '鐢ㄦ埛璁剧疆'


class AdminOperationLog(models.Model):
    """绠＄悊鍛樻搷浣滃璁℃棩蹇?鈥斺€?Django 瀹屽叏绠＄悊"""
    operator_username = models.CharField(
        max_length=150,
        help_text='鎵ц鎿嶄綔鐨勭鐞嗗憳鐢ㄦ埛鍚嶏紙瓒呯骇绠＄悊鍛樹负 "superadmin"锛?
    )
    operation = models.CharField(
        max_length=32,
        choices=[
            ('LOGIN', '鐧诲綍'),
            ('LOGOUT', '鐧诲嚭'),
            ('CHANGE_ROLE', '鏉冮檺鍙樻洿'),
            ('ADD_VERSION', '娣诲姞鐗堟湰'),
            ('UPDATE_VERSION', '鏇存柊鐗堟湰'),
            ('DELETE_VERSION', '鍒犻櫎鐗堟湰'),
            ('VIEW_USERS', '鏌ョ湅鐢ㄦ埛鍒楄〃'),
            ('VIEW_USER_DETAIL', '鏌ョ湅鐢ㄦ埛璇︽儏'),
            ('VIEW_VERSIONS', '鏌ョ湅鐗堟湰鍒楄〃'),
            ('VIEW_DASHBOARD', '鏌ョ湅浠〃鐩?),
            ('ADD_DEVICE', '娣诲姞璁惧'),
            ('UPDATE_DEVICE', '淇敼璁惧'),
            ('DELETE_DEVICE', '鍒犻櫎璁惧'),
        ],
    )
    target = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='鎿嶄綔瀵硅薄锛堝鐩爣鐢ㄦ埛鍚嶃€佺増鏈彿锛?
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        help_text='鎿嶄綔璇︽儏锛圝SON 鏍煎紡锛屽瓨鍌ㄥ彉鏇村墠鍚庡€肩瓑锛?
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text='鎿嶄綔鏉ユ簮 IP'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'admin_operation_logs'
        ordering = ['-created_at']
        verbose_name = '鎿嶄綔鏃ュ織'
        verbose_name_plural = '鎿嶄綔鏃ュ織'
        indexes = [
            models.Index(fields=['operator_username'], name='idx_log_operator'),
            models.Index(fields=['operation'], name='idx_log_operation'),
            models.Index(fields=['-created_at'], name='idx_log_created'),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.operator_username} - {self.get_operation_display()}"
