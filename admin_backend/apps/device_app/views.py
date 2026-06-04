import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from apps.auth_app.permissions import require_admin
from apps.common.constants import OPERATION_ADD_VERSION, OPERATION_DELETE_VERSION, OPERATION_UPDATE_VERSION, OPERATION_VIEW_VERSIONS
from apps.common.utils import get_client_ip, write_operation_log
from apps.device_app.models import DeviceVersion
from apps.device_app.serializers import DeviceVersionSerializer

logger = logging.getLogger(__name__)


@require_admin
@require_http_methods(["GET"])
def version_list_view(request):
    """获取所有版本列表"""
    versions = DeviceVersion.objects.all()
    serializer = DeviceVersionSerializer(versions, many=True)

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_VIEW_VERSIONS,
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'data': {'versions': serializer.data}
    })


@require_admin
@require_http_methods(["POST"])
def version_create_view(request):
    """添加新版本"""
    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    serializer = DeviceVersionSerializer(data=body)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '参数校验失败',
            'errors': serializer.errors,
        }, status=400)

    version = serializer.save()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_ADD_VERSION,
            target=f"v{version.version}",
            detail={'id': version.id, 'version': version.version},
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'message': '版本添加成功',
        'data': DeviceVersionSerializer(version).data,
    }, status=201)


@require_admin
@require_http_methods(["PUT"])
def version_update_view(request, version_id):
    """更新版本信息"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    serializer = DeviceVersionSerializer(version, data=body, partial=True)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '参数校验失败',
            'errors': serializer.errors,
        }, status=400)

    updated = serializer.save()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_UPDATE_VERSION,
            target=f"v{updated.version}",
            detail={'id': updated.id, 'version': updated.version},
            ip_address=get_client_ip(request),
        )

    return JsonResponse({
        'code': 0,
        'message': '版本更新成功',
        'data': DeviceVersionSerializer(updated).data,
    })


@require_admin
@require_http_methods(["DELETE"])
def version_delete_view(request, version_id):
    """删除版本"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    version_info = {'id': version.id, 'version': version.version}
    version.delete()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_DELETE_VERSION,
            target=f"v{version_info['version']}",
            detail=version_info,
            ip_address=get_client_ip(request),
        )

    return JsonResponse({'code': 0, 'message': '版本已删除'})


@require_admin
@require_http_methods(["PUT"])
def version_toggle_publish_view(request, version_id):
    """切换版本发布/取消发布状态（事务保护）"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)

    new_published = body.get('is_published')
    if new_published is None or not isinstance(new_published, bool):
        return JsonResponse({'code': 400, 'message': 'is_published 字段必须为布尔值'}, status=400)

    # 事务保护：确保状态切换与日志写入原子性
    with transaction.atomic():
        version.is_published = new_published
        version.save(update_fields=['is_published', 'updated_at'])

        # 如果取消发布，同时清除发布相关标记
        if not new_published:
            pass  # 保留其他字段不变

        admin_user = getattr(request, 'admin_user', None)
        if admin_user:
            action = OPERATION_UPDATE_VERSION
            action_label = '发布' if new_published else '取消发布'
            write_operation_log(
                operator_username=admin_user.username,
                operation=action,
                target=f"v{version.version}",
                detail={'id': version.id, 'version': version.version, 'is_published': new_published, 'action': action_label},
                ip_address=get_client_ip(request),
            )

    return JsonResponse({
        'code': 0,
        'message': f"版本{'已发布' if new_published else '已取消发布'}",
        'data': DeviceVersionSerializer(version).data,
    })


# ──────────────────────────────────────────────
# 用户端接口：无需管理员认证，供用户端网站调用
# ──────────────────────────────────────────────

@require_http_methods(["GET"])
def latest_published_version_view(request):
    """获取最新已发布版本（用户端版本检测用）"""
    try:
        latest = DeviceVersion.objects.filter(is_published=True).order_by('-created_at').first()
    except Exception as e:
        logger.error(f"查询最新已发布版本失败: {e}")
        return JsonResponse({'code': 500, 'message': '服务器错误'}, status=500)

    if not latest:
        return JsonResponse({
            'code': 0,
            'data': None,
            'message': '暂无已发布版本',
        })

    serializer = DeviceVersionSerializer(latest)
    return JsonResponse({
        'code': 0,
        'data': serializer.data,
    })
