/**
 * 通用组件模块
 * 提供 Toast、Modal、ConfirmDialog、Pagination 等通用组件
 */
(function () {
    'use strict';

    // ==================== Toast 通知 ====================
    var Toast = {
        /**
         * 显示 Toast 通知
         * @param {string} message - 提示消息
         * @param {string} type - 类型：success/error/warning/info
         */
        show: function (message, type) {
            type = type || 'info';
            var container = document.getElementById('toast-container');
            if (!container) {
                container = document.createElement('div');
                container.id = 'toast-container';
                container.style.cssText =
                    'position: fixed; top: 24px; right: 24px; z-index: 9999; display: flex; flex-direction: column; gap: 8px; pointer-events: none;';
                document.body.appendChild(container);
            }

            var config = {
                success: { borderColor: '#22C55E', bgColor: '#F0FDF4', icon: '✓' },
                error: { borderColor: '#EF4444', bgColor: '#FEF2F2', icon: '✕' },
                warning: { borderColor: '#F59E0B', bgColor: '#FFFBEB', icon: '⚠' },
                info: { borderColor: '#3B82F6', bgColor: '#EFF6FF', icon: 'ℹ' }
            };
            var cfg = config[type] || config.info;

            var toast = document.createElement('div');
            toast.style.cssText =
                'display: flex; align-items: center; gap: 8px; padding: 12px 16px; ' +
                'background-color: ' + cfg.bgColor + '; border-left: 4px solid ' + cfg.borderColor + '; ' +
                'border-radius: 6px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); ' +
                'font-size: 14px; color: #334155; min-width: 280px; max-width: 420px; ' +
                'pointer-events: auto; transform: translateX(120%); transition: transform 300ms ease-out;';

            toast.innerHTML =
                '<span style="font-size:16px;color:' + cfg.borderColor + ';font-weight:600;flex-shrink:0;">' + cfg.icon + '</span>' +
                '<span style="flex:1;">' + message + '</span>';

            container.appendChild(toast);

            // 触发滑入动画
            requestAnimationFrame(function () {
                toast.style.transform = 'translateX(0)';
            });

            // 3秒后自动移除
            setTimeout(function () {
                toast.style.transform = 'translateX(120%)';
                toast.style.transition = 'transform 300ms ease-in, opacity 300ms ease-in';
                toast.style.opacity = '0';
                setTimeout(function () {
                    if (toast.parentNode) {
                        toast.parentNode.removeChild(toast);
                    }
                }, 300);
            }, 3000);
        }
    };
    window.Toast = Toast;

    // ==================== Modal 模态框 ====================
    var Modal = {
        overlay: null,
        modalEl: null,

        /**
         * 显示模态框
         * @param {string} title - 标题
         * @param {string} contentHtml - 内容 HTML
         * @param {string} confirmText - 确认按钮文字
         * @param {string} cancelText - 取消按钮文字
         * @param {Function} onConfirm - 确认回调
         */
        show: function (title, contentHtml, confirmText, cancelText, onConfirm) {
            this.close();

            var self = this;

            // 遮罩层
            var overlay = document.createElement('div');
            overlay.className = 'modal-overlay';
            overlay.style.cssText =
                'position: fixed; top: 0; left: 0; width: 100%; height: 100%; ' +
                'background-color: rgba(0,0,0,0.4); z-index: 9998; ' +
                'opacity: 0; transition: opacity 200ms ease; ' +
                'display: flex; align-items: center; justify-content: center;';
            document.body.appendChild(overlay);

            // 模态框
            var modal = document.createElement('div');
            modal.className = 'modal-box';
            modal.style.cssText =
                'background-color: #FFFFFF; border-radius: 12px; ' +
                'box-shadow: 0 4px 24px rgba(0,0,0,0.12); ' +
                'width: 480px; max-width: 90vw; max-height: 80vh; overflow-y: auto; ' +
                'opacity: 0; transform: scale(0.95); transition: opacity 200ms ease-out, transform 200ms ease-out;';

            var footerHtml = '';
            if (confirmText || cancelText) {
                var cancelBtnHtml = cancelText
                    ? '<button class="modal-btn modal-btn-cancel" style="padding:8px 20px;border:1px solid #E2E8F0;background:#fff;color:#334155;border-radius:6px;font-size:14px;cursor:pointer;transition:all 150ms ease;">' + cancelText + '</button>'
                    : '';
                var confirmBtnHtml = confirmText
                    ? '<button class="modal-btn modal-btn-confirm" style="padding:8px 20px;border:none;background:#0891B2;color:#fff;border-radius:6px;font-size:14px;font-weight:500;cursor:pointer;transition:all 150ms ease;">' + confirmText + '</button>'
                    : '';
                footerHtml =
                    '<div style="display:flex;justify-content:flex-end;gap:12px;padding:16px 24px;border-top:1px solid #E2E8F0;">' +
                    cancelBtnHtml + confirmBtnHtml +
                    '</div>';
            }

            modal.innerHTML =
                '<div style="display:flex;align-items:center;justify-content:space-between;padding:20px 24px 0;">' +
                '<h3 style="margin:0;font-size:18px;font-weight:600;color:#1E293B;">' + title + '</h3>' +
                '<button class="modal-close-btn" style="background:none;border:none;font-size:20px;color:#64748B;cursor:pointer;padding:4px;line-height:1;">&times;</button>' +
                '</div>' +
                '<div style="padding:16px 24px 20px;font-size:14px;color:#334155;">' + contentHtml + '</div>' +
                footerHtml;

            overlay.appendChild(modal);
            this.overlay = overlay;
            this.modalEl = modal;

            // 触发出现动画
            requestAnimationFrame(function () {
                overlay.style.opacity = '1';
                modal.style.opacity = '1';
                modal.style.transform = 'scale(1)';
            });

            // 禁止页面滚动
            document.body.style.overflow = 'hidden';

            // 关闭函数
            function closeModal() {
                overlay.style.opacity = '0';
                modal.style.opacity = '0';
                modal.style.transform = 'scale(0.95)';
                modal.style.transition = 'opacity 150ms ease-in, transform 150ms ease-in';
                setTimeout(function () {
                    if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
                    document.body.style.overflow = '';
                }, 150);
                self.overlay = null;
                self.modalEl = null;
            }

            // 点击遮罩关闭
            overlay.addEventListener('click', function (e) {
                if (e.target === overlay) {
                    closeModal();
                }
            });

            // 点击关闭按钮
            modal.querySelector('.modal-close-btn').addEventListener('click', closeModal);

            // 取消按钮
            var cancelBtn = modal.querySelector('.modal-btn-cancel');
            if (cancelBtn) {
                cancelBtn.addEventListener('click', closeModal);
            }

            // 确认按钮
            var confirmBtn = modal.querySelector('.modal-btn-confirm');
            if (confirmBtn) {
                confirmBtn.addEventListener('click', function () {
                    if (typeof onConfirm === 'function') {
                        onConfirm(closeModal);
                    } else {
                        closeModal();
                    }
                });
            }

            // Escape 关闭
            this._escapeHandler = function (e) {
                if (e.key === 'Escape') {
                    closeModal();
                }
            };
            document.addEventListener('keydown', this._escapeHandler);
        },

        /**
         * 关闭模态框
         */
        close: function () {
            if (this._escapeHandler) {
                document.removeEventListener('keydown', this._escapeHandler);
                this._escapeHandler = null;
            }
            if (this.overlay) {
                this.overlay.style.opacity = '0';
                if (this.modalEl) {
                    this.modalEl.style.opacity = '0';
                    this.modalEl.style.transform = 'scale(0.95)';
                }
                var overlay = this.overlay;
                setTimeout(function () {
                    if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
                    document.body.style.overflow = '';
                }, 150);
                this.overlay = null;
                this.modalEl = null;
            }
        }
    };
    window.Modal = Modal;

    // ==================== ConfirmDialog 确认对话框 ====================
    var ConfirmDialog = {
        /**
         * 显示确认对话框
         * @param {string} message - 确认消息
         * @param {Function} onConfirm - 确认回调
         * @param {object} options - 可选配置 { confirmText, cancelText, danger }
         */
        show: function (message, onConfirm, options) {
            options = options || {};
            var confirmText = options.confirmText || '确认';
            var cancelText = options.cancelText || '取消';
            var danger = options.danger !== false;
            var title = options.title || '确认操作';

            var confirmColor = danger ? '#EF4444' : '#0891B2';
            var confirmHoverColor = danger ? '#DC2626' : '#0E7490';

            var self = this;

            var overlay = document.createElement('div');
            overlay.style.cssText =
                'position: fixed; top: 0; left: 0; width: 100%; height: 100%; ' +
                'background-color: rgba(0,0,0,0.4); z-index: 9998; ' +
                'opacity: 0; transition: opacity 200ms ease; ' +
                'display: flex; align-items: center; justify-content: center;';
            document.body.appendChild(overlay);

            var dialog = document.createElement('div');
            dialog.style.cssText =
                'background-color: #FFFFFF; border-radius: 12px; ' +
                'box-shadow: 0 4px 24px rgba(0,0,0,0.12); ' +
                'width: 420px; max-width: 90vw; ' +
                'opacity: 0; transform: scale(0.95); transition: opacity 200ms ease-out, transform 200ms ease-out;';

            dialog.innerHTML =
                '<div style="padding:24px 24px 8px;">' +
                '<h3 style="margin:0 0 8px;font-size:18px;font-weight:600;color:#1E293B;">' + title + '</h3>' +
                '<p style="margin:0;font-size:14px;color:#334155;line-height:1.6;">' + message + '</p>' +
                '</div>' +
                '<div style="display:flex;justify-content:flex-end;gap:12px;padding:16px 24px 24px;">' +
                '<button class="dialog-btn-cancel" style="padding:8px 20px;border:1px solid #E2E8F0;background:#fff;color:#334155;border-radius:6px;font-size:14px;cursor:pointer;transition:all 150ms ease;">' + cancelText + '</button>' +
                '<button class="dialog-btn-confirm" style="padding:8px 20px;border:none;background:' + confirmColor + ';color:#fff;border-radius:6px;font-size:14px;font-weight:500;cursor:pointer;transition:all 150ms ease;">' + confirmText + '</button>' +
                '</div>';

            overlay.appendChild(dialog);

            requestAnimationFrame(function () {
                overlay.style.opacity = '1';
                dialog.style.opacity = '1';
                dialog.style.transform = 'scale(1)';
            });

            document.body.style.overflow = 'hidden';

            function closeDialog() {
                overlay.style.opacity = '0';
                dialog.style.opacity = '0';
                dialog.style.transform = 'scale(0.95)';
                setTimeout(function () {
                    if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
                    document.body.style.overflow = '';
                }, 150);
            }

            overlay.addEventListener('click', function (e) {
                if (e.target === overlay) closeDialog();
            });

            dialog.querySelector('.dialog-btn-cancel').addEventListener('click', closeDialog);

            dialog.querySelector('.dialog-btn-confirm').addEventListener('click', function () {
                closeDialog();
                if (typeof onConfirm === 'function') {
                    onConfirm();
                }
            });

            var escHandler = function (e) {
                if (e.key === 'Escape') closeDialog();
            };
            document.addEventListener('keydown', escHandler);
        }
    };
    window.ConfirmDialog = ConfirmDialog;

    // ==================== Pagination 分页组件 ====================
    var Pagination = {
        /**
         * 渲染分页
         * @param {HTMLElement} container - 容器元素
         * @param {object} info - { page, totalPages, total }
         * @param {Function} onChange - 页码切换回调
         */
        render: function (container, info, onChange) {
            if (!container) return;
            container.innerHTML = '';

            var page = info.page || 1;
            var totalPages = info.totalPages || 1;
            var total = info.total || 0;

            if (totalPages <= 1 && total === 0) return;

            var wrapper = document.createElement('div');
            wrapper.style.cssText =
                'display: flex; align-items: center; justify-content: center; gap: 4px; padding: 16px 0; font-size: 14px;';

            var pageInfo = document.createElement('span');
            pageInfo.style.cssText = 'margin-right: 12px; color: #64748B; font-size: 13px;';
            pageInfo.textContent = '共 ' + total + ' 条';
            wrapper.appendChild(pageInfo);

            // 上一页
            var prevBtn = createPageBtn('<', page <= 1, function () {
                if (page > 1 && onChange) onChange(page - 1);
            });
            wrapper.appendChild(prevBtn);

            // 页码
            var pages = getPageRange(page, totalPages);
            for (var i = 0; i < pages.length; i++) {
                if (pages[i] === '...') {
                    var ellipsis = document.createElement('span');
                    ellipsis.style.cssText = 'padding: 0 4px; color: #64748B;';
                    ellipsis.textContent = '...';
                    wrapper.appendChild(ellipsis);
                } else {
                    var pageBtn = createPageBtn(pages[i], false, function (p) {
                        return function () { if (onChange) onChange(p); };
                    }(pages[i]));
                    if (pages[i] === page) {
                        pageBtn.style.cssText +=
                            'background-color: #0891B2; color: #FFFFFF; border-color: #0891B2; font-weight: 600;';
                    }
                    wrapper.appendChild(pageBtn);
                }
            }

            // 下一页
            var nextBtn = createPageBtn('>', page >= totalPages, function () {
                if (page < totalPages && onChange) onChange(page + 1);
            });
            wrapper.appendChild(nextBtn);

            container.appendChild(wrapper);
        }
    };
    window.Pagination = Pagination;

    /**
     * 创建分页按钮
     */
    function createPageBtn(text, disabled, clickHandler) {
        var btn = document.createElement('button');
        btn.textContent = text;
        btn.style.cssText =
            'min-width: 32px; height: 32px; padding: 0 8px; border: 1px solid #E2E8F0; ' +
            'background-color: #FFFFFF; color: #334155; border-radius: 6px; ' +
            'font-size: 14px; cursor: pointer; transition: all 150ms ease; ' +
            'display: inline-flex; align-items: center; justify-content: center;';
        if (disabled) {
            btn.style.cssText += ' opacity: 0.4; cursor: not-allowed;';
            btn.disabled = true;
        } else {
            btn.addEventListener('mouseenter', function () {
                if (!btn.disabled) {
                    btn.style.backgroundColor = '#F1F5F9';
                }
            });
            btn.addEventListener('mouseleave', function () {
                if (!btn.disabled) {
                    btn.style.backgroundColor = '#FFFFFF';
                }
            });
            btn.addEventListener('click', clickHandler);
        }
        return btn;
    }

    /**
     * 获取页码范围
     */
    function getPageRange(current, total) {
        if (total <= 7) {
            var range = [];
            for (var i = 1; i <= total; i++) range.push(i);
            return range;
        }
        var pages = [1];
        if (current > 3) pages.push('...');
        var start = Math.max(2, current - 1);
        var end = Math.min(total - 1, current + 1);
        if (current <= 3) {
            start = 2;
            end = Math.min(5, total - 1);
        }
        if (current >= total - 2) {
            start = Math.max(2, total - 4);
            end = total - 1;
        }
        for (var j = start; j <= end; j++) pages.push(j);
        if (current < total - 2) pages.push('...');
        pages.push(total);
        return pages;
    }
})();
