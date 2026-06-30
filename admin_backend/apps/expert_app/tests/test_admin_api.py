"""
专家系统管理端 API 单元测试（Phase 1 范围）。

覆盖：
  - 分类 CRUD
  - 专家主体 CRUD
  - 版本 CRUD + publish / unpublish
  - ExpertPublishLog 写入断言
"""

import json

from django.test import TestCase

from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertPublishLog,
    ExpertVersion,
)
from apps.expert_app.tests._factories import make_admin_request


CATEGORY_PAYLOAD = {'name': '工程', 'slug': 'engineering', 'sort_order': 1}


class CategoryCrudTests(TestCase):
    def setUp(self) -> None:
        # 通过 API 验证 require_admin 装饰器是否正常工作（fixture 已被 middleware bypass）
        from apps.auth_app.middleware import AdminAuthMiddleware
        self._orig_call = AdminAuthMiddleware.__call__

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call

    def _bypass_middleware(self):
        """测试环境绕过 Session 中间件，直接调用 view 函数。"""
        from apps.auth_app.middleware import AdminAuthMiddleware

        def passthrough(self, request):
            request.admin_user = getattr(request, 'admin_user', None)
            if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
                from django.http import JsonResponse
                return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
            return self.get_response(request)

        AdminAuthMiddleware.__call__ = passthrough

    def test_category_create_and_list(self):
        self._bypass_middleware()
        from apps.expert_app import views

        req = make_admin_request('POST', '/api/experts/admin/categories/create/', CATEGORY_PAYLOAD)
        resp = views.admin_category_create_view(req)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(json.loads(resp.content)['data']['slug'], 'engineering')

        req = make_admin_request('GET', '/api/experts/admin/categories/')
        resp = views.admin_category_list_view(req)
        self.assertEqual(resp.status_code, 200)
        names = [c['slug'] for c in json.loads(resp.content)['data']['categories']]
        self.assertIn('engineering', names)

    def test_invalid_slug_rejected(self):
        self._bypass_middleware()
        from apps.expert_app import views

        req = make_admin_request(
            'POST',
            '/api/experts/admin/categories/create/',
            {'name': 'X', 'slug': 'Bad Slug!'},
        )
        resp = views.admin_category_create_view(req)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('slug', json.loads(resp.content)['errors'])


