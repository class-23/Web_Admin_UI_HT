from django.shortcuts import render


def index(request):
    """提供前端单页面入口"""
    return render(request, 'index.html')
