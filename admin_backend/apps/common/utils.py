"""
閫氱敤宸ュ叿鍑芥暟銆?"""
import logging
from typing import Any

from apps.auth_app.models import AdminOperationLog
from django.conf import settings

logger = logging.getLogger(__name__)


def get_client_ip(request) -> str:
    """鑾峰彇瀹㈡埛绔湡瀹?IP銆?
    浼樺厛绾э細
      1. 鑻?settings.NUM_PROXIES > 0锛屼粠 X-Forwarded-For 鍙栧搴斾綅缃殑 IP锛堜俊浠诲弽浠ｉ摼锛?      2. 鍚﹀垯鍙?REMOTE_ADDR锛堢洿鎺ヨ繛鎺ョ殑瀹㈡埛绔紝涓嶈浼€狅級

    娉ㄦ剰锛氫粎鍦?NUM_PROXIES 閰嶇疆姝ｇ‘鏃舵墠浼氫俊浠?X-Forwarded-For锛?    鍚﹀垯鎭舵剰璇锋眰鍙吉閫?IP 瀵艰嚧瀹¤鏃ュ織涓嶅彲淇°€?    """
    num_proxies = getattr(settings, 'NUM_PROXIES', 0)
    if num_proxies > 0:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            parts = [p.strip() for p in x_forwarded_for.split(',') if p.strip()]
            # X-Forwarded-For: client, proxy1, proxy2 ...
            # 鍙嶄唬璺虫暟 = N 鏃跺彇鍊掓暟绗?N 涓紙鏈€杩戠殑鍙嶄唬涔嬪墠锛?            if len(parts) >= num_proxies:
                return parts[-num_proxies]
            # 璺虫暟涓嶈冻鏃跺彇鏈€宸︼紙鏈€鍘熷瀹㈡埛绔級
            return parts[0]
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def write_operation_log(
    operator_username: str,
    operation: str,
    target: str = '',
    detail: dict | None = None,
    ip_address: str = '',
) -> None:
    """缁熶竴鍐欐搷浣滄棩蹇?""
    try:
        AdminOperationLog.objects.create(
            operator_username=operator_username,
            operation=operation,
            target=target,
            detail=detail or {},
            ip_address=ip_address,
        )
    except Exception as e:
        logger.error(f"鍐欏叆鎿嶄綔鏃ュ織澶辫触: {e}")
