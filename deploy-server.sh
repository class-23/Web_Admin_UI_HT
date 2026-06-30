#!/bin/bash
# ============================================================
# QuantClaw 管理端 - 服务器端一键部署脚本
# ============================================================
# 工作目录：/opt/workspecs
# 严格执行：除 /opt/workspecs 外，不在任何其他路径创建/修改/删除文件。
# ============================================================

set -e

DEPLOY_DIR="/opt/workspecs"

# 1) 路径自检
if [ "$(pwd)" != "$DEPLOY_DIR" ]; then
    echo "[ERROR] 请先 cd $DEPLOY_DIR 后再执行本脚本"
    echo "        当前路径: $(pwd)"
    exit 1
fi

echo "============================================"
echo " QuantClaw 管理端 - 服务器部署"
echo " 路径: $DEPLOY_DIR"
echo "============================================"

# 2) 确认关键文件存在
for f in Dockerfile docker-compose.yml docker-entrypoint.sh requirements.txt .env admin_backend frontend; do
    if [ ! -e "$f" ]; then
        echo "[FATAL] 缺少文件/目录: $f"
        echo "        请先执行 deploy-upload.ps1 上传文件，并 cp .env.example .env 填好配置"
        exit 1
    fi
done

# 3) 修正 docker-entrypoint.sh 行尾（防止 Windows CRLF 残留）
if file docker-entrypoint.sh | grep -q "CRLF"; then
    echo "[FIX] 检测到 CRLF 行尾，转 LF"
    sed -i 's/\r$//' docker-entrypoint.sh
    chmod +x docker-entrypoint.sh
fi
[ -f docker-entrypoint.sh ] && chmod +x docker-entrypoint.sh

# 4) 验证 .env
if [ ! -s .env ]; then
    echo "[FATAL] .env 不存在或为空"
    echo "        请执行: cp .env.example .env && vim .env"
    exit 1
fi

# 5) 停掉旧容器、清理旧镜像
echo ""
echo "[1/4] 清理旧容器/镜像 ..."
docker compose down 2>/dev/null || true
docker rmi -f quantclaw-admin:latest 2>/dev/null || true
docker builder prune -f 2>/dev/null || true
echo "  [OK]"

# 6) 构建并启动
echo ""
echo "[2/4] 构建镜像（--no-cache） ..."
docker compose build --no-cache
echo "  [OK]"

echo ""
echo "[3/4] 启动容器 ..."
docker compose up -d
echo "  [OK]"

# 7) 等待并校验
echo ""
echo "[4/4] 等待启动并校验 ..."
sleep 5
echo "  -- 容器状态 --"
docker ps -a --filter "name=quantclaw-web" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo ""
echo "  -- 启动日志（最近 30 行）--"
docker logs --tail 30 quantclaw-web

echo ""
echo "  -- 健康检查 --"
if curl -fsS http://localhost:8083/healthz; then
    echo "  [OK] /healthz 正常"
else
    echo "  [ERROR] /healthz 无响应"
    exit 1
fi

echo ""
echo "============================================"
echo " 部署完成！"
echo " 访问: http://6.6.6.66:8083/  (或经外部 nginx 反代)"
echo " 实时日志: docker logs -f quantclaw-web"
echo "============================================"
