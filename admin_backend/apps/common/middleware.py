"""
全局异常处理中间件。

功能：
  - 捕获所有未处理异常，避免生产环境 500 stacktrace 直接返回前端
  - 统一返回标准 JSON 响应 {code:500, message:"服务器错误"}
  - DEBUG=True 时在响应中附 traceback 便于本地调试
  - 异常通过 logger 记录到 logs/errors.log

注意：此中间件必须放在 AdminAuthMiddleware 之前，
       否则 /api/* 返回 401 后再 raise 不会经过这里（实际 AdminAuthMiddleware 不 raise，没问题）。
       放在 CsrfViewMiddleware 之后确保 403 不会被吞。
"""

import logging
import traceback

from django.http import JsonResponse

logger = logging.getLogger(__name__)


class GlobalExceptionMiddleware:
    """统一异常处理：捕获所有未处理异常，返回标准 JSON"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        """Django 中间件异常钩子：捕获视图层未处理的异常"""
        # 记录完整 stacktrace 到 errors.log
        logger.error(
            '未处理异常 | path=%s method=%s | %s: %s\n%s',
            request.path, request.method,
            type(exception).__name__, exception,
            ''.join(traceback.format_exception(type(exception), exception, exception.__traceback__)),
            exc_info=False,  # 已手动格式化
        )

        from django.conf import settings
        response_data = {
            'code': 500,
            'message': '服务器内部错误',
        }
        # DEBUG 模式附 traceback 便于本地排查
        if settings.DEBUG:
            response_data['debug'] = {
                'exception': type(exception).__name__,
                'message': str(exception),
                'traceback': ''.join(traceback.format_exception(
                    type(exception), exception, exception.__traceback__
                )),
            }

        return JsonResponse(response_data, status=500)
