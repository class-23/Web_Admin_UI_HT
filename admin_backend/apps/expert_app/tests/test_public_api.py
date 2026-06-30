"""
专家系统公开 API 单元测试。

覆盖：
  - catalog 仅返回 status=published + 至少一个已发布版本
  - detail / latest 仅对 published 可见，未知 slug 返回 404
  - 公开接口无需管理员认证（middleware 允许匿名访问）
"""

import json

from django.test import TestCase

from apps.expert_app.models import Expert, ExpertCategory, ExpertVersion
from apps.expert_app.tests._factories import make_public_request


def _make_full_setup(category_slug: str = 'engineering'):
    cat = ExpertCategory.objects.create(name='工程', slug=category_slug, sort_order=1)
    expert = Expert.objects.create(
        slug='fullstack-architect',
        name='全栈架构专家',
        kind=Expert.KIND_EXPERT,
        category=cat,
        summary='架构评审',
        status=Expert.STATUS_PUBLISHED,
        is_featured=True,
    )
    version = ExpertVersion.objects.create(
        expert=expert,
        version='1.0.0',
        artifact_url='expert-packages/fullstack-architect/1.0.0/expert-package.zip',
        artifact_sha256='a' * 64,
        artifact_size=123456,
        manifest_json={'expert': {'slug': 'fullstack-architect'}, 'version': {'name': '1.0.0'}},
        is_published=True,
    )
    return cat, expert, version


class PublicCatalogTests(TestCase):
    def test_catalog_only_returns_published_with_version(self):
        from apps.expert_app import views

        cat, expert, version = _make_full_setup()

        # draft 专家不应出现
        Expert.objects.create(
            slug='draft-expert',
            name='草稿',
            kind=Expert.KIND_EXPERT,
            category=cat,
            status=Expert.STATUS_DRAFT,
        )
        # published 但没有发布版本，也不应出现
        Expert.objects.create(
            slug='no-version',
            name='无版本',
            kind=Expert.KIND_EXPERT,
            category=cat,
            status=Expert.STATUS_PUBLISHED,
        )

        req = make_public_request('GET', '/api/experts/catalog/')
        resp = views.public_catalog_view(req)
        self.assertEqual(resp.status_code, 200)
        slugs = [e['slug'] for e in json.loads(resp.content)['data']['experts']]
        self.assertEqual(slugs, ['fullstack-architect'])
        categories = [c['slug'] for c in json.loads(resp.content)['data']['categories']]
        self.assertIn('engineering', categories)

    def test_catalog_filter_by_category(self):
        from apps.expert_app import views

        _make_full_setup()
        cat2 = ExpertCategory.objects.create(name='产品', slug='product', sort_order=2)
        expert2 = Expert.objects.create(
            slug='product-pm',
            name='产品经理',
            kind=Expert.KIND_EXPERT,
            category=cat2,
            status=Expert.STATUS_PUBLISHED,
        )
        ExpertVersion.objects.create(
            expert=expert2,
            version='1.0.0',
            artifact_url='expert-packages/product-pm/1.0.0/expert-package.zip',
            artifact_sha256='b' * 64,
            artifact_size=2048,
            is_published=True,
        )

        req = make_public_request('GET', '/api/experts/catalog/?category=product')
        resp = views.public_catalog_view(req)
        self.assertEqual(resp.status_code, 200)
        slugs = [e['slug'] for e in json.loads(resp.content)['data']['experts']]
        self.assertEqual(slugs, ['product-pm'])


class PublicDetailTests(TestCase):
    def test_detail_for_published_expert(self):
        from apps.expert_app import views

        _make_full_setup()
        req = make_public_request('GET', '/api/experts/fullstack-architect/detail/')
        resp = views.public_expert_detail_view(req, slug='fullstack-architect')
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)['data']
        self.assertEqual(data['slug'], 'fullstack-architect')
        self.assertEqual(data['latest_version']['version'], '1.0.0')

    def test_detail_404_for_unknown_slug(self):
        from apps.expert_app import views

        req = make_public_request('GET', '/api/experts/no-such/detail/')
        resp = views.public_expert_detail_view(req, slug='no-such')
        self.assertEqual(resp.status_code, 404)

    def test_detail_404_for_draft_expert(self):
        from apps.expert_app import views

        cat = ExpertCategory.objects.create(name='工程', slug='engineering', sort_order=1)
        Expert.objects.create(
            slug='draft',
            name='草稿',
            kind=Expert.KIND_EXPERT,
            category=cat,
            status=Expert.STATUS_DRAFT,
        )
        req = make_public_request('GET', '/api/experts/draft/detail/')
        resp = views.public_expert_detail_view(req, slug='draft')
        self.assertEqual(resp.status_code, 404)


class PublicLatestTests(TestCase):
    def test_latest_returns_most_recent_published_version(self):
        from apps.expert_app import views

        _make_full_setup()
        cat = ExpertCategory.objects.get(slug='engineering')
        expert = Expert.objects.get(slug='fullstack-architect')
        ExpertVersion.objects.create(
            expert=expert,
            version='1.1.0',
            artifact_url='expert-packages/fullstack-architect/1.1.0/expert-package.zip',
            artifact_sha256='c' * 64,
            artifact_size=4096,
            is_published=True,
        )

        req = make_public_request('GET', '/api/experts/fullstack-architect/latest/')
        resp = views.public_expert_latest_view(req, slug='fullstack-architect')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(json.loads(resp.content)['data']['version'], '1.1.0')

    def test_latest_returns_null_when_no_published_version(self):
        from apps.expert_app import views

        cat = ExpertCategory.objects.create(name='工程', slug='engineering', sort_order=1)
        Expert.objects.create(
            slug='no-version',
            name='无版本',
            kind=Expert.KIND_EXPERT,
            category=cat,
            status=Expert.STATUS_PUBLISHED,
        )
        req = make_public_request('GET', '/api/experts/no-version/latest/')
        resp = views.public_expert_latest_view(req, slug='no-version')
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(json.loads(resp.content)['data'])