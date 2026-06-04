# apps/auth_app/urls_users.py
from django.urls import path
from apps.auth_app import views

urlpatterns = [
    path('users/', views.user_list_view, name='user_list'),
    path('users/<int:user_id>/', views.user_detail_view, name='user_detail'),
    path('users/<int:user_id>/role/', views.user_role_update_view, name='user_role_update'),
]
