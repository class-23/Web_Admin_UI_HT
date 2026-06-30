/**
 * 管理员账号管理逻辑模块
 * 超级管理员专用的角色修改功能
 */
window.AdminManagement = (function () {
    'use strict';

    // 所有可选角色（排除超级管理员）
    var ROLE_OPTIONS = [
        { value: 'role_usr_8f7d', label: '普通用户' },
        { value: 'role_adm_3k9p', label: '管理员' }
    ];

    /**
     * 显示角色修改确认对话框
     * @param {number|string} userId - 用户 ID
     * @param {string} username - 用户名
     * @param {string} currentRole - 当前角色代码
     */
    function showRoleChangeDialog(userId, username, currentRole) {
        var currentLabel = window.Auth.getRoleLabel(currentRole);

        // 构建角色选择下拉菜单
        var optionsHtml = '';
        for (var i = 0; i < ROLE_OPTIONS.length; i++) {
            var opt = ROLE_OPTIONS[i];
            var selected = opt.value === currentRole;
            var disabled = opt.value === currentRole ? ' disabled' : '';
            var disabledStyle = opt.value === currentRole ? ' color:#CBD5E1;' : '';
            optionsHtml += '<option value="' + opt.value + '"' + disabled + (selected ? ' selected' : '') + ' style="' + disabledStyle + '">' +
                opt.label + (selected ? ' ✓' : '') +
                '</option>';
        }

        var contentHtml =
            '<div style="margin-bottom:16px;">' +
            '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">' +
            '<span style="color:#64748B;font-size:13px;">用户：</span>' +
            '<span style="font-weight:500;color:#1E293B;">' + username + '</span>' +
            '</div>' +
            '<div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">' +
            '<span style="color:#64748B;font-size:13px;">当前角色：</span>' +
            '<span style="font-weight:500;color:#1E293B;">' + currentLabel + '</span>' +
            '</div>' +
            '<div style="margin-bottom:12px;">' +
            '<label style="display:block;color:#64748B;font-size:13px;margin-bottom:6px;">目标角色：</label>' +
            '<select id="role-select" style="width:100%;height:40px;padding:0 12px;border:1px solid #CBD5E1;border-radius:6px;font-size:14px;color:#1E293B;outline:none;transition:border-color 150ms ease;appearance:auto;">' +
            optionsHtml +
            '</select>' +
            '</div>' +
            '<div style="padding:10px 12px;background:#FFFBEB;border-radius:6px;font-size:12px;color:#92400E;">' +
            '⚠ 请注意：该操作将立即生效' +
            '</div>' +
            '</div>';

        window.Modal.show(
            '确认修改角色',
            contentHtml,
            '确认修改',
            '取消',
            function (closeModal) {
                var selectEl = document.getElementById('role-select');
                if (!selectEl) return;
                var targetRole = selectEl.value;
                if (targetRole === currentRole) {
                    window.Toast.show('目标角色与当前角色相同', 'warning');
                    return;
                }

                // 提交角色修改
                window.Api.updateUserRole(userId, targetRole).then(function () {
                    window.Toast.show('角色修改成功', 'success');
                    closeModal();
                    // 刷新用户列表
                    if (window.UserManagement) {
                        window.UserManagement.loadUserList();
                    }
                }).catch(function (err) {
                    // 错误已在 api.js 中统一处理
                });
            }
        );
    }

    return {
        showRoleChangeDialog: showRoleChangeDialog
    };
})();
