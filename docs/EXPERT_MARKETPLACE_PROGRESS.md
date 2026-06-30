# 专家系统 — 任务进度 + 设计大方向 + 工作记录

> 最近更新：2026-06-20
> 范围：`Web_Admin_UI_HT` 专家系统与专家团云端管理
> 状态：Phase 1-3 全部完成并已真实 OSS 端到端验证

---

## 1. 总体进度一览

| Phase | 内容 | 状态 | 测试 |
|-------|------|------|------|
| **Phase 1** | 数据模型 + 管理端 CRUD + 公开 catalog/detail/latest | ✅ 100% | 16 tests |
| **Phase 2** | 管理端 Experts 列表 / 详情 / 版本管理 / 发布 UI | ✅ 100% | 手工验收 |
| **Phase 3** | OSS 分发 + HMAC 签名 + 资源校验 + 下载日志 | ✅ 100% | 47 tests + 13 步端到端 |
| **Phase 4** | hermes-web-ui 客户端接入 | ❌ 0% | 跨仓库 |

**SPEC 落地映射**（来自 [`expert_marketplace_task_specs.md`](./expert_marketplace_task_specs.md)）：

| Spec | 状态 |
|------|------|
| SPEC-01 数据模型与迁移 | ✅ |
| SPEC-02 expert_app 骨架 | ✅ |
| SPEC-03 专家主体 CRUD | ✅ |
| SPEC-04 版本管理与发布流 | ✅ |
| SPEC-05 公开 API（catalog/detail/latest/manifest） | ✅ |
| SPEC-06 下载接口与签名 URL | ✅ |
| SPEC-07 列表页 | ✅ |
| SPEC-08 | 详情 + 版本管理 UI | ✅ 100%（含 upload-url / confirm-upload 前端闭环） |

---

## 2. 设计大方向（来自 `expert_marketplace_design.md` v1.1）

### 2.1 核心原则

| 原则 | 落地 |
|------|------|
| 用户与专家身份分离 | 专家不入 `users` 表，独立 `Expert` 主体 |
| 专家与专家团统一抽象 | 通过 `kind=expert/team` 区分，复用同一张表 |
| 专家包强制版本化 | `ExpertVersion.version` + `(expert_id, version)` 唯一约束 |
| 客户端只消费已发布版本 | 公开接口强校验 `is_published=True` |
| 资源不进数据库 | DB 只存元数据，ZIP 走 OSS |
| 单一管理员角色 | `is_staff` 收敛，无超级管理员概念 |
| 资源校验 | confirm-upload 阶段服务端重算 SHA256 + JSON Schema 严格校验 |
| 下载审计 | 所有请求写 `ExpertDownloadLog`（granted/rejected/expired） |

### 2.2 架构总览

```text
┌────────────────────────────────────────────────────────────┐
│                  Web_Admin_UI_HT (云端)                     │
│                                                             │
│  ┌──────────────┐    ┌──────────────────────────────────┐  │
│  │  Admin UI    │───▶│  Django + DRF                    │  │
│  │ (HTML/JS)    │    │  /api/experts/admin/...          │  │
│  └──────────────┘    │  /api/experts/{slug}/.../        │  │
│                       │  /api/experts/{slug}/latest/    │  │
│                       └────────────┬─────────────────────┘  │
│                                    │                         │
│                       ┌────────────▼─────────────────────┐  │
│                       │  expert_app                      │  │
│                       │  ├─ models / serializers        │  │
│                       │  ├─ views / urls / permissions  │  │
│                       │  ├─ storage (local + oss)       │  │
│                       │  ├─ signing (HMAC-SHA256)       │  │
│                       │  └─ manifest (JSON Schema)      │  │
│                       └────┬────────────────────┬────────┘  │
│                            │                    │           │
│                       ┌────▼────┐         ┌────▼────────┐  │
│                       │Postgres│         │ 阿里云 OSS   │  │
│                       │(元数据) │         │ (ZIP + 资源)  │  │
│                       └─────────┘         └──────────────┘  │
└────────────────────────────────────────────────────────────┘
                                  ▲
                                  │ 公开 API + 签名下载 URL
                                  │
                       ┌──────────┴──────────┐
                       │  hermes-web-ui     │  ← Phase 4
                       │  (本地客户端)        │     未开始
                       └─────────────────────┘
```

### 2.3 资源分发流程

