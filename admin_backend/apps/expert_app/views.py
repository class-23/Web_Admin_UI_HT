# apps/expert_app/views.py
"""
专家系统视图。

  - Phase 1：管理端 CRUD + 公开 catalog/detail/latest
  - Phase 3：管理端 upload-url/confirm-upload + 公开 manifest/download
"""

import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.common.constants import (
    DOWNLOAD_RESULT_GRANTED,
    DOWNLOAD_RESULT_REJECTED,
    OPERATION_ARCHIVE_EXPERT,
    OPERATION_CONFIRM_UPLOAD,
    OPERATION_CREATE_EXPERT,
    OPERATION_CREATE_EXPERT_VERSION,
    OPERATION_DOWNLOAD_EXPERT_VERSION,
    OPERATION_FETCH_EXPERT_MANIFEST,
    OPERATION_PUBLISH_EXPERT_VERSION,
    OPERATION_REQUEST_UPLOAD_URL,
    OPERATION_UNPUBLISH_EXPERT_VERSION,
    OPERATION_UPDATE_EXPERT,
    OPERATION_UPDATE_EXPERT_VERSION,
    OPERATION_VIEW_EXPERTS,
    OPERATION_VIEW_EXPERT_DETAIL,
    OPERATION_VIEW_EXPERT_VERSIONS,
)
from apps.common.utils import get_client_ip, write_operation_log
from apps.expert_app.manifest import (
    ManifestError,
    ManifestInvalid,
    ManifestNotFound,
    check_manifest_consistency,
    extract_manifest_from_storage,
)
from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertDownloadLog,
    ExpertPublishLog,
    ExpertTeamMember,
    ExpertVersion,
)
from apps.expert_app.permissions import require_admin
from apps.expert_app.serializers import (
    AdminCategorySerializer,
    AdminExpertSerializer,
    AdminExpertVersionSerializer,
    AdminPublishLogSerializer,
    PublicCategorySerializer,
    PublicExpertDetailSerializer,
    PublicExpertSerializer,
)
from apps.expert_app.signing import SIGNATURE_ALGORITHM, sign_download_payload
from apps.expert_app.storage import get_storage
from apps.expert_app.storage.base import ObjectNotFound, StorageError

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
    try:
        expert = serializer.save()
    except Exception as e:
        logger.error('创建专家失败: %s', e, exc_info=True)
        return JsonResponse(
            {'code': 500, 'message': f'创建失败: {e}'},
            status=500,
        )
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


# ============================================================
# 团队成员管理（Phase 3 增补：支持 wizard 流程）
# ============================================================
@require_admin
@require_http_methods(["GET", "POST"])
@transaction.atomic
def admin_expert_team_members_view(request, expert_id: int):
    """GET 列表 / POST 新增 — 仅对 kind=team 有效。"""
    try:
        team = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    if team.kind != Expert.KIND_TEAM:
        return JsonResponse({'code': 400, 'message': '只有专家团可配置成员'}, status=400)

    if request.method == 'GET':
        members = ExpertTeamMember.objects.filter(team_expert=team).select_related('member_expert').order_by('sort_order')
        return JsonResponse({'code': 0, 'data': {
            'members': [{
                'id': m.id,
                'team_expert_id': m.team_expert_id,
                'member_expert_id': m.member_expert_id,
                'member_slug': m.member_expert.slug,
                'member_name': m.member_expert.name,
                'role_name': m.role_name,
                'sort_order': m.sort_order,
                'is_captain': m.is_captain,
            } for m in members],
        }})

    # POST: 新增
    payload, err = _parse_json(request)
    if err:
        return err
    member_id = (payload or {}).get('member_expert_id')
    if not member_id:
        return JsonResponse({'code': 400, 'message': 'member_expert_id 必填'}, status=400)
    try:
        member = Expert.objects.get(pk=member_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '成员专家不存在'}, status=404)
    if member.kind != Expert.KIND_EXPERT:
        return JsonResponse({'code': 400, 'message': '成员必须是单专家'}, status=400)
    obj, created = ExpertTeamMember.objects.get_or_create(
        team_expert=team, member_expert=member,
        defaults={
            'role_name': (payload or {}).get('role_name', ''),
            'sort_order': (payload or {}).get('sort_order', 99),
            'is_captain': bool((payload or {}).get('is_captain', False)),
        },
    )
    if not created:
        for f in ('role_name', 'sort_order', 'is_captain'):
            if f in (payload or {}):
                setattr(obj, f, payload[f])
        obj.save()
    return JsonResponse({'code': 0, 'data': {'id': obj.id, 'created': created}})


