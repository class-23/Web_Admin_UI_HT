/**
 * 用户管理页面逻辑模块
 */
window.UserManagement = (function () {
    'use strict';

    var state = {
        page: 1,
        pageSize: 20,
        search: '',
        role: '',
        total: 0,
        totalPages: 0,
        expandedUserId: null
    };

    /**
     * 初始化用户管理页面
     */
    function init() {
        loadUserList();
        bindEvents();
    }

    /**
     * 绑定事件
     */
    function bindEvents() {
        // 搜索框防抖
        var searchInput = document.getElementById('user-search');
        if (searchInput) {
            searchInput.addEventListener('input', window.Utils.debounce(function () {
                state.search = searchInput.value.trim();
                state.page = 1;
                loadUserList();
            }, 300));
        }

        // 角色筛选
        var roleFilter = document.getElementById('user-role-filter');
        if (roleFilter) {
            roleFilter.addEventListener('change', function () {
                state.role = roleFilter.value;
                state.page = 1;
                loadUserList();
            });
        }
    }

    /**
     * 加载用户列表
     */
    function loadUserList() {
        var container = document.getElementById('user-list-container');
        var skeleton = document.getElementById('user-list-skeleton');
        var paginationContainer = document.getElementById('user-pagination');

        // 显示骨架屏
        if (skeleton) skeleton.style.display = '';
        if (container) container.innerHTML = '';

        window.Api.getUserList({
            page: state.page,
            page_size: state.pageSize,
            search: state.search || undefined,
            role: state.role || undefined
        }).then(function (data) {
            // 隐藏骨架屏
            if (skeleton) skeleton.style.display = 'none';

            var users = data.users || [];
            state.total = data.total || 0;
            state.totalPages = data.total_pages || 1;

            if (users.length === 0) {
                if (container) {
                    container.innerHTML =
                        '<div style="text-align:center;padding:48px 0;color:#64748B;font-size:14px;">暂无用户数据</div>';
                }
            } else {
                renderUserList(container, users);
            }

            // 渲染分页
            if (paginationContainer) {
                window.Pagination.render(paginationContainer, {
                    page: state.page,
                    totalPages: state.totalPages,
                    total: state.total
                }, function (newPage) {
                    state.page = newPage;
                    loadUserList();
                });
            }
        }).catch(function () {
            if (skeleton) skeleton.style.display = 'none';
            if (container) {
                container.innerHTML =
                    '<div style="text-align:center;padding:48px 0;">' +
                    '<p style="color:#64748B;font-size:14px;margin:0 0 12px;">数据加载失败</p>' +
                    '<button onclick="window.UserManagement.loadUserList()" style="padding:8px 20px;background:#0891B2;color:#fff;border:none;border-radius:6px;font-size:14px;cursor:pointer;">重新加载</button>' +
                    '</div>';
            }
        });
    }

    /**
     * 渲染用户列表
     */
    function renderUserList(container, users) {
        if (!container) return;
        container.innerHTML = '';

        var adminUser = window.AppState && window.AppState.adminUser;
        var canManageAdmins = adminUser && adminUser.can_manage_admins;

        users.forEach(function (user) {
            var userEl = document.createElement('div');
            userEl.className = 'user-item';
            userEl.style.cssText =
                'border-bottom: 1px solid #E2E8F0; padding: 16px 20px; transition: background-color 150ms ease; cursor: pointer;';
            userEl.setAttribute('data-user-id', user.id);

            var initials = window.Utils.getInitials(user.username);
            var avatarColor = window.Utils.generateAvatarColor(user.username);
            var maskedPhone = window.Utils.maskPhone(user.phone);
            var roleLabel = window.Auth.getRoleLabel(user.role);
            var roleClass = window.Auth.getRoleClass(user.role);
            var isExpanded = state.expandedUserId === user.id;

            var deviceCount = (user.devices && user.devices.length) || 0;

            var roleBadgeHtml =
                '<span class="role-badge ' + roleClass + '" style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:500;">' +
                roleLabel + '</span>';

            var adminActionHtml = '';
            if (canManageAdmins && user.role !== 'role_super_admin') {
                adminActionHtml =
                    '<button class="btn-change-role" data-user-id="' + user.id + '" data-username="' + user.username + '" data-current-role="' + user.role + '" style="padding:4px 12px;background:transparent;border:1px solid #E2E8F0;border-radius:6px;font-size:12px;color:#64748B;cursor:pointer;transition:all 150ms ease;">修改角色</button>';
            }

            userEl.innerHTML =
                '<div style="display:flex;align-items:center;gap:12px;">' +
                '<span class="expand-arrow" style="font-size:12px;color:#64748B;transition:transform 200ms ease;flex-shrink:0;">' +
                (isExpanded ? '&#9660;' : '&#9654;') +
                '</span>' +
                '<div style="width:40px;height:40px;border-radius:50%;background-color:' + avatarColor + ';display:flex;align-items:center;justify-content:center;color:#fff;font-size:16px;font-weight:600;flex-shrink:0;">' +
                initials + '</div>' +
                '<div style="flex:1;min-width:0;">' +
                '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">' +
                '<span style="font-size:14px;font-weight:600;color:#1E293B;">' + user.username + '</span>' +
                '<span style="font-size:12px;color:#64748B;">' + maskedPhone + '</span>' +
                roleBadgeHtml +
                '</div>' +
                '<div style="font-size:12px;color:#64748B;margin-top:4px;">' + deviceCount + ' 台设备</div>' +
                '</div>' +
                '<div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">' +
                adminActionHtml +
                '<button class="btn-toggle-devices" style="padding:4px 12px;background:transparent;border:1px solid #E2E8F0;border-radius:6px;font-size:12px;color:#64748B;cursor:pointer;transition:all 150ms ease;">' +
                (isExpanded ? '收起设备 ▲' : '展开设备 ▼') +
                '</button>' +
                '</div>' +
                '</div>' +
                '<div class="device-sublist" style="max-height:' + (isExpanded ? '600px' : '0') + ';overflow:hidden;transition:max-height 300ms ease;margin-top:' + (isExpanded ? '12px' : '0') + ';">' +
                '<div style="padding-top:12px;border-top:1px solid #E2E8F0;"></div>' +
                '</div>';

            container.appendChild(userEl);

            // 绑定展开/折叠事件
            var toggleBtn = userEl.querySelector('.btn-toggle-devices');
            var expandArrow = userEl.querySelector('.expand-arrow');
            var sublist = userEl.querySelector('.device-sublist');

            toggleBtn.addEventListener('click', function (e) {
                e.stopPropagation();
                toggleDeviceList(user.id, userEl, sublist, toggleBtn, expandArrow, user.devices);
            });

            // 绑定角色修改按钮事件
            var roleBtn = userEl.querySelector('.btn-change-role');
            if (roleBtn) {
                roleBtn.addEventListener('click', function (e) {
                    e.stopPropagation();
                    var uid = roleBtn.getAttribute('data-user-id');
                    var uname = roleBtn.getAttribute('data-username');
                    var currentRole = roleBtn.getAttribute('data-current-role');
                    if (window.AdminManagement) {
                        window.AdminManagement.showRoleChangeDialog(uid, uname, currentRole);
                    }
                });
            }

            // 如果该用户已展开，渲染设备列表
            if (isExpanded && user.devices && user.devices.length > 0) {
                renderDeviceList(sublist, user.devices);
            }
        });
    }

    /**
     * 切换设备列表展开/折叠（手风琴模式）
     */
    function toggleDeviceList(userId, userEl, sublist, toggleBtn, expandArrow, devices) {
        var isExpanding = state.expandedUserId !== userId;

        // 折叠之前展开的
        if (isExpanding && state.expandedUserId !== null) {
            var prevUserEl = document.querySelector('.user-item[data-user-id="' + state.expandedUserId + '"]');
            if (prevUserEl) {
                var prevSublist = prevUserEl.querySelector('.device-sublist');
                var prevToggleBtn = prevUserEl.querySelector('.btn-toggle-devices');
                var prevArrow = prevUserEl.querySelector('.expand-arrow');
                if (prevSublist) {
                    prevSublist.style.maxHeight = '0';
                    prevSublist.style.marginTop = '0';
                }
                if (prevToggleBtn) prevToggleBtn.textContent = '展开设备 ▼';
                if (prevArrow) prevArrow.innerHTML = '&#9654;';
            }
        }

        if (isExpanding) {
            state.expandedUserId = userId;
            expandArrow.innerHTML = '&#9660;';
            toggleBtn.textContent = '收起设备 ▲';
            sublist.style.marginTop = '12px';

            // 渲染设备列表
            if (devices && devices.length > 0) {
                renderDeviceList(sublist, devices);
            } else {
                // 如果设备数据为空，请求 API
                window.Api.getUserDetail(userId).then(function (data) {
                    var deviceList = data.devices || [];
                    renderDeviceList(sublist, deviceList);
                }).catch(function () {
                    sublist.innerHTML = '<div style="padding:12px;text-align:center;color:#64748B;font-size:13px;">设备信息加载失败</div>';
                });
            }

            sublist.style.maxHeight = '600px';
        } else {
            state.expandedUserId = null;
            expandArrow.innerHTML = '&#9654;';
            toggleBtn.textContent = '展开设备 ▼';
            sublist.style.maxHeight = '0';
            sublist.style.marginTop = '0';
        }
    }

    /**
     * 渲染设备列表
     */
    function renderDeviceList(container, devices) {
        if (!container) return;
        if (!devices || devices.length === 0) {
            container.innerHTML = '<div style="padding:12px;text-align:center;color:#64748B;font-size:13px;">暂无设备</div>';
            return;
        }

        // 设备表格
        var tableHtml =
            '<div style="overflow-x:auto;">' +
            '<table style="width:100%;border-collapse:collapse;font-size:13px;">' +
            '<thead>' +
            '<tr style="background:#F8FAFC;">' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">设备名称</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">MAC 地址</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">设备型号</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">固件版本</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">状态</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">注册时间</th>' +
            '<th style="padding:8px 12px;text-align:left;color:#64748B;font-weight:500;border-bottom:1px solid #E2E8F0;">最近在线</th>' +
            '</tr>' +
            '</thead>' +
            '<tbody>';

        for (var i = 0; i < devices.length; i++) {
            var d = devices[i];
            var statusClass = window.Auth.getDeviceStatusClass(d.status);
            // 设备状态使用后端返回的 status_label
            var statusLabel = d.status_label || window.Auth.DEVICE_STATUS_LABELS[d.status] || d.status || '未知';
            var statusColors = {
                'online': '#22C55E',
                'offline': '#EF4444',
                'registered': '#3B82F6',
                'unknown': '#F59E0B'
            };
            var dotColor = statusColors[d.status] || '#CBD5E1';

            tableHtml +=
                '<tr style="transition:background-color 150ms ease;" onmouseover="this.style.backgroundColor=\'#ECFEFF\'" onmouseout="this.style.backgroundColor=\'\'">' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#334155;">' + (d.device_name || d.hostname || '-') + '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#64748B;font-family:monospace;font-size:12px;">' + (d.mac || '-') + '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#334155;">' + (d.model || '-') + '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#334155;">' + (d.firmware_version || '-') + '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#334155;">' +
                '<span style="display:inline-flex;align-items:center;gap:6px;">' +
                '<span style="width:8px;height:8px;border-radius:50%;background-color:' + dotColor + ';display:inline-block;"></span>' +
                statusLabel +
                '</span>' +
                '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#64748B;font-size:12px;">' + window.Utils.formatDate(d.first_seen_at) + '</td>' +
                '<td style="padding:8px 12px;border-bottom:1px solid #F1F5F9;color:#64748B;font-size:12px;">' + window.Utils.formatDate(d.last_seen_at) + '</td>' +
                '</tr>';
        }

        tableHtml += '</tbody></table></div>';
        container.innerHTML = tableHtml;
    }

    return {
        init: init,
        loadUserList: loadUserList
    };
})();

// ============================================
// 自动初始化（等待登录状态就绪后再加载用户列表）
// - Node.js 鍗曟祴鐜锛氬彲鎵嬪伐璋冪敤 UserManagement.init()锛屾湰鍧椾笉浼氳嚜鍔墽琛岋紙document 鏈畾涔夛級
// - jsdom/浏览器：等待 'auth:ready' 事件触发后再 init，避免与 checkAuth 的 getMe 并发请求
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

    // 防御：检测 AppState 是否已经有用户（极端情况下 checkAuth 已完成但事件丢失）
    if (window.AppState && window.AppState.adminUser) {
        doInit();
        return;
    }

    document.addEventListener('auth:ready', onAuthReady);
})();
