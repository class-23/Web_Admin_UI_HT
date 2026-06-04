from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
]

# 开发环境提供前端静态文件
if settings.DEBUG:
    frontend_dir = settings.BASE_DIR.parent / 'frontend'
    urlpatterns += static('/css/', document_root=str(frontend_dir / 'css'))
    urlpatterns += static('/js/', document_root=str(frontend_dir / 'js'))
    urlpatterns += static('/assets/', document_root=str(frontend_dir / 'assets'))
    urlpatterns += static('/lib/', document_root=str(frontend_dir / 'lib'))
