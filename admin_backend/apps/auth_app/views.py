# apps/auth_app/views.py
import json
import logging

from django.contrib.auth import authenticate
from django.db import models
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from apps.common.constants import ROLE_LABEL_MAP, ROLE_SUPER_ADMIN, ROLE_ADMIN, OPERATION_LOGIN, OPERATION_LOGOUT
from apps.common.utils import get_client_ip, write_operation_log
from apps.auth_app.backends import AdminUser
from apps.auth_app.models import User, Device
from apps.auth_app.permissions import require_admin, require_superadmin
from apps.auth_app.serializers import (
    UserListSerializer,
    UserDetailSerializer,
    UserRoleUpdateSerializer,
    DeviceDetailSerializer,
    DeviceCreateSerializer,
    DeviceUpdateSerializer,
    DevicePhoneUpdateSerializer,
)
from django.utils import timezone
from django.db import IntegrityError, transaction

from apps.auth_app.device_client import update_device_phone
from apps.auth_app.redis_phone_queue import enqueue_phone_update

logger = logging.getLogger(__name__)


# ==========================================================================
# Common utilities
# ==========================================================================


def _json_response(code=0, message='ok', data=None, status=200):
    """Build a standard API response."""
    return JsonResponse({
        'code': code,
        'message': message,
        'data': data,
    }, status=status)


def _build_admin_user_data(admin_user: AdminUser) -> dict:
    """Build the data dict returned to the frontend from an AdminUser."""
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'role_label': ROLE_LABEL_MAP.get(admin_user.role, ''),
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }


# ==========================================================================
# Authentication views
# ==========================================================================


