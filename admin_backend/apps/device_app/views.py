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
    """Get all versions list."""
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
    """Add a new version."""
    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': 'Invalid request body format'}, status=400)

    serializer = DeviceVersionSerializer(data=body)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': 'Parameter validation failed',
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
        'message': 'Version added successfully',
        'data': DeviceVersionSerializer(version).data,
    }, status=201)


@require_admin
@require_http_methods(["PUT"])
def version_update_view(request, version_id):
    """Update version info."""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': 'Version does not exist'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': 'Invalid request body format'}, status=400)

    serializer = DeviceVersionSerializer(version, data=body, partial=True)
    if not serializer.is_valid():
        return JsonResponse({
            'code': 400,
            'message': 'Parameter validation failed',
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
        'message': 'Version updated successfully',
        'data': DeviceVersionSerializer(updated).data,
    })


@require_admin
@require_http_methods(["DELETE"])
def version_delete_view(request, version_id):
    """Delete a version."""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': 'Version does not exist'}, status=404)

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

    return JsonResponse({'code': 0, 'message': 'Version deleted'})


@require_admin
@require_http_methods(["PUT"])
def version_toggle_publish_view(request, version_id):
    """Toggle version publish / unpublish (transaction-protected)."""
    try:
        version = DeviceVersion.objects.get(id=version_id)
    except DeviceVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': 'Version does not exist'}, status=404)

    try:
        body = json.loads(request.body.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'code': 400, 'message': 'Invalid request body format'}, status=400)

    new_published = body.get('is_published')
    if new_published is None or not isinstance(new_published, bool):
        return JsonResponse({'code': 400, 'message': 'is_published must be a boolean'}, status=400)

    # Transaction protection: ensure state toggle and log write are atomic.
    with transaction.atomic():
        version.is_published = new_published
        version.save(update_fields=['is_published', 'updated_at'])

        admin_user = getattr(request, 'admin_user', None)
        if admin_user:
            action = OPERATION_UPDATE_VERSION
            action_label = 'publish' if new_published else 'unpublish'
            write_operation_log(
                operator_username=admin_user.username,
                operation=action,
                target=f"v{version.version}",
                detail={'id': version.id, 'version': version.version, 'is_published': new_published, 'action': action_label},
                ip_address=get_client_ip(request),
            )

    return JsonResponse({
        'code': 0,
        'message': f"Version {'published' if new_published else 'unpublished'}",
        'data': DeviceVersionSerializer(version).data,
    })


# ==========================================================================
# Public endpoint: no admin required; used by the user-side website to query versions.
# ==========================================================================

@require_http_methods(["GET"])
def latest_published_version_view(request):
    """Get the latest published version (used by user-side version check)."""
    try:
        latest = DeviceVersion.objects.filter(is_published=True).order_by('-created_at').first()
    except Exception as e:
        logger.error(f"Query latest published version failed: {e}")
        return JsonResponse({'code': 500, 'message': 'Server error'}, status=500)

    if not latest:
        return JsonResponse({
            'code': 0,
            'data': None,
            'message': 'No published version yet',
        })

    serializer = DeviceVersionSerializer(latest)
    return JsonResponse({
        'code': 0,
        'data': serializer.data,
    })
