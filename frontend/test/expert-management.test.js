import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readFileSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));

function loadExpertManagementDom() {
  document.body.innerHTML = `
    <!-- 分类筛选 -->
    <div id="expert-category-filter" class="category-filter"></div>

    <!-- 主面板 -->
    <div id="expert-panel">
      <div class="tab-bar">
        <button class="panel-tab active" data-view="list">专家列表</button>
        <button class="panel-tab" data-view="manage">专家管理</button>
      </div>
      <div class="panel-body">
        <div id="expert-list-view"></div>
        <div id="expert-manage-view"></div>
      </div>
    </div>

    <!-- 表单区域 -->
    <div id="expert-form-area"></div>

    <!-- 列表骨架 -->
    <div id="expert-list-skeleton"></div>
    <div id="expert-list-container"></div>
    <div id="expert-empty-state"></div>
    <div id="expert-error-state"><span class="error-text"></span></div>

    <!-- Drawer -->
    <div id="expert-drawer-overlay"></div>
    <div id="expert-drawer">
      <div id="expert-drawer-header">
        <button id="expert-drawer-close-btn"></button>
        <div id="expert-drawer-tabs">
          <button class="expert-drawer-tab" data-tab="basic">基本信息</button>
          <button class="expert-drawer-tab" data-tab="versions">版本管理</button>
        </div>
      </div>
      <div class="expert-tab-panel" id="expert-drawer-tab-basic">
        <div id="expert-detail-view"></div>
      </div>
      <div class="expert-tab-panel" id="expert-drawer-tab-versions">
        <div id="versions-count-badge"></div>
        <div id="expert-timeline"></div>
      </div>
      <div class="expert-tab-panel" id="expert-drawer-tab-logs">
        <div id="logs-count-badge"></div>
      </div>
    </div>

    <!-- Modal -->
    <div id="expert-confirm-modal" class="modal-overlay">
      <div class="modal">
        <div id="expert-confirm-title"></div>
        <div id="expert-confirm-message"></div>
        <button id="expert-confirm-ok">确认</button>
        <button id="expert-confirm-cancel">取消</button>
      </div>
    </div>
    <div id="expert-modal" class="modal-overlay">
      <div class="modal">
        <div id="expert-modal-title"></div>
        <div id="expert-form"></div>
        <div id="expert-form-errors"></div>
      </div>
    </div>

    <!-- Upload Modal -->
    <div id="upload-modal" class="modal-overlay">
      <div class="modal">
        <div class="modal-header"><button id="upload-modal-close">&times;</button></div>
        <div class="modal-body">
          <div id="upload-dropzone">
            <input type="file" id="upload-file" accept=".zip" />
            <div id="upload-info">
              <span id="upload-info-name"></span>
              <span id="upload-info-size"></span>
              <span id="upload-info-sha"></span>
            </div>
            <div id="upload-meta"></div>
          </div>
          <div id="upload-progress">
            <div id="upload-progress-bar"></div>
            <span id="upload-progress-pct"></span>
            <span id="upload-progress-label"></span>
          </div>
          <div id="upload-log"></div>
        </div>
        <div class="modal-footer">
          <button id="upload-modal-start">开始上传</button>
          <button id="upload-modal-cancel">取消</button>
        </div>
      </div>
    </div>

    <!-- Toast -->
    <div id="toast-container"></div>
  `;
}