@ensure_csrf_cookie
def login_view(request):
    """User login. GET retrieves CSRF cookie, POST performs the login."""
    if request.method == 'GET':
        return _json_response(data={'csrf_required': True})

    if request.method != 'POST':
        return _json_response(405, 'Unsupported request method', status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    username = body.get('username', '').strip()
    password = body.get('password', '')

    if not username or not password:
        return _json_response(400, 'Username and password are required', status=400)

    admin_user = authenticate(request, username=username, password=password)

    if admin_user is None:
        return _json_response(401, 'Username or password is incorrect', status=401)

    # Write admin identity to Session (consumed by AdminAuthMiddleware).
    request.session['admin_user'] = {
        'username': admin_user.username,
        'role': admin_user.role,
        'user_id': admin_user.user_id,
    }
    request.session.save()

    ip = get_client_ip(request)
    logger.info(
        'Admin login success | username=%s role=%s ip=%s',
        admin_user.username, admin_user.role, ip,
    )
    write_operation_log(
        operator_username=admin_user.username,
        operation=OPERATION_LOGIN,
        ip_address=ip,
    )

    return _json_response(data=_build_admin_user_data(admin_user))


@require_http_methods(['POST'])
def logout_view(request):
    """User logout."""
    if request.admin_user:
        ip = get_client_ip(request)
        logger.info(
            'Admin logout | username=%s role=%s ip=%s',
            request.admin_user.username, request.admin_user.role, ip,
        )
        write_operation_log(
            operator_username=request.admin_user.username,
            operation=OPERATION_LOGOUT,
            ip_address=ip,
        )
    request.session.flush()
    return _json_response()


@require_http_methods(['GET'])
def me_view(request):
    """Return the currently logged-in admin's information."""
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return _json_response(401, 'Not logged in', status=401)

    data = _build_admin_user_data(admin_user)

    # If this admin is a database user, attach the User's extra fields.
    if admin_user.user_id:
        try:
            user = User.objects.get(id=admin_user.user_id)
            data['id'] = user.id
            data['phone'] = user.phone
            data['username'] = user.username
            # Look up devices actually owned by this user via the phone field
            # (the app layer sidesteps the broken devices.user_id).
            data['devices'] = DeviceDetailSerializer(
                user.real_devices, many=True
            ).data
        except User.DoesNotExist:
            pass
    else:
        # Super admin has no User row; fill in placeholder base fields.
        data['id'] = None
        data['phone'] = ''
        data['devices'] = []

    return _json_response(data=data)


# ==========================================================================
# User management views
# ==========================================================================


@require_http_methods(['GET'])
@require_admin
def user_list_view(request):
    """Return the user list (with brief device info), supports pagination."""
    # Defensive parsing: prevent non-numeric page=abc from raising 500.
    try:
        page = int(request.GET.get('page', 1))
    except (TypeError, ValueError):
        page = 1
    if page < 1:
        page = 1
    try:
        page_size = int(request.GET.get('page_size', 20))
    except (TypeError, ValueError):
        page_size = 20
    if page_size < 1:
        page_size = 20
    if page_size > 100:
        page_size = 100
    search = request.GET.get('search', '').strip()
    role = request.GET.get('role', '').strip()

    # List excludes super admin; super admin account is never displayed
    # regardless of search/role filter.
    queryset = User.objects.exclude(role=ROLE_SUPER_ADMIN)

    if search:
        queryset = queryset.filter(
            models.Q(username__icontains=search) | models.Q(phone__icontains=search)
        )
    if role and role != ROLE_SUPER_ADMIN:
        queryset = queryset.filter(role=role)

    total = queryset.count()
    total_pages = max(1, (total + page_size - 1) // page_size)

    start = (page - 1) * page_size
    end = start + page_size
    page_queryset = list(queryset[start:end])

    # Batch prefetch: resolve all related devices in one query via the phone
    # field, avoiding the N+1 problem.
    # Note: we cannot use prefetch_related('devices') because device
    # ownership is keyed by phone, not by FK.
    phones = [u.phone for u in page_queryset if u.phone]
    devices_by_phone: dict = {p: [] for p in phones}
    if phones:
        for device in Device.objects.filter(phone__in=phones):
            devices_by_phone.setdefault(device.phone, []).append(device)
    for user in page_queryset:
        user._prefetched_real_devices = devices_by_phone.get(user.phone, [])

    serializer = UserListSerializer(page_queryset, many=True)

    # KPI summary (computed from the full set, independent of the current
    # filter so KPIs remain stable).
    # Excludes super admin: total admin count / total device count / online device count.
    admin_count = User.objects.filter(role=ROLE_ADMIN).count()
    device_total = Device.objects.count()
    device_online = Device.objects.filter(status='online').count()
    online_rate = round((device_online / device_total) * 100) if device_total else 0

    # Write operation log.
    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        from apps.common.constants import OPERATION_VIEW_USERS
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_VIEW_USERS,
            detail={'page': page, 'page_size': page_size, 'search': search, 'role': role},
            ip_address=get_client_ip(request),
        )

    return _json_response(data={
        'users': serializer.data,
        'total': total,
        'total_pages': total_pages,
        'page': page,
        'page_size': page_size,
        'kpi': {
            'total_users': total,
            'admin_count': admin_count,
            'device_total': device_total,
            'device_online': device_online,
            'online_rate': online_rate,
        },
    })

@require_http_methods(['GET'])
@require_admin
def user_detail_view(request, user_id):
    """Return a single user's detail (with full device info)."""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, 'User does not exist', status=404)

    # Super admin accounts are invisible on every user-detail entry point.
    if user.role == ROLE_SUPER_ADMIN:
        return _json_response(404, 'User does not exist', status=404)

    # Prefetch this user's devices to avoid the N+1 problem when
    # UserDetailSerializer.to_representation calls instance.real_devices.
    if user.phone:
        user._prefetched_real_devices = list(Device.objects.filter(phone=user.phone))
    else:
        user._prefetched_real_devices = []

    serializer = UserDetailSerializer(user)

    # Write operation log.
    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        from apps.common.constants import OPERATION_VIEW_USER_DETAIL
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_VIEW_USER_DETAIL,
            target=f'user_id={user.id}',
            detail={'username': user.username},
            ip_address=get_client_ip(request),
        )

    return _json_response(data=serializer.data)


