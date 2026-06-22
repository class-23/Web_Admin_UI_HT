"""
通用工具函数。
"""
import logging
from typing import Any

from apps.auth_app.models import AdminOperationLog
from django.conf import settings

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str:
    """获取客户端真实 IP。

    优先级：
      1. 若 settings.NUM_PROXIES > 0，从 X-Forwarded-For 取对应位置的 IP（信任反代链）
      2. 否则取 REMOTE_ADDR（直接连接的客户端，不被伪造）

    注意：仅在 NUM_PROXIES 配置正确时才会信任 X-Forwarded-For，
    否则恶意请求可伪造 IP 导致审计日志不可信。
    """
    num_proxies = getattr(settings, 'NUM_PROXIES', 0)
    if num_proxies > 0:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            parts = [p.strip() for p in x_forwarded_for.split(',') if p.strip()]
            # X-Forwarded-For: client, proxy1, proxy2 ...
            # 反代跳数 = N 时取倒数第 N 个（最近的反代之前）
            if len(parts) >= num_proxies:
                return parts[-num_proxies]
            # 跳数不足时取最左（最原始客户端）
            return parts[0]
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
