# apps/auth_app/views.py
import json
import logging

from django.contrib.auth import authenticate
from django.db import models
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from apps.common.constants import ROLE_LABEL_MAP, ROLE_SUPER_ADMIN
from apps.common.utils import get_client_ip
from apps.auth_app.backends import AdminUser
from apps.auth_app.models import User, Device
from apps.auth_app.permissions import require_admin, require_superadmin
from apps.auth_app.serializers import (
    UserListSerializer,
    UserDetailSerializer,
    UserRoleUpdateSerializer,
    DeviceDetailSerializer,
)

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
        return _json_response(400, '请求数据格式错误')

    username = body.get('username', '').strip()
    password = body.get('password', '')

    if not username or not password:
        return _json_response(400, '用户名和密码不能为空')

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
            data['devices'] = DeviceDetailSerializer(
                Device.objects.filter(user=user), many=True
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
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    search = request.GET.get('search', '').strip()
    role = request.GET.get('role', '').strip()

    # 列表与所有衍生数据（搜索/筛选/导出）始终不展示超级管理员账号
    queryset = User.objects.exclude(role=ROLE_SUPER_ADMIN).prefetch_related('devices')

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
    page_queryset = queryset[start:end]

    serializer = UserListSerializer(page_queryset, many=True)
    return _json_response(data={
        'users': serializer.data,
        'total': total,
        'total_pages': total_pages,
        'page': page,
        'page_size': page_size,
    })


@require_http_methods(['GET'])
@require_admin
def user_detail_view(request, user_id):
    """获取单个用户详情（含完整设备信息）"""
    try:
        user = User.objects.prefetch_related('devices').get(id=user_id)
    except User.DoesNotExist:
        return _json_response(404, '用户不存在', status=404)

    # 超级管理员账号在任何用户详情入口下均不可见
    if user.role == ROLE_SUPER_ADMIN:
        return _json_response(404, '用户不存在', status=404)

    serializer = UserDetailSerializer(user)
    return _json_response(data=serializer.data)


@require_http_methods(['PUT'])
@require_superadmin
def user_role_update_view(request, user_id):
    """修改用户角色（仅超级管理员）"""
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, AttributeError):
        return _json_response(400, '请求数据格式错误')

    serializer = UserRoleUpdateSerializer(data=body)
    if not serializer.is_valid():
        return _json_response(400, '角色值无效')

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
        return _json_response(400, '不允许修改自己的角色')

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

    return _json_response(data={
        'id': user.id,
        'phone': user.phone,
        'username': user.username,
        'role': user.role,
        'role_label': ROLE_LABEL_MAP.get(user.role, ''),
    })
