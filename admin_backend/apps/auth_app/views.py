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

# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€
# 閫氱敤宸ュ叿
# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€


def _json_response(code=0, message='ok', data=None, status=200):
    """鏋勯€犳爣鍑?API 鍝嶅簲"""
    return JsonResponse({
        'code': code,
        'message': message,
        'data': data,
    }, status=status)


def _build_admin_user_data(admin_user: AdminUser) -> dict:
    """浠?AdminUser 鏋勫缓杩斿洖缁欏墠绔殑鏁版嵁瀛楀吀"""
    return {
        'username': admin_user.username,
        'role': admin_user.role,
        'role_label': ROLE_LABEL_MAP.get(admin_user.role, ''),
        'is_superadmin': admin_user.is_superadmin,
        'can_manage_admins': admin_user.can_manage_admins,
    }


# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€
# 璁よ瘉瑙嗗浘
# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€


@ensure_csrf_cookie
def login_view(request):
    """鐢ㄦ埛鐧诲綍 - GET 鑾峰彇 CSRF Cookie锛孭OST 鎵ц鐧诲綍"""
    if request.method == 'GET':
        return _json_response(data={'csrf_required': True})

    if request.method != 'POST':
        return _json_response(405, '涓嶆敮鎸佺殑璇锋眰鏂规硶', status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '璇锋眰鏁版嵁鏍煎紡閿欒', status=400)

    username = body.get('username', '').strip()
    password = body.get('password', '')

    if not username or not password:
        return _json_response(400, '鐢ㄦ埛鍚嶅拰瀵嗙爜涓嶈兘涓虹┖', status=400)

    admin_user = authenticate(request, username=username, password=password)

    if admin_user is None:
        return _json_response(401, '鐢ㄦ埛鍚嶆垨瀵嗙爜閿欒', status=401)

    # 灏嗙鐞嗗憳韬唤淇℃伅鍐欏叆 Session锛堜緵 AdminAuthMiddleware 璇诲彇锛?    request.session['admin_user'] = {
        'username': admin_user.username,
        'role': admin_user.role,
        'user_id': admin_user.user_id,
    }
    request.session.save()

    ip = get_client_ip(request)
    logger.info(
        '绠＄悊鍛樼櫥褰曟垚鍔?| username=%s role=%s ip=%s',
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
    """鐢ㄦ埛鐧诲嚭"""
    if request.admin_user:
        ip = get_client_ip(request)
        logger.info(
            '绠＄悊鍛樼櫥鍑?| username=%s role=%s ip=%s',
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
    """鑾峰彇褰撳墠鐧诲綍绠＄悊鍛樹俊鎭?""
    admin_user = getattr(request, 'admin_user', None)
    if not admin_user:
        return _json_response(401, '鏈櫥褰?, status=401)

    data = _build_admin_user_data(admin_user)

    # 濡傛灉鏄暟鎹簱绠＄悊鍛橈紝闄勫甫 User 鐨勯澶栦俊鎭?    if admin_user.user_id:
        try:
            user = User.objects.get(id=admin_user.user_id)
            data['id'] = user.id
            data['phone'] = user.phone
            data['username'] = user.username
            # 閫氳繃 phone 鍙嶆帹鐪熷疄褰掑睘鐨勮澶囷紙搴旂敤灞傜籂姝?devices.user_id 閿欎贡锛?            data['devices'] = DeviceDetailSerializer(
                user.real_devices, many=True
            ).data
        except User.DoesNotExist:
            pass
    else:
        # 瓒呯骇绠＄悊鍛樻病鏈夊搴旂殑 User 璁板綍锛岃ˉ鍏呭熀纭€瀛楁
        data['id'] = None
        data['phone'] = ''
        data['devices'] = []

    return _json_response(data=data)


# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€
# 鐢ㄦ埛绠＄悊瑙嗗浘
# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€


@require_http_methods(['GET'])
@require_admin
def user_list_view(request):
    """鑾峰彇鐢ㄦ埛鍒楄〃锛堝惈璁惧绠€瑕佷俊鎭級锛屾敮鎸佸垎椤?""
    # 鍙傛暟鍋ュ．鎬э細闃叉 page=abc 绛夐潪娉曞€煎鑷?500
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

    # 鍒楄〃涓庢墍鏈夎鐢熸暟鎹紙鎼滅储/绛涢€?瀵煎嚭锛夊缁堜笉灞曠ず瓒呯骇绠＄悊鍛樿处鍙?    queryset = User.objects.exclude(role=ROLE_SUPER_ADMIN)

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

    # 鎵归噺棰勫彇锛氶€氳繃 phone 瀛楁涓€娆℃€ф煡鍑烘墍鏈夌浉鍏宠澶囷紝閬垮厤 N+1 鏌ヨ
    # 娉ㄦ剰锛氫笉鑳界敤 prefetch_related('devices')锛屽洜璁惧褰掑睘浠?phone 涓哄噯鑰岄潪澶栭敭
    phones = [u.phone for u in page_queryset if u.phone]
    devices_by_phone: dict = {p: [] for p in phones}
    if phones:
        for device in Device.objects.filter(phone__in=phones):
            devices_by_phone.setdefault(device.phone, []).append(device)
    for user in page_queryset:
        user._prefetched_real_devices = devices_by_phone.get(user.phone, [])

    serializer = UserListSerializer(page_queryset, many=True)

    # KPI 姒傝锛堜粠鍏ㄩ泦璁＄畻锛屼笌褰撳墠绛涢€夋潯浠朵笉缁戝畾锛岀‘淇?KPI 鍏ㄥ眬绋冲畾锛?    # 鎺掗櫎瓒呯鍚庯細鍏ㄩ噺绠＄悊鍛樻暟 / 鍏ㄩ噺璁惧鏁?/ 鍏ㄩ噺鍦ㄧ嚎璁惧鏁?    admin_count = User.objects.filter(role=ROLE_ADMIN).count()
    device_total = Device.objects.count()
    device_online = Device.objects.filter(status='online').count()
    online_rate = round((device_online / device_total) * 100) if device_total else 0

    # 鍐欐搷浣滄棩蹇?    admin_user = getattr(request, 'admin_user', None)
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
    """鑾峰彇鍗曚釜鐢ㄦ埛璇︽儏锛堝惈瀹屾暣璁惧淇℃伅锛?""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '鐢ㄦ埛涓嶅瓨鍦?, status=404)

    # 瓒呯骇绠＄悊鍛樿处鍙峰湪浠讳綍鐢ㄦ埛璇︽儏鍏ュ彛涓嬪潎涓嶅彲瑙?    if user.role == ROLE_SUPER_ADMIN:
        return _json_response(404, '鐢ㄦ埛涓嶅瓨鍦?, status=404)

    # 棰勫彇璇ョ敤鎴风殑鎵€鏈夎澶囷紝閬垮厤 UserDetailSerializer.to_representation
    # 璋冪敤 instance.real_devices 鏃堕€愪釜鏌ュ簱鐨?N+1 闂
    if user.phone:
        user._prefetched_real_devices = list(Device.objects.filter(phone=user.phone))
    else:
        user._prefetched_real_devices = []

    serializer = UserDetailSerializer(user)

    # 鍐欐搷浣滄棩蹇?    admin_user = getattr(request, 'admin_user', None)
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
    """淇敼鐢ㄦ埛瑙掕壊锛堜粎瓒呯骇绠＄悊鍛橈級"""
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '璇锋眰鏁版嵁鏍煎紡閿欒', status=400)

    serializer = UserRoleUpdateSerializer(data=body)
    if not serializer.is_valid():
        return _json_response(400, '瑙掕壊鍊兼棤鏁?, status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '鐢ㄦ埛涓嶅瓨鍦?, status=404)

    # 瓒呯骇绠＄悊鍛樿鑹蹭粎鏉ユ簮浜?settings.SUPER_ADMINS 纭紪鐮侊紝绂佹閫氳繃鎺ュ彛鍐欏叆
    if user.role == ROLE_SUPER_ADMIN:
        logger.warning(
            '灏濊瘯淇敼瓒呯骇绠＄悊鍛樿鑹茶鎷掔粷 | operator=%s target_user_id=%s',
            request.admin_user.username, user.id,
        )
        return _json_response(403, '鏉冮檺涓嶈冻锛氳秴绾х鐞嗗憳瑙掕壊涓嶅彲淇敼', status=403)

    # 闃叉瓒呯骇绠＄悊鍛樿灏嗚嚜宸遍檷绾э紙鏁版嵁搴撶鐞嗗憳鐢ㄦ埛锛?    operator = getattr(request, 'admin_user', None)
    if operator and operator.user_id and operator.user_id == user.id:
        return _json_response(400, '涓嶅厑璁镐慨鏀硅嚜宸辩殑瑙掕壊', status=400)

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
        '鐢ㄦ埛瑙掕壊鍙樻洿 | operator=%s target_user_id=%s old_role=%s new_role=%s ip=%s',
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


# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€
# 璁惧 CRUD 瑙嗗浘
# 鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€鈹€


def _get_target_user_or_404(user_id):
    """鑾峰彇鐩爣鐢ㄦ埛锛岃秴绾х鐞嗗憳璐﹀彿涓嶅厑璁歌鎿嶄綔璁惧"""
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None, _json_response(404, '鐢ㄦ埛涓嶅瓨鍦?, status=404)
    if user.role == ROLE_SUPER_ADMIN:
        return None, _json_response(404, '鐢ㄦ埛涓嶅瓨鍦?, status=404)
    return user, None


@csrf_exempt
@require_http_methods(['POST'])
@require_admin
def user_device_create_view(request, user_id):
    """涓烘寚瀹氱敤鎴锋坊鍔犺澶?""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '璇锋眰鏁版嵁鏍煎紡閿欒', status=400)

    serializer = DeviceCreateSerializer(data=body)
    if not serializer.is_valid():
        # 鍙栫涓€鏉￠敊璇俊鎭悜涓婃姏
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'鍙傛暟閿欒锛歿msg}', status=400)
    data = serializer.validated_data

    now = timezone.now()
    try:
        # nested atomic + savepoint锛欼ntegrityError 鍙洖婊氬唴閮ㄥ潡锛屼笉褰卞搷澶栭儴 session 浜嬪姟
        with transaction.atomic():
            device = Device.objects.create(
                user=target_user,
                user_id=target_user.id,
                phone=target_user.phone or '',  # 淇 user_id 閿欎贡锛氬悓姝ュ啓鍏?phone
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
        logger.warning('璁惧鍒涘缓鍞竴鎬у啿绐?| user_id=%s mac=%s err=%s', target_user.id, data['mac'], e)
        return _json_response(400, '璇?MAC 鍦板潃宸插瓨鍦?, status=400)

    ip = get_client_ip(request)
    logger.info(
        '璁惧娣诲姞 | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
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
    """淇敼鎸囧畾鐢ㄦ埛鐨勮澶囦俊鎭紙璁惧蹇呴』褰掑睘璇ョ敤鎴凤級"""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '璇锋眰鏁版嵁鏍煎紡閿欒', status=400)

    serializer = DeviceUpdateSerializer(data=body, partial=True)
    if not serializer.is_valid():
        first_err = next(iter(serializer.errors.values()))
        msg = first_err[0] if isinstance(first_err, list) and first_err else str(first_err)
        return _json_response(400, f'鍙傛暟閿欒锛歿msg}', status=400)
    data = serializer.validated_data

    # 闄愬畾鍙兘淇敼褰掑睘璇ョ敤鎴风殑璁惧锛堢敤 phone 鍙嶆帹鐪熷疄褰掑睘锛?    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, '璁惧涓嶅瓨鍦ㄦ垨涓嶅睘浜庤鐢ㄦ埛', status=404)

    # 搴旂敤灞傜籂姝ｏ細鍚屾鏇存柊 user_id 瀛楁锛堜慨澶嶅巻鍙叉暟鎹敊涔憋級
    update_fields = []
    for field, value in data.items():
        setattr(device, field, value)
        update_fields.append(field)
    if update_fields:
        device.user_id = target_user.id
        device.updated_at = timezone.now()
        update_fields = list(set(update_fields + ['user_id', 'updated_at']))
        try:
            # nested atomic + savepoint锛欼ntegrityError 鍙洖婊氬唴閮ㄥ潡
            with transaction.atomic():
                device.save(update_fields=update_fields)
        except IntegrityError:
            return _json_response(400, '璇?MAC 鍦板潃宸茶鍏朵粬璁惧鍗犵敤', status=400)

    ip = get_client_ip(request)
    logger.info(
        '璁惧鏇存柊 | operator=%s target_user_id=%s device_id=%s fields=%s ip=%s',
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
    """鍒犻櫎鎸囧畾鐢ㄦ埛鐨勮澶囷紙璁惧蹇呴』褰掑睘璇ョ敤鎴凤級"""
    target_user, err = _get_target_user_or_404(user_id)
    if err:
        return err

    # 闄愬畾鍙兘鍒犻櫎褰掑睘璇ョ敤鎴风殑璁惧锛堢敤 phone 鍙嶆帹鐪熷疄褰掑睘锛?    device = Device.objects.filter(id=device_id, phone=target_user.phone).first()
    if not device:
        return _json_response(404, '璁惧涓嶅瓨鍦ㄦ垨涓嶅睘浜庤鐢ㄦ埛', status=404)

    snapshot = {
        'device_id': device.id,
        'mac': device.mac,
        'device_name': device.device_name,
    }
    device.delete()

    ip = get_client_ip(request)
    logger.info(
        '璁惧鍒犻櫎 | operator=%s target_user_id=%s device_id=%s mac=%s ip=%s',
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
