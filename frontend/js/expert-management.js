/**
 * 专家系统管理页面逻辑模块
 *
 * 提供：
 *   - 列表过滤 / 渲染 / 分页
 *   - 详情抽屉（基本信息 / 版本时间线 / 发布审计）
 *   - 专家 CRUD 模态框（支持嵌套团队成员）
 *   - 版本 CRUD 模态框 + 发布 / 取消发布
 *   - 分类 CRUD（通过模态框）
 *
 * 所有 HTTP 请求经 window.Api.experts.* 走统一封装。
 */
window.ExpertManagement = (function () {
    'use strict';

    // ============================================================
    // 状态
    // ============================================================
    var state = {
        experts: [],
        categories: [],
        filters: { kind: '', status: '', category: '', keyword: '' },
        page: 1,
        pageSize: 20,
        current: null,        // 当前打开抽屉的专家
        versions: [],
        logs: [],
        drawerTab: 'basic'
    };

    // 已知专家 ID -> 名称映射（用于团队成员展示）
    var nameCache = {};
    var _eventsBound = false;

    // ============================================================
    // 工具：基于 slug 派生的渐变色（稳定）
    // ============================================================
    function hashSlug(s) {
        var h = 0;
        for (var i = 0; i < (s || '').length; i++) {
            h = ((h << 5) - h) + s.charCodeAt(i);
            h |= 0;
        }
        return Math.abs(h);
    }

    function avatarColors(slug) {
        var h = hashSlug(slug) % 360;
        return 'linear-gradient(135deg, hsl(' + h + ', 70%, 56%) 0%, hsl(' + ((h + 40) % 360) + ', 70%, 48%) 100%)';
    }

    function avatarLetter(name) {
        return (name || '?').trim().charAt(0).toUpperCase();
    }

    function escapeHtml(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function formatDateTime(s) {
        if (!s) return '—';
        var d = new Date(s);
        if (isNaN(d.getTime())) return '—';
        var pad = function (n) { return n < 10 ? '0' + n : '' + n; };
        return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) +
               ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
    }

    function formatBytes(n) {
        if (!n && n !== 0) return '—';
        if (n < 1024) return n + ' B';
        if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
        if (n < 1024 * 1024 * 1024) return (n / 1024 / 1024).toFixed(2) + ' MB';
        return (n / 1024 / 1024 / 1024).toFixed(2) + ' GB';
    }

    function sha256Short(s) {
        if (!s) return '—';
        if (s.length <= 14) return s;
        return s.slice(0, 8) + '…' + s.slice(-6);
    }

    function showToast(msg, type) {
        if (window.Toast) window.Toast.show(msg, type || 'info');
    }

    function confirmDialog(opts) {
        return new Promise(function (resolve) {
            var modal = document.getElementById('expert-confirm-modal');
            if (!modal) {
                if (window.confirm(opts.message)) resolve(true); else resolve(false);
                return;
            }
            document.getElementById('expert-confirm-title').textContent = opts.title || '请确认';
            document.getElementById('expert-confirm-message').textContent = opts.message || '';
            var okBtn = document.getElementById('expert-confirm-ok');
            var cancelBtn = document.getElementById('expert-confirm-cancel');
            okBtn.textContent = opts.okText || '确定';
            okBtn.className = 'btn ' + (opts.danger ? 'btn-danger' : 'btn-primary');

            function cleanup(result) {
                modal.classList.remove('active');
                okBtn.onclick = null;
                cancelBtn.onclick = null;
                resolve(result);
            }
            okBtn.onclick = function () { cleanup(true); };
            cancelBtn.onclick = function () { cleanup(false); };
            modal.classList.add('active');
        });
    }

    // ============================================================
    // 数据加载
    // ============================================================
    function loadCategories() {
        return window.Api.experts.listCategories().then(function (data) {
            var cats = data.categories || [];
            state.categories = cats;
            renderCategorySelect();
            return cats;
        }).catch(function () { state.categories = []; return []; });
    }

    function loadExperts() {
        var skeleton = document.getElementById('expert-list-skeleton');
        var container = document.getElementById('expert-list-container');
        var empty = document.getElementById('expert-empty-state');
        var err = document.getElementById('expert-error-state');
        if (skeleton) skeleton.style.display = '';
        if (container) container.style.display = 'none';
        if (empty) empty.style.display = 'none';
        if (err) err.style.display = 'none';

        var params = {};
        if (state.filters.kind) params.kind = state.filters.kind;
        if (state.filters.status) params.status = state.filters.status;

        // 防御：15s 超时必清骨架屏
        var timeoutId = setTimeout(function () {
            if (skeleton && skeleton.style.display !== 'none') {
                skeleton.style.display = 'none';
                if (err) {
                    err.style.display = '';
                    var msg = err.querySelector('.error-text') || err;
                    if (msg) msg.textContent = '请求超时，请检查网络或登录状态';
                }
                showToast('加载超时，请检查登录状态', 'error');
            }
        }, 15000);

        return window.Api.experts.list(params).then(function (data) {
            clearTimeout(timeoutId);
            if (window.console && console.log) console.log('[ExpertMgmt] list ok, count=' + (data.experts || []).length);
            if (skeleton) skeleton.style.display = 'none';
            state.experts = data.experts || [];
            if (state.filters.keyword) {
                var kw = state.filters.keyword.toLowerCase();
                state.experts = state.experts.filter(function (e) {
                    return (e.slug || '').toLowerCase().indexOf(kw) >= 0
                        || (e.name || '').toLowerCase().indexOf(kw) >= 0;
                });
            }
            if (state.filters.category) {
                state.experts = state.experts.filter(function (e) {
                    return e.category === state.filters.category;
                });
            }
            state.experts.forEach(function (e) {
                nameCache[e.id] = { name: e.name, slug: e.slug, kind: e.kind };
            });
            renderList();
        }).catch(function (err) {
            clearTimeout(timeoutId);
            if (window.console && console.error) console.error('[ExpertMgmt] list fail', err);
            if (skeleton) skeleton.style.display = 'none';
            if (err) {
                err.style.display = '';
                var msgEl = err.querySelector('.error-text') || err;
                if (msgEl) {
                    msgEl.textContent = (err && err.message) ? err.message : '加载失败，请刷新或重新登录';
                }
            }
        });
    }

    function loadVersions(expertId) {
        return window.Api.experts.listVersions(expertId).then(function (data) {
            state.versions = data.versions || [];
            renderVersionTimeline();
        });
    }

    function loadLogs(expertId) {
        return window.Api.experts.publishLogs(expertId).then(function (data) {
            state.logs = data.logs || [];
            renderLogs();
        });
    }

    // ============================================================
    // 列表渲染
    // ============================================================
    function renderCategorySelect() {
        // 列表筛选器：以 slug 为值（与后端 admin/list 过滤对齐，便于客户端再过滤）
        var listSel = document.getElementById('expert-category-filter');
        if (listSel) {
            var curList = listSel.value;
            listSel.innerHTML = '<option value="">全部分类</option>' +
                state.categories.map(function (c) {
                    return '<option value="' + escapeHtml(c.slug) + '">' + escapeHtml(c.name) + '</option>';
                }).join('');
            listSel.value = curList;
        }
        // 表单下拉框：以分类 id 为值（DRF PrimaryKeyRelatedField 需要 id）
        var formSel = document.getElementById('expert-form-category');
        if (formSel) {
            formSel.innerHTML = '<option value="">请选择分类</option>' +
                state.categories.map(function (c) {
                    return '<option value="' + c.id + '">' + escapeHtml(c.name) + ' (' + escapeHtml(c.slug) + ')</option>';
                }).join('');
        }
    }

    function renderList() {
        var container = document.getElementById('expert-list-container');
        var empty = document.getElementById('expert-empty-state');
        if (!container) return;

        if (state.experts.length === 0) {
            container.style.display = 'none';
            if (empty) empty.style.display = '';
            return;
        }
        if (empty) empty.style.display = 'none';
        container.style.display = '';

        // 卡片式布局：每条专家一个独立 card
        var cards = state.experts.map(function (e) {
            var kindLabel = e.kind === 'team' ? '专家团' : '专家';
            var statusLabel = { draft: '草稿', published: '已发布', archived: '已归档' }[e.status] || e.status;
            var latestVer = null;
            if (e.versions && e.versions.length) {
                latestVer = e.versions[0];
            }
            var verHtml = latestVer
                ? '<span class="version-tag">v' + escapeHtml(latestVer.version) + '</span>'
                : '<span class="version-tag none">暂无版本</span>';

            var summaryHtml = e.summary
                ? '<div class="expert-card-summary">' + escapeHtml(e.summary) + '</div>'
                : '';

            return '' +
            '<div class="expert-card" data-expert-id="' + e.id + '">' +
                '<div class="expert-card-main">' +
                    '<div class="expert-avatar" style="background:' + avatarColors(e.slug) + '">' + escapeHtml(avatarLetter(e.name)) + '</div>' +
                    '<div class="expert-card-info">' +
                        '<div class="expert-card-name-row">' +
                            '<span class="expert-card-name">' + escapeHtml(e.name) + '</span>' +
                            (e.is_featured ? '<span class="featured-badge" title="精选"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" width="12" height="12"><path d="M11.645 20.91l-.007-.003-.022-.012a15.247 15.247 0 01-.383-.218 25.18 25.18 0 01-4.244-3.17C4.688 15.36 2.25 12.174 2.25 8.25 2.25 5.322 4.714 3 7.688 3A5.5 5.5 0 0112 5.052 5.5 5.5 0 0116.313 3c2.973 0 5.437 2.322 5.437 5.25 0 3.925-2.438 7.111-4.739 9.256a25.175 25.175 0 01-4.244 3.17 15.247 15.247 0 01-.383.219l-.022.012-.007.004-.003.001a.752.752 0 01-.704 0l-.003-.001z"/></svg>精选</span>' : '') +
                        '</div>' +
                        '<div class="expert-card-slug">' + escapeHtml(e.slug) + '</div>' +
                        summaryHtml +
                    '</div>' +
                '</div>' +
                '<div class="expert-card-meta">' +
                    '<span class="kind-pill ' + e.kind + '">' + kindLabel + '</span>' +
                    '<span class="meta-sep"></span>' +
                    '<span class="meta-label">分类</span>' +
                    '<span class="meta-value">' + escapeHtml(e.category || '—') + '</span>' +
                    '<span class="meta-sep"></span>' +
                    '<span class="meta-label">最新版本</span>' +
                    verHtml +
                    '<span class="meta-sep"></span>' +
                    '<span class="status-pill ' + e.status + '"><span class="dot"></span>' + statusLabel + '</span>' +
                '</div>' +
                '<div class="expert-card-footer">' +
                    '<span class="expert-card-time" title="' + escapeHtml(e.updated_at) + '">' + formatDateTime(e.updated_at) + '</span>' +
                    '<div class="expert-card-actions">' +
                        (e.status !== 'archived' ? '<button class="action-chip" data-action="edit" title="编辑基本信息并发布新版本">编辑</button><button class="action-chip danger" data-action="archive" title="归档（不删除）">归档</button>' : '<button class="action-chip" data-action="edit" title="编辑基本信息">编辑</button>') +
                    '</div>' +
                '</div>' +
            '</div>';
        }).join('');

        container.innerHTML = '<div class="expert-card-list">' + cards + '</div>';

        bindRowEvents();
    }

    function bindRowEvents() {
        var cards = document.querySelectorAll('.expert-card[data-expert-id]');
        cards.forEach(function (card) {
            var id = parseInt(card.getAttribute('data-expert-id'), 10);
            card.addEventListener('click', function (ev) {
                var btn = ev.target.closest('[data-action]');
                if (btn) {
                    ev.stopPropagation();
                    var action = btn.getAttribute('data-action');
                    if (action === 'edit') openExpertModal(id);
                    else if (action === 'versions') openVersionModal(id);
                    else if (action === 'archive') archiveExpert(id);
                    return;
                }
                openDrawer(id);
            });
        });
    }

    // ============================================================
    // 详情抽屉
    // ============================================================
    function openDrawer(expertId) {
        state.drawerTab = 'basic';
        var overlay = document.getElementById('expert-drawer-overlay');
        var drawer = document.getElementById('expert-drawer');
        if (!drawer || !overlay) return;

        overlay.classList.add('open');
        drawer.classList.add('open');
        document.body.style.overflow = 'hidden';

        // 加载详情
        Promise.all([
            window.Api.experts.get(expertId),
            window.Api.experts.listVersions(expertId),
            window.Api.experts.publishLogs(expertId)
        ]).then(function (results) {
            state.current = results[0];
            state.versions = results[1].versions || [];
            state.logs = results[2].logs || [];
            // 名称缓存
            nameCache[state.current.id] = { name: state.current.name, slug: state.current.slug, kind: state.current.kind };
            (state.current.team_members || []).forEach(function (m) {
                if (m.member_expert && !nameCache[m.member_expert]) {
                    nameCache[m.member_expert] = { name: '#' + m.member_expert, slug: '', kind: 'expert' };
                }
            });
            renderDrawerHeader();
            renderDrawerBasic();
            renderVersionTimeline();
            renderLogs();
            switchTab('basic');
        }).catch(function () {
            showToast('加载详情失败', 'error');
        });
    }

    function closeDrawer() {
        var overlay = document.getElementById('expert-drawer-overlay');
        var drawer = document.getElementById('expert-drawer');
        if (!overlay || !drawer) return;
        overlay.classList.remove('open');
        drawer.classList.remove('open');
        document.body.style.overflow = '';
        state.current = null;
    }

    function renderDrawerHeader() {
        var c = state.current;
        if (!c) return;
        var header = document.getElementById('expert-drawer-header');
        var kindLabel = c.kind === 'team' ? '专家团' : '专家';
        var statusLabel = { draft: '草稿', published: '已发布', archived: '已归档' }[c.status] || c.status;
        header.innerHTML =
            '<div class="expert-drawer-title">' +
                '<div class="expert-avatar" style="background:' + avatarColors(c.slug) + '">' + escapeHtml(avatarLetter(c.name)) + '</div>' +
                '<div class="expert-drawer-title-text">' +
                    '<h3>' + escapeHtml(c.name) + '</h3>' +
                    '<div class="meta">' +
                        '<span class="kind-pill ' + c.kind + '">' + kindLabel + '</span>' +
                        '<span class="status-pill ' + c.status + '"><span class="dot"></span>' + statusLabel + '</span>' +
                        '<span>' + escapeHtml(c.category || '—') + '</span>' +
                    '</div>' +
                '</div>' +
            '</div>' +
            '<button class="expert-drawer-close" id="expert-drawer-close-btn" aria-label="关闭">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" width="20" height="20"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>' +
            '</button>';
        document.getElementById('expert-drawer-close-btn').addEventListener('click', closeDrawer);
    }

    function renderDrawerBasic() {
        var c = state.current;
        if (!c) return;
        var basic = document.getElementById('expert-drawer-tab-basic');
        var category = state.categories.find(function (x) { return x.slug === c.category || x.id === c.category; });
        var categoryLabel = category ? category.name : (c.category || '—');

        var membersHtml = '';
        if (c.kind === 'team' && c.team_members && c.team_members.length) {
            membersHtml =
                '<div class="team-members-row">' +
                    c.team_members.slice().sort(function (a, b) {
                        return (a.sort_order || 0) - (b.sort_order || 0);
                    }).map(function (m) {
                        var cached = nameCache[m.member_expert] || { name: '#' + m.member_expert };
                        return '<div class="team-member-chip' + (m.is_captain ? ' captain' : '') + '">' +
                            '<div class="expert-avatar" style="background:' + avatarColors(cached.slug || ('m' + m.member_expert)) + '">' +
                                escapeHtml(avatarLetter(cached.name)) +
                            '</div>' +
                            '<span class="name">' + escapeHtml(cached.name) + '</span>' +
                            (m.role_name ? '<span class="role">· ' + escapeHtml(m.role_name) + '</span>' : '') +
                        '</div>';
                    }).join('') +
                '</div>';
        } else {
            membersHtml = '<div style="color:var(--color-text-muted);font-size:var(--font-caption);">专家团类型才能配置成员</div>';
        }

        basic.innerHTML =
            '<div class="detail-section">' +
                '<h4 class="detail-section-title">基础信息</h4>' +
                '<div class="detail-grid">' +
                    detailField('Slug', c.slug, true) +
                    detailField('名称', c.name) +
                    detailField('类型', c.kind === 'team' ? '专家团' : '单专家') +
                    detailField('分类', categoryLabel) +
                    detailField('默认启动', c.default_launch_target || 'chat') +
                    detailField('精选', c.is_featured ? '是' : '否') +
                '</div>' +
            '</div>' +
            (c.summary ? (
                '<div class="detail-section">' +
                    '<h4 class="detail-section-title">摘要</h4>' +
                    '<div class="detail-description">' + escapeHtml(c.summary) + '</div>' +
                '</div>'
            ) : '') +
            (c.description ? (
                '<div class="detail-section">' +
                    '<h4 class="detail-section-title">详细说明</h4>' +
                    '<div class="detail-description">' + escapeHtml(c.description) + '</div>' +
                '</div>'
            ) : '') +
            (c.icon_url || c.cover_url ? (
                '<div class="detail-section">' +
                    '<h4 class="detail-section-title">资源 URL</h4>' +
                    '<div class="detail-grid">' +
                        (c.icon_url ? detailField('图标', c.icon_url, true) : '') +
                        (c.cover_url ? detailField('封面', c.cover_url, true) : '') +
                    '</div>' +
                '</div>'
            ) : '') +
            (c.kind === 'team' ? (
                '<div class="detail-section">' +
                    '<h4 class="detail-section-title">团队成员</h4>' +
                    membersHtml +
                '</div>'
            ) : '');
    }

    function detailField(label, value, mono) {
        return '<div class="detail-field">' +
            '<span class="label">' + escapeHtml(label) + '</span>' +
            '<span class="value' + (mono ? ' mono' : '') + '">' + escapeHtml(value || '—') + '</span>' +
        '</div>';
    }

    function renderVersionTimeline() {
        var panel = document.getElementById('expert-drawer-tab-versions');
        var badge = document.getElementById('versions-count-badge');
        if (badge) badge.textContent = state.versions.length;
        if (!state.versions.length) {
            panel.innerHTML = '<div class="empty-state-text" style="text-align:center;color:var(--color-text-muted);padding:24px 0;">暂无版本</div>';
            return;
        }
        panel.innerHTML = '<div class="version-timeline">' +
            state.versions.map(function (v) {
                var actionBtns = '';
                if (v.is_published) {
                    actionBtns = '<button class="action-chip" data-version-action="unpublish" data-vid="' + v.id + '">取消发布</button>';
                } else {
                    var hasArtifact = v.artifact_url && v.artifact_sha256;
                    actionBtns = '<button class="action-chip" data-version-action="upload" data-vid="' + v.id + '">' + (hasArtifact ? '重新上传' : '上传资源') + '</button>' +
                                 '<button class="action-chip" data-version-action="publish" data-vid="' + v.id + '"' + (hasArtifact ? '' : ' disabled title="请先上传资源"') + '>发布</button>' +
                                 '<button class="action-chip" data-version-action="edit" data-vid="' + v.id + '">编辑</button>';
                }
                return '<div class="version-timeline-item' + (v.is_published ? ' published' : '') + '">' +
                    '<div class="version-timeline-marker"></div>' +
                    '<div class="version-timeline-content">' +
                        '<div class="version-timeline-head">' +
                            '<span class="v">v' + escapeHtml(v.version) + (v.is_published ? ' · 已发布' : (v.is_active ? '' : ' · 已下线')) + '</span>' +
                            '<div class="version-timeline-actions">' + actionBtns + '</div>' +
                        '</div>' +
                        '<div class="version-timeline-meta">' +
                            '<span class="sha256-cell"><code>' + escapeHtml(sha256Short(v.artifact_sha256)) + '</code>' +
                                '<button class="copy-btn" data-copy="' + escapeHtml(v.artifact_sha256) + '" title="复制 SHA256">' +
                                    '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M15.666 3.888A2.25 2.25 0 0013.5 2.25h-3c-1.03 0-1.9.693-2.166 1.638m7.332 0c.055.194.084.4.084.612v0a.75.75 0 01-.75.75H9.75a.75.75 0 01-.75-.75v0c0-.212.03-.418.084-.612m7.332 0c.646.049 1.288.11 1.927.184 1.1.128 1.907 1.077 1.907 2.185V19.5a2.25 2.25 0 01-2.25 2.25H6.75A2.25 2.25 0 014.5 19.5V6.257c0-1.108.806-2.057 1.907-2.185a48.208 48.208 0 011.927-.184"/></svg>' +
                                '</button>' +
                            '</span>' +
                            '<span>' + formatBytes(v.artifact_size) + '</span>' +
                            (v.published_at ? '<span>发布于 ' + formatDateTime(v.published_at) + '</span>' : '') +
                        '</div>' +
                        (v.release_notes ? '<div class="version-timeline-notes">' + escapeHtml(v.release_notes) + '</div>' : '') +
                    '</div>' +
                '</div>';
            }).join('') +
        '</div>';

        // 绑定按钮
        panel.querySelectorAll('[data-version-action]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                var action = btn.getAttribute('data-version-action');
                var vid = parseInt(btn.getAttribute('data-vid'), 10);
                if (action === 'publish') publishVersion(vid);
                else if (action === 'unpublish') unpublishVersion(vid);
                else if (action === 'edit') editVersion(vid);
                else if (action === 'upload') openUploadModal(vid);
            });
        });
        panel.querySelectorAll('[data-copy]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                var txt = btn.getAttribute('data-copy');
                if (navigator.clipboard) {
                    navigator.clipboard.writeText(txt).then(function () { showToast('已复制 SHA256', 'success'); });
                }
            });
        });
    }

    function renderLogs() {
        var panel = document.getElementById('expert-drawer-tab-logs');
        var badge = document.getElementById('logs-count-badge');
        if (badge) badge.textContent = state.logs.length;
        if (!state.logs.length) {
            panel.innerHTML = '<div class="empty-state-text" style="text-align:center;color:var(--color-text-muted);padding:24px 0;">暂无审计日志</div>';
            return;
        }
        panel.innerHTML = '<div class="log-list">' +
            state.logs.map(function (log) {
                var detail = log.detail && Object.keys(log.detail).length
                    ? '<div class="log-detail">' + escapeHtml(JSON.stringify(log.detail)) + '</div>'
                    : '';
                return '<div class="log-item">' +
                    '<span class="log-action ' + escapeHtml(log.action) + '">' + escapeHtml(log.action) + '</span>' +
                    '<div class="log-body">' +
                        '<div class="log-meta">' +
                            escapeHtml(log.operator_username || 'system') + ' · ' + formatDateTime(log.created_at) +
                        '</div>' +
                        detail +
                    '</div>' +
                '</div>';
            }).join('') +
        '</div>';
    }

    function switchTab(name) {
        state.drawerTab = name;
        document.querySelectorAll('.expert-drawer-tab').forEach(function (el) {
            el.classList.toggle('active', el.getAttribute('data-tab') === name);
        });
        document.querySelectorAll('.expert-tab-panel').forEach(function (el) {
            el.classList.toggle('active', el.id === 'expert-drawer-tab-' + name);
        });
    }

    // ============================================================
    // 专家 CRUD
    // ============================================================
    // 编辑 modal 暂存的"新资源"：{ file, objectKey, uploaded }
    var _editAsset = { icon: null, cover: null };
    // 编辑 modal 暂存的当前 expert 对象
    var _editState = { expert: null };

    function openExpertModal(expertId) {
        var modal = document.getElementById('expert-modal');
        var title = document.getElementById('expert-modal-title');
        var form = document.getElementById('expert-form');
        form.reset();
        document.getElementById('expert-form-team-rows').innerHTML = '';
        document.getElementById('expert-form-errors').style.display = 'none';
        document.getElementById('expert-form-errors').innerHTML = '';
        _editAsset.icon = null;
        _editAsset.cover = null;
        // 复位上传卡片（清除 file input 残留 + 重置 UI）
        ['icon', 'cover'].forEach(function (p) {
            var fi = document.getElementById('edit-' + p + '-file');
            if (fi) fi.value = '';
            var emptyEl = document.getElementById('edit-' + p + '-empty');
            var previewEl = document.getElementById('edit-' + p + '-preview');
            if (emptyEl) emptyEl.style.display = '';
            if (previewEl) previewEl.style.display = 'none';
        });

        renderCategorySelect();

        if (expertId) {
            title.textContent = '编辑专家';
            Promise.all([
                window.Api.experts.get(expertId),
                window.Api.experts.listVersions(expertId),
            ]).then(function (results) {
                var e = results[0];
                var versions = (results[1] && results[1].versions) || [];
                form.querySelector('[name=id]').value = e.id;
                form.querySelector('[name=slug]').value = e.slug;
                form.querySelector('[name=name]').value = e.name;
                form.querySelector('[name=kind]').value = e.kind;
                form.querySelector('[name=category]').value = e.category_id || e.category || '';
                form.querySelector('[name=summary]').value = e.summary || '';
                form.querySelector('[name=description]').value = e.description || '';
                form.querySelector('[name=default_launch_target]').value = e.default_launch_target || 'chat';
                form.querySelector('[name=is_featured]').checked = !!e.is_featured;
                var ta = form.querySelector('[name=system_prompt]');
                if (ta) {
                    ta.value = '';
                    ta.placeholder = '填写新的系统提示词以创建新版本（留空则不更新）';
                }
                // 显示已有 icon/cover（OSS key 不能直接用作 img src，加判断）
                ['icon', 'cover'].forEach(function (purpose) {
                    var url = e[purpose + '_url'];
                    if (!url) return;
                    var previewEl = document.getElementById('edit-' + purpose + '-preview');
                    var emptyEl = document.getElementById('edit-' + purpose + '-empty');
                    if (previewEl) previewEl.style.display = '';
                    if (emptyEl) emptyEl.style.display = 'none';
                    var imgEl = document.getElementById('edit-' + purpose + '-img');
                    var nameEl = document.getElementById('edit-' + purpose + '-name');
                    if (/^https?:\/\//.test(url)) {
                        if (imgEl) imgEl.src = url;
                        if (nameEl) nameEl.textContent = '已有资源';
                    } else {
                        // OSS object key → 清除 src 避免 404 错误
                        if (imgEl) { imgEl.src = ''; imgEl.style.display = 'none'; }
                        if (nameEl) nameEl.textContent = '已有资源（已上传）';
                    }
                });
                // 保存当前 expert 数据以便 submit 时使用 icon_url/cover_url
                _editState.expert = e;
                toggleKindFields();
                (e.team_members || []).forEach(function (m) {
                    addTeamMemberRow(m.member_expert, m.role_name, m.sort_order, m.is_captain);
                });
            });
        } else {
            title.textContent = '新建专家';
            form.querySelector('[name=id]').value = '';
            _editState.expert = null;
            toggleKindFields();
        }
        modal.classList.add('active');
    }

    function closeExpertModal() {
        document.getElementById('expert-modal').classList.remove('active');
    }

    function toggleKindFields() {
        var kind = document.getElementById('expert-form-kind').value;
        document.getElementById('expert-form-team-editor').style.display = kind === 'team' ? '' : 'none';
        document.getElementById('expert-form-is-featured').style.display = kind === 'team' ? 'none' : '';
    }

    function addTeamMemberRow(memberId, roleName, sortOrder, isCaptain) {
        var container = document.getElementById('expert-form-team-rows');
        var empty = document.getElementById('expert-form-team-empty');
        if (empty) empty.style.display = 'none';

        var opts = '<option value="">选择成员专家</option>' +
            state.experts
                .filter(function (e) { return e.kind === 'expert' || e.id === memberId; })
                .map(function (e) {
                    return '<option value="' + e.id + '"' + (e.id === memberId ? ' selected' : '') + '>' +
                        escapeHtml(e.name) + ' (' + escapeHtml(e.slug) + ')</option>';
                }).join('');

        var row = document.createElement('div');
        row.className = 'team-editor-row';
        row.innerHTML =
            '<select class="input order-input" data-field="member_expert">' + opts + '</select>' +
            '<input type="text" class="input role-input" data-field="role_name" placeholder="角色名（可选）" value="' + escapeHtml(roleName || '') + '">' +
            '<input type="number" class="input order-input" data-field="sort_order" placeholder="顺序" value="' + (sortOrder || 0) + '" style="width:64px;">' +
            '<label class="captain-input"><input type="checkbox" data-field="is_captain"' + (isCaptain ? ' checked' : '') + '> 团长</label>' +
            '<button type="button" class="remove-row" aria-label="删除">' +
                '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" width="14" height="14"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>' +
            '</button>';
        row.querySelector('.remove-row').addEventListener('click', function () {
            row.remove();
            if (!container.children.length && empty) empty.style.display = '';
        });
        container.appendChild(row);
    }

    // 编辑 modal：选择了一个新资源文件
    function _editOnAssetPicked(purpose, file) {
        if (!file) return;
        if (!/^image\//.test(file.type)) {
            showToast('请选择图片文件（PNG / JPG / WEBP）', 'warning');
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            showToast('图片不能超过 5 MiB', 'warning');
            return;
        }
        _editAsset[purpose] = { file: file, objectKey: null, uploaded: false };
        var imgEl = document.getElementById('edit-' + purpose + '-img');
        var nameEl = document.getElementById('edit-' + purpose + '-name');
        var emptyEl = document.getElementById('edit-' + purpose + '-empty');
        var previewEl = document.getElementById('edit-' + purpose + '-preview');
        if (imgEl) imgEl.src = URL.createObjectURL(file);
        if (nameEl) nameEl.textContent = file.name + ' (' + formatBytes(file.size) + ')';
        if (emptyEl) emptyEl.style.display = 'none';
        if (previewEl) previewEl.style.display = '';
    }

    // 编辑 modal：把新资源（icon/cover）上传到 OSS
    function _editUploadAsset(expertId, purpose) {
        var asset = _editAsset[purpose];
        if (!asset || !asset.file) return Promise.resolve(null);
        if (asset.uploaded) return Promise.resolve(asset.objectKey);
        var objectKey;
        return window.Api.experts.assetUploadUrl(expertId, purpose, asset.file.type || 'image/png')
            .then(function (sign) {
                asset.objectKey = sign.object_key;
                objectKey = sign.object_key;
                return window.Api.xhrPutWithProgress(sign.upload_url, sign.headers, asset.file, null);
            })
            .then(function () {
                asset.uploaded = true;
                // 上传成功后立即持久化 OSS key 到 expert 记录
                var field = purpose === 'icon' ? 'icon_url' : 'cover_url';
                var updatePayload = {};
                updatePayload[field] = objectKey;
                return window.Api.experts.update(expertId, updatePayload);
            })
            .then(function () {
                return objectKey;
            });
    }

    // 从已有版本号 + 1 patch；如果没有版本，使用 1.0.0
    function _nextPatchVersion(versions) {
        if (!versions || !versions.length) return '1.0.0';
        // 取最新版本的 semver，patch + 1
        var v = versions[0].version;
        var m = /^(\d+)\.(\d+)\.(\d+)$/.exec(v || '');
        if (!m) return '1.0.0';
        return m[1] + '.' + m[2] + '.' + (parseInt(m[3], 10) + 1);
    }

    function submitExpertForm() {
        var form = document.getElementById('expert-form');
        var id = form.querySelector('[name=id]').value;
        var kind = form.querySelector('[name=kind]').value;
        var payload = {
            slug: form.querySelector('[name=slug]').value.trim(),
            name: form.querySelector('[name=name]').value.trim(),
            kind: kind,
            category: parseInt(form.querySelector('[name=category]').value, 10) || null,
            summary: form.querySelector('[name=summary]').value.trim(),
            description: form.querySelector('[name=description]').value.trim(),
            default_launch_target: form.querySelector('[name=default_launch_target]').value.trim() || 'chat',
            is_featured: form.querySelector('[name=is_featured]').checked
        };
        if (kind === 'team') {
            var rows = document.querySelectorAll('#expert-form-team-rows .team-editor-row');
            payload.team_members = Array.prototype.map.call(rows, function (row) {
                return {
                    member_expert: parseInt(row.querySelector('[data-field=member_expert]').value, 10) || null,
                    role_name: row.querySelector('[data-field=role_name]').value.trim(),
                    sort_order: parseInt(row.querySelector('[data-field=sort_order]').value, 10) || 0,
                    is_captain: row.querySelector('[data-field=is_captain]').checked
                };
            }).filter(function (m) { return m.member_expert; });
        }

        var saveBtn = document.getElementById('expert-modal-save');
        var errorsBox = document.getElementById('expert-form-errors');
        saveBtn.disabled = true;
        saveBtn.textContent = '保存中...';
        errorsBox.style.display = 'none';
        errorsBox.innerHTML = '';

        // 编译即将使用的 system_prompt & 新资源
        var sysPrompt = (form.querySelector('[name=system_prompt]') || {}).value || '';
        sysPrompt = sysPrompt.trim();
        var hasNewIcon = !!_editAsset.icon;
        var hasNewCover = !!_editAsset.cover;
        // 版控所需字段：新增资源 OR 已有记录中的 OSS key
        var cachedExpert = _editState.expert || {};
        var hasIcon = hasNewIcon || !!cachedExpert.icon_url;
        var hasCover = hasNewCover || !!cachedExpert.cover_url;

        // ---- 阶段 A：保存元数据（总是执行）----
        var metaPromise = id
            ? window.Api.experts.update(id, payload)
            : window.Api.experts.create(payload);

        metaPromise.then(function (saved) {
            var expertId = id || (saved && saved.id);
            showToast('基本信息已保存', 'success');

            // ---- 阶段 B：有内容变更时尝试创建新版本 ----
            if (sysPrompt || hasNewIcon || hasNewCover) {
                // 编辑才有意义（新建专家走 wizard）
                if (!id) {
                    return loadExperts();
                }
                // 版控前置校验
                if (!sysPrompt) {
                    errorsBox.style.display = '';
                    errorsBox.innerHTML = '请填写系统提示词以发布新版本';
                    return loadExperts();
                }
                if (!hasIcon || !hasCover) {
                    var missingParts = [];
                    if (!hasIcon) missingParts.push('图标');
                    if (!hasCover) missingParts.push('封面');
                    errorsBox.style.display = '';
                    errorsBox.innerHTML = '缺少' + missingParts.join('和') + '，请在编辑弹窗中上传后再保存，以发布新版本';
                    return loadExperts();
                }

                // 上传新资源（如果有）
                var iconKey = null, coverKey = null;
                var uploadChain = Promise.resolve();
                if (hasNewIcon) {
                    uploadChain = uploadChain.then(function () {
                        return _editUploadAsset(expertId, 'icon');
                    }).then(function (k) { iconKey = k; });
                }
                if (hasNewCover) {
                    uploadChain = uploadChain.then(function () {
                        return _editUploadAsset(expertId, 'cover');
                    }).then(function (k) { coverKey = k; });
                }

                // 再次拉取最新 expert 数据（图标 key 可能在 A 阶段就被持久化了）
                var reFetchPromise = window.Api.experts.get(expertId).then(function (latestE) {
                    return uploadChain.then(function () {
                        var finalIcon = iconKey || latestE.icon_url || '';
                        var finalCover = coverKey || latestE.cover_url || '';
                        var releaseNotes = (sysPrompt ? '更新系统提示词' : '') +
                            (iconKey ? (sysPrompt ? '、' : '') + '更新图标' : '') +
                            (coverKey ? ((sysPrompt || iconKey) ? '、' : '') + '更新封面' : '');
                        if (!releaseNotes) releaseNotes = '小修订';
                        return window.Api.experts.listVersions(expertId).then(function (versionsResp) {
                            var versions = (versionsResp && versionsResp.versions) || [];
                            var verName = _nextPatchVersion(versions);
                            return window.Api.experts.wizardPublish(expertId, {
                                version: verName,
                                system_prompt: sysPrompt,
                                release_notes: releaseNotes,
                                icon_asset_key: finalIcon,
                                cover_asset_key: finalCover,
                                starter_prompts: [],
                                default_skills: [],
                            });
                        });
                    });
                });

                return reFetchPromise.then(function () {
                    showToast('版本已发布', 'success');
                    closeExpertModal();
                }).catch(function (e) {
                    // 版本创建失败，但元数据已保存
                    var msg = (e && e.message) ? e.message : String(e);
                    if (window.console) console.error('[submitExpertForm] 版本创建失败:', msg);
                    showToast('基本信息已保存，但版本创建失败: ' + msg, 'warning');
                    // 不关闭 modal，让用户修正
                });
            }
            // 没有需要版本化的内容变更 → 关闭
            closeExpertModal();
        }).catch(function (err) {
            errorsBox.style.display = '';
            errorsBox.innerHTML = (err && err.message) || '保存失败';
        }).then(function () {
            saveBtn.disabled = false;
            saveBtn.textContent = '保存';
            return loadExperts();
        });
    }

    function archiveExpert(id) {
        var c = state.experts.find(function (x) { return x.id === id; });
        confirmDialog({
            title: '归档专家',
            message: '归档 ' + (c ? c.name : ('#' + id)) + ' 后将不再对客户端展示，确定继续？',
            okText: '归档',
            danger: true
        }).then(function (ok) {
            if (!ok) return;
            window.Api.experts.archive(id).then(function () {
                showToast('已归档', 'success');
                return loadExperts();
            });
        });
    }

    // ============================================================
    // 版本 CRUD（已废弃：版本通过编辑专家 modal 内"系统提示词 + 资源"自动发布）
    // 保留 openVersionModal 作兼容入口，但直接跳到编辑 modal
    // ============================================================
    function openVersionModal(expertId, versionId) {
        // 直接打开编辑专家 modal（版本改动在这里做）
        openExpertModal(expertId);
    }

    function closeVersionModal() {
        document.getElementById('version-modal').classList.remove('active');
    }

    function submitVersionForm() {
        // 已废弃：保留 stub 避免残留调用崩溃
        showToast('此入口已停用，请使用「编辑专家」发布新版本', 'warning');
        closeVersionModal();
    }

    // ============================================================
    // 资源上传（Phase 3：upload-url + PUT + confirm-upload）
    // ============================================================
    var uploadCtx = {
        versionId: null,
        file: null,
        sha256: '',
        busy: false,
    };

    function openUploadModal(versionId) {
        uploadCtx = { versionId: versionId, file: null, sha256: '', busy: false };

        // 查找版本元信息展示
        var v = (state.versions || []).find(function (x) { return x.id === versionId; });
        var meta = document.getElementById('upload-meta');
        if (v) {
            meta.textContent = '专家：' + (state.current ? state.current.name : '') +
                ' · 版本：v' + escapeHtml(v.version) +
                (v.artifact_url ? ' · 已上传过资源（再次上传将覆盖）' : ' · 尚未上传资源');
        } else {
            meta.textContent = '版本 ID = ' + versionId;
        }

        // 重置 UI
        document.getElementById('upload-file').value = '';
        document.getElementById('upload-info').style.display = 'none';
        document.getElementById('upload-info-name').textContent = '—';
        document.getElementById('upload-info-size').textContent = '—';
        document.getElementById('upload-info-sha').textContent = '—';
        document.getElementById('upload-progress').style.display = 'none';
        document.getElementById('upload-progress-bar').style.width = '0%';
        document.getElementById('upload-progress-pct').textContent = '0%';
        document.getElementById('upload-progress-label').textContent = '准备中...';
        document.getElementById('upload-log').style.display = 'none';
        document.getElementById('upload-log').innerHTML = '';
        document.getElementById('upload-modal-start').disabled = true;

        document.getElementById('upload-modal').classList.add('active');
    }

    function closeUploadModal() {
        if (uploadCtx.busy) {
            if (!confirm('正在上传中，确定要关闭吗？')) return;
        }
        document.getElementById('upload-modal').classList.remove('active');
    }

    function _appendUploadLog(msg, kind) {
        var box = document.getElementById('upload-log');
        box.style.display = '';
        var time = new Date().toLocaleTimeString();
        var color = kind === 'error' ? '#e53935' : (kind === 'success' ? '#43a047' : 'var(--color-text-muted)');
        box.insertAdjacentHTML('beforeend',
            '<div style="color:' + color + ';">[' + time + '] ' + escapeHtml(msg) + '</div>');
        box.scrollTop = box.scrollHeight;
    }

    function _setUploadProgress(label, pct) {
        document.getElementById('upload-progress').style.display = '';
        document.getElementById('upload-progress-label').textContent = label;
        document.getElementById('upload-progress-pct').textContent = pct + '%';
        document.getElementById('upload-progress-bar').style.width = pct + '%';
    }

    function _onUploadFilePicked(file) {
        if (!file) return;
        if (!/\.zip$/i.test(file.name) && file.type !== 'application/zip') {
            showToast('请选择 .zip 文件', 'warning');
            return;
        }
        // 100 MiB 上限
        if (file.size > 100 * 1024 * 1024) {
            showToast('文件超过 100 MiB 上限', 'warning');
            return;
        }
        uploadCtx.file = file;
        document.getElementById('upload-info').style.display = '';
        document.getElementById('upload-info-name').textContent = file.name;
        document.getElementById('upload-info-size').textContent = formatBytes(file.size) +
            ' (' + file.size.toLocaleString() + ' bytes)';
        document.getElementById('upload-info-sha').textContent = '计算中...';
        document.getElementById('upload-modal-start').disabled = true;
        _setUploadProgress('计算 SHA256...', 0);

        // 用 SubtleCrypto 算 SHA256
        var fr = new FileReader();
        fr.onload = function () {
            crypto.subtle.digest('SHA-256', fr.result).then(function (hashBuf) {
                var hashArr = Array.from(new Uint8Array(hashBuf));
                var hex = hashArr.map(function (b) { return b.toString(16).padStart(2, '0'); }).join('');
                uploadCtx.sha256 = hex;
                document.getElementById('upload-info-sha').textContent = hex;
                _setUploadProgress('准备就绪', 0);
                document.getElementById('upload-progress').style.display = 'none';
                document.getElementById('upload-modal-start').disabled = false;
            }).catch(function (e) {
                showToast('SHA256 计算失败: ' + e.message, 'error');
                _appendUploadLog('SHA256 计算失败: ' + e.message, 'error');
            });
        };
        fr.onerror = function () {
            showToast('文件读取失败', 'error');
        };
        fr.readAsArrayBuffer(file);
    }

    function startUpload() {
        if (!uploadCtx.file || !uploadCtx.sha256 || uploadCtx.busy) return;
        uploadCtx.busy = true;
        var startBtn = document.getElementById('upload-modal-start');
        startBtn.disabled = true;
        startBtn.textContent = '上传中...';
        var cancelBtn = document.getElementById('upload-modal-cancel');
        cancelBtn.textContent = '取消上传';
        document.getElementById('upload-log').innerHTML = '';
        _appendUploadLog('开始上传 (sha256=' + uploadCtx.sha256.slice(0, 12) + '...)');

        // 1) 申请 upload-url
        _setUploadProgress('1/3 申请上传 URL...', 5);
        window.Api.experts.requestUploadUrl(uploadCtx.versionId).then(function (data) {
            _appendUploadLog('upload-url 签发成功, object_key=' + data.object_key);
            // 2) XHR PUT 到 OSS
            _setUploadProgress('2/3 上传到对象存储...', 10);
            return window.Api.xhrPutWithProgress(
                data.upload_url, data.headers, uploadCtx.file,
                function (pct) { _setUploadProgress('2/3 上传到对象存储...', Math.max(10, pct * 0.85)); }
            );
        }).then(function (resp) {
            _appendUploadLog('OSS PUT 成功 (HTTP ' + resp.status + ')', 'success');
            // 3) confirm-upload
            _setUploadProgress('3/3 服务端校验...', 92);
            return window.Api.experts.confirmUpload(uploadCtx.versionId, {
                client_sha256: uploadCtx.sha256,
                client_size: uploadCtx.file.size,
            });
        }).then(function (version) {
            _appendUploadLog('confirm-upload 成功：' +
                'sha256=' + version.artifact_sha256.slice(0, 12) + '... · ' +
                'size=' + version.artifact_size, 'success');
            _setUploadProgress('完成', 100);
            showToast('上传成功！', 'success');
            // 刷新版本列表
            if (state.current) loadVersions(state.current.id);
            // 2 秒后自动关闭
            setTimeout(function () {
                if (document.getElementById('upload-modal').classList.contains('open')) {
                    closeUploadModal();
                }
            }, 2000);
        }).catch(function (err) {
            _appendUploadLog('失败: ' + (err.message || err), 'error');
            showToast('上传失败: ' + (err.message || err), 'error');
            _setUploadProgress('失败', 0);
        }).then(function () {
            uploadCtx.busy = false;
            startBtn.disabled = false;
            startBtn.textContent = '开始上传';
            cancelBtn.textContent = '关闭';
        });
    }

    function publishVersion(versionId) {
        confirmDialog({
            title: '发布版本',
            message: '发布后客户端将可看到该版本。确定发布？',
            okText: '发布'
        }).then(function (ok) {
            if (!ok) return;
            window.Api.experts.publishVersion(versionId).then(function () {
                showToast('已发布', 'success');
                return loadVersions(state.current.id);
            }).catch(function (err) {
                showToast((err && err.message) || '发布失败', 'error');
            });
        });
    }

    function unpublishVersion(versionId) {
        confirmDialog({
            title: '取消发布',
            message: '取消发布后客户端将无法再访问该版本。',
            okText: '取消发布',
            danger: true
        }).then(function (ok) {
            if (!ok) return;
            window.Api.experts.unpublishVersion(versionId).then(function () {
                showToast('已取消发布', 'success');
                return loadVersions(state.current.id);
            });
        });
    }

    function editVersion(versionId) {
        if (state.current) openVersionModal(state.current.id, versionId);
    }

    // ============================================================
    // 事件绑定
    // ============================================================
    function bindEvents() {
        if (_eventsBound) return;
        _eventsBound = true;
        // 过滤器
        document.getElementById('expert-kind-filter').addEventListener('change', function (e) {
            state.filters.kind = e.target.value;
            loadExperts();
        });
        document.getElementById('expert-status-filter').addEventListener('change', function (e) {
            state.filters.status = e.target.value;
            loadExperts();
        });
        document.getElementById('expert-category-filter').addEventListener('change', function (e) {
            state.filters.category = e.target.value;
            loadExperts();
        });
        var search = document.getElementById('expert-search-input');
        var searchTimer = null;
        search.addEventListener('input', function (e) {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(function () {
                state.filters.keyword = e.target.value.trim();
                renderList();
            }, 200);
        });
        document.getElementById('expert-search-clear').addEventListener('click', function () {
            search.value = '';
            state.filters.keyword = '';
            renderList();
        });

        // btn-add-expert 已合并到 btn-design-wizard（向导式创建）
        // btn-add-version-from-list 已移除，版本管理通过抽屉操作

        // 抽屉关闭
        document.getElementById('expert-drawer-overlay').addEventListener('click', closeDrawer);

        // 抽屉 tab 切换
        document.querySelectorAll('.expert-drawer-tab').forEach(function (el) {
            el.addEventListener('click', function () {
                switchTab(el.getAttribute('data-tab'));
            });
        });

        // 专家表单
        document.getElementById('expert-form-kind').addEventListener('change', toggleKindFields);
        document.getElementById('expert-form-add-member').addEventListener('click', function () {
            addTeamMemberRow();
        });

        // 编辑 modal：图标/封面上传卡片
        _bindEditAssetCard('edit-icon-card', 'edit-icon-file', 'icon');
        _bindEditAssetCard('edit-cover-card', 'edit-cover-file', 'cover');

        // 专家表单 save/close
        document.getElementById('expert-modal-cancel').addEventListener('click', closeExpertModal);
        document.getElementById('expert-modal-save').addEventListener('click', submitExpertForm);
        document.getElementById('expert-modal-close').addEventListener('click', closeExpertModal);
        // 版本表单（已废弃）元素可能已被移除，加保护
        var vc = document.getElementById('version-modal-cancel');
        if (vc) vc.addEventListener('click', closeVersionModal);
        var vs = document.getElementById('version-modal-save');
        if (vs) vs.addEventListener('click', submitVersionForm);
        var vx = document.getElementById('version-modal-close');
        if (vx) vx.addEventListener('click', closeVersionModal);

        // 抽屉内"创建版本"
        document.getElementById('expert-drawer-add-version').addEventListener('click', function () {
            if (state.current) openVersionModal(state.current.id);
        });

        // 抽屉内"编辑专家"
        document.getElementById('expert-drawer-edit').addEventListener('click', function () {
            if (state.current) openExpertModal(state.current.id);
        });

        // 重新加载
        document.getElementById('expert-reload-btn').addEventListener('click', loadExperts);

        // 上传模态框事件
        var uploadDropzone = document.getElementById('upload-dropzone');
        var uploadFileInput = document.getElementById('upload-file');
        uploadDropzone.addEventListener('click', function () { uploadFileInput.click(); });
        uploadFileInput.addEventListener('change', function () {
            _onUploadFilePicked(uploadFileInput.files && uploadFileInput.files[0]);
        });
        uploadDropzone.addEventListener('dragover', function (e) {
            e.preventDefault();
            uploadDropzone.style.borderColor = 'var(--color-primary)';
        });
        uploadDropzone.addEventListener('dragleave', function () {
            uploadDropzone.style.borderColor = '';
        });
        uploadDropzone.addEventListener('drop', function (e) {
            e.preventDefault();
            uploadDropzone.style.borderColor = '';
            var file = e.dataTransfer.files && e.dataTransfer.files[0];
            if (file) _onUploadFilePicked(file);
        });
        document.getElementById('upload-modal-cancel').addEventListener('click', closeUploadModal);
        document.getElementById('upload-modal-close').addEventListener('click', closeUploadModal);
        document.getElementById('upload-modal-start').addEventListener('click', startUpload);

        // 设计向导
        document.getElementById('btn-design-wizard').addEventListener('click', openDesignWizard);
        document.getElementById('design-wizard-close').addEventListener('click', closeDesignWizard);
        document.getElementById('wiz-cancel').addEventListener('click', closeDesignWizard);
        document.getElementById('wiz-prev').addEventListener('click', wizardPrev);
        document.getElementById('wiz-next').addEventListener('click', wizardNext);
        document.getElementById('wiz-publish').addEventListener('click', wizardPublish);
        document.getElementById('wiz-slug-auto').addEventListener('click', wizardAutoSlug);
        document.getElementById('wiz-name').addEventListener('input', function () {
            if (!wizardState.slugManuallyEdited) {
                document.getElementById('wiz-slug').value = _slugify(document.getElementById('wiz-name').value);
            }
        });
        document.getElementById('wiz-slug').addEventListener('input', function () {
            wizardState.slugManuallyEdited = true;
        });
        document.querySelectorAll('input[name="wiz-kind"]').forEach(function (r) {
            r.addEventListener('change', wizardOnKindChange);
        });
        _bindAssetCard('wiz-icon-card', 'wiz-icon-file', 'icon');
        _bindAssetCard('wiz-cover-card', 'wiz-cover-file', 'cover');
    }

    function _bindEditAssetCard(cardId, inputId, purpose) {
        var card = document.getElementById(cardId);
        var fileInput = document.getElementById(inputId);
        if (!card || !fileInput) return;
        card.addEventListener('click', function (e) {
            if (e.target.tagName === 'IMG') return;
            fileInput.click();
        });
        fileInput.addEventListener('change', function () {
            _editOnAssetPicked(purpose, fileInput.files && fileInput.files[0]);
        });
    }

    function _bindAssetCard(cardId, inputId, purpose) {
        var card = document.getElementById(cardId);
        var fileInput = document.getElementById(inputId);
        if (!card || !fileInput) return;
        card.addEventListener('click', function (e) {
            // 防止点预览图时重新打开选择
            if (e.target.tagName === 'IMG') return;
            fileInput.click();
        });
        fileInput.addEventListener('change', function () {
            wizardOnAssetPicked(purpose, fileInput.files && fileInput.files[0]);
        });
    }

    // ============================================================
    // 设计向导（4 步：基本信息 → 启动配置 → 资源上传 → 预览发布）
    // 资源上传步骤不再要求用户打包 ZIP，只要求上传图标 + 封面，
    // 由后端自动组装 manifest.json + prompts/system.md + assets/* 并打包。
    // ============================================================
    var wizardState = {
        step: 1,
        categories: [],
        availableExperts: [],
        // 表单数据
        data: {
            kind: 'expert',
            name: '',
            slug: '',
            category: '',
            summary: '',
            description: '',
            launch_target: 'chat',
            is_featured: false,
            version: '1.0.0',
            release_notes: '',
            system_prompt: '',
            team_members: [],   // [{expert_id, role_name, is_captain, sort_order}]
            // 资源（OSS object_key，由前端上传到 OSS 后写入）
            icon: { file: null, objectKey: null, uploaded: false },
            cover: { file: null, objectKey: null, uploaded: false },
        },
        // 服务端结果
        createdExpertId: null,
        published: false,
        slugManuallyEdited: false,
    };

    function _slugify(s) {
        if (!s) return '';
        // 尽量从名称中提取拉丁字符、数字作为 slug 基础
        var alnum = String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
        if (alnum && alnum.length >= 1) return alnum.substring(0, 100);
        // 纯中文/emoji 等 → 无法自动生成有意义的 slug → 留空让用户填写
        return '';
    }

    function openDesignWizard() {
        // 加载分类 + 可选成员（仅 team 时使用）
        Promise.all([
            loadCategories().then(function (cats) { wizardState.categories = cats; }),
            loadAvailableExperts().then(function (es) { wizardState.availableExperts = es; }),
        ]).then(function () {
            // 重置 state
            wizardState.step = 1;
            wizardState.data = {
                kind: 'expert', name: '', slug: '', category: '',
                summary: '', description: '', launch_target: 'chat',
                is_featured: false, version: '1.0.0', release_notes: '',
                system_prompt: '', team_members: [],
                icon: { file: null, objectKey: null, uploaded: false },
                cover: { file: null, objectKey: null, uploaded: false },
            };
            wizardState.createdExpertId = null;
            wizardState.published = false;
            wizardState.slugManuallyEdited = false;
            // 隐藏进度条
            var p = document.getElementById('wiz-upload-progress');
            if (p) p.style.display = 'none';
            // 重置上传卡片 UI
            ['icon', 'cover'].forEach(function (p) {
                var fi = document.getElementById('wiz-' + p + '-file');
                if (fi) fi.value = '';
                var emptyEl = document.getElementById('wiz-' + p + '-empty');
                var previewEl = document.getElementById('wiz-' + p + '-preview');
                if (emptyEl) emptyEl.style.display = '';
                if (previewEl) previewEl.style.display = 'none';
            });
            _wizPopulateCategories();
            _wizRenderTeamMembers();
            _wizShowStep(1);
            var modal = document.getElementById('design-wizard-modal');
            if (modal) {
                modal.classList.add('active');
            } else {
                showToast('加载向导弹窗失败，请刷新重试', 'error');
            }
        }).catch(function (err) {
            if (window.console) console.error('[openDesignWizard]', err);
            showToast('打开创建向导失败: ' + (err && err.message ? err.message : String(err)), 'error');
        });
    }

    function closeDesignWizard() {
        var d = wizardState.data || {};
        if ((d.icon && d.icon.file && !d.icon.uploaded) || (d.cover && d.cover.file && !d.cover.uploaded)) {
            if (!confirm('资源尚未上传完成，确定要关闭吗？')) return;
        }
        document.getElementById('design-wizard-modal').classList.remove('active');
    }

    function loadAvailableExperts() {
        // 用 list 端点拿全量
        return window.Api.experts.list().then(function (data) {
            // data 是 {experts: [...], categories: [...]} 或纯列表
            var arr = (data && data.experts) || (Array.isArray(data) ? data : []);
            return arr.filter(function (e) { return e.kind === 'expert' && e.status !== 'archived'; });
        }).catch(function () { return []; });
    }

    function _wizPopulateCategories() {
        var sel = document.getElementById('wiz-category');
        sel.innerHTML = (wizardState.categories || []).map(function (c) {
            return '<option value="' + c.id + '">' + escapeHtml(c.name) + '</option>';
        }).join('');
    }

    function _wizRenderTeamMembers() {
        var box = document.getElementById('wiz-team-members');
        var list = wizardState.availableExperts || [];
        if (!list.length) {
            box.innerHTML = '<div style="padding:12px;color:var(--color-text-muted);font-size:12px;">暂无可加入的专家。请先创建一些单专家。</div>';
            return;
        }
        box.innerHTML = list.map(function (e) {
            return '<div class="wizard-team-item" data-eid="' + e.id + '">' +
                '<input type="checkbox" class="member-check" data-eid="' + e.id + '">' +
                '<span class="wizard-team-item-name">' + escapeHtml(e.name) + ' <code style="font-size:11px;opacity:0.6;">' + escapeHtml(e.slug) + '</code></span>' +
                '<input type="text" class="member-role" data-eid="' + e.id + '" placeholder="角色名">' +
                '<label style="font-size:11px;display:flex;align-items:center;gap:2px;"><input type="checkbox" class="member-captain" data-eid="' + e.id + '">团长</label>' +
            '</div>';
        }).join('');
    }

    function _wizShowStep(n) {
        wizardState.step = n;
        document.querySelectorAll('.wizard-panel').forEach(function (p) {
            p.style.display = parseInt(p.getAttribute('data-panel'), 10) === n ? '' : 'none';
        });
        document.querySelectorAll('.wizard-step').forEach(function (s) {
            var sn = parseInt(s.getAttribute('data-step'), 10);
            s.classList.remove('active', 'done');
            if (sn < n) s.classList.add('done');
            else if (sn === n) s.classList.add('active');
        });
        document.getElementById('wiz-prev').style.display = n > 1 ? '' : 'none';
        document.getElementById('wiz-next').style.display = n < 4 ? '' : 'none';
        document.getElementById('wiz-publish').style.display = n === 4 ? '' : 'none';
        if (n === 4) _wizRefreshSummary();
    }

    function wizardOnKindChange() {
        var kind = document.querySelector('input[name="wiz-kind"]:checked').value;
        wizardState.data.kind = kind;
        document.getElementById('wiz-team-section').style.display = kind === 'team' ? '' : 'none';
    }

    function wizardAutoSlug() {
        var name = document.getElementById('wiz-name').value;
        document.getElementById('wiz-slug').value = _slugify(name);
        wizardState.slugManuallyEdited = false;
    }

    function wizardPrev() {
        if (wizardState.step > 1) _wizShowStep(wizardState.step - 1);
    }

    function wizardNext() {
        if (!_wizValidateStep(wizardState.step)) return;
        _wizCollectStep(wizardState.step);
        if (wizardState.step === 1) {
            // 立即创建 Expert（不发布）
            _wizCreateExpert().then(function () {
                _wizShowStep(2);
            }).catch(function (err) {
                _wizShowErrors([err.message || String(err)]);
            });
        } else {
            _wizShowStep(wizardState.step + 1);
        }
    }

    function _wizValidateStep(n) {
        var errors = [];
        if (n === 1) {
            var name = document.getElementById('wiz-name').value.trim();
            var slug = document.getElementById('wiz-slug').value.trim();
            var cat = document.getElementById('wiz-category').value;
            if (!name) errors.push('请输入名称');
            if (!slug) errors.push('请输入 slug');
            else if (!/^[a-z0-9][a-z0-9_\-]{0,99}$/.test(slug)) errors.push('slug 只能包含小写字母、数字、下划线、连字符，且以字母或数字开头');
            if (!cat) errors.push('请选择分类');
        } else if (n === 2) {
            var kind = wizardState.data.kind;
            if (kind === 'team' && wizardState.data.team_members.length === 0) {
                errors.push('请至少勾选一个团队成员');
            }
        } else if (n === 3) {
            var ver = document.getElementById('wiz-version').value.trim();
            var sp = document.getElementById('wiz-system-prompt').value.trim();
            if (!ver) errors.push('请输入版本号');
            if (!sp) errors.push('请填写系统提示词（system prompt）');
            if (!wizardState.data.icon || !wizardState.data.icon.file) errors.push('请上传图标');
            if (!wizardState.data.cover || !wizardState.data.cover.file) errors.push('请上传封面');
        }
        if (errors.length) { _wizShowErrors(errors); return false; }
        _wizShowErrors([]);
        return true;
    }

    function _wizShowErrors(arr) {
        var box = document.getElementById('wiz-errors');
        if (!arr || !arr.length) { box.style.display = 'none'; box.innerHTML = ''; return; }
        box.style.display = '';
        box.innerHTML = arr.map(function (m) { return '• ' + escapeHtml(m); }).join('<br>');
    }

    function _wizCollectStep(n) {
        if (n === 1) {
            wizardState.data.name = document.getElementById('wiz-name').value.trim();
            wizardState.data.slug = document.getElementById('wiz-slug').value.trim();
            wizardState.data.category = document.getElementById('wiz-category').value;
            wizardState.data.summary = document.getElementById('wiz-summary').value.trim();
            wizardState.data.description = document.getElementById('wiz-description').value.trim();
        } else if (n === 2) {
            wizardState.data.launch_target = document.getElementById('wiz-launch-target').value;
            wizardState.data.is_featured = document.getElementById('wiz-featured').checked;
            // 收集 team members
            if (wizardState.data.kind === 'team') {
                var members = [];
                var sortOrder = 1;
                document.querySelectorAll('.wizard-team-item').forEach(function (row) {
                    var chk = row.querySelector('.member-check');
                    if (chk && chk.checked) {
                        members.push({
                            expert_id: parseInt(chk.getAttribute('data-eid'), 10),
                            role_name: (row.querySelector('.member-role').value || '').trim(),
                            is_captain: !!(row.querySelector('.member-captain') && row.querySelector('.member-captain').checked),
                            sort_order: sortOrder++,
                        });
                    }
                });
                wizardState.data.team_members = members;
            } else {
                wizardState.data.team_members = [];
            }
        } else if (n === 3) {
            wizardState.data.version = document.getElementById('wiz-version').value.trim();
            wizardState.data.release_notes = document.getElementById('wiz-release-notes').value.trim();
            wizardState.data.system_prompt = document.getElementById('wiz-system-prompt').value;
            // 图标/封面在 wizardOnAssetPicked 中已经写到 d.icon / d.cover.file
        }
    }

    function _wizCreateExpert() {
        var d = wizardState.data;
        var payload = {
            slug: d.slug, name: d.name, kind: d.kind,
            category: parseInt(d.category, 10) || null,
            summary: d.summary, description: d.description,
            default_launch_target: d.launch_target,
            is_featured: d.is_featured,
        };
        return window.Api.experts.create(payload).then(function (created) {
            wizardState.createdExpertId = created.id;
            // 团队成员（通过 team-members 端点逐一添加）
            if (d.kind === 'team' && d.team_members.length) {
                return Promise.all(d.team_members.map(function (tm) {
                    return window.Api.apiRequest('/api/experts/admin/' + created.id + '/team-members/', {
                        method: 'POST',
                        body: JSON.stringify({
                            member_expert: tm.expert_id,
                            role_name: tm.role_name,
                            sort_order: tm.sort_order,
                            is_captain: tm.is_captain,
                        }),
                    });
                })).then(function () { return created; });
            }
            return created;
        });
    }

    function wizardOnAssetPicked(purpose, file) {
        if (!file) return;
        if (!/^image\//.test(file.type)) {
            showToast('请选择图片文件（PNG / JPG / WEBP）', 'warning');
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            showToast('图片不能超过 5 MiB', 'warning');
            return;
        }
        var d = wizardState.data;
        d[purpose] = { file: file, objectKey: null, uploaded: false };

        // 显示本地预览
        var emptyEl = document.getElementById('wiz-' + purpose + '-empty');
        var previewEl = document.getElementById('wiz-' + purpose + '-preview');
        var imgEl = document.getElementById('wiz-' + purpose + '-img');
        var nameEl = document.getElementById('wiz-' + purpose + '-name');
        if (emptyEl) emptyEl.style.display = 'none';
        if (previewEl) previewEl.style.display = '';
        if (imgEl) {
            imgEl.src = URL.createObjectURL(file);
        }
        if (nameEl) nameEl.textContent = file.name + ' (' + formatBytes(file.size) + ')';
    }

    function _wizSetProgress(label, pct) {
        document.getElementById('wiz-upload-progress').style.display = '';
        document.getElementById('wiz-upload-progress-label').textContent = label;
        document.getElementById('wiz-upload-progress-pct').textContent = pct + '%';
        document.getElementById('wiz-upload-progress-bar').style.width = pct + '%';
    }

    function _wizRefreshSummary() {
        var d = wizardState.data;
        document.getElementById('wiz-sum-kind').textContent = d.kind === 'team' ? '专家团' : '单专家';
        document.getElementById('wiz-sum-name').textContent = d.name;
        document.getElementById('wiz-sum-slug').textContent = d.slug;
        var catName = (wizardState.categories || []).find(function (c) { return c.id === parseInt(d.category, 10); });
        document.getElementById('wiz-sum-category').textContent = catName ? catName.name : d.category;
        document.getElementById('wiz-sum-version').textContent = d.version;
        var promptEl = document.getElementById('wiz-sum-prompt');
        if (promptEl) {
            var p = d.system_prompt || '';
            promptEl.textContent = p ? (p.length > 60 ? p.slice(0, 60) + '…' : p) : '（未填）';
        }
        var iconEl = document.getElementById('wiz-sum-icon');
        if (iconEl) iconEl.textContent = d.icon && d.icon.file ? d.icon.file.name : '未上传';
        var coverEl = document.getElementById('wiz-sum-cover');
        if (coverEl) coverEl.textContent = d.cover && d.cover.file ? d.cover.file.name : '未上传';
        if (d.kind === 'team') {
            document.getElementById('wiz-sum-team-row').style.display = '';
            var names = (d.team_members || []).map(function (tm) {
                var exp = (wizardState.availableExperts || []).find(function (e) { return e.id === tm.expert_id; });
                return (exp ? exp.name : ('#' + tm.expert_id)) + (tm.is_captain ? ' (团长)' : '') + (tm.role_name ? ' [' + tm.role_name + ']' : '');
            });
            document.getElementById('wiz-sum-team').textContent = names.join('、') || '（无）';
        } else {
            document.getElementById('wiz-sum-team-row').style.display = 'none';
        }
    }

    // 上传一个资源（icon / cover）：调 asset-upload-url 拿签名 URL → xhrPutWithProgress
    function _wizUploadAsset(purpose) {
        var d = wizardState.data;
        var asset = d[purpose];
        if (!asset || !asset.file) return Promise.reject(new Error('请先选择' + (purpose === 'icon' ? '图标' : '封面')));
        if (asset.uploaded) return Promise.resolve(asset.objectKey);

        var objectKey;
        return window.Api.experts.assetUploadUrl(
            wizardState.createdExpertId, purpose, asset.file.type || 'image/png'
        ).then(function (sign) {
            // 把后端返回的 object_key 存到 asset
            asset.objectKey = sign.object_key;
            objectKey = sign.object_key;
            _wizSetProgress('上传' + (purpose === 'icon' ? '图标' : '封面') + '...', 5);
            return window.Api.xhrPutWithProgress(
                sign.upload_url, sign.headers, asset.file,
                function (pct) { _wizSetProgress('上传' + (purpose === 'icon' ? '图标' : '封面') + '...', pct); }
            );
        }).then(function () {
            asset.uploaded = true;
            // ★★★ 关键修复：上传后立即将 OSS key 持久化到 expert 记录 ★★★
            // 这样即使向导中途关闭，编辑时也能复用已有图标/封面 OSS key
            var field = purpose === 'icon' ? 'icon_url' : 'cover_url';
            var updatePayload = {};
            updatePayload[field] = objectKey;
            return window.Api.experts.update(wizardState.createdExpertId, updatePayload);
        }).then(function () {
            return objectKey;
        });
    }

    function wizardPublish() {
        if (!wizardState.createdExpertId) {
            _wizShowErrors(['尚未创建专家，请回到上一步']);
            return;
        }
        var d = wizardState.data;
        if (!d.system_prompt || !d.system_prompt.trim()) {
            _wizShowErrors(['请填写系统提示词（system prompt）']);
            return;
        }
        if (!d.icon || !d.icon.file) {
            _wizShowErrors(['请上传图标']);
            return;
        }
        if (!d.cover || !d.cover.file) {
            _wizShowErrors(['请上传封面']);
            return;
        }
        var btn = document.getElementById('wiz-publish');
        btn.disabled = true; btn.textContent = '处理中...';
        _wizShowErrors([]);

        var iconKey, coverKey;
        // 1) 上传 icon
        _wizUploadAsset('icon')
            .then(function (k) { iconKey = k; return _wizUploadAsset('cover'); })
            .then(function (k) { coverKey = k; })
            .then(function () {
                _wizSetProgress('服务端打包中...', 10);
                // 2) 调 wizard-publish：后端自动打包 + 入库 + 发布
                return window.Api.experts.wizardPublish(wizardState.createdExpertId, {
                    version: d.version,
                    system_prompt: d.system_prompt,
                    release_notes: d.release_notes,
                    icon_asset_key: iconKey,
                    cover_asset_key: coverKey,
                    starter_prompts: [],
                    default_skills: [],
                });
            })
            .then(function (resp) {
                _wizSetProgress('完成', 100);
                wizardState.published = true;
                showToast('发布成功！' + (resp && resp.size ? ' (' + formatBytes(resp.size) + ')' : ''), 'success');
                document.getElementById('design-wizard-modal').classList.remove('active');
                if (state && typeof loadExperts === 'function') loadExperts();
            })
            .catch(function (err) {
                _wizShowErrors([err && err.message ? err.message : String(err)]);
            })
            .then(function () {
                btn.disabled = false; btn.textContent = '发布';
            });
    }

    // ============================================================
    // 入口
    // ============================================================
    function init() {
        if (window.console && console.log) console.log('[ExpertMgmt] init()');
        bindEvents();
        Promise.all([loadCategories(), loadExperts()]).then(function () {
            if (window.console && console.log) console.log('[ExpertMgmt] init done');
        }).catch(function (e) {
            if (window.console && console.error) console.error('[ExpertMgmt] init fail', e);
        });
    }

    return {
        init: init,
        // 暴露给 inline 处理器
        loadExperts: loadExperts,
        openDrawer: openDrawer,
        openExpertModal: openExpertModal,
        openDesignWizard: openDesignWizard
    };
})();