@require_admin
@require_http_methods(["DELETE"])
@transaction.atomic
def admin_expert_team_member_delete_view(request, member_id: int):
    try:
        m = ExpertTeamMember.objects.get(pk=member_id)
    except ExpertTeamMember.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '成员记录不存在'}, status=404)
    m.delete()
    return JsonResponse({'code': 0, 'data': {'deleted': True}})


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


# ============================================================
# Phase 3：admin 资源上传（upload-url / confirm-upload）
# ============================================================
def _object_key_for(slug: str, version: str) -> str:
    """专家包在对象存储中的标准 Object Key。

    命名固定，避免上传/下载/confirm 三处不一致。
    前缀由 settings.OSS_KEY_PREFIX 决定（OSS 业务前缀），不写死。
    """
    from django.conf import settings as _s
    # 读取时再规范化一次：兼容运行时 override_settings 绕过 settings.py 启动校验的场景
    prefix = _s.OSS_KEY_PREFIX.rstrip('/') + '/'
    return f"{prefix}{slug}/{version}/expert-package.zip"


@require_admin
@require_http_methods(["POST"])
def admin_expert_version_upload_url_view(request, version_id: int):
    """签发对象存储上传 URL（PUT 直传）。

    客户端拿到 URL 后 PUT ZIP 字节流；成功后调用 confirm-upload。
    """
    try:
        version = ExpertVersion.objects.select_related('expert').get(pk=version_id)
    except ExpertVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)
    if version.is_published:
        return JsonResponse({'code': 400, 'message': '已发布版本不可重新上传'}, status=400)
    storage = get_storage()
    object_key = _object_key_for(version.expert.slug, version.version)
    try:
        signed = storage.generate_upload_url(
            object_key=object_key,
            content_type='application/zip',
            ttl_seconds=settings_attr('EXPERT_DOWNLOAD_TTL_SECONDS', 600),
        )
    except StorageError as e:
        logger.error('generate_upload_url 失败: %s', e)
        return JsonResponse({'code': 500, 'message': '上传 URL 签发失败'}, status=500)
    _audit(
        request,
        OPERATION_REQUEST_UPLOAD_URL,
        target=f'{version.expert.slug}@{version.version}',
        detail={'object_key': object_key, 'expires_at': signed.expires_at},
    )
    return JsonResponse({
        'code': 0,
        'data': {
            'upload_url': signed.url,
            'method': signed.method,
            'headers': signed.headers,
            'object_key': signed.object_key,
            'expires_at': signed.expires_at,
        },
    })


