// AIRA — Centralized API Client
const _isLocalHost = ['localhost', '127.0.0.1', ''].includes(window.location.hostname);
const API_BASE = (window.location.origin && window.location.origin.startsWith('http') && !(_isLocalHost && window.location.port && window.location.port !== '8000'))
  ? window.location.origin
  : `http://${window.location.hostname || '127.0.0.1'}:8000`;

// Ensure direct fetch('/api/...') calls also include Authorization header, route to backend on Live Server, and handle 401 expiry
if (typeof window !== 'undefined' && typeof window.fetch === 'function') {
  const _origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init = {}) {
    let url = typeof input === 'string' ? input : (input instanceof Request ? input.url : '');
    const isApiCall = url.startsWith('/api/') || url.startsWith(window.location.origin + '/api/') || url.startsWith(API_BASE + '/api/');
    if (API_BASE !== window.location.origin) {
      if (typeof input === 'string' && input.startsWith('/api/')) {
        input = `${API_BASE}${input}`;
      } else if (input instanceof Request && input.url.startsWith(window.location.origin + '/api/')) {
        input = new Request(input.url.replace(window.location.origin, API_BASE), input);
      }
    }
    if (isApiCall) {
      const token = (() => { try { return localStorage.getItem('aira_token'); } catch (e) { return null; } })();
      if (token) {
        init = { ...init, headers: { ...(init.headers || {}), Authorization: `Bearer ${token}` } };
      }
    }
    const res = await _origFetch(input, init);
    if (isApiCall && res.status === 401 && !url.includes('/api/auth/')) {
      try {
        localStorage.removeItem('aira_token');
        localStorage.removeItem('aira_user');
      } catch (e) {}
      if (!window.location.pathname.endsWith('index.html') && window.location.pathname !== '/') {
        window.location.href = 'index.html';
      }
    }
    return res;
  };
}

function getAuthHeaders(extra = {}) {
  const headers = { ...extra };
  try {
    const token = localStorage.getItem('aira_token');
    if (token) headers['Authorization'] = `Bearer ${token}`;
  } catch (e) {}
  return headers;
}

const api = {
  async get(endpoint) {
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        headers: getAuthHeaders()
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`GET ${endpoint} failed:`, err);
      throw err;
    }
  },

  async post(endpoint, data = {}) {
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(data)
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`POST ${endpoint} failed:`, err);
      throw err;
    }
  },

  async put(endpoint, data = {}) {
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'PUT',
        headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(data)
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`PUT ${endpoint} failed:`, err);
      throw err;
    }
  },

  async patch(endpoint, data = {}) {
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'PATCH',
        headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(data)
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`PATCH ${endpoint} failed:`, err);
      throw err;
    }
  },

  async delete(endpoint) {
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'DELETE',
        headers: getAuthHeaders()
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`DELETE ${endpoint} failed:`, err);
      throw err;
    }
  },

  async uploadFile(endpoint, file) {
    try {
      const formData = new FormData();
      formData.append('file', file);
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: formData
      });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      return await res.json();
    } catch (err) {
      console.error(`Upload ${endpoint} failed:`, err);
      throw err;
    }
  }
};

