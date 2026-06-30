import { describe, it, expect, vi, beforeEach } from 'vitest';

// Load api.js (assumes it registers window.Api)
import { readFileSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const apiJs = readFileSync(resolve(__dirname, '../js/api.js'), 'utf-8');

// The api.js expects window.Utils to exist
beforeEach(() => {
  vi.restoreAllMocks();
  // Re-evaluate api.js to get fresh window.Api each time
  // But since it uses define-once pattern, we just evaluate once in setup
});

// We need to evaluate api.js in the jsdom context
// Since it's an IIFE, we can eval it
function loadApi() {
  // Clear existing Api
  delete window.Api;
  // Prevent Strictest-Eval error in test
  const src = apiJs.replace('use strict', '');
  (0, eval)(src);
  return window.Api;
}

describe('Api.apiRequest', () => {
  it('returns data on code=0', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 0, data: { id: 1, name: 'test' } }),
    });
    const result = await api.apiRequest('/test/');
    expect(result).toEqual({ id: 1, name: 'test' });
    expect(window.Toast.show).not.toHaveBeenCalled();
  });

  it('handles 401 by clearing auth and redirecting to login', async () => {
    const api = loadApi();
    // Setup login page elements
    document.body.innerHTML = `
      <div id="login-page" style="display:none"></div>
      <div id="admin-layout" style="display:"></div>
    `;
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 401, message: '未登录' }),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('未登录');
    expect(document.getElementById('login-page').style.display).toBe('');
    expect(document.getElementById('admin-layout').style.display).toBe('none');
  });

  it('handles 403 with toast', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 403, message: '权限不足' }),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('权限不足');
    expect(window.Toast.show).toHaveBeenCalledWith('权限不足', 'error');
  });

  it('handles 400 with warning toast', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 400, message: '请求参数错误' }),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('请求参数错误');
    expect(window.Toast.show).toHaveBeenCalledWith('请求参数错误', 'warning');
  });

  it('handles 500 error code with toast', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 500, message: '服务器错误' }),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('服务器错误');
    expect(window.Toast.show).toHaveBeenCalledWith('服务器错误，请稍后重试', 'error');
  });

  it('handles HTTP 500 server error', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      json: () => Promise.resolve({}),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('服务器错误');
    expect(window.Toast.show).toHaveBeenCalledWith('服务器错误，请稍后重试', 'error');
  });

  it('handles network error', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockRejectedValue(new Error('网络连接失败'));
    await expect(api.apiRequest('/test/')).rejects.toThrow('网络连接失败');
    expect(window.Toast.show).toHaveBeenCalledWith('网络连接失败，请检查网络', 'error');
  });

  it('handles unknown error code', async () => {
    const api = loadApi();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ code: 999, message: '未知错误' }),
    });
    await expect(api.apiRequest('/test/')).rejects.toThrow('未知错误');
  });
});
