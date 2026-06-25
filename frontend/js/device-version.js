/**
 * 璁惧鐗堟湰绠＄悊椤甸潰閫昏緫妯″潡
 */
window.DeviceVersion = (function () {
    'use strict';

    var versions = [];

    /**
     * 鍒濆鍖栬澶囩増鏈鐞嗛〉闈?     */
    function init() {
        loadVersionList();
        bindEvents();
    }

    /**
     * 缁戝畾浜嬩欢
     */
    function bindEvents() {
        // 娣诲姞鐗堟湰鎸夐挳
        var addBtn = document.getElementById('btn-add-version');
        if (addBtn) {
            // 绉婚櫎鏃х洃鍚紝闃叉閲嶅缁戝畾
            var newBtn = addBtn.cloneNode(true);
            addBtn.parentNode.replaceChild(newBtn, addBtn);
            newBtn.addEventListener('click', showAddVersionModal);
        }
    }

    /**
     * 鍔犺浇鐗堟湰鍒楄〃
     */
    function loadVersionList() {
        var container = document.getElementById('version-list-container');
        var skeleton = document.getElementById('version-list-skeleton');

        if (skeleton) skeleton.style.display = '';
        if (container) container.innerHTML = '';

        window.Api.getVersionList().then(function (data) {
            if (skeleton) skeleton.style.display = 'none';

            // 鍚庣杩斿洖缁撴瀯锛歿 versions: [...] }锛坅pi.js 宸茶В鍖?data 瀛楁锛?            versions = (data && data.versions) || data || [];
            renderVersionList(container);
        }).catch(function () {
            if (skeleton) skeleton.style.display = 'none';
            if (container) {
                container.innerHTML =
                    '<div style="text-align:center;padding:48px 0;">' +
                    '<p style="color:#64748B;font-size:14px;margin:0 0 12px;">鏁版嵁鍔犺浇澶辫触</p>' +
                    '<button onclick="window.DeviceVersion.loadVersionList()" style="padding:8px 20px;background:#0891B2;color:#fff;border:none;border-radius:6px;font-size:14px;cursor:pointer;">閲嶆柊鍔犺浇</button>' +
                    '</div>';
            }
        });
    }

    /**
     * 娓叉煋鐗堟湰鍒楄〃琛ㄦ牸
     */
    function renderVersionList(container) {
        if (!container) return;
        if (!versions || versions.length === 0) {
            container.innerHTML =
                '<div style="text-align:center;padding:48px 0;color:#64748B;font-size:14px;">鏆傛棤鐗堟湰鏁版嵁</div>';
            return;
        }

        var html =
            '<div style="overflow-x:auto;">' +
            '<table style="width:100%;border-collapse:collapse;font-size:14px;">' +
            '<thead>' +
            '<tr style="background:#F8FAFC;border-bottom:2px solid #E2E8F0;">' +
            '<th style="padding:12px 16px;text-align:left;color:#64748B;font-weight:500;font-size:13px;width:20%;">鐗堟湰鍙?/th>' +
            '<th style="padding:12px 16px;text-align:left;color:#64748B;font-weight:500;font-size:13px;width:60%;">鐗堟湰閾炬帴</th>' +
            '<th style="padding:12px 16px;text-align:right;color:#64748B;font-weight:500;font-size:13px;width:20%;">鎿嶄綔</th>' +
            '</tr>' +
            '</thead>' +
            '<tbody>';

        for (var i = 0; i < versions.length; i++) {
            var v = versions[i];
            var versionDisplay = 'V' + (v.version || '');
            // 鍚庣瀛楁鍚嶆槸 release_url锛屽仛鍏煎鍥為€€鍒?url/download_url
            var releaseUrl = v.release_url || v.url || v.download_url || '#';
            // 鍙戝竷鐘舵€侊細is_published锛堝彂甯冨紑鍏筹級锛宨s_active锛堝惎鐢?杞笅绾匡紝鐙珛姒傚康锛?            var isPublished = !!v.is_published;
            var publishText = isPublished ? '宸插彂甯? : '鍙戝竷';
            var publishClass = isPublished
                ? 'opacity:0.5;cursor:not-allowed;background:#E2E8F0;color:#64748B;'
                : 'background:transparent;color:#22C55E;border:1px solid #22C55E;cursor:pointer;';
            var publishDisabled = isPublished ? 'disabled' : '';

            html +=
                '<tr class="version-row" style="transition:background-color 150ms ease;" ' +
                'onmouseover="this.style.backgroundColor=\'#ECFEFF\'" onmouseout="this.style.backgroundColor=\'\'">' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;">' +
                '<span style="font-weight:600;color:#1E293B;font-feature-settings:\'tnum\';">' + versionDisplay + '</span>' +
                '</td>' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;">' +
                '<a href="' + releaseUrl + '" target="_blank" style="color:#0891B2;text-decoration:none;font-size:14px;' +
                'display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:600px;" ' +
                'title="' + releaseUrl + '">' + releaseUrl + '</a>' +
                '</td>' +
                '<td style="padding:14px 16px;border-bottom:1px solid #E2E8F0;text-align:right;">' +
                '<button class="btn-publish" data-version-id="' + v.id + '" style="padding:6px 14px;border-radius:6px;font-size:13px;transition:all 150ms ease;margin-right:8px;' + publishClass + '" ' + publishDisabled + '>' + publishText + '</button>' +
                '<button class="btn-delete-version" data-version-id="' + v.id + '" data-version="' + v.version + '" style="padding:6px 14px;border:none;background:transparent;color:#EF4444;font-size:13px;cursor:pointer;transition:all 150ms ease;">鍒犻櫎</button>' +
                '</td>' +
                '</tr>';
        }

        html += '</tbody></table></div>';
        container.innerHTML = html;

        // 缁戝畾鍙戝竷鎸夐挳浜嬩欢
        container.querySelectorAll('.btn-publish:not([disabled])').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                var versionId = btn.getAttribute('data-version-id');
                publishVersion(versionId, btn);
            });
        });

        // 缁戝畾鍒犻櫎鎸夐挳浜嬩欢
        container.querySelectorAll('.btn-delete-version').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                var versionId = btn.getAttribute('data-version-id');
                var versionName = btn.getAttribute('data-version');
                deleteVersion(versionId, versionName);
            });
        });
    }

    /**
     * 鏄剧ず娣诲姞鐗堟湰妯℃€佹
     */
    function showAddVersionModal() {
        var contentHtml =
            '<div>' +
            '<div style="margin-bottom:16px;">' +
            '<label style="display:block;font-size:12px;color:#64748B;margin-bottom:6px;">鐗堟湰鍙?/label>' +
            '<div style="display:flex;align-items:center;border:1px solid #CBD5E1;border-radius:6px;transition:border-color 150ms ease;" id="version-input-wrapper">' +
            '<span style="padding:0 12px;color:#64748B;font-weight:600;font-size:14px;">V</span>' +
            '<input type="text" id="input-version" placeholder="1.0.0" style="flex:1;height:40px;border:none;outline:none;font-size:14px;color:#1E293B;padding-right:12px;background:transparent;" />' +
            '</div>' +
            '<p id="version-error" style="margin:4px 0 0;font-size:11px;color:#EF4444;display:none;">璇疯緭鍏ユ纭殑鐗堟湰鍙锋牸寮忥紝濡?1.0.0</p>' +
            '</div>' +
            '<div style="margin-bottom:16px;">' +
            '<label style="display:block;font-size:12px;color:#64748B;margin-bottom:6px;">鐗堟湰閾炬帴</label>' +
            '<input type="url" id="input-url" placeholder="https://..." style="width:100%;height:40px;padding:0 12px;border:1px solid #CBD5E1;border-radius:6px;font-size:14px;color:#1E293B;outline:none;transition:border-color 150ms ease;box-sizing:border-box;" />' +
            '<p id="url-error" style="margin:4px 0 0;font-size:11px;color:#EF4444;display:none;">璇疯緭鍏ユ湁鏁堢殑鐗堟湰閾炬帴</p>' +
            '</div>' +
            '</div>';

        window.Modal.show(
            '娣诲姞璁惧鐗堟湰',
            contentHtml,
            '纭畾',
            '鍙栨秷',
            function (closeModal) {
                var versionInput = document.getElementById('input-version');
                var urlInput = document.getElementById('input-url');
                var versionWrapper = document.getElementById('version-input-wrapper');
                var versionError = document.getElementById('version-error');
                var urlError = document.getElementById('url-error');

                // 鏍￠獙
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

                // 鎻愪氦
                window.Api.createVersion({
                    version: versionInput.value.trim(),
                    release_url: urlInput.value.trim()
                }).then(function () {
                    window.Toast.show('鐗堟湰娣诲姞鎴愬姛', 'success');
                    closeModal();
                    loadVersionList();
                }).catch(function () {
                    // 閿欒宸插湪 api.js 涓粺涓€澶勭悊
                });
            }
        );

        // 缁戝畾 blur 鏍￠獙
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
     * 鏍￠獙鐗堟湰鍙凤紙甯歌鏍￠獙锛?     */
    function validateVersion(version) {
        if (!version || !version.trim()) return false;
        var val = version.trim();
        if (val.length > 64) return false;
        return true;
    }

    /**
     * 鏍￠獙 URL 鏍煎紡锛堝父瑙?URL 鏍￠獙锛?     */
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
     * 鍙戝竷 / 鍙栨秷鍙戝竷鐗堟湰
     *
     * 閲嶈锛氳皟 Api.togglePublish(id, true/false)锛屽悗绔蛋浜嬪姟淇濇姢鐨勪笓鐢ㄦ帴鍙?     * 淇鍘嗗彶锛氭棭鏈熺増鏈鐢?Api.updateVersion(id, { is_active: true })锛?     * 浣?is_active 鏄?鏄惁鍚敤锛堣蒋涓嬬嚎锛?瀛楁锛宨s_published 鎵嶆槸"鏄惁宸插彂甯?
     */
    function publishVersion(versionId, btn) {
        if (btn.disabled) return;

        var originalText = btn.textContent;
        btn.disabled = true;
        btn.textContent = '鍙戝竷涓?..';

        window.Api.togglePublish(versionId, true).then(function () {
            btn.textContent = '宸插彂甯?;
            btn.style.cssText += 'opacity:0.5;cursor:not-allowed;background:#E2E8F0;color:#64748B;';
            btn.disabled = true;
            window.Toast.show('鐗堟湰鍙戝竷鎴愬姛', 'success');
        }).catch(function (err) {
            btn.disabled = false;
            btn.textContent = originalText || '鍙戝竷';
            window.Toast.show(err && err.message ? err.message : '鍙戝竷澶辫触', 'error');
        });
    }

    /**
     * 鍒犻櫎鐗堟湰
     */
    function deleteVersion(versionId, versionName) {
        var displayName = versionName ? 'V' + versionName : '璇ョ増鏈?;
        window.ConfirmDialog.show(
            '纭畾瑕佸垹闄ょ増鏈?' + displayName + ' 鍚楋紵<br><span style="font-size:12px;color:#64748B;">姝ゆ搷浣滀笉鍙挙閿€</span>',
            function () {
                window.Api.deleteVersion(versionId).then(function () {
                    window.Toast.show('鐗堟湰鍒犻櫎鎴愬姛', 'success');
                    loadVersionList();
                }).catch(function () {
                    // 閿欒宸插湪 api.js 涓粺涓€澶勭悊
                });
            },
            {
                title: '鍒犻櫎鐗堟湰',
                confirmText: '鍒犻櫎',
                cancelText: '鍙栨秷',
                danger: true
            }
        );
    }

    return {
        init: init,
        loadVersionList: loadVersionList
    };
})();
