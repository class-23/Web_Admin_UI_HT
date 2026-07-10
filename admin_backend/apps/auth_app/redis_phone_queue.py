"""
Redis 手机号更新队列。

管理后台更改设备手机号后，若设备不可达，将更新写入 Redis 队列。
用户端（keli.quantclaw.vip）通过云端 API 拉取并推送至设备。

Redis 数据设计：
    key: phone_update:queue            list — 待处理更新 ID 队列
    key: phone_update:detail:{id}      hash — 更新详情
    key: phone_update:mac:{mac}        string — 最近一条更新 ID（mac → id 索引）

详情 Hash 字段:
    id              UUID
    mac             设备 MAC
    device_id       设备 ID（可选）
    device_name     设备名称（可选）
    new_phone       新手机号
    old_phone       旧手机号
    user_id         用户 ID
    username        用户名
    user_phone      用户手机号
    created_at      ISO 时间戳
    updated_at      ISO 时间戳（确认后更新）
    status          pending | applied | expired
"""
import json
import uuid
import logging
from datetime import datetime, timezone

from django.conf import settings

logger = logging.getLogger(__name__)

# Redis 连接池（进程级单例）
_redis_pool = None


def _get_redis():
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = _create_pool()
    import redis as _r
    return _r.Redis(connection_pool=_redis_pool)


def _create_pool():
    import redis as _r
    pool_kwargs = {
        'host': settings.REDIS_HOST,
        'port': settings.REDIS_PORT,
        'db': settings.REDIS_DB,
        'decode_responses': True,  # 自动解码为 str
        'socket_connect_timeout': 3,
        'socket_timeout': 5,
    }
    if settings.REDIS_PASSWORD:
        pool_kwargs['password'] = settings.REDIS_PASSWORD
    return _r.ConnectionPool(**pool_kwargs)


# ============================================================
# Public API
# ============================================================

def enqueue_phone_update(
    mac: str,
    new_phone: str,
    old_phone: str,
    user_id: int,
    username: str,
    user_phone: str,
    device_id=None,
    device_name=None,
) -> dict:
    """将手机号更新写入 Redis 队列。

    返回完整的 detail dict。
    """
    now = datetime.now(timezone.utc).isoformat()
    update_id = str(uuid.uuid4())

    detail = {
        'id': update_id,
        'mac': mac,
        'device_id': device_id or '',
        'device_name': device_name or '',
        'new_phone': new_phone,
        'old_phone': old_phone or '',
        'user_id': user_id,
        'username': username,
        'user_phone': user_phone or '',
        'created_at': now,
        'updated_at': '',
        'status': 'pending',
    }

    ttl = settings.PHONE_UPDATE_REDIS_TTL

    try:
        r = _get_redis()
        pipe = r.pipeline()
        # 详情 Hash
        pipe.hset(f'phone_update:detail:{update_id}', mapping=detail)
        pipe.expire(f'phone_update:detail:{update_id}', ttl)
        # MAC 索引
        pipe.set(f'phone_update:mac:{mac}', update_id, ex=ttl)
        # 队列
        pipe.lpush('phone_update:queue', update_id)
        pipe.ltrim('phone_update:queue', 0, 9999)  # 最多保留 10000 条
        pipe.expire('phone_update:queue', ttl)
        pipe.execute()
        logger.info(
            'Phone update enqueued | id=%s mac=%s new=%s old=%s user=%s',
            update_id, mac, new_phone, old_phone, username,
        )
    except Exception as e:
        logger.error('Redis enqueue failed | mac=%s new=%s err=%s', mac, new_phone, e)
        raise

    return detail


def get_pending_updates(mac: str = None, limit: int = 100) -> list:
    """获取待处理的手机号更新。

    参数:
        mac: 若提供，仅返回该设备的最新待处理更新
        limit: 最大返回条数

    返回:
        list[dict]
    """
    try:
        r = _get_redis()
        if mac:
            # 查 MAC 索引
            update_id = r.get(f'phone_update:mac:{mac}')
            if not update_id:
                return []
            detail = r.hgetall(f'phone_update:detail:{update_id}')
            if detail and detail.get('status') == 'pending':
                return [detail]
            return []

        # 全量扫描：遍历队列，最多取 limit 条
        update_ids = r.lrange('phone_update:queue', 0, limit - 1)
        result = []
        for uid in update_ids:
            detail = r.hgetall(f'phone_update:detail:{uid}')
            if detail and detail.get('status') == 'pending':
                result.append(detail)
        return result
    except Exception as e:
        logger.error('Redis get_pending_updates failed | err=%s', e)
        return []


def confirm_update(update_id: str) -> bool:
    """确认更新已应用到设备。

    将 status 标记为 applied + 记录确认时间。
    返回 True 表示成功。
    """
    try:
        r = _get_redis()
        now = datetime.now(timezone.utc).isoformat()
        updated = r.hset(
            f'phone_update:detail:{update_id}',
            mapping={
                'status': 'applied',
                'updated_at': now,
            },
        )
        if updated:
            logger.info('Phone update confirmed | id=%s', update_id)
        return True
    except Exception as e:
        logger.error('Redis confirm_update failed | id=%s err=%s', update_id, e)
        return False


def get_update_detail(update_id: str) -> dict:
    """获取单条更新详情。"""
    try:
        r = _get_redis()
        detail = r.hgetall(f'phone_update:detail:{update_id}')
        return detail or {}
    except Exception as e:
        logger.error('Redis get_update_detail failed | id=%s err=%s', update_id, e)
        return {}
