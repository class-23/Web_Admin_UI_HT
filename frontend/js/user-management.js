/**
 * 鐢埛绠悊椤甸潰閫昏緫妯潡
 *
 * 鍔熻兘锛? *   - 鐢埛鍒楄锛堟悳绱?/ 瑙掕壊绛涢?/ 鍒嗛锛? *   - 鐢埛涓嬭澶囨墜椋庣惔灞曞紑
 *   - 璁惧鍒楄锛堟瘡鐢埛锛夛細鏌ョ湅 + 缂栬緫 + 鍒犻櫎 + 娣诲姞
 *   - 瑙掕壊淇敼锛堜粎瓒呯锛? *   - 璁惧妯佹锛堟坊鍔?/ 缂栬緫 / 琛崟楠岃瘉 / 鎻愪氦娴佺锛? *
 * 渚濊禆锛? *   - window.QCUtils锛氭墍鏈夌函鍑芥暟锛圚TML 杞箟 / MAC 鏍獙 / 鐘舵佹槧灏?/ 琛崟 payload 鏋勯?/ 琛?HTML 娓叉煋锛? *   - window.Api锛氭墍鏈?API 璋冪敤
 *   - window.Utils锛氶氱敤宸ュ叿锛堥槻鎶?/ 鏍煎紡鍖?/ 澶村儚鑹?/ 缂啓锛? *   - window.Modal / window.Toast / window.Confirm / window.Pagination
 *   - window.AppState.canManageAdmins锛氬綋鍓嶇鐞嗗憳鏉冮檺
 *
 * 绾潫锛? *   - 涓氬姟閫昏緫灏介噺璧?QCUtils 绾嚱鏁帮紝鍗曟祴鍙
 *   - 浠讳綍涓?DOM 浜や簰鐨勯儴鍒嗛兘鏆撮湶涓烘鍧楁柟娉曪紝鏂逛究 jsdom 娴嬭瘯
 */
