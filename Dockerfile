# ============================================================
# QuantClaw 管理端 - Docker 构建文件
# ============================================================
# 构建阶段
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

# 安装编译依赖
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir --user gunicorn==22.0.0 && \
    pip install --no-cache-dir --user -r requirements.txt


# ============================================================
# 运行阶段
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=admin_backend.settings \
    PYTHONPATH=/app/admin_backend:/app \
    TZ=Asia/Shanghai

# 从构建阶段复制已安装的包
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# 安装运行时系统依赖（psql 用于入口脚本检测数据库就绪）
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq5 \
        postgresql-client \
        curl && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 复制项目代码
COPY admin_backend/ /app/admin_backend/
COPY frontend/ /app/frontend/
COPY docker-entrypoint.sh /app/docker-entrypoint.sh

# 关键：立刻把入口脚本额外复制到 /usr/local/bin（系统 PATH 目录），
# 后续任何 find -delete 都不会触碰 /usr/local/bin 下的文件，做最坏情况兜底
RUN cp /app/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh && \
    chmod +x /usr/local/bin/docker-entrypoint.sh && \
    chmod +x /app/docker-entrypoint.sh && \
    echo "[OK] /app/docker-entrypoint.sh 与 /usr/local/bin/docker-entrypoint.sh 就位"

# 创建 static 收集目录与 logs 目录
RUN mkdir -p /app/admin_backend/static /app/admin_backend/logs && \
    chmod 755 /app/admin_backend/logs

# 显式删除测试数据生成器（双重保险：.dockerignore 排除 + Dockerfile 主动删除）
# 该文件仅用于开发/测试环境，生产镜像中不应包含
RUN rm -f /app/test_data.py 2>/dev/null || true && \
    find /app -name "test_data.py" -type f -delete 2>/dev/null || true && \
    find /app -name "test_*.py" -type f -not -path "*/tests/*" -delete 2>/dev/null || true && \
    find /app -name "main.py" -type f -delete 2>/dev/null || true && \
    echo "[INFO] 已清理开发/测试专用脚本"

# 最终验证：脚本必须存在（任何位置）
RUN test -f /app/docker-entrypoint.sh || test -f /usr/local/bin/docker-entrypoint.sh && \
    echo "[OK] docker-entrypoint.sh 最终验证通过" || \
    (echo "[FATAL] docker-entrypoint.sh 缺失，build 失败" && exit 1)

EXPOSE 8000

# 优先用 /app/ 下的脚本，不存在则回退 /usr/local/bin
ENTRYPOINT ["/bin/sh", "-c", "exec /app/docker-entrypoint.sh || exec /usr/local/bin/docker-entrypoint.sh"]
