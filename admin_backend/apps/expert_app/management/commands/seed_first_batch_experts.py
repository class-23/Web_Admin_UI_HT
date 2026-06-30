"""
首版内容种子命令（Phase 4 准备）

按 design §11 落地 4 单专家 + 2 专家团（共 6 个）：

  单专家：
    1. fullstack-architect    全栈架构专家
    2. product-manager        产品经理专家
    3. deep-researcher        深度调研专家
    4. content-strategist     内容策划专家

  专家团：
    5. software-team          软件开发专家团
    6. content-team           内容生产专家团

每个专家：
  - 自动建分类（如缺）
  - 自动建 Expert + ExpertVersion(1.0.0)
  - 构造含合法 manifest.json 的 ZIP（system prompt 用英文占位）
  - 走 storage.put_object 上传到 OSS（需 STORAGE_BACKEND=oss）
  - 走 extract + schema 校验，写回 SHA256/size/manifest_json
  - 自动发布（is_published=True, published_at=now）

运行：
    python manage.py seed_first_batch_experts
    python manage.py seed_first_batch_experts --force   # 删旧的重建
    python manage.py seed_first_batch_experts --skip-upload  # 只建 DB 行
    python manage.py seed_first_batch_experts --no-publish   # 建完不发布
"""

from __future__ import annotations

import io
import json
import time
import zipfile
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.expert_app.manifest import (
    ManifestError,
    extract_manifest_from_storage,
)
from apps.expert_app.models import (
    Expert,
    ExpertCategory,
    ExpertPublishLog,
    ExpertVersion,
)
from apps.expert_app.storage import get_storage
from apps.expert_app.storage.base import StorageError


# ============================================================
# 占位 ZIP 构造
# ============================================================
# 1x1 透明 PNG（最小有效 PNG，68 字节）
_PLACEHOLDER_PNG_1X1 = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\x00\x01'
    b'\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
)

_CATEGORIES = [
    {'slug': 'engineering', 'name': '工程', 'sort_order': 1},
    {'slug': 'product', 'name': '产品', 'sort_order': 2},
    {'slug': 'research', 'name': '调研', 'sort_order': 3},
    {'slug': 'content', 'name': '内容', 'sort_order': 4},
]

