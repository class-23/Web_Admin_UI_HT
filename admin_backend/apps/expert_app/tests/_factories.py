# apps/expert_app/tests/_factories.py
"""
测试公共工具：构造带 admin_user 的 RequestFactory 请求。
"""

import json

from django.test import RequestFactory

from apps.auth_app.backends import AdminUser


def make_admin_request(method: str, path: str, data: dict | None = None, user_id: int = 1):
    """构造一个携带 admin 身份信息的请求。

    method 使用 Django RequestFactory 的小写约定：get / post / put / delete。
    """
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method.lower())(path, body, content_type='application/json')
    request.admin_user = AdminUser(username='testadmin', role='role_adm_3k9p', user_id=user_id)
    return request


def make_public_request(method: str, path: str, data: dict | None = None):
    """构造一个无 admin 身份信息的公开请求。"""
    factory = RequestFactory()
    body = json.dumps(data) if data is not None else None
    request = getattr(factory, method.lower())(path, body, content_type='application/json')
    request.admin_user = None
    return request