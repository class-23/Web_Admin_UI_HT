from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve as static_serve

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('healthz', views.healthz, name='healthz'),  # 健康检查（容器探测用）
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/experts/', include('apps.expert_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
]

# 仅在 STORAGE_BACKEND=local 时挂载本地存储中转（dev/test）
if getattr(settings, 'STORAGE_BACKEND', 'local') == 'local':
    from apps.expert_app.local_storage import local_storage_object_view

    urlpatterns += [
        path(
            'api/internal/local-storage/<path:object_key>',
            local_storage_object_view,
            name='local-storage-object',
        ),
    ]

# 提供前端静态文件（css / js / assets / lib）
# 使用 django.views.static.serve 而非 django.conf.urls.static.static，
# 是因为后者在 DEBUG=False 时不会注册任何 URL，会导致 CSS/JS/图片全部 404。
# 在 Docker 部署中，Nginx 已经处理了静态资源代理；这里保留作为开发/兜底，
# 真实生产环境仍建议通过 Nginx 直接服务静态文件。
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

# DEBUG 模式额外提供 Django admin 静态资源
if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