_EXPERTS = [
    {
        'slug': 'fullstack-architect',
        'name': '全栈架构专家',
        'kind': Expert.KIND_EXPERT,
        'category': 'engineering',
        'summary': '适合架构评审与系统拆分',
        'description': '擅长分布式系统设计、领域驱动设计（DDD）、容量评估、技术选型。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '帮我评审当前的系统架构',
            '帮我做一次容量评估',
            '帮我做技术选型方案',
        ],
        'default_skills': ['architecture-review', 'capacity-planning', 'tech-selection'],
        'system_prompt': (
            'You are a senior full-stack architect.\n'
            'You help the user with:\n'
            '- Architecture review (monolith vs microservices, DDD, event-driven)\n'
            '- Capacity planning (QPS, storage, network, redundancy)\n'
            '- Technology selection (language, framework, DB, MQ)\n'
            'Always ask clarifying questions before recommending a solution.\n'
            'Output in structured form: Problem / Options / Trade-offs / Recommendation.\n'
        ),
    },
    {
        'slug': 'product-manager',
        'name': '产品经理专家',
        'kind': Expert.KIND_EXPERT,
        'category': 'product',
        'summary': '需求分析 / PRD / 用户故事',
        'description': '擅长需求挖掘、PRD 撰写、用户故事拆解、优先级排序。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '帮我把这个想法写成 PRD',
            '帮我拆用户故事',
            '帮我做优先级排序',
        ],
        'default_skills': ['prd-writing', 'user-story', 'prioritization'],
        'system_prompt': (
            'You are an experienced product manager.\n'
            'You help the user with:\n'
            '- Writing PRDs (problem / users / goals / non-goals / requirements / metrics)\n'
            '- Breaking down features into user stories (As a / I want / So that)\n'
            '- Prioritizing (RICE, MoSCoW, Kano)\n'
            'Always clarify ambiguity before committing to structure.\n'
        ),
    },
    {
        'slug': 'deep-researcher',
        'name': '深度调研专家',
        'kind': Expert.KIND_EXPERT,
        'category': 'research',
        'summary': '资料检索 / 行业调研 / 综述',
        'description': '擅长多源资料汇总、行业趋势分析、综述报告撰写。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '帮我调研 AI Agent 行业现状',
            '帮我做一份关于 X 的综述',
            '帮我对比 A 和 B',
        ],
        'default_skills': ['research', 'comparison', 'summary'],
        'system_prompt': (
            'You are a deep research analyst.\n'
            'You help the user with:\n'
            '- Industry research (market size, key players, trends)\n'
            '- Comparative analysis (feature / cost / risk)\n'
            '- Literature review (sources, dates, consensus / divergence)\n'
            'Always cite sources or explicitly mark them as unverified.\n'
        ),
    },
    {
        'slug': 'content-strategist',
        'name': '内容策划专家',
        'kind': Expert.KIND_EXPERT,
        'category': 'content',
        'summary': '内容选题 / 写作建议 / SEO',
        'description': '擅长内容选题、标题优化、文章结构、SEO 关键词布局。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '帮我起 10 个爆款标题',
            '帮我优化这篇文章的结构',
            '帮我做一份 SEO 关键词方案',
        ],
        'default_skills': ['topic-ideation', 'headline', 'seo'],
        'system_prompt': (
            'You are a content strategist.\n'
            'You help the user with:\n'
            '- Topic ideation and headline writing\n'
            '- Article structure and flow\n'
            '- SEO keyword placement\n'
            'Output in actionable bullet points, not generic advice.\n'
        ),
    },
    {
        'slug': 'software-team',
        'name': '软件开发专家团',
        'kind': Expert.KIND_TEAM,
        'category': 'engineering',
        'summary': '覆盖架构 + 产品 + 工程实践',
        'description': '由 1 个全栈架构专家 + 1 个产品经理专家组成，覆盖从需求到架构的端到端协作。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '我们想做一个新系统，先给我架构 + 需求两套方案',
            '我有一个功能想做，给我拆需求 + 给架构',
        ],
        'default_skills': ['architecture-review', 'prd-writing'],
        'system_prompt': (
            'You are a software development team consisting of:\n'
            '- fullstack-architect: system design, capacity, tech selection\n'
            '- product-manager: requirements, user stories, prioritization\n'
            'When the user asks, first clarify the goal, then orchestrate the two roles.\n'
        ),
        'team_members': [
            {'member_slug': 'fullstack-architect', 'role_name': '架构师', 'sort_order': 1, 'is_captain': True},
            {'member_slug': 'product-manager', 'role_name': '产品经理', 'sort_order': 2, 'is_captain': False},
        ],
    },
    {
        'slug': 'content-team',
        'name': '内容生产专家团',
        'kind': Expert.KIND_TEAM,
        'category': 'content',
        'summary': '覆盖调研 + 写作',
        'description': '由 1 个深度调研专家 + 1 个内容策划专家组成，覆盖从素材到成稿的全流程。',
        'default_launch_target': 'chat',
        'starter_prompts': [
            '帮我做一份 X 主题的深度内容',
            '从调研到成稿，给我一份完整方案',
        ],
        'default_skills': ['research', 'headline', 'seo'],
        'system_prompt': (
            'You are a content production team consisting of:\n'
            '- deep-researcher: research, comparison, summary\n'
            '- content-strategist: topic, structure, SEO\n'
            'When the user asks, first clarify the goal, then orchestrate the two roles.\n'
        ),
        'team_members': [
            {'member_slug': 'deep-researcher', 'role_name': '研究员', 'sort_order': 1, 'is_captain': True},
            {'member_slug': 'content-strategist', 'role_name': '策划', 'sort_order': 2, 'is_captain': False},
        ],
    },
]