class ExpertCrudTests(TestCase):
    def setUp(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        self._orig_call = AdminAuthMiddleware.__call__
        self._patch_middleware()
        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call

    def _patch_middleware(self):
        from apps.auth_app.middleware import AdminAuthMiddleware

        def passthrough(self, request):
            request.admin_user = getattr(request, 'admin_user', None)
            if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
                from django.http import JsonResponse
                return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
            return self.get_response(request)

        AdminAuthMiddleware.__call__ = passthrough

    def _create_payload(self) -> dict:
        return {
            'slug': 'fullstack-architect',
            'name': '全栈架构专家',
            'kind': Expert.KIND_EXPERT,
            'category': self.category.pk,
            'summary': '架构评审与系统拆分',
            'default_launch_target': 'chat',
        }

    def test_create_and_detail_expert(self):
        from apps.expert_app import views

        req = make_admin_request('POST', '/api/experts/admin/create/', self._create_payload())
        resp = views.admin_expert_create_view(req)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['slug'], 'fullstack-architect')

        log = ExpertPublishLog.objects.filter(expert__slug='fullstack-architect').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.action, ExpertPublishLog.ACTION_CREATE)
        self.assertEqual(log.operator_username, 'testadmin')

        req = make_admin_request('GET', f'/api/experts/admin/{data["id"]}/')
        resp = views.admin_expert_detail_view(req, expert_id=data['id'])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(json.loads(resp.content)['data']['slug'], 'fullstack-architect')

    def test_archive_expert(self):
        from apps.expert_app import views

        req = make_admin_request('POST', '/api/experts/admin/create/', self._create_payload())
        resp = views.admin_expert_create_view(req)
        expert_id = json.loads(resp.content)['data']['id']

        req = make_admin_request('POST', f'/api/experts/admin/{expert_id}/archive/')
        resp = views.admin_expert_archive_view(req, expert_id=expert_id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(json.loads(resp.content)['data']['status'], Expert.STATUS_ARCHIVED)
        self.assertFalse(Expert.objects.get(pk=expert_id).is_featured)

        log = ExpertPublishLog.objects.filter(
            expert_id=expert_id, action=ExpertPublishLog.ACTION_ARCHIVE
        ).first()
        self.assertIsNotNone(log)

    def test_team_with_members_validates_kind(self):
        from apps.expert_app import views

        member_payload = self._create_payload()
        member_payload['slug'] = 'member-1'
        req = make_admin_request('POST', '/api/experts/admin/create/', member_payload)
        resp = views.admin_expert_create_view(req)
        member_id = json.loads(resp.content)['data']['id']

        team_payload = {
            'slug': 'software-team',
            'name': '软件团队',
            'kind': Expert.KIND_TEAM,
            'category': self.category.pk,
            'team_members': [{'member_expert': member_id, 'role_name': '前端', 'sort_order': 1}],
        }
        req = make_admin_request('POST', '/api/experts/admin/create/', team_payload)
        resp = views.admin_expert_create_view(req)
        self.assertEqual(resp.status_code, 200)
        team_id = json.loads(resp.content)['data']['id']
        self.assertEqual(len(json.loads(resp.content)['data']['team_members']), 1)

        # kind=expert 不允许配置成员
        bad_payload = self._create_payload()
        bad_payload['team_members'] = [{'member_expert': member_id}]
        req = make_admin_request('POST', '/api/experts/admin/create/', bad_payload)
        resp = views.admin_expert_create_view(req)
        self.assertEqual(resp.status_code, 400)


class VersionCrudTests(TestCase):
    def setUp(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        self._orig_call = AdminAuthMiddleware.__call__

        def passthrough(self, request):
            request.admin_user = getattr(request, 'admin_user', None)
            if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
                from django.http import JsonResponse
                return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
            return self.get_response(request)

        AdminAuthMiddleware.__call__ = passthrough

        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='fullstack-architect',
            name='全栈架构专家',
            kind=Expert.KIND_EXPERT,
            category=self.category,
        )

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call

    def test_create_version_with_sha256_validation(self):
        from apps.expert_app import views

        # 非法 SHA256
        bad_payload = {
            'version': '1.0.0',
            'artifact_url': 'expert-packages/fullstack-architect/1.0.0/expert-package.zip',
            'artifact_sha256': 'not-hex',
            'artifact_size': 1024,
        }
        req = make_admin_request(
            'POST', f'/api/experts/admin/{self.expert.pk}/versions/create/', bad_payload
        )
        resp = views.admin_expert_version_create_view(req, expert_id=self.expert.pk)
        self.assertEqual(resp.status_code, 400)

        # 合法 SHA256
        good_payload = dict(bad_payload)
        good_payload['artifact_sha256'] = 'a' * 64
        req = make_admin_request(
            'POST', f'/api/experts/admin/{self.expert.pk}/versions/create/', good_payload
        )
        resp = views.admin_expert_version_create_view(req, expert_id=self.expert.pk)
        self.assertEqual(resp.status_code, 200)
        version_id = json.loads(resp.content)['data']['id']

        # 唯一性：重复版本号应被拒
        req = make_admin_request(
            'POST', f'/api/experts/admin/{self.expert.pk}/versions/create/', good_payload
        )
        resp = views.admin_expert_version_create_view(req, expert_id=self.expert.pk)
        self.assertEqual(resp.status_code, 400)

        # publish 必须有 manifest
        req = make_admin_request('PUT', f'/api/experts/admin/versions/{version_id}/publish/')
        resp = views.admin_expert_version_publish_view(req, version_id=version_id)
        self.assertEqual(resp.status_code, 400)

        # 写入 manifest 后可发布
        ExpertVersion.objects.filter(pk=version_id).update(
            manifest_json={'expert': {'slug': 'fullstack-architect'}, 'version': {'name': '1.0.0'}}
        )
        req = make_admin_request('PUT', f'/api/experts/admin/versions/{version_id}/publish/')
        resp = views.admin_expert_version_publish_view(req, version_id=version_id)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(json.loads(resp.content)['data']['is_published'])

        log = ExpertPublishLog.objects.filter(
            version_id=version_id, action=ExpertPublishLog.ACTION_PUBLISH
        ).first()
        self.assertIsNotNone(log)

        # unpublish
        req = make_admin_request('PUT', f'/api/experts/admin/versions/{version_id}/unpublish/')
        resp = views.admin_expert_version_unpublish_view(req, version_id=version_id)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(json.loads(resp.content)['data']['is_published'])


class PublishLogTests(TestCase):
    def setUp(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        self._orig_call = AdminAuthMiddleware.__call__

        def passthrough(self, request):
            request.admin_user = getattr(request, 'admin_user', None)
            if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
                from django.http import JsonResponse
                return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
            return self.get_response(request)

        AdminAuthMiddleware.__call__ = passthrough

        self.category = ExpertCategory.objects.create(**CATEGORY_PAYLOAD)
        self.expert = Expert.objects.create(
            slug='p-expert',
            name='P',
            kind=Expert.KIND_EXPERT,
            category=self.category,
        )

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call

    def test_publish_logs_endpoint_returns_history(self):
        from apps.expert_app import views

        ExpertPublishLog.objects.create(
            expert=self.expert,
            action=ExpertPublishLog.ACTION_CREATE,
            operator_username='testadmin',
            detail={'note': 'fixture'},
        )

        req = make_admin_request('GET', f'/api/experts/admin/{self.expert.pk}/publish-logs/')
        resp = views.admin_expert_publish_logs_view(req, expert_id=self.expert.pk)
        self.assertEqual(resp.status_code, 200)
        logs = json.loads(resp.content)['data']['logs']
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]['action'], ExpertPublishLog.ACTION_CREATE)