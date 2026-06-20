# apps/expert_app/views.py
"""
专家系统视图（Phase 1：管理端 CRUD + 公开 catalog/detail/latest）。

Phase 1 不涉及：
  - storage.py / signing.py / 下载签名 URL
  - manifest 接口
  - download 接口
  - 上传 Policy / confirm-upload

这些接口留到 Phase 3 落地，本视图层先不挂载对应路由。
"""

import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.common.constants import (
    OPERATION_ARCHIVE_EXPERT,
    OPERATION_CREATE_EXPERT,
    OPERATION_CREATE_EXPERT_VERSION,
    OPERATION_PUBLISH_EXPERT_VERSION,
    OPERATION_UNPUBLISH_EXPERT_VERSION,
    OPERATION_UPDATE_EXPERT,
    OPERATION_UPDATE_EXPERT_VERSION,
    OPERATION_VIEW_EXPERTS,
    OPERATION_VIEW_EXPERT_DETAIL,
    OPERATION_VIEW_EXPERT_VERSIONS,
)
from apps.common.utils import get_client_ip, write_operation_log
from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertPublishLog,
    ExpertVersion,
)
from apps.expert_app.serializers import (
    AdminCategorySerializer,
    AdminExpertSerializer,
    AdminExpertVersionSerializer,
    AdminPublishLogSerializer,
    PublicCategorySerializer,
    PublicExpertDetailSerializer,
    PublicExpertSerializer,
)
from apps.expert_app.permissions import require_admin

logger = logging.getLogger(__name__)


# ============================================================
# 通用工具
# ============================================================
def _parse_json(request) -> tuple[dict | None, JsonResponse | None]:
    try:
        body = request.body.decode()
    except UnicodeDecodeError:
        return None, JsonResponse({'code': 400, 'message': '请求体编码错误'}, status=400)
    if not body:
        return {}, None
    try:
        return json.loads(body), None
    except json.JSONDecodeError:
        return None, JsonResponse({'code': 400, 'message': '请求体格式错误'}, status=400)


def _current_operator(request) -> str:
    admin_user = getattr(request, 'admin_user', None)
    return getattr(admin_user, 'username', 'unknown') if admin_user else 'unknown'


def _audit(request, operation: str, target: str = '', detail: dict | None = None) -> None:
    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=operation,
            target=target,
            detail=detail,
            ip_address=get_client_ip(request),
        )


def _write_publish_log(expert: Expert, action: str, operator: str, version: ExpertVersion | None = None, detail: dict | None = None) -> None:
    ExpertPublishLog.objects.create(
        expert=expert,
        version=version,
        action=action,
        operator_username=operator,
        detail=detail or {},
    )


# ============================================================
# 分类管理
# ============================================================
@require_admin
@require_http_methods(["GET"])
def admin_category_list_view(request):
    categories = ExpertCategory.objects.all()
    serializer = AdminCategorySerializer(categories, many=True)
    _audit(request, OPERATION_VIEW_EXPERTS, target='category_list')
    return JsonResponse({'code': 0, 'data': {'categories': serializer.data}})


@require_admin
@require_http_methods(["POST"])
def admin_category_create_view(request):
    payload, err = _parse_json(request)
    if err:
        return err
    serializer = AdminCategorySerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    category = serializer.save()
    _audit(request, 'CREATE_CATEGORY', target=str(category.pk), detail={'slug': category.slug})
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["PUT"])
def admin_category_update_view(request, category_id: int):
    payload, err = _parse_json(request)
    if err:
        return err
    try:
        category = ExpertCategory.objects.get(pk=category_id)
    except ExpertCategory.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '分类不存在'}, status=404)
    serializer = AdminCategorySerializer(category, data=payload, partial=True)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    serializer.save()
    _audit(request, 'UPDATE_CATEGORY', target=str(category_id))
    return JsonResponse({'code': 0, 'data': serializer.data})


# ============================================================
# 专家主体管理
# ============================================================
@require_admin
@require_http_methods(["GET"])
def admin_expert_list_view(request):
    qs = Expert.objects.select_related('category').all()
    kind = request.GET.get('kind')
    if kind in (Expert.KIND_EXPERT, Expert.KIND_TEAM):
        qs = qs.filter(kind=kind)
    status = request.GET.get('status')
    if status in (
        Expert.STATUS_DRAFT,
        Expert.STATUS_PUBLISHED,
        Expert.STATUS_ARCHIVED,
    ):
        qs = qs.filter(status=status)
    serializer = AdminExpertSerializer(qs, many=True)
    _audit(request, OPERATION_VIEW_EXPERTS, target='expert_list')
    return JsonResponse({'code': 0, 'data': {'experts': serializer.data}})


