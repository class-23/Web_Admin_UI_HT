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
    path('admin/versions/<int:version_id>/upload-url/', views.admin_expert_version_upload_url_view, name='admin-expert-version-upload-url'),
    path('admin/versions/<int:version_id>/confirm-upload/', views.admin_expert_version_confirm_upload_view, name='admin-expert-version-confirm-upload'),

    # ---------- 向导一键发布（Phase 4） ----------
    path('admin/<int:expert_id>/wizard-publish/', views.admin_expert_wizard_publish_view, name='admin-expert-wizard-publish'),
    path('admin/<int:expert_id>/asset-upload-url/', views.admin_expert_asset_upload_url_view, name='admin-expert-asset-upload-url'),

    path('admin/<int:expert_id>/publish-logs/', views.admin_expert_publish_logs_view, name='admin-expert-publish-logs'),
    path('admin/<int:expert_id>/team-members/', views.admin_expert_team_members_view, name='admin-expert-team-members'),
    path('admin/team-members/<int:member_id>/', views.admin_expert_team_member_delete_view, name='admin-expert-team-member-delete'),

    # ---------- 公开端 ----------
    path('catalog/', views.public_catalog_view, name='public-catalog'),
    path('<slug:slug>/detail/', views.public_expert_detail_view, name='public-expert-detail'),
    path('<slug:slug>/latest/', views.public_expert_latest_view, name='public-expert-latest'),
    path('<slug:slug>/versions/<str:version>/manifest/', views.public_expert_version_manifest_view, name='public-expert-version-manifest'),
    path('<slug:slug>/versions/<str:version>/download/', views.public_expert_version_download_view, name='public-expert-version-download'),
]