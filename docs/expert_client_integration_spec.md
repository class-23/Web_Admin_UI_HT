# 专家系统客户端集成 Spec（给 hermes-web-ui 用）

> 版本：v1.0  
> 更新时间：2026-06-20  
> 状态：稳定契约（与 `expert_marketplace_design.md` v1.2 一致）

---

## 0. 文档目的

本文档是 `Web_Admin_UI_HT`（云端管理后台）与 `hermes-web-ui`（本地客户端）之间的**集成契约**。

- `hermes-web-ui` 团队**只需读本文档**即可完成客户端集成，**不必**阅读 `Web_Admin_UI_HT` 后端源码
- 任何破坏本文档的变更需要先更新本文档 + 走版本号 + 通知客户端团队
- 后端实现细节（如 `storage.py` / `signing.py` 等）属于云端内部，**不应被客户端依赖**

---

## 1. 总体流程

```text
hermes-web-ui 客户端：

  1. GET /api/experts/catalog/                   ──▶ 拉所有已发布专家/专家团
  2. (用户选择某个专家)  GET /api/experts/{slug}/detail/   ──▶ 详情 + 最新版本
  3. GET /api/experts/{slug}/versions/{version}/manifest/ ──▶ 读 manifest（确认是否要装）
  4. POST /api/experts/{slug}/versions/{version}/download/  body={client_id}  ──▶ 拿到 download_url + sha256 + size
  5. GET <download_url>                           ──▶ 下载 ZIP 字节流
  6. 客户端用 SHA256 校验 ZIP                     ──▶ 与响应中 sha256 比对
  7. 解压 ZIP 到本地 profile 目录                 ──▶ 按 manifest.profileTemplate 路径
  8. 注册到本地 expert profile 列表              ──▶ 用户可选用模型配置后启动
```

---

## 2. 统一响应格式

所有 API 响应均使用：

```json
{
  "code": 0,
  "message": "ok",
  "data": { ... }
}
```

- `code = 0` → 成功
- `code != 0` → 失败，`message` 为可读错误描述，`data` 通常为 `null`

### 2.1 HTTP 状态码

| HTTP | 含义 |
|------|------|
| 200 | 请求成功（无论业务 `code` 是 0 还是非 0） |
| 400 | 请求参数不合法 |
| 401 | 管理员接口未登录（公开接口不会返回） |
| 403 | 权限不足 / 资源不存在（部分场景） |
| 404 | 资源不存在（专家/版本/分类） |
| 413 | 上传包超过 `EXPERT_PACKAGE_MAX_BYTES`（100 MiB） |
| 500 | 服务端内部错误 |

**客户端必须同时检查 HTTP 状态码和 `code` 字段**。例如 `POST /download/` 在版本未发布时返回 HTTP 400 + `code=400`，需在 `message` 中拿到原因。

---

## 3. 公开 API 详细契约

> 以下 5 个接口**全部公开**（无 Session/CSRF 要求）。`hermes-web-ui` 在浏览器/Node 环境下直接调用即可。
>
> Base URL 由部署方提供（dev / staging / prod 各不同）。

### 3.1 `GET /api/experts/catalog/`

返回**所有已发布**专家与专家团的基础列表。

**请求**：无参数。

**响应** `code=0`：

```json
{
  "code": 0,
  "data": [
    {
      "id": 1,
      "slug": "fullstack-architect",
      "name": "全栈架构专家",
      "kind": "expert",
      "summary": "适合架构评审与系统拆分",
      "icon_url": "https://.../icon.png",
      "cover_url": "https://.../cover.png",
      "category": "engineering",
      "default_launch_target": "chat",
      "is_featured": true,
      "latest_version": "1.2.0",
      "updated_at": "2026-06-20T10:00:00Z"
    },
    {
      "id": 2,
      "slug": "software-team",
      "name": "软件开发专家团",
      "kind": "team",
      "summary": "覆盖前后端 + 测试",
      "icon_url": null,
      "cover_url": null,
      "category": "engineering",
      "default_launch_target": "chat",
      "is_featured": false,
      "latest_version": "1.0.0",
      "updated_at": "2026-06-18T08:30:00Z"
    }
  ]
}
```

**客户端使用**：
- 首次进入应用时拉一次
- 后续可在 `latest_version` 变化时刷新
- 按 `is_featured` 排序展示"精选"区域

---

### 3.2 `GET /api/experts/{slug}/detail/`

返回单个专家的**完整基础信息 + 最新版本**。

