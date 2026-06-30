# apps/auth_app/backends.py
import logging
from typing import Optional

import bcrypt
from django.conf import settings
from django.contrib.auth.backends import BaseBackend

from apps.auth_app.models import User

logger = logging.getLogger(__name__)

# 角色常量
ROLE_SUPER_ADMIN = "role_super_admin"
ROLE_ADMIN = "role_adm_3k9p"      # 管理员（可登录管理员端和用户端）
ROLE_REGULAR = "role_usr_8f7d"    # 普通用户（仅可登录用户端）


class AdminUser:
    """
    管理员用户对象（非 Django User Model），
    用于在 request 中传递管理员身份信息。
    """
    def __init__(self, username: str, role: str, user_id: Optional[int] = None):
        self.username = username
        self.role = role
        self.user_id = user_id
        self.is_authenticated = True
        self.is_superadmin = (role == ROLE_SUPER_ADMIN)
        self.is_admin = (role in (ROLE_ADMIN, ROLE_SUPER_ADMIN))

    def __str__(self):
        return f"AdminUser(username={self.username}, role={self.role})"

    @property
    def can_manage_admins(self) -> bool:
        return self.role == ROLE_SUPER_ADMIN


class SuperAdminBackend(BaseBackend):
    """
    超级管理员认证后端。
    从 settings.SUPER_ADMINS 字典中验证用户名和密码。
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        super_admins: dict = getattr(settings, 'SUPER_ADMINS', {})

        if username not in super_admins:
            return None

        expected_hash = super_admins[username]
        try:
            if bcrypt.checkpw(password.encode(), expected_hash.encode()):
                logger.info(f"超级管理员登录成功: {username}")
                return AdminUser(username=username, role=ROLE_SUPER_ADMIN)
        except (ValueError, TypeError) as e:
            logger.error(f"超级管理员密码验证异常: {e}")

        return None

    def get_user(self, user_id):
        return None


class AdminUserBackend(BaseBackend):
    """
    数据库管理员认证后端。
    验证 users 表中的管理员用户（role=role_adm_3k9p）。
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        try:
            db_user = User.objects.filter(username=username).first()
        except Exception:
            db_user = None

        if not db_user:
            try:
                db_user = User.objects.filter(phone=username).first()
            except Exception:
                return None

        if not db_user:
            return None

        if db_user.role != ROLE_ADMIN:
            logger.warning(f"权限不足的用户尝试登录管理员网站: {username}, role={db_user.role}")
            return None

        try:
            if bcrypt.checkpw(password.encode(), db_user.password.encode()):
                logger.info(f"管理员登录成功: {db_user.username}, role={db_user.role}")
                return AdminUser(
                    username=db_user.username,
                    role=db_user.role,
                    user_id=db_user.id
                )
        except (ValueError, TypeError) as e:
            logger.error(f"数据库管理员密码验证异常: {e}")

        return None

    def get_user(self, user_id):
        try:
            db_user = User.objects.get(id=user_id)
            if db_user.role == ROLE_ADMIN:
                return AdminUser(
                    username=db_user.username,
                    role=db_user.role,
                    user_id=db_user.id
                )
        except User.DoesNotExist:
            pass
        return None
