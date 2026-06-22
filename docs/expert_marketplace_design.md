# QuantClaw 专家系统与专家团云端管理设计

> 版本：v1.2  
> 更新时间：2026-06-20  
> 状态：v1.1 设计定稿已落地，v1.2 同步落地后的 4 处偏差

### 修订记录

| 版本 | 日期 | 主要变更 |
|------|------|----------|
| v1.0 | 2026-06-17 | 首版设计定稿 |
| v1.1 | 2026-06-20 | 资源统一走阿里云 OSS（`oss2` SDK）；下载接口启用 HMAC 签名 URL；管理员收敛为单一 `is_staff` 角色；专家团成员版本独立 |
| v1.2 | 2026-06-20 | v1.1 落地后的 4 处偏差回写：① `storage.py` 拆为 `storage/` 包；② 下载响应合并（`download_url + signed_oss_url` → 单个 `download_url`，OSS 原生签名 + HMAC 审计参数并存）；③ 新增 `OSS_KEY_PREFIX` 业务前缀；④ 新增 `EXPERT_PACKAGE_MAX_BYTES=100 MiB` |

---

## 1. 文档目标

本文档定义 `Web_Admin_UI_HT` 中新增的 `专家系统 / 专家团` 云端管理能力，作为后续拆分任务、建表、实现 API、扩展管理端页面和对接 `hermes-web-ui` 的统一依据。

本设计解决以下问题：

- 如何在现有 `Django + DRF + PostgreSQL` 管理后台中承载专家与专家团
- 如何管理专家目录、版本、发布状态和下载分发
- 如何为 `hermes-web-ui` 提供稳定的公开目录与下载接口
- 如何保证专家包激活后映射到本地 `profile`，而不是登录用户

---

## 2. 范围与边界

### 2.1 本项目负责

`Web_Admin_UI_HT` 作为云端管理与分发控制面，负责：

- 专家分类管理
- 专家条目管理
- 专家团模板管理
- 专家版本管理
- 发布/取消发布/归档
- 专家包元数据、下载地址、校验值管理
- 面向本地客户端的公开目录、详情、manifest、下载接口
- 后台权限控制与发布审计

### 2.2 本项目不负责

以下能力不在本项目落地：

- 本地专家包下载后的解压与安装
- 本地专家激活为 `profile`
- 用户模型、Provider、API Key 配置
- 本地聊天运行、群聊执行、任务编排

这些职责归 `hermes-web-ui` 本地端负责，详见 `hermes-web-ui/docs/adr/ADR-0005-expert-marketplace-profile-integration.md`。

---

## 3. 现状与选型结论

### 3.1 现状

当前仓库已经具备稳定的管理后台基座：

- 技术栈为 `Django 4.2 + Django REST Framework + PostgreSQL`
- 已形成 `auth_app / device_app / dashboard_app` 的 Django App 分层
- 已采用 `code / message / data` 的统一响应结构
- 已具备管理员 Session 鉴权、CSRF 防护、原生静态后台页面

### 3.2 选型结论

新增专家系统时，继续沿用当前仓库真实技术栈：

- Web 框架：`Django`
- API：`Django REST Framework`
- 数据库：`PostgreSQL`
- 管理端前端：原生 `HTML + CSS + JavaScript`
- 对象存储：阿里云 OSS（`oss2` SDK）
- 下载分发：服务端 HMAC 签名 URL

不在当前项目内部再混入 `FastAPI` 或新建第二套 Python Web 主架构。

### 3.3 新增模块

建议新增独立 Django App：

```text
admin_backend/apps/expert_app/
```

模块职责：

- `models.py`：专家、专家团、分类、版本、发布日志、下载日志模型
- `serializers.py`：管理端与公开端序列化器
- `views.py`：管理端 CRUD、公开目录与下载接口
- `urls.py`：`/api/experts/` 路由
- `permissions.py`：管理员身份校验（统一 `is_staff`）
- `storage.py`：OSS 对象存储封装（上传、签名 URL、删除）
- `signing.py`：下载 URL 的 HMAC 签名与校验
- `migrations/`：新增表迁移

新增依赖与配置项：

- 依赖：`oss2`
- `settings.py` / `.env`：
  - `OSS_ACCESS_KEY_ID`
  - `OSS_ACCESS_KEY_SECRET`
  - `OSS_ENDPOINT`（如 `https://oss-cn-hangzhou.aliyuncs.com`）
  - `OSS_BUCKET`
  - `OSS_CDN_DOMAIN`（可选，用于在签名 URL 中替换默认域名）
  - `EXPERT_DOWNLOAD_SIGN_KEY`（HMAC 专用密钥，与 `SECRET_KEY` 解耦）
  - `EXPERT_DOWNLOAD_TTL_SECONDS`（默认 `600`）