**路径参数**：
- `slug`：专家/专家团的稳定标识

**响应** `code=0`：

```json
{
  "code": 0,
  "data": {
    "slug": "fullstack-architect",
    "name": "全栈架构专家",
    "kind": "expert",
    "summary": "适合架构评审与系统拆分",
    "description": "擅长分布式系统、DDD、容量评估...",
    "icon_url": "https://.../icon.png",
    "cover_url": "https://.../cover.png",
    "category": "engineering",
    "default_launch_target": "chat",
    "is_featured": true,
    "latest_version": {
      "version": "1.2.0",
      "release_notes": "新增容量评估 skill",
      "artifact_size": 1234567,
      "artifact_sha256": "abc...64位",
      "published_at": "2026-06-20T10:00:00Z"
    },
    "team_members": null
  }
}
```

**专家团**（`kind=team`）的额外字段：

```json
{
  "team_members": [
    {
      "slug": "frontend-expert",
      "name": "前端专家",
      "role_name": "前端工程师",
      "sort_order": 1,
      "is_captain": false,
      "latest_version": "1.0.0"
    }
  ]
}
```

**注意**：每个成员独立显示其**最新已发布版本**。客户端拉团队时按需再请求各成员详情。

---

### 3.3 `GET /api/experts/{slug}/latest/`

仅返回该专家的**最新已发布版本精简元数据**。比 `detail/` 更轻量。

**响应** `code=0`：

```json
{
  "code": 0,
  "data": {
    "version": "1.2.0",
    "artifact_size": 1234567,
    "artifact_sha256": "abc...64位",
    "published_at": "2026-06-20T10:00:00Z"
  }
}
```

若该专家无已发布版本：

```json
{ "code": 0, "data": null, "message": "暂无已发布版本" }
```

---

### 3.4 `GET /api/experts/{slug}/versions/{version}/manifest/`

返回指定版本的**完整 manifest**（含 expert / version / profileTemplate 三段）。

**路径参数**：
- `slug`
- `version`：语义化版本字符串

**响应** `code=0`：

```json
{
  "code": 0,
  "data": {
    "expert": {
      "slug": "fullstack-architect",
      "name": "全栈架构专家",
      "kind": "expert",
      "category": "engineering",
      "summary": "适合架构评审与系统拆分",
      "defaultLaunchTarget": "chat"
    },
    "version": {
      "name": "1.2.0",
      "artifactSha256": "abc...64位",
      "artifactSize": 1234567,
      "releaseNotes": "新增容量评估 skill"
    },
    "profileTemplate": {
      "displayName": "全栈架构专家",
      "systemPromptPath": "prompts/system.md",
      "avatarPath": "assets/avatar.png",
      "starterPrompts": [
        "帮我评审当前架构",
        "帮我做容量评估"
      ],
      "defaultSkills": [
        "architecture-review",
        "capacity-planning"
      ]
    }
  }
}
```

**注意字段命名**：manifest 顶层是 `camelCase`（`defaultLaunchTarget` / `systemPromptPath` / `defaultSkills` / `releaseNotes` 等），与 v1.2 设计保持一致。客户端解析时按 camelCase 读。

**客户端使用**：
- 在下载前读 manifest，**预展示**给用户（"这个专家会装这些 starter prompts / skills"）
- 校验本地 `systemPromptPath` / `avatarPath` / ZIP 内文件是否一致
- `starterPrompts` / `defaultSkills` 用于"安装后默认值"，**客户端可允许用户覆盖**

---

### 3.5 `POST /api/experts/{slug}/versions/{version}/download/`

**签发下载 URL**。返回带 OSS 原生签名的直传 URL + HMAC 审计参数。

**请求**：

```http
POST /api/experts/{slug}/versions/{version}/download/
Content-Type: application/json

{ "client_id": "hermes-web-ui-v1.0.0-user-abc" }
```

`client_id`（可选，≤128 字符）：用于服务端审计，会写入 `ExpertDownloadLog`。

**响应** `code=0`：

```json
{
  "code": 0,
  "data": {
    "download_url": "https://tangledup-ai-staging.oss-cn-shanghai.aliyuncs.com/quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/fullstack-architect/1.2.0/expert-package.zip?Expires=1781959000&Signature=abc%3D&OSSAccessKeyId=LTAI5...&response-content-disposition=attachment%3B%20filename%3D%22fullstack-architect-1.2.0.zip%22&hmac=BVDK3xPaGTDw...&hmac_exp=1781959000&client_id=hermes-web-ui-v1.0.0-user-abc",
    "sha256": "abc123...64位小写十六进制",
    "size": 1234567,
    "expires_at": 1781959000,
    "signature_algorithm": "HMAC-SHA256"
  }
}
```

