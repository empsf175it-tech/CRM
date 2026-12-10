/* Meridian CRM — Fetch API Client (JWT + CSRF Session + Auto-Refresh + Downloads) */
window.Meridian = window.Meridian || {};

Meridian.state = {
  user: null,
  users: [],
  customers: [],
  leads: [],
  deals: [],
  pipelines: [],
  unreadNotifications: 0,
};

Meridian.api = (function () {
  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'));
    return m ? decodeURIComponent(m[2]) : '';
  }

  function getAccessToken() {
    return localStorage.getItem('meridian_access_token') || '';
  }

  async function refreshAccessToken() {
    const refresh = localStorage.getItem('meridian_refresh_token');
    if (!refresh) return false;
    try {
      const resp = await fetch('/api/auth/token/refresh/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({ refresh }),
      });
      if (!resp.ok) return false;
      const data = await resp.json();
      if (data.access) {
        localStorage.setItem('meridian_access_token', data.access);
        if (data.refresh) localStorage.setItem('meridian_refresh_token', data.refresh);
        return true;
      }
    } catch (_) {}
    return false;
  }

  async function request(url, options = {}, retried = false) {
    const headers = Object.assign({}, options.headers || {});
    const token = getAccessToken();
    if (token && !headers['Authorization']) {
      headers['Authorization'] = 'Bearer ' + token;
    }
    const method = (options.method || 'GET').toUpperCase();
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
      headers['X-CSRFToken'] = getCookie('csrftoken');
    }
    if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }

    const resp = await fetch(url, {
      ...options,
      method,
      headers,
      credentials: 'same-origin',
      body:
        options.body && !(options.body instanceof FormData) && typeof options.body !== 'string'
          ? JSON.stringify(options.body)
          : options.body,
    });

    if (resp.status === 401 && !retried) {
      const ok = await refreshAccessToken();
      if (ok) return request(url, options, true);
      localStorage.removeItem('meridian_access_token');
      localStorage.removeItem('meridian_refresh_token');
      if (!window.location.pathname.includes('login')) {
        window.location.href = '/login.html';
      }
      throw new Error('Session expired. Please sign in again.');
    }

    if (resp.status === 204) return null;

    const ct = resp.headers.get('content-type') || '';
    if (ct.includes('application/json')) {
      const data = await resp.json();
      if (!resp.ok) {
        const err = new Error(data.detail || 'Request failed (' + resp.status + ')');
        err.status = resp.status;
        err.data = data;
        throw err;
      }
      return data;
    }

    if (!resp.ok) {
      const txt = await resp.text();
      throw new Error(txt || 'Request failed (' + resp.status + ')');
    }
    return resp;
  }

  async function download(url, fallbackFilename) {
    const token = getAccessToken();
    const headers = token ? { Authorization: 'Bearer ' + token } : {};
    const resp = await fetch(url, { headers, credentials: 'same-origin' });
    if (!resp.ok) throw new Error('Download failed (' + resp.status + ')');
    const blob = await resp.blob();
    const disp = resp.headers.get('content-disposition') || '';
    const match = disp.match(/filename="?([^"]+)"?/i);
    const filename = (match && match[1]) || fallbackFilename || 'download';
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  function qs(params) {
    const sp = new URLSearchParams();
    Object.entries(params || {}).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') sp.set(k, String(v));
    });
    const str = sp.toString();
    return str ? '?' + str : '';
  }

  return {
    get: (url, params) => request(url + qs(params), { method: 'GET' }),
    post: (url, body) => request(url, { method: 'POST', body }),
    patch: (url, body) => request(url, { method: 'PATCH', body }),
    put: (url, body) => request(url, { method: 'PUT', body }),
    del: (url) => request(url, { method: 'DELETE' }),
    upload: (url, formData, method = 'POST') => request(url, { method, body: formData }),
    download,
  };
})();

Meridian.can = function (module, action) {
  const user = Meridian.state.user;
  if (!user) return false;
  if (user.role_slug === 'super_admin') return true;
  const perms = user.permissions || [];
  return perms.includes(`${module}.${action}`) || perms.includes(`${module}.manage`);
};
