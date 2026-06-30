/**
 * 设备版本管理页面逻辑模块
 */
window.DeviceVersion = (function () {
    'use strict';

    var versions = [];

    /**
     * 初始化设备版本管理页面
     */
    function init() {
        loadVersionList();
        bindEvents();
    }

    /**
     * 绑定事件
     */
    function bindEvents() {
        // 添加版本按钮
        var addBtn = document.getElementById('btn-add-version');
        if (addBtn) {
            // 移除旧监听，防止重复绑定
            var newBtn = addBtn.cloneNode(true);
            addBtn.parentNode.replaceChild(newBtn, addBtn);
            newBtn.addEventListener('click', showAddVersionModal);
        }
    }

    /**
     * 加载版本列表
     */
    function loadVersionList() {
        var container = document.getElementById('version-list-container');
        var skeleton = document.getElementById('version-list-skeleton');

        if (skeleton) skeleton.style.display = '';
        if (container) container.innerHTML = '';

        window.Api.getVersionList().then(function (data) {
            if (skeleton) skeleton.style.display = 'none';

            versions = data || [];
            renderVersionList(container);
        }).catch(function () {
            if (skeleton) skeleton.style.display = 'none';
            if (container) {
                container.innerHTML =
                    '<div style="text-align:center;padding:48px 0;">' +
                    '<p style="color:#64748B;font-size:14px;margin:0 0 12px;">数据加载失败</p>' +
                    '<button onclick="window.DeviceVersion.loadVersionList()" style="padding:8px 20px;background:#0891B2;color:#fff;border:none;border-radius:6px;font-size:14px;cursor:pointer;">重新加载</button>' +
                    '</div>';
            }
        });
    }

    /**
     * 渲染版本列表表格
     */
    function renderVersionList(container) {
        if (!container) return;
        if (!versions || versions.length === 0) {
            container.innerHTML =
                '<div style="text-align:center;padding:48px 0;color:#64748B;font-size:14px;">暂无版本数据</div>';
            return;
        }

        var html =
            '<div style="overflow-x:auto;">' +
            '<table style="width:100%;border-collapse:collapse;font-size:14px;">' +
            '<thead>' +
            '<tr style="background:#F8FAFC;border-bottom:2px solid #E2E8F0;">' +
            '<th style="padding:12px 16px;text-align:left;color:#64748B;font-weight:500;font-size:13px;width:20%;">版本号</th>' +
            '<th style="padding:12px 16px;text-align:left;color:#64748B;font-weight:500;font-size:13px;width:60%;">版本链接</th>' +
            '<th style="padding:12px 16px;text-align:right;color:#64748B;font-weight:500;font-size:13px;width:20%;">操作</th>' +
            '</tr>' +
            '</thead>' +
            '<tbody>';

        for (var i = 0; i < versions.length; i++) {
            var v = versions[i];
            var versionDisplay = 'V' + (v.version || '');
            var isActive = v.is_active;
            var publishDisabled = isActive ? 'disabled' : '';
            var publishClass = isActive
                ? 'opacity:0.5;cursor:not-allowed;background:#E2E8F0;color:#64748B;'
                : 'background:transparent;color:#22C55E;border:1px solid #22C55E;cursor:pointer;';
            var publishText = isActive ? '已发布' : '发布';

            html +=
                '<tr class="version-row" style="transition:background-color 150ms ease;" ' +
                'onmouseover="this.style.backgroundColor=\'#ECFEFF\'" onmouseout="this.style.backgroundColor=\'\'">' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;">' +
                '<span style="font-weight:600;color:#1E293B;font-feature-settings:\'tnum\';">' + versionDisplay + '</span>' +
                '</td>' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;">' +
                '<a href="' + (v.url || '#') + '" target="_blank" style="color:#0891B2;text-decoration:none;font-size:14px;' +
                'display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:600px;" ' +
                'title="' + (v.url || '') + '">' + (v.url || '-') + '</a>' +
                '</td>' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;text-align:right;">' +
                '<button class="btn-publish" data-version-id="' + v.id + '" style="padding:6px 14px;border-radius:6px;font-size:13px;transition:all 150ms ease;margin-right:8px;' + publishClass + '" ' + publishDisabled + '>' + publishText + '</button>' +
                '<button class="btn-delete-version" data-version-id="' + v.id + '" data-version="' + v.version + '" style="padding:6px 14px;border:none;background:transparent;color:#EF4444;font-size:13px;cursor:pointer;transition:all 150ms ease;">删除</button>' +
                '</td>' +
                '</tr>';
        }

        html += '</tbody></table></div>';
        container.innerHTML = html;

        // 绑定发布按钮事件
        container.querySelectorAll('.btn-publish').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                var versionId = btn.getAttribute('data-version-id');
                publishVersion(versionId, btn);
            });
        });

        // 绑定删除按钮事件
        container.querySelectorAll('.btn-delete-version').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                var versionId = btn.getAttribute('data-version-id');
                var versionName = btn.getAttribute('data-version');
                deleteVersion(versionId, versionName);
            });
        });
    }

    /**
     * 显示添加版本模态框
     */
    function showAddVersionModal() {
        var contentHtml =
            '<div>' +
            '<div style="margin-bottom:16px;">' +
            '<label style="display:block;font-size:12px;color:#64748B;margin-bottom:6px;">版本号</label>' +
            '<div style="display:flex;align-items:center;border:1px solid #CBD5E1;border-radius:6px;transition:border-color 150ms ease;" id="version-input-wrapper">' +
            '<span style="padding:0 12px;color:#64748B;font-weight:600;font-size:14px;">V</span>' +
            '<input type="text" id="input-version" placeholder="1.0.0" style="flex:1;height:40px;border:none;outline:none;font-size:14px;color:#1E293B;padding-right:12px;background:transparent;" />' +
            '</div>' +
            '<p id="version-error" style="margin:4px 0 0;font-size:11px;color:#EF4444;display:none;">请输入正确的版本号格式，如 1.0.0</p>' +
            '</div>' +
            '<div style="margin-bottom:16px;">' +
            '<label style="display:block;font-size:12px;color:#64748B;margin-bottom:6px;">版本链接</label>' +
            '<input type="url" id="input-url" placeholder="https://..." style="width:100%;height:40px;padding:0 12px;border:1px solid #CBD5E1;border-radius:6px;font-size:14px;color:#1E293B;outline:none;transition:border-color 150ms ease;box-sizing:border-box;" />' +
            '<p id="url-error" style="margin:4px 0 0;font-size:11px;color:#EF4444;display:none;">请输入有效的版本链接</p>' +
            '</div>' +
            '</div>';

        window.Modal.show(
            '添加设备版本',
            contentHtml,
            '确定',
            '取消',
            function (closeModal) {
                var versionInput = document.getElementById('input-version');
                var urlInput = document.getElementById('input-url');
                var versionWrapper = document.getElementById('version-input-wrapper');
                var versionError = document.getElementById('version-error');
                var urlError = document.getElementById('url-error');

                // 校验
                var versionValid = validateVersion(versionInput.value);
                var urlValid = validateUrl(urlInput.value);

                if (!versionValid) {
                    versionWrapper.style.borderColor = '#EF4444';
                    versionError.style.display = '';
                } else {
                    versionWrapper.style.borderColor = '#CBD5E1';
                    versionError.style.display = 'none';
                }

                if (!urlValid) {
                    urlInput.style.borderColor = '#EF4444';
                    urlError.style.display = '';
                } else {
                    urlInput.style.borderColor = '#CBD5E1';
                    urlError.style.display = 'none';
                }

                if (!versionValid || !urlValid) return;

                // 提交
                window.Api.createVersion({
                    version: versionInput.value.trim(),
                    release_url: urlInput.value.trim()
                }).then(function () {
                    window.Toast.show('版本添加成功', 'success');
                    closeModal();
                    loadVersionList();
                }).catch(function () {
                    // 错误已在 api.js 中统一处理
                });
            }
        );

        // 绑定 blur 校验
        setTimeout(function () {
            var versionInput = document.getElementById('input-version');
            var urlInput = document.getElementById('input-url');

            if (versionInput) {
                versionInput.addEventListener('blur', function () {
                    var wrapper = document.getElementById('version-input-wrapper');
                    var error = document.getElementById('version-error');
                    if (!validateVersion(versionInput.value)) {
                        wrapper.style.borderColor = '#EF4444';
                        error.style.display = '';
                    } else {
                        wrapper.style.borderColor = '#CBD5E1';
                        error.style.display = 'none';
                    }
                });
            }

            if (urlInput) {
                urlInput.addEventListener('blur', function () {
                    var error = document.getElementById('url-error');
                    if (!validateUrl(urlInput.value)) {
                        urlInput.style.borderColor = '#EF4444';
                        error.style.display = '';
                    } else {
                        urlInput.style.borderColor = '#CBD5E1';
                        error.style.display = 'none';
                    }
                });
            }
        }, 100);
    }

    /**
     * 校验版本号（常规校验）
     */
    function validateVersion(version) {
        if (!version || !version.trim()) return false;
        var val = version.trim();
        if (val.length > 64) return false;
        return true;
    }

    /**
     * 校验 URL 格式（常规 URL 校验）
     */
    function validateUrl(url) {
        if (!url || !url.trim()) return false;
        try {
            new URL(url.trim());
            return true;
        } catch (e) {
            return false;
        }
    }

    /**
     * 发布版本
     */
    function publishVersion(versionId, btn) {
        if (btn.disabled) return;

        btn.disabled = true;
        btn.textContent = '发布中...';

        window.Api.updateVersion(versionId, { is_active: true }).then(function () {
            btn.textContent = '已发布';
            btn.style.cssText += 'opacity:0.5;cursor:not-allowed;background:#E2E8F0;color:#64748B;';
            btn.disabled = true;
            window.Toast.show('版本发布成功', 'success');
        }).catch(function () {
            btn.disabled = false;
            btn.textContent = '发布';
        });
    }

    /**
     * 删除版本
     */
    function deleteVersion(versionId, versionName) {
        var displayName = versionName ? 'V' + versionName : '该版本';
        window.ConfirmDialog.show(
            '确定要删除版本 ' + displayName + ' 吗？<br><span style="font-size:12px;color:#64748B;">此操作不可撤销</span>',
            function () {
                window.Api.deleteVersion(versionId).then(function () {
                    window.Toast.show('版本删除成功', 'success');
                    loadVersionList();
                }).catch(function () {
                    // 错误已在 api.js 中统一处理
                });
            },
            {
                title: '删除版本',
                confirmText: '删除',
                cancelText: '取消',
                danger: true
            }
        );
    }

    return {
        init: init,
        loadVersionList: loadVersionList
    };
})();