---

## 4. 核心设计原则

### 4.1 用户与专家身份分离

专家不是登录用户，也不会写入现有 `users` 表。

专家在云端是一个“可发布的内容包定义”，在本地被安装和激活后，映射为 `hermes-web-ui` 的 `expert profile`。

### 4.2 专家与专家团统一抽象

单专家和专家团都作为 `Expert` 主体管理，通过 `kind` 区分：

- `expert`
- `team`

### 4.3 专家包版本化

专家包必须显式版本化，不允许无版本发布。

### 4.4 客户端只消费已发布版本

`hermes-web-ui` 只感知：

- 已发布专家目录
- 专家详情
- 某版本的 manifest
- 可下载的包地址

### 4.5 专家包本体不进数据库

数据库只保存元数据：

- 名称
- 描述
- 版本
- URL
- SHA256
- 大小
- 发布状态

ZIP 包和图片资源应放对象存储或稳定文件服务器。

---

## 5. 领域模型

### 5.1 ExpertCategory

专家分类。

建议字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `name` | varchar(64) | 分类名 |
| `slug` | varchar(64) unique | 稳定标识 |
| `sort_order` | int | 排序 |
| `is_active` | bool | 是否启用 |
| `created_at` | timestamp | 创建时间 |
| `updated_at` | timestamp | 更新时间 |

首版建议分类：

- `engineering`
- `product`
- `research`
- `content`

### 5.2 Expert

专家主体，既可表示单专家，也可表示专家团。

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `slug` | varchar(100) unique | 稳定标识，供客户端引用 |
| `name` | varchar(100) | 名称 |
| `kind` | varchar(16) | `expert` 或 `team` |
| `category_id` | FK | 所属分类 |
| `summary` | varchar(255) | 摘要 |
| `description` | text | 详细说明 |
| `icon_url` | varchar(500) | 图标 URL |
| `cover_url` | varchar(500) | 封面 URL |
| `default_launch_target` | varchar(32) | 默认启动目标，如 `chat` |
| `status` | varchar(16) | `draft / published / archived` |
| `is_featured` | bool | 是否精选 |
| `created_at` | timestamp | 创建时间 |
| `updated_at` | timestamp | 更新时间 |

约束：

- `slug` 全局唯一
- `kind=team` 时允许配置成员
- `status=archived` 后不对客户端展示

### 5.3 ExpertVersion

专家版本表。

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `expert_id` | FK | 所属专家 |
| `version` | varchar(32) | 版本号 |
| `artifact_url` | varchar(500) | ZIP 包地址（OSS Object Key 或完整 URL） |
| `artifact_sha256` | varchar(128) | 包哈希 |
| `artifact_size` | bigint | 字节数 |
| `manifest_json` | jsonb | manifest 快照 |
| `release_notes` | text | 版本说明 |
| `is_active` | bool | 是否有效 |
| `is_published` | bool | 是否已发布 |
| `published_at` | timestamp null | 发布时间 |
| `created_at` | timestamp | 创建时间 |
| `updated_at` | timestamp | 更新时间 |

约束：

- `(expert_id, version)` 唯一
- `artifact_sha256` 必填
- 同一专家同一时间建议只存在一个主发布版本

### 5.4 ExpertTeamMember

专家团成员定义，仅适用于 `kind=team`。

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `team_expert_id` | FK | 专家团条目 |
| `member_expert_id` | FK | 成员专家条目 |
| `role_name` | varchar(100) | 团内角色名 |
| `sort_order` | int | 顺序 |
| `is_captain` | bool | 是否团长 |

说明：

- 专家团成员引用的是已存在的单专家条目
- 首版不做深层嵌套团队
- 成员版本独立：客户端拉取团队 manifest 时，每个成员按自身 latest 已发布版本生效

### 5.5 ExpertPublishLog

发布审计表。

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `expert_id` | FK | 专家主体 |
| `version_id` | FK | 相关版本 |
| `action` | varchar(32) | `create / update / publish / unpublish / archive` |
| `operator_username` | varchar(150) | 操作人 |
| `detail` | jsonb | 操作详情 |
| `created_at` | timestamp | 创建时间 |