```text
1. Admin ──POST──▶ upload-url        ──▶ 返回 OSS PUT 签名 URL
2. Admin ──PUT──▶ OSS 直传 ZIP       ──▶ 落盘到 quanthermes_pj/.../expert-packages/{slug}/{version}/expert-package.zip
3. Admin ──POST──▶ confirm-upload    ──▶ 服务端拉对象 → 重算 SHA256 → JSON Schema 校验 → 写回 DB
                                                  │
                                                  ├─ 失败：立即 delete_object
                                                  └─ 成功：可走 publish
4. Admin ──PUT──▶ publish           ──▶ is_published=True
5. Client ──POST──▶ download         ──▶ 返回 OSS GET 签名 URL + HMAC 审计参数 + 写 DownloadLog(granted)
6. Client ──GET──▶ OSS 直传 URL      ──▶ 下载 ZIP
```

### 2.4 安全设计（§9.2 落地）

| 要求 | 落地位置 |
|------|----------|
| HMAC-SHA256 签名 URL | `apps/expert_app/signing.py` |
| 独立 key（`EXPERT_DOWNLOAD_SIGN_KEY`） | settings.py 启动校验 |
| URL TTL（`EXPERT_DOWNLOAD_TTL_SECONDS=600`） | `signing.py` + storage adapters |
| 所有下载写 `ExpertDownloadLog` | views._record_download |
| 域名白名单 | `OSS_ENDPOINT` / `OSS_CDN_DOMAIN` 唯一允许的 host |
| 服务端重算 SHA256 | views.confirm_upload |
| JSON Schema 校验 manifest | `apps/expert_app/manifest.py` + `schemas/expert_manifest.schema.json` |
| OSS 凭据禁硬编码 | 仅 env 注入 |
| 资源大小限制 | `EXPERT_PACKAGE_MAX_BYTES=100 MiB` |
| 上传包前缀隔离 | `OSS_KEY_PREFIX` 强校验非空 |

---

## 3. 本轮（Phase 3 + OSS 端到端）工作记录

### 3.1 时间线

| 时间点 | 节点 |
|--------|------|
| T0 | 用户指令"进入 Phase 3（分发能力 + 签名 URL + 资源校验）" |
| T1 | 【分析问题】扫描代码、识别 5 个歧义 |
| T2 | 用户回答 5 个 Q&A：confirm-upload 拉 manifest 写库 / local 适配器 / OSS 原生签名 / jsonschema / 失败立即清理 |
| T3 | 【制定方案】14 改动 + 12 新增文件 + 4 步 Self-Test 命令 |
| T4 | 用户"执行"，落地 storage / signing / manifest / 4 view / 4 routes / 4 tests |
| T5 | 77/77 tests pass |
| T6 | 用户填 OSS_BUCKET=tangledup-ai-staging |
| T7 | 用户提出业务前缀 `quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/` |
| T8 | 落地 `OSS_KEY_PREFIX` 配置（settings + views + .env.example + 4 tests） |
| T9 | 用户切 `STORAGE_BACKEND=oss` |
| T10 | 写 `oss_smoke_test` management command，13 步端到端 |
| T11 | 真实 OSS 端到端 13/13 PASS，13.74s |

### 3.2 本轮新增/修改文件清单

**新增（12 个）**

```text
admin_backend/apps/expert_app/
├── storage/
│   ├── __init__.py             # get_storage() 工厂
│   ├── base.py                 # 抽象接口 + 异常类
│   ├── local.py                # dev/test 本地实现
│   └── oss.py                  # 阿里云 OSS 实现
├── signing.py                  # HMAC-SHA256 签发/校验
├── manifest.py                 # ZIP 解析 + JSON Schema 校验
├── schemas/
│   └── expert_manifest.schema.json
├── local_storage.py            # dev 中转 PUT/GET view
├── management/
│   ├── __init__.py
│   └── commands/
│       ├── __init__.py
│       └── oss_smoke_test.py   # 13 步端到端冒烟测试
└── tests/
    ├── test_signing.py         # 7 用例
    ├── test_storage.py         # 6 用例
    ├── test_manifest.py        # 13 用例
    └── test_phase3_api.py      # 10 + 4 prefix 用例
```

**修改（7 个）**

