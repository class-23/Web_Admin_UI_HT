# apps/auth_app/middleware.py
from django.http import JsonResponse


class AdminAuthMiddleware:
    """
    Pull admin identity from Session and attach to request.admin_user.
    Return 401 for endpoints requiring auth when not logged in.
    """

    # Public paths: login, logout, static assets, root, health check.
    PUBLIC_PATHS = [
        '/api/auth/login/',
        '/api/auth/logout/',
        '/api/device-versions/latest-published/',
        '/api/v1/cloud/',
        '/static/',
        '/css/',
        '/js/',
        '/assets/',
        '/lib/',
        '/healthz',
    ]
    PUBLIC_EXACT = {'/'}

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
                    'message': 'Not logged in or session expired, please log in again.',
                }, status=401)

        return self.get_response(request)