@require_admin
@require_http_methods(["POST"])
@transaction.atomic
def admin_expert_version_confirm_upload_view(request, version_id: int):
    """服务端从存储拉取 ZIP、计算 SHA256、校验 manifest，写回版本行。

    失败路径：删除已上传对象 + 写 publish log + 400/500 返回。
    """
    try:
        version = ExpertVersion.objects.select_related('expert').get(pk=version_id)
    except ExpertVersion.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '版本不存在'}, status=404)
    if version.is_published:
        return JsonResponse({'code': 400, 'message': '已发布版本不可重新确认上传'}, status=400)

    payload, err = _parse_json(request)
    if err:
        return err
    client_sha256 = (payload or {}).get('client_sha256', '').strip().lower()
    client_size = (payload or {}).get('client_size')

    object_key = _object_key_for(version.expert.slug, version.version)
    storage = get_storage()
    detail_log: dict = {'object_key': object_key}

    # 1) 拉取 + 解析
    try:
        extracted = extract_manifest_from_storage(object_key)
    except ManifestNotFound as e:
        _cleanup(storage, object_key)
        detail_log['error'] = f'manifest_missing: {e}'
        _write_publish_log(
            version.expert, ExpertPublishLog.ACTION_UPDATE,
            _current_operator(request), version, detail_log,
        )
        return JsonResponse({'code': 400, 'message': f'ZIP 内缺少 manifest.json: {e}'}, status=400)
    except ManifestInvalid as e:
        _cleanup(storage, object_key)
        detail_log['error'] = f'manifest_invalid: {e}'
        _write_publish_log(
            version.expert, ExpertPublishLog.ACTION_UPDATE,
            _current_operator(request), version, detail_log,
        )
        return JsonResponse({'code': 400, 'message': f'manifest.json 不合法: {e}'}, status=400)
    except (ObjectNotFound, StorageError) as e:
        logger.error('extract_manifest_from_storage 失败: %s', e)
        return JsonResponse({'code': 400, 'message': f'对象读取失败: {e}'}, status=400)

    # 2) 一致性校验
    try:
        check_manifest_consistency(
            extracted.manifest,
            expected_slug=version.expert.slug,
            expected_version=version.version,
        )
    except ManifestInvalid as e:
        _cleanup(storage, object_key)
        detail_log['error'] = f'manifest_inconsistent: {e}'
        _write_publish_log(
            version.expert, ExpertPublishLog.ACTION_UPDATE,
            _current_operator(request), version, detail_log,
        )
        return JsonResponse({'code': 400, 'message': f'manifest 与 URL 不一致: {e}'}, status=400)

    # 3) 与客户端声明的 SHA256 对比（若有）
    if client_sha256 and client_sha256 != extracted.zip_sha256:
        _cleanup(storage, object_key)
        detail_log['error'] = 'sha256_mismatch'
        detail_log['client_sha256'] = client_sha256
        detail_log['server_sha256'] = extracted.zip_sha256
        _write_publish_log(
            version.expert, ExpertPublishLog.ACTION_UPDATE,
            _current_operator(request), version, detail_log,
        )
        return JsonResponse({'code': 400, 'message': 'SHA256 与客户端声明值不一致'}, status=400)
    if client_size is not None:
        try:
            if int(client_size) != extracted.zip_size:
                _cleanup(storage, object_key)
                detail_log['error'] = 'size_mismatch'
                _write_publish_log(
                    version.expert, ExpertPublishLog.ACTION_UPDATE,
                    _current_operator(request), version, detail_log,
                )
                return JsonResponse({'code': 400, 'message': 'size 与客户端声明值不一致'}, status=400)
        except (TypeError, ValueError):
            return JsonResponse({'code': 400, 'message': 'client_size 必须为整数'}, status=400)

    # 4) 落库
    version.artifact_url = object_key
    version.artifact_sha256 = extracted.zip_sha256
    version.artifact_size = extracted.zip_size
    version.manifest_json = extracted.manifest
    version.save(update_fields=[
        'artifact_url', 'artifact_sha256', 'artifact_size', 'manifest_json', 'updated_at',
    ])
    detail_log.update({
        'sha256': extracted.zip_sha256,
        'size': extracted.zip_size,
        'manifest_ok': True,
    })
    _write_publish_log(
        version.expert, ExpertPublishLog.ACTION_UPDATE,
        _current_operator(request), version, detail_log,
    )
    _audit(
        request,
        OPERATION_CONFIRM_UPLOAD,
        target=f'{version.expert.slug}@{version.version}',
        detail=detail_log,
    )
    return JsonResponse({'code': 0, 'data': AdminExpertVersionSerializer(version).data})


def _cleanup(storage, object_key: str) -> None:
    """失败时清理 OSS 上脏对象。"""
    try:
        storage.delete_object(object_key)
    except StorageError as e:  # noqa: BLE001
        logger.warning('清理脏对象失败: %s', e)


# ============================================================
# Phase 4: 向导一键发布（前端不打包）
# ============================================================
import hashlib
import io as _io
import zipfile as _zipfile

from apps.expert_app.manifest import build_manifest_from_expert  # type: ignore  # noqa: E402
from apps.expert_app.storage import get_storage as _get_storage  # type: ignore  # noqa: E402


