# Generated for expert_app initial schema (hand-authored to match models.py)

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        # ---------- expert_categories ----------
        migrations.CreateModel(
            name='ExpertCategory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(help_text='分类展示名', max_length=64)),
                ('slug', models.CharField(help_text='稳定标识，供客户端引用', max_length=64, unique=True)),
                ('sort_order', models.IntegerField(default=0, help_text='排序权重，数值越小越靠前')),
                ('is_active', models.BooleanField(default=True, help_text='是否启用；停用后不对客户端展示')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': '专家分类',
                'verbose_name_plural': '专家分类',
                'db_table': 'expert_categories',
                'ordering': ['sort_order', 'id'],
            },
        ),

        # ---------- experts ----------
        migrations.CreateModel(
            name='Expert',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('slug', models.CharField(help_text='稳定标识，供客户端引用', max_length=100, unique=True)),
                ('name', models.CharField(help_text='名称', max_length=100)),
                ('kind', models.CharField(choices=[('expert', '专家'), ('team', '专家团')], default='expert', help_text='主体类型：expert 单专家 / team 专家团', max_length=16)),
                ('summary', models.CharField(blank=True, default='', help_text='一句话摘要', max_length=255)),
                ('description', models.TextField(blank=True, default='', help_text='详细说明（Markdown 文本）')),
                ('icon_url', models.CharField(blank=True, default='', help_text='图标资源 URL（OSS Object Key 或完整 URL）', max_length=500)),
                ('cover_url', models.CharField(blank=True, default='', help_text='封面资源 URL', max_length=500)),
                ('default_launch_target', models.CharField(blank=True, default='chat', help_text='默认启动目标，如 chat / group', max_length=32)),
                ('status', models.CharField(choices=[('draft', '草稿'), ('published', '已发布'), ('archived', '已归档')], default='draft', help_text='主状态：draft / published / archived', max_length=16)),
                ('is_featured', models.BooleanField(default=False, help_text='是否精选（客户端可置顶展示）')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('category', models.ForeignKey(help_text='所属分类', on_delete=django.db.models.deletion.PROTECT, related_name='experts', to='expert_app.expertcategory')),
            ],
            options={
                'verbose_name': '专家',
                'verbose_name_plural': '专家',
                'db_table': 'experts',
                'ordering': ['-is_featured', '-updated_at'],
            },
        ),
        migrations.AddIndex(
            model_name='expert',
            index=models.Index(fields=['kind', 'status'], name='experts_kind_statu_idx'),
        ),
        migrations.AddIndex(
            model_name='expert',
            index=models.Index(fields=['status', '-updated_at'], name='experts_status_updat_idx'),
        ),

        # ---------- expert_versions ----------
        migrations.CreateModel(
            name='ExpertVersion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('version', models.CharField(help_text='版本号（语义化版本或自定义）', max_length=32)),
                ('artifact_url', models.CharField(help_text='ZIP 包地址（OSS Object Key 或完整 URL）', max_length=500)),
                ('artifact_sha256', models.CharField(help_text='ZIP 包 SHA256', max_length=128)),
                ('artifact_size', models.BigIntegerField(default=0, help_text='ZIP 包字节数')),
                ('manifest_json', models.JSONField(blank=True, default=dict, help_text='manifest 快照（Phase 3 上传时填充）')),
                ('release_notes', models.TextField(blank=True, default='', help_text='版本说明')),
                ('is_active', models.BooleanField(default=True, help_text='是否有效（软下线开关）')),
                ('is_published', models.BooleanField(default=False, help_text='是否已发布')),
                ('published_at', models.DateTimeField(blank=True, null=True, help_text='发布时间')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('expert', models.ForeignKey(help_text='所属专家', on_delete=django.db.models.deletion.CASCADE, related_name='versions', to='expert_app.expert')),
            ],
            options={
                'verbose_name': '专家版本',
                'verbose_name_plural': '专家版本',
                'db_table': 'expert_versions',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddConstraint(
            model_name='expertversion',
            constraint=models.UniqueConstraint(fields=('expert', 'version'), name='uniq_expert_version'),
        ),
        migrations.AddIndex(
            model_name='expertversion',
            index=models.Index(fields=['expert', 'is_published'], name='expert_version_expert_pub_idx'),
        ),
        migrations.AddIndex(
            model_name='expertversion',
            index=models.Index(fields=['is_published', '-published_at'], name='expert_version_pub_dt_idx'),
        ),

        # ---------- expert_team_members ----------
        migrations.CreateModel(
            name='ExpertTeamMember',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role_name', models.CharField(blank=True, default='', help_text='团内角色名', max_length=100)),
                ('sort_order', models.IntegerField(default=0, help_text='展示顺序')),
                ('is_captain', models.BooleanField(default=False, help_text='是否团长')),
                ('team_expert', models.ForeignKey(help_text='专家团条目', on_delete=django.db.models.deletion.CASCADE, related_name='team_memberships', to='expert_app.expert')),
                ('member_expert', models.ForeignKey(help_text='成员专家条目（kind=expert）', on_delete=django.db.models.deletion.PROTECT, related_name='member_of', to='expert_app.expert')),
            ],
            options={
                'verbose_name': '专家团成员',
                'verbose_name_plural': '专家团成员',
                'db_table': 'expert_team_members',
                'ordering': ['sort_order', 'id'],
            },
        ),
        migrations.AddConstraint(
            model_name='expertteammember',
            constraint=models.UniqueConstraint(fields=('team_expert', 'member_expert'), name='uniq_team_member'),
        ),

        # ---------- expert_publish_logs ----------
        migrations.CreateModel(
            name='ExpertPublishLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('create', '创建'), ('update', '更新'), ('publish', '发布'), ('unpublish', '取消发布'), ('archive', '归档')], help_text='动作类型', max_length=32)),
                ('operator_username', models.CharField(help_text='操作管理员用户名', max_length=150)),
                ('detail', models.JSONField(blank=True, default=dict, help_text='操作详情')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('expert', models.ForeignKey(help_text='专家主体', on_delete=django.db.models.deletion.CASCADE, related_name='publish_logs', to='expert_app.expert')),
                ('version', models.ForeignKey(blank=True, help_text='相关版本（归档时可为 null）', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='publish_logs', to='expert_app.expertversion')),
            ],
            options={
                'verbose_name': '专家发布审计',
                'verbose_name_plural': '专家发布审计',
                'db_table': 'expert_publish_logs',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='expertpublishlog',
            index=models.Index(fields=['expert', '-created_at'], name='expert_publog_exp_dt_idx'),
        ),

        # ---------- expert_download_logs ----------
        migrations.CreateModel(
            name='ExpertDownloadLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('client_id', models.CharField(blank=True, default='', help_text='客户端标识', max_length=128)),
                ('download_ip', models.GenericIPAddressField(blank=True, help_text='来源 IP', null=True)),
                ('result', models.CharField(choices=[('granted', '签发成功'), ('rejected', '拒绝'), ('expired', '过期')], help_text='签发结果', max_length=32)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('expert', models.ForeignKey(help_text='专家主体', on_delete=django.db.models.deletion.CASCADE, related_name='download_logs', to='expert_app.expert')),
                ('version', models.ForeignKey(help_text='版本', on_delete=django.db.models.deletion.CASCADE, related_name='download_logs', to='expert_app.expertversion')),
            ],
            options={
                'verbose_name': '专家下载审计',
                'verbose_name_plural': '专家下载审计',
                'db_table': 'expert_download_logs',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='expertdownloadlog',
            index=models.Index(fields=['expert', '-created_at'], name='expert_dl_log_exp_dt_idx'),
        ),
    ]