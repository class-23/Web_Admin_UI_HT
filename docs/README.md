# QuantClaw 管理端文档索引

## 设计文档

- `admin_backend_design.md`
  - 现有管理后台后端设计，包含用户、设备版本、仪表盘、权限与数据库设计
- `admin_frontend_design.md`
  - 现有管理后台前端页面与交互设计
- `expert_marketplace_design.md`
  - 新增专家系统与专家团云端管理设计，定义专家目录、版本、发布、下载分发与对 `hermes-web-ui` 的契约
- `expert_marketplace_task_specs.md`
  - 专家系统云端开发边界、技术收束边界与任务 Specs，用于后续派工和验收
- `EXPERT_MARKETPLACE_PROGRESS.md`
  - 专家系统当前进度、工作记录与下阶段入口
- `expert_client_integration_spec.md`
  - 与 `hermes-web-ui` 客户端的集成契约（公开 API、manifest、下载）
- `EXPERT_MARKETPLACE_WRAPUP_SPEC.md`
  - 收尾派工 spec：管理端 UI 闭环 / 文档同步 / 启动配置 / 首版内容
- `docker_deployment.md`
  - Docker 部署说明
- `adr/0000-tech-stack.md`
  - 专家系统技术栈选型决策记录（Architecture Decision Record）

## 建议阅读顺序

1. `admin_backend_design.md`
2. `admin_frontend_design.md`
3. `expert_marketplace_design.md`
4. `expert_marketplace_task_specs.md`
5. `EXPERT_MARKETPLACE_PROGRESS.md`
6. `expert_client_integration_spec.md`
7. `EXPERT_MARKETPLACE_WRAPUP_SPEC.md`
8. `adr/0000-tech-stack.md`
9. `docker_deployment.md`

## 与本地客户端的关系

云端专家市场设计与本地端接入设计配套使用。

对应本地文档位于：

- `G:\AIproject\longxia_keli\hermes-web-ui\docs\adr\ADR-0005-expert-marketplace-profile-integration.md`