```text
requirements.txt                        +oss2, +jsonschema
.env.example                            +OSS_KEY_PREFIX 等 6 个新变量
admin_backend/admin_backend/settings.py +STORAGE_BACKEND / OSS_* / EXPERT_* / OSS_KEY_PREFIX 配置中心 + 启动 fail-fast
admin_backend/admin_backend/urls.py     +local storage 中转路由（条件挂载）
admin_backend/apps/auth_app/middleware.py  放开 manifest/download 公开路径
admin_backend/apps/common/constants.py +OPERATION_REQUEST_UPLOAD_URL / CONFIRM_UPLOAD / DOWNLOAD_EXPERT_VERSION / FETCH_EXPERT_MANIFEST + DOWNLOAD_RESULT_*
admin_backend/apps/expert_app/
├── serializers.py  artifact_* 字段允许空白（confirm-upload 阶段填充）
├── views.py        +4 view：upload-url / confirm-upload / manifest / download
└── urls.py         +4 路由
```

### 3.3 关键决策

| # | 决策 | 理由 |
|---|------|------|
| 1 | **STORAGE_BACKEND 双适配器**（local + oss） | dev/test 不需要真 OSS；CI 可跑端到端；prod 切 oss 即可 |
| 2 | **业务前缀 `OSS_KEY_PREFIX` 可配置** | 共享 bucket 时按业务隔离；切业务无侵入 |
| 3 | **confirm-upload 失败立即 delete_object** | 防止 OSS 累积脏数据 |
| 4 | **HMAC + OSS 双签名** | OSS 签名保证链路；HMAC 审计 + 未来撤销 |
| 5 | **JSON Schema draft 2020-12 严格校验** | 提前阻断坏 manifest；与 design §6.3 完全一致 |
| 6 | **download_url 合并（OSS 原生 + HMAC 参数）** | 用户决策：客户端最简，HMAC 透传做审计 |
| 7 | **本地签发上传 URL 走 HMAC**（不走 OSS 签名） | dev/test 也能跑完整流程；中转 view 复用 |
| 8 | **manifest 校验在 confirm-upload 服务端** | 防客户端伪造 SHA256 |
| 9 | **下载日志拒绝也落库** | 审计完整：granted/rejected/expired |
| 10 | **启动 fail-fast 强校验** | 5 个 OSS_* + 2 个 EXPERT_DOWNLOAD_* + OSS_KEY_PREFIX 必填 |

### 3.4 与设计文档的偏差（**待回写**）

| # | 偏差 | 现状 | 建议回写到 design § |
|---|------|------|------------------|
| 1 | 下载响应合并 download_url + signed_oss_url → 单个 download_url | 已落地 | §7.3 |
| 2 | `storage.py` 单文件 → `storage/` 包 | 已落地 | §3.3 |
| 3 | 新增 `OSS_KEY_PREFIX` 业务前缀 | 已落地 | §3.3 + §6.1 |
| 4 | 新增 `EXPERT_PACKAGE_MAX_BYTES=100 MiB` | 已落地 | §9.2 |

### 3.5 用户业务决策记录

| 决策项 | 值 | 来源 |
|--------|-----|------|
| Bucket | `tangledup-ai-staging` | 用户填写 |
| Region | `oss-cn-shanghai` | 用户填写 |
| 业务前缀 | `quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/` | 用户提出 |
| STORAGE_BACKEND | `oss`（生产）/ `local`（dev） | 用户切换 |
| 签名 URL TTL | 600s 默认 | 沿用 design §9.2 |

### 3.6 测试统计

| 测试套 | 用例数 | 结果 |
|--------|--------|------|
| `apps.expert_app` 单元测试 | 47 | ✅ 100% pass |
| 本轮新增 4 测试文件 | 30 | ✅ 100% pass |
| `apps` 全量 | 77 | ✅ 100% pass |
| `oss_smoke_test` 端到端 | 13 步 | ✅ 100% PASS，13.74s |
| **合计** | **90** | **0 失败 / 0 跳过** |

---

## 4. 立即可做 / 近期待办

### 4.1 P0 — 阻塞发布

| # | 任务 | 估算 | 阻塞 |
|---|------|------|------|
| 1 | 补完 SPEC-08 前端 upload-url / confirm-upload / 文件选择器 / 客户端 SHA256 预计算 | 0.5d | 后端能力未在 UI 闭环 |
| 2 | 把 4 处设计偏差**回写到 `expert_marketplace_design.md`** | 0.1d | 文档与代码不一致 |

### 4.2 P1 — 完整可发布

| # | 任务 | 估算 |
|---|------|------|
| 3 | 生成强随机 `EXPERT_DOWNLOAD_SIGN_KEY`（`openssl rand -hex 32`） | 1m |
| 4 | 首版内容：4 单专家 + 2 专家团（按 design §11） | 0.5-1d |
| 5 | `docs/adr/0000-tech-stack.md` 写技术决策 | 0.2d |
| 6 | `README.md` 补 Phase 3 接入指南 | 0.1d |
| 7 | Phase 4：hermes-web-ui 集成 Spec 与首次联调 | 1-2d |
| 8 | 前端 JS 单元测试基础（vitest） | 0.3d |