window.UserManagement = (function () {
    'use strict';

    var state = {
        currentPage: 1,
        pageSize: 20,
        searchKeyword: '',
        selectedRole: '',
        deviceStatusFilter: '',     // v5.0: 鎸夎澶囩姸鎬佺瓫閫?        sortBy: 'created_desc',     // v5.0: 鎺掑簭鏂瑰紡
        currentExpandedUserId: null,
        submitting: false,  // 闃叉琛崟閲嶅鎻愪氦
        kpi: null,                  // v5.0: 鍚庣杩斿洖鐨?KPI 姒傝
    };

    var searchInput, searchClear, roleFilter, statusFilter, sortBySelect, refreshBtn, toolbarMeta;
    var userListEl, paginationEl;
    var deviceForm = null;   // 璁惧琛崟鍏冪礌寮曠敤缂撳瓨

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

        // v5.0: 璁惧鐘舵佺瓫閫?        if (statusFilter) {
            statusFilter.addEventListener('change', function () {
                state.deviceStatusFilter = this.value;
                state.currentPage = 1;
                renderUsersFromState();
            });
        }

        // v5.0: 鎺掑簭
        if (sortBySelect) {
            sortBySelect.addEventListener('change', function () {
                state.sortBy = this.value;
                renderUsersFromState();
            });
        }

        // v5.0: 鍒锋柊鎸夐挳
        if (refreshBtn) {
            refreshBtn.addEventListener('click', function () {
                var btn = this;
                btn.classList.add('spinning');
                state.currentPage = 1;
                loadUsers(1, function () {
                    // 鍔犺浇瀹屾垚鍚庣闄ゆ棆杞姩鐢?                    setTimeout(function () { btn.classList.remove('spinning'); }, 600);
                });
            });
        }

        // 缂撳瓨琛崟鍏冪礌寮曠敤锛坖sdom 娴嬭瘯鍙粫杩?modal.open锛?        cacheDeviceFormRefs();

        // 璁惧琛崟鎻愪氦
        var deviceFormConfirm = document.getElementById('device-form-confirm');
        if (deviceFormConfirm) {
            deviceFormConfirm.addEventListener('click', submitDeviceForm);
        }
        var deviceFormClose = document.getElementById('device-form-close');
        if (deviceFormClose) deviceFormClose.addEventListener('click', function () { closeDeviceForm(); });
        var deviceFormCancel = document.getElementById('device-form-cancel');
        if (deviceFormCancel) deviceFormCancel.addEventListener('click', function () { closeDeviceForm(); });

        // ESC 鍏抽棴妯佹
        var modal = document.getElementById('device-form-modal');
        if (modal) {
            modal.addEventListener('keydown', function (e) {
                if (e.key === 'Escape') closeDeviceForm();
            });
        }

        // 棣栨鍔犺浇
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
    // 鐢埛鍒楄
    // ============================================

    function loadUsers(page, callback) {
        page = page || 1;
        state.currentPage = page;

        // 楠灦灞?        showUserListState('skeleton');

        if (window.Api && window.Api.getUserList) {
            window.Api.getUserList({
                page: state.currentPage,
                page_size: state.pageSize,
                search: state.searchKeyword || undefined,
                role: state.selectedRole || undefined,
            }).then(function (data) {
                // v5.0: 缂撳瓨 KPI 鏁版嵁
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
        // 闃插尽鎬墠绔繃婊わ細涓嶅睍绀鸿秴绾鐞嗗憳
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

            // 缁戝畾灞曞紑/鎶樺彔
            var summary = item.querySelector('.user-summary');
            if (summary) {
                summary.addEventListener('click', function () {
                    toggleUserExpand(this.dataset.userId);
                });
            }
        });

        // 缁戝畾瑙掕壊淇敼鎸夐挳
        userListEl.querySelectorAll('.role-change-btn').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                showRoleDropdown(this);
            });
        });

        // 缁戝畾"娣诲姞璁惧"鎸夐挳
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

        // 鎵嬮鐞存寮忥細鏀惰捣鍏朵粬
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
        tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;padding:16px;color:var(--color-error);">鍔犺浇澶辫触</td></tr>';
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
    // 璁惧 CRUD锛氭坊鍔?缂栬緫妯佹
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
            deviceForm.confirmBtn.textContent = isSubmitting ? '鎻愪氦涓?..' : '淇濆瓨';
        }
    }

    function submitDeviceForm() {
        if (state.submitting) return;
        cacheDeviceFormRefs();
        if (!deviceForm) return;

        var userId = deviceForm.userId.value;
        var deviceId = deviceForm.deviceId.value;

        // 浠?DOM 鍏冪礌璇诲硷紝鍐嶈蛋 QCUtils 鏍囧噯鍖?        var formValues = window.QCUtils.readDeviceFormValues({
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
            var msg = result.errors[firstField] || '鍙傛暟閿欒';
            // 浼樺厛鑱氱劍鍒扮涓涓敊璇瓧娈碉紙濡傛灉璇ュ瓧娈垫湁 DOM 寮曠敤锛?            var focusMap = {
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
            if (window.Toast) window.Toast.show(isEdit ? '璁惧宸叉洿鏂' : '璁惧宸叉坊鍔', 'success');
            if (String(state.currentExpandedUserId) === String(userId)) {
                loadUserDevices(userId);
            }
            loadUsers(state.currentPage);
        }).catch(function (err) {
            showFormError((err && err.message) || '鎿嶄綔澶辫触', null);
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
    // 璁惧鍒犻櫎
    // ============================================

    function confirmDeviceDelete(userId, deviceId, deviceName) {
        if (window.Confirm) {
            window.Confirm.show({
                title: '纭鍒犻櫎璁惧',
                message: '纭畾瑕佸垹闄よ澶?"' + deviceName + '" 鍚楋紵姝ゆ搷浣滀笉鍙挙閿銆',
                confirmText: '鍒犻櫎',
                cancelText: '鍙栨秷',
                onConfirm: function () { performDeviceDelete(userId, deviceId); },
            });
        } else if (window.confirm('纭畾瑕佸垹闄よ澶?"' + deviceName + '" 鍚楋紵')) {
            performDeviceDelete(userId, deviceId);
        }
    }

    function performDeviceDelete(userId, deviceId) {
        if (!window.Api || !window.Api.deleteDevice) return;
        window.Api.deleteDevice(userId, deviceId).then(function () {
            if (window.Toast) window.Toast.show('璁惧宸插垹闄', 'success');
            if (String(state.currentExpandedUserId) === String(userId)) {
                loadUserDevices(userId);
            }
            loadUsers(state.currentPage);
        }).catch(function (err) {
            if (window.Toast) window.Toast.show((err && err.message) || '鍒犻櫎澶辫触', 'error');
        });
    }

    // ============================================
    // 瑙掕壊淇敼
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
            { value: 'role_usr_8f7d', label: '鏅氱敤鎴' },
            { value: 'role_adm_3k9p', label: '绠悊鍛' },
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
            '<dt>鐢埛</dt><dd>' + window.QCUtils.escapeHtml(userName) + '</dd>' +
            '<dt>褰撳墠瑙掕壊</dt><dd>' + window.QCUtils.escapeHtml(currentLabel) + '</dd>' +
            '<dt>鐩爣瑙掕壊</dt><dd>' + window.QCUtils.escapeHtml(targetLabel) + '</dd>' +
            '</dl>';

        if (!window.Confirm) return;
        window.Confirm.show({
            title: '纭淇敼瑙掕壊锛',
            message: '',
            details: details,
            showWarning: true,
            okText: '纭淇敼',
            danger: false,
            onConfirm: function () {
                if (window.Api && window.Api.updateUserRole) {
                    window.Api.updateUserRole(userId, targetRole).then(function () {
                        if (window.Toast) window.Toast.show('瑙掕壊淇敼鎴愬姛', 'success');
                        loadUsers(state.currentPage);
                    }).catch(function (err) {
                        if (window.Toast) window.Toast.show((err && err.message) || '瑙掕壊淇敼澶辫触', 'error');
                    });
                }
            }
        });
    }

    // ============================================
    // v5.0: KPI 姒傝 / 宸ュ叿鏍?meta / 瀹埛绔瓫閫夋帓搴?    // ============================================

    function _applyKpi(kpi) {
        if (!kpi) return;
        var fields = {
            total_users: '鎬荤敤鎴锋暟',
            admin_count: '绠悊鍛',
            device_total: '璁惧鎬绘暟',
            device_online: '鍦嚎璁惧',
        };
        Object.keys(fields).forEach(function (key) {
            var el = document.querySelector('[data-kpi="' + key + '"]');
            if (!el) return;
            var val = kpi[key];
            if (val === undefined || val === null) val = '鈥?;
            el.textContent = val;
            el.classList.remove('is-loading');
        });
        // 鍦嚎鐜囷紙鏄剧ず涓虹櫨鍒嗘瘮锛?        var rateEl = document.querySelector('[data-kpi="online_rate"]');
        if (rateEl && kpi.online_rate !== undefined) {
            rateEl.textContent = '鍦嚎鐜?' + kpi.online_rate + '%';
        }
    }

    function _updateToolbarMeta(data) {
        if (!toolbarMeta) return;
        var total = data && data.total;
        var page = data && data.page || 1;
        var pageSize = data && data.page_size || 20;
        if (total === undefined) {
            toolbarMeta.textContent = '鈥?;
            return;
        }
        var start = (page - 1) * pageSize + 1;
        var end = Math.min(page * pageSize, total);
        toolbarMeta.textContent = '鏄剧ず ' + start + '-' + end + ' / ' + total;
        toolbarMeta.classList.remove('is-stale');
    }

    function renderUsersFromState() {
        // 璋冪敤鍓嶉渶瑕?users 鏁版嵁宸插湪 state 涓?        // 瀹埛绔瓫閫夛細鏍规嵁 deviceStatusFilter + sortBy
        // 浣嗗綋鍓嶆暟鎹彧鍖呭惈褰撳墠椤电殑鐢埛鍒楄
        // 绠鍖栧疄鐜帮細鍒锋柊褰撳墠椤碉紙鏈嶅姟鍣浼氬鐞嗙瓫閫夛紝瀹埛绔彧鍦綋鍓嶉鎺掑簭锛?        loadUsers(state.currentPage);
    }

    // ============================================
    // 鏆撮湶缁欐祴璇?    // ============================================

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
        // v5.0: KPI / 宸ュ叿鏍?/ 瀹埛绔瓫閫?        _applyKpi: _applyKpi,
        _updateToolbarMeta: _updateToolbarMeta,
        renderUsersFromState: renderUsersFromState,
        // 鍐呴儴鐘舵侊紙鍙锛?        _state: state,
    };
})();

// ============================================
// 鑷姩鍒濆鍖栵紙绛夊緟鐧诲綍鎬佸氨缁悗鍐嶅姞杞界敤鎴峰垪琛級
// - Node.js 鍗曟祴鐜锛氬彲鎵嬪伐璋冪敤 UserManagement.init()锛屾湰鍧椾笉浼氳嚜鍔墽琛岋紙document 鏈畾涔夛級
// - jsdom/娴忚鍣細绛夊緟 'auth:ready' 浜嬩欢瑙彂鍚庡啀 init锛岄伩鍏嶄笌 checkAuth 鐨?getMe 骞跺彂璇锋眰
//   瀵艰嚧椤甸潰鍦埛鏂版椂鍑虹幇"loginPage 闂幇 鈫?adminLayout"鐨?race condition 闂儊
// ============================================
(function autoInit() {
    if (typeof document === 'undefined') return;

    function doInit() {
        if (window.UserManagement && typeof window.UserManagement.init === 'function') {
            window.UserManagement.init();
        }
    }

    // 鍏抽敭淇锛氱瓑寰呯櫥褰曟佸氨缁悗鍐嶅垵濮嬪寲
    function onAuthReady() {
        document.removeEventListener('auth:ready', onAuthReady);
        doInit();
    }

    // 闃插尽锛氭娴?AppState 鏄惁宸茬粡鏈夌敤鎴凤紙鏋佺鎯呭喌涓?checkAuth 宸插畬鎴愪絾浜嬩欢涓け锛?    if (window.AppState && window.AppState.adminUser) {
        doInit();
        return;
    }

    document.addEventListener('auth:ready', onAuthReady);
})();
