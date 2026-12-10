/* Meridian CRM — Enterprise SPA Application Shell, Router & Live Notifications */
window.Meridian = window.Meridian || {};

Meridian.app = (function () {
  const NAV_SECTIONS = [
    {
      label: 'Command',
      items: [
        { route: 'dashboard', label: 'Dashboard', icon: 'layout-dashboard', perm: 'dashboard' },
        { route: 'ai', label: 'AI Assistant', icon: 'sparkles', perm: 'ai', badge: 'AI' },
      ],
    },
    {
      label: 'Revenue',
      items: [
        { route: 'leads', label: 'Leads', icon: 'user-plus', perm: 'leads' },
        { route: 'customers', label: 'Customers', icon: 'building-2', perm: 'customers' },
        { route: 'contacts', label: 'Contacts', icon: 'contact', perm: 'contacts' },
        { route: 'deals', label: 'Sales Pipeline', icon: 'kanban', perm: 'deals' },
      ],
    },
    {
      label: 'Engagement',
      items: [
        { route: 'tasks', label: 'Tasks & Activities', icon: 'check-square', perm: 'tasks' },
        { route: 'calendar', label: 'Calendar', icon: 'calendar', perm: 'calendar' },
        { route: 'communications', label: 'Communications', icon: 'messages-square', perm: 'communications' },
        { route: 'marketing', label: 'Marketing', icon: 'megaphone', perm: 'marketing' },
      ],
    },
    {
      label: 'Operations',
      items: [
        { route: 'support', label: 'Support & KB', icon: 'life-buoy', perm: 'tickets' },
        { route: 'finance', label: 'Invoices & Pay', icon: 'file-spreadsheet', perm: 'invoices' },
        { route: 'documents', label: 'Documents', icon: 'folder-open', perm: 'documents' },
        { route: 'employees', label: 'Employees', icon: 'users', perm: 'employees' },
      ],
    },
    {
      label: 'Intelligence & System',
      items: [
        { route: 'reports', label: 'Reports', icon: 'bar-chart-3', perm: 'reports' },
        { route: 'automation', label: 'Workflows', icon: 'workflow', perm: 'automations' },
        { route: 'settings', label: 'Settings', icon: 'settings', perm: 'settings' },
      ],
    },
  ];

  async function bootstrap() {
    // Apply saved theme immediately
    Meridian.ui.applyTheme(
      localStorage.getItem('meridian_theme') || 'dark',
      localStorage.getItem('meridian_accent') || '#6366f1',
      false
    );

    try {
      const me = await Meridian.api.get('/api/auth/me/');
      Meridian.state.user = me;

      // Sync theme & sidebar state from backend UserPreference
      if (me.preferences) {
        Meridian.ui.applyTheme(me.preferences.theme || 'dark', me.preferences.accent_color || '#6366f1', false);
        if (me.preferences.sidebar_collapsed) {
          document.getElementById('sidebar')?.classList.add('collapsed');
        }
      }

      // Populate user & company header labels
      document.getElementById('tenant-name').textContent = me.company_name || 'Meridian CRM';
      document.getElementById('tenant-role').textContent = me.role_name || me.role_slug;
      document.getElementById('tenant-avatar').textContent = (me.company_name || 'M').slice(0, 1).toUpperCase();
      document.getElementById('user-shortname').textContent = me.first_name || me.email;
      document.getElementById('user-initials').textContent = ((me.first_name || 'U')[0] + (me.last_name || '')[0]).toUpperCase();
      document.getElementById('menu-user-name').textContent = me.full_name;
      document.getElementById('menu-user-email').textContent = me.email;

      // Preload company user list for dropdowns (if permitted)
      if (Meridian.can('users', 'view')) {
        Meridian.api.get('/api/users/', { page_size: 100 }).then((r) => {
          Meridian.state.users = r.results || [];
        }).catch(() => {});
      }

      renderSidebar();
      bindChromeEvents();
      Meridian.palette.init();
      loadUnreadBadge();

      // Connect Live Notifications WebSocket
      Meridian.ws.connectNotifications((notif) => {
        Meridian.ui.toast(notif.message, 'info', notif.title);
        loadUnreadBadge();
      });

      window.addEventListener('hashchange', navigate);
      navigate();
    } catch (err) {
      window.location.href = '/login.html';
    }
  }

  function renderSidebar() {
    const nav = document.getElementById('sidebar-nav');
    const { esc } = Meridian.ui;
    nav.innerHTML = NAV_SECTIONS.map((sec) => {
      const allowed = sec.items.filter((it) => Meridian.can(it.perm, 'view'));
      if (!allowed.length) return '';
      return `
        <div class="nav-section">
          <div class="nav-section-label">${esc(sec.label)}</div>
          ${allowed.map((it) => `
            <a class="nav-item" href="#${it.route}" data-route="${it.route}">
              <i data-lucide="${it.icon}"></i>
              <span class="nav-label">${esc(it.label)}</span>
              ${it.badge ? `<span class="nav-badge">${esc(it.badge)}</span>` : ''}
            </a>
          `).join('')}
        </div>
      `;
    }).join('');
    Meridian.ui.icons();
  }

  async function navigate() {
    Meridian.charts.destroyAll();
    Meridian.ws.disconnectChat();
    const raw = (location.hash || '#dashboard').replace(/^#/, '');
    const [route, sub] = raw.split('/');
    const target = Meridian.modules[route] ? route : 'dashboard';

    document.querySelectorAll('.nav-item').forEach((el) => {
      el.classList.toggle('active', el.dataset.route === target);
    });
    const activeNav = document.querySelector(`.nav-item[data-route="${target}"] .nav-label`);
    const label = activeNav ? activeNav.textContent : target;
    document.getElementById('breadcrumbs').innerHTML = `<span>Meridian</span><span>/</span><strong>${Meridian.ui.esc(label)}</strong>`;

    // Close mobile sidebar on navigation
    document.getElementById('sidebar')?.classList.remove('mobile-open');
    document.getElementById('mobile-backdrop')?.classList.remove('open');

    const container = document.getElementById('page-content');
    await Meridian.modules[target].render(container, sub || '');

    // If deep-linked to a specific Lead or Customer record, open inspector drawer
    if (sub && target === 'leads' && Meridian.modules.leads.openProfile) {
      Meridian.modules.leads.openProfile(sub);
    } else if (sub && target === 'customers' && Meridian.modules.customers.openProfile) {
      Meridian.modules.customers.openProfile(sub);
    }
  }

  async function loadUnreadBadge() {
    try {
      const res = await Meridian.api.get('/api/notifications/unread-count/');
      const badge = document.getElementById('notif-badge');
      if (res.unread_count > 0) {
        badge.style.display = 'grid';
        badge.textContent = res.unread_count > 99 ? '99+' : res.unread_count;
      } else {
        badge.style.display = 'none';
      }
    } catch (_) {}
  }

  async function openNotificationsDrawer() {
    const resp = await Meridian.api.get('/api/notifications/', { page_size: 30 });
    const items = resp.results || [];
    const { esc, badge, formatDateTime } = Meridian.ui;
    Meridian.ui.openDrawer({
      title: 'Notifications Center',
      body: `
        <div style="display:flex;justify-content:flex-end;margin-bottom:12px;">
          <button class="btn btn-secondary btn-sm" id="mark-all-read-btn">Mark All Read</button>
        </div>
        ${items.length ? items.map((n) => `
          <div style="padding:12px;border:1px solid ${n.is_read ? 'var(--border)' : 'var(--accent)'};border-radius:12px;margin-bottom:9px;background:${n.is_read ? 'transparent' : 'var(--accent-soft)'};">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <strong>${esc(n.title)}</strong>
              ${badge(n.category, 'primary')}
            </div>
            <div style="font-size:13px;color:var(--text-secondary);">${esc(n.message)}</div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:11.5px;color:var(--text-muted);">
              <span>${formatDateTime(n.created_at)}</span>
              ${!n.is_read ? `<button class="btn btn-ghost btn-sm" onclick="Meridian.app.markRead('${n.id}')">Mark Read</button>` : '<span>Read</span>'}
            </div>
          </div>
        `).join('') : Meridian.ui.emptyState('bell-off', 'No notifications yet', 'Real-time alerts for leads, deals, tasks, and payments appear here.')}
      `,
    });
    document.getElementById('mark-all-read-btn')?.addEventListener('click', async () => {
      await Meridian.api.post('/api/notifications/mark-all-read/', {});
      loadUnreadBadge();
      openNotificationsDrawer();
    });
  }

  async function markRead(id) {
    await Meridian.api.post(`/api/notifications/${id}/mark-read/`, {});
    loadUnreadBadge();
    openNotificationsDrawer();
  }

  function bindChromeEvents() {
    // Sidebar collapse
    document.getElementById('sidebar-collapse-btn')?.addEventListener('click', () => {
      const sb = document.getElementById('sidebar');
      sb.classList.toggle('collapsed');
      Meridian.api.patch('/api/auth/preferences/', { sidebar_collapsed: sb.classList.contains('collapsed') }).catch(() => {});
    });

    // Mobile drawer
    const toggleMobile = () => {
      document.getElementById('sidebar').classList.toggle('mobile-open');
      document.getElementById('mobile-backdrop').classList.toggle('open');
    };
    document.getElementById('mobile-menu-btn')?.addEventListener('click', toggleMobile);
    document.getElementById('mobile-backdrop')?.addEventListener('click', toggleMobile);

    // Dropdown toggles
    document.querySelectorAll('.dropdown').forEach((dd) => {
      const btn = dd.querySelector('button');
      btn?.addEventListener('click', (e) => {
        e.stopPropagation();
        const wasOpen = dd.classList.contains('open');
        document.querySelectorAll('.dropdown.open').forEach((x) => x.classList.remove('open'));
        if (!wasOpen) dd.classList.add('open');
      });
    });
    document.addEventListener('click', () => {
      document.querySelectorAll('.dropdown.open').forEach((x) => x.classList.remove('open'));
    });

    // Quick Create actions
    document.querySelectorAll('[data-quick]').forEach((item) => {
      item.addEventListener('click', () => {
        const type = item.dataset.quick;
        if (type === 'lead') Meridian.modules.leads.openForm();
        else if (type === 'customer') Meridian.modules.customers.openForm();
        else if (type === 'contact') Meridian.modules.contacts.openForm();
        else if (type === 'deal') Meridian.modules.deals.openForm();
        else if (type === 'task') Meridian.modules.tasks.openForm();
        else if (type === 'meeting') Meridian.modules.calendar.openMeetingModal();
        else if (type === 'invoice') Meridian.modules.finance.openInvoiceModal([]);
        else if (type === 'ticket') Meridian.modules.support.openTicketModal();
      });
    });

    // Theme & Accent buttons
    document.querySelectorAll('[data-set-theme]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        Meridian.ui.applyTheme(btn.dataset.setTheme, localStorage.getItem('meridian_accent') || '#6366f1', true);
      });
    });
    document.querySelectorAll('#accent-swatches .swatch').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        Meridian.ui.applyTheme(localStorage.getItem('meridian_theme') || 'dark', btn.dataset.accent, true);
      });
    });

    // Notifications Drawer
    document.getElementById('notifications-btn')?.addEventListener('click', openNotificationsDrawer);

    // Modal & Drawer close handlers
    document.getElementById('modal-close-btn')?.addEventListener('click', Meridian.ui.closeModal);
    document.getElementById('modal-backdrop')?.addEventListener('click', (e) => {
      if (e.target.id === 'modal-backdrop') Meridian.ui.closeModal();
    });
    document.getElementById('drawer-close-btn')?.addEventListener('click', Meridian.ui.closeDrawer);
    document.getElementById('drawer-backdrop')?.addEventListener('click', (e) => {
      if (e.target.id === 'drawer-backdrop') Meridian.ui.closeDrawer();
    });

    // Sign Out
    document.getElementById('logout-btn')?.addEventListener('click', async () => {
      try {
        await Meridian.api.post('/api/auth/logout/', {
          refresh: localStorage.getItem('meridian_refresh_token'),
          session_id: localStorage.getItem('meridian_session_id'),
        });
      } catch (_) {}
      localStorage.removeItem('meridian_access_token');
      localStorage.removeItem('meridian_refresh_token');
      localStorage.removeItem('meridian_session_id');
      window.location.href = '/login.html';
    });
  }

  return { bootstrap, navigate, markRead };
})();

document.addEventListener('DOMContentLoaded', () => Meridian.app.bootstrap());
