import { vi } from 'vitest';

// Mock window.Toast
window.Toast = {
  show: vi.fn(),
};

// Mock window.Utils
window.Utils = {
  getCookie: vi.fn(() => 'mock-csrftoken'),
};

// Mock window.AppState
window.AppState = { adminUser: null };

// Mock localStorage
const store = {};
Object.defineProperty(window, 'localStorage', {
  value: {
    getItem: vi.fn((key) => store[key] ?? null),
    setItem: vi.fn((key, val) => { store[key] = String(val); }),
    removeItem: vi.fn((key) => { delete store[key]; }),
    clear: vi.fn(() => { Object.keys(store).forEach(k => delete store[k]); }),
  },
  writable: true,
});