@csrf_exempt
@require_http_methods(['PUT'])
@require_superadmin
def user_role_update_view(request, user_id):
    """Change a user's role (super admin only)."""
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    serializer = UserRoleUpdateSerializer(data=body)
    if not serializer.is_valid():
        return _json_response(400, 'Role value is invalid', status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, 'User does not exist', status=404)

    # Super admin role is fixed in settings.SUPER_ADMINS, not writable via the API.
    if user.role == ROLE_SUPER_ADMIN:
        logger.warning(
            'Attempted to modify super admin role was rejected | operator=%s target_user_id=%s',
            request.admin_user.username, user.id,
        )
        return _json_response(403, 'Insufficient permission: super admin role cannot be changed', status=403)

    # Prevent a super admin from demoting themselves (a database admin user).
    operator = getattr(request, 'admin_user', None)
    if operator and operator.user_id and operator.user_id == user.id:
        return _json_response(400, 'You are not allowed to change your own role', status=400)

    old_role = user.role
    new_role = serializer.validated_data['role']

    if old_role == new_role:
        return _json_response(data={
            'id': user.id,
            'phone': user.phone,
            'username': user.username,
            'role': user.role,
            'role_label': ROLE_LABEL_MAP.get(user.role, ''),
        })

    user.role = new_role
    user.save(update_fields=['role'])

    ip = get_client_ip(request)
    logger.info(
        'User role change | operator=%s target_user_id=%s old_role=%s new_role=%s ip=%s',
        request.admin_user.username, user.id, old_role, new_role, ip,
    )
    from apps.common.constants import OPERATION_CHANGE_ROLE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_CHANGE_ROLE,
        target=f'user_id={user.id}',
        detail={'username': user.username, 'from': old_role, 'to': new_role},
        ip_address=ip,
    )

    return _json_response(data={
        'id': user.id,
        'phone': user.phone,
        'username': user.username,
        'role': user.role,
        'role_label': ROLE_LABEL_MAP.get(user.role, ''),
    })


# ==========================================================================
# Device CRUD views
# ==========================================================================


def _get_target_user_or_404(user_id):
    """Return the target user. Super admin accounts cannot be operated on."""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None, _json_response(404, 'User does not exist', status=404)
    if user.role == ROLE_SUPER_ADMIN:
        return None, _json_response(404, 'User does not exist', status=404)
    return user, None


@csrf_exempt
@require_http_methods(['POST'])
@require_admin
def user_device_create_view(request, user_id):
    """Add a device for the specified user."""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    serializer = DeviceCreateSerializer(data=body)
    if not serializer.is_valid():
        # Surface only the first error message to the client.
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'Invalid parameters: {msg}', status=400)
    data = serializer.validated_data

    now = timezone.now()
    try:
        # Nested atomic + savepoint: roll back only the inner block on
        # IntegrityError, leaving the outer session transaction untouched.
        with transaction.atomic():
            device = Device.objects.create(
                user=target_user,
                user_id=target_user.id,
                phone=target_user.phone or '',  # Compensate for the broken user_id: write phone in lockstep.
                device_name=data.get('device_name', ''),
                mac=data['mac'],
                hostname=data.get('hostname', ''),
                model=data.get('model', ''),
                firmware_version=data.get('firmware_version', ''),
                ip=data.get('ip', ''),
                ssid=data.get('ssid', ''),
                status=data.get('status', 'registered'),
                is_quant=data.get('is_quant', False),
                ttyd_enabled=data.get('ttyd_enabled', False),
                ttyd_port=data.get('ttyd_port', 7681),
                http_port=data.get('http_port', 80),
                heartbeat_interval_sec=data.get('heartbeat_interval_sec', 60),
                access_scope='lan',
                first_seen_at=now,
                last_seen_at=now,
                created_at=now,
                updated_at=now,
            )
    except IntegrityError as e:
        logger.warning('Device create uniqueness conflict | user_id=%s mac=%s err=%s', target_user.id, data['mac'], e)
        return _json_response(400, 'This MAC address already exists', status=400)

    ip = get_client_ip(request)
    logger.info(
        'Device added | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
        request.admin_user.username, target_user.id, device.id, device.mac, ip,
    )
    from apps.common.constants import OPERATION_ADD_DEVICE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_ADD_DEVICE,
        target=f'device_id={device.id}',
        detail={'user_id': target_user.id, 'username': target_user.username, 'mac': device.mac},
        ip_address=ip,
    )

    return _json_response(data=DeviceDetailSerializer(device).data, status=201)


