/**
 * 璁よ瘉绠＄悊妯″潡
 * 澶勭悊鐧诲綍/鐧诲嚭/浼氳瘽绠＄悊
 */
window.Auth = (function () {
    'use strict';

    // 瑙掕壊鏍囩鏂囧瓧鏄犲皠
    var ROLE_LABELS = {
        'role_usr_8f7d': '鏅€氱敤鎴?,
        'role_adm_3k9p': '绠＄悊鍛?,
        'role_super_admin': '瓒呯骇绠＄悊鍛?
    };

    // 瑙掕壊鏍囩 CSS 绫绘槧灏?    var ROLE_CLASSES = {
        'role_usr_8f7d': 'role-user',
        'role_adm_3k9p': 'role-admin',
        'role_super_admin': 'role-super-admin'
    };

    // 璁惧鐘舵€佹枃瀛楁槧灏勶紙浠呬綔涓哄鐢紝浼樺厛浣跨敤鍚庣杩斿洖鐨?status_label锛?    var DEVICE_STATUS_LABELS = {
        'online': '鍦ㄧ嚎',
        'offline': '绂荤嚎',
        'registered': '宸叉敞鍐?,
        'unknown': '鏈煡'
    };

    /**
     * 鑾峰彇瑙掕壊鏍囩鏂囧瓧
     * @param {string} role - 瑙掕壊浠ｇ爜
     * @returns {string}
     */
    function getRoleLabel(role) {
        return ROLE_LABELS[role] || role || '鏈煡';
    }

    /**
     * 鑾峰彇瑙掕壊 CSS 绫诲悕
     * @param {string} role - 瑙掕壊浠ｇ爜
     * @returns {string}
     */
    function getRoleClass(role) {
        return ROLE_CLASSES[role] || 'role-user';
    }

    /**
     * 鑾峰彇璁惧鐘舵€?CSS 绫诲悕
     * @param {string} status - 鐘舵€佷唬鐮?     * @returns {string}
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
     * 澶勭悊鐧诲綍
     * @param {string} username
     * @param {string} password
     * @returns {Promise}
     */
    function handleLogin(username, password) {
        // 鍏堣幏鍙?CSRF Cookie
        return fetch('/api/auth/login/', {
            method: 'GET',
            credentials: 'same-origin'
        }).then(function () {
            // 鍐嶆彁浜ょ櫥褰?            return window.Api.login(username, password);
        }).then(function (data) {
            // 鐧诲綍鎴愬姛锛岃幏鍙栫鐞嗗憳淇℃伅
            return window.Api.getMe();
        }).then(function (userData) {
            // 瀛樺偍绠＄悊鍛樹俊鎭?            var adminUser = {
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

            // 鍒囨崲鍒扮鐞嗙晫闈?            var loginPage = document.getElementById('login-page');
            var adminLayout = document.getElementById('admin-layout');
            if (loginPage) loginPage.style.display = 'none';
            if (adminLayout) adminLayout.style.display = '';

            // 鍒濆鍖栧鑸?            if (window.Router) {
                window.Router.init();
            }
            // 浠〃鐩樻暟鎹敱 Router 瀵艰埅鑷抽潰鏉挎椂鎸夐渶鍔犺浇锛屼笉鍦ㄧ櫥褰曟椂棰勫垵濮嬪寲

            return adminUser;
        });
    }

    /**
     * 澶勭悊鐧诲嚭
     * @returns {Promise}
     */
    function handleLogout() {
        return window.Api.logout().then(function () {
            // 娓呴櫎鎵€鏈夌姸鎬?            localStorage.removeItem('adminUser');
            if (window.AppState) {
                window.AppState.adminUser = null;
            }
            // 鍒囨崲鍒扮櫥褰曢〉
            var loginPage = document.getElementById('login-page');
            var adminLayout = document.getElementById('admin-layout');
            if (loginPage) loginPage.style.display = '';
            if (adminLayout) adminLayout.style.display = 'none';
            // 閲嶇疆鐧诲綍琛ㄥ崟
            var loginForm = document.getElementById('login-form');
            if (loginForm) loginForm.reset();
            var loginError = document.getElementById('login-error');
            if (loginError) loginError.textContent = '';
            var loginBtn = document.getElementById('login-btn');
            if (loginBtn) loginBtn.disabled = false;
        }).catch(function () {
            // 鍗充娇璇锋眰澶辫触涔熸竻闄ょ姸鎬?            localStorage.removeItem('adminUser');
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
     * 妫€鏌ョ櫥褰曟€?- 椤甸潰鍒濆鍖栨椂璋冪敤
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

            // 楠岃瘉鐧诲綍鎬?            return window.Api.getMe().then(function (userData) {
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
                // 楠岃瘉澶辫触锛屾竻闄ょ姸鎬?                localStorage.removeItem('adminUser');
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
