# ADR-0000: 专家系统技术栈选型

> 状态：已采纳  
> 日期：2026-06-20  
> 决策者：Cloud（资深全栈工程师）

## 背景

在 `Web_Admin_UI_HT` 仓库中新增专家系统与专家团云端管理模块。需要为 Django monorepo 选择一套稳定的技术栈，满足：

- 与现有管理后台无缝集成
- 支持专家包上传、存储、分发
- 提供稳定的公开 API 供客户端 `hermes-web-ui` 消费
- 具备可审计的下载分发能力

## 决策

### 1. Web 框架与 API

**选择**：Django + Django REST Framework (DRF)  
**理由**：仓库已有稳定的 Django 4.2 + DRF 基座，`auth_app`、`device_app` 均为同一模式。引入新框架（FastAPI 等）会引入构建、部署、运维两套体系，收益远低于成本。

### 2. 数据库

**选择**：PostgreSQL（沿用现有）  
**理由**：已有 PostgreSQL 面板（1Panel）生产实例，`auth_app`、`device_app` 共用。专家系统的分类、专家、版本、日志模型均为关系型结构，PostgreSQL 的 JSONB 字段天然适合 `manifest_json` 存储。

### 3. 对象存储

**选择**：阿里云 OSS（`oss2` SDK）  
**理由**：
- 专家包 ZIP（可能 ≥ 10 MiB）不适合落数据库
- OSS 提供原生签名 URL（PUT/GET），支持客户端直传，减轻服务器带宽压力
- `oss2` SDK 成熟稳定，Python 生态友好
- CDN 分发可选（通过 `OSS_CDN_DOMAIN` 配置）

### 4. 存储适配层

**选择**：双适配器模式（`local` + `oss`）  
**理由**：
- dev/test/CI 场景不需要真实 OSS 凭据，`local` 适配器写入本地文件系统
- 生产环境切 `oss` 适配器，view 层通过 `get_storage()` 工厂获取，不感知后端实现
- 测试无需 mock 外部存储；`oss_smoke_test` 管理命令可独立验证真实 OSS 通路

### 5. 下载分发签名

**选择**：HMAC-SHA256 签名 URL  
**理由**：
- OSS 原生签名仅保证链路安全，无法按"谁、什么时候、为哪个版本"审计
- 服务端在签名 URL 上叠加 `hmac` / `hmac_exp` / `client_id` 参数，同步写入 `ExpertDownloadLog`
- 密钥 `EXPERT_DOWNLOAD_SIGN_KEY` 独立于 `DJANGO_SECRET_KEY`，实现职责分离

### 6. 资源校验

**选择**：JSON Schema（draft 2020-12）  
**理由**：
- `expert_manifest.schema.json` 在 `confirm-upload` 阶段严格校验
- 阻断客户端提交格式错误的 manifest
- 与 `expert_marketplace_design.md` §6.3 定义的 manifest 结构保持一致

### 7. 管理员角色

**选择**：单一 `is_staff` 角色  
**理由**：首版收敛管理员权限，不引入多角色模型。所有管理端 API 继承 DRF 默认 `IsAdminUser`。后续如需细分，通过 Django `Group` / `Permission` 扩展，不影响现有接口路径。

### 8. 前端

**选择**：原生 HTML + CSS + JavaScript（沿用现有）  
**理由**：仓库管理端为原生三件套 + 统一 `api.js` 封装，引入框架会增加打包、路由、认证对接成本。

## 影响

- `requirements.txt` 新增 `oss2` 和 `jsonschema` 依赖
- `.env` 新增 `OSS_*` / `EXPERT_*` / `STORAGE_BACKEND` / `OSS_KEY_PREFIX` 等配置项
- 启动期 fail-fast 校验：存储后端、签名 key、业务前缀
- 公开 API（catalog / manifest / download）无需管理员登录

## 被拒绝的选项

| 选项 | 拒绝理由 |
|------|----------|
| FastAPI 独立模块 | 增加构建、部署、运维两套体系，收益不抵成本 |
| MySQL / SQLite 生产用 | PostgreSQL 已有生产实例，JSONB 支持优于 MySQL |
| AWS S3（boto3） | 仓库对接阿里云 1Panel 面板，统一运维 |
| 仅服务端代理上传 | 大流量经服务器转发，浪费带宽，增加延迟 |
| 轻量字典校验替代 JSON Schema | 复杂嵌套结构表述力不足，长期维护成本高 |

## 关联文档

- `docs/expert_marketplace_design.md` §3 选型结论
- `docs/admin_backend_design.md`
- `requirements.txt`
