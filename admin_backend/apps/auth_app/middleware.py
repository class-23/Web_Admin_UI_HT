# apps/auth_app/middleware.py
from django.http import JsonResponse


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
    ]
    PUBLIC_EXACT = {'/'}  # 需要精确匹配的 path（不用前缀，避免误伤所有 path）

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

        is_public = (
            request.path in self.PUBLIC_EXACT
            or any(request.path.startswith(p) for p in self.PUBLIC_PATHS)
        )

        if not is_public:
            if request.admin_user is None:
                return JsonResponse({
                    'code': 401,
                    'message': '未登录或会话已过期，请重新登录',
                }, status=401)

        return self.get_response(request)