**响应字段**：

| 字段 | 含义 |
|------|------|
| `download_url` | 完整可用的 OSS 直传 URL，**直接 GET 即可下载**（含 OSS 签名 + 服务端审计 HMAC） |
| `sha256` | ZIP 字节流的 SHA256 哈希（小写十六进制） |
| `size` | ZIP 字节数 |
| `expires_at` | **OSS 签名 URL 有效期**（unix 秒），由 OSS 服务端控制 |
| `signature_algorithm` | 固定为 `"HMAC-SHA256"`（审计用，不强制客户端校验） |

**常见错误响应**：

| 场景 | HTTP | code | message 示例 |
|------|------|------|--------------|
| 专家不存在 | 404 | 404 | "专家不存在" |
| 专家未发布 | 404 | 404 | "专家不存在" |
| 版本不存在或未发布 | 404 | 404 | "版本不存在或未发布" |
| 版本未上传资源 | 400 | 400 | "版本尚未上传资源" |
| 资源已删除 | 500 | 500 | "下载 URL 签发失败" |

**客户端**：
- **不需要**自己校验 `hmac` / `hmac_exp`（OSS 签名已保证链路安全）
- 直接对 `download_url` 发 GET 即可
- `expires_at` 之前必须发起下载；过期后**重新调本接口**拿到新 URL
- 若下载过程中遇到 HTTP 403，**几乎一定是 URL 过期**，重新调本接口即可
- 建议在本地缓存"最近一次签发的 URL"，避免重复请求服务端

---

## 4. manifest.json 完整 Schema

**`manifest.json` 是 ZIP 包根目录的强制文件**。服务端用 JSON Schema (draft 2020-12) 严格校验，校验失败整个 ZIP 拒绝入库。

### 4.1 完整结构

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["expert", "version", "profileTemplate"],
  "additionalProperties": false,
  "properties": {
    "expert": {
      "type": "object",
      "required": ["slug", "name", "kind", "category", "defaultLaunchTarget"],
      "properties": {
        "slug":         { "type": "string", "pattern": "^[a-z0-9][a-z0-9_\\-]{0,99}$" },
        "name":         { "type": "string", "minLength": 1, "maxLength": 100 },
        "kind":         { "type": "string", "enum": ["expert", "team"] },
        "category":     { "type": "string", "pattern": "^[a-z0-9][a-z0-9_\\-]{0,63}$" },
        "summary":      { "type": "string", "maxLength": 255 },
        "defaultLaunchTarget": { "type": "string", "minLength": 1, "maxLength": 32 }
      }
    },
    "version": {
      "type": "object",
      "required": ["name", "artifactSha256", "artifactSize"],
      "properties": {
        "name":          { "type": "string", "minLength": 1, "maxLength": 32 },
        "artifactSha256":{ "type": "string", "pattern": "^[0-9a-f]{64}$" },
        "artifactSize":  { "type": "integer", "minimum": 0 },
        "releaseNotes":  { "type": "string" }
      }
    },
    "profileTemplate": {
      "type": "object",
      "required": ["displayName", "systemPromptPath", "avatarPath", "starterPrompts", "defaultSkills"],
      "properties": {
        "displayName":     { "type": "string", "minLength": 1, "maxLength": 100 },
        "systemPromptPath":{ "type": "string", "minLength": 1, "maxLength": 255 },
        "avatarPath":      { "type": "string", "minLength": 1, "maxLength": 255 },
        "starterPrompts":  { "type": "array", "items": { "type": "string", "minLength": 1 } },
        "defaultSkills":   { "type": "array", "items": { "type": "string", "minLength": 1 } }
      }
    }
  }
}
```

> Schema 源文件：[`admin_backend/apps/expert_app/schemas/expert_manifest.schema.json`](../admin_backend/apps/expert_app/schemas/expert_manifest.schema.json)

### 4.2 客户端必须遵守的约束

- `expert.slug` 必须与**调用 download API 时的 URL slug 一致**（服务端强校验）
- `version.name` 必须与**调用 download API 时的 URL version 一致**（服务端强校验）
- `artifactSha256` 与 ZIP 实际哈希**服务端会重算**，不一致 → 整包删除 + 拒绝入库
- `systemPromptPath` / `avatarPath` 是 ZIP 内的相对路径（如 `prompts/system.md` / `assets/avatar.png`）
- 客户端解析时字段名是 **camelCase**，不要误转 snake_case

---

## 5. ZIP 包内部结构

ZIP 包**必须**含一个合法的 `manifest.json`（根目录）。其它文件由 manifest 中的 `profileTemplate.*Path` 引用。

```
expert-package.zip
├── manifest.json              ← 必填
├── prompts/
│   └── system.md              ← 由 manifest.profileTemplate.systemPromptPath 引用
├── assets/
│   ├── avatar.png             ← 由 manifest.profileTemplate.avatarPath 引用
│   └── cover.png              ← 可选
├── starter-prompts.json       ← 可选，自定义结构（客户端可读可写）
├── skills.json                ← 可选
├── memory-seed.md             ← 可选
└── team.json                  ← 仅 kind=team 必填
```

### 5.1 team.json（仅专家团）

```json
{
  "members": [
    {
      "slug": "frontend-expert",
      "role_name": "前端工程师",
      "sort_order": 1,
      "is_captain": false
    },
    {
      "slug": "backend-expert",
      "role_name": "后端工程师",
      "sort_order": 2,
      "is_captain": true
    }
  ]
}
```

> 成员各自维护版本；客户端拉团队时按需再请求各成员详情（不锁版本）。

---

## 6. 完整集成伪代码（TypeScript 风格）

```typescript
// 1. 启动时拉一次 catalog
async function refreshCatalog(): Promise<ExpertSummary[]> {
  const resp = await fetch(`${BASE_URL}/api/experts/catalog/`);
  const json = await resp.json();
  if (json.code !== 0) throw new Error(`catalog: ${json.message}`);
  return json.data;
}

