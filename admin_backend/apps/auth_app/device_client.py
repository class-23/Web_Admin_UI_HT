"""
设备端 HTTP 客户端。

封装对真实设备 API 的调用，目前唯一支持的接口是手机号更新：
    POST {device_base}/api/phone
    body: {"mac": "<mac>", "phone": "<new_phone>"}

设备返回契约（来自 test_phone_update.py）：
    200 {"message":"手机号已更新",   "status":"ok"}        ← 成功
    200 {"message":"手机号未变化",   "status":"unchanged"} ← 幂等（新旧相同）
    422 {"error":"手机号格式不合法"}                        ← 设备校验失败
    >=400                                                 ← 其它错误
"""
import logging
from dataclasses import dataclass
from typing import Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

# 默认超时（秒）。可被 settings.DEVICE_PHONE_API_TIMEOUT 覆盖
DEFAULT_TIMEOUT = float(getattr(settings, 'DEVICE_PHONE_API_TIMEOUT', 5.0))


@dataclass
class DevicePhoneResult:
    """设备 /api/phone 调用的标准化结果"""
    success: bool            # True 表示设备接受（ok / unchanged）
    unchanged: bool          # True 表示未变化（status: unchanged）
    message: str             # 给前端展示的 message
    status_code: int         # 设备 HTTP 状态码
    device_status: Optional[str]  # 设备返回的 status 字段（ok / unchanged / None）
    raw_body: dict           # 设备原始响应


def update_device_phone(
    device_ip: str,
    mac: str,
    new_phone: str,
    timeout: Optional[float] = None,
) -> DevicePhoneResult:
    """
    通知设备更新手机号。

    参数:
        device_ip: 设备 IP（如 '6.6.6.85'）。若含 scheme 则直接使用。
        mac: 设备 MAC 地址
        new_phone: 新的手机号
        timeout: HTTP 超时（秒），默认 settings.DEVICE_PHONE_API_TIMEOUT / 5.0

    返回:
        DevicePhoneResult，调用方根据 success 决定是否更新数据库
    """
    if not device_ip:
        return DevicePhoneResult(
            success=False, unchanged=False,
            message='设备 IP 为空，无法通知设备更新',
            status_code=0, device_status=None, raw_body={},
        )

    # 兼容 device_ip 已带 scheme 的情况
    base = device_ip if device_ip.startswith(('http://', 'https://')) else f'http://{device_ip}'
    url = f'{base.rstrip("/")}/api/phone'

    try:
        resp = requests.post(
            url,
            json={'mac': mac, 'phone': new_phone},
            timeout=timeout if timeout is not None else DEFAULT_TIMEOUT,
        )
    except requests.Timeout:
        logger.warning('Device phone update timeout | url=%s mac=%s', url, mac)
        return DevicePhoneResult(
            success=False, unchanged=False,
            message=f'设备 {device_ip} 响应超时',
            status_code=0, device_status=None, raw_body={},
        )
    except requests.ConnectionError as e:
        logger.warning('Device phone update connection error | url=%s mac=%s err=%s', url, mac, e)
        return DevicePhoneResult(
            success=False, unchanged=False,
            message=f'无法连接设备 {device_ip}',
            status_code=0, device_status=None, raw_body={},
        )
    except Exception as e:
        logger.error('Device phone update unexpected error | url=%s mac=%s err=%s', url, mac, e)
        return DevicePhoneResult(
            success=False, unchanged=False,
            message=f'调用设备失败: {type(e).__name__}',
            status_code=0, device_status=None, raw_body={},
        )

    # 解析 JSON 响应
    try:
        body = resp.json() if resp.content else {}
    except ValueError:
        body = {'raw': resp.text[:200]}

    device_status = body.get('status') if isinstance(body, dict) else None
    message = (body.get('message') or body.get('error') or '') if isinstance(body, dict) else ''

    # 设备成功 = 200 + status in {ok, unchanged}
    if resp.status_code == 200 and device_status in ('ok', 'unchanged'):
        logger.info(
            'Device phone update accepted | mac=%s new_phone=%s device_status=%s device_msg=%s',
            mac, new_phone, device_status, message,
        )
        return DevicePhoneResult(
            success=True,
            unchanged=(device_status == 'unchanged'),
            message=message or '设备已接受',
            status_code=resp.status_code,
            device_status=device_status,
            raw_body=body,
        )

    # 失败
    logger.warning(
        'Device phone update rejected | mac=%s new_phone=%s http=%s body=%s',
        mac, new_phone, resp.status_code, body,
    )
    return DevicePhoneResult(
        success=False, unchanged=False,
        message=message or f'设备返回 HTTP {resp.status_code}',
        status_code=resp.status_code,
        device_status=device_status,
        raw_body=body,
    )
