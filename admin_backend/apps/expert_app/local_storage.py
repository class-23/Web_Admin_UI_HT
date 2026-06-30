# apps/expert_app/local_storage.py
"""
仅在 STORAGE_BACKEND=local 时挂载的"内网中转"视图。

功能：
  - 接收客户端 PUT 的 ZIP 字节，写到 LocalStorage 目录
  - 提供 GET 走下载（生产用 OSS 直链，本视图仅 dev/test 使用）
  - 全部走 HMAC 签名校验，不接受任何未签名访问

注意：
  - 此 view 不挂 Session/CSRF 中间件检查（@csrf_exempt）
  - 路由只在 settings.STORAGE_BACKEND == 'local' 时挂载
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.expert_app.storage import get_storage
from apps.expert_app.storage.base import ObjectNotFound, SignatureError, StorageError

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["PUT", "GET"])
def local_storage_object_view(request, object_key: str):
    """PUT 上传 / GET 下载 均通过同一个 URL。

    Query 参数：
      expires=<unix>
      sig=<hmac>
      ct=<content-type>     (PUT only, optional)
      disposition=<value>   (GET only, optional, response-content-disposition)
    """
    from apps.expert_app.storage.local import LocalStorage  # noqa: F401
    storage = get_storage()
    if not isinstance(storage, LocalStorage):
        return JsonResponse({'code': 404, 'message': 'local storage 未启用'}, status=404)

    expires_raw = request.GET.get('expires', '0')
    signature = request.GET.get('sig', '')
    try:
        expires = int(expires_raw)
    except ValueError:
        return JsonResponse({'code': 400, 'message': 'expires 非法'}, status=400)

    method = request.method
    try:
        storage.verify_signature(method, object_key, expires, signature)
    except SignatureError as e:
        return JsonResponse({'code': 403, 'message': str(e)}, status=403)

    if method == 'PUT':
        # body 限流
        max_bytes = int(getattr(settings, 'EXPERT_PACKAGE_MAX_BYTES', 100 * 1024 * 1024))
        body = request.body
        if len(body) > max_bytes:
            return JsonResponse(
                {'code': 413, 'message': f'ZIP 包超过最大尺寸 {max_bytes} 字节'},
                status=413,
            )
        if not body:
            return JsonResponse({'code': 400, 'message': '请求体为空'}, status=400)
        try:
            storage.put_object(object_key, body)
        except StorageError as e:  # noqa: BLE001
            logger.error('put_object 失败: %s', e)
            return JsonResponse({'code': 500, 'message': '写入失败'}, status=500)
        return JsonResponse({
            'code': 0,
            'data': {'object_key': object_key, 'size': len(body)},
        })

    # GET
    try:
        body = storage.get_object_bytes(object_key)
    except ObjectNotFound:
        return JsonResponse({'code': 404, 'message': '对象不存在'}, status=404)
    except StorageError as e:  # noqa: BLE001
        return JsonResponse({'code': 500, 'message': str(e)}, status=500)

    disposition = request.GET.get('disposition')
    resp = HttpResponse(body, content_type='application/zip')
    if disposition:
        resp['Content-Disposition'] = disposition
    else:
        resp['Content-Disposition'] = f'attachment; filename="{object_key.split("/")[-1]}"'
    return resp
