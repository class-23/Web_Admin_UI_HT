# apps/expert_app/permissions.py
"""
专家系统权限薄包装。

设计：单一 admin 角色（v1.1），统一使用 apps.auth_app.permissions.require_admin。
这里只是预留 expert_app 自己的扩展点（按 expert / version / public 三层细分），
Phase 1 全部沿用 require_admin。
"""

from apps.auth_app.permissions import require_admin  # noqa: F401


def require_admin_expert(view_func):
    """占位：未来可按 expert.kind/owner 等做细粒度校验。Phase 1 复用 require_admin。"""
    return require_admin(view_func)


def require_admin_version(view_func):
    """占位：版本相关操作。Phase 1 复用 require_admin。"""
    return require_admin(view_func)