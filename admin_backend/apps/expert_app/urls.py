# apps/expert_app/urls.py
from django.urls import path

from apps.expert_app import views

app_name = 'expert_app'

urlpatterns = [
    # ---------- 管理端 ----------
    path('admin/categories/', views.admin_category_list_view, name='admin-category-list'),
    path('admin/categories/create/', views.admin_category_create_view, name='admin-category-create'),
    path('admin/categories/<int:category_id>/', views.admin_category_update_view, name='admin-category-update'),

    path('admin/list/', views.admin_expert_list_view, name='admin-expert-list'),
    path('admin/create/', views.admin_expert_create_view, name='admin-expert-create'),
    path('admin/<int:expert_id>/', views.admin_expert_detail_view, name='admin-expert-detail'),
    path('admin/<int:expert_id>/update/', views.admin_expert_update_view, name='admin-expert-update'),
    path('admin/<int:expert_id>/archive/', views.admin_expert_archive_view, name='admin-expert-archive'),

    path('admin/<int:expert_id>/versions/', views.admin_expert_versions_view, name='admin-expert-versions'),
    path('admin/<int:expert_id>/versions/create/', views.admin_expert_version_create_view, name='admin-expert-version-create'),
    path('admin/versions/<int:version_id>/update/', views.admin_expert_version_update_view, name='admin-expert-version-update'),
    path('admin/versions/<int:version_id>/publish/', views.admin_expert_version_publish_view, name='admin-expert-version-publish'),
    path('admin/versions/<int:version_id>/unpublish/', views.admin_expert_version_unpublish_view, name='admin-expert-version-unpublish'),

    path('admin/<int:expert_id>/publish-logs/', views.admin_expert_publish_logs_view, name='admin-expert-publish-logs'),

    # ---------- 公开端 ----------
    path('catalog/', views.public_catalog_view, name='public-catalog'),
    path('<slug:slug>/detail/', views.public_expert_detail_view, name='public-expert-detail'),
    path('<slug:slug>/latest/', views.public_expert_latest_view, name='public-expert-latest'),
]