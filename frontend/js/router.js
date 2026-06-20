/**
 * 导航路由模块
 * 处理页面切换、导航状态管理
 */
window.Router = (function () {
    'use strict';

    // 页面名称与标题映射
    var PAGE_TITLES = {
        'users': '用户管理',
        'devices': '设备版本管理',
        'dashboard': '用户仪表盘',
        'experts': '专家系统'
    };

    var currentPage = null;

    /**
     * 导航切换函数
     * @param {string} pageName - 页面名称（users/devices/dashboard）
     */
    function navigateTo(pageName) {
        if (pageName === currentPage) return;

        var oldPage = currentPage;
        currentPage = pageName;

        // 更新导航项 active 状态
        var navItems = document.querySelectorAll('.nav-item');
        navItems.forEach(function (item) {
            item.classList.remove('active');
            if (item.getAttribute('data-page') === pageName) {
                item.classList.add('active');
            }
        });

        // 切换内容面板
        var currentPanel = oldPage ? document.getElementById('page-' + oldPage) : null;
        var targetPanel = document.getElementById('page-' + pageName);

        if (!targetPanel) return;

        if (currentPanel) {
            // 淡出当前面板
            currentPanel.style.opacity = '0';
            currentPanel.style.transform = 'translateY(8px)';
            currentPanel.style.transition = 'opacity 150ms ease, transform 150ms ease';

            setTimeout(function () {
                currentPanel.style.display = 'none';

                // 显示目标面板
                targetPanel.style.display = '';
                targetPanel.style.opacity = '0';
                targetPanel.style.transform = 'translateY(8px)';
                targetPanel.style.transition = 'opacity 200ms ease, transform 200ms ease';

                requestAnimationFrame(function () {
                    targetPanel.style.opacity = '1';
                    targetPanel.style.transform = 'translateY(0)';
                });
            }, 150);
        } else {
            // 没有当前面板，直接显示
            targetPanel.style.display = '';
            targetPanel.style.opacity = '0';
            targetPanel.style.transform = 'translateY(8px)';
            targetPanel.style.transition = 'opacity 200ms ease, transform 200ms ease';

            requestAnimationFrame(function () {
                targetPanel.style.opacity = '1';
                targetPanel.style.transform = 'translateY(0)';
            });
        }

        // 更新顶部标题
        var pageTitle = document.getElementById('page-title');
        if (pageTitle) {
            pageTitle.textContent = PAGE_TITLES[pageName] || pageName;
        }

        // 自动加载对应页面数据
        if (pageName === 'users' && window.UserManagement) {
            window.UserManagement.init();
        } else if (pageName === 'devices' && window.DeviceVersion) {
            window.DeviceVersion.init();
        } else if (pageName === 'dashboard' && window.Dashboard) {
            window.Dashboard.init();
        } else if (pageName === 'experts' && window.ExpertManagement) {
            window.ExpertManagement.init();
        }
    }

    /**
     * 初始化导航
     */
    function init() {
        // 绑定导航项点击事件
        var navItems = document.querySelectorAll('.nav-item');
        navItems.forEach(function (item) {
            item.addEventListener('click', function (e) {
                var page = item.getAttribute('data-page');
                if (page) {
                    navigateTo(page);
                }
            });
        });

        // 默认切换到仪表盘
        navigateTo('dashboard');
    }

    return {
        navigateTo: navigateTo,
        init: init,
        PAGE_TITLES: PAGE_TITLES
    };
})();
