/**
 * API 请求封装模块
 * 提供基础的 fetch 封装和所有业务 API 函数
 */
window.Api = (function () {
    'use strict';

    /**
     * 基础 fetch 封装函数
     * @param {string} url - API 路径
     * @param {object} options - fetch 选项
     * @returns {Promise}
     */
    function apiRequest(url, options) {
        options = options || {};
        var headers = options.headers || {};
        headers['Content-Type'] = 'application/json';

        // CSRF Token 处理
        var csrfToken = window.Utils ? window.Utils.getCookie('csrftoken') : null;
        if (csrfToken) {
            headers['X-CSRFToken'] = csrfToken;
        }

        var fetchOptions = {
            method: options.method || 'GET',
            headers: headers,
            credentials: 'same-origin'
        };

        if (options.body) {
            fetchOptions.body = options.body;
        }

        return fetch(url, fetchOptions).then(function (response) {
            if (!response.ok && response.status >= 500) {
                showToast('服务器错误，请稍后重试', 'error');
                return Promise.reject(new Error('服务器错误'));
            }
            return response.json();
        }).then(function (result) {
            // 统一响应拦截
            if (result.code === 0) {
                return result.data;
            } else if (result.code === 401) {
                // 清除登录态，跳转登录页
                // 关键修复：使用 sessionStorage 标志，避免 checkAuth 的 catch 立即回跳管理界面
                localStorage.removeItem('adminUser');
                sessionStorage.setItem('authForceLoggedOut', '1');
                window.AppState && (window.AppState.adminUser = null);
                // 关键修复（race condition 防御）：如果 checkAuth 正在验证中，跳过页面切换，
                // 让 checkAuth 自己的 catch 统一处理，避免与并发成功的 getMe 互相切换导致闪烁
                if (window.__authCheckInProgress) {
                    return Promise.reject(new Error(result.message || '未登录'));
                }
                var loginPage = document.getElementById('login-page');
                var adminLayout = document.getElementById('admin-layout');
                if (loginPage && adminLayout) {
                    // 修复：与 is-ready 联动的平滑切换，避免闪烁/白屏
                    adminLayout.style.display = 'none';
                    adminLayout.classList.remove('is-ready');
                    loginPage.classList.add('is-ready');
                    // 自动聚焦用户名输入框
                    var usernameInput = document.getElementById('login-username');
                    if (usernameInput) {
                        requestAnimationFrame(function () {
                            usernameInput.focus({ preventScroll: true });
                        });
                    }
                }
                if (window.Toast) {
                    window.Toast.show(result.message || '会话已过期，请重新登录', 'warning');
                }
                return Promise.reject(new Error(result.message || '未登录'));
            } else if (result.code === 403) {
                showToast('权限不足', 'error');
                return Promise.reject(new Error(result.message || '权限不足'));
            } else if (result.code === 400) {
                if (result.message) {
                    showToast(result.message, 'warning');
                }
                return Promise.reject(new Error(result.message || '请求参数错误'));
            } else if (result.code === 500) {
                showToast('服务器错误，请稍后重试', 'error');
                return Promise.reject(new Error(result.message || '服务器错误'));
            } else {
                return Promise.reject(new Error(result.message || '未知错误', result));
            }
        }).catch(function (err) {
            // 网络错误
            if (err.message === 'Failed to fetch' || err.name === 'TypeError') {
                showToast('网络连接失败，请检查网络', 'error');
            }
            throw err;
        });
    }

    /**
     * Toast 提示（引用 components 中的 Toast）
     */
    function showToast(message, type) {
        if (window.Toast) {
            window.Toast.show(message, type || 'error');
        }
    }

    // ==================== 认证 API ====================

    /**
     * 登录
     * @param {string} username
     * @param {string} password
     * @returns {Promise}
     */
    function login(username, password) {
        return apiRequest('/api/auth/login/', {
            method: 'POST',
            body: JSON.stringify({
                username: username,
                password: password
            })
        });
    }

    /**
     * 登出
     * @returns {Promise}
     */
    function logout() {
        return apiRequest('/api/auth/logout/', {
            method: 'POST'
        });
    }

    /**
     * 获取当前管理员信息
     * @returns {Promise}
     */
    function getMe() {
        return apiRequest('/api/auth/me/');
    }

    // ==================== 用户管理 API ====================

    /**
     * 获取用户列表
     * @param {object} params - { page, page_size, search, role }
     * @returns {Promise}
     */
    function getUserList(params) {
        params = params || {};
        var query = [];
        if (params.page) query.push('page=' + encodeURIComponent(params.page));
        if (params.page_size) query.push('page_size=' + encodeURIComponent(params.page_size));
        if (params.search) query.push('search=' + encodeURIComponent(params.search));
        if (params.role) query.push('role=' + encodeURIComponent(params.role));
        var queryString = query.length > 0 ? '?' + query.join('&') : '';
        return apiRequest('/api/users/' + queryString);
    }

    /**
     * 获取用户详情
     * @param {number|string} id - 用户 ID
     * @returns {Promise}
     */
    function getUserDetail(id) {
        return apiRequest('/api/users/' + id + '/');
    }

    /**
     * 修改用户角色
     * @param {number|string} id - 用户 ID
     * @param {string} role - 角色代码
     * @returns {Promise}
     */
    function updateUserRole(id, role) {
        return apiRequest('/api/users/' + id + '/role/', {
            method: 'PUT',
            body: JSON.stringify({ role: role })
        });
    }

    // ==================== 设备版本管理 API ====================

    /**
     * 获取版本列表
     * @returns {Promise}
     */
    function getVersionList() {
        return apiRequest('/api/device-versions/');
    }

    /**
     * 创建版本
     * @param {object} data - { version, release_url }
     * @returns {Promise}
     */
    function createVersion(data) {
        return apiRequest('/api/device-versions/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 更新版本
     * @param {number|string} id - 版本 ID
     * @param {object} data - 更新数据
     * @returns {Promise}
     */
    function updateVersion(id, data) {
        return apiRequest('/api/device-versions/' + id + '/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 删除版本
     * @param {number|string} id - 版本 ID
     * @returns {Promise}
     */
    function deleteVersion(id) {
        return apiRequest('/api/device-versions/' + id + '/delete/', {
            method: 'DELETE'
        });
    }

    /**
     * 切换版本发布状态
     * @param {number|string} id - 版本 ID
     * @param {boolean} isPublished - 是否发布
     * @returns {Promise}
     */
    function togglePublish(id, isPublished) {
        return apiRequest('/api/device-versions/' + id + '/toggle-publish/', {
            method: 'PUT',
            body: JSON.stringify({ is_published: isPublished })
        });
    }

    /**
     * 获取最新已发布版本（用户端版本检测用）
     * @returns {Promise}
     */
    function getLatestPublishedVersion() {
        return apiRequest('/api/device-versions/latest-published/');
    }

    // ==================== 仪表盘 API ====================

    /**
     * 获取概览数据
     * @returns {Promise}
     */
    function getOverview() {
        return apiRequest('/api/dashboard/overview/');
    }

    /**
     * 获取设备状态分布
     * @returns {Promise}
     */
    function getDeviceStatus() {
        return apiRequest('/api/dashboard/device-status/');
    }

    /**
     * 获取设备型号分布
     * @param {number} limit - 限制数量
     * @returns {Promise}
     */
    function getDeviceModel(limit) {
        limit = limit || 10;
        return apiRequest('/api/dashboard/device-model/?limit=' + limit);
    }

    /**
     * 获取设备注册趋势
     * @param {string} period - 周期：week/month/year
     * @returns {Promise}
     */
    function getDeviceTrends(period) {
        period = period || 'month';
        return apiRequest('/api/dashboard/device-trends/?period=' + encodeURIComponent(period));
    }

    /**
     * 获取用户统计数据
     * @returns {Promise}
     */
    function getUserStats() {
        return apiRequest('/api/dashboard/user-stats/');
    }

    // ==================== 设备 CRUD API ====================

    /**
     * 为指定用户添加设备
     * @param {number|string} userId - 用户 ID
     * @param {object} data - { device_name, mac, hostname, model, firmware_version, ip, ssid, status, is_quant, ttyd_enabled, ttyd_port, http_port, heartbeat_interval_sec }
     * @returns {Promise}
     */
    function createDevice(userId, data) {
        return apiRequest('/api/users/' + userId + '/devices/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 修改指定用户的设备
     * @param {number|string} userId - 用户 ID
     * @param {number|string} deviceId - 设备 ID
     * @param {object} data - 任意子集字段
     * @returns {Promise}
     */
    function updateDevice(userId, deviceId, data) {
        return apiRequest('/api/users/' + userId + '/devices/' + deviceId + '/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 删除指定用户的设备
     * @param {number|string} userId - 用户 ID
     * @param {number|string} deviceId - 设备 ID
     * @returns {Promise}
     */
    function deleteDevice(userId, deviceId) {
        return apiRequest('/api/users/' + userId + '/devices/' + deviceId + '/delete/', {
            method: 'DELETE'
        });
    }

    return {
        apiRequest: apiRequest,
        // 认证
        login: login,
        logout: logout,
        getMe: getMe,
        // 用户管理
        getUserList: getUserList,
        getUserDetail: getUserDetail,
        updateUserRole: updateUserRole,
        // 设备 CRUD
        createDevice: createDevice,
        updateDevice: updateDevice,
        deleteDevice: deleteDevice,
        // 设备版本
        getVersionList: getVersionList,
        createVersion: createVersion,
        updateVersion: updateVersion,
        deleteVersion: deleteVersion,
        togglePublish: togglePublish,
        getLatestPublishedVersion: getLatestPublishedVersion,
        // 仪表盘
        getOverview: getOverview,
        getDeviceStatus: getDeviceStatus,
        getDeviceModel: getDeviceModel,
        getDeviceTrends: getDeviceTrends,
        getUserStats: getUserStats
    };
})();
