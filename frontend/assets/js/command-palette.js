/* Meridian CRM — Command Palette (Ctrl+K) & Global Search */
window.Meridian = window.Meridian || {};

Meridian.palette = (function () {
  let searchTimer = null;
  const QUICK_COMMANDS = [
    { label: 'Go to Dashboard', route: '#dashboard', shortcut: 'G D' },
    { label: 'Go to Leads', route: '#leads', shortcut: 'G L' },
    { label: 'Go to Customers', route: '#customers', shortcut: 'G C' },
    { label: 'Go to Sales Pipeline (Kanban)', route: '#deals', shortcut: 'G P' },
    { label: 'Go to Tasks & Activities', route: '#tasks', shortcut: 'G T' },
    { label: 'Go to Calendar & Meetings', route: '#calendar', shortcut: '' },
    { label: 'Go to Communications & Chat', route: '#communications', shortcut: '' },
    { label: 'Go to Marketing Automation', route: '#marketing', shortcut: '' },
    { label: 'Go to Support & Knowledge Base', route: '#support', shortcut: '' },
    { label: 'Go to Invoices & Payments', route: '#finance', shortcut: '' },
    { label: 'Go to Documents Vault', route: '#documents', shortcut: '' },
    { label: 'Go to Employees & Teams', route: '#employees', shortcut: '' },
    { label: 'Go to Reports & Analytics', route: '#reports', shortcut: '' },
    { label: 'Go to Workflow Automation Builder', route: '#automation', shortcut: 'G A' },
    { label: 'Go to AI CRM Assistant', route: '#ai', shortcut: 'G I' },
    { label: 'Go to Settings & Security', route: '#settings', shortcut: 'G S' },
  ];

  function open() {
    const backdrop = document.getElementById('palette-backdrop');
    const input = document.getElementById('palette-input');
    backdrop.classList.add('open');
    input.value = '';
    renderDefault();
    setTimeout(() => input.focus(), 40);
  }

  function close() {
    document.getElementById('palette-backdrop').classList.remove('open');
  }

  function saveRecent(term) {
    if (!term || term.length < 2) return;
    let list = JSON.parse(localStorage.getItem('meridian_recent_searches') || '[]');
    list = [term, ...list.filter((x) => x !== term)].slice(0, 5);
    localStorage.setItem('meridian_recent_searches', JSON.stringify(list));
  }

  function renderDefault() {
    const recent = JSON.parse(localStorage.getItem('meridian_recent_searches') || '[]');
    let html = '';
    if (recent.length) {
      html += `<div class="palette-group-title">Recent Searches</div>`;
      recent.forEach((term) => {
        html += `<div class="palette-item" onclick="Meridian.palette.searchNow('${Meridian.ui.esc(term)}')"><span>${Meridian.ui.esc(term)}</span><span class="badge badge-muted">Recent</span></div>`;
      });
    }
    html += `<div class="palette-group-title">Quick Navigation</div>`;
    QUICK_COMMANDS.forEach((cmd) => {
      html += `<div class="palette-item" onclick="location.hash='${cmd.route}';Meridian.palette.close()"><span>${Meridian.ui.esc(cmd.label)}</span>${cmd.shortcut ? `<span class="kbd">${cmd.shortcut}</span>` : ''}</div>`;
    });
    document.getElementById('palette-results').innerHTML = html;
  }

  async function runSearch(q) {
    const resultsEl = document.getElementById('palette-results');
    if (q.length < 2) {
      renderDefault();
      return;
    }
    resultsEl.innerHTML = `<div style="padding:18px;text-align:center;color:var(--text-muted);">Searching across workspace...</div>`;
    try {
      const data = await Meridian.api.get('/api/search/', { q });
      saveRecent(q);
      let html = '';
      // Also filter quick commands
      const matchedCmds = QUICK_COMMANDS.filter((c) => c.label.toLowerCase().includes(q.toLowerCase()));
      if (matchedCmds.length) {
        html += `<div class="palette-group-title">Commands</div>`;
        matchedCmds.forEach((c) => {
          html += `<div class="palette-item" onclick="location.hash='${c.route}';Meridian.palette.close()"><span>${Meridian.ui.esc(c.label)}</span><span class="badge badge-primary">Jump</span></div>`;
        });
      }
      Object.entries(data.results || {}).forEach(([cat, items]) => {
        if (!items.length) return;
        html += `<div class="palette-group-title">${Meridian.ui.esc(cat)}</div>`;
        items.forEach((item) => {
          html += `
            <div class="palette-item" onclick="location.hash='${Meridian.ui.esc(item.route)}';Meridian.palette.close()">
              <div>
                <div style="font-weight:600;font-size:13.5px;">${Meridian.ui.esc(item.title)}</div>
                <div style="font-size:12px;color:var(--text-muted);">${Meridian.ui.esc(item.subtitle)}</div>
              </div>
              <span class="badge badge-muted">${Meridian.ui.esc(cat)}</span>
            </div>
          `;
        });
      });
      if (!html) {
        html = Meridian.ui.emptyState('search-x', 'No matching records', `No authorized CRM records matched "${q}".`);
      }
      resultsEl.innerHTML = html;
      Meridian.ui.icons();
    } catch (err) {
      resultsEl.innerHTML = `<div style="padding:18px;color:var(--danger);">${Meridian.ui.esc(err.message)}</div>`;
    }
  }

  function searchNow(term) {
    const input = document.getElementById('palette-input');
    input.value = term;
    runSearch(term);
  }

  function init() {
    document.getElementById('global-search-trigger')?.addEventListener('click', open);
    document.getElementById('palette-backdrop')?.addEventListener('click', (e) => {
      if (e.target.id === 'palette-backdrop') close();
    });
    document.getElementById('palette-input')?.addEventListener('input', (e) => {
      clearTimeout(searchTimer);
      const q = e.target.value.trim();
      searchTimer = setTimeout(() => runSearch(q), 220);
    });

    // Global Keyboard Shortcuts: Ctrl+K / Cmd+K and two-key G+<letter> navigation
    let awaitingG = false;
    let gTimer = null;
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        open();
        return;
      }
      if (e.key === 'Escape') {
        close();
        Meridian.ui.closeModal();
        Meridian.ui.closeDrawer();
        return;
      }
      const tag = (document.activeElement && document.activeElement.tagName) || '';
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) return;

      const k = e.key.toLowerCase();
      if (awaitingG) {
        awaitingG = false;
        clearTimeout(gTimer);
        const map = { d: '#dashboard', l: '#leads', c: '#customers', p: '#deals', t: '#tasks', a: '#automation', i: '#ai', s: '#settings' };
        if (map[k]) {
          e.preventDefault();
          location.hash = map[k];
        }
        return;
      }
      if (k === 'g') {
        awaitingG = true;
        gTimer = setTimeout(() => { awaitingG = false; }, 900);
      }
    });
  }

  return { init, open, close, searchNow };
})();
