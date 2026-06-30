from django.http import HttpResponse, JsonResponse
from django.shortcuts import render


def index(request):
    """提供前端单页面入口"""
    return render(request, 'index.html')


def healthz(request):
    """健康检查端点（容器 healthcheck 使用）"""
    return HttpResponse("ok\n", content_type="text/plain")
