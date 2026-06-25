/**
 * API 璇锋眰灏佽妯″潡
 * 鎻愪緵鍩虹鐨?fetch 灏佽鍜屾墍鏈変笟鍔?API 鍑芥暟
 */
window.Api = (function () {
    'use strict';

    /**
     * 鍩虹 fetch 灏佽鍑芥暟
     * @param {string} url - API 璺緞
     * @param {object} options - fetch 閫夐」
     * @returns {Promise}
     */
    function apiRequest(url, options) {
        options = options || {};
        var headers = options.headers || {};
        headers['Content-Type'] = 'application/json';

        // CSRF Token 澶勭悊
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
                showToast('鏈嶅姟鍣ㄩ敊璇紝璇风◢鍚庨噸璇?, 'error');
                return Promise.reject(new Error('鏈嶅姟鍣ㄩ敊璇?));
            }
            return response.json();
        }, function (networkErr) {
            // 鐪熸鐨勭綉缁滈敊璇紙杩炴帴澶辫触 / 瓒呮椂 / CORS锛?            showToast('缃戠粶杩炴帴澶辫触锛岃妫€鏌ョ綉缁?, 'error');
            throw networkErr;
        }).then(function (result) {
            // 缁熶竴鍝嶅簲鎷︽埅
            if (result.code === 0) {
                return result.data;
            } else if (result.code === 401) {
                // 娓呴櫎鐧诲綍鎬侊紝璺宠浆鐧诲綍椤?                localStorage.removeItem('adminUser');
                window.AppState && (window.AppState.adminUser = null);
                var loginPage = document.getElementById('login-page');
                var adminLayout = document.getElementById('admin-layout');
                if (loginPage && adminLayout) {
                    loginPage.style.display = '';
                    adminLayout.style.display = 'none';
                }
                return Promise.reject(new Error(result.message || '鏈櫥褰?));
            } else if (result.code === 403) {
                showToast('鏉冮檺涓嶈冻', 'error');
                return Promise.reject(new Error(result.message || '鏉冮檺涓嶈冻'));
            } else if (result.code === 400) {
                if (result.message) {
                    showToast(result.message, 'warning');
                }
                return Promise.reject(new Error(result.message || '璇锋眰鍙傛暟閿欒'));
            } else if (result.code === 500) {
                showToast('鏈嶅姟鍣ㄩ敊璇紝璇风◢鍚庨噸璇?, 'error');
                return Promise.reject(new Error(result.message || '鏈嶅姟鍣ㄩ敊璇?));
            } else {
                return Promise.reject(new Error(result.message || '鏈煡閿欒', result));
            }
        });
    }

    /**
     * Toast 鎻愮ず锛堝紩鐢?components 涓殑 Toast锛?     */
    function showToast(message, type) {
        if (window.Toast) {
            window.Toast.show(message, type || 'error');
        }
    }

    // ==================== 璁よ瘉 API ====================

    /**
     * 鐧诲綍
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
     * 鐧诲嚭
     * @returns {Promise}
     */
    function logout() {
        return apiRequest('/api/auth/logout/', {
            method: 'POST'
        });
    }

    /**
     * 鑾峰彇褰撳墠绠＄悊鍛樹俊鎭?     * @returns {Promise}
     */
    function getMe() {
        return apiRequest('/api/auth/me/');
    }

    // ==================== 鐢ㄦ埛绠＄悊 API ====================

    /**
     * 鑾峰彇鐢ㄦ埛鍒楄〃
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
     * 鑾峰彇鐢ㄦ埛璇︽儏
     * @param {number|string} id - 鐢ㄦ埛 ID
     * @returns {Promise}
     */
    function getUserDetail(id) {
        return apiRequest('/api/users/' + id + '/');
    }

    /**
     * 淇敼鐢ㄦ埛瑙掕壊
     * @param {number|string} id - 鐢ㄦ埛 ID
     * @param {string} role - 瑙掕壊浠ｇ爜
     * @returns {Promise}
     */
    function updateUserRole(id, role) {
        return apiRequest('/api/users/' + id + '/role/', {
            method: 'PUT',
            body: JSON.stringify({ role: role })
        });
    }

    // ==================== 璁惧 CRUD API ====================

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

    // ==================== 璁惧鐗堟湰绠＄悊 API ====================

    /**
     * 鑾峰彇鐗堟湰鍒楄〃
     * @returns {Promise}
     */
    function getVersionList() {
        return apiRequest('/api/device-versions/');
    }

    /**
     * 鍒涘缓鐗堟湰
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
     * 鏇存柊鐗堟湰
     * @param {number|string} id - 鐗堟湰 ID
     * @param {object} data - 鏇存柊鏁版嵁
     * @returns {Promise}
     */
    function updateVersion(id, data) {
        return apiRequest('/api/device-versions/' + id + '/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 鍒犻櫎鐗堟湰
     * @param {number|string} id - 鐗堟湰 ID
     * @returns {Promise}
     */
    function deleteVersion(id) {
        return apiRequest('/api/device-versions/' + id + '/delete/', {
            method: 'DELETE'
        });
    }

    /**
     * 鍒囨崲鐗堟湰鍙戝竷鐘舵€?     * @param {number|string} id - 鐗堟湰 ID
     * @param {boolean} isPublished - 鏄惁鍙戝竷
     * @returns {Promise}
     */
    function togglePublish(id, isPublished) {
        return apiRequest('/api/device-versions/' + id + '/toggle-publish/', {
            method: 'PUT',
            body: JSON.stringify({ is_published: isPublished })
        });
    }

    /**
     * 鑾峰彇鏈€鏂板凡鍙戝竷鐗堟湰锛堢敤鎴风鐗堟湰妫€娴嬬敤锛?     * @returns {Promise}
     */
    function getLatestPublishedVersion() {
        return apiRequest('/api/device-versions/latest-published/');
    }

    // ==================== 涓撳绯荤粺 API ====================

    /**
     * 鍒嗙被鍒楄〃
     */
    function expertListCategories() {
        return apiRequest('/api/experts/admin/categories/');
    }

    /**
     * 鍒嗙被鍒涘缓
     */
    function expertCreateCategory(data) {
        return apiRequest('/api/experts/admin/categories/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 鍒嗙被鏇存柊
     */
    function expertUpdateCategory(id, data) {
        return apiRequest('/api/experts/admin/categories/' + id + '/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 涓撳鍒楄〃锛堟敮鎸?kind / status 杩囨护锛?     */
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
     * 涓撳璇︽儏锛堢鐞嗙锛?     */
    function expertGet(id) {
        return apiRequest('/api/experts/admin/' + id + '/');
    }

    /**
     * 涓撳鍒涘缓锛堟敮鎸佸祵濂?team_members锛?     */
    function expertCreate(data) {
        return apiRequest('/api/experts/admin/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 涓撳鏇存柊
     */
    function expertUpdate(id, data) {
        return apiRequest('/api/experts/admin/' + id + '/update/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 涓撳褰掓。
     */
    function expertArchive(id) {
        return apiRequest('/api/experts/admin/' + id + '/archive/', {
            method: 'POST'
        });
    }

    /**
     * 涓撳鐗堟湰鍒楄〃
     */
    function expertListVersions(expertId) {
        return apiRequest('/api/experts/admin/' + expertId + '/versions/');
    }

    /**
     * 涓撳鐗堟湰鍒涘缓
     */
    function expertCreateVersion(expertId, data) {
        return apiRequest('/api/experts/admin/' + expertId + '/versions/create/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    /**
     * 涓撳鐗堟湰鏇存柊
     */
    function expertUpdateVersion(versionId, data) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/update/', {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    /**
     * 涓撳鐗堟湰鍙戝竷
     */
    function expertPublishVersion(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/publish/', {
            method: 'PUT'
        });
    }

    /**
     * 涓撳鐗堟湰鍙栨秷鍙戝竷
     */
    function expertUnpublishVersion(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/unpublish/', {
            method: 'PUT'
        });
    }

    /**
     * 涓撳鍙戝竷瀹¤鏃ュ織
     */
    function expertPublishLogs(expertId) {
        return apiRequest('/api/experts/admin/' + expertId + '/publish-logs/');
    }

    /**
     * 鐢宠涓婁紶 URL锛圥hase 3锛?     * @param {number} versionId - 鐗堟湰 ID
     * @returns {Promise<{upload_url, method, headers, object_key, expires_at}>}
     */
    function expertRequestUploadUrl(versionId) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/upload-url/', {
            method: 'POST',
            body: JSON.stringify({})
        });
    }

    /**
     * 纭涓婁紶瀹屾垚锛圥hase 3锛岃Е鍙戞湇鍔＄ SHA256 閲嶇畻 + manifest 鏍￠獙锛?     * @param {number} versionId - 鐗堟湰 ID
     * @param {object} data - { client_sha256, client_size }
     * @returns {Promise<object>} 鏇存柊鍚庣殑鐗堟湰鏁版嵁
     */
    function expertConfirmUpload(versionId, data) {
        return apiRequest('/api/experts/admin/versions/' + versionId + '/confirm-upload/', {
            method: 'POST',
            body: JSON.stringify(data || {})
        });
    }

    // ============================================================
    // Phase 4锛氬悜瀵间竴閿彂甯冿紙鍓嶇涓嶉渶瑕佹墦鍖?ZIP锛?    // ============================================================
    /**
     * 绛惧彂鍥炬爣/灏侀潰鐨?OSS 鐩翠紶 URL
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
     * 鍚戝涓€閿彂甯冿細鍓嶇鏃犻渶鎵撳寘锛屽悗绔嚜鍔ㄦ媺璧勬簮 + 鎵撳寘 + 鍏ュ簱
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
     * XHR PUT 涓婁紶 ZIP 鍒扮鍚?URL锛堝甫杩涘害鍥炶皟锛?     * @param {string} url - 绛惧悕 URL
     * @param {object} headers - 蹇呴』鎼哄甫鐨勮姹傚ご锛堟潵鑷?upload-url 鍝嶅簲锛?     * @param {Blob} blob - 鏂囦欢 Blob
     * @param {function} onProgress - 杩涘害鍥炶皟 (0-100)
     * @returns {Promise<{status, responseText}>}
     */
    function xhrPutWithProgress(url, headers, blob, onProgress) {
        return new Promise(function (resolve, reject) {
            var xhr = new XMLHttpRequest();
            xhr.open('PUT', url, true);
            xhr.withCredentials = false;  // OSS 鏄法鍩熺洿浼狅紝涓嶅甫 cookie
            // Content-Type 蹇呬紶锛宱ss2 sign_url 鎶婂畠绠楄繘绛惧悕閲?            if (headers && headers['Content-Type']) {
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
            xhr.onerror = function () { reject(new Error('缃戠粶閿欒锛氫笂浼犲埌瀵硅薄瀛樺偍澶辫触')); };
            xhr.onabort = function () { reject(new Error('ABORTED')); };
            xhr.send(blob);
        });
    }

    // ==================== 浠〃鐩?API ====================

    /**
     * 鑾峰彇姒傝鏁版嵁
     * @returns {Promise}
     */
    function getOverview() {
        return apiRequest('/api/dashboard/overview/');
    }

    /**
     * 鑾峰彇璁惧鐘舵€佸垎甯?     * @returns {Promise}
     */
    function getDeviceStatus() {
        return apiRequest('/api/dashboard/device-status/');
    }

    /**
     * 鑾峰彇璁惧鍨嬪彿鍒嗗竷
     * @param {number} limit - 闄愬埗鏁伴噺
     * @returns {Promise}
     */
    function getDeviceModel(limit) {
        limit = limit || 10;
        return apiRequest('/api/dashboard/device-model/?limit=' + limit);
    }

    /**
     * 鑾峰彇璁惧娉ㄥ唽瓒嬪娍
     * @param {string} period - 鍛ㄦ湡锛歸eek/month/year
     * @returns {Promise}
     */
    function getDeviceTrends(period) {
        period = period || 'month';
        return apiRequest('/api/dashboard/device-trends/?period=' + encodeURIComponent(period));
    }

    /**
     * 鑾峰彇鐢ㄦ埛缁熻鏁版嵁
     * @returns {Promise}
     */
    function getUserStats() {
        return apiRequest('/api/dashboard/user-stats/');
    }

    return {
        apiRequest: apiRequest,
        // 璁よ瘉
        login: login,
        logout: logout,
        getMe: getMe,
        // 鐢ㄦ埛绠＄悊
        getUserList: getUserList,
        getUserDetail: getUserDetail,
        updateUserRole: updateUserRole,
        // 璁惧 CRUD
        createDevice: createDevice,
        updateDevice: updateDevice,
        deleteDevice: deleteDevice,
        // 璁惧鐗堟湰
        getVersionList: getVersionList,
        createVersion: createVersion,
        updateVersion: updateVersion,
        deleteVersion: deleteVersion,
        togglePublish: togglePublish,
        getLatestPublishedVersion: getLatestPublishedVersion,
        // 涓撳绯荤粺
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
            // Phase 4: 鍚戝涓€閿彂甯?            assetUploadUrl: expertAssetUploadUrl,
            wizardPublish: expertWizardPublish
        },
        // 鍐呴儴宸ュ叿锛歑HR 涓婁紶锛堝甫杩涘害锛?        xhrPutWithProgress: xhrPutWithProgress,
        // 浠〃鐩?        getOverview: getOverview,
        getDeviceStatus: getDeviceStatus,
        getDeviceModel: getDeviceModel,
        getDeviceTrends: getDeviceTrends,
        getUserStats: getUserStats
    };
})();
