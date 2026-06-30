# apps/auth_app/urls.py
from django.urls import path
from apps.auth_app import views

urlpatterns = [
    path('login/', views.login_view, name='auth_login'),
    path('logout/', views.logout_view, name='auth_logout'),
    path('me/', views.me_view, name='auth_me'),
]
