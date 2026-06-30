import logging

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from apps.auth_app.permissions import require_admin
from apps.common.constants import OPERATION_VIEW_DASHBOARD
from apps.common.utils import get_client_ip, write_operation_log
from apps.dashboard_app.analytics import DashboardAnalytics

logger = logging.getLogger(__name__)


@require_admin
@require_http_methods(["GET"])
def overview_view(request):
    """仪表盘概览数据"""
    analytics = DashboardAnalytics()
    data = analytics.get_overview()

    admin_user = getattr(request, 'admin_user', None)
    if admin_user:
        write_operation_log(
            operator_username=admin_user.username,
            operation=OPERATION_VIEW_DASHBOARD,
            target='overview',
            ip_address=get_client_ip(request),
        )

    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_status_view(request):
    """设备状态分布（饼图数据）"""
    analytics = DashboardAnalytics()
    data = analytics.get_device_status_distribution()
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_model_view(request):
    """设备型号分布（柱状图数据）"""
    try:
        limit = int(request.GET.get('limit', 10))
    except ValueError:
        limit = 10
    analytics = DashboardAnalytics()
    data = analytics.get_device_model_distribution(limit=limit)
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def device_trends_view(request):
    """设备注册趋势（折线图数据）"""
    period = request.GET.get('period', 'month')
    if period not in ('week', 'month', 'year'):
        period = 'month'
    analytics = DashboardAnalytics()
    data = analytics.get_device_registration_trends(period=period)
    return JsonResponse({'code': 0, 'data': data})


@require_admin
@require_http_methods(["GET"])
def user_stats_view(request):
    """用户设备统计"""
    analytics = DashboardAnalytics()
    data = analytics.get_user_device_stats()
    return JsonResponse({'code': 0, 'data': data})
