from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve as static_serve

from . import views

# 始终挂载 local storage 中转路由，view 内部自检 STORAGE_BACKEND
# 这样 STORAGE_BACKEND=oss 模式下走 storage.oss.OSS / 走 OSS
# dev/test 模式（无论 .env 怎么配）都能用 local 中转覆盖。
from apps.expert_app.local_storage import local_storage_object_view

urlpatterns = [
    path('', views.index, name='index'),
    path('healthz', views.healthz, name='healthz'),  # 鍋ュ悍妫€鏌ワ紙瀹瑰櫒鎺㈡祴鐢級
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.auth_app.urls_users')),
    path('api/', include('apps.device_app.urls')),
    path('api/experts/', include('apps.expert_app.urls')),
    path('api/dashboard/', include('apps.dashboard_app.urls')),
    path(
        'api/internal/local-storage/<path:object_key>',
        local_storage_object_view,
        name='local-storage-object',
    ),
]

# 鎻愪緵鍓嶇闈欐€佹枃浠讹紙css / js / assets / lib锛?# 浣跨敤 django.views.static.serve 鑰岄潪 django.conf.urls.static.static锛?# 鏄洜涓哄悗鑰呭湪 DEBUG=False 鏃朵笉浼氭敞鍐屼换浣?URL锛屼細瀵艰嚧 CSS/JS/鍥剧墖鍏ㄩ儴 404銆?# 鍦?Docker 閮ㄧ讲涓紝Nginx 宸茬粡澶勭悊浜嗛潤鎬佽祫婧愪唬鐞嗭紱杩欓噷淇濈暀浣滀负寮€鍙?鍏滃簳锛?# 鐪熷疄鐢熶骇鐜浠嶅缓璁€氳繃 Nginx 鐩存帴鏈嶅姟闈欐€佹枃浠躲€?frontend_dir = settings.BASE_DIR.parent / 'frontend'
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

# DEBUG 妯″紡棰濆鎻愪緵 Django admin 闈欐€佽祫婧?if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
