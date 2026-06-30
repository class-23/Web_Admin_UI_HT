"""
Common utility functions.
"""
import logging
from typing import Any

from apps.auth_app.models import AdminOperationLog
from django.conf import settings

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str:
    """Get the real client IP.

    Priority:
      1. If settings.NUM_PROXIES > 0, read the IP at the Nth-from-end position
         in X-Forwarded-For (trust reverse proxy);
      2. Otherwise read REMOTE_ADDR (direct client, not trusted).

    Note: only trust X-Forwarded-For when NUM_PROXIES is configured correctly.
    Otherwise attackers can spoof this header to forge IP.
    """
    num_proxies = getattr(settings, 'NUM_PROXIES', 0)
    if num_proxies > 0:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            parts = [p.strip() for p in x_forwarded_for.split(',') if p.strip()]
            # X-Forwarded-For: client, proxy1, proxy2 ...
            # When proxy count = N, take the Nth from the end (right before the nearest proxy)
            if len(parts) >= num_proxies:
                return parts[-num_proxies]
            # When proxy count is insufficient, take the leftmost (the original client)
            return parts[0]
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def write_operation_log(
    operator_username: str,
    operation: str,
    target: str = '',
    detail: dict | None = None,
    ip_address: str = '',
) -> None:
    """Write operation log."""
    try:
        AdminOperationLog.objects.create(
            operator_username=operator_username,
            operation=operation,
            target=target,
            detail=detail or {},
            ip_address=ip_address,
        )
    except Exception as e:
        logger.error(f"Failed to write operation log: {e}")
