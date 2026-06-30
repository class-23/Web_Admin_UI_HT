# ============================================================
# QuantClaw 绠＄悊绔?- Docker 鏋勫缓鏂囦欢
# ============================================================
# 鏋勫缓闃舵
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

# 瀹夎缂栬瘧渚濊禆
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# 瀹夎 Python 渚濊禆
COPY requirements.txt .
RUN pip install --no-cache-dir --user gunicorn==22.0.0 && \
    pip install --no-cache-dir --user -r requirements.txt


# ============================================================
# 杩愯闃舵
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=admin_backend.settings \
    PYTHONPATH=/app/admin_backend:/app \
    TZ=Asia/Shanghai

# 浠庢瀯寤洪樁娈靛鍒跺凡瀹夎鐨勫寘
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# 瀹夎杩愯鏃剁郴缁熶緷璧栵紙psql 鐢ㄤ簬鍏ュ彛鑴氭湰妫€娴嬫暟鎹簱灏辩华锛?
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq5 \
        postgresql-client \
        curl && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 澶嶅埗椤圭洰浠ｇ爜
COPY admin_backend/ /app/admin_backend/
COPY frontend/ /app/frontend/
COPY docker-entrypoint.sh /app/docker-entrypoint.sh

# 鍏抽敭锛氱珛鍒绘妸鍏ュ彛鑴氭湰棰濆澶嶅埗鍒?/usr/local/bin锛堢郴缁?PATH 鐩綍锛夛紝
# 鍚庣画浠讳綍 find -delete 閮戒笉浼氳Е纰?/usr/local/bin 涓嬬殑鏂囦欢锛屽仛鏈€鍧忔儏鍐靛厹搴?
RUN cp /app/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh && \
    chmod +x /usr/local/bin/docker-entrypoint.sh && \
    chmod +x /app/docker-entrypoint.sh && \
    echo "[OK] /app/docker-entrypoint.sh 涓?/usr/local/bin/docker-entrypoint.sh 灏变綅"

# 鍒涘缓 static 鏀堕泦鐩綍涓?logs 鐩綍
RUN mkdir -p /app/admin_backend/static /app/admin_backend/logs && \
    chmod 755 /app/admin_backend/logs

# 鏄惧紡鍒犻櫎娴嬭瘯鏁版嵁鐢熸垚鍣紙鍙岄噸淇濋櫓锛?dockerignore 鎺掗櫎 + Dockerfile 涓诲姩鍒犻櫎锛?# 璇ユ枃浠朵粎鐢ㄤ簬寮€鍙?娴嬭瘯鐜锛岀敓浜ч暅鍍忎腑涓嶅簲鍖呭惈
RUN rm -f /app/test_data.py 2>/dev/null || true && \
    find /app -name "test_data.py" -type f -delete 2>/dev/null || true && \
    find /app -name "test_*.py" -type f -not -path "*/tests/*" -delete 2>/dev/null || true && \
    find /app -name "main.py" -type f -delete 2>/dev/null || true && \
    echo "[INFO] 宸叉竻鐞嗗紑鍙?娴嬭瘯涓撶敤鑴氭湰"

# 鏈€缁堥獙璇侊細鑴氭湰蹇呴』瀛樺湪锛堜换浣曚綅缃級
RUN test -f /app/docker-entrypoint.sh || test -f /usr/local/bin/docker-entrypoint.sh && \
    echo "[OK] docker-entrypoint.sh 鏈€缁堥獙璇侀€氳繃" || \
    (echo "[FATAL] docker-entrypoint.sh 缂哄け锛宐uild 澶辫触" && exit 1)

EXPOSE 8000

# 浼樺厛鐢?/app/ 涓嬬殑鑴氭湰锛屼笉瀛樺湪鍒欏洖閫€ /usr/local/bin
# 直接执行入口脚本（Dockerfile 已确保脚本存在于 /app/ 下）
ENTRYPOINT ["/app/docker-entrypoint.sh"]
