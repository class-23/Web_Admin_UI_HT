"""
云端手机号更新 API 路由。

供给用户端服务器（keli.quantclaw.vip）调用的公开接口，
使用独立的 URL 前缀与管理员接口隔离。
"""
from django.urls import path
from apps.auth_app import cloud_views

urlpatterns = [
    path('phone-updates/', cloud_views.cloud_phone_updates_list, name='cloud_phone_updates_list'),
    path('phone-updates/confirm/', cloud_views.cloud_phone_update_confirm, name='cloud_phone_update_confirm'),
    path('phone-updates/<str:update_id>/', cloud_views.cloud_phone_update_detail, name='cloud_phone_update_detail'),
]
