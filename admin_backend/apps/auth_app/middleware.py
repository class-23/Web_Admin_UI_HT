# apps/auth_app/middleware.py
import re

from django.http import JsonResponse


# 专家系统公开路径（无需管理员登录）
_EXPERT_PUBLIC_PATH_PATTERNS = (
    re.compile(r'^/api/experts/catalog/$'),
    re.compile(r'^/api/experts/[^/]+/detail/$'),
    re.compile(r'^/api/experts/[^/]+/latest/$'),
    # Phase 3 启用（manifest / download）：
    # re.compile(r'^/api/experts/[^/]+/versions/[^/]+/manifest/$'),
    # re.compile(r'^/api/experts/[^/]+/versions/[^/]+/download/$'),
)


def _is_expert_public_path(path: str) -> bool:
    return any(p.match(path) for p in _EXPERT_PUBLIC_PATH_PATTERNS)


class AdminAuthMiddleware:
    """
    从 Session 中提取管理员身份信息，注入到 request.admin_user。
    如果未登录访问需认证的接口，返回 401。
    """

    # 公开路径：登录、登出、静态资源、首页、健康检查
    PUBLIC_PATHS = [
        '/api/auth/login/',
        '/api/auth/logout/',
        '/api/device-versions/latest-published/',  # 用户端版本检测（匿名访问）
        '/static/',
        '/css/',
        '/js/',
        '/assets/',
        '/lib/',
        '/healthz',
        '/',
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_data = request.session.get('admin_user')
        if admin_data:
            from apps.auth_app.backends import AdminUser
            request.admin_user = AdminUser(
                username=admin_data['username'],
                role=admin_data['role'],
                user_id=admin_data.get('user_id'),
            )
        else:
            request.admin_user = None

        if self._is_public(request.path):
            return self.get_response(request)

        if request.admin_user is None:
            return JsonResponse({
                'code': 401,
                'message': '未登录或会话已过期，请重新登录',
            }, status=401)

        return self.get_response(request)

    @classmethod
    def _is_public(cls, path: str) -> bool:
        if any(path.startswith(p) for p in cls.PUBLIC_PATHS):
            return True
        if _is_expert_public_path(path):
            return True
        return False