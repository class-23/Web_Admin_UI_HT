# apps/auth_app/middleware.py
from django.http import JsonResponse


class AdminAuthMiddleware:
    """
    浠?Session 涓彁鍙栫鐞嗗憳韬唤淇℃伅锛屾敞鍏ュ埌 request.admin_user銆?    濡傛灉鏈櫥褰曡闂渶璁よ瘉鐨勬帴鍙ｏ紝杩斿洖 401銆?    """

    # 鍏紑璺緞锛氱櫥褰曘€佺櫥鍑恒€侀潤鎬佽祫婧愩€侀椤点€佸仴搴锋鏌?    PUBLIC_PATHS = [
        '/api/auth/login/',
        '/api/auth/logout/',
        '/api/device-versions/latest-published/',  # 鐢ㄦ埛绔増鏈娴嬶紙鍖垮悕璁块棶锛?        '/static/',
        '/css/',
        '/js/',
        '/assets/',
        '/lib/',
        '/healthz',
    ]
    PUBLIC_EXACT = {'/'}  # 闇€瑕佺簿纭尮閰嶇殑 path锛堜笉鐢ㄥ墠缂€锛岄伩鍏嶈浼ゆ墍鏈?path锛?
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
                    'message': '鏈櫥褰曟垨浼氳瘽宸茶繃鏈燂紝璇烽噸鏂扮櫥褰?,
                }, status=401)

        return self.get_response(request)
