import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from django.db import connection
from django.db.models import Count, Q

from apps.auth_app.models import Device, User
from apps.common.constants import STATUS_COLORS, STATUS_LABELS

logger = logging.getLogger(__name__)


class DashboardAnalytics:
    """
    仪表盘数据分析类。
    所有方法均返回可直接用于前端图表渲染的数据结构。
    """

    def get_overview(self) -> dict[str, Any]:
        """
        仪表盘概览：用户总数、设备总数、在线/离线数、今日活跃等。
        使用原生 SQL 聚合查询以提升性能。
        """
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - timedelta(days=7)

        with connection.cursor() as cursor:
            # 用户总数
            cursor.execute("SELECT COUNT(*) FROM users;")
            total_users = cursor.fetchone()[0]

            # 设备总数及各状态统计
            cursor.execute("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status = 'online') AS online,
                    COUNT(*) FILTER (WHERE status = 'offline') AS offline,
                    COUNT(*) FILTER (WHERE status = 'registered') AS registered,
                    COUNT(*) FILTER (WHERE status = 'unknown') AS unknown,
                    COUNT(*) FILTER (WHERE is_quant = TRUE) AS quant,
                    COUNT(*) FILTER (WHERE is_quant = FALSE) AS non_quant
                FROM devices;
            """)
            row = cursor.fetchone()
            total_devices = row[0] or 0
            online = row[1] or 0
            offline = row[2] or 0
            registered = row[3] or 0
            unknown = row[4] or 0
            quant = row[5] or 0
            non_quant = row[6] or 0

            # 今日活跃用户（last_seen_at 在今天之内的用户，按 phone 去重）
            # 注意：devices.user_id 历史数据错乱，按 phone 反推真实归属
            cursor.execute("""
                SELECT COUNT(DISTINCT phone)
                FROM devices
                WHERE last_seen_at >= %s AND phone != '';
            """, [today_start])
            active_users_today = cursor.fetchone()[0] or 0

            # 本周新增用户
            cursor.execute("SELECT COUNT(*) FROM users WHERE created_at >= %s;", [week_ago])
            new_users_this_week = cursor.fetchone()[0] or 0

            # 今日新增设备
            cursor.execute("SELECT COUNT(*) FROM devices WHERE first_seen_at >= %s;", [today_start])
            new_devices_today = cursor.fetchone()[0] or 0

        return {
            'total_users': total_users,
            'total_devices': total_devices,
            'online_devices': online,
            'offline_devices': offline,
            'registered_devices': registered,
            'unknown_devices': unknown,
            'quant_devices': quant,
            'non_quant_devices': non_quant,
            'active_users_today': active_users_today,
            'new_users_this_week': new_users_this_week,
            'new_devices_today': new_devices_today,
        }

    def get_device_status_distribution(self) -> dict[str, Any]:
        """设备状态分布（饼图）

        与 get_overview 口径保持一致：包含所有状态（含 'registered'），
        便于前端饼图反映完整分布。
        """
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT status, COUNT(*) AS cnt
                FROM devices
                GROUP BY status
                ORDER BY cnt DESC;
            """)
            rows = cursor.fetchall()

        labels = []
        values = []
        colors = []
        for status, cnt in rows:
            labels.append(STATUS_LABELS.get(status, status))
            values.append(cnt)
            colors.append(STATUS_COLORS.get(status, '#8c8c8c'))

        return {
            'labels': labels,
            'values': values,
            'colors': colors,
        }

    def get_device_model_distribution(self, limit: int = 10) -> dict[str, Any]:
        """设备型号分布（柱状图）"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT model, COUNT(*) AS cnt
                FROM devices
                WHERE model != ''
                GROUP BY model
                ORDER BY cnt DESC
                LIMIT %s;
            """, [limit])
            rows = cursor.fetchall()

            labels = [row[0] for row in rows]
            values = [row[1] for row in rows]

            # 其他型号数量
            cursor.execute("SELECT COUNT(*) FROM devices;")
            total = cursor.fetchone()[0]
            accounted = sum(values)
            if accounted < total:
                labels.append('其他')
                values.append(total - accounted)

        return {
            'labels': labels,
            'values': values,
            'total_devices': total,
        }

    def get_device_registration_trends(self, period: str = 'month') -> dict[str, Any]:
        """设备注册趋势（折线图）"""
        now = datetime.now(timezone.utc)

        if period == 'week':
            days = 7
            fmt = '%m-%d'
            trunc = 'day'
        elif period == 'year':
            days = 365
            fmt = '%Y-%m'
            trunc = 'month'
        else:  # month
            days = 30
            fmt = '%m-%d'
            trunc = 'day'

        since = now - timedelta(days=days)

        with connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT
                    DATE_TRUNC(%s, first_seen_at) AS dt,
                    COUNT(*) AS device_count
                FROM devices
                WHERE first_seen_at >= %s
                GROUP BY dt
                ORDER BY dt;
            """, [trunc, since])
            device_rows = cursor.fetchall()

            cursor.execute(f"""
                SELECT
                    DATE_TRUNC(%s, created_at) AS dt,
                    COUNT(*) AS user_count
                FROM users
                WHERE created_at >= %s
                GROUP BY dt
                ORDER BY dt;
            """, [trunc, since])
            user_rows = cursor.fetchall()

        # 构建完整时间序列
        labels = []
        new_devices = []
        new_users = []

        # 将查询结果转为字典便于查找
        device_dict = {row[0].strftime(fmt): row[1] for row in device_rows}
        user_dict = {row[0].strftime(fmt): row[1] for row in user_rows}

        for i in range(days):
            d = since + timedelta(days=i)
            key = d.strftime(fmt)
            labels.append(key)
            new_devices.append(device_dict.get(key, 0))
            new_users.append(user_dict.get(key, 0))

        return {
            'period': period,
            'labels': labels,
            'new_devices': new_devices,
            'new_users': new_users,
        }

    def get_user_device_stats(self) -> dict[str, Any]:
        """用户设备统计

        设备归属依据 devices.phone 与 users.phone 匹配（应用层纠正），
        避免 devices.user_id 历史数据错乱导致的统计错误。
        """
        with connection.cursor() as cursor:
            # 每用户平均设备数（按 phone 聚合）
            cursor.execute("""
                SELECT
                    ROUND(AVG(device_count)::numeric, 2) AS avg_devices,
                    MAX(device_count) AS max_devices
                FROM (
                    SELECT phone, COUNT(*) AS device_count
                    FROM devices
                    WHERE phone != ''
                    GROUP BY phone
                ) sub;
            """)
            row = cursor.fetchone()
            avg_devices = row[0] or 0
            max_devices = row[1] or 0

            # 设备数量分布
            cursor.execute("""
                SELECT
                    CASE
                        WHEN device_count = 1 THEN '1 台设备'
                        WHEN device_count = 2 THEN '2 台设备'
                        WHEN device_count = 3 THEN '3 台设备'
                        ELSE '4 台及以上'
                    END AS label,
                    COUNT(*) AS cnt
                FROM (
                    SELECT phone, COUNT(*) AS device_count
                    FROM devices
                    WHERE phone != ''
                    GROUP BY phone
                ) sub
                GROUP BY label
                ORDER BY MIN(device_count);
            """)
            distribution = [{'label': row[0], 'count': row[1]} for row in cursor.fetchall()]

            # 设备最多的用户（按 phone 关联）
            cursor.execute("""
                SELECT u.username, COUNT(d.id) AS device_count
                FROM users u
                JOIN devices d ON u.phone = d.phone AND d.phone != ''
                GROUP BY u.id, u.username
                ORDER BY device_count DESC
                LIMIT 1;
            """)
            top_user_row = cursor.fetchone()

        most_active_user = None
        if top_user_row:
            most_active_user = {
                'username': top_user_row[0],
                'device_count': top_user_row[1],
            }

        return {
            'avg_devices_per_user': float(avg_devices),
            'max_devices_per_user': max_devices,
            'device_count_distribution': distribution,
            'most_active_user': most_active_user,
        }