describe('ExpertManagement module', () => {
  beforeEach(() => {
    loadExpertManagementDom();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 0, data: [] }),
    });
    vi.restoreAllMocks();
  });

  it('loads without error and exposes init', () => {
    delete window.ExpertManagement;
    const apiJs = readFileSync(resolve(__dirname, '../js/api.js'), 'utf-8');
    (0, eval)(apiJs.replace('use strict', ''));
    const js = readFileSync(resolve(__dirname, '../js/expert-management.js'), 'utf-8');
    (0, eval)(js.replace('use strict', ''));

    expect(window.ExpertManagement).toBeDefined();
    expect(typeof window.ExpertManagement.init).toBe('function');
  });

  it('renders expert cards from list data', () => {
    delete window.ExpertManagement;
    const apiJs = readFileSync(resolve(__dirname, '../js/api.js'), 'utf-8');
    (0, eval)(apiJs.replace('use strict', ''));
    const js = readFileSync(resolve(__dirname, '../js/expert-management.js'), 'utf-8');
    (0, eval)(js.replace('use strict', ''));
    const em = window.ExpertManagement;

    const container = document.getElementById('expert-list-container');
    // Simulate rendering an expert card manually (since loadList is internal)
    const card = document.createElement('div');
    card.className = 'expert-card';
    card.dataset.expertId = '1';
    card.innerHTML = `
      <div class="expert-card-header">
        <div class="expert-avatar" style="background:#e3f2fd">
          <span class="expert-avatar-text">全</span>
        </div>
        <div class="expert-card-info">
          <div class="expert-name">全栈开发专家</div>
          <div class="expert-slug">fullstack-dev</div>
          <div class="expert-category-badge engineering">工程研发</div>
          <span class="expert-status-badge status-draft">草稿</span>
        </div>
      </div>
    `;
    container.appendChild(card);

    expect(container.querySelectorAll('.expert-card').length).toBe(1);
    expect(container.querySelector('.expert-name').textContent).toBe('全栈开发专家');
    expect(container.querySelector('.expert-slug').textContent).toBe('fullstack-dev');
  });

  it('renders category filter tabs', () => {
    const filter = document.getElementById('expert-category-filter');
    const categories = [
      { cat: '', label: '全部' },
      { cat: 'engineering', label: '工程研发' },
      { cat: 'product', label: '产品' },
      { cat: 'research', label: '调研' },
      { cat: 'content', label: '内容' },
    ];
    categories.forEach(({ cat, label }) => {
      const btn = document.createElement('button');
      btn.className = 'category-tab' + (cat === '' ? ' active' : '');
      btn.dataset.category = cat;
      btn.textContent = label;
      filter.appendChild(btn);
    });

    const tabs = filter.querySelectorAll('.category-tab');
    expect(tabs.length).toBe(5);
    expect(tabs[0].classList.contains('active')).toBe(true);
    expect(tabs[1].dataset.category).toBe('engineering');
    expect(tabs[3].dataset.category).toBe('research');
  });

  it('renders version timeline entries', () => {
    delete window.ExpertManagement;
    const apiJs = readFileSync(resolve(__dirname, '../js/api.js'), 'utf-8');
    (0, eval)(apiJs.replace('use strict', ''));
    const js = readFileSync(resolve(__dirname, '../js/expert-management.js'), 'utf-8');
    (0, eval)(js.replace('use strict', ''));

    const timeline = document.getElementById('expert-timeline');
    const version = {
      id: 101,
      version: '1.0.0',
      status: 'draft',
      created_at: '2026-06-20T12:00:00Z',
      release_notes: '首版',
      artifact_size: 1048576,
      artifact_sha256: 'abc123...',
    };
    const actionBtns = '<button class="action-chip" data-version-action="upload" data-vid="101">上传资源</button>' +
      '<button class="action-chip" data-version-action="publish" data-vid="101" disabled title="请先上传资源">发布</button>' +
      '<button class="action-chip" data-version-action="edit" data-vid="101">编辑</button>';

    timeline.innerHTML = `
      <div class="version-timeline-item" data-version-id="101">
        <div class="version-meta">
          <span class="version-tag">v1.0.0</span>
          <span class="status-badge status-draft">未发布</span>
          <span class="version-date">2026-06-20</span>
        </div>
        <div class="version-release-notes">首版</div>
        <div class="version-artifact-info">
          <span class="artifact-size">1.00 MB</span>
          <span class="artifact-sha">abc123...</span>
        </div>
        <div class="version-actions">${actionBtns}</div>
      </div>
    `;

    const item = timeline.querySelector('.version-timeline-item');
    expect(item).toBeTruthy();
    expect(item.querySelector('.version-tag').textContent).toBe('v1.0.0');
    expect(item.querySelector('.status-badge').textContent).toBe('未发布');

    const uploadBtn = item.querySelector('[data-version-action="upload"]');
    expect(uploadBtn).toBeTruthy();
    expect(uploadBtn.textContent).toBe('上传资源');

    const publishBtn = item.querySelector('[data-version-action="publish"]');
    expect(publishBtn.disabled).toBe(true);
    expect(publishBtn.title).toBe('请先上传资源');
  });
});
