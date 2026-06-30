from django.urls import path
from apps.device_app import views

urlpatterns = [
    path('device-versions/', views.version_list_view, name='version_list'),
    path('device-versions/<int:version_id>/', views.version_update_view, name='version_update'),
    path('device-versions/<int:version_id>/delete/', views.version_delete_view, name='version_delete'),
    path('device-versions/create/', views.version_create_view, name='version_create'),
    path('device-versions/<int:version_id>/toggle-publish/', views.version_toggle_publish_view, name='version_toggle_publish'),
    path('device-versions/latest-published/', views.latest_published_version_view, name='latest_published_version'),
]
