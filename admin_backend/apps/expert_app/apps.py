# apps/expert_app/apps.py
from django.apps import AppConfig


class ExpertConfig(AppConfig):
    """专家系统 App 配置。"""

    name = 'apps.expert_app'
    verbose_name = '专家系统'

    default_auto_field = 'django.db.models.BigAutoField'