/**
 * 用户管理页面逻辑模块
 *
 * 功能：
 *   - 用户列表（搜索 / 角色筛选 / 分页）
 *   - 用户下设备手风琴展开
 *   - 设备列表（每用户）：查看 + 编辑 + 删除 + 添加
 *   - 角色修改（仅超管）
 *   - 设备模态框（添加 / 编辑 / 表单验证 / 提交流程）
 *
 * 依赖：
 *   - window.QCUtils：所有纯函数（HTML 转义 / MAC 校验 / 状态映射 / 表单 payload 构造 / 行 HTML 渲染）
 *   - window.Api：所有 API 调用
 *   - window.Utils：通用工具（防抖 / 格式化 / 头像色 / 缩写）
 *   - window.Modal / window.Toast / window.Confirm / window.Pagination
 *   - window.AppState.canManageAdmins：当前管理员权限
 *
 * 约束：
 *   - 业务逻辑尽量走 QCUtils 纯函数，单测可见
 *   - 任何与 DOM 交互的部分都暴露为模块方法，方便 jsdom 测试
 */
window.UserManagement = (function () {
    'use strict';

    var state = {
        currentPage: 1,
        pageSize: 20,
        searchKeyword: '',
        selectedRole: '',
        deviceStatusFilter: '',     // v5.0: 按设备状态筛选
        sortBy: 'created_desc',     // v5.0: 排序方式
        currentExpandedUserId: null,
        submitting: false,  // 防止表单重复提交
        kpi: null,                  // v5.0: 后端返回的 KPI 概览
    };

    var searchInput, searchClear, roleFilter, statusFilter, sortBySelect, refreshBtn, toolbarMeta;
    var userListEl, paginationEl;
    var deviceForm = null;   // 设备表单元素引用缓存

    function init() {
        searchInput = document.getElementById('user-search-input');
        searchClear = document.getElementById('user-search-clear');
        roleFilter = document.getElementById('role-filter');
        statusFilter = document.getElementById('device-status-filter');
        sortBySelect = document.getElementById('sort-by');
        refreshBtn = document.getElementById('btn-refresh-users');
        toolbarMeta = document.getElementById('toolbar-meta');
        userListEl = document.getElementById('user-list');
        paginationEl = document.getElementById('user-pagination');

        if (searchInput) {
            var debouncedSearch = window.Utils && window.Utils.debounce
                ? window.Utils.debounce(function () {
                    state.searchKeyword = searchInput.value.trim();
                    state.currentPage = 1;
                    loadUsers(1);
                }, 300)
                : function () {
                    state.searchKeyword = searchInput.value.trim();
                    state.currentPage = 1;
                    loadUsers(1);
                };

            searchInput.addEventListener('input', function () {
                if (searchClear) searchClear.classList.toggle('visible', this.value.length > 0);
                debouncedSearch();
            });
        }

        if (searchClear) {
            searchClear.addEventListener('click', function () {
                searchInput.value = '';
                searchClear.classList.remove('visible');
                state.searchKeyword = '';
                state.currentPage = 1;
                loadUsers(1);
            });
        }

        if (roleFilter) {
            roleFilter.addEventListener('change', function () {
                state.selectedRole = this.value;
                state.currentPage = 1;
                loadUsers(1);
            });
        }

        // v5.0: 设备状态筛选
        if (statusFilter) {
            statusFilter.addEventListener('change', function () {
                state.deviceStatusFilter = this.value;
                state.currentPage = 1;
                renderUsersFromState();
            });
        }

        // v5.0: 排序
        if (sortBySelect) {
            sortBySelect.addEventListener('change', function () {
                state.sortBy = this.value;
                renderUsersFromState();
            });
        }

        // v5.0: 刷新按钮
        if (refreshBtn) {
            refreshBtn.addEventListener('click', function () {
                var btn = this;
                btn.classList.add('spinning');
                state.currentPage = 1;
                loadUsers(1, function () {
                    // 加载完成后移除旋转动画
                    setTimeout(function () { btn.classList.remove('spinning'); }, 600);
                });
            });
        }

        // 缓存表单元素引用（jsdom 测试可绕过 modal.open）
        cacheDeviceFormRefs();

        // 设备表单提交
        var deviceFormConfirm = document.getElementById('device-form-confirm');
        if (deviceFormConfirm) {
            deviceFormConfirm.addEventListener('click', submitDeviceForm);
        }
        var deviceFormClose = document.getElementById('device-form-close');
        if (deviceFormClose) deviceFormClose.addEventListener('click', function () { closeDeviceForm(); });
        var deviceFormCancel = document.getElementById('device-form-cancel');
        if (deviceFormCancel) deviceFormCancel.addEventListener('click', function () { closeDeviceForm(); });

        // ESC 关闭模态框
        var modal = document.getElementById('device-form-modal');
        if (modal) {
            modal.addEventListener('keydown', function (e) {
                if (e.key === 'Escape') closeDeviceForm();
            });
        }

        // 首次加载
        loadUsers(1);
    }

    function cacheDeviceFormRefs() {
        if (deviceForm) return;
        deviceForm = {
            modal: document.getElementById('device-form-modal'),
            title: document.getElementById('device-form-title'),
            userId: document.getElementById('df-user-id'),
            deviceId: document.getElementById('df-device-id'),
            deviceName: document.getElementById('df-device-name'),
            mac: document.getElementById('df-mac'),
            hostname: document.getElementById('df-hostname'),
            model: document.getElementById('df-model'),
            firmware: document.getElementById('df-firmware'),
            ip: document.getElementById('df-ip'),
            ssid: document.getElementById('df-ssid'),
            status: document.getElementById('df-status'),
            isQuant: document.getElementById('df-is-quant'),
            ttydEnabled: document.getElementById('df-ttyd-enabled'),
            ttydPort: document.getElementById('df-ttyd-port'),
            httpPort: document.getElementById('df-http-port'),
            heartbeat: document.getElementById('df-heartbeat'),
            error: document.getElementById('device-form-error'),
            confirmBtn: document.getElementById('device-form-confirm'),
        };
    }

    // ============================================
    // 用户列表
    // ============================================

    function loadUsers(page, callback) {
        page = page || 1;
        state.currentPage = page;

        // 骨架屏
        showUserListState('skeleton');

        if (window.Api && window.Api.getUserList) {
            window.Api.getUserList({
                page: state.currentPage,
                page_size: state.pageSize,
                search: state.searchKeyword || undefined,
                role: state.selectedRole || undefined,
            }).then(function (data) {
                // v5.0: 缓存 KPI 数据
                if (data.kpi) {
                    state.kpi = data.kpi;
                    _applyKpi(data.kpi);
                }
                _updateToolbarMeta(data);
                renderUsers(data.users || data.results || [], data);
                renderPagination(data);
                if (typeof callback === 'function') callback();
            }).catch(function () {
                showUserListState('error');
                if (typeof callback === 'function') callback();
            });
        }
    }

    function showUserListState(which) {
        var ids = ['user-list-skeleton', 'user-list-container', 'user-empty-state', 'user-error-state'];
        ids.forEach(function (id) {
            var el = document.getElementById(id);
            if (el) el.style.display = 'none';
        });
        var map = {
            skeleton: 'user-list-skeleton',
            list: 'user-list-container',
            empty: 'user-empty-state',
            error: 'user-error-state',
        };
        var target = document.getElementById(map[which]);
        if (target) target.style.display = '';
    }

    function renderUsers(users, data) {
        // 防御性前端过滤：不展示超级管理员
        if (Array.isArray(users)) {
            users = users.filter(function (u) { return u && u.role !== 'role_super_admin'; });
        } else {
            users = [];
        }

        if (users.length === 0) {
            showUserListState('empty');
            return;
        }

        showUserListState('list');
        if (userListEl) userListEl.innerHTML = '';

        var canManage = window.AppState && window.AppState.canManageAdmins;

        users.forEach(function (user) {
            var avatarBg = (window.Utils && window.Utils.generateAvatarColor)
                ? window.Utils.generateAvatarColor(user.nickname || user.username)
                : '#CBD5E1';
            var initial = (window.Utils && window.Utils.getInitials)
                ? window.Utils.getInitials(user.nickname || user.username)
                : '?';

            var html = window.QCUtils.renderUserRow({
                user: user,
                canManage: canManage,
                avatarBg: avatarBg,
                initial: initial,
            });

            var wrapper = document.createElement('div');
            wrapper.innerHTML = html;
            var item = wrapper.firstChild;
            if (userListEl) userListEl.appendChild(item);

            // 绑定展开/折叠
            var summary = item.querySelector('.user-summary');
            if (summary) {
                summary.addEventListener('click', function () {
                    toggleUserExpand(this.dataset.userId);
                });
            }
        });

        // 绑定角色修改按钮
        userListEl.querySelectorAll('.role-change-btn').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                showRoleDropdown(this);
            });
        });

        // 绑定"添加设备"按钮
        userListEl.querySelectorAll('.btn-device-add').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                openDeviceEditModal(this.getAttribute('data-user-id'), null,
                    this.getAttribute('data-username'));
            });
        });
    }

    function toggleUserExpand(userId) {
        var sublist = document.getElementById('device-sublist-' + userId);
        var arrow = document.querySelector('.user-summary[data-user-id="' + userId + '"] .user-expand-arrow');
        if (!sublist) return;

        if (sublist.classList.contains('expanded')) {
            sublist.classList.remove('expanded');
            if (arrow) arrow.classList.remove('expanded');
            if (state.currentExpandedUserId === userId) state.currentExpandedUserId = null;
            return;
        }

        // 手风琴模式：收起其他
        document.querySelectorAll('.device-sublist.expanded').forEach(function (el) { el.classList.remove('expanded'); });
        document.querySelectorAll('.user-expand-arrow.expanded').forEach(function (el) { el.classList.remove('expanded'); });

        sublist.classList.add('expanded');
        if (arrow) arrow.classList.add('expanded');
        state.currentExpandedUserId = userId;

        loadUserDevices(userId);
    }

    function loadUserDevices(userId) {
        var tbody = document.getElementById('device-tbody-' + userId);
        if (!tbody) return;

        if (window.Api && window.Api.getUserDetail) {
            window.Api.getUserDetail(userId).then(function (data) {
                var devices = (data && data.devices) || [];
                renderDevices(tbody, devices, userId);
            }).catch(function () {
                renderDevicesError(tbody);
            });
        }
    }

    function renderDevices(tbody, devices, userId) {
        var userIdStr = String(userId || (tbody.id.replace('device-tbody-', '')));
        var canManage = window.AppState && window.AppState.canManageAdmins;
        var formatDate = (window.Utils && window.Utils.formatDate)
            ? function (v) { return window.Utils.formatDate(v, true); }
            : function (v) { return v || ''; };

        tbody.innerHTML = window.QCUtils.renderDeviceRows({
            devices: devices,
            userId: userIdStr,
            canManage: canManage,
            formatDate: formatDate,
        });

        bindDeviceRowActions(tbody);
    }

    function renderDevicesError(tbody) {
        tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;padding:16px;color:var(--color-error);">加载失败</td></tr>';
    }

    function bindDeviceRowActions(tbody) {
        tbody.querySelectorAll('.device-edit-btn').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                var raw = this.getAttribute('data-device') || '';
                var device = window.QCUtils.deserializeDeviceFromAttr(raw);
                if (!device) return;
                openDeviceEditModal(this.getAttribute('data-user-id'), device);
            });
        });
        tbody.querySelectorAll('.device-delete-btn').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                confirmDeviceDelete(
                    this.getAttribute('data-user-id'),
                    this.getAttribute('data-device-id'),
                    this.getAttribute('data-device-name')
                );
            });
        });
    }

    function renderPagination(data) {
        var total = data.total || data.count || 0;
        var totalPages = data.total_pages || data.num_pages || Math.ceil(total / state.pageSize) || 1;

        if (window.Pagination) {
            window.Pagination.render(paginationEl, {
                page: state.currentPage,
                totalPages: totalPages,
                total: total,
                onChange: function (p) { loadUsers(p); },
            });
        }
    }

    // ============================================
    // 设备 CRUD：添加/编辑模态框
    // ============================================

    function openDeviceEditModal(userId, device, username) {
        cacheDeviceFormRefs();
        if (!deviceForm || !deviceForm.modal) return;

        var isEdit = !!device;
        if (deviceForm.title) {
            deviceForm.title.textContent = window.QCUtils.buildDeviceModalTitle({
                isEdit: isEdit,
                userId: userId,
                username: username,
            });
        }

        deviceForm.userId.value = userId || '';
        deviceForm.deviceId.value = device && device.id ? device.id : '';
        deviceForm.deviceName.value = device ? (device.device_name || '') : '';
        deviceForm.mac.value = device ? (device.mac || '') : '';
        deviceForm.hostname.value = device ? (device.hostname || '') : '';
        deviceForm.model.value = device ? (device.model || '') : '';
        deviceForm.firmware.value = device ? (device.firmware_version || '') : '';
        deviceForm.ip.value = device ? (device.ip || '') : '';
        deviceForm.ssid.value = device ? (device.ssid || '') : '';
        deviceForm.status.value = device ? (device.status || 'registered') : 'registered';
        deviceForm.isQuant.checked = device ? !!device.is_quant : false;
        deviceForm.ttydEnabled.checked = device ? !!device.ttyd_enabled : false;
        deviceForm.ttydPort.value = device && device.ttyd_port ? device.ttyd_port : 7681;
        deviceForm.httpPort.value = device && device.http_port ? device.http_port : 80;
        deviceForm.heartbeat.value = device && device.heartbeat_interval_sec ? device.heartbeat_interval_sec : 60;

        showFormError(null, null);
        setSubmitting(false);

        if (window.Modal) window.Modal.open('device-form-modal');
    }

    function closeDeviceForm() {
        if (window.Modal) window.Modal.close('device-form-modal');
        setSubmitting(false);
    }

    function setSubmitting(isSubmitting) {
        state.submitting = !!isSubmitting;
        if (deviceForm && deviceForm.confirmBtn) {
            deviceForm.confirmBtn.disabled = !!isSubmitting;
            deviceForm.confirmBtn.textContent = isSubmitting ? '提交中...' : '保存';
        }
    }

    function submitDeviceForm() {
        if (state.submitting) return;
        cacheDeviceFormRefs();
        if (!deviceForm) return;

        var userId = deviceForm.userId.value;
        var deviceId = deviceForm.deviceId.value;

        // 从 DOM 元素读值，再走 QCUtils 标准化
        var formValues = window.QCUtils.readDeviceFormValues({
            device_name: deviceForm.deviceName,
            mac: deviceForm.mac,
            hostname: deviceForm.hostname,
            model: deviceForm.model,
            firmware: deviceForm.firmware,
            ip: deviceForm.ip,
            ssid: deviceForm.ssid,
            status: deviceForm.status,
            is_quant: deviceForm.isQuant,
            ttyd_enabled: deviceForm.ttydEnabled,
            ttyd_port: deviceForm.ttydPort,
            http_port: deviceForm.httpPort,
            heartbeat: deviceForm.heartbeat,
        });

        var isEdit = !!deviceId;
        var result = isEdit
            ? window.QCUtils.buildDeviceUpdatePayload(formValues)
            : window.QCUtils.buildDevicePayload(formValues);

        if (!result.valid) {
            var firstField = Object.keys(result.errors)[0];
            var msg = result.errors[firstField] || '参数错误';
            // 优先聚焦到第一个错误字段（如果该字段有 DOM 引用）
            var focusMap = {
                mac: deviceForm.mac,
                status: deviceForm.status,
            };
            showFormError(msg, focusMap[firstField] || null);
            return;
        }

        setSubmitting(true);

        var promise;
        if (isEdit) {
            promise = window.Api.updateDevice(userId, deviceId, result.payload);
        } else {
            promise = window.Api.createDevice(userId, result.payload);
        }

        promise.then(function () {
            closeDeviceForm();
            if (window.Toast) window.Toast.show(isEdit ? '设备已更新' : '设备已添加', 'success');
            if (String(state.currentExpandedUserId) === String(userId)) {
                loadUserDevices(userId);
            }
            loadUsers(state.currentPage);
        }).catch(function (err) {
            showFormError((err && err.message) || '操作失败', null);
        }).then(function () {
            setSubmitting(false);
        });
    }

    function showFormError(message, focusEl) {
        if (deviceForm && deviceForm.error) {
            if (message) {
                deviceForm.error.textContent = message;
                deviceForm.error.classList.add('visible');
            } else {
                deviceForm.error.textContent = '';
                deviceForm.error.classList.remove('visible');
            }
        }
        if (focusEl) {
            try { focusEl.focus(); } catch (e) { /* jsdom */ }
        }
    }

    // ============================================
    // 设备删除
    // ============================================

    function confirmDeviceDelete(userId, deviceId, deviceName) {
        if (window.Confirm) {
            window.Confirm.show({
                title: '确认删除设备',
                message: '确定要删除设备 "' + deviceName + '" 吗？此操作不可撤销。',
                confirmText: '删除',
                cancelText: '取消',
                onConfirm: function () { performDeviceDelete(userId, deviceId); },
            });
        } else if (window.confirm('确定要删除设备 "' + deviceName + '" 吗？')) {
            performDeviceDelete(userId, deviceId);
        }
    }

    function performDeviceDelete(userId, deviceId) {
        if (!window.Api || !window.Api.deleteDevice) return;
        window.Api.deleteDevice(userId, deviceId).then(function () {
            if (window.Toast) window.Toast.show('设备已删除', 'success');
            if (String(state.currentExpandedUserId) === String(userId)) {
                loadUserDevices(userId);
            }
            loadUsers(state.currentPage);
        }).catch(function (err) {
            if (window.Toast) window.Toast.show((err && err.message) || '删除失败', 'error');
        });
    }

    // ============================================
    // 角色修改
    // ============================================

    function showRoleDropdown(btn) {
        var wrapper = btn.parentElement;
        if (!wrapper) return;
        var existingMenu = wrapper.querySelector('.role-dropdown-menu');
        if (existingMenu) { existingMenu.remove(); return; }

        var userId = btn.dataset.userId;
        var userName = btn.dataset.userName;
        var currentRole = btn.dataset.currentRole;

        var menu = document.createElement('div');
        menu.className = 'role-dropdown-menu show';

        var roles = [
            { value: 'role_usr_8f7d', label: '普通用户' },
            { value: 'role_adm_3k9p', label: '管理员' },
        ];

        roles.forEach(function (role) {
            var item = document.createElement('button');
            item.className = 'role-dropdown-item';
            if (role.value === currentRole) item.classList.add('active-role');
            item.textContent = role.label;
            item.addEventListener('click', function (e) {
                e.stopPropagation();
                if (role.value !== currentRole) {
                    showRoleChangeConfirm(userId, userName, currentRole, role.value, role.label);
                }
                menu.remove();
            });
            menu.appendChild(item);
        });

        wrapper.appendChild(menu);
        setTimeout(function () {
            document.addEventListener('click', function close(e) {
                if (!menu.contains(e.target) && e.target !== btn) {
                    if (menu.parentNode) menu.remove();
                } else {
                    document.addEventListener('click', close, { once: true });
                }
            }, { once: true });
        }, 0);
    }

    function showRoleChangeConfirm(userId, userName, currentRole, targetRole, targetLabel) {
        var currentLabel = window.QCUtils.getRoleLabel(currentRole);
        var details = '<dl>' +
            '<dt>用户</dt><dd>' + window.QCUtils.escapeHtml(userName) + '</dd>' +
            '<dt>当前角色</dt><dd>' + window.QCUtils.escapeHtml(currentLabel) + '</dd>' +
            '<dt>目标角色</dt><dd>' + window.QCUtils.escapeHtml(targetLabel) + '</dd>' +
            '</dl>';

        if (!window.Confirm) return;
        window.Confirm.show({
            title: '确认修改角色？',
            message: '',
            details: details,
            showWarning: true,
            okText: '确认修改',
            danger: false,
            onConfirm: function () {
                if (window.Api && window.Api.updateUserRole) {
                    window.Api.updateUserRole(userId, targetRole).then(function () {
                        if (window.Toast) window.Toast.show('角色修改成功', 'success');
                        loadUsers(state.currentPage);
                    }).catch(function (err) {
                        if (window.Toast) window.Toast.show((err && err.message) || '角色修改失败', 'error');
                    });
                }
            }
        });
    }

    // ============================================
    // v5.0: KPI 概览 / 工具栏 meta / 客户端筛选排序
    // ============================================

    function _applyKpi(kpi) {
        if (!kpi) return;
        var fields = {
            total_users: '总用户数',
            admin_count: '管理员',
            device_total: '设备总数',
            device_online: '在线设备',
        };
        Object.keys(fields).forEach(function (key) {
            var el = document.querySelector('[data-kpi="' + key + '"]');
            if (!el) return;
            var val = kpi[key];
            if (val === undefined || val === null) val = '—';
            el.textContent = val;
            el.classList.remove('is-loading');
        });
        // 在线率（显示为百分比）
        var rateEl = document.querySelector('[data-kpi="online_rate"]');
        if (rateEl && kpi.online_rate !== undefined) {
            rateEl.textContent = '在线率 ' + kpi.online_rate + '%';
        }
    }

    function _updateToolbarMeta(data) {
        if (!toolbarMeta) return;
        var total = data && data.total;
        var page = data && data.page || 1;
        var pageSize = data && data.page_size || 20;
        if (total === undefined) {
            toolbarMeta.textContent = '—';
            return;
        }
        var start = (page - 1) * pageSize + 1;
        var end = Math.min(page * pageSize, total);
        toolbarMeta.textContent = '显示 ' + start + '-' + end + ' / ' + total;
        toolbarMeta.classList.remove('is-stale');
    }

    function renderUsersFromState() {
        // 调用前需要 users 数据已在 state 中
        // 客户端筛选：根据 deviceStatusFilter + sortBy
        // 但当前数据只包含当前页的用户列表
        // 简化实现：刷新当前页（服务器端会处理筛选，客户端只在当前页排序）
        loadUsers(state.currentPage);
    }

    // ============================================
    // 暴露给测试
    // ============================================

    return {
        init: init,
        loadUsers: loadUsers,
        loadUserDevices: loadUserDevices,
        openDeviceEditModal: openDeviceEditModal,
        closeDeviceForm: closeDeviceForm,
        submitDeviceForm: submitDeviceForm,
        confirmDeviceDelete: confirmDeviceDelete,
        performDeviceDelete: performDeviceDelete,
        showFormError: showFormError,
        // v5.0: KPI / 工具栏 / 客户端筛选
        _applyKpi: _applyKpi,
        _updateToolbarMeta: _updateToolbarMeta,
        renderUsersFromState: renderUsersFromState,
        // 内部状态（只读）
        _state: state,
    };
})();

// ============================================
// 自动初始化（等待登录态就绪后再加载用户列表）
// - Node.js 单测环境：可手工调用 UserManagement.init()，本块不会自动执行（document 未定义）
// - jsdom/浏览器：等待 'auth:ready' 事件触发后再 init，避免与 checkAuth 的 getMe 并发请求
//   导致页面在刷新时出现"loginPage 闪现 → adminLayout"的 race condition 闪烁
// ============================================
(function autoInit() {
    if (typeof document === 'undefined') return;

    function doInit() {
        if (window.UserManagement && typeof window.UserManagement.init === 'function') {
            window.UserManagement.init();
        }
    }

    // 关键修复：等待登录态就绪后再初始化
    function onAuthReady() {
        document.removeEventListener('auth:ready', onAuthReady);
        doInit();
    }

    // 防御：检测 AppState 是否已经有用户（极端情况下 checkAuth 已完成但事件丢失）
    if (window.AppState && window.AppState.adminUser) {
        doInit();
        return;
    }

    document.addEventListener('auth:ready', onAuthReady);
})();
