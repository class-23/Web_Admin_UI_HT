# QuantClaw 云端管理后台

> Django + DRF + PostgreSQL 管理后台，支持 OTA 版本发布与专家系统云端管理。

## 快速启动

```bash
# 1. 复制环境变量
cp .env.example .env
# 编辑 .env 填入必要配置（至少 DJANGO_SECRET_KEY、数据库）

# 2. 运行
python admin_backend/manage.py migrate
python admin_backend/manage.py runserver 0.0.0.0:8000
```

## 专家系统接入指南

### 必填环境变量

```ini
# 存储后端切换（local 用于开发，oss 用于生产）
STORAGE_BACKEND=local

# OSS 配置（仅 STORAGE_BACKEND=oss 时必填）
OSS_ACCESS_KEY_ID=
OSS_ACCESS_KEY_SECRET=
OSS_ENDPOINT=https://oss-cn-shanghai.aliyuncs.com
OSS_BUCKET=your-bucket-name
OSS_CDN_DOMAIN=        # 可选，CDN 域名

# 专家包 Object Key 业务前缀（必填，拒绝空值落到 bucket 根目录）
OSS_KEY_PREFIX=expert-packages/

# 下载签名密钥（必填，dev/test 可用固定值，production 用 openssl rand -hex 32 生成）
EXPERT_DOWNLOAD_SIGN_KEY=b1551b44ca139121be2712ca3346debacf2425f13f3ef17367a19de3736ba48d
# 签名 URL 有效期（秒）
EXPERT_DOWNLOAD_TTL_SECONDS=600
```

### 切换到 OSS 存储

1. 填写 `.env` 中 `OSS_*` 配置项
2. 设置 `STORAGE_BACKEND=oss`
3. 验证 OSS 通路：

```bash
python admin_backend/manage.py oss_smoke_test
```

如果全部通过（13/13），说明 OSS 配置正确。

### 注入首版种子（4 单专家 + 2 专家团）

```bash
# DB-only 模式（不上传 OSS，仅建数据行）
python admin_backend/manage.py seed_first_batch_experts --skip-upload --no-publish

# 完整模式（需 STORAGE_BACKEND=oss）
python admin_backend/manage.py seed_first_batch_experts

# 强制重跑（清旧重建）
python admin_backend/manage.py seed_first_batch_experts --force
```

### 客户端 URL 模板

部署后，客户端 `hermes-web-ui` 通过以下端点集成：

| 端点 | 用途 |
|------|------|
| `GET /api/experts/catalog/` | 目录（已发布列表） |
| `GET /api/experts/{slug}/detail/` | 详情 |
| `GET /api/experts/{slug}/latest/` | 最新版本元数据 |
| `GET /api/experts/{slug}/versions/{version}/manifest/` | manifest（公开） |
| `POST /api/experts/{slug}/versions/{version}/download/` | 下载地址（含 HMAC 签名） |

所有公开接口无需管理员登录。

### 完整自测

```bash
# 迁移检查
python admin_backend/manage.py makemigrations --check --dry-run

# 单元测试
python admin_backend/manage.py test apps

# OSS 冒烟
python admin_backend/manage.py oss_smoke_test

# 种子（DB only）
python admin_backend/manage.py seed_first_batch_experts --skip-upload --no-publish

# 目录验证
curl -fsS http://127.0.0.1:8000/api/experts/catalog/ | head
```

## 文档索引

详见 `docs/README.md`。