@require_admin
@require_http_methods(["POST"])
@transaction.atomic
def admin_expert_wizard_publish_view(request, expert_id: int):
    """向导一键发布。

    接收前端 form 字段：
      - version              (str, semver)
      - system_prompt        (str, content of prompts/system.md)
      - release_notes        (str, optional)
      - icon_asset_key       (str, OSS object_key of uploaded icon, optional)
      - cover_asset_key      (str, OSS object_key of uploaded cover, optional)
      - starter_prompts      (list[str], optional)
      - default_skills       (list[str], optional)

    服务端自动：
      1. 构造 manifest.json
      2. 从 OSS 拉取 icon/cover 作为 assets/
      3. 用 zipfile 打包 → 计算 sha256/size
      4. 落 OSS
      5. 创建 ExpertVersion → publish
    """
    payload, err = _parse_json(request)
    if err:
        return err
    if not payload:
        return JsonResponse({'code': 400, 'message': '请求体为空'}, status=400)

    try:
        expert = (
            Expert.objects.select_related('category')
            .get(pk=expert_id)
        )
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)

    version_name = (payload.get('version') or '').strip()
    system_prompt = payload.get('system_prompt') or ''
    release_notes = payload.get('release_notes') or ''
    icon_key = (payload.get('icon_asset_key') or '').strip()
    cover_key = (payload.get('cover_asset_key') or '').strip()
    starter_prompts = payload.get('starter_prompts') or []
    default_skills = payload.get('default_skills') or []

    if not version_name:
        return JsonResponse({'code': 400, 'message': '版本号必填'}, status=400)
    if not system_prompt.strip():
        return JsonResponse({'code': 400, 'message': 'system_prompt 必填'}, status=400)
    if not icon_key:
        return JsonResponse({'code': 400, 'message': '图标必传'}, status=400)
    if not cover_key:
        return JsonResponse({'code': 400, 'message': '封面必传'}, status=400)

    if expert.versions.filter(version=version_name).exists():
        return JsonResponse(
            {'code': 400, 'message': f'版本 {version_name} 已存在'},
            status=400,
        )

    storage = _get_storage()
    assets: dict[str, bytes] = {}
    try:
        assets['assets/icon.png'] = storage.get_object_bytes(icon_key)
        assets['assets/cover.png'] = storage.get_object_bytes(cover_key)
    except ObjectNotFound as e:
        return JsonResponse(
            {'code': 400, 'message': f'资源文件缺失: {e}'}, status=400,
        )
    except StorageError as e:
        logger.error('拉取 wizard 资源失败: %s', e)
        return JsonResponse(
            {'code': 500, 'message': '资源拉取失败'}, status=500,
        )

    # 构造 manifest
    manifest = build_manifest_from_expert(
        expert=expert,
        version_name=version_name,
        icon_path='assets/icon.png',
        cover_path='assets/cover.png',
        starter_prompts=starter_prompts,
        default_skills=default_skills,
    )
    manifest['version']['releaseNotes'] = release_notes
    manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')

    # 打包
    zip_buffer = _io.BytesIO()
    with _zipfile.ZipFile(zip_buffer, 'w', _zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('manifest.json', manifest_bytes)
        zf.writestr('prompts/system.md', system_prompt)
        for path, data in assets.items():
            zf.writestr(path, data)
    zip_bytes = zip_buffer.getvalue()
    sha256 = hashlib.sha256(zip_bytes).hexdigest()
    size = len(zip_bytes)

    # 落 OSS
    object_key = _object_key_for(expert.slug, version_name)
    try:
        storage.put_object(object_key, zip_bytes, content_type='application/zip')
    except StorageError as e:
        logger.error('wizard 落 OSS 失败: %s', e)
        return JsonResponse({'code': 500, 'message': '包存储失败'}, status=500)

    # 创建 version
    version = ExpertVersion.objects.create(
        expert=expert,
        version=version_name,
        artifact_url=object_key,
        artifact_sha256=sha256,
        artifact_size=size,
        manifest_json=manifest,
        release_notes=release_notes,
        is_active=True,
    )

    # 发布
    version.is_published = True
    version.published_at = timezone.now()
    version.save(update_fields=['is_published', 'published_at'])

    # 保存资源 OSS key 到 expert 记录，供后续编辑复用
    if icon_key:
        expert.icon_url = icon_key
    if cover_key:
        expert.cover_url = cover_key
    # ★★★ 关键修复：发布成功后更新专家状态 ★★★
    expert.status = Expert.STATUS_PUBLISHED
    update_fields = ['status']
    if icon_key:
        update_fields.append('icon_url')
    if cover_key:
        update_fields.append('cover_url')
    expert.save(update_fields=update_fields)

    detail_log = {
        'object_key': object_key,
        'sha256': sha256,
        'size': size,
        'wizard': True,
    }
    _write_publish_log(
        expert, ExpertPublishLog.ACTION_PUBLISH,
        _current_operator(request), version, detail_log,
    )
    _audit(
        request,
        OPERATION_PUBLISH_EXPERT_VERSION,
        target=f'{expert.slug}@{version_name}',
        detail=detail_log,
    )

    return JsonResponse({
        'code': 0,
        'data': {
            'version': AdminExpertVersionSerializer(version).data,
            'object_key': object_key,
            'sha256': sha256,
            'size': size,
        },
    })


@require_admin
@require_http_methods(["POST"])
def admin_expert_asset_upload_url_view(request, expert_id: int):
    """向导：签发图标/封面的上传 URL。

    Body: {"purpose": "icon"|"cover", "content_type": "image/png"}
    Returns: upload_url/object_key/headers
    """
    payload, err = _parse_json(request)
    if err:
        return err
    purpose = (payload or {}).get('purpose', '').strip()
    content_type = (payload or {}).get('content_type', 'image/png').strip()
    if purpose not in ('icon', 'cover'):
        return JsonResponse({'code': 400, 'message': 'purpose 必须为 icon 或 cover'}, status=400)

    try:
        expert = Expert.objects.get(pk=expert_id)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)

    from django.conf import settings as _s
    prefix = _s.OSS_KEY_PREFIX.rstrip('/') + '/'
    object_key = f"{prefix}{expert.slug}/assets/{purpose}.png"

    storage = _get_storage()
    try:
        signed = storage.generate_upload_url(
            object_key=object_key,
            content_type=content_type,
            ttl_seconds=settings_attr('EXPERT_DOWNLOAD_TTL_SECONDS', 600),
        )
    except StorageError as e:
        logger.error('asset upload URL 签发失败: %s', e)
        return JsonResponse({'code': 500, 'message': '上传 URL 签发失败'}, status=500)

    return JsonResponse({
        'code': 0,
        'data': {
            'upload_url': signed.url,
            'method': signed.method,
            'headers': signed.headers,
            'object_key': signed.object_key,
            'expires_at': signed.expires_at,
        },
    })


