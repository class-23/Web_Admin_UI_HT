/**
 * 认证管理模块
 * 处理登录/登出/会话管理
 */
window.Auth = (function () {
    'use strict';

    // 角色标签文字映射
    var ROLE_LABELS = {
        'role_usr_8f7d': '普通用户',
        'role_adm_3k9p': '管理员',
        'role_super_admin': '超级管理员'
    };

    // 角色标签 CSS 类映射
    var ROLE_CLASSES = {
        'role_usr_8f7d': 'role-user',
        'role_adm_3k9p': 'role-admin',
        'role_super_admin': 'role-super-admin'
    };

    // 设备状态文字映射（仅作为备用，优先使用后端返回的 status_label）
    var DEVICE_STATUS_LABELS = {
        'online': '在线',
        'offline': '离线',
        'unknown': '未知',
        'unknown': '未知'
    };

    /**
     * 获取角色标签文字
     * @param {string} role - 角色代码
     * @returns {string}
     */
    function getRoleLabel(role) {
        return ROLE_LABELS[role] || role || '未知';
    }

    /**
     * 获取角色 CSS 类名
     * @param {string} role - 角色代码
     * @returns {string}
     */
    function getRoleClass(role) {
        return ROLE_CLASSES[role] || 'role-user';
    }

    /**
     * 获取设备状态 CSS 类名
     * @param {string} status - 状态代码
     * @returns {string}
     */
    function getDeviceStatusClass(status) {
        var map = {
            'online': 'status-online',
            'offline': 'status-offline',
            'registered': 'status-registered',
            'unknown': 'status-unknown'
        };
        return map[status] || 'status-unknown';
    }

    /**
     * 处理登录
     * @param {string} username
     * @param {string} password
     * @returns {Promise}
     */
    function handleLogin(username, password) {
        // 先获取 CSRF Cookie
        return fetch('/api/auth/login/', {
            method: 'GET',
            credentials: 'same-origin'
        }).then(function () {
            // 再提交登录
            return window.Api.login(username, password);
        }).then(function (data) {
            // 登录成功，获取管理员信息
            return window.Api.getMe();
        }).then(function (userData) {
            // 存储管理员信息
            var adminUser = {
                id: userData.id,
                username: userData.username,
                role: userData.role,
                role_label: getRoleLabel(userData.role),
                can_manage_admins: userData.can_manage_admins || false,
                avatar_url: userData.avatar_url || null
            };
            localStorage.setItem('adminUser', JSON.stringify(adminUser));
            if (!window.AppState) window.AppState = {};
            window.AppState.adminUser = adminUser;

            // 切换到管理界面
            var loginPage = document.getElementById('login-page');
            var adminLayout = document.getElementById('admin-layout');
            if (loginPage) loginPage.style.display = 'none';
            if (adminLayout) adminLayout.style.display = '';

            // 初始化导航
            if (window.Router) {
                window.Router.init();
            }
            // 仪表盘数据由 Router 导航至面板时按需加载，不在登录时预初始化

            return adminUser;
        });
    }

    /**
     * 处理登出
     * @returns {Promise}
     */
    function handleLogout() {
        return window.Api.logout().then(function () {
            // 清除所有状态
            localStorage.removeItem('adminUser');
            if (window.AppState) {
                window.AppState.adminUser = null;
            }
            // 切换到登录页
            var loginPage = document.getElementById('login-page');
            var adminLayout = document.getElementById('admin-layout');
            if (loginPage) loginPage.style.display = '';
            if (adminLayout) adminLayout.style.display = 'none';
            // 重置登录表单
            var loginForm = document.getElementById('login-form');
            if (loginForm) loginForm.reset();
            var loginError = document.getElementById('login-error');
            if (loginError) loginError.textContent = '';
            var loginBtn = document.getElementById('login-btn');
            if (loginBtn) loginBtn.disabled = false;
        }).catch(function () {
            // 即使请求失败也清除状态
            localStorage.removeItem('adminUser');
            if (window.AppState) {
                window.AppState.adminUser = null;
            }
            var loginPage = document.getElementById('login-page');
            var adminLayout = document.getElementById('admin-layout');
            if (loginPage) loginPage.style.display = '';
            if (adminLayout) adminLayout.style.display = 'none';
        });
    }

    /**
     * 检查登录态 - 页面初始化时调用
     * @returns {Promise<boolean>}
     */
    function checkAuth() {
        var storedUser = localStorage.getItem('adminUser');
        if (!storedUser) {
            return Promise.resolve(false);
        }

        try {
            var parsed = JSON.parse(storedUser);
            if (!window.AppState) window.AppState = {};
            window.AppState.adminUser = parsed;

            // 验证登录态
            return window.Api.getMe().then(function (userData) {
                var adminUser = {
                    id: userData.id,
                    username: userData.username,
                    role: userData.role,
                    role_label: getRoleLabel(userData.role),
                    can_manage_admins: userData.can_manage_admins || false,
                    avatar_url: userData.avatar_url || null
                };
                localStorage.setItem('adminUser', JSON.stringify(adminUser));
                window.AppState.adminUser = adminUser;
                return true;
            }).catch(function () {
                // 验证失败，清除状态
                localStorage.removeItem('adminUser');
                window.AppState.adminUser = null;
                return false;
            });
        } catch (e) {
            localStorage.removeItem('adminUser');
            return Promise.resolve(false);
        }
    }

    return {
        handleLogin: handleLogin,
        handleLogout: handleLogout,
        checkAuth: checkAuth,
        getRoleLabel: getRoleLabel,
        getRoleClass: getRoleClass,
        getDeviceStatusClass: getDeviceStatusClass,
        DEVICE_STATUS_LABELS: DEVICE_STATUS_LABELS,
        ROLE_LABELS: ROLE_LABELS
    };
})();