### 5.6 ExpertDownloadLog

下载审计表，首版可以精简。

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | bigint PK | 主键 |
| `expert_id` | FK | 专家主体 |
| `version_id` | FK | 版本 |
| `client_id` | varchar(128) | 客户端标识，可为空 |
| `download_ip` | inet/null | 来源 IP |
| `result` | varchar(32) | `granted / rejected / expired` |
| `created_at` | timestamp | 创建时间 |

---

## 6. 专家包与 manifest 设计

### 6.1 存储路径建议

专家资源统一上传到阿里云 OSS `expert-packages/` 前缀下，按以下规则组织：

```text
expert-packages/<slug>/<version>/expert-package.zip
expert-packages/<slug>/<version>/manifest.json
expert-packages/<slug>/<version>/assets/avatar.png
expert-packages/<slug>/<version>/assets/cover.png
```

数据库中只保存：

- `expert-packages/<slug>/<version>/expert-package.zip` 这类 OSS Object Key
- 或完整的 `https://<bucket>.<endpoint>/expert-packages/...` URL（推荐使用 Object Key，服务侧统一拼装）

封面、头像统一走 OSS 同前缀目录，不再单独托管在应用静态资源。

### 6.2 ZIP 包内部结构

```text
expert-package.zip
├── expert.json
├── profile-template.json
├── starter-prompts.json
├── skills.json
├── memory-seed.md
├── prompts/
│   └── system.md
├── assets/
│   ├── avatar.png
│   └── cover.png
└── team.json              # 仅专家团需要
```

### 6.3 manifest 结构

建议在 `manifest_json` 中固化如下结构：

```json
{
  "expert": {
    "slug": "fullstack-architect",
    "name": "全栈架构专家",
    "kind": "expert",
    "category": "engineering",
    "summary": "适合架构评审与系统拆分",
    "defaultLaunchTarget": "chat"
  },
  "version": {
    "name": "1.0.0",
    "artifactSha256": "sha256-value",
    "artifactSize": 123456,
    "releaseNotes": "初始发布"
  },
  "profileTemplate": {
    "displayName": "全栈架构专家",
    "systemPromptPath": "prompts/system.md",
    "avatarPath": "assets/avatar.png",
    "starterPrompts": [
      "帮我评审当前系统架构",
      "帮我制定技术选型方案"
    ],
    "defaultSkills": [
      "architecture-review",
      "prd-analysis"
    ]
  }
}
```

### 6.4 包内容约束

- 不存放用户 API Key、Provider Token、数据库密码等敏感信息
- `artifact_sha256` 必须和 ZIP 包实际内容一致
- `team.json` 仅描述成员关系和协作顺序，不直接承载用户配置
- 成员各自维护版本；团队的 manifest 仅引用成员 slug，不锁版本

---

## 7. 管理端 API 设计

所有响应继续沿用统一格式：

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

### 7.1 管理端接口

这些接口要求管理员登录（统一使用 `is_staff` 校验），并沿用现有 Session + CSRF。

#### 分类管理

- `GET /api/experts/admin/categories/`
- `POST /api/experts/admin/categories/create/`
- `PUT /api/experts/admin/categories/{id}/`

#### 专家主体管理

- `GET /api/experts/admin/list/`
- `POST /api/experts/admin/create/`
- `GET /api/experts/admin/{id}/`
- `PUT /api/experts/admin/{id}/`
- `POST /api/experts/admin/{id}/archive/`

#### 版本管理

- `GET /api/experts/admin/{id}/versions/`
- `POST /api/experts/admin/{id}/versions/create/`
- `PUT /api/experts/admin/versions/{id}/`
- `PUT /api/experts/admin/versions/{id}/publish/`
- `PUT /api/experts/admin/versions/{id}/unpublish/`

#### 资源上传

- `POST /api/experts/admin/versions/{id}/upload-url/`：返回 OSS 直传 Policy / 签名 URL
- `POST /api/experts/admin/versions/{id}/confirm-upload/`：前端直传成功后回调，触发服务端计算 SHA256 并落库

#### 审计

- `GET /api/experts/admin/{id}/publish-logs/`

### 7.2 公开接口

供 `hermes-web-ui` 读取，不直接暴露管理能力。

- `GET /api/experts/catalog/`
- `GET /api/experts/{slug}/detail/`
- `GET /api/experts/{slug}/latest/`
- `GET /api/experts/{slug}/versions/{version}/manifest/`
- `POST /api/experts/{slug}/versions/{version}/download/`

