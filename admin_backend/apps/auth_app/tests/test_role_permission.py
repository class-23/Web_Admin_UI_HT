"""
用户角色修改权限控制  单元测试

测试范围
  - require_superadmin 装饰器拒绝普通管理员
  - user_role_update_view 业务逻辑
      * 拒绝超级管理员修改自己的角色防自我降级
      * 拒绝修改其他超级管理员角色防超管互改
      * 接受普通用户角色升级/降级
      * 操作前后写入 admin_operation_logs
      * role 值不合法时拒绝
      * 目标用户不存在时 404
"""

import json
from unittest.mock import patch, MagicMock

from django.test import TestCase, RequestFactory

from apps.auth_app.backends import AdminUser
from apps.auth_app.models import AdminOperationLog
from apps.auth_app.views import user_role_update_view


# ============================================================
# 工具构造请求
# ============================================================


def _make_superadmin_request(method, path, body_dict=None, target_user_id=None):
    """
    构造一个"硬编码超级管理员"发起的请求
    硬编码超管role=role_super_admin, user_id=None
    """
    factory = RequestFactory()
    body = json.dumps(body_dict) if body_dict is not None else None
    request = getattr(factory, method)(path, body, content_type='application/json')
    request.admin_user = AdminUser(
        username='quantadmin',
        role='role_super_admin',
        user_id=None,  # 硬编码超管无数据库 user_id
    )
    request._target_user_id = target_user_id
    return request


def _make_db_admin_request(method, path, body_dict=None, admin_user_id=100):
    """
    构造一个"数据库管理员"发起的请求
    数据库管理员role=role_adm_3k9p, user_id=某个数据库ID
    """
    factory = RequestFactory()
    body = json.dumps(body_dict) if body_dict is not None else None
    request = getattr(factory, method)(path, body, content_type='application/json')
    request.admin_user = AdminUser(
        username='dbadmin',
        role='role_adm_3k9p',
        user_id=admin_user_id,
    )
    return request


def _fake_user(id, username, role):
    """
    Helper: build a fake User row.
    """
    pass