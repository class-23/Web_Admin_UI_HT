"""
团队成员管理 API 测试（Phase 3 增补）

覆盖：
  - GET /api/experts/admin/{id}/team-members/
  - POST /api/experts/admin/{id}/team-members/
  - DELETE /api/experts/admin/team-members/{id}/
  - kind 校验（只有 team 可配成员）
  - 成员必须为单专家
"""

from django.test import TestCase

from apps.expert_app.models import Expert, ExpertCategory, ExpertTeamMember
from apps.expert_app.tests._factories import make_admin_request


CATEGORY_PAYLOAD = {'name': '工程', 'slug': 'engineering', 'sort_order': 1}


def _create_expert(slug='test', kind=Expert.KIND_EXPERT, name='X'):
    cat, _ = ExpertCategory.objects.get_or_create(slug=CATEGORY_PAYLOAD['slug'], defaults=CATEGORY_PAYLOAD)
    return Expert.objects.create(slug=slug, name=name, kind=kind, category=cat)


class TeamMembersAPITests(TestCase):
    def setUp(self) -> None:
        self._orig_call = _patch_admin_middleware().__call__
        self.team = _create_expert('team-a', Expert.KIND_TEAM, 'Team A')
        self.member1 = _create_expert('member-1', Expert.KIND_EXPERT, 'Member 1')
        self.member2 = _create_expert('member-2', Expert.KIND_EXPERT, 'Member 2')
        self.plain = _create_expert('plain', Expert.KIND_EXPERT, 'Plain Expert')

    def tearDown(self) -> None:
        from apps.auth_app.middleware import AdminAuthMiddleware
        AdminAuthMiddleware.__call__ = self._orig_call

    def test_get_members_empty(self):
        from apps.expert_app import views
        req = make_admin_request('GET', f'/api/experts/admin/{self.team.pk}/team-members/')
        resp = views.admin_expert_team_members_view(req, expert_id=self.team.pk)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['members'], [])

    def test_post_creates_member(self):
        from apps.expert_app import views
        req = make_admin_request('POST', f'/api/experts/admin/{self.team.pk}/team-members/', {
            'member_expert_id': self.member1.pk,
            'role_name': '前端',
            'is_captain': True,
            'sort_order': 1,
        })
        resp = views.admin_expert_team_members_view(req, expert_id=self.team.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(ExpertTeamMember.objects.filter(team_expert=self.team).count(), 1)
        m = ExpertTeamMember.objects.get(team_expert=self.team, member_expert=self.member1)
        self.assertEqual(m.role_name, '前端')
        self.assertTrue(m.is_captain)

    def test_post_rejects_team_as_member(self):
        from apps.expert_app import views
        # 把 self.team 当成员加进自己 → 失败（kind!=expert）
        req = make_admin_request('POST', f'/api/experts/admin/{self.team.pk}/team-members/', {
            'member_expert_id': self.team.pk,
        })
        resp = views.admin_expert_team_members_view(req, expert_id=self.team.pk)
        self.assertEqual(resp.status_code, 400)

    def test_get_on_non_team_returns_400(self):
        from apps.expert_app import views
        req = make_admin_request('GET', f'/api/experts/admin/{self.plain.pk}/team-members/')
        resp = views.admin_expert_team_members_view(req, expert_id=self.plain.pk)
        self.assertEqual(resp.status_code, 400)

    def test_delete_member(self):
        from apps.expert_app import views
        m = ExpertTeamMember.objects.create(
            team_expert=self.team, member_expert=self.member1,
            role_name='X', sort_order=1, is_captain=False,
        )
        req = make_admin_request('DELETE', f'/api/experts/admin/team-members/{m.pk}/')
        resp = views.admin_expert_team_member_delete_view(req, member_id=m.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(ExpertTeamMember.objects.filter(pk=m.pk).exists())


# ============================================================
# 工具
# ============================================================
def _patch_admin_middleware():
    from apps.auth_app.middleware import AdminAuthMiddleware

    def passthrough(self, request):
        request.admin_user = getattr(request, 'admin_user', None)
        if request.admin_user is None and not AdminAuthMiddleware._is_public(request.path):
            from django.http import JsonResponse
            return JsonResponse({'code': 401, 'message': '未登录'}, status=401)
        return self.get_response(request)

    AdminAuthMiddleware.__call__ = passthrough
    return AdminAuthMiddleware


# Make json available
import json
