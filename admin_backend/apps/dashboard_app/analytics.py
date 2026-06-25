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
    浠〃鐩樻暟鎹垎鏋愮被銆?    鎵€鏈夋柟娉曞潎杩斿洖鍙洿鎺ョ敤浜庡墠绔浘琛ㄦ覆鏌撶殑鏁版嵁缁撴瀯銆?    """

    def get_overview(self) -> dict[str, Any]:
        """
        浠〃鐩樻瑙堬細鐢ㄦ埛鎬绘暟銆佽澶囨€绘暟銆佸湪绾?绂荤嚎鏁般€佷粖鏃ユ椿璺冪瓑銆?        浣跨敤鍘熺敓 SQL 鑱氬悎鏌ヨ浠ユ彁鍗囨€ц兘銆?        """
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - timedelta(days=7)

        with connection.cursor() as cursor:
            # 鐢ㄦ埛鎬绘暟
            cursor.execute("SELECT COUNT(*) FROM users;")
            total_users = cursor.fetchone()[0]

            # 璁惧鎬绘暟鍙婂悇鐘舵€佺粺璁?            cursor.execute("""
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

            # 浠婃棩娲昏穬鐢ㄦ埛锛坙ast_seen_at 鍦ㄤ粖澶╀箣鍐呯殑鐢ㄦ埛锛屾寜 phone 鍘婚噸锛?            # 娉ㄦ剰锛歞evices.user_id 鍘嗗彶鏁版嵁閿欎贡锛屾寜 phone 鍙嶆帹鐪熷疄褰掑睘
            cursor.execute("""
                SELECT COUNT(DISTINCT phone)
                FROM devices
                WHERE last_seen_at >= %s AND phone != '';
            """, [today_start])
            active_users_today = cursor.fetchone()[0] or 0

            # 鏈懆鏂板鐢ㄦ埛
            cursor.execute("SELECT COUNT(*) FROM users WHERE created_at >= %s;", [week_ago])
            new_users_this_week = cursor.fetchone()[0] or 0

            # 浠婃棩鏂板璁惧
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
        """璁惧鐘舵€佸垎甯冿紙楗煎浘锛?
        涓?get_overview 鍙ｅ緞淇濇寔涓€鑷达細鍖呭惈鎵€鏈夌姸鎬侊紙鍚?'registered'锛夛紝
        渚夸簬鍓嶇楗煎浘鍙嶆槧瀹屾暣鍒嗗竷銆?        """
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
        """璁惧鍨嬪彿鍒嗗竷锛堟煴鐘跺浘锛?""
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

            # 鍏朵粬鍨嬪彿鏁伴噺
            cursor.execute("SELECT COUNT(*) FROM devices;")
            total = cursor.fetchone()[0]
            accounted = sum(values)
            if accounted < total:
                labels.append('鍏朵粬')
                values.append(total - accounted)

        return {
            'labels': labels,
            'values': values,
            'total_devices': total,
        }

    def get_device_registration_trends(self, period: str = 'month') -> dict[str, Any]:
        """璁惧娉ㄥ唽瓒嬪娍锛堟姌绾垮浘锛?""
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

        # 鏋勫缓瀹屾暣鏃堕棿搴忓垪
        labels = []
        new_devices = []
        new_users = []

        # 灏嗘煡璇㈢粨鏋滆浆涓哄瓧鍏镐究浜庢煡鎵?        device_dict = {row[0].strftime(fmt): row[1] for row in device_rows}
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
        """鐢ㄦ埛璁惧缁熻

        璁惧褰掑睘渚濇嵁 devices.phone 涓?users.phone 鍖归厤锛堝簲鐢ㄥ眰绾犳锛夛紝
        閬垮厤 devices.user_id 鍘嗗彶鏁版嵁閿欎贡瀵艰嚧鐨勭粺璁￠敊璇€?        """
        with connection.cursor() as cursor:
            # 姣忕敤鎴峰钩鍧囪澶囨暟锛堟寜 phone 鑱氬悎锛?            cursor.execute("""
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

            # 璁惧鏁伴噺鍒嗗竷
            cursor.execute("""
                SELECT
                    CASE
                        WHEN device_count = 1 THEN '1 鍙拌澶?
                        WHEN device_count = 2 THEN '2 鍙拌澶?
                        WHEN device_count = 3 THEN '3 鍙拌澶?
                        ELSE '4 鍙板強浠ヤ笂'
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

            # 璁惧鏈€澶氱殑鐢ㄦ埛锛堟寜 phone 鍏宠仈锛?            cursor.execute("""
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