@csrf_exempt
@require_http_methods(['PUT'])
@require_admin
def user_device_update_view(request, user_id, device_id):
    """Update the specified user's device info (device must belong to that user)."""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    serializer = DeviceUpdateSerializer(data=body, partial=True)
    if not serializer.is_valid():
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'Invalid parameters: {msg}', status=400)
    data = serializer.validated_data

    # Only allow editing devices actually owned by this user (matched by phone).
    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, 'Device does not exist or does not belong to this user', status=404)

    # App-layer fix: synchronously update user_id too (repairing legacy data errors).
    update_fields = []
    for field, value in data.items():
        setattr(device, field, value)
        update_fields.append(field)
    if update_fields:
        device.user_id = target_user.id
        device.updated_at = timezone.now()
        update_fields = list(set(update_fields + ['user_id', 'updated_at']))
        try:
            # Nested atomic + savepoint: roll back only the inner block on IntegrityError.
            with transaction.atomic():
                device.save(update_fields=update_fields)
        except IntegrityError:
            return _json_response(400, 'This MAC address is already used by another device', status=400)

    ip = get_client_ip(request)
    logger.info(
        'Device updated | operator=%s target_user_id=%s device_id=%s fields=%s ip=%s',
        request.admin_user.username, target_user.id, device.id, list(data.keys()), ip,
    )
    from apps.common.constants import OPERATION_UPDATE_DEVICE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_UPDATE_DEVICE,
        target=f'device_id={device.id}',
        detail={'user_id': target_user.id, 'username': target_user.username, 'fields': list(data.keys())},
        ip_address=ip,
    )

    return _json_response(data=DeviceDetailSerializer(device).data)


@csrf_exempt
@require_http_methods(['DELETE'])
@require_admin
def user_device_delete_view(request, user_id, device_id):
    """Delete the specified user's device (device must belong to that user)."""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    # Only allow deleting devices actually owned by this user (matched by phone).
    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, 'Device does not exist or does not belong to this user', status=404)

    snapshot = {
        'device_id': device.id,
        'mac': device.mac,
        'device_name': device.device_name,
    }
    device.delete()

    ip = get_client_ip(request)
    logger.info(
        'Device deleted | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
        request.admin_user.username, target_user.id, snapshot['device_id'], snapshot['mac'], ip,
    )
    from apps.common.constants import OPERATION_DELETE_DEVICE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_DELETE_DEVICE,
        target=f'device_id={snapshot["device_id"]}',
        detail={'user_id': target_user.id, 'username': target_user.username, **snapshot},
        ip_address=ip,
    )

    return _json_response(data=snapshot)


# ==========================================================================
# Device phone update view
# ==========================================================================