@require_admin
@require_http_methods(["POST"])
@transaction.atomic
def admin_expert_create_view(request):
    payload, err = _parse_json(request)
    if err:
        return err
    serializer = AdminExpertSerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    expert = serializer.save()
    _write_publish_log(
        expert=expert,
        action=ExpertPublishLog.ACTION_CREATE,
        operator=_current_operator(request),
        detail={'name': expert.name, 'kind': expert.kind},
    )
    _audit(request, OPERATION_CREATE_EXPERT, target=expert.slug)
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["GET"])
def admin_expert_detail_view(request, expert_id: int):
    try:
        expert = Expert.objects.select_related('category').get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    serializer = AdminExpertSerializer(expert)
    _audit(request, OPERATION_VIEW_EXPERT_DETAIL, target=expert.slug)
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["PUT"])
@transaction.atomic
def admin_expert_update_view(request, expert_id: int):
    payload, err = _parse_json(request)
    if err:
        return err
    try:
        expert = Expert.objects.select_related('category').get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    serializer = AdminExpertSerializer(expert, data=payload, partial=True)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    serializer.save()
    _write_publish_log(
        expert=expert,
        action=ExpertPublishLog.ACTION_UPDATE,
        operator=_current_operator(request),
        detail={'updated_fields': sorted(set(payload.keys()))},
    )
    _audit(request, OPERATION_UPDATE_EXPERT, target=expert.slug)
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["POST"])
@transaction.atomic
def admin_expert_archive_view(request, expert_id: int):
    try:
        expert = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    if expert.status == Expert.STATUS_ARCHIVED:
        return JsonResponse({'code': 400, 'message': '专家已处于归档状态'}, status=400)
    expert.status = Expert.STATUS_ARCHIVED
    expert.is_featured = False
    expert.save(update_fields=['status', 'is_featured', 'updated_at'])
    _write_publish_log(
        expert=expert,
        action=ExpertPublishLog.ACTION_ARCHIVE,
        operator=_current_operator(request),
    )
    _audit(request, OPERATION_ARCHIVE_EXPERT, target=expert.slug)
    return JsonResponse({'code': 0, 'data': {'slug': expert.slug, 'status': expert.status}})


# ============================================================
# 版本管理
# ============================================================
@require_admin
@require_http_methods(["GET"])
def admin_expert_versions_view(request, expert_id: int):
    try:
        expert = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    versions = expert.versions.all()
    serializer = AdminExpertVersionSerializer(versions, many=True)
    _audit(request, OPERATION_VIEW_EXPERT_VERSIONS, target=expert.slug)
    return JsonResponse({'code': 0, 'data': {'versions': serializer.data}})


@require_admin
@require_http_methods(["POST"])
@transaction.atomic
def admin_expert_version_create_view(request, expert_id: int):
    payload, err = _parse_json(request)
    if err:
        return err
    try:
        expert = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    data = dict(payload or {})
    data.setdefault('expert', expert.pk)
    serializer = AdminExpertVersionSerializer(data=data)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    version = serializer.save()
    _write_publish_log(
        expert=expert,
        version=version,
        action=ExpertPublishLog.ACTION_CREATE,
        operator=_current_operator(request),
        detail={'version': version.version},
    )
    _audit(request, OPERATION_CREATE_EXPERT_VERSION, target=f'{expert.slug}@{version.version}')
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["PUT"])
@transaction.atomic
def admin_expert_version_update_view(request, version_id: int):
    payload, err = _parse_json(request)
    if err:
        return err
    try:
        version = ExpertVersion.objects.select_related('expert').get(pk=version_id)
    except ExpertVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)
    serializer = AdminExpertVersionSerializer(version, data=payload, partial=True)
    if not serializer.is_valid():
        return JsonResponse(
            {'code': 400, 'message': '参数校验失败', 'errors': serializer.errors},
            status=400,
        )
    serializer.save()
    _write_publish_log(
        expert=version.expert,
        version=version,
        action=ExpertPublishLog.ACTION_UPDATE,
        operator=_current_operator(request),
        detail={'updated_fields': sorted(set(payload.keys()))},
    )
    _audit(request, OPERATION_UPDATE_EXPERT_VERSION, target=f'{version.expert.slug}@{version.version}')
    return JsonResponse({'code': 0, 'data': serializer.data})


