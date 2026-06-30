# QuantClaw 专家系统云端开发边界与任务 Specs

> 版本：v1.0  
> 更新时间：2026-06-20  
> 状态：可派工

---

## 1. 文档目标

本文档将“专家系统 / 专家团”云端部分的开发边界、技术收束边界与任务拆分固定为可执行的 `Specs`，用于实际派工、排期和验收。

本文档只覆盖 `Web_Admin_UI_HT` 的云端控制面与分发面，不覆盖本地客户端安装与激活。

关联总方案：

- `expert_marketplace_design.md`

---

## 2. 开发边界

### 2.1 本仓库负责

本仓库负责以下能力：

- 专家分类管理
- 专家与专家团主体管理
- 专家版本管理
- 发布 / 取消发布 / 归档
- 专家包元数据与资源地址管理
- 对 `hermes-web-ui` 提供公开目录和下载能力
- 审计日志与发布操作留痕

### 2.2 本仓库不负责

以下能力明确不在本仓库实现：

- 本地 ZIP 解压
- 本地安装状态管理
- 本地创建 `expert profile`
- 聊天、全局代理、群聊运行时
- 用户模型配置和 API Key 配置

---

## 3. 技术收束边界

### 3.1 固定技术栈

云端实现必须统一到当前仓库真实技术栈：

- `Django`
- `Django REST Framework`
- `PostgreSQL`
- 管理端前端：原生 `HTML + CSS + JavaScript`

### 3.2 固定模块落点

新增模块固定为：

```text
admin_backend/apps/expert_app/
```

### 3.3 固定资源分发策略

- 数据库存元数据，不存专家 ZIP 包本体
- 资源统一走对象存储
- 下载地址由服务端发放签名 URL

### 3.4 固定权限边界

- 管理接口沿用当前 Session + CSRF
- 首版仅管理员可进入专家系统后台
- 首版仅超级管理员允许执行发布/取消发布/归档

### 3.5 固定数据边界

- 专家不是登录用户
- 专家团不是群聊房间实例
- 专家包必须显式版本化
- 客户端只能消费已发布版本

### 3.6 首版明确不做

- 不新增 FastAPI 服务
- 不拆独立云端仓库
- 不做支付
- 不做多租户
- 不做评论评分
- 不做复杂灰度策略
- 不做推荐排序系统

---

## 4. 验收总原则

所有任务都必须满足以下通用验收标准：

- 不破坏现有 `auth_app / device_app / dashboard_app`
- 接口响应仍使用统一 `code / message / data` 结构
- 模块职责清晰，不把下载资源逻辑塞进无关 App
- 新表和迁移可在 PostgreSQL 中独立执行
- 管理端页面风格与现有后台保持一致

---

## 5. 任务总览

| Spec | 名称 | 负责人建议 | 依赖 |
|------|------|------------|------|
| `SPEC-01` | 云端数据模型与迁移 | 后端 | 无 |
| `SPEC-02` | `expert_app` 基础骨架 | 后端 | `SPEC-01` 可并行部分进行 |
| `SPEC-03` | 专家主体 CRUD | 后端 | `SPEC-01` `SPEC-02` |
| `SPEC-04` | 版本管理与发布流 | 后端 | `SPEC-01` `SPEC-02` |
| `SPEC-05` | 公开 catalog/detail/latest/manifest API | 后端 | `SPEC-03` `SPEC-04` |
| `SPEC-06` | 下载接口与签名 URL | 后端 | `SPEC-04` |
| `SPEC-07` | 管理端 Experts 列表页 | 前端 | `SPEC-03` |
| `SPEC-08` | 管理端详情与版本管理 UI | 前端 | `SPEC-04` `SPEC-05` |

---

## 6. SPEC-01 云端数据模型与迁移

### 背景

专家系统需要独立的数据模型承载分类、主体、版本、团队成员和发布审计，不能复用现有 `device_versions` 表。

### 目标

建立 `expert_app` 所需 PostgreSQL 表和 Django model。

### 范围

必须包含：

- `ExpertCategory`
- `Expert`
- `ExpertVersion`
- `ExpertTeamMember`
- `ExpertPublishLog`

可选包含：

- `ExpertDownloadLog`

### 改动范围

- `admin_backend/apps/expert_app/models.py`
- `admin_backend/apps/expert_app/migrations/*`

### 验收标准

- `python manage.py makemigrations expert_app` 成功
- `python manage.py migrate` 成功
- 唯一约束和外键关系符合设计文档
- 不影响现有表结构

### 不包含

- 不包含任何 API
- 不包含管理端页面

---

## 7. SPEC-02 expert_app 基础骨架

### 背景

需要先把 `expert_app` 作为独立模块接入 Django 系统，确保后续接口和页面有稳定挂载点。

### 目标

完成 app 注册、路由挂载、序列化器和权限模块骨架。

### 范围

- 注册 `apps.expert_app`
- 在根路由挂载 `/api/experts/`
- 创建 `serializers.py`
- 创建 `views.py`
- 创建 `urls.py`
- 创建 `permissions.py`

### 改动范围

- `admin_backend/admin_backend/settings.py`
- `admin_backend/admin_backend/urls.py`
- `admin_backend/apps/expert_app/*`

### 验收标准

- Django 服务可正常启动
- `/api/experts/` 路由存在
- 代码结构与现有 app 风格一致