@csrf_exempt
@require_http_methods(['PUT'])
@require_admin
def user_device_phone_update_view(request, user_id, device_id):
    """更新设备的归属手机号。

    流程：
      1. 校验 user / device / 归属关系（按 phone 归属判据）
      2. 校验入参 phone 格式
      3. 调设备端 POST /api/phone（Device.ip 优先，回退 mdns_host）
      4. 设备接受后（status: ok / unchanged），
         - 事务内更新 Device.phone = new_phone
         - 如果该 User 当前 phone 等于旧 phone，则同步更新 User.phone
      5. 写操作日志

    设备返回失败时，原样回传设备的 message + http 状态码（一般 422）。
    """
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    # 解析 body
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, 'Request body is not valid JSON', status=400)

    serializer = DevicePhoneUpdateSerializer(data=body)
    if not serializer.is_valid():
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'Invalid parameters: {msg}', status=400)
    new_phone = serializer.validated_data['phone']

    # 设备必须属于该用户（按 phone 归属判据）
    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, 'Device does not exist or does not belong to this user', status=404)

    # 解析设备可达地址：ip 优先，回退 mdns_host
    device_addr = (device.ip or '').strip() or (device.mdns_host or '').strip()
    if not device_addr:
        return _json_response(
            400,
            '设备缺少 IP/mDNS 地址，无法通知设备更新',
            status=400,
        )

    old_device_phone = device.phone or ''

    # 调设备端
    result = update_device_phone(
        device_ip=device_addr,
        mac=device.mac,
        new_phone=new_phone,
    )

    if not result.success:
        # 设备拒绝（HTTP 4xx/5xx，如 422 格式错误）→ 原样回传错误
        if result.status_code != 0:
            status = result.status_code if result.status_code in (400, 422) else 502
            return _json_response(
                status,
                f'设备拒绝更新: {result.message}',
                data={'device_status': result.device_status, 'device_http': result.status_code},
                status=status,
            )

        # 设备不可达（超时/连接错误，status_code == 0）→ 写入 Redis 队列
        logger.info(
            'Device unreachable, fallback to Redis queue | device_id=%s mac=%s new_phone=%s',
            device.id, device.mac, new_phone,
        )

        # 写入 Redis 队列（不更新 DB，等用户端推送设备成功后再写库）
        try:
            enqueue_phone_update(
                mac=device.mac,
                new_phone=new_phone,
                old_phone=old_device_phone,
                user_id=target_user.id,
                username=target_user.username or '',
                user_phone=target_user.phone or '',
                device_id=device.id,
                device_name=getattr(device, 'device_name', None) or getattr(device, 'name', None) or '',
            )
        except Exception as e:
            logger.error(
                'Redis enqueue failed | device_id=%s mac=%s err=%s',
                device.id, device.mac, e,
            )
            return _json_response(
                500,
                f'Redis 入队失败: {type(e).__name__}',
                status=500,
            )

        ip = get_client_ip(request)
        logger.info(
            'Device phone queued via Redis | operator=%s target_user_id=%s device_id=%s old=%s new=%s ip=%s',
            request.admin_user.username, target_user.id, device.id,
            old_device_phone, new_phone, ip,
        )
        from apps.common.constants import OPERATION_CHANGE_PHONE
        write_operation_log(
            operator_username=request.admin_user.username,
            operation=OPERATION_CHANGE_PHONE,
            target=f'device_id={device.id}',
            detail={
                'user_id': target_user.id,
                'username': target_user.username,
                'mac': device.mac,
                'old_phone': old_device_phone,
                'new_phone': new_phone,
                'device_status': 'queued',
                'note': 'Device unreachable, queued in Redis, DB not updated until confirmed',
            },
            ip_address=ip,
        )

        return _json_response(data={
            'old_phone': old_device_phone,
            'new_phone': new_phone,
            'device_status': 'queued',
            'unchanged': False,
            'queued': True,
            'message': '设备暂时不可达，更新已写入待推送队列，设备上线后将自动推送',
        })

    # 设备已接受 -> 事务内更新 PG
    try:
        with transaction.atomic():
            device.phone = new_phone
            device.updated_at = timezone.now()
            update_fields = ['phone', 'updated_at']
            # 应用层修复：同步刷新 user_id（与其他 view 一致）
            device.user_id = target_user.id
            update_fields = list(set(update_fields + ['user_id']))
            device.save(update_fields=update_fields)

    except Exception as e:
        logger.error(
            'DB update failed after device accepted phone change | device_id=%s new_phone=%s err=%s',
            device.id, new_phone, e,
        )
        return _json_response(
            500,
            f'设备已接受但数据库更新失败: {type(e).__name__}',
            status=500,
        )

    ip = get_client_ip(request)
    logger.info(
        'Device phone updated | operator=%s target_user_id=%s device_id=%s old=%s new=%s device_status=%s ip=%s',
        request.admin_user.username, target_user.id, device.id,
        old_device_phone, new_phone, result.device_status, ip,
    )
    from apps.common.constants import OPERATION_CHANGE_PHONE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_CHANGE_PHONE,
        target=f'device_id={device.id}',
        detail={
            'user_id': target_user.id,
            'username': target_user.username,
            'mac': device.mac,
            'old_phone': old_device_phone,
            'new_phone': new_phone,
            'device_status': result.device_status,
        },
        ip_address=ip,
    )

    return _json_response(data={
        'device': DeviceDetailSerializer(device).data,
        'old_phone': old_device_phone,
        'new_phone': new_phone,
        'device_status': result.device_status,
        'unchanged': result.unchanged,
        'user_phone': target_user.phone,
    })


# ==========================================================================
# Retry: 重新推送待处理的手机号更新到设备
# ==========================================================================


@csrf_exempt
@require_http_methods(['POST'])
@require_admin
def user_device_phone_retry_view(request, user_id, device_id):
    """重试推送待处理的手机号更新到设备。

    当之前设备不可达、更新已被写入 Redis 队列后，管理员可手动触发重试。
    如果设备此时可连接，则推送新手机号 → 更新 DB → 标记 Redis 为已确认。
    如果设备仍不可达，队列保留，可继续重试。
    """
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, 'Device does not exist or does not belong to this user', status=404)

    # 查询 Redis 中该设备的待处理更新
    pending_list = get_pending_updates(mac=device.mac)
    if not pending_list:
        return _json_response(404, '没有待处理的手机号更新', status=404)

    pending = pending_list[0]
    new_phone = pending['new_phone']
    old_device_phone = pending.get('old_phone', device.phone or '')

    # 解析设备可达地址
    device_addr = (device.ip or '').strip() or (device.mdns_host or '').strip()
    if not device_addr:
        return _json_response(400, '设备缺少 IP/mDNS 地址，无法通知设备更新', status=400)

    # 调设备端
    from apps.auth_app.device_client import update_device_phone
    result = update_device_phone(
        device_ip=device_addr,
        mac=device.mac,
        new_phone=new_phone,
    )

    if not result.success:
        if result.status_code != 0:
            return _json_response(
                502,
                f'设备拒绝更新: {result.message}',
                data={'device_status': result.device_status, 'device_http': result.status_code},
                status=502,
            )
        # 设备仍然不可达 → 保留队列，可继续重试
        return _json_response(
            504,
            '设备仍然不可达，请稍后重试',
            data={'device_status': 'unreachable', 'queued': True},
            status=504,
        )

    # 设备已接受 → 更新 DB
    from django.db import transaction
    try:
        with transaction.atomic():
            device.phone = new_phone
            device.updated_at = timezone.now()
            device.user_id = target_user.id
            device.save(update_fields=['phone', 'updated_at', 'user_id'])
    except Exception as e:
        logger.error(
            'DB update failed after retry | device_id=%s new_phone=%s err=%s',
            device.id, new_phone, e,
        )
        return _json_response(
            500,
            f'设备已接受但数据库更新失败: {type(e).__name__}',
            status=500,
        )

    # 标记 Redis 为已确认
    from apps.auth_app.redis_phone_queue import confirm_update
    try:
        confirm_update(pending['id'])
    except Exception as e:
        logger.error(
            'Redis confirm failed after retry DB update | device_id=%s update_id=%s err=%s',
            device.id, pending['id'], e,
        )

    ip = get_client_ip(request)
    logger.info(
        'Device phone retry succeeded | operator=%s target_user_id=%s device_id=%s old=%s new=%s ip=%s',
        request.admin_user.username, target_user.id, device.id,
        old_device_phone, new_phone, ip,
    )
    from apps.common.constants import OPERATION_CHANGE_PHONE
    write_operation_log(
        operator_username=request.admin_user.username,
        operation=OPERATION_CHANGE_PHONE,
        target=f'device_id={device.id}',
        detail={
            'user_id': target_user.id,
            'username': target_user.username,
            'mac': device.mac,
            'old_phone': old_device_phone,
            'new_phone': new_phone,
            'device_status': result.device_status,
            'note': 'Retry after queued',
        },
        ip_address=ip,
    )

    return _json_response(data={
        'device': DeviceDetailSerializer(device).data,
        'old_phone': old_device_phone,
        'new_phone': new_phone,
        'device_status': result.device_status,
        'unchanged': result.unchanged,
        'user_phone': target_user.phone,
    })