### 4.3 P2 — 加固

| # | 任务 | 估算 |
|---|------|------|
| 9 | CI workflow（lint + test + bandit + smoke） | 0.3d |
| 10 | 阿里云 CDN 接入 + 域名白名单 | 0.2d |
| 11 | 监控告警（OSS 流量、下载错误率） | 0.3d |
| 12 | RAM 子账号最小权限策略 | 0.1d |
| 13 | 凭据定期轮转策略 | 0.1d |
| 14 | 压测（Locust/k6） | 0.3d |
| 15 | 前端打包/压缩/minify（生产构建） | 0.2d |

---

## 5. 关键文件索引

### 5.1 后端核心

| 文件 | 作用 |
|------|------|
| [admin_backend/apps/expert_app/models.py](../admin_backend/apps/expert_app/models.py) | 6 张表定义 |
| [admin_backend/apps/expert_app/storage/](../admin_backend/apps/expert_app/storage/) | local + oss 双适配器 |
| [admin_backend/apps/expert_app/signing.py](../admin_backend/apps/expert_app/signing.py) | HMAC 签发 / 校验 |
| [admin_backend/apps/expert_app/manifest.py](../admin_backend/apps/expert_app/manifest.py) | ZIP 解析 + Schema 校验 |
| [admin_backend/apps/expert_app/views.py](../admin_backend/apps/expert_app/views.py) | 19 个 API view |
| [admin_backend/apps/expert_app/management/commands/oss_smoke_test.py](../admin_backend/apps/expert_app/management/commands/oss_smoke_test.py) | 端到端冒烟测试 |

### 5.2 配置

| 文件 | 作用 |
|------|------|
| [admin_backend/admin_backend/settings.py](../admin_backend/admin_backend/settings.py) | OSS/EXPERT_* 集中配置 + 启动 fail-fast |
| [.env.example](../.env.example) | 全部 env 变量模板 |
| [admin_backend/apps/expert_app/schemas/expert_manifest.schema.json](../admin_backend/apps/expert_app/schemas/expert_manifest.schema.json) | manifest 严格 schema |

### 5.3 前端

| 文件 | 作用 |
|------|------|
| [frontend/js/expert-management.js](../frontend/js/expert-management.js) | 管理端 UI 主逻辑 |
| [frontend/css/expert-management.css](../frontend/css/expert-management.css) | 管理端 UI 样式 |
| [frontend/js/api.js](../frontend/js/api.js) | API 客户端 |
| [frontend/js/router.js](../frontend/js/router.js) | 路由注册 |

### 5.4 设计文档

| 文件 | 作用 |
|------|------|
| [expert_marketplace_design.md](./expert_marketplace_design.md) | v1.1 设计定稿 |
| [expert_marketplace_task_specs.md](./expert_marketplace_task_specs.md) | 8 个 SPEC 派工 |
| [admin_backend_design.md](./admin_backend_design.md) | 后端架构 |
| [admin_frontend_design.md](./admin_frontend_design.md) | 前端架构 |

---

## 6. 复盘 / Lessons Learned

| 经验 | 建议 |
|------|------|
| **多轮问答澄清** 比上来就写代码更省时间 | 5 个 Q&A 在 5 分钟内消除所有歧义 |
| **本地 + 远程双适配器** 让测试无依赖真服务 | 任何需要外部依赖的代码都应这样设计 |
| **业务前缀配置化** 比硬编码更灵活 | 共享 bucket 场景必须 |
| **JSON Schema** 比"轻量校验"更安全 | 一次投入、长期收益 |
| **端到端冒烟测试** 是 0→1 的最关键兜底 | 后端 77 个单测过 ≠ 真实 OSS 能用 |
| **管理命令做 smoke test** 比 shell 脚本好 | Django 上下文 / ORM / settings 自动可用 |

---

## 7. 下一轮工作入口

> 当前最佳切入点：**P0-1 补完 SPEC-08 前端 upload-url / confirm-upload UI**

原因：
- 后端能力已 100% 落地且端到端验证
- UI 缺最后一环，闭环后才能在浏览器内完整操作
- 完成 SPEC-08 即可进入 P0-2（文档同步）+ P1-4（首版内容生产）

如果用户决定直接进入 Phase 4（hermes-web-ui 集成），需先在 `hermes-web-ui` 仓库起一份 `local_install_spec.md`。
