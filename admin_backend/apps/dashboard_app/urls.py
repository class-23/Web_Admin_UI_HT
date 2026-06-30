from django.urls import path
from apps.dashboard_app import views

urlpatterns = [
    path('overview/', views.overview_view, name='dashboard_overview'),
    path('device-status/', views.device_status_view, name='dashboard_device_status'),
    path('device-model/', views.device_model_view, name='dashboard_device_model'),
    path('device-trends/', views.device_trends_view, name='dashboard_device_trends'),
    path('user-stats/', views.user_stats_view, name='dashboard_user_stats'),
]
