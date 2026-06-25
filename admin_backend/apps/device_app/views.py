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
    """鑾峰彇鎵€鏈夌増鏈垪琛?""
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
    """娣诲姞鏂扮増鏈?""
    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '璇锋眰浣撴牸寮忛敊璇?}, status=400)

    serializer = DeviceVersionSerializer(data=body)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '鍙傛暟鏍￠獙澶辫触',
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
        'message': '鐗堟湰娣诲姞鎴愬姛',
        'data': DeviceVersionSerializer(version).data,
    }, status=201)


@require_admin
@require_http_methods(["PUT"])
def version_update_view(request, version_id):
    """鏇存柊鐗堟湰淇℃伅"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '鐗堟湰涓嶅瓨鍦?}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '璇锋眰浣撴牸寮忛敊璇?}, status=400)

    serializer = DeviceVersionSerializer(version, data=body, partial=True)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': '鍙傛暟鏍￠獙澶辫触',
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
        'message': '鐗堟湰鏇存柊鎴愬姛',
        'data': DeviceVersionSerializer(updated).data,
    })


@require_admin
@require_http_methods(["DELETE"])
def version_delete_view(request, version_id):
    """鍒犻櫎鐗堟湰"""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '鐗堟湰涓嶅瓨鍦?}, status=404)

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

    return JsonResponse({'code': 0, 'message': '鐗堟湰宸插垹闄?})


@require_admin
@require_http_methods(["PUT"])
def version_toggle_publish_view(request, version_id):
    """鍒囨崲鐗堟湰鍙戝竷/鍙栨秷鍙戝竷鐘舵€侊紙浜嬪姟淇濇姢锛?""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '鐗堟湰涓嶅瓨鍦?}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': '璇锋眰浣撴牸寮忛敊璇?}, status=400)

    new_published = body.get('is_published')
    if new_published is None or not isinstance(new_published, bool):
        return JsonResponse({'code': 400, 'message': 'is_published 瀛楁蹇呴』涓哄竷灏斿€?}, status=400)

    # 浜嬪姟淇濇姢锛氱‘淇濈姸鎬佸垏鎹笌鏃ュ織鍐欏叆鍘熷瓙鎬?    with transaction.atomic():
        version.is_published = new_published
        version.save(update_fields=['is_published', 'updated_at'])

        admin_user = getattr(request, 'admin_user', None)
        if admin_user:
            action = OPERATION_UPDATE_VERSION
            action_label = '鍙戝竷' if new_published else '鍙栨秷鍙戝竷'
            write_operation_log(
                operator_username=admin_user.username,
                operation=action,
                target=f"v{version.version}",
                detail={'id': version.id, 'version': version.version, 'is_published': new_published, 'action': action_label},
                ip_address=get_client_ip(request),
            )

    return JsonResponse({
        'code': 0,
        'message': f"鐗堟湰{'宸插彂甯? if new_published else '宸插彇娑堝彂甯?}",
        'data': DeviceVersionSerializer(version).data,
    })


# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€
# 鐢ㄦ埛绔帴鍙ｏ細鏃犻渶绠＄悊鍛樿璇侊紝渚涚敤鎴风缃戠珯璋冪敤
# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€

@require_http_methods(["GET"])
def latest_published_version_view(request):
    """鑾峰彇鏈€鏂板凡鍙戝竷鐗堟湰锛堢敤鎴风鐗堟湰妫€娴嬬敤锛?""
    try:
        latest = DeviceVersion.objects.filter(is_published=True).order_by('-created_at').first()
    except Exception as e:
        logger.error(f"鏌ヨ鏈€鏂板凡鍙戝竷鐗堟湰澶辫触: {e}")
        return JsonResponse({'code': 500, 'message': '鏈嶅姟鍣ㄩ敊璇?}, status=500)

    if not latest:
        return JsonResponse({
            'code': 0,
            'data': None,
            'message': '鏆傛棤宸插彂甯冪増鏈?,
        })

    serializer = DeviceVersionSerializer(latest)
    return JsonResponse({
        'code': 0,
        'data': serializer.data,
    })