@require_admin
@require_http_methods(["PUT"])
@transaction.atomic
def admin_expert_version_publish_view(request, version_id: int):
    try:
        version = ExpertVersion.objects.select_related('expert').get(pk=version_id)
    except ExpertVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)
    if not version.is_active:
        return JsonResponse({'code': 400, 'message': '已下线版本不可发布'}, status=400)
    if not version.manifest_json:
        return JsonResponse({'code': 400, 'message': '版本尚未上传 manifest，无法发布'}, status=400)
    version.is_published = True
    version.published_at = timezone.now()
    version.save(update_fields=['is_published', 'published_at', 'updated_at'])
    expert = version.expert
    if expert.status != Expert.STATUS_PUBLISHED:
        expert.status = Expert.STATUS_PUBLISHED
        expert.save(update_fields=['status', 'updated_at'])
    _write_publish_log(
        expert=expert,
        version=version,
        action=ExpertPublishLog.ACTION_PUBLISH,
        operator=_current_operator(request),
        detail={'version': version.version},
    )
    _audit(request, OPERATION_PUBLISH_EXPERT_VERSION, target=f'{expert.slug}@{version.version}')
    return JsonResponse({'code': 0, 'data': AdminExpertVersionSerializer(version).data})


@require_admin
@require_http_methods(["PUT"])
@transaction.atomic
def admin_expert_version_unpublish_view(request, version_id: int):
    try:
        version = ExpertVersion.objects.select_related('expert').get(pk=version_id)
    except ExpertVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)
    if not version.is_published:
        return JsonResponse({'code': 400, 'message': '版本尚未发布'}, status=400)
    version.is_published = False
    version.published_at = None
    version.save(update_fields=['is_published', 'published_at', 'updated_at'])
    _write_publish_log(
        expert=version.expert,
        version=version,
        action=ExpertPublishLog.ACTION_UNPUBLISH,
        operator=_current_operator(request),
        detail={'version': version.version},
    )
    _audit(request, OPERATION_UNPUBLISH_EXPERT_VERSION, target=f'{version.expert.slug}@{version.version}')
    return JsonResponse({'code': 0, 'data': AdminExpertVersionSerializer(version).data})


@require_admin
@require_http_methods(["GET"])
def admin_expert_publish_logs_view(request, expert_id: int):
    try:
        expert = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    logs = expert.publish_logs.all()[:200]
    serializer = AdminPublishLogSerializer(logs, many=True)
    return JsonResponse({'code': 0, 'data': {'logs': serializer.data}})


# ============================================================
# 公开接口
# ============================================================
@require_http_methods(["GET"])
def public_catalog_view(request):
    """已发布的专家目录（status=published + 至少有一个已发布版本）。"""
    category_slug = request.GET.get('category')
    qs = (
        Expert.objects.filter(status=Expert.STATUS_PUBLISHED)
        .select_related('category')
        .prefetch_related('versions')
    )
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    # 只保留存在已发布版本的专家
    qs = qs.filter(versions__is_published=True).distinct()
    experts = [
        PublicExpertSerializer(e).data
        for e in qs.order_by('-is_featured', '-updated_at')
    ]
    categories = PublicCategorySerializer(
        ExpertCategory.objects.filter(is_active=True),
        many=True,
    ).data
    return JsonResponse(
        {'code': 0, 'data': {'experts': experts, 'categories': categories}}
    )


@require_http_methods(["GET"])
def public_expert_detail_view(request, slug: str):
    try:
        expert = Expert.objects.select_related('category').prefetch_related('versions').get(
            slug=slug, status=Expert.STATUS_PUBLISHED
        )
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    return JsonResponse(
        {'code': 0, 'data': PublicExpertDetailSerializer(expert).data}
    )


@require_http_methods(["GET"])
def public_expert_latest_view(request, slug: str):
    """最新已发布版本的精简元数据。"""
    try:
        expert = Expert.objects.get(slug=slug, status=Expert.STATUS_PUBLISHED)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    latest = (
        expert.versions.filter(is_published=True, is_active=True)
        .order_by('-published_at', '-created_at')
        .first()
    )
    if not latest:
        return JsonResponse({'code': 0, 'data': None, 'message': '暂无已发布版本'})
    from apps.expert_app.serializers import PublicExpertVersionSerializer
    return JsonResponse(
        {'code': 0, 'data': PublicExpertVersionSerializer(latest).data}
    )