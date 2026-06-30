# apps/auth_app/permissions.py
import functools
import logging

from django.http import JsonResponse

logger = logging.getLogger(__name__)


def require_superadmin(view_func):
    """
    装饰器：要求调用者必须是超级管理员。
    用于"管理员账号管理"相关接口。
    """
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_user = getattr(request, 'admin_user', None)
        if not admin_user or not admin_user.can_manage_admins:
            logger.warning(
                f"非超级管理员尝试访问管理接口: "
                f"username={getattr(admin_user, 'username', 'unknown')}"
            )
            return JsonResponse({
                'code': 403,
                'message': '权限不足：仅超级管理员可执行此操作',
            }, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


def require_admin(view_func):
    """
    装饰器：要求调用者必须是管理员（超级管理员或管理员）。
    用于"用户管理"、"设备版本管理"、"仪表盘"相关接口。
    """
    @functools.wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_user = getattr(request, 'admin_user', None)
        if not admin_user or not admin_user.is_admin:
            return JsonResponse({
                'code': 403,
                'message': '权限不足：需要管理员权限',
            }, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


def get_admin_user_info(request) -> dict:
    """
    获取当前登录管理员的公开信息（用于前端展示）。
    """
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return {}
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }
