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
)
from django.utils import timezone
from django.db import IntegrityError, transaction

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 通用工具
# ──────────────────────────────────────────────


def _json_response(code=0, message='ok', data=None, status=200):
    """构造标准 API 响应"""
    return JsonResponse({
        'code': code,
        'message': message,
        'data': data,
    }, status=status)


def _build_admin_user_data(admin_user: AdminUser) -> dict:
    """从 AdminUser 构建返回给前端的数据字典"""
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'role_label': ROLE_LABEL_MAP.get(admin_user.role, ''),
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }


# ──────────────────────────────────────────────
# 认证视图
# ──────────────────────────────────────────────


@ensure_csrf_cookie
def login_view(request):
    """用户登录 - GET 获取 CSRF Cookie，POST 执行登录"""
    if request.method == 'GET':
        return _json_response(data={'csrf_required': True})

    if request.method != 'POST':
        return _json_response(405, '不支持的请求方法', status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误', status=400)

    username = body.get('username', '').strip()
    password = body.get('password', '')

    if not username or not password:
        return _json_response(400, '用户名和密码不能为空', status=400)

    admin_user = authenticate(request, username=username, password=password)

    if admin_user is None:
        return _json_response(401, '用户名或密码错误', status=401)

    # 将管理员身份信息写入 Session（供 AdminAuthMiddleware 读取）
    request.session['admin_user'] = {
        'username': admin_user.username,
        'role': admin_user.role,
        'user_id': admin_user.user_id,
    }
    request.session.save()

    ip = get_client_ip(request)
    logger.info(
        '管理员登录成功 | username=%s role=%s ip=%s',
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
    """用户登出"""
    if request.admin_user:
        ip = get_client_ip(request)
        logger.info(
            '管理员登出 | username=%s role=%s ip=%s',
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
    """获取当前登录管理员信息"""
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return _json_response(401, '未登录', status=401)

    data = _build_admin_user_data(admin_user)

    # 如果是数据库管理员，附带 User 的额外信息
    if admin_user.user_id:
        try:
            user = User.objects.get(id=admin_user.user_id)
            data['id'] = user.id
            data['phone'] = user.phone
            data['username'] = user.username
            # 通过 phone 反推真实归属的设备（应用层纠正 devices.user_id 错乱）
            data['devices'] = DeviceDetailSerializer(
                user.real_devices, many=True
            ).data
        except User.DoesNotExist:
            pass
    else:
        # 超级管理员没有对应的 User 记录，补充基础字段
        data['id'] = None
        data['phone'] = ''
        data['devices'] = []

    return _json_response(data=data)


# ──────────────────────────────────────────────
# 用户管理视图
# ──────────────────────────────────────────────


@require_http_methods(['GET'])
@require_admin
def user_list_view(request):
    """获取用户列表（含设备简要信息），支持分页"""
    # 参数健壮性：防止 page=abc 等非法值导致 500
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

    # 列表与所有衍生数据（搜索/筛选/导出）始终不展示超级管理员账号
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

    # 批量预取：通过 phone 字段一次性查出所有相关设备，避免 N+1 查询
    # 注意：不能用 prefetch_related('devices')，因设备归属以 phone 为准而非外键
    phones = [u.phone for u in page_queryset if u.phone]
    devices_by_phone: dict = {p: [] for p in phones}
    if phones:
        for device in Device.objects.filter(phone__in=phones):
            devices_by_phone.setdefault(device.phone, []).append(device)
    for user in page_queryset:
        user._prefetched_real_devices = devices_by_phone.get(user.phone, [])

    serializer = UserListSerializer(page_queryset, many=True)

    # KPI 概览（从全集计算，与当前筛选条件不绑定，确保 KPI 全局稳定）
    # 排除超管后：全量管理员数 / 全量设备数 / 全量在线设备数
    admin_count = User.objects.filter(role=ROLE_ADMIN).count()
    device_total = Device.objects.count()
    device_online = Device.objects.filter(status='online').count()
    online_rate = round((device_online / device_total) * 100) if device_total else 0

    # 写操作日志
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
    """获取单个用户详情（含完整设备信息）"""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '用户不存在', status=404)

    # 超级管理员账号在任何用户详情入口下均不可见
    if user.role == ROLE_SUPER_ADMIN:
        return _json_response(404, '用户不存在', status=404)

    # 预取该用户的所有设备，避免 UserDetailSerializer.to_representation
    # 调用 instance.real_devices 时逐个查库的 N+1 问题
    if user.phone:
        user._prefetched_real_devices = list(Device.objects.filter(phone=user.phone))
    else:
        user._prefetched_real_devices = []

    serializer = UserDetailSerializer(user)

    # 写操作日志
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
    """修改用户角色（仅超级管理员）"""
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误', status=400)

    serializer = UserRoleUpdateSerializer(data=body)
    if not serializer.is_valid():
        return _json_response(400, '角色值无效', status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '用户不存在', status=404)

    # 超级管理员角色仅来源于 settings.SUPER_ADMINS 硬编码，禁止通过接口写入
    if user.role == ROLE_SUPER_ADMIN:
        logger.warning(
            '尝试修改超级管理员角色被拒绝 | operator=%s target_user_id=%s',
            request.admin_user.username, user.id,
        )
        return _json_response(403, '权限不足：超级管理员角色不可修改', status=403)

    # 防止超级管理员误将自己降级（数据库管理员用户）
    operator = getattr(request, 'admin_user', None)
    if operator and operator.user_id and operator.user_id == user.id:
        return _json_response(400, '不允许修改自己的角色', status=400)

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
        '用户角色变更 | operator=%s target_user_id=%s old_role=%s new_role=%s ip=%s',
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


# ──────────────────────────────────────────────
# 设备 CRUD 视图
# ──────────────────────────────────────────────


def _get_target_user_or_404(user_id):
    """获取目标用户，超级管理员账号不允许被操作设备"""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None, _json_response(404, '用户不存在', status=404)
    if user.role == ROLE_SUPER_ADMIN:
        return None, _json_response(404, '用户不存在', status=404)
    return user, None


@csrf_exempt
@require_http_methods(['POST'])
@require_admin
def user_device_create_view(request, user_id):
    """为指定用户添加设备"""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误', status=400)

    serializer = DeviceCreateSerializer(data=body)
    if not serializer.is_valid():
        # 取第一条错误信息向上抛
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'参数错误：{msg}', status=400)
    data = serializer.validated_data

    now = timezone.now()
    try:
        # nested atomic + savepoint：IntegrityError 只回滚内部块，不影响外部 session 事务
        with transaction.atomic():
            device = Device.objects.create(
                user=target_user,
                user_id=target_user.id,
                phone=target_user.phone or '',  # 修复 user_id 错乱：同步写入 phone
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
        logger.warning('设备创建唯一性冲突 | user_id=%s mac=%s err=%s', target_user.id, data['mac'], e)
        return _json_response(400, '该 MAC 地址已存在', status=400)

    ip = get_client_ip(request)
    logger.info(
        '设备添加 | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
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
    """修改指定用户的设备信息（设备必须归属该用户）"""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误', status=400)

    serializer = DeviceUpdateSerializer(data=body, partial=True)
    if not serializer.is_valid():
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'参数错误：{msg}', status=400)
    data = serializer.validated_data

    # 限定只能修改归属该用户的设备（用 phone 反推真实归属）
    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, '设备不存在或不属于该用户', status=404)

    # 应用层纠正：同步更新 user_id 字段（修复历史数据错乱）
    update_fields = []
    for field, value in data.items():
        setattr(device, field, value)
        update_fields.append(field)
    if update_fields:
        device.user_id = target_user.id
        device.updated_at = timezone.now()
        update_fields = list(set(update_fields + ['user_id', 'updated_at']))
        try:
            # nested atomic + savepoint：IntegrityError 只回滚内部块
            with transaction.atomic():
                device.save(update_fields=update_fields)
        except IntegrityError:
            return _json_response(400, '该 MAC 地址已被其他设备占用', status=400)

    ip = get_client_ip(request)
    logger.info(
        '设备更新 | operator=%s target_user_id=%s device_id=%s fields=%s ip=%s',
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
    """删除指定用户的设备（设备必须归属该用户）"""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    # 限定只能删除归属该用户的设备（用 phone 反推真实归属）
    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, '设备不存在或不属于该用户', status=404)

    snapshot = {
        'device_id': device.id,
        'mac': device.mac,
        'device_name': device.device_name,
    }
    device.delete()

    ip = get_client_ip(request)
    logger.info(
        '设备删除 | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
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