# ============================================================
# Phase 3：公开 manifest / download
# ============================================================
@require_http_methods(["GET"])
def public_expert_version_manifest_view(request, slug: str, version: str):
    """返回指定版本的 manifest（仅已发布版本可见）。"""
    try:
        expert = Expert.objects.get(slug=slug, status=Expert.STATUS_PUBLISHED)
    except Expert.DoesNotExist:
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    v = expert.versions.filter(version=version, is_published=True, is_active=True).first()
    if not v:
        return JsonResponse({'code': 404, 'message': '版本不存在或未发布'}, status=404)
    if not v.manifest_json:
        return JsonResponse({'code': 0, 'data': None, 'message': 'manifest 尚未填充'})

    # 拼接 DB 已知元信息（DB 字段是 snake_case，manifest 自身是 camelCase）
    data = dict(v.manifest_json)
    data.setdefault('version', {}).update({
        'name': v.version,
        'artifactSha256': v.artifact_sha256,
        'artifactSize': v.artifact_size,
    })
    data.setdefault('expert', {}).update({
        'slug': expert.slug,
        'name': expert.name,
        'kind': expert.kind,
        'category': expert.category.slug,
        'defaultLaunchTarget': expert.default_launch_target,
    })
    _audit(request, OPERATION_FETCH_EXPERT_MANIFEST, target=f'{expert.slug}@{v.version}')
    return JsonResponse({'code': 0, 'data': data})


