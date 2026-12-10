/* Meridian CRM — Customer Support Tickets & Knowledge Base */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.support = (function () {
  let tab = 'tickets';
  let filters = { status: '', priority: '', search: '' };
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [ticketsResp, analytics, kbResp] = await Promise.all([
        Meridian.api.get('/api/tickets/', filters),
        Meridian.api.get('/api/tickets/analytics/'),
        Meridian.api.get('/api/tickets/kb/'),
      ]);
      const tickets = ticketsResp.results || [];
      const kb = kbResp.results || [];
      const { esc, badge, formatDateTime } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Customer Support &amp; Knowledge Base</h1>
            <div class="page-subtitle">SLA ticketing, internal agent notes, CSAT tracking, and self-service documentation.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="kb-new-btn"><i data-lucide="book-plus"></i>New KB Article</button>
            <button class="btn btn-primary btn-sm" id="tkt-new-btn"><i data-lucide="plus"></i>New Ticket</button>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Tickets</div><div class="kpi-value">${analytics.total_tickets}</div></div>
          <div class="kpi-card"><div class="kpi-label">Open Queue</div><div class="kpi-value" style="color:var(--warning);">${analytics.open_tickets}</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg First Response</div><div class="kpi-value">${analytics.avg_response_minutes}m</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg CSAT Score</div><div class="kpi-value" style="color:var(--success);">${analytics.avg_csat || '—'}/5</div></div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'tickets' ? 'active' : ''}" data-st="tickets">Support Tickets (${tickets.length})</button>
          <button class="tab-btn ${tab === 'kb' ? 'active' : ''}" data-st="kb">Knowledge Base (${kb.length})</button>
        </div>

        ${tab === 'tickets' ? `
          <div class="card">
            <div class="toolbar">
              <div class="toolbar-filters">
                <input class="form-input" id="tkt-search" placeholder="Search ticket #, subject..." value="${esc(filters.search)}" />
                <select class="form-select" id="tkt-status">
                  <option value="">All Statuses</option>
                  ${['new', 'open', 'in_progress', 'waiting', 'resolved', 'closed'].map((s) => `<option value="${s}" ${filters.status === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
                </select>
                <select class="form-select" id="tkt-priority">
                  <option value="">All Priorities</option>
                  ${['low', 'medium', 'high', 'urgent'].map((p) => `<option value="${p}" ${filters.priority === p ? 'selected' : ''}>${p}</option>`).join('')}
                </select>
              </div>
            </div>
            <div class="table-wrap">
              ${tickets.length ? `<table class="data-table">
                <thead><tr><th>Ticket #</th><th>Subject</th><th>Customer</th><th>Category</th><th>Priority</th><th>Status</th><th>Agent</th><th>CSAT</th><th style="text-align:right;">Actions</th></tr></thead>
                <tbody>
                  ${tickets.map((t) => `
                    <tr>
                      <td class="font-mono" style="font-weight:700;">${esc(t.ticket_number)}</td>
                      <td><a href="#" onclick="event.preventDefault();Meridian.modules.support.inspect('${t.id}')" style="font-weight:600;color:var(--text-primary);">${esc(t.subject)}</a></td>
                      <td>${esc(t.customer_name || '—')}</td>
                      <td>${badge(t.category, 'muted')}</td>
                      <td>${badge(t.priority)}</td>
                      <td>${badge(t.status)}</td>
                      <td>${esc(t.assigned_to_name || 'Unassigned')}</td>
                      <td>${t.satisfaction_rating ? t.satisfaction_rating + ' ★' : '—'}</td>
                      <td style="text-align:right;"><button class="btn btn-secondary btn-sm" onclick="Meridian.modules.support.inspect('${t.id}')">Open</button></td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>` : Meridian.ui.emptyState('life-buoy', 'No support tickets', 'Create a ticket to track customer inquiries and SLA metrics.')}
            </div>
          </div>
        ` : `
          <div class="grid-3">
            ${kb.map((a) => `
              <div class="card"><div class="card-body">
                <span class="badge badge-primary" style="margin-bottom:8px;">${esc(a.category)}</span>
                <h3 style="margin:4px 0 8px;">${esc(a.title)}</h3>
                <p style="font-size:13px;color:var(--text-secondary);">${esc(a.summary || a.content.slice(0, 120))}</p>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:12px;font-size:12px;color:var(--text-muted);">
                  <span>${a.views_count} views &bull; ${a.helpful_count} helpful</span>
                  <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.support.readArticle('${a.id}')">Read</button>
                </div>
              </div></div>
            `).join('')}
          </div>
        `}
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-st]').forEach((b) => { b.onclick = () => { tab = b.dataset.st; render(container); }; });
      document.getElementById('tkt-new-btn').onclick = openTicketModal;
      document.getElementById('kb-new-btn').onclick = openKBModal;
      let st;
      document.getElementById('tkt-search')?.addEventListener('input', (e) => { clearTimeout(st); st = setTimeout(() => { filters.search = e.target.value.trim(); render(container); }, 280); });
      document.getElementById('tkt-status')?.addEventListener('change', (e) => { filters.status = e.target.value; render(container); });
      document.getElementById('tkt-priority')?.addEventListener('change', (e) => { filters.priority = e.target.value; render(container); });
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Support module error', err.message);
    }
  }

  async function inspect(id) {
    const [t, comments] = await Promise.all([
      Meridian.api.get(`/api/tickets/${id}/`),
      Meridian.api.get(`/api/tickets/${id}/comments/`),
    ]);
    const { esc, badge, formatDateTime } = Meridian.ui;
    Meridian.ui.openDrawer({
      title: `${t.ticket_number} — ${t.subject}`,
      body: `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
          <div>${badge(t.status)} ${badge(t.priority)} ${badge(t.category, 'muted')}</div>
          <select class="form-select" id="tkt-change-status" style="width:auto;">
            ${['new', 'open', 'in_progress', 'waiting', 'resolved', 'closed'].map((s) => `<option value="${s}" ${t.status === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
          </select>
        </div>
        <p style="background:var(--bg-surface-2);padding:12px;border-radius:10px;font-size:13.5px;">${esc(t.description)}</p>
        <div style="font-size:12.5px;color:var(--text-muted);margin-bottom:16px;">Customer: <strong>${esc(t.customer_name || 'N/A')}</strong> &bull; Agent: <strong>${esc(t.assigned_to_name || 'Unassigned')}</strong></div>

        <h4>Post Reply / Internal Note</h4>
        <form id="tkt-comment-form" style="margin-bottom:16px;">
          <textarea class="form-textarea" name="content" required placeholder="Write response or internal engineering note..."></textarea>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;">
            <label style="font-size:12.5px;display:flex;gap:6px;align-items:center;"><input type="checkbox" name="is_internal" /> Internal Note (hidden from customer)</label>
            <button class="btn btn-primary btn-sm" type="submit">Send</button>
          </div>
        </form>

        <h4>Conversation (${comments.length})</h4>
        ${comments.map((c) => `
          <div style="padding:10px 12px;border:1px solid ${c.is_internal ? 'var(--warning)' : 'var(--border)'};border-radius:10px;margin-bottom:8px;background:${c.is_internal ? 'var(--warning-soft)' : 'var(--bg-surface-2)'};">
            <div style="display:flex;justify-content:space-between;font-size:12px;"><strong>${esc(c.author_name)} ${c.is_internal ? '(Internal)' : ''}</strong><span style="color:var(--text-muted);">${formatDateTime(c.created_at)}</span></div>
            <div style="margin-top:4px;font-size:13px;">${esc(c.content)}</div>
          </div>
        `).join('')}

        <h4 style="margin-top:16px;">Customer Satisfaction (CSAT)</h4>
        <div style="display:flex;gap:6px;">
          ${[1, 2, 3, 4, 5].map((r) => `<button class="btn ${t.satisfaction_rating === r ? 'btn-primary' : 'btn-secondary'} btn-sm" onclick="Meridian.modules.support.rate('${t.id}',${r})">${r} ★</button>`).join('')}
        </div>
      `,
    });

    document.getElementById('tkt-change-status').onchange = async (e) => {
      await Meridian.api.patch(`/api/tickets/${id}/`, { status: e.target.value });
      Meridian.ui.toast('Ticket status updated.', 'success');
      render(lastContainer);
      inspect(id);
    };
    document.getElementById('tkt-comment-form').onsubmit = async (e) => {
      e.preventDefault();
      await Meridian.api.post(`/api/tickets/${id}/comments/`, Meridian.ui.serializeForm(e.target));
      Meridian.ui.toast('Comment posted.', 'success');
      inspect(id);
    };
  }

  async function rate(id, stars) {
    await Meridian.api.post(`/api/tickets/${id}/feedback/`, { satisfaction_rating: stars });
    Meridian.ui.toast(`CSAT rating (${stars}★) saved.`, 'success');
    inspect(id);
    render(lastContainer);
  }

  async function openTicketModal() {
    const custResp = await Meridian.api.get('/api/customers/', { page_size: 100 });
    const customers = custResp.results || [];
    const users = Meridian.state.users || [];
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: 'Create Support Ticket',
      body: `<form id="tkt-form" class="form-grid">
        <div class="form-group full"><label class="form-label">Subject *</label><input class="form-input" name="subject" required /></div>
        <div class="form-group"><label class="form-label">Customer</label><select class="form-select" name="customer"><option value="">General</option>${customers.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Category</label><select class="form-select" name="category"><option value="technical">Technical</option><option value="billing">Billing</option><option value="onboarding">Onboarding</option><option value="complaint">Complaint</option><option value="feature_request">Feature Request</option><option value="general">General</option></select></div>
        <div class="form-group"><label class="form-label">Priority</label><select class="form-select" name="priority"><option value="low">Low</option><option value="medium" selected>Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></div>
        <div class="form-group"><label class="form-label">Assign Agent</label><select class="form-select" name="assigned_to"><option value="">Unassigned</option>${users.map((u) => `<option value="${u.id}">${esc(u.full_name)}</option>`).join('')}</select></div>
        <div class="form-group full"><label class="form-label">Description *</label><textarea class="form-textarea" name="description" required></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="tkt-save">Create Ticket</button>`,
    });
    document.getElementById('tkt-save').onclick = async () => {
      const f = document.getElementById('tkt-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      ['customer', 'assigned_to'].forEach((k) => { if (!p[k]) delete p[k]; });
      await Meridian.api.post('/api/tickets/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Support ticket created.', 'success');
      render(lastContainer);
    };
  }

  function openKBModal() {
    Meridian.ui.openModal({
      title: 'Publish Knowledge Base Article',
      body: `<form id="kb-form">
        <div class="form-group"><label class="form-label">Title *</label><input class="form-input" name="title" required /></div>
        <div class="form-group"><label class="form-label">Category</label><input class="form-input" name="category" value="General" /></div>
        <div class="form-group"><label class="form-label">Summary</label><input class="form-input" name="summary" /></div>
        <div class="form-group"><label class="form-label">Article Content *</label><textarea class="form-textarea" name="content" rows="6" required></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="kb-save">Publish</button>`,
    });
    document.getElementById('kb-save').onclick = async () => {
      const f = document.getElementById('kb-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/tickets/kb/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Knowledge Base article published.', 'success');
      render(lastContainer);
    };
  }

  async function readArticle(id) {
    const a = await Meridian.api.get(`/api/tickets/kb/${id}/`);
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: a.title,
      large: true,
      body: `<span class="badge badge-primary" style="margin-bottom:10px;">${esc(a.category)}</span><p style="white-space:pre-wrap;line-height:1.7;">${esc(a.content)}</p>`,
      footer: `<button class="btn btn-success btn-sm" id="kb-helpful-btn">Mark Helpful (${a.helpful_count})</button><button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Close</button>`,
    });
    document.getElementById('kb-helpful-btn').onclick = async () => {
      const res = await Meridian.api.post(`/api/tickets/kb/${id}/helpful/`, {});
      Meridian.ui.toast('Thanks for your feedback!', 'success');
      document.getElementById('kb-helpful-btn').textContent = `Helpful (${res.helpful_count})`;
    };
  }

  return { render, inspect, rate, openTicketModal, readArticle };
})();
