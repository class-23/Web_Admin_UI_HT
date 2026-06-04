"""
通用工具函数。
"""
import logging
from typing import Any

from apps.auth_app.models import AdminOperationLog

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str:
    """获取客户端真实 IP"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def write_operation_log(
    operator_username: str,
    operation: str,
    target: str = '',
    detail: dict | None = None,
    ip_address: str = '',
) -> None:
    """统一写操作日志"""
    try:
        AdminOperationLog.objects.create(
            operator_username=operator_username,
            operation=operation,
            target=target,
            detail=detail or {},
            ip_address=ip_address,
        )
    except Exception as e:
        logger.error(f"写入操作日志失败: {e}")
