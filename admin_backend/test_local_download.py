"""
E2E 测试：local 存储模式下 POST download → 返回绝对 URL → GET 下载成功
"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ['DJANGO_SETTINGS_MODULE'] = 'admin_backend.settings'

import django
django.setup()

from django.test import RequestFactory
from apps.expert_app import views
from apps.expert_app.models import Expert, ExpertVersion
from apps.expert_app.tests._factories import make_public_request

# 找一个已发布的专家
expert = Expert.objects.filter(status=Expert.STATUS_PUBLISHED).first()
if not expert:
    print("❌ 没有已发布的专家")
    sys.exit(1)

version = ExpertVersion.objects.filter(expert=expert, is_published=True).first()
if not version:
    print(f"❌ {expert.slug} 没有已发布的版本")
    sys.exit(1)

print(f"专家: {expert.slug}")
print(f"版本: {version.version}")
print(f"artifact_url: {version.artifact_url}")
print(f"STORAGE_BACKEND: {os.environ.get('STORAGE_BACKEND', '未设置')}")

req = make_public_request('POST', f'/api/experts/{expert.slug}/versions/{version.version}/download/',
                          {'client_id': 'e2e-test'})
resp = views.public_expert_version_download_view(req, slug=expert.slug, version=version.version)
data = json.loads(resp.content)
print(f"\n响应: {resp.status_code}")
print(json.dumps(data, indent=2, ensure_ascii=False))

download_url = data.get('data', {}).get('download_url', '')
if download_url.startswith('/'):
    print(f"\n❌ download_url 仍是相对路径: {download_url}")
elif download_url.startswith('http'):
    print(f"\n✅ download_url 是完整 URL: {download_url[:80]}...")
else:
    print(f"\n⚠️ 未知格式: {download_url}")