### 7.3 公开接口职责

#### `GET /api/experts/catalog/`

返回已发布的专家与专家团目录，供客户端列表页展示。

#### `GET /api/experts/{slug}/detail/`

返回某个专家的基础信息、说明、最新版本和安装提示。

#### `GET /api/experts/{slug}/latest/`

返回当前最新已发布版本的精简元数据。

#### `GET /api/experts/{slug}/versions/{version}/manifest/`

返回当前版本 manifest，用于本地安装前的元信息确认。

#### `POST /api/experts/{slug}/versions/{version}/download/`

返回带 HMAC 签名的下载地址、校验信息和有效期。

> **v1.2 变更**：原设计同时返回 `download_url`（CDN 域名 + 业务签名）和 `signed_oss_url`（OSS 原生签名）两个字段。落地后**合并为单个 `download_url`**，结构为 OSS 原生签名 URL 之后追加审计 HMAC query 参数。客户端逻辑最简。

响应字段：

```json
{
  "code": 0,
  "data": {
    "download_url": "https://<bucket>.<endpoint>/<OSS_KEY_PREFIX>fullstack-architect/1.0.0/expert-package.zip?Expires=...&Signature=...&OSSAccessKeyId=...&hmac=...&hmac_exp=...&client_id=...",
    "sha256": "64位小写十六进制",
    "size": 123456,
    "expires_at": 1718700000,
    "signature_algorithm": "HMAC-SHA256"
  }
}
```

`download_url` query 参数说明：

| 参数 | 来源 | 用途 |
|------|------|------|
| `Expires` / `Signature` / `OSSAccessKeyId` | OSS SDK 签发 | OSS 访问合法性 |
| `response-content-disposition` | 服务端附加 | 控制下载时浏览器文件名（可选） |
| `hmac` | 服务端 HMAC-SHA256 签发 | 审计用，base64 URL-safe 编码 |
| `hmac_exp` | 服务端 unix 时间戳 | HMAC 有效期 |
| `client_id` | 调用方在请求 body 提供（≤128 字符） | 透传到 `ExpertDownloadLog` |

签名规则：

- `signature_payload = "{slug}|{version}|{expires_at_unix}|{client_id or '-'}"`
- `signature = base64(HMAC_SHA256(EXPERT_DOWNLOAD_SIGN_KEY, signature_payload))`
- 服务端在签发时同步写入 `ExpertDownloadLog`（`result=granted`）；校验失败或过期写 `rejected/expired`
- 客户端使用 `download_url` 时建议附带 `client_id` 便于审计
- 客户端**不强制**校验 HMAC 参数（OSS 签名已保证链路安全），HMAC 主要用于服务端审计与未来撤销

---

## 8. 管理端前端设计

### 8.1 页面入口

在左侧导航新增：

- `专家系统`

对应新页面标识：

- `experts`

### 8.2 页面结构

首版建议采用与现有后台一致的数据密集型设计：

- 列表页
- 详情抽屉
- 版本管理抽屉

而不是一开始拆成大量独立路由页面。

### 8.3 列表字段建议

| 列 | 说明 |
|----|------|
| 名称 | 专家或专家团名称 |
| 类型 | `专家` / `专家团` |
| 分类 | 所属分类 |
| 最新版本 | 最新版本号 |
| 发布状态 | 已发布 / 未发布 / 草稿 |
| 更新时间 | 最近更新时间 |
| 操作 | 编辑 / 版本管理 / 发布 / 归档 |

### 8.4 详情区块建议

- 基础信息
- 详细说明
- 资源 URL 信息
- 团队成员配置（仅专家团）
- 历史版本列表

### 8.5 页面文件规划

前端建议新增：

```text
frontend/js/expert-management.js
frontend/css/expert-management.css
```

并扩展：

- `frontend/index.html`
- `frontend/js/router.js`
- `frontend/js/api.js`

---

## 9. 权限与安全设计

### 9.1 角色与权限

首版收敛为单一管理员角色，不再区分普通管理员与超级管理员：

- 角色标识：Django 自带 `is_staff=True`
- 权限类：`IsAdminUser`（继承 DRF 默认实现）
- 能力范围：查看、编辑、创建版本、发布、取消发布、归档
- 后续如需细分，再引入 `Group` / `Permission` 表，不影响现有接口路径

### 9.2 安全要求

- 下载接口启用 HMAC-SHA256 签名 URL，密钥 `EXPERT_DOWNLOAD_SIGN_KEY` 独立于 `SECRET_KEY`
- 签名 URL 默认有效期 `EXPERT_DOWNLOAD_TTL_SECONDS=600`，过期需重新申请
- 所有下载请求必须落 `ExpertDownloadLog`，字段包含 `result`（granted/rejected/expired）
- 资源 URL 域名限制到 OSS Bucket 对应 endpoint 或配置的 `OSS_CDN_DOMAIN` 白名单
- `artifact_sha256` 必填，服务端在 confirm-upload 阶段重新计算并与前端声明值校对
- `manifest_json` 必须做 schema 校验，失败拒绝入库
- **v1.2 新增**：单个 ZIP 包最大尺寸 `EXPERT_PACKAGE_MAX_BYTES=100 MiB`，超出拒绝上传
- **v1.2 新增**：业务前缀 `OSS_KEY_PREFIX` 启动期强校验非空，禁止落到 bucket 根目录
- **v1.2 新增**：OSS 模式下 `EXPERT_DOWNLOAD_SIGN_KEY` 拒绝使用默认占位值
- OSS 凭据（AccessKey / Secret）只能通过环境变量或 Vault 注入，禁止硬编码或写入仓库

### 9.3 审计要求

以下动作必须可审计：

- 创建专家
- 修改专家
- 创建版本
- 更新版本
- 发布版本
- 取消发布
- 归档专家
- 上传/重新计算 SHA256

---

## 10. 与 hermes-web-ui 的集成契约

### 10.1 云端输出

本项目对客户端只输出以下能力：

- 专家目录
- 专家详情
- 最新版本信息
- 版本 manifest
- 下载地址及校验信息（带 HMAC 签名 + 有效期）

### 10.2 本地端输入

`hermes-web-ui` 接收到专家包后：

- 下载 ZIP
- 校验 SHA256
- 解压资源
- 创建或更新 `expert profile`
- 用户自行选择模型配置后开始使用

### 10.3 明确不做

本项目不负责：

- 本地安装状态追踪
- 本地 profile 删除
- 本地聊天启动逻辑
- 专家团成员的本地版本对齐（客户端按各自 latest 安装）

---

## 11. 首版交付建议

### 11.1 首批内容

建议首版提供：

- 单专家 4 个
  - 全栈开发专家
  - 产品经理专家
  - 深度调研专家
  - 内容策划专家
- 专家团 2 个
  - 软件开发专家团
  - 内容生产专家团

### 11.2 首版不做

以下能力建议延后：

- 支付与订阅
- 多租户
- 评论评分
- 个性化推荐
- 复杂灰度
- 在线自定义拖拽编排

---

## 12. 分阶段实施计划

### Phase 1：后端基础

- 新增 `expert_app`
- 建表与迁移
- 管理端主体 CRUD
- 公开 catalog/detail/latest 接口

### Phase 2：管理端页面

- 增加 Experts 导航
- 完成列表、详情、版本管理 UI
- 完成发布/取消发布流程

### Phase 3：分发能力

- `storage.py` 接入 OSS（`oss2`）
- `signing.py` 实现 HMAC 签名
- 上传 Policy + confirm-upload 流程
- 下载接口
- 下载日志
- 资源校验

### Phase 4：客户端接入

- `hermes-web-ui` 拉目录
- 下载安装（处理签名 URL 过期与重试）
- 激活成 `expert profile`

---

## 13. 待办与开放问题

| # | 问题 | 当前结论 |
|---|------|----------|
| 1 | 下载接口是否对客户端做签名校验 | **已确认**：启用 HMAC-SHA256 签名 URL，详见 §7.3 / §9.2 |
| 2 | 管理员与超级管理员的发布权限边界 | **已确认**：收敛为单一 `is_staff` 角色，详见 §9.1 |
| 3 | 资源文件使用对象存储还是现有发布服务器 | **已确认**：统一走阿里云 OSS（`oss2` SDK），详见 §3.3 / §6.1 |
| 4 | 专家团在首版是否允许成员版本不一致 | **已确认**：允许各自版本独立，详见 §5.4 / §10.3 |

实施前如仍存在新歧义，按 Cloud 三阶段工作流回到【分析问题】重新评估。

---

## 14. 关联文档

- `docs/admin_backend_design.md`
- `docs/admin_frontend_design.md`
- `hermes-web-ui/docs/adr/ADR-0005-expert-marketplace-profile-integration.md`