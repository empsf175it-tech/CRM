/* Meridian CRM — UI Primitives, Theme Engine, Modals, Drawers, Toasts & Formatters */
window.Meridian = window.Meridian || {};

Meridian.ui = (function () {
  function esc(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function money(val, currency) {
    const num = Number(val || 0);
    const cur = currency || (Meridian.state.user && Meridian.state.user.preferences && Meridian.state.user.preferences.currency) || 'USD';
    try {
      return new Intl.NumberFormat('en-US', { style: 'currency', currency: cur, maximumFractionDigits: num % 1 === 0 ? 0 : 2 }).format(num);
    } catch (_) {
      return cur + ' ' + num.toLocaleString();
    }
  }

  function formatDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return esc(iso);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function formatDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return esc(iso);
    return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function badge(value, customTone) {
    const v = String(value || '').toLowerCase();
    let tone = customTone || 'muted';
    if (!customTone) {
      if (['won', 'paid', 'active', 'vip', 'completed', 'resolved', 'success', 'present', 'low', 'converted'].includes(v)) tone = 'success';
      else if (['open', 'qualified', 'in_progress', 'proposal', 'scheduled', 'sent', 'remote', 'onboarding'].includes(v)) tone = 'info';
      else if (['negotiation', 'partially_paid', 'waiting', 'medium', 'high', 'at_risk', 'draft', 'paused'].includes(v)) tone = 'warning';
      else if (['lost', 'overdue', 'urgent', 'critical', 'failed', 'churned', 'cancelled', 'unqualified', 'absent'].includes(v)) tone = 'danger';
      else if (['new', 'contacted', 'todo'].includes(v)) tone = 'primary';
    }
    return `<span class="badge badge-${tone}">${esc(String(value || '—').replace(/_/g, ' '))}</span>`;
  }

  function icons() {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons();
    }
  }

  function toast(message, type = 'info', title = '') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const el = document.createElement('div');
    el.className = 'toast ' + type;
    el.innerHTML = `
      <div style="flex:1;">
        ${title ? `<strong style="display:block;font-size:13px;margin-bottom:2px;">${esc(title)}</strong>` : ''}
        <div style="font-size:13px;color:var(--text-primary);">${esc(message)}</div>
      </div>
      <button class="btn btn-ghost btn-sm" style="padding:2px 5px;" onclick="this.parentElement.remove()">&times;</button>
    `;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateX(12px)';
      el.style.transition = '200ms ease';
      setTimeout(() => el.remove(), 220);
    }, 4500);
  }

  function openModal({ title, body, footer = '', large = false, onMount = null }) {
    const backdrop = document.getElementById('modal-backdrop');
    const box = document.getElementById('modal-box');
    box.className = large ? 'modal-box modal-lg' : 'modal-box';
    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = body;
    document.getElementById('modal-footer').innerHTML = footer;
    backdrop.classList.add('open');
    icons();
    if (typeof onMount === 'function') onMount(document.getElementById('modal-body'));
  }

  function closeModal() {
    document.getElementById('modal-backdrop').classList.remove('open');
  }

  function confirmDialog({ title = 'Confirm Action', message, confirmText = 'Confirm', danger = true }) {
    return new Promise((resolve) => {
      openModal({
        title,
        body: `<p style="margin:0;color:var(--text-secondary);font-size:14px;">${esc(message)}</p>`,
        footer: `
          <button class="btn btn-secondary" id="cfm-cancel">Cancel</button>
          <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" id="cfm-ok">${esc(confirmText)}</button>
        `,
      });
      document.getElementById('cfm-cancel').onclick = () => { closeModal(); resolve(false); };
      document.getElementById('cfm-ok').onclick = () => { closeModal(); resolve(true); };
    });
  }

  function openDrawer({ title, body, onMount = null }) {
    document.getElementById('drawer-title').textContent = title;
    document.getElementById('drawer-body').innerHTML = body;
    document.getElementById('drawer-backdrop').classList.add('open');
    icons();
    if (typeof onMount === 'function') onMount(document.getElementById('drawer-body'));
  }

  function closeDrawer() {
    document.getElementById('drawer-backdrop').classList.remove('open');
  }

  function skeletonPage() {
    return `
      <div class="kpi-grid">
        <div class="skeleton" style="height:108px;"></div>
        <div class="skeleton" style="height:108px;"></div>
        <div class="skeleton" style="height:108px;"></div>
        <div class="skeleton" style="height:108px;"></div>
      </div>
      <div class="skeleton" style="height:340px;"></div>
    `;
  }

  function emptyState(icon, title, subtitle, actionHtml = '') {
    return `
      <div class="empty-state">
        <div class="empty-state-icon"><i data-lucide="${esc(icon)}"></i></div>
        <h4>${esc(title)}</h4>
        <p style="margin:0 auto 14px;max-width:380px;font-size:13.5px;">${esc(subtitle)}</p>
        ${actionHtml}
      </div>
    `;
  }

  function animateCounters(container = document) {
    container.querySelectorAll('[data-count-to]').forEach((el) => {
      const target = Number(el.dataset.countTo || 0);
      const format = el.dataset.countFormat || 'int';
      const duration = 620;
      const start = performance.now();
      function frame(now) {
        const p = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = target * eased;
        if (format === 'money') el.textContent = money(val);
        else if (format === 'pct') el.textContent = val.toFixed(1) + '%';
        else el.textContent = Math.round(val).toLocaleString();
        if (p < 1) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    });
  }

  // Theme & Custom Accent Engine
  function hexToRgb(hex) {
    const clean = (hex || '#6366f1').replace('#', '');
    const bigint = parseInt(clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean, 16);
    if (isNaN(bigint)) return '99, 102, 241';
    return `${(bigint >> 16) & 255}, ${(bigint >> 8) & 255}, ${bigint & 255}`;
  }

  function applyTheme(theme = 'dark', accent = '#6366f1', persist = false) {
    let resolved = theme;
    if (theme === 'system') {
      resolved = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    }
    document.documentElement.setAttribute('data-theme', resolved);
    const rgb = hexToRgb(accent);
    document.documentElement.style.setProperty('--accent', accent);
    document.documentElement.style.setProperty('--accent-rgb', rgb);
    document.documentElement.style.setProperty('--accent-hover', accent);
    document.documentElement.style.setProperty('--accent-soft', `rgba(${rgb}, 0.14)`);
    localStorage.setItem('meridian_theme', theme);
    localStorage.setItem('meridian_accent', accent);

    document.querySelectorAll('#accent-swatches .swatch').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.accent === accent);
    });

    if (persist && Meridian.state.user) {
      Meridian.api.patch('/api/auth/preferences/', { theme, accent_color: accent }).catch(() => {});
    }
  }

  function paginationHtml(data, onPageFnName) {
    if (!data || data.total_pages <= 1) return '';
    return `
      <div class="pagination-bar">
        <span>Showing page <strong>${data.current_page}</strong> of <strong>${data.total_pages}</strong> (${data.count} total records)</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-secondary btn-sm" ${data.current_page <= 1 ? 'disabled' : ''} onclick="${onPageFnName}(${data.current_page - 1})">Previous</button>
          <button class="btn btn-secondary btn-sm" ${data.current_page >= data.total_pages ? 'disabled' : ''} onclick="${onPageFnName}(${data.current_page + 1})">Next</button>
        </div>
      </div>
    `;
  }

  function serializeForm(formEl) {
    const data = {};
    const fd = new FormData(formEl);
    for (const [k, v] of fd.entries()) {
      data[k] = typeof v === 'string' ? v.trim() : v;
    }
    formEl.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      if (cb.name) data[cb.name] = cb.checked;
    });
    return data;
  }

  return {
    esc, money, formatDate, formatDateTime, badge, icons, toast,
    openModal, closeModal, confirmDialog, openDrawer, closeDrawer,
    skeletonPage, emptyState, animateCounters, applyTheme, paginationHtml, serializeForm,
  };
})();
