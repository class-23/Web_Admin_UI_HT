from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('healthz', views.healthz, name='healthz'),  # 健康检查（容器探测用）
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
]

# 提供前端静态文件（DEBUG=False 时也生效，由 Nginx 反代或 Django 直接服务均可）
# 在 Docker 部署中，Nginx 已经处理了静态资源代理；这里保留作为开发/兜底
frontend_dir = settings.BASE_DIR.parent / 'frontend'
urlpatterns += static('/css/', document_root=str(frontend_dir / 'css'))
urlpatterns += static('/js/', document_root=str(frontend_dir / 'js'))
urlpatterns += static('/assets/', document_root=str(frontend_dir / 'assets'))
urlpatterns += static('/lib/', document_root=str(frontend_dir / 'lib'))

# DEBUG 模式额外提供 Django admin 静态资源
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
