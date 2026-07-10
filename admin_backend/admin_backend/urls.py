from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve as static_serve

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('healthz', views.healthz, name='healthz'),  # 健康检查（容器探针用）
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
    # 云端 API（供用户端 keli.quantclaw.vip 调用）
    path('api/v1/cloud/', include('apps.auth_app.urls_cloud')),
]

# Provide frontend static files (css / js / assets / lib).
# Uses django.views.static.serve directly (not django.conf.urls.static.static),
# because the latter is not registered in DEBUG=False mode and would 404 on every static asset.
# In Docker deployment, Nginx already serves static files; keep this as a dev fallback.
# Production should still be served by Nginx.
frontend_dir = settings.BASE_DIR.parent / 'frontend'
static_kwargs = {'show_indexes': False}
urlpatterns += [
    re_path(r'^css/(?P<path>.*)$', static_serve, {
        'document_root': str(frontend_dir / 'css'),
        **static_kwargs,
    }),
    re_path(r'^js/(?P<path>.*)$', static_serve, {
        'document_root': str(frontend_dir / 'js'),
        **static_kwargs,
    }),
    re_path(r'^assets/(?P<path>.*)$', static_serve, {
        'document_root': str(frontend_dir / 'assets'),
        **static_kwargs,
    }),
    re_path(r'^lib/(?P<path>.*)$', static_serve, {
        'document_root': str(frontend_dir / 'lib'),
        **static_kwargs,
    }),
]

# DEBUG mode additionally serves Django admin static assets.
if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