// 2. 用户点击某个专家 → 拉详情
async function getExpertDetail(slug: string): Promise<ExpertDetail> {
  const resp = await fetch(`${BASE_URL}/api/experts/${slug}/detail/`);
  const json = await resp.json();
  if (json.code !== 0) throw new Error(`detail: ${json.message}`);
  if (json.data.latest_version === null) {
    throw new Error('该专家暂无已发布版本');
  }
  return json.data;
}

// 3. 拉 manifest（预展示给用户）
async function getManifest(slug: string, version: string): Promise<Manifest> {
  const resp = await fetch(`${BASE_URL}/api/experts/${slug}/versions/${version}/manifest/`);
  const json = await resp.json();
  if (json.code !== 0) throw new Error(`manifest: ${json.message}`);
  return json.data;
}

// 4. 申请下载 URL
async function requestDownload(
  slug: string,
  version: string,
  clientId: string,
): Promise<{ downloadUrl: string; sha256: string; size: number; expiresAt: number }> {
  const resp = await fetch(
    `${BASE_URL}/api/experts/${slug}/versions/${version}/download/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ client_id: clientId }),
    },
  );
  const json = await resp.json();
  if (json.code !== 0) throw new Error(`download: ${json.message}`);
  return {
    downloadUrl: json.data.download_url,
    sha256: json.data.sha256,
    size: json.data.size,
    expiresAt: json.data.expires_at,
  };
}

// 5. 完整安装流程
async function installExpert(slug: string, version: string): Promise<void> {
  const clientId = `hermes-web-ui-v${APP_VERSION}-user-${getUserId()}`;

  // 4.1 申请 URL
  const { downloadUrl, sha256, size, expiresAt } = await requestDownload(
    slug, version, clientId,
  );

  // 4.2 校验客户端是否有磁盘空间（size 单位 bytes）
  await ensureFreeSpace(size + 50 * 1024 * 1024);  // 留 50MB 余量

  // 4.3 流式下载到临时文件
  const tmpPath = await downloadToTempFile(downloadUrl, expiresAt);

  // 4.4 SHA256 校验
  const actualSha = await sha256File(tmpPath);
  if (actualSha !== sha256) {
    await fs.unlink(tmpPath);
    throw new Error(
      `SHA256 mismatch: expected ${sha256}, got ${actualSha}`,
    );
  }

  // 4.5 解析 manifest 决定解压路径
  const manifest = await readManifestFromZip(tmpPath);
  const installDir = `${PROFILE_ROOT}/${manifest.expert.slug}/${manifest.version.name}/`;
  await fs.mkdir(installDir, { recursive: true });

  // 4.6 解压（保留 manifest.json）
  await unzip(tmpPath, installDir);

  // 4.7 注册到本地 profile 列表
  await registerLocalProfile({
    slug: manifest.expert.slug,
    version: manifest.version.name,
    displayName: manifest.profileTemplate.displayName,
    installPath: installDir,
    starterPrompts: manifest.profileTemplate.starterPrompts,
    defaultSkills: manifest.profileTemplate.defaultSkills,
  });

  // 4.8 清理临时文件
  await fs.unlink(tmpPath);
}
```

---

## 7. 错误处理 & 重试策略

### 7.1 错误码速查

| 场景 | HTTP | 客户端建议 |
|------|------|------------|
| 网络超时/DNS 失败 | — | 重试 2-3 次，指数退避（1s / 2s / 4s） |
| 404 + code=404 | 404 | 给用户"该专家/版本不存在"提示，**不要**重试 |
| 400 + code=400 | 400 | 展示 message 给用户，**不要**重试 |
| 500 | 500 | 提示"服务端临时不可用"，5 分钟后重试 |
| download URL 过期 (HTTP 403) | 403 | **自动重新调 `/download/` 拿新 URL**，再下载一次 |
| SHA256 校验失败 | — | **不要**自动重试，给用户报错并清理临时文件 |
| 磁盘空间不足 | — | 提示用户清理后再试 |

### 7.2 关键反例

❌ **不要**直接拼下载 URL，必须用 `/download/` 返回的 `download_url`（含 OSS 签名）

❌ **不要**把 `client_id` 留空：传一个稳定的客户端标识，方便审计

❌ **不要**缓存 `download_url` 太久（OSS 签名默认 600s 过期）

❌ **不要**在本地修改 manifest 后再上传（云端会重新计算 SHA256，会失败）

---

## 8. 安全说明

- **不要**在客户端代码里硬编码 AK/SK — OSS 凭据只在云端
- **不要**信任 `manifest.version.artifactSha256` 字段 — 服务端会重算并与 ZIP 实际内容对比
- **不要**跨域调用未配 CORS 的源 — 当前公开接口未配 CORS（hermes-web-ui 是 Electron 桌面应用，不需要 CORS）
- **不要**把 `EXPERT_DOWNLOAD_SIGN_KEY` 透出到任何客户端代码

---

## 9. 版本兼容策略

| 行为 | 策略 |
|------|------|
| 公开 API 新增**可选字段** | 向后兼容，客户端可忽略未知字段 |
| 公开 API 字段**重命名** | 不允许（破坏兼容）。只能新增字段 |
| 公开 API 字段**删除** | 走 deprecation 流程：先标记 deprecated → 6 个月后删除 |
| 公开 API 字段**类型变更** | 不允许（破坏兼容） |
| 新增**新端点** | 直接新增，旧客户端不调用即可 |
| 状态码**新增类别** | 旧客户端可能没处理，但不影响成功路径 |

**版本号**：
- 本文档当前为 v1.0
- 任何破坏兼容的变更 → 主版本号 +1
- 新增/可选变更 → 次版本号 +1
- 文档修修补补 → 修订号 +1

---

## 10. 沙箱 / 测试环境

| 环境 | Base URL | 用途 |
|------|----------|------|
| dev (本地) | `http://127.0.0.1:8000` | 开发联调 |
| staging | （部署方提供） | 集成测试 |
| prod | （部署方提供） | 真实环境 |

staging 桶已就绪：

| 配置 | 值 |
|------|---|
| Bucket | `tangledup-ai-staging` |
| Region | `oss-cn-shanghai` |
| 业务前缀 | `quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/` |
| 资源示例路径 | `quanthermes_pj/quanthermes_web_ui/zhuanjia/expert-packages/fullstack-architect/1.0.0/expert-package.zip` |

---

## 11. 修订记录

| 版本 | 日期 | 主要变更 |
|------|------|----------|
| v1.0 | 2026-06-20 | 首版集成契约发布（与云端 design v1.2 对齐） |

---

## 12. 关联文档

- [`expert_marketplace_design.md`](./expert_marketplace_design.md) — 云端管理后台设计（v1.2）
- [`expert_marketplace_task_specs.md`](./expert_marketplace_task_specs.md) — 8 个 SPEC 派工
- [`EXPERT_MARKETPLACE_PROGRESS.md`](./EXPERT_MARKETPLACE_PROGRESS.md) — 当前进度与工作记录
- hermes-web-ui 侧参考（待建）：`hermes-web-ui/docs/adr/ADR-0005-expert-marketplace-profile-integration.md`
