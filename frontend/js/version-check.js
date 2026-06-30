/**
 * 用户端新版本检测模块
 *
 * 用途：供用户端网站集成，定期检测服务器上是否有已发布的新固件版本，
 *       并在检测到新版本时显示更新提示。
 *
 * 用法：
 *   <!-- 在用户端 HTML 中引入 -->
 *   <script src="path/to/version-check.js"></script>
 *   <script>
 *     VersionChecker.init({
 *       apiBaseUrl: 'https://admin.example.com',  // 管理员网站 API 地址
 *       checkIntervalMs: 3600000,                   // 检测间隔（默认 1 小时）
 *       onNewVersion: function(version) {           // 自定义新版本回调
 *         // version 包含: version, release_url, release_notes, created_at
 *         VersionChecker.showNotification(version);
 *       }
 *     });
 *   </script>
 */
(function () {
    'use strict';

    var CONFIG = {
        apiBaseUrl: '',
        checkIntervalMs: 60 * 60 * 1000, // 默认 1 小时
        onNewVersion: null,
        storageKey: '_version_check_last_seen',
    };

    var timerId = null;
    var notificationEl = null;

    /**
     * 初始化版本检测
     */
    function init(options) {
        options = options || {};
        if (options.apiBaseUrl) CONFIG.apiBaseUrl = options.apiBaseUrl;
        if (options.checkIntervalMs) CONFIG.checkIntervalMs = options.checkIntervalMs;
        if (options.onNewVersion) CONFIG.onNewVersion = options.onNewVersion;
        if (options.storageKey) CONFIG.storageKey = options.storageKey;

        // 立即检查一次
        checkVersion();

        // 定时检查
        if (timerId) clearInterval(timerId);
        timerId = setInterval(checkVersion, CONFIG.checkIntervalMs);
    }

    /**
     * 停止检测
     */
    function destroy() {
        if (timerId) {
            clearInterval(timerId);
            timerId = null;
        }
        if (notificationEl) {
            notificationEl.remove();
            notificationEl = null;
        }
    }

    /**
     * 检查最新已发布版本
     */
    function checkVersion() {
        var url = CONFIG.apiBaseUrl.replace(/\/+$/, '') + '/api/device-versions/latest-published/';

        fetch(url)
            .then(function (res) { return res.json(); })
            .then(function (result) {
                if (result.code === 0 && result.data) {
                    var version = result.data;
                    var lastSeen = getLastSeen();
                    var currentVersion = getCurrentFirmwareVersion();

                    // 如果版本号不同且不是已忽略的版本
                    if (!lastSeen || lastSeen !== version.version) {
                        if (!currentVersion || currentVersion !== version.version) {
                            notifyNewVersion(version);
                        }
                    }
                }
            })
            .catch(function () {
                // 静默失败，下次检测重试
            });
    }

    /**
     * 显示新版本通知
     */
    function showNotification(version) {
        if (notificationEl) {
            notificationEl.remove();
            notificationEl = null;
        }

        notificationEl = document.createElement('div');
        notificationEl.id = '_version_check_notification';
        notificationEl.style.cssText =
            'position:fixed;bottom:24px;right:24px;z-index:9999;' +
            'background:#FFFFFF;border-radius:12px;box-shadow:0 4px 24px rgba(0,0,0,0.15);' +
            'padding:20px 24px;max-width:380px;width:100%;' +
            'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;' +
            'animation:_version_fade_in 0.3s ease;';

        var versionNum = version.version || '';
        if (versionNum && versionNum.charAt(0).toUpperCase() !== 'V') {
            versionNum = 'V' + versionNum;
        }

        var releaseNotes = version.release_notes || '';
        var notesHtml = '';
        if (releaseNotes) {
            notesHtml = '<div style="margin-top:10px;padding:10px 12px;background:#F8FAFC;border-radius:8px;font-size:13px;color:#475569;line-height:1.5;max-height:80px;overflow-y:auto;">' +
                escapeHtml(releaseNotes) + '</div>';
        }

        notificationEl.innerHTML =
            '<div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:4px;">' +
            '<div>' +
            '<div style="display:flex;align-items:center;gap:6px;">' +
            '<span style="font-size:16px;">📦</span>' +
            '<span style="font-weight:600;font-size:15px;color:#1E293B;">新版本可用</span>' +
            '</div>' +
            '<span style="font-size:13px;color:#64748B;margin-top:4px;display:block;">版本 ' + escapeHtml(versionNum) + ' 已发布</span>' +
            '</div>' +
            '<button id="_version_check_dismiss" style="background:none;border:none;cursor:pointer;padding:4px;color:#94A3B8;font-size:18px;line-height:1;">&times;</button>' +
            '</div>' +
            notesHtml +
            (version.release_url ? '<a href="' + escapeHtml(version.release_url) + '" target="_blank" style="display:block;margin-top:12px;padding:10px 0;text-align:center;background:linear-gradient(135deg,#0891B2,#06B6D4);color:#FFFFFF;border-radius:8px;text-decoration:none;font-size:14px;font-weight:500;transition:opacity 0.15s;" onmouseover="this.style.opacity=\'0.9\'" onmouseout="this.style.opacity=\'1\'">查看更新 &rarr;</a>' : '') +
            '<div style="margin-top:8px;text-align:right;">' +
            '<button id="_version_check_ignore" style="background:none;border:none;color:#94A3B8;font-size:12px;cursor:pointer;padding:4px 8px;">不再提示此版本</button>' +
            '</div>';

        document.body.appendChild(notificationEl);

        // 关闭按钮
        document.getElementById('_version_check_dismiss').addEventListener('click', function () {
            notificationEl.remove();
            notificationEl = null;
        });

        // 不再提示
        document.getElementById('_version_check_ignore').addEventListener('click', function () {
            saveLastSeen(version.version || '');
            notificationEl.remove();
            notificationEl = null;
        });
    }

    /**
     * 通知新版本（调用配置的回调或默认行为）
     */
    function notifyNewVersion(version) {
        if (CONFIG.onNewVersion && typeof CONFIG.onNewVersion === 'function') {
            CONFIG.onNewVersion(version);
        } else {
            // 默认使用内置通知
            showNotification(version);
        }
    }

    /**
     * 获取已存储的已忽略版本号
     */
    function getLastSeen() {
        try {
            return localStorage.getItem(CONFIG.storageKey) || '';
        } catch (e) {
            return '';
        }
    }

    /**
     * 存储已忽略版本号
     */
    function saveLastSeen(version) {
        try {
            localStorage.setItem(CONFIG.storageKey, version);
        } catch (e) {
            // 静默失败
        }
    }

    /**
     * 获取当前设备固件版本号（可从 localStorage 或全局变量读取）
     */
    function getCurrentFirmwareVersion() {
        try {
            // 支持从 localStorage 存储的 currentFirmwareVersion 读取
            return localStorage.getItem('currentFirmwareVersion') || '';
        } catch (e) {
            return '';
        }
    }

    /**
     * HTML 转义
     */
    function escapeHtml(str) {
        if (!str) return '';
        var div = document.createElement('div');
        div.appendChild(document.createTextNode(str));
        return div.innerHTML;
    }

    // 注入动画样式
    var styleEl = document.createElement('style');
    styleEl.textContent = '@keyframes _version_fade_in { from { opacity:0;transform:translateY(12px); } to { opacity:1;transform:translateY(0); } }';
    document.head.appendChild(styleEl);

    // 导出
    window.VersionChecker = {
        init: init,
        destroy: destroy,
        checkVersion: checkVersion,
        showNotification: showNotification,
    };
})();