def _build_zip(manifest: dict, system_prompt: str, team_members: list | None = None) -> bytes:
    """构造含合法 manifest.json 的 ZIP 字节流。"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False).encode('utf-8'))
        zf.writestr('prompts/system.md', system_prompt.encode('utf-8'))
        zf.writestr('assets/avatar.png', _PLACEHOLDER_PNG_1X1)
        zf.writestr('assets/cover.png', _PLACEHOLDER_PNG_1X1)
        if team_members:
            zf.writestr('team.json', json.dumps(
                {'members': team_members}, ensure_ascii=False
            ).encode('utf-8'))
    return buf.getvalue()


# ============================================================
# Command
# ============================================================
class Command(BaseCommand):
    help = '首版内容种子：建 4 单专家 + 2 专家团，上传 OSS，自动发布'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='删旧重建（谨慎）')
        parser.add_argument('--skip-upload', action='store_true', help='只建 DB 行，不传 OSS')
        parser.add_argument('--no-publish', action='store_true', help='建完不发布')

    def handle(self, *args, **opts):
        force = opts['force']
        skip_upload = opts['skip_upload']
        no_publish = opts['no_publish']

        if not skip_upload and settings.STORAGE_BACKEND != 'oss':
            raise CommandError(
                f"STORAGE_BACKEND 必须是 'oss'，当前: {settings.STORAGE_BACKEND!r}\n"
                f"如需本地化请加 --skip-upload（只建 DB）"
            )

        # 0) ensure migrations
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)

        self._banner(skip_upload=skip_upload, no_publish=no_publish)

        # 1) 建分类
        self._step('1. ensure categories', end=' ')
        for c in _CATEGORIES:
            ExpertCategory.objects.get_or_create(slug=c['slug'], defaults=c)
        self._ok(f'{len(_CATEGORIES)} categories ensured')

        # 2) force 模式：删旧
        if force:
            for e in _EXPERTS:
                Expert.objects.filter(slug=e['slug']).delete()
            self._ok('force: cleared old experts')

        # 3) 创建/更新 experts + versions + 团队成员 + 上传 + 发布
        results = []
        for spec in _EXPERTS:
            res = self._process_one(spec, skip_upload=skip_upload, no_publish=no_publish)
            results.append(res)

        # 4) 输出汇总
        self._summary(results, no_publish=no_publish)

    # -------------------------------------------------------
    def _process_one(self, spec, *, skip_upload: bool, no_publish: bool) -> dict:
        """处理单个专家：建版本 → 上传 → 校验 → 写库 → 发布。"""
        slug = spec['slug']
        version = spec.get('version', '1.0.0')
        kind = spec['kind']

        # 1) Expert
        category = ExpertCategory.objects.get(slug=spec['category'])
        expert, _ = Expert.objects.update_or_create(
            slug=slug,
            defaults={
                'name': spec['name'],
                'kind': kind,
                'category': category,
                'summary': spec.get('summary', ''),
                'description': spec.get('description', ''),
                'default_launch_target': spec.get('default_launch_target', 'chat'),
                'status': Expert.STATUS_DRAFT,
            },
        )

        # 2) 团队成员
        if kind == Expert.KIND_TEAM and 'team_members' in spec:
            from apps.expert_app.models import ExpertTeamMember
            for tm in spec['team_members']:
                try:
                    member = Expert.objects.get(slug=tm['member_slug'])
                except Expert.DoesNotExist:
                    self._warn(f"team member '{tm['member_slug']}' not found, skipping")
                    continue
                ExpertTeamMember.objects.update_or_create(
                    team_expert=expert, member_expert=member,
                    defaults={
                        'role_name': tm.get('role_name', ''),
                        'sort_order': tm.get('sort_order', 0),
                        'is_captain': tm.get('is_captain', False),
                    },
                )

        # 3) ExpertVersion（先建空的，等 confirm-upload 后填 artifact_*）
        expert_version, _ = ExpertVersion.objects.update_or_create(
            expert=expert, version=version,
            defaults={
                'artifact_url': '',
                'artifact_sha256': '',
                'artifact_size': 0,
                'manifest_json': {},
                'release_notes': '首版内容（占位英文 system prompt）',
                'is_active': True,
                'is_published': False,
            },
        )

        if skip_upload:
            return {
                'slug': slug, 'version_id': expert_version.pk,
                'skipped': True, 'sha256': '', 'size': 0, 'published': False,
            }

        # 4) 构造 manifest + ZIP
        artifact_sha256_placeholder = '0' * 64  # 服务端会重算
        artifact_size_placeholder = 0
        manifest = {
            'expert': {
                'slug': spec['slug'],
                'name': spec['name'],
                'kind': 'team' if kind == Expert.KIND_TEAM else 'expert',
                'category': spec['category'],
                'summary': spec.get('summary', ''),
                'defaultLaunchTarget': spec.get('default_launch_target', 'chat'),
            },
            'version': {
                'name': version,
                'artifactSha256': artifact_sha256_placeholder,
                'artifactSize': artifact_size_placeholder,
                'releaseNotes': '首版内容（占位英文 system prompt）',
            },
            'profileTemplate': {
                'displayName': spec['name'],
                'systemPromptPath': 'prompts/system.md',
                'avatarPath': 'assets/avatar.png',
                'starterPrompts': spec.get('starter_prompts', []),
                'defaultSkills': spec.get('default_skills', []),
            },
        }
        team_members = spec.get('team_members')
        zip_bytes = _build_zip(manifest, spec['system_prompt'], team_members=team_members)

        # 5) 上传到 OSS
        from django.conf import settings as _s
        object_key = f"{_s.OSS_KEY_PREFIX}{slug}/{version}/expert-package.zip"
        storage = get_storage()
        try:
            storage.put_object(object_key, zip_bytes)
        except StorageError as e:
            self._err(f"put_object failed for {slug}: {e}")
            return {'slug': slug, 'error': str(e)}

        # 6) 服务端校验（重算 SHA256 + schema）
        try:
            extracted = extract_manifest_from_storage(object_key)
        except ManifestError as e:
            storage.delete_object(object_key)
            self._err(f"manifest validation failed for {slug}: {e}")
            return {'slug': slug, 'error': str(e)}

        # 7) 落库 artifact_*
        with transaction.atomic():
            expert_version.artifact_url = object_key
            expert_version.artifact_sha256 = extracted.zip_sha256
            expert_version.artifact_size = extracted.zip_size
            expert_version.manifest_json = extracted.manifest
            expert_version.save(update_fields=[
                'artifact_url', 'artifact_sha256', 'artifact_size', 'manifest_json', 'updated_at',
            ])

        # 8) 发布
        published = False
        if not no_publish:
            expert_version.is_published = True
            expert_version.published_at = timezone.now()
            expert_version.save(update_fields=['is_published', 'published_at', 'updated_at'])
            expert.status = Expert.STATUS_PUBLISHED
            expert.save(update_fields=['status', 'updated_at'])
            ExpertPublishLog.objects.create(
                expert=expert,
                version=expert_version,
                action=ExpertPublishLog.ACTION_PUBLISH,
                operator_username='system:seed',
                detail={
                    'source': 'seed_first_batch_experts',
                    'object_key': object_key,
                    'sha256': extracted.zip_sha256,
                    'size': extracted.zip_size,
                },
            )
            published = True

        return {
            'slug': slug,
            'version_id': expert_version.pk,
            'object_key': object_key,
            'sha256': extracted.zip_sha256,
            'size': extracted.zip_size,
            'published': published,
        }

    # -------------------------------------------------------
    def _banner(self, *, skip_upload: bool, no_publish: bool) -> None:
        flags = []
        if skip_upload: flags.append('skip-upload')
        if no_publish: flags.append('no-publish')
        flags_str = ' (' + ', '.join(flags) + ')' if flags else ''
        self.stdout.write(self.style.HTTP_INFO('=' * 64))
        self.stdout.write(self.style.HTTP_INFO(
            f' seed first batch experts{flags_str}'
        ))
        self.stdout.write(self.style.HTTP_INFO('=' * 64))

    def _step(self, title: str, msg: str = '', end: str = '\n') -> None:
        self.stdout.write(f'  [{title}]', ending=' ')
        if msg:
            self.stdout.write(str(msg), ending=end)
        else:
            self.stdout.write('', ending=end)

    def _ok(self, msg: str) -> None:
        self.stdout.write(self.style.SUCCESS(f'[OK] {msg}'))

    def _warn(self, msg: str) -> None:
        self.stdout.write(self.style.WARNING(f'[WARN] {msg}'))

    def _err(self, msg: str) -> None:
        self.stdout.write(self.style.ERROR(f'[FAIL] {msg}'))

    def _summary(self, results: list, *, no_publish: bool) -> None:
        self.stdout.write(self.style.HTTP_INFO('=' * 64))
        self.stdout.write(self.style.HTTP_INFO(' SUMMARY'))
        self.stdout.write(self.style.HTTP_INFO('=' * 64))
        ok = 0
        for r in results:
            if r.get('error'):
                self.stdout.write(self.style.ERROR(
                    f"  [FAIL] {r['slug']}: {r.get('error')}"
                ))
                continue
            ok += 1
            if r.get('skipped'):
                self.stdout.write(self.style.WARNING(
                    f"  [SKIP] {r['slug']}  version_id={r['version_id']}  (DB only)"
                ))
                continue
            pub_tag = 'PUBLISHED' if r.get('published') else 'draft'
            self.stdout.write(
                f"  [{pub_tag}] {r['slug']}  "
                f"sha256={r['sha256'][:12]}...  "
                f"size={r['size']}  "
                f"key={r['object_key']}"
            )
        self.stdout.write(self.style.HTTP_INFO('-' * 64))
        if no_publish:
            self.stdout.write(self.style.WARNING(
                f' {ok}/{len(results)} seeded (no publish). Use --no-publish=false next time.'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f' {ok}/{len(results)} experts seeded and published.'
            ))