### 不包含

- 不要求完整业务逻辑

---

## 8. SPEC-03 专家主体 CRUD

### 背景

管理端必须先能维护专家与专家团主体，才能继续做版本和发布。

### 目标

实现专家主体和分类的基础管理能力。

### 范围

- 分类列表 / 新增 / 编辑
- 专家列表 / 详情 / 新增 / 编辑
- 专家团列表 / 详情 / 新增 / 编辑
- 归档

### 接口

- `GET /api/experts/admin/categories/`
- `POST /api/experts/admin/categories/create/`
- `PUT /api/experts/admin/categories/{id}/`
- `GET /api/experts/admin/list/`
- `POST /api/experts/admin/create/`
- `GET /api/experts/admin/{id}/`
- `PUT /api/experts/admin/{id}/`
- `POST /api/experts/admin/{id}/archive/`

### 验收标准

- 管理员可通过 API 管理专家主体
- `kind=expert` 与 `kind=team` 能被正确区分
- 归档后条目不进入公开目录

### 不包含

- 不包含版本创建
- 不包含下载能力

---

## 9. SPEC-04 版本管理与发布流

### 背景

专家系统必须版本化，否则客户端无法可靠安装和升级。

### 目标

实现版本创建、编辑、发布、取消发布和发布日志。

### 范围

- 创建版本
- 更新版本元数据
- 发布
- 取消发布
- 写入发布日志

### 接口

- `GET /api/experts/admin/{id}/versions/`
- `POST /api/experts/admin/{id}/versions/create/`
- `PUT /api/experts/admin/versions/{id}/`
- `PUT /api/experts/admin/versions/{id}/publish/`
- `PUT /api/experts/admin/versions/{id}/unpublish/`

### 验收标准

- 一个专家可拥有多个版本
- 只有已发布版本可以进入公开接口
- 发布和取消发布会写审计日志

### 不包含

- 不包含客户端下载

---

## 10. SPEC-05 公开目录与 manifest API

### 背景

`hermes-web-ui` 只应通过公开只读接口获取专家目录和安装元信息。

### 目标

实现客户端消费所需的只读接口。

### 范围

- 已发布目录
- 条目详情
- 最新版本
- 版本 manifest

### 接口

- `GET /api/experts/catalog/`
- `GET /api/experts/{slug}/detail/`
- `GET /api/experts/{slug}/latest/`
- `GET /api/experts/{slug}/versions/{version}/manifest/`

### 验收标准

- 未登录客户端可读取已发布条目
- 返回数据仅包含已发布版本
- manifest 内容结构稳定

### 不包含

- 不包含下载 URL 生成

---

## 11. SPEC-06 下载接口与签名 URL

### 背景

客户端需要安全下载专家包，同时云端要保留一定的控制能力。

### 目标

实现下载接口、签名 URL 发放和下载审计。

### 范围

- 生成签名 URL
- 返回 `download_url + sha256 + size + expires_at`
- 下载日志

### 接口

- `POST /api/experts/{slug}/versions/{version}/download/`

### 验收标准

- 客户端可获取有效下载地址
- 超时 URL 失效
- 下载操作可审计

### 不包含

- 不做支付
- 不做复杂频控

---

## 12. SPEC-07 管理端 Experts 列表页

### 背景

云端能力需要可视化后台页面来供运营或管理员使用。

### 目标

在现有管理端中新增“专家系统”导航和列表页。

### 范围

- 左侧导航新增 `专家系统`
- 新增 `experts` 页面标识
- 列表页查询、筛选、状态展示

### 改动范围

- `frontend/index.html`
- `frontend/js/router.js`
- `frontend/js/api.js`
- `frontend/js/expert-management.js`
- `frontend/css/expert-management.css`

### 验收标准

- 管理员可进入专家系统页面
- 可查看专家与专家团列表
- 可看到分类、类型、版本、状态

### 不包含

- 不包含详情复杂编辑

---

## 13. SPEC-08 管理端详情与版本管理 UI

### 背景

列表页不足以支撑版本发布与专家团配置，需要详情和版本管理交互。

### 目标

完成主体详情、版本列表、发布按钮和专家团成员配置 UI。

### 范围

- 详情抽屉或详情面板
- 版本管理区
- 发布 / 取消发布按钮
- 专家团成员配置区

### 验收标准

- 管理员可从 UI 完成创建、编辑、发布
- 与后端接口联动正常
- 页面风格符合现有后台设计

### 不包含

- 不做高级运营功能

---

## 14. 推荐分工

### 后端

- `SPEC-01`
- `SPEC-02`
- `SPEC-03`
- `SPEC-04`
- `SPEC-05`
- `SPEC-06`

### 管理端前端

- `SPEC-07`
- `SPEC-08`

---

## 15. 执行顺序

推荐执行顺序：

1. `SPEC-01`
2. `SPEC-02`
3. `SPEC-03`
4. `SPEC-04`
5. `SPEC-05`
6. `SPEC-06`
7. `SPEC-07`
8. `SPEC-08`

---

## 16. 关联文档

- `expert_marketplace_design.md`
- `admin_backend_design.md`
- `admin_frontend_design.md`
- `G:\AIproject\longxia_keli\hermes-web-ui\docs\plans\expert_marketplace_local_task_specs.md`

