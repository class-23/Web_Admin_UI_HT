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
        }, function (networkErr) {
            // 真正的网络错误（连接失败 / 超时 / CORS）
            showToast('网络连接失败，请检查网络', 'error');
            throw networkErr;
        }).then(function (result) {
            // 统一响应拦截
            if (result.code === 0) {
                return result.data;
            } else if (result.code === 401) {
                // 清除登录态，跳转登录页
                localStorage.removeItem('adminUser');
                window.AppState && (window.AppState.adminUser = null);
                var loginPage = document.getElementById('login-page');
                var adminLayout = document.getElementById('admin-layout');
                if (loginPage && adminLayout) {
                    loginPage.style.display = '';
                    adminLayout.style.display = 'none';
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

    // ==================== 专家系统 API ====================

    /**
     * 分类列表
     */
    function expertListCategories() {
        return apiRequest('/api/experts/admin/categories/');
    }

    /**
     * 分类创建
     */
    function expertCreateCategory(data) {
        return apiRequest('/api/experts/admin/categories/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 分类更新
     */
    function expertUpdateCategory(id, data) {
        return apiRequest('/api/experts/admin/categories/' + id + '/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 专家列表（支持 kind / status 过滤）
     */
    function expertList(params) {
        var qs = '';
        if (params) {
            var parts = [];
            if (params.kind) parts.push('kind=' + encodeURIComponent(params.kind));
            if (params.status) parts.push('status=' + encodeURIComponent(params.status));
            qs = parts.length ? '?' + parts.join('&') : '';
        }
        return apiRequest('/api/experts/admin/list/' + qs);
    }

    /**
     * 专家详情（管理端）
     */
    function expertGet(id) {
        return apiRequest('/api/experts/admin/' + id + '/');
    }

    /**
     * 专家创建（支持嵌套 team_members）
     */
    function expertCreate(data) {
        return apiRequest('/api/experts/admin/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 专家更新
     */
    function expertUpdate(id, data) {
        return apiRequest('/api/experts/admin/' + id + '/update/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 专家归档
     */
    function expertArchive(id) {
        return apiRequest('/api/experts/admin/' + id + '/archive/', {
            method: 'POST'
        });
    }

    /**
     * 专家版本列表
     */
    function expertListVersions(expertId) {
        return apiRequest('/api/experts/admin/' + expertId + '/versions/');
    }

    /**
     * 专家版本创建
     */
    function expertCreateVersion(expertId, data) {
        return apiRequest('/api/experts/admin/' + expertId + '/versions/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 专家版本更新
     */
    function expertUpdateVersion(versionId, data) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/update/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 专家版本发布
     */
    function expertPublishVersion(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/publish/', {
            method: 'PUT'
        });
    }

    /**
     * 专家版本取消发布
     */
    function expertUnpublishVersion(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/unpublish/', {
            method: 'PUT'
        });
    }

    /**
     * 专家发布审计日志
     */
    function expertPublishLogs(expertId) {
        return apiRequest('/api/experts/admin/' + expertId + '/publish-logs/');
    }

    /**
     * 申请上传 URL（Phase 3）
     * @param {number} versionId - 版本 ID
     * @returns {Promise<{upload_url, method, headers, object_key, expires_at}>}
     */
    function expertRequestUploadUrl(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/upload-url/', {
            method: 'POST',
            body: JSON.stringify({})
        });
    }

    /**
     * 确认上传完成（Phase 3，触发服务端 SHA256 重算 + manifest 校验）
     * @param {number} versionId - 版本 ID
     * @param {object} data - { client_sha256, client_size }
     * @returns {Promise<object>} 更新后的版本数据
     */
    function expertConfirmUpload(versionId, data) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/confirm-upload/', {
            method: 'POST',
            body: JSON.stringify(data || {})
        });
    }

    // ============================================================
    // Phase 4：向导一键发布（前端不需要打包 ZIP）
    // ============================================================
    /**
     * 签发图标/封面的 OSS 直传 URL
     * @param {number} expertId
     * @param {string} purpose - 'icon' | 'cover'
     * @param {string} contentType
     * @returns {Promise<{upload_url, method, headers, object_key, expires_at}>}
     */
    function expertAssetUploadUrl(expertId, purpose, contentType) {
        return apiRequest('/api/experts/admin/' + expertId + '/asset-upload-url/', {
            method: 'POST',
            body: JSON.stringify({ purpose: purpose, content_type: contentType || 'image/png' })
        });
    }

    /**
     * 向导一键发布：前端无需打包，后端自动拉资源 + 打包 + 入库
     * @param {number} expertId
     * @param {object} payload
     *   { version, system_prompt, release_notes, icon_asset_key, cover_asset_key,
     *     starter_prompts, default_skills }
     * @returns {Promise<{version, object_key, sha256, size}>}
     */
    function expertWizardPublish(expertId, payload) {
        return apiRequest('/api/experts/admin/' + expertId + '/wizard-publish/', {
            method: 'POST',
            body: JSON.stringify(payload || {})
        });
    }

    /**
     * XHR PUT 上传 ZIP 到签名 URL（带进度回调）
     * @param {string} url - 签名 URL
     * @param {object} headers - 必须携带的请求头（来自 upload-url 响应）
     * @param {Blob} blob - 文件 Blob
     * @param {function} onProgress - 进度回调 (0-100)
     * @returns {Promise<{status, responseText}>}
     */
    function xhrPutWithProgress(url, headers, blob, onProgress) {
        return new Promise(function (resolve, reject) {
            var xhr = new XMLHttpRequest();
            xhr.open('PUT', url, true);
            xhr.withCredentials = false;  // OSS 是跨域直传，不带 cookie
            // Content-Type 必传，oss2 sign_url 把它算进签名里
            if (headers && headers['Content-Type']) {
                xhr.setRequestHeader('Content-Type', headers['Content-Type']);
            }
            if (headers) {
                Object.keys(headers).forEach(function (k) {
                    if (k !== 'Content-Type' && k.toLowerCase() !== 'content-type') {
                        try { xhr.setRequestHeader(k, headers[k]); } catch (e) { /* ignore */ }
                    }
                });
            }
            xhr.upload.onprogress = function (e) {
                if (e.lengthComputable && typeof onProgress === 'function') {
                    onProgress(Math.round((e.loaded / e.total) * 100));
                }
            };
            xhr.onload = function () {
                if (xhr.status >= 200 && xhr.status < 300) {
                    resolve({ status: xhr.status, responseText: xhr.responseText });
                } else {
                    reject(new Error('HTTP ' + xhr.status + ': ' + (xhr.responseText || '').slice(0, 300)));
                }
            };
            xhr.onerror = function () { reject(new Error('网络错误：上传到对象存储失败')); };
            xhr.onabort = function () { reject(new Error('ABORTED')); };
            xhr.send(blob);
        });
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
        // 设备版本
        getVersionList: getVersionList,
        createVersion: createVersion,
        updateVersion: updateVersion,
        deleteVersion: deleteVersion,
        togglePublish: togglePublish,
        getLatestPublishedVersion: getLatestPublishedVersion,
        // 专家系统
        experts: {
            listCategories: expertListCategories,
            createCategory: expertCreateCategory,
            updateCategory: expertUpdateCategory,
            list: expertList,
            get: expertGet,
            create: expertCreate,
            update: expertUpdate,
            archive: expertArchive,
            listVersions: expertListVersions,
            createVersion: expertCreateVersion,
            updateVersion: expertUpdateVersion,
            publishVersion: expertPublishVersion,
            unpublishVersion: expertUnpublishVersion,
            publishLogs: expertPublishLogs,
            requestUploadUrl: expertRequestUploadUrl,
            confirmUpload: expertConfirmUpload,
            // Phase 4: 向导一键发布
            assetUploadUrl: expertAssetUploadUrl,
            wizardPublish: expertWizardPublish
        },
        // 内部工具：XHR 上传（带进度）
        xhrPutWithProgress: xhrPutWithProgress,
        // 仪表盘
        getOverview: getOverview,
        getDeviceStatus: getDeviceStatus,
        getDeviceModel: getDeviceModel,
        getDeviceTrends: getDeviceTrends,
        getUserStats: getUserStats
    };
})();
