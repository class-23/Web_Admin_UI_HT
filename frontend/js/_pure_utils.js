/**
 * 纯函数工具模块（无 DOM 依赖，可被 Node.js 直接 require 测试）
 *
 * 约定：
 *   - 文件后缀为 .js 即可被浏览器 <script> 加载
 *   - 同时通过 module.exports 暴露，Node.js 测试时可直接 require
 *   - 浏览器侧通过 window.QCUtils 访问
 */
(function (root, factory) {
    if (typeof module === 'object' && module.exports) {
        module.exports = factory();
    } else {
        root.QCUtils = factory();
    }
})(typeof self !== 'undefined' ? self : this, function () {
    'use strict';

    // ============================================================
    // 通用：HTML 转义
    // ============================================================

    function escapeHtml(str) {
        if (str === null || str === undefined) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function escapeAttr(str) {
        return escapeHtml(str);
    }

    // ============================================================
    // 通用：校验
    // ============================================================

    function validateMac(value) {
        if (!value || typeof value !== 'string') {
            return { valid: false, normalized: '', error: 'MAC 地址不能为空' };
        }
        var cleaned = value.trim().replace(/-/g, ':').toLowerCase();
        var parts = cleaned.split(':');
        if (parts.length !== 6 || !parts.every(function (p) {
            return p.length === 2 && /^[0-9a-f]{2}$/.test(p);
        })) {
            return { valid: false, normalized: '', error: 'MAC 地址格式无效，应为 6 组十六进制（XX:XX:XX:XX:XX:XX）' };
        }
        return { valid: true, normalized: cleaned, error: null };
    }

    function isValidRole(value) {
        return value === 'role_usr_8f7d' || value === 'role_adm_3k9p';
    }

    var DEVICE_STATUSES = ['registered', 'online', 'offline', 'unknown'];
    function isValidDeviceStatus(value) {
        return DEVICE_STATUSES.indexOf(value) !== -1;
    }

    function isValidPort(value) {
        var n = parseInt(value, 10);
        return !isNaN(n) && n >= 1 && n <= 65535;
    }

    // ============================================================
    // 用户管理：纯函数
    // ============================================================

    /**
     * 角色 → CSS class（用于渲染角色徽章）
     *   role_usr_8f7d  → tag-default
     *   role_adm_3k9p  → tag-admin
     *   role_super_admin → tag-super
     */
    function getRoleTagClass(role) {
        switch (role) {
            case 'role_usr_8f7d': return 'tag-default';
            case 'role_adm_3k9p': return 'tag-admin';
            case 'role_super_admin': return 'tag-super';
            default: return 'tag-default';
        }
    }

    /**
     * 角色 → 中文显示名
     */
    function getRoleLabel(role) {
        switch (role) {
            case 'role_usr_8f7d': return '普通用户';
            case 'role_adm_3k9p': return '管理员';
            case 'role_super_admin': return '超级管理员';
            default: return '未知角色';
        }
    }

    /**
     * 设备状态 → CSS class
     */
    function getDeviceStatusClass(status) {
        switch (status) {
            case 'online': return 'status-online';
            case 'offline': return 'status-offline';
            case 'registered': return 'status-registered';
            default: return 'status-unknown';
        }
    }

    /**
     * 设备状态 → 中文显示名
     */
    function getDeviceStatusLabel(status) {
        var map = {
            'online': '在线',
            'offline': '离线',
            'registered': '已注册',
            'unknown': '未知',
        };
        return map[status] || (status || '未知');
    }

    /**
     * 过滤超级管理员账号（前端防御性，不展示超管）
     *   输入：users 数组
     *   输出：剔除 role === 'role_super_admin' 的用户
     */
    function filterOutSuperAdmin(users) {
        if (!Array.isArray(users)) return [];
        return users.filter(function (u) { return u && u.role !== 'role_super_admin'; });
    }

    /**
     * 解析用户列表 API 请求参数
     *   接受 URL search string 或对象，返回标准化对象
     *   缺失字段用默认值填充
     */
    function parseUserListParams(input) {
        var src = {};
        if (typeof input === 'string') {
            // 简单解析 ?page=1&page_size=20
            input.replace(/^\?/, '').split('&').forEach(function (kv) {
                if (!kv) return;
                var idx = kv.indexOf('=');
                var k = idx >= 0 ? kv.substring(0, idx) : kv;
                var v = idx >= 0 ? decodeURIComponent(kv.substring(idx + 1)) : '';
                src[k] = v;
            });
        } else if (input && typeof input === 'object') {
            src = input;
        }
        var page = parseInt(src.page, 10);
        if (isNaN(page) || page < 1) page = 1;
        var pageSize = parseInt(src.page_size, 10);
        if (isNaN(pageSize) || pageSize < 1) pageSize = 20;
        if (pageSize > 100) pageSize = 100;
        return {
            page: page,
            page_size: pageSize,
            search: (src.search || '').toString().trim(),
            role: (src.role || '').toString().trim(),
        };
    }

    /**
     * 计算分页元数据
     *   inputs: { total, page, page_size }
     *   output: { total, page, page_size, total_pages, start, end, has_prev, has_next }
     */
    function computePagination(input) {
        var total = Math.max(0, parseInt(input.total, 10) || 0);
        var page = Math.max(1, parseInt(input.page, 10) || 1);
        var pageSize = Math.max(1, Math.min(100, parseInt(input.page_size, 10) || 20));
        var totalPages = Math.max(1, Math.ceil(total / pageSize));
        if (page > totalPages) page = totalPages;
        var start = (page - 1) * pageSize;
        var end = Math.min(start + pageSize, total);
        return {
            total: total,
            page: page,
            page_size: pageSize,
            total_pages: totalPages,
            start: start,
            end: end,
            has_prev: page > 1,
            has_next: page < totalPages,
        };
    }

    // ============================================================
    // 设备 CRUD 纯函数
    // ============================================================

    /**
     * 解析端口号（容错：空值/NaN/非法 → 默认值）
     *   parsePort('7681', 7681)  → 7681
     *   parsePort('', 7681)      → 7681
     *   parsePort('abc', 7681)   → 7681
     *   parsePort('0', 80, 1, 65535) → 80（超出范围走默认）
     */
    function parsePort(rawValue, defaultValue, min, max) {
        var minV = typeof min === 'number' ? min : 1;
        var maxV = typeof max === 'number' ? max : 65535;
        if (rawValue === null || rawValue === undefined || rawValue === '') return defaultValue;
        var n = parseInt(rawValue, 10);
        if (isNaN(n) || n < minV || n > maxV) return defaultValue;
        return n;
    }

    /**
     * 把布尔勾选框原始值（true / false / 'true' / 'on' / 1 / 0 / '1' / '0'）归一化为 boolean
     */
    function parseCheckbox(value) {
        if (value === true || value === 1) return true;
        if (typeof value === 'string') {
            var v = value.toLowerCase().trim();
            return v === 'true' || v === 'on' || v === '1' || v === 'yes';
        }
        return false;
    }

    /**
     * 设备表单 → API 请求体
     *   input 形如：{
     *     device_name, mac, hostname, model, firmware_version,
     *     ip, ssid, status, is_quant, ttyd_enabled,
     *     ttyd_port, http_port, heartbeat_interval_sec
     *   }
     *   返回 { valid, errors, payload }
     *     - valid: true/false
     *     - errors: { field: msg }
     *     - payload: 标准化后的请求体（valid=true 时一定存在）
     */
    function buildDevicePayload(input) {
        input = input || {};
        var errors = {};
        var v = input;

        var macResult = validateMac(v.mac);
        if (!macResult.valid) errors.mac = macResult.error;

        var status = v.status || 'registered';
        if (!isValidDeviceStatus(status)) {
            errors.status = '设备状态值不合法';
        }

        var heartbeat = parsePort(v.heartbeat_interval_sec, 60, 1, 86400);
        var ttydPort = parsePort(v.ttyd_port, 7681, 1, 65535);
        var httpPort = parsePort(v.http_port, 80, 1, 65535);

        if (Object.keys(errors).length > 0) {
            return { valid: false, errors: errors, payload: null };
        }

        return {
            valid: true,
            errors: {},
            payload: {
                device_name: (v.device_name || '').toString().trim(),
                mac: macResult.normalized,
                hostname: (v.hostname || '').toString().trim(),
                model: (v.model || '').toString().trim(),
                firmware_version: (v.firmware_version || '').toString().trim(),
                ip: (v.ip || '').toString().trim(),
                ssid: (v.ssid || '').toString().trim(),
                status: status,
                is_quant: parseCheckbox(v.is_quant),
                ttyd_enabled: parseCheckbox(v.ttyd_enabled),
                ttyd_port: ttydPort,
                http_port: httpPort,
                heartbeat_interval_sec: heartbeat,
            },
        };
    }

    /**
     * 设备编辑/更新 payload（所有字段可选，只返回提供的字段）
     *   同样做 MAC / 状态 / 端口校验
     */
    function buildDeviceUpdatePayload(input) {
        input = input || {};
        var errors = {};
        var v = input;
        var payload = {};

        if (v.mac !== undefined && v.mac !== null && v.mac !== '') {
            var macResult = validateMac(v.mac);
            if (!macResult.valid) {
                errors.mac = macResult.error;
            } else {
                payload.mac = macResult.normalized;
            }
        }
        if (v.status !== undefined && v.status !== null && v.status !== '') {
            if (!isValidDeviceStatus(v.status)) {
                errors.status = '设备状态值不合法';
            } else {
                payload.status = v.status;
            }
        }
        if (v.device_name !== undefined) payload.device_name = (v.device_name || '').toString().trim();
        if (v.hostname !== undefined) payload.hostname = (v.hostname || '').toString().trim();
        if (v.model !== undefined) payload.model = (v.model || '').toString().trim();
        if (v.firmware_version !== undefined) payload.firmware_version = (v.firmware_version || '').toString().trim();
        if (v.ip !== undefined) payload.ip = (v.ip || '').toString().trim();
        if (v.ssid !== undefined) payload.ssid = (v.ssid || '').toString().trim();
        if (v.is_quant !== undefined) payload.is_quant = parseCheckbox(v.is_quant);
        if (v.ttyd_enabled !== undefined) payload.ttyd_enabled = parseCheckbox(v.ttyd_enabled);
        if (v.ttyd_port !== undefined) payload.ttyd_port = parsePort(v.ttyd_port, 7681, 1, 65535);
        if (v.http_port !== undefined) payload.http_port = parsePort(v.http_port, 80, 1, 65535);
        if (v.heartbeat_interval_sec !== undefined) {
            payload.heartbeat_interval_sec = parsePort(v.heartbeat_interval_sec, 60, 1, 86400);
        }

        if (Object.keys(errors).length > 0) {
            return { valid: false, errors: errors, payload: null };
        }
        if (Object.keys(payload).length === 0) {
            return { valid: false, errors: { _form: '没有可更新的字段' }, payload: null };
        }
        return { valid: true, errors: {}, payload: payload };
    }

    /**
     * 把设备对象转成可嵌入 HTML data-* 属性的 JSON 字符串（已转义单引号）
     *   作用：编辑按钮的 data-device='<JSON>'，避免手动序列化导致引号断裂
     */
    function serializeDeviceForAttr(device) {
        if (!device) return '';
        return JSON.stringify(device).replace(/'/g, '&#39;');
    }

    /**
     * 反序列化编辑按钮的 data-device
     *   还原被 escapeAttr 替换的 &#39; 回到单引号
     */
    function deserializeDeviceFromAttr(raw) {
        if (!raw) return null;
        try {
            return JSON.parse(raw.replace(/&#39;/g, "'"));
        } catch (e) {
            return null;
        }
    }

    /**
     * 设备行 HTML 构造（卡片网格布局）
     *   接受：{ device, userId, canManage, formatDate }
     *   返回：单张设备卡片 HTML 字符串（div.device-card）
     *   formatDate: 可选函数 (value) => string，未提供则用原始值
     */
    function renderDeviceRow(opts) {
        var device = opts.device;
        var userId = String(opts.userId);
        var canManage = !!opts.canManage;
        var formatDate = opts.formatDate || function (v) { return v || ''; };

        var statusClass = getDeviceStatusClass(device.status);
        var statusLabel = device.status_label || getDeviceStatusLabel(device.status);
        var lastSeen = formatDate(device.last_seen_at || '');

        // 设备类型标签
        var isQuant = !!device.is_quant;
        var quantBadge = isQuant
            ? '<span class="device-badge device-badge-quant">Quant</span>'
            : '';

        // 状态徽章（带颜色背景）
        var normalizedStatus = device.status;
        // 未知状态走 unknown class
        if (normalizedStatus !== 'online' && normalizedStatus !== 'offline' &&
            normalizedStatus !== 'registered' && normalizedStatus !== 'unknown') {
            normalizedStatus = 'unknown';
        }
        var statusBadge =
            '<span class="device-status-badge status-badge-' + escapeAttr(normalizedStatus) + '">' +
            '<span class="status-dot"></span>' +
            escapeHtml(statusLabel) +
            '</span>';

        // 名称与型号
        var deviceName = device.device_name || device.name || device.mac || ('设备 #' + device.id);
        var modelText = device.model || '未知型号';
        var fwText = device.firmware_version || '—';
        var macText = device.mac || '--';
        var ipText = device.ip || '—';

        // 操作按钮
        var actionsHtml = '';
        if (canManage) {
            var deviceJson = serializeDeviceForAttr(device);
            actionsHtml =
                '<div class="device-card-actions">' +
                '<button class="device-action-btn device-edit-btn" data-user-id="' + escapeAttr(userId) + '" data-device=\'' + deviceJson + '\' aria-label="编辑设备" title="编辑">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.6" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0115.75 21H5.25A2.25 2.25 0 013 18.75V8.25A2.25 2.25 0 015.25 6H10"/></svg>' +
                '</button>' +
                '<button class="device-action-btn device-delete-btn" data-user-id="' + escapeAttr(userId) + '" data-device-id="' + escapeAttr(device.id) + '" data-device-name="' + escapeAttr(device.device_name || device.mac || ('设备#' + device.id)) + '" aria-label="删除设备" title="删除">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.6" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0"/></svg>' +
                '</button>' +
                '</div>';
        } else {
            // 仅查看模式，不显示操作按钮
            actionsHtml = '';
        }

        // 设备图标 (依据状态选颜色)
        var iconColor = device.status === 'online' ? '#10B981' :
                        device.status === 'offline' ? '#94A3B8' :
                        device.status === 'registered' ? '#6366F1' : '#F59E0B';
        var deviceIcon =
            '<div class="device-card-icon" style="background:linear-gradient(135deg,' + iconColor + '22 0%,' + iconColor + '08 100%);">' +
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + iconColor + '" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" width="22" height="22">' +
            '<rect x="3" y="4" width="18" height="12" rx="2"/>' +
            '<path d="M2 20h20"/>' +
            '<path d="M7 16v4"/>' +
            '<path d="M17 16v4"/>' +
            '</svg>' +
            '</div>';

        return '<div class="device-card" data-device-id="' + escapeAttr(device.id) + '">' +
            '<div class="device-card-head">' +
            deviceIcon +
            '<div class="device-card-head-info">' +
            '<div class="device-card-name">' + escapeHtml(deviceName) + ' ' + quantBadge + '</div>' +
            '<div class="device-card-model">' + escapeHtml(modelText) + ' · ' + escapeHtml(fwText) + '</div>' +
            '</div>' +
            statusBadge +
            '</div>' +
            '<div class="device-card-body">' +
            '<div class="device-card-row">' +
            '<span class="device-card-label">MAC</span>' +
            '<span class="device-card-value device-card-mac">' + escapeHtml(macText) + '</span>' +
            '</div>' +
            '<div class="device-card-row">' +
            '<span class="device-card-label">IP</span>' +
            '<span class="device-card-value device-card-ip">' + escapeHtml(ipText) + '</span>' +
            '</div>' +
            '<div class="device-card-row">' +
            '<span class="device-card-label">最近在线</span>' +
            '<span class="device-card-value">' + escapeHtml(lastSeen || '—') + '</span>' +
            '</div>' +
            '</div>' +
            (actionsHtml ? '<div class="device-card-foot">' + actionsHtml + '</div>' : '') +
            '</div>';
    }

    /**
     * 设备子表 tbody HTML（无设备时返回"暂无设备"占位）
     *   布局：卡片网格（每行最多 2 张，响应式）
     */
    function renderDeviceRows(opts) {
        var devices = opts.devices || [];
        if (devices.length === 0) {
            return '<tr><td colspan="8" class="device-empty-cell">' +
                '<div class="device-empty">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" width="40" height="40">' +
                '<path stroke-linecap="round" stroke-linejoin="round" d="M9 17.25v1.007a3 3 0 01-.879 2.122L7.5 21h9l-.621-.621A3 3 0 0115 18.257V17.25m6-12V15a2.25 2.25 0 01-2.25 2.25H5.25A2.25 2.25 0 013 15V5.25m18 0A2.25 2.25 0 0018.75 3H5.25A2.25 2.25 0 003 5.25m18 0V12a2.25 2.25 0 01-2.25 2.25H5.25A2.25 2.25 0 013 12V5.25"/>' +
                '</svg>' +
                '<p class="device-empty-text">该用户还没有设备</p>' +
                '<p class="device-empty-hint">点击右上角 “添加设备” 为其创建设备记录</p>' +
                '</div>' +
                '</td></tr>';
        }
        var formatDate = opts.formatDate;
        var cards = devices.map(function (d) {
            return renderDeviceRow({ device: d, userId: opts.userId, canManage: opts.canManage, formatDate: formatDate });
        }).join('');
        return '<tr class="device-grid-row"><td colspan="8" class="device-grid-cell">' +
            '<div class="device-grid">' + cards + '</div>' +
            '</td></tr>';
    }

    /**
     * 单条用户行 HTML 构造（用户管理列表用）
     *   布局：现代卡片设计
     *   - 左侧角色色条
     *   - 头像 + 名称 + 手机号
     *   - 中间：角色标签 + 设备计数 chip
     *   - 右侧：操作按钮
     */
    function renderUserRow(opts) {
        var user = opts.user;
        var canManage = !!opts.canManage;
        var avatarBg = opts.avatarBg || '#CBD5E1';
        var initial = opts.initial || '?';
        var deviceCount = user.device_count || user.devices_count || 0;
        var roleClass = getRoleTagClass(user.role);
        var roleLabel = user.role_label || getRoleLabel(user.role);

        // 角色色条
        var roleStripeColor = user.role === 'role_adm_3k9p' ? '#6366F1' :
                              user.role === 'role_super_admin' ? '#EF4444' : '#94A3B8';

        var roleActionsHtml = '';
        if (canManage && user.role !== 'role_super_admin') {
            roleActionsHtml =
                '<div class="role-dropdown-wrapper">' +
                '<button class="role-change-btn" data-user-id="' + escapeAttr(user.id) + '" data-user-name="' + escapeAttr(user.nickname || user.username) + '" data-current-role="' + escapeAttr(user.role) + '" aria-label="修改角色">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.6" stroke="currentColor" width="13" height="13"><path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 002.25-2.25v-6.75a2.25 2.25 0 00-2.25-2.25H6.75a2.25 2.25 0 00-2.25 2.25v6.75a2.25 2.25 0 002.25 2.25z"/></svg>' +
                '修改角色' +
                '</button>' +
                '</div>';
        }

        var addDeviceBtnHtml = '';
        if (canManage) {
            addDeviceBtnHtml =
                '<button class="btn-device-add" data-user-id="' + escapeAttr(user.id) + '" data-username="' + escapeAttr(user.nickname || user.username) + '" aria-label="为该用户添加设备">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15"/></svg>' +
                '<span>添加设备</span>' +
                '</button>';
        }

        // 设备计数 chip
        var deviceChipHtml = '<span class="user-device-chip" title="' + escapeAttr(deviceCount) + ' 台设备">' +
            '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.8" stroke="currentColor" width="13" height="13"><path stroke-linecap="round" stroke-linejoin="round" d="M9 17.25v1.007a3 3 0 01-.879 2.122L7.5 21h9l-.621-.621A3 3 0 0115 18.257V17.25m6-12V15a2.25 2.25 0 01-2.25 2.25H5.25A2.25 2.25 0 013 15V5.25m18 0A2.25 2.25 0 0018.75 3H5.25A2.25 2.25 0 003 5.25m18 0V12a2.25 2.25 0 01-2.25 2.25H5.25A2.25 2.25 0 013 12V5.25"/></svg>' +
            '<span>' + escapeHtml(String(deviceCount)) + '</span>' +
            '</span>';

        return '<div class="user-item" data-user-id="' + escapeAttr(user.id) + '">' +
            '<div class="user-summary" data-user-id="' + escapeAttr(user.id) + '" role="button" tabindex="0" aria-expanded="false">' +
            '<span class="user-role-stripe" style="background-color:' + escapeAttr(roleStripeColor) + ';"></span>' +
            '<span class="user-expand-arrow"><svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5"/></svg></span>' +
            '<div class="user-avatar" style="background:' + escapeAttr(avatarBg) + ';">' + escapeHtml(initial) + '</div>' +
            '<div class="user-info">' +
            '<span class="user-name">' + escapeHtml(user.nickname || user.username) + '</span>' +
            '<span class="user-phone">' + escapeHtml(user.phone || '未设置手机号') + '</span>' +
            '</div>' +
            '<div class="user-meta">' +
            '<span class="tag ' + escapeAttr(roleClass) + '">' + escapeHtml(roleLabel) + '</span>' +
            deviceChipHtml +
            roleActionsHtml +
            addDeviceBtnHtml +
            '</div>' +
            '</div>' +
            '<div class="device-sublist" id="device-sublist-' + escapeAttr(user.id) + '" aria-hidden="true">' +
            '<div class="device-sublist-inner">' +
            '<div class="device-sublist-header">' +
            '<span class="device-sublist-title">设备列表</span>' +
            '<span class="device-sublist-count">共 ' + escapeHtml(String(deviceCount)) + ' 台</span>' +
            '</div>' +
            '<div class="device-table-wrap">' +
            '<table class="device-table">' +
            '<thead><tr>' +
            '<th>设备</th><th>MAC地址</th><th>设备型号</th><th>固件版本</th><th>状态</th><th>最近在线</th><th>最后一次登录IP</th><th>操作</th>' +
            '</tr></thead>' +
            '<tbody id="device-tbody-' + escapeAttr(user.id) + '">' +
            '<tr><td colspan="8"><div class="device-grid">' +
            '<div class="device-card device-card-skeleton"><div class="device-card-head">' +
            '<div class="device-card-icon skeleton-shimmer"></div>' +
            '<div class="device-card-head-info"><div class="skeleton skeleton-line skeleton-line-lg"></div>' +
            '<div class="skeleton skeleton-line skeleton-line-sm"></div></div></div>' +
            '<div class="device-card-body"><div class="skeleton skeleton-line"></div>' +
            '<div class="skeleton skeleton-line"></div><div class="skeleton skeleton-line"></div></div>' +
            '</div></div></td></tr>' +
            '</tbody>' +
            '</table>' +
            '</div>' +
            '</div>' +
            '</div>' +
            '</div>';
    }

    /**
     * 构造模态框标题：编辑/添加 + 用户名
     */
    function buildDeviceModalTitle(opts) {
        var action = opts.isEdit ? '编辑设备' : '添加设备';
        var who = opts.username || ('用户#' + opts.userId);
        return action + ' — ' + who;
    }

    /**
     * 模态框字段 → 表单对象
     *   把 input 元素或对象统一转成 buildDevicePayload 可接受的 input
     */
    function readDeviceFormValues(values) {
        if (!values) return {};
        function val(el) {
            if (el === undefined || el === null) return '';
            if (typeof el === 'object' && 'value' in el) return el.value;
            if (typeof el === 'object' && 'checked' in el) return el.checked;
            return el;
        }
        return {
            device_name: val(values.device_name),
            mac: val(values.mac),
            hostname: val(values.hostname),
            model: val(values.model),
            firmware_version: val(values.firmware),
            ip: val(values.ip),
            ssid: val(values.ssid),
            status: val(values.status),
            is_quant: val(values.is_quant),
            ttyd_enabled: val(values.ttyd_enabled),
            ttyd_port: val(values.ttyd_port),
            http_port: val(values.http_port),
            heartbeat_interval_sec: val(values.heartbeat),
        };
    }

    return {
        escapeHtml: escapeHtml,
        escapeAttr: escapeAttr,
        validateMac: validateMac,
        isValidRole: isValidRole,
        isValidDeviceStatus: isValidDeviceStatus,
        isValidPort: isValidPort,
        DEVICE_STATUSES: DEVICE_STATUSES,
        // 用户管理
        getRoleTagClass: getRoleTagClass,
        getRoleLabel: getRoleLabel,
        getDeviceStatusClass: getDeviceStatusClass,
        getDeviceStatusLabel: getDeviceStatusLabel,
        filterOutSuperAdmin: filterOutSuperAdmin,
        parseUserListParams: parseUserListParams,
        computePagination: computePagination,
        // 设备 CRUD
        parsePort: parsePort,
        parseCheckbox: parseCheckbox,
        buildDevicePayload: buildDevicePayload,
        buildDeviceUpdatePayload: buildDeviceUpdatePayload,
        serializeDeviceForAttr: serializeDeviceForAttr,
        deserializeDeviceFromAttr: deserializeDeviceFromAttr,
        renderDeviceRow: renderDeviceRow,
        renderDeviceRows: renderDeviceRows,
        renderUserRow: renderUserRow,
        buildDeviceModalTitle: buildDeviceModalTitle,
        readDeviceFormValues: readDeviceFormValues,
    };
});
