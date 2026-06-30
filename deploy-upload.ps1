# ============================================================
# QuantClaw 管理端 - 项目文件上传脚本（Windows PowerShell）
# ============================================================
# 作用：把本项目 D:\Trae项目\Web_Admin_UI_HT 下"部署所需的子集"
#       用 scp 上传到服务器 /opt/workspecs/ 目录。
#
# 用法（在项目根目录 d:\Trae项目\Web_Admin_UI_HT 下执行）：
#   powershell -ExecutionPolicy Bypass -File .\deploy-upload.ps1
#
# 严格执行：仅上传到 /opt/workspecs，不在服务器其他路径创建任何文件。
# ============================================================

$ErrorActionPreference = "Stop"

$SERVER_USER   = "quant"
$SERVER_HOST   = "6.6.6.66"
$REMOTE_DIR    = "/opt/workspecs"

# 仅上传"部署相关"的文件/目录（与 .dockerignore 对齐）
# 不上传：nginx.conf（已删）、main.py、test_data.py、docs/、build.log
$ITEMS = @(
    "Dockerfile"
    "docker-compose.yml"
    "docker-entrypoint.sh"
    "requirements.txt"
    ".env.example"
    ".dockerignore"
    ".gitignore"
    "admin_backend"
    "frontend"
)

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " 上传目标: ${SERVER_USER}@${SERVER_HOST}:${REMOTE_DIR}" -ForegroundColor Cyan
Write-Host " 方式: scp（交互式输入密码）"                  -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# 1) 确保服务器目标目录存在
Write-Host "[1/3] 准备服务器目标目录 ${REMOTE_DIR} ..." -ForegroundColor Yellow
ssh ${SERVER_USER}@${SERVER_HOST} "mkdir -p ${REMOTE_DIR} && ls -ld ${REMOTE_DIR}"
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] 无法在服务器创建/列出目录，请检查 SSH 凭据" -ForegroundColor Red
    exit 1
}

# 2) 上传每个文件/目录
Write-Host ""
Write-Host "[2/3] 开始上传（每项会要求输入 SSH 密码）..." -ForegroundColor Yellow
foreach ($item in $ITEMS) {
    $local = Join-Path $PSScriptRoot $item
    if (-not (Test-Path $local)) {
        Write-Host "  [SKIP] 本地不存在: $item" -ForegroundColor DarkGray
        continue
    }
    Write-Host "  [SCP] $item -> ${SERVER_USER}@${SERVER_HOST}:${REMOTE_DIR}/" -ForegroundColor Green
    scp -r $local "${SERVER_USER}@${SERVER_HOST}:${REMOTE_DIR}/"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [ERROR] 上传失败: $item" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "[3/3] 上传完成，校验远端目录..." -ForegroundColor Yellow
ssh ${SERVER_USER}@${SERVER_HOST} "cd ${REMOTE_DIR} && ls -la && echo '---' && find . -maxdepth 2 -type f | sort"

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host " 上传成功。下一步：在远端执行 deploy-server.sh" -ForegroundColor Cyan
Write-Host "   ssh ${SERVER_USER}@${SERVER_HOST}" -ForegroundColor Cyan
Write-Host "   cd ${REMOTE_DIR}"                       -ForegroundColor Cyan
Write-Host "   cp .env.example .env && vim .env       # 填真实密钥与 DB" -ForegroundColor Cyan
Write-Host "   bash deploy-server.sh"                  -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