@require_http_methods(["POST"])
@csrf_exempt
def public_expert_version_download_view(request, slug: str, version: str):
    """签发下载 URL + 写下载日志。

    要求：
      - expert 已发布
      - 版本已发布且 active
      - 返回 download_url（OSS 原生签名 URL + 审计 HMAC 参数）
    """
    try:
        expert = Expert.objects.get(slug=slug, status=Expert.STATUS_PUBLISHED)
    except Expert.DoesNotExist:
        _record_download(slug=slug, version_name=version, client_id='', result=DOWNLOAD_RESULT_REJECTED, ip=None)
        return JsonResponse({'code': 404, 'message': '专家不存在'}, status=404)
    v = expert.versions.filter(version=version, is_published=True, is_active=True).first()
    if not v:
        _record_download(slug=slug, version_name=version, client_id='', result=DOWNLOAD_RESULT_REJECTED, ip=None)
        return JsonResponse({'code': 404, 'message': '版本不存在或未发布'}, status=404)
    if not v.artifact_url or not v.artifact_sha256:
        _record_download(
            expert=expert, version=v, client_id='',
            result=DOWNLOAD_RESULT_REJECTED, ip=get_client_ip(request),
        )
        return JsonResponse({'code': 400, 'message': '版本尚未上传资源'}, status=400)

    payload, err = _parse_json(request)
    client_id = ''
    if not err and isinstance(payload, dict):
        client_id = (payload.get('client_id') or '').strip()[:128]

    storage = get_storage()
    try:
        signed = storage.generate_download_url(
            object_key=v.artifact_url,
            ttl_seconds=settings_attr('EXPERT_DOWNLOAD_TTL_SECONDS', 600),
            response_content_disposition=f'attachment; filename="{expert.slug}-{v.version}.zip"',
        )
    except StorageError as e:
        logger.error('generate_download_url 失败: %s', e)
        return JsonResponse({'code': 500, 'message': '下载 URL 签发失败'}, status=500)

    # 审计 HMAC（与 OSS 签名 URL 并存）
    hmac_sig = sign_download_payload(
        slug=expert.slug, version=v.version, client_id=client_id,
    )
    from urllib.parse import urlencode

    # local 存储返回的是相对路径，需拼成绝对 URL
    raw_url = signed.url
    if raw_url.startswith('/'):
        raw_url = request.build_absolute_uri(raw_url)

    sep = '&' if '?' in raw_url else '?'
    full_url = (
        raw_url
        + sep
        + urlencode({
            'hmac': hmac_sig.signature,
            'hmac_exp': hmac_sig.expires_at,
            'client_id': hmac_sig.client_id,
        })
    )

    _record_download(
        expert=expert, version=v, client_id=client_id,
        result=DOWNLOAD_RESULT_GRANTED, ip=get_client_ip(request),
    )
    _audit(
        request,
        OPERATION_DOWNLOAD_EXPERT_VERSION,
        target=f'{expert.slug}@{v.version}',
        detail={'client_id': client_id, 'expires_at': hmac_sig.expires_at},
    )
    return JsonResponse({
        'code': 0,
        'data': {
            'download_url': full_url,
            'sha256': v.artifact_sha256,
            'size': v.artifact_size,
            'expires_at': hmac_sig.expires_at,
            'signature_algorithm': SIGNATURE_ALGORITHM,
        },
    })


def _record_download(
    *,
    slug: str = '',
    version_name: str = '',
    client_id: str,
    result: str,
    ip: str | None,
    expert: Expert | None = None,
    version: ExpertVersion | None = None,
) -> None:
    """写 ExpertDownloadLog；expert/version 缺失时按 slug 兜底解析。"""
    if expert is None or version is None:
        if not slug or not version_name:
            return
        try:
            expert = Expert.objects.get(slug=slug)
        except Expert.DoesNotExist:
            return
        version = expert.versions.filter(version=version_name).first()
        if version is None:
            return
    ExpertDownloadLog.objects.create(
        expert=expert,
        version=version,
        client_id=client_id or '',
        download_ip=ip or None,
        result=result,
    )


# ============================================================
# 内部辅助（避免循环 import）
# ============================================================
def settings_attr(name: str, default):
    """惰性读取 settings，避免模块加载时硬依赖未配置项。"""
    from django.conf import settings as _s
    return getattr(_s, name, default)
