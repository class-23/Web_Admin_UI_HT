# apps/auth_app/urls_users.py
from django.urls import path
from apps.auth_app import views

urlpatterns = [
    path('users/', views.user_list_view, name='user_list'),
    path('users/<int:user_id>/', views.user_detail_view, name='user_detail'),
    path('users/<int:user_id>/role/', views.user_role_update_view, name='user_role_update'),
    # 璁惧 CRUD锛堥檺瀹氬綊灞炰簬鎸囧畾鐢ㄦ埛锛?    path('users/<int:user_id>/devices/', views.user_device_create_view, name='user_device_create'),
    path('users/<int:user_id>/devices/<int:device_id>/', views.user_device_update_view, name='user_device_update'),
    path('users/<int:user_id>/devices/<int:device_id>/delete/', views.user_device_delete_view, name='user_device_delete'),
    path('users/<int:user_id>/devices/<int:device_id>/phone/', views.user_device_phone_update_view, name='user_device_phone_update'),
    path('users/<int:user_id>/devices/<int:device_id>/phone/retry/', views.user_device_phone_retry_view, name='user_device_phone_retry'),
]
