#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库测试数据生成脚本
========================
根据 databases.md 中定义的表结构，使用 faker 库生成符合各字段类型和约束条件的假数据，
并插入到 PostgreSQL 测试数据库中。

使用方式：
    python generate_test_data.py

连接信息：
    host=localhost, port=5432, user=quant, password=open123456, dbname=text_quantclaw
"""

import json
import random
import hashlib
import string
import uuid
from datetime import datetime, timedelta, timezone
import psycopg2
from psycopg2 import extras, errors
from faker import Faker

# ============================================================
# 配置
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "user": "quant",
    "password": "open123456",
    "dbname": "text_quantclaw",
}

# 设备生成数量配置（每用户随机 1~3 台）
DEVICES_PER_USER_MIN = 1
DEVICES_PER_USER_MAX = 3

# 权限角色常量
ROLE_REGULAR = "role_usr_8f7d"

# 设备状态枚举
DEVICE_STATUSES = ["registered", "online", "offline", "unknown"]

fake = Faker("zh_CN")

# ============================================================
# 数据库连接
# ============================================================


def get_connection():
    """获取数据库连接"""
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


def cleanup_data(conn):
    """清空所有测试数据（按外键依赖顺序删除，使脚本可重复执行）"""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM admin_operation_logs;")
        cur.execute("DELETE FROM auth_user_groups;")
        cur.execute("DELETE FROM auth_user_user_permissions;")
        cur.execute("DELETE FROM auth_group_permissions;")
        cur.execute("DELETE FROM django_admin_log;")
        cur.execute("DELETE FROM django_session;")
        cur.execute("DELETE FROM device_versions;")
        cur.execute("DELETE FROM devices;")
        cur.execute("DELETE FROM ssh_configs;")
        cur.execute("DELETE FROM settings;")
        cur.execute("DELETE FROM auth_user;")
        cur.execute("DELETE FROM auth_group;")
        cur.execute("DELETE FROM auth_permission;")
        cur.execute("DELETE FROM django_content_type;")
        cur.execute("DELETE FROM django_migrations;")
        cur.execute("DELETE FROM users;")
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("ALTER SEQUENCE users_id_seq RESTART WITH 1;")
        cur.execute("ALTER SEQUENCE devices_id_seq RESTART WITH 1;")
    conn.commit()
    print("[OK] 已清空所有旧数据并重置自增序列")


# ============================================================
# 建表 / 建枚举
# ============================================================


def create_schema(conn):
    """创建数据库 schema（枚举类型 + 表结构 + 索引）"""
    ddl_statements = [
        # 设备状态枚举类型
        """
        DO $$ BEGIN
            CREATE TYPE device_status AS ENUM ('registered', 'online', 'offline', 'unknown');
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
        """,
        # 用户表
        """
        CREATE TABLE IF NOT EXISTS users (
            id              SERIAL PRIMARY KEY,
            phone           VARCHAR(20) NOT NULL,
            username        VARCHAR(50) NOT NULL,
            password        VARCHAR(255) NOT NULL,
            password_changed_at TIMESTAMPTZ DEFAULT NOW(),
            role            VARCHAR(32) NOT NULL DEFAULT 'role_usr_8f7d',
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            updated_at      TIMESTAMPTZ DEFAULT NOW()
        );
        """,
        # 设备表
        """
        CREATE TABLE IF NOT EXISTS devices (
            id              SERIAL PRIMARY KEY,
            user_id         INTEGER NOT NULL DEFAULT 1 REFERENCES users(id) ON DELETE CASCADE,
            device_name     VARCHAR(100) NOT NULL DEFAULT '',
            mac             VARCHAR(17) NOT NULL,
            hostname        VARCHAR(128) NOT NULL DEFAULT '',
            model           VARCHAR(128) NOT NULL DEFAULT '',
            firmware_version VARCHAR(64) NOT NULL DEFAULT '',
            ip              VARCHAR(64) NOT NULL DEFAULT '',
            ssid            VARCHAR(128) NOT NULL DEFAULT '',
            internet_available BOOLEAN NOT NULL DEFAULT FALSE,
            status          device_status NOT NULL DEFAULT 'registered',
            heartbeat_interval_sec INTEGER NOT NULL DEFAULT 60,
            ttyd_enabled    BOOLEAN NOT NULL DEFAULT FALSE,
            ttyd_port       INTEGER NOT NULL DEFAULT 7681,
            mdns_host       VARCHAR(128) NOT NULL DEFAULT '',
            http_port       INTEGER NOT NULL DEFAULT 80,
            access_scope    VARCHAR(32) NOT NULL DEFAULT 'lan',
            interfaces_json TEXT,
            device_secret   VARCHAR(100) NOT NULL DEFAULT '',
            is_quant        BOOLEAN NOT NULL DEFAULT FALSE,
            paired_at       TIMESTAMPTZ,
            first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            last_seen_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            phone           VARCHAR(20) NOT NULL DEFAULT ''
        );
        """,
        # SSH 配置表
        """
        CREATE TABLE IF NOT EXISTS ssh_configs (
            user_id         INTEGER NOT NULL PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            host            VARCHAR(255) DEFAULT '',
            port            INTEGER DEFAULT 22,
            username        VARCHAR(100) DEFAULT '',
            password        VARCHAR(255) DEFAULT '',
            remote_path     VARCHAR(500) DEFAULT '/home/quant',
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            updated_at      TIMESTAMPTZ DEFAULT NOW()
        );
        """,
        # 系统设置表
        """
        CREATE TABLE IF NOT EXISTS settings (
            user_id         INTEGER NOT NULL PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            data            JSONB NOT NULL DEFAULT '{}',
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            updated_at      TIMESTAMPTZ DEFAULT NOW()
        );
        """,
    ]

    # 索引（使用 IF NOT EXISTS 兼容 PostgreSQL 9.5+）
    index_statements = [
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_phone ON users(phone);",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username);",
        "CREATE INDEX IF NOT EXISTS idx_devices_user_id ON devices(user_id);",
        "CREATE INDEX IF NOT EXISTS idx_devices_mac ON devices(mac);",
        "CREATE INDEX IF NOT EXISTS idx_devices_last_seen_at ON devices(last_seen_at);",
        "CREATE INDEX IF NOT EXISTS idx_devices_status ON devices(status);",
    ]

    with conn.cursor() as cur:
        for stmt in ddl_statements:
            cur.execute(stmt)
        for stmt in index_statements:
            cur.execute(stmt)
    conn.commit()
    print("[OK] 数据库 schema 创建完成（枚举类型 + 4 张表 + 6 个索引）")


# ============================================================
# 数据生成器
# ============================================================


def generate_users(count):
    """生成用户假数据"""
    users = []
    now = datetime.now(timezone.utc)

    for i in range(count):
        role = ROLE_REGULAR

        phone = fake.unique.phone_number()
        # 确保手机号格式为纯数字且长度不超过20
        phone = "1" + "".join(random.choices(string.digits, k=10))

        username = fake.unique.user_name()
        # 确保用户名不超过50字符
        username = username[:50]

        # 生成 bcrypt 格式的假密码哈希
        raw_password = fake.password(length=12)
        password_hash = "$2b$12$" + hashlib.sha256(raw_password.encode()).hexdigest()[:53]

        days_ago = random.randint(0, 7)
        created_at = now - timedelta(days=days_ago, hours=random.randint(0, 23), minutes=random.randint(0, 59))
        password_changed_at = created_at + timedelta(minutes=random.randint(0, 60))

        users.append({
            "phone": phone,
            "username": username,
            "password": password_hash,
            "password_changed_at": password_changed_at,
            "role": role,
            "created_at": created_at,
            "updated_at": created_at,
        })

    return users


def generate_mac():
    """生成合法的 MAC 地址"""
    # 生成格式如 b8:27:eb:12:34:56 的 MAC 地址
    octets = [random.randint(0, 255) for _ in range(6)]
    # 确保第一个字节是偶数（单播地址）
    octets[0] = octets[0] & 0xFE
    return ":".join(f"{o:02x}" for o in octets)


def generate_ip():
    """生成局域网 IP 地址"""
    prefix = random.choice(["192.168", "10.0", "172.16"])
    if prefix == "192.168":
        subnet = random.randint(0, 255)
        host = random.randint(1, 254)
        return f"{prefix}.{subnet}.{host}"
    elif prefix == "10.0":
        return f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
    else:
        return f"172.16.{random.randint(0,255)}.{random.randint(1,254)}"


def generate_interfaces_json(primary_ip):
    """生成网络接口 JSON 字符串"""
    interfaces = [
        {
            "name": "eth0",
            "ip": primary_ip,
            "type": "ethernet",
        },
        {
            "name": "wlan0",
            "ip": generate_ip(),
            "type": "wifi",
        },
    ]
    return json.dumps(interfaces, ensure_ascii=False)


def generate_device_secret():
    """生成设备连接密钥"""
    return hashlib.sha256(uuid.uuid4().hex.encode()).hexdigest()[:32]


def generate_devices_for_user(user_id, user_created_at):
    """为指定用户生成设备假数据"""
    devices = []
    device_count = random.randint(DEVICES_PER_USER_MIN, DEVICES_PER_USER_MAX)
    now = datetime.now(timezone.utc)

    models = [
        "Raspberry Pi 4 Model B",
        "Raspberry Pi 5",
        "Raspberry Pi 3 Model B+",
        "NVIDIA Jetson Nano",
        "Orange Pi 5",
        "Rock Pi 4",
        "Khadas VIM3",
        "ASUS Tinker Board",
    ]

    firmware_versions = ["1.0.0", "1.1.2", "2.0.0-beta", "1.5.3", "2.1.0"]

    for i in range(device_count):
        days_ago = random.randint(0, min(7, (now - user_created_at).days + 1))
        first_seen = now - timedelta(days=days_ago, hours=random.randint(0, 23), minutes=random.randint(0, 59))
        last_seen = first_seen + timedelta(
            hours=random.randint(1, 72),
            minutes=random.randint(0, 59),
        )

        # 确保 last_seen 不超过当前时间
        if last_seen > now:
            last_seen = now

        status = random.choice(DEVICE_STATUSES)
        ip = generate_ip()
        mac = generate_mac()

        devices.append({
            "user_id": user_id,
            "device_name": f"设备-{fake.word()}-{random.randint(1, 99)}",
            "mac": mac,
            "hostname": fake.hostname()[:128],
            "model": random.choice(models),
            "firmware_version": random.choice(firmware_versions),
            "ip": ip,
            "ssid": f"{fake.word().upper()}-{random.choice(['5G', '2.4G', 'IoT'])}" if random.random() > 0.3 else "",
            "internet_available": random.choice([True, False]),
            "status": status,
            "heartbeat_interval_sec": random.choice([30, 60, 90, 120]),
            "ttyd_enabled": random.choice([True, False]),
            "ttyd_port": random.choice([7681, 8080, 8888]),
            "mdns_host": f"{fake.word()}.local" if random.random() > 0.5 else "",
            "http_port": random.choice([80, 8080, 3000]),
            "access_scope": random.choice(["lan", "wan"]),
            "interfaces_json": generate_interfaces_json(ip),
            "device_secret": generate_device_secret(),
            "is_quant": random.choice([True, False]),
            "paired_at": first_seen + timedelta(minutes=random.randint(1, 120)) if random.random() > 0.3 else None,
            "first_seen_at": first_seen,
            "last_seen_at": last_seen,
            "created_at": first_seen,
            "updated_at": last_seen,
            "phone": "1" + "".join(random.choices(string.digits, k=10)),
        })

    return devices


def generate_ssh_config(user_id, device_ip=None):
    """生成 SSH 配置假数据"""
    now = datetime.now(timezone.utc)
    return {
        "user_id": user_id,
        "host": device_ip or generate_ip(),
        "port": random.choice([22, 2222, 22222]),
        "username": fake.user_name()[:100],
        "password": hashlib.sha256(fake.password().encode()).hexdigest()[:32],
        "remote_path": random.choice(["/home/quant", "/home/admin", "/opt/quantclaw"]),
        "created_at": now,
        "updated_at": now,
    }


def generate_settings(user_id):
    """生成系统设置 JSONB 假数据"""
    now = datetime.now(timezone.utc)
    settings_data = {
        "theme": random.choice(["light", "dark", "auto"]),
        "language": random.choice(["zh-CN", "en-US"]),
        "chunk_size": random.choice([1024, 2048, 4096, 8192]),
        "user_defaults": {
            "default_remote_path": "/home/quant",
            "default_editor": random.choice(["vim", "nano", "vscode"]),
            "auto_connect": random.choice([True, False]),
        },
        "rules": {
            "file_management": {
                "show_hidden_files": random.choice([True, False]),
                "confirm_before_delete": True,
                "max_upload_size_mb": random.choice([100, 200, 500]),
            },
            "terminal": {
                "font_size": random.choice([12, 14, 16]),
                "font_family": random.choice(["Consolas", "Fira Code", "JetBrains Mono"]),
                "cursor_style": random.choice(["block", "underline", "bar"]),
            },
        },
        "notifications": {
            "device_online": random.choice([True, False]),
            "device_offline": True,
            "firmware_update": random.choice([True, False]),
        },
    }
    return {
        "user_id": user_id,
        "data": json.dumps(settings_data, ensure_ascii=False),
        "created_at": now,
        "updated_at": now,
    }


# ============================================================
# 数据插入
# ============================================================


def insert_users(conn, users):
    """插入用户数据"""
    sql = """
        INSERT INTO users (phone, username, password, password_changed_at, role, created_at, updated_at)
        VALUES (%(phone)s, %(username)s, %(password)s, %(password_changed_at)s, %(role)s, %(created_at)s, %(updated_at)s)
        RETURNING id;
    """
    with conn.cursor() as cur:
        user_ids = []
        for u in users:
            cur.execute(sql, u)
            user_id = cur.fetchone()[0]
            user_ids.append(user_id)
    conn.commit()
    print(f"[OK] 插入 {len(users)} 条用户数据")
    return user_ids


def insert_devices(conn, devices):
    """插入设备数据"""
    sql = """
        INSERT INTO devices (
            user_id, device_name, mac, hostname, model, firmware_version,
            ip, ssid, internet_available, status, heartbeat_interval_sec,
            ttyd_enabled, ttyd_port, mdns_host, http_port, access_scope,
            interfaces_json, device_secret, is_quant, paired_at,
            first_seen_at, last_seen_at, created_at, updated_at, phone
        ) VALUES (
            %(user_id)s, %(device_name)s, %(mac)s, %(hostname)s, %(model)s, %(firmware_version)s,
            %(ip)s, %(ssid)s, %(internet_available)s, %(status)s, %(heartbeat_interval_sec)s,
            %(ttyd_enabled)s, %(ttyd_port)s, %(mdns_host)s, %(http_port)s, %(access_scope)s,
            %(interfaces_json)s, %(device_secret)s, %(is_quant)s, %(paired_at)s,
            %(first_seen_at)s, %(last_seen_at)s, %(created_at)s, %(updated_at)s, %(phone)s
        );
    """
    with conn.cursor() as cur:
        for d in devices:
            cur.execute(sql, d)
    conn.commit()
    print(f"[OK] 插入 {len(devices)} 条设备数据")


def insert_ssh_configs(conn, ssh_configs):
    """插入 SSH 配置数据"""
    sql = """
        INSERT INTO ssh_configs (user_id, host, port, username, password, remote_path, created_at, updated_at)
        VALUES (%(user_id)s, %(host)s, %(port)s, %(username)s, %(password)s, %(remote_path)s, %(created_at)s, %(updated_at)s)
        ON CONFLICT (user_id) DO NOTHING;
    """
    with conn.cursor() as cur:
        for s in ssh_configs:
            cur.execute(sql, s)
    conn.commit()
    print(f"[OK] 插入 {len(ssh_configs)} 条 SSH 配置数据")


def insert_settings(conn, settings_list):
    """插入系统设置数据"""
    sql = """
        INSERT INTO settings (user_id, data, created_at, updated_at)
        VALUES (%(user_id)s, %(data)s, %(created_at)s, %(updated_at)s)
        ON CONFLICT (user_id) DO NOTHING;
    """
    with conn.cursor() as cur:
        for s in settings_list:
            cur.execute(sql, s)
    conn.commit()
    print(f"[OK] 插入 {len(settings_list)} 条系统设置数据")


# ============================================================
# 数据验证
# ============================================================


def verify_data(conn):
    """验证数据插入是否正确"""
    print("\n" + "=" * 60)
    print("数据验证")
    print("=" * 60)

    with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
        # 1. 验证用户表
        cur.execute("SELECT COUNT(*) AS cnt FROM users;")
        user_count = cur.fetchone()["cnt"]
        print(f"\n  [users 表] 总记录数: {user_count}")

        cur.execute("""
            SELECT role, COUNT(*) AS cnt FROM users 
            GROUP BY role ORDER BY role;
        """)
        for row in cur.fetchall():
            print(f"    - {row['role']}: {row['cnt']} 人")

        # 2. 验证设备表
        cur.execute("SELECT COUNT(*) AS cnt FROM devices;")
        device_count = cur.fetchone()["cnt"]
        print(f"\n  [devices 表] 总记录数: {device_count}")

        cur.execute("""
            SELECT status, COUNT(*) AS cnt FROM devices 
            GROUP BY status ORDER BY status;
        """)
        for row in cur.fetchall():
            print(f"    - {row['status']}: {row['cnt']} 台")

        cur.execute("""
            SELECT u.username, COUNT(d.id) AS device_count
            FROM users u LEFT JOIN devices d ON u.id = d.user_id
            GROUP BY u.id, u.username
            ORDER BY device_count DESC
            LIMIT 5;
        """)
        print("\n    用户设备数 TOP 5:")
        for row in cur.fetchall():
            print(f"    - {row['username']}: {row['device_count']} 台设备")

        # 3. 验证 SSH 配置表
        cur.execute("SELECT COUNT(*) AS cnt FROM ssh_configs;")
        ssh_count = cur.fetchone()["cnt"]
        print(f"\n  [ssh_configs 表] 总记录数: {ssh_count}")

        # 4. 验证设置表
        cur.execute("SELECT COUNT(*) AS cnt FROM settings;")
        settings_count = cur.fetchone()["cnt"]
        print(f"\n  [settings 表] 总记录数: {settings_count}")

        # 5. 验证外键完整性
        cur.execute("""
            SELECT COUNT(*) AS cnt FROM devices d
            LEFT JOIN users u ON d.user_id = u.id
            WHERE u.id IS NULL;
        """)
        orphan_devices = cur.fetchone()["cnt"]
        print(f"\n  [外键完整性] 孤立设备数: {orphan_devices}（应为 0）")

        cur.execute("""
            SELECT COUNT(*) AS cnt FROM ssh_configs s
            LEFT JOIN users u ON s.user_id = u.id
            WHERE u.id IS NULL;
        """)
        orphan_ssh = cur.fetchone()["cnt"]
        print(f"  [外键完整性] 孤立 SSH 配置数: {orphan_ssh}（应为 0）")

        # 6. 展示部分样例数据
        print("\n" + "-" * 40)
        print("样例数据展示")
        print("-" * 40)

        print("\n  [用户样例]")
        cur.execute("""
            SELECT id, phone, username, role, created_at 
            FROM users ORDER BY id LIMIT 3;
        """)
        for row in cur.fetchall():
            print(f"    ID={row['id']} | {row['phone']} | {row['username']} | {row['role']} | {row['created_at']}")

        print("\n  [设备样例]")
        cur.execute("""
            SELECT d.id, d.device_name, d.mac, d.ip, d.status, d.model, u.username
            FROM devices d JOIN users u ON d.user_id = u.id
            ORDER BY d.id LIMIT 3;
        """)
        for row in cur.fetchall():
            print(f"    ID={row['id']} | {row['device_name']} | {row['mac']} | {row['ip']} | {row['status']} | {row['username']}")

        print("\n  [SSH 配置样例]")
        cur.execute("""
            SELECT s.user_id, s.host, s.port, s.username, s.remote_path, u.username AS owner
            FROM ssh_configs s JOIN users u ON s.user_id = u.id
            LIMIT 3;
        """)
        for row in cur.fetchall():
            print(f"    user_id={row['user_id']} | host={row['host']}:{row['port']} | {row['username']}@{row['remote_path']} | 归属: {row['owner']}")

        print("\n  [设置样例]")
        cur.execute("""
            SELECT s.user_id, s.data, u.username
            FROM settings s JOIN users u ON s.user_id = u.id
            LIMIT 2;
        """)
        for row in cur.fetchall():
            data_obj = row["data"]
            theme = data_obj.get("theme", "N/A") if isinstance(data_obj, dict) else "N/A"
            lang = data_obj.get("language", "N/A") if isinstance(data_obj, dict) else "N/A"
            print(f"    user_id={row['user_id']} | theme={theme} | language={lang} | 归属: {row['username']}")


# ============================================================
# 交互式菜单
# ============================================================


def menu_generate_data(conn):
    """选项一：生成用户及设备数据"""
    print("\n" + "=" * 60)
    print("  生成用户及设备数据")
    print("=" * 60)

    # 输入用户数量
    while True:
        try:
            user_input = input("\n请输入要生成的用户数量（回车默认 10）：").strip()
            if user_input == "":
                user_count = 10
                break
            user_count = int(user_input)
            if user_count <= 0:
                print("[错误] 用户数量必须大于 0，请重新输入。")
                continue
            if user_count > 1000:
                print("[错误] 单次最多生成 1000 个用户，请重新输入。")
                continue
            break
        except ValueError:
            print("[错误] 请输入有效的数字。")

    print(f"\n即将生成 {user_count} 个用户，每用户随机 {DEVICES_PER_USER_MIN}~{DEVICES_PER_USER_MAX} 台设备。")
    confirm = "y".strip().lower()
    if confirm and confirm != "y":
        print("[取消] 已取消数据生成操作。")
        return

    try:
        # 1. 创建 schema
        print("\n[1/3] 确保数据库 schema 存在...")
        create_schema(conn)

        # 2. 生成并插入数据
        print("\n[2/3] 生成并插入数据...")
        users = generate_users(user_count)
        print(f"  - 生成 {len(users)} 个用户")

        user_ids = insert_users(conn, users)

        all_devices = []
        all_ssh_configs = []
        all_settings = []

        for i, uid in enumerate(user_ids):
            user_devices = generate_devices_for_user(uid, users[i]["created_at"])
            all_devices.extend(user_devices)

            device_ip = user_devices[0]["ip"] if user_devices else None
            all_ssh_configs.append(generate_ssh_config(uid, device_ip))
            all_settings.append(generate_settings(uid))

        print(f"  - 生成 {len(all_devices)} 台设备（每用户 {DEVICES_PER_USER_MIN}~{DEVICES_PER_USER_MAX} 台）")
        print(f"  - 生成 {len(all_ssh_configs)} 条 SSH 配置")
        print(f"  - 生成 {len(all_settings)} 条系统设置")

        insert_devices(conn, all_devices)
        insert_ssh_configs(conn, all_ssh_configs)
        insert_settings(conn, all_settings)

        # 3. 验证
        print("\n[3/3] 验证数据...")
        verify_data(conn)

        print("\n[成功] 数据生成完毕！")

    except Exception as e:
        conn.rollback()
        print(f"\n[失败] 数据生成出错: {e}")
        raise


def menu_cleanup(conn):
    """选项二：清空数据库中所有表结构及数据"""
    print("\n" + "=" * 60)
    print("  清空数据库")
    print("=" * 60)
    print("\n正在删除以下表及枚举类型：")
    print("  - admin_operation_logs（管理操作日志）")
    print("  - auth_group（认证组）")
    print("  - auth_group_permissions（组权限关联）")
    print("  - auth_permission（权限定义）")
    print("  - auth_user（认证用户）")
    print("  - auth_user_groups（用户组关联）")
    print("  - auth_user_user_permissions（用户权限关联）")
    print("  - device_versions（设备版本）")
    print("  - devices（设备表）")
    print("  - django_admin_log（Django管理日志）")
    print("  - django_content_type（内容类型）")
    print("  - django_migrations（迁移记录）")
    print("  - django_session（会话管理）")
    print("  - ssh_configs（SSH配置表）")
    print("  - settings（系统设置表）")
    print("  - users（用户表）")
    print("  - device_status 枚举类型")

    try:
        with conn.cursor() as cur:
            # 按依赖顺序删除所有表（CASCADE会自动处理外键依赖）
            cur.execute("""
                DROP TABLE IF EXISTS 
                    admin_operation_logs,
                    auth_user_groups,
                    auth_user_user_permissions,
                    auth_group_permissions,
                    django_admin_log,
                    django_session,
                    device_versions,
                    devices,
                    ssh_configs,
                    settings,
                    auth_user,
                    auth_group,
                    auth_permission,
                    django_content_type,
                    django_migrations,
                    users
                CASCADE;
            """)
            # 删除枚举类型
            cur.execute("DROP TYPE IF EXISTS device_status CASCADE;")
        
        conn.commit()
        print("\n[成功] 所有表及枚举类型已删除。")

    except Exception as e:
        conn.rollback()
        print(f"\n[失败] 清空操作出错: {e}")
        raise

def show_menu():
    """显示主菜单"""
    print()
    print("=" * 60)
    print("  QuantClaw 数据库测试数据管理工具")
    print("=" * 60)
    print(f"  目标数据库: {DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}")
    print()
    print("  请选择操作：")
    print("    [1] 生成用户及设备数据")
    print("    [2] 清空数据库中所有表结构及数据")
    print("    [0] 退出")
    print("-" * 60)


def main():
    """主入口：交互式菜单"""
    print("=" * 60)
    print("  QuantClaw 数据库测试数据管理工具")
    print("=" * 60)

    # 连接数据库
    try:
        conn = get_connection()
        print("[OK] 数据库连接成功")
    except Exception as e:
        print(f"[失败] 无法连接数据库: {e}")
        return

    try:
        while True:
            show_menu()
            choice = input("请输入选项编号：").strip()

            if choice == "1":
                menu_generate_data(conn)
            elif choice == "2":
                menu_cleanup(conn)
            elif choice == "0":
                print("\n[退出] 感谢使用，再见！")
                break
            else:
                print(f"\n[错误] 无效选项 '{choice}'，请输入 1、2 或 0。")

    except KeyboardInterrupt:
        print("\n\n[退出] 操作已取消。")
    except Exception as e:
        print(f"\n[错误] 程序异常: {e}")
    finally:
        conn.close()
        print("[INFO] 数据库连接已关闭")


if __name__ == "__main__":
    main()