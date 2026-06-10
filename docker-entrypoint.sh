#!/bin/bash
# ============================================================
# QuantClaw 管理端 - Docker 容器启动脚本
# ============================================================
set -e

echo "============================================"
echo " QuantClaw 管理端 - 容器启动中..."
echo "============================================"

# 等待 PostgreSQL 就绪（最多重试 60 次 × 2 秒 = 120 秒）
if [ -n "$PG_HOST" ]; then
    echo "[1/5] 等待 PostgreSQL 就绪 (${PG_HOST}:${PG_PORT:-5432}/${PG_DBNAME})..."
    MAX_TRIES=60
    TRY=0
    until PGPASSWORD=$PG_PASSWORD psql -h "$PG_HOST" -p "${PG_PORT:-5432}" -U "$PG_USER" -d "$PG_DBNAME" -c '\q' 2>/dev/null; do
        TRY=$((TRY+1))
        if [ $TRY -ge $MAX_TRIES ]; then
            echo "  [ERROR] PostgreSQL 在 ${MAX_TRIES} 次重试后仍不可用，启动失败。"
            exit 1
        fi
        echo "  -> PostgreSQL 未就绪，等待 2 秒... (${TRY}/${MAX_TRIES})"
        sleep 2
    done
    echo "  [OK] PostgreSQL 已就绪"
fi

# 收集 Django 静态文件（admin 静态资源等）
echo "[2/5] 收集 Django 静态文件..."
cd /app/admin_backend
python manage.py collectstatic --noinput --clear 2>&1
echo "  [OK] Django 静态文件收集完成"

# 把前端资源（css/js/assets/lib）一并复制到 STATIC_ROOT，
# 这样 Nginx 在 DEBUG=False 模式下也能直接通过 /css/ /js/ 等路径服务
echo "[3/5] 收集前端资源（css/js/assets/lib）..."
STATIC_DIR="/app/admin_backend/static"
mkdir -p "$STATIC_DIR/css" "$STATIC_DIR/js" "$STATIC_DIR/assets" "$STATIC_DIR/lib"
[ -d /app/frontend/css ]    && cp -r /app/frontend/css/*    "$STATIC_DIR/css/"    2>/dev/null || true
[ -d /app/frontend/js ]     && cp -r /app/frontend/js/*     "$STATIC_DIR/js/"     2>/dev/null || true
[ -d /app/frontend/assets ] && cp -r /app/frontend/assets/* "$STATIC_DIR/assets/" 2>/dev/null || true
[ -d /app/frontend/lib ]    && cp -r /app/frontend/lib/*    "$STATIC_DIR/lib/"    2>/dev/null || true
echo "  [OK] 前端资源已就位"

# 执行数据库迁移
echo "[4/5] 执行数据库迁移..."
python manage.py migrate --noinput 2>&1
echo "  [OK] 数据库迁移完成"

echo "[5/5] 启动 Gunicorn 服务器..."
echo "============================================"
echo "  Django 配置:"
echo "  - DB: ${PG_HOST:-localhost}:${PG_PORT:-5432}/${PG_DBNAME:-quantclaw}"
echo "  - DEBUG: ${DJANGO_DEBUG:-False}"
echo "  - ALLOWED_HOSTS: ${DJANGO_ALLOWED_HOSTS:-*}"
echo "============================================"

# 启动 Gunicorn
exec gunicorn admin_backend.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers ${GUNICORN_WORKERS:-4} \
    --threads ${GUNICORN_THREADS:-2} \
    --worker-class sync \
    --worker-tmp-dir /dev/shm \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --log-level ${GUNICORN_LOG_LEVEL:-info} \
    --access-logformat '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'
