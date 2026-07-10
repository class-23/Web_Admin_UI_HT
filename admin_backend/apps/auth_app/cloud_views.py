"""
云端手机号更新 API。

供用户端服务器（keli.quantclaw.vip）调用，获取待处理的手机号更新。
用户端拿到数据后推送到设备，完成后调用确认接口。
"""
import json
import logging

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.auth_app.redis_phone_queue import (
    get_pending_updates,
    confirm_update,
    get_update_detail,
)
from apps.common.utils import get_client_ip

logger = logging.getLogger(__name__)


def _json_response(code, message='ok', data=None, status=200):
    """统一响应格式，与 admin_view 一致。"""
    import json as _json
    from django.http import JsonResponse
    payload = {'code': code, 'message': message, 'data': data}
    return JsonResponse(payload, status=status)


def _apply_confirm_db_update(detail: dict) -> bool:
    """确认时更新 DB 中的 device.phone。

    返回 True 表示 DB 已更新，False 表示跳过（设备不存在或 phone 已被其他操作修改）。
    异常不会抛出，由内部捕获并记录日志。
    """
    mac = detail.get('mac', '')
    new_phone = detail.get('new_phone', '')
    old_phone = detail.get('old_phone', '')
    if not mac or not new_phone:
        logger.warning('_apply_confirm_db_update: missing mac or new_phone in detail')
        return False
    try:
        from django.utils import timezone
        from apps.auth_app.models import Device
        device = Device.objects.filter(mac=mac).first()
        if not device:
            logger.warning('Device not found for cloud confirm | mac=%s', mac)
            return False
        # 仅在 DB 中的 phone 仍为旧值时更新（防止覆盖并发更改）
        if old_phone and device.phone != old_phone:
            logger.warning(
                'Device phone mismatch on confirm, skip DB update | mac=%s db_phone=%s expected_old=%s',
                mac, device.phone, old_phone,
            )
            return False
        device.phone = new_phone
        device.updated_at = timezone.now()
        device.save(update_fields=['phone', 'updated_at'])
        logger.info(
            'DB phone updated after cloud confirm | mac=%s old=%s new=%s',
            mac, old_phone, new_phone,
        )
        return True
    except Exception as e:
        logger.error('DB update failed after cloud confirm | mac=%s err=%s', mac, e)
        return False


# ============================================================
# GET /api/v1/cloud/phone-updates
# 获取待处理的手机号更新列表
# ============================================================


@csrf_exempt
@require_http_methods(['GET'])
def cloud_phone_updates_list(request):
    """
    获取待处理的手机号更新。

    查询参数:
        mac (可选): 按 MAC 地址筛选
        limit (可选): 最大返回条数，默认 100

    返回:
        {code: 0, message: "ok", data: {updates: [...]}}
    """
    mac = request.GET.get('mac', '').strip() or None
    try:
        limit = min(int(request.GET.get('limit', 100)), 500)
    except (ValueError, TypeError):
        limit = 100

    updates = get_pending_updates(mac=mac, limit=limit)

    # 格式化时间友好显示
    for u in updates:
        if 'created_at' in u:
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(u['created_at'])
                u['created_at_friendly'] = dt.strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                u['created_at_friendly'] = u['created_at']

    ip = get_client_ip(request)
    logger.info(
        'Cloud phone-updates listed | mac=%s count=%s ip=%s',
        mac or '*', len(updates), ip,
    )

    return _json_response(0, 'ok', {'updates': updates})


# ============================================================
# POST /api/v1/cloud/phone-updates/confirm
# 确认更新已应用到设备
# ============================================================


@csrf_exempt
@require_http_methods(['POST'])
def cloud_phone_update_confirm(request):
    """
    确认手机号更新已推送到设备。

    请求体:
        {id: "uuid"}

    返回:
        {code: 0, message: "ok"} 或
        {code: 404, message: "更新记录不存在"}
    """
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    update_id = (body.get('id') or '').strip()
    if not update_id:
        return _json_response(400, '参数 id 不能为空', status=400)

    # 先查询是否存在
    detail = get_update_detail(update_id)
    if not detail:
        return _json_response(404, '更新记录不存在或已过期', status=404)

    if detail.get('status') == 'applied':
        # 已确认过，但可能上次 DB 更新失败，尝试补写 DB
        _apply_confirm_db_update(detail)
        return _json_response(0, '已确认，无需重复操作')

    # 先更新 DB，再标记 Redis（防止 DB 失败后无法重试）
    db_updated = _apply_confirm_db_update(detail)

    ok = confirm_update(update_id)
    if not ok:
        logger.error('Redis confirm_update failed after DB update | id=%s', update_id)
        # DB 已更新但 Redis 标记失败，记录日志但返回成功（数据已安全）
        return _json_response(500, '确认失败，Redis 异常，但数据库已更新', status=500)

    ip = get_client_ip(request)
    logger.info(
        'Cloud phone-update confirmed | id=%s mac=%s db_updated=%s ip=%s',
        update_id, detail.get('mac', ''), db_updated, ip,
    )

    return _json_response(0, 'ok', {'id': update_id, 'status': 'applied', 'db_updated': db_updated})


# ============================================================
# GET /api/v1/cloud/phone-updates/<id>
# 获取单条更新详情
# ============================================================


@csrf_exempt
@require_http_methods(['GET'])
def cloud_phone_update_detail(request, update_id):
    """根据 ID 获取更新详情。"""
    detail = get_update_detail(update_id)
    if not detail:
        return _json_response(404, '更新记录不存在或已过期', status=404)
    return _json_response(0, 'ok', detail)
