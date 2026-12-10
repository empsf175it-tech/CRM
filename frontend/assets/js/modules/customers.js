/* Meridian CRM — Customer Management & 360-Degree Profile Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.customers = (function () {
  let state = { page: 1, search: '', status: '', churn_risk: '', customer_type: '' };
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [data, analytics] = await Promise.all([
        Meridian.api.get('/api/customers/', state),
        Meridian.api.get('/api/customers/analytics/'),
      ]);
      const { esc, money, badge, paginationHtml } = Meridian.ui;
      const canCreate = Meridian.can('customers', 'create');
      const canEdit = Meridian.can('customers', 'edit');
      const canDelete = Meridian.can('customers', 'delete');

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Customer Directory &amp; Health</h1>
            <div class="page-subtitle">Track account lifetime value, journey stages, retention scores, and churn risk.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="cust-export-btn"><i data-lucide="download"></i>Export CSV</button>
            ${canCreate ? `<button class="btn btn-primary btn-sm" id="cust-new-btn"><i data-lucide="plus"></i>Add Customer</button>` : ''}
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Accounts</div><div class="kpi-value">${analytics.total_customers}</div></div>
          <div class="kpi-card"><div class="kpi-label">Combined LTV</div><div class="kpi-value" style="color:var(--success);">${money(analytics.total_lifetime_value)}</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg Health Score</div><div class="kpi-value">${analytics.average_health_score}/100</div></div>
          <div class="kpi-card"><div class="kpi-label">Churn Watchlist</div><div class="kpi-value" style="color:var(--danger);">${analytics.at_risk_count}</div></div>
        </div>

        <div class="card">
          <div class="toolbar">
            <div class="toolbar-filters">
              <input class="form-input" id="cust-search" placeholder="Search customer, industry, email..." value="${esc(state.search)}" />
              <select class="form-select" id="cust-status">
                <option value="">All Statuses</option>
                ${['active', 'vip', 'onboarding', 'at_risk', 'inactive', 'churned'].map((s) => `<option value="${s}" ${state.status === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
              </select>
              <select class="form-select" id="cust-churn">
                <option value="">All Churn Risk</option>
                ${['low', 'medium', 'high', 'critical'].map((r) => `<option value="${r}" ${state.churn_risk === r ? 'selected' : ''}>${r}</option>`).join('')}
              </select>
            </div>
          </div>

          <div class="table-wrap">
            ${data.results.length ? `
              <table class="data-table">
                <thead>
                  <tr><th>Customer</th><th>Industry</th><th>Status</th><th>Journey</th><th>Health</th><th>Churn Risk</th><th>Lifetime Value</th><th style="text-align:right;">Actions</th></tr>
                </thead>
                <tbody>
                  ${data.results.map((c) => `
                    <tr>
                      <td>
                        <a href="#" onclick="event.preventDefault();Meridian.modules.customers.openProfile('${c.id}')" style="font-weight:600;color:var(--text-primary);">${esc(c.name)}</a>
                        <div style="font-size:12px;color:var(--text-muted);">${esc(c.email || c.phone || c.customer_type)}</div>
                      </td>
                      <td>${esc(c.industry || '—')}</td>
                      <td>${badge(c.status)}</td>
                      <td>${badge(c.journey_stage, 'muted')}</td>
                      <td>
                        <div style="display:flex;align-items:center;gap:6px;">
                          <div class="progress-bar" style="width:58px;"><div class="progress-fill" style="width:${c.health_score}%;background:${c.health_score >= 70 ? 'var(--success)' : c.health_score >= 45 ? 'var(--warning)' : 'var(--danger)'};"></div></div>
                          <span class="font-mono" style="font-size:12px;">${c.health_score}</span>
                        </div>
                      </td>
                      <td>${badge(c.churn_risk)}</td>
                      <td class="tabular-nums"><strong>${money(c.lifetime_value)}</strong></td>
                      <td style="text-align:right;white-space:nowrap;">
                        <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.customers.openProfile('${c.id}')">360&deg; View</button>
                        ${canEdit ? `<button class="btn btn-ghost btn-sm" onclick="Meridian.modules.customers.openForm('${c.id}')">Edit</button>` : ''}
                        ${canDelete ? `<button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.customers.deleteCustomer('${c.id}','${esc(c.name)}')">Del</button>` : ''}
                      </td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            ` : Meridian.ui.emptyState('building-2', 'No customers yet', 'Add your first customer account or convert a qualified lead.')}
          </div>
          ${paginationHtml(data, 'Meridian.modules.customers.goPage')}
        </div>
      `;

      Meridian.ui.icons();
      let st;
      document.getElementById('cust-search')?.addEventListener('input', (e) => {
        clearTimeout(st);
        st = setTimeout(() => { state.search = e.target.value.trim(); state.page = 1; render(container); }, 280);
      });
      document.getElementById('cust-status')?.addEventListener('change', (e) => { state.status = e.target.value; state.page = 1; render(container); });
      document.getElementById('cust-churn')?.addEventListener('change', (e) => { state.churn_risk = e.target.value; state.page = 1; render(container); });
      document.getElementById('cust-new-btn')?.addEventListener('click', () => openForm());
      document.getElementById('cust-export-btn')?.addEventListener('click', () => Meridian.api.download('/api/customers/export/', 'meridian_customers.csv'));
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load customers', err.message);
      Meridian.ui.icons();
    }
  }

  function goPage(p) { state.page = p; if (lastContainer) render(lastContainer); }

  async function openForm(id = null) {
    let c = {};
    if (id) c = await Meridian.api.get(`/api/customers/${id}/`);
    const { esc } = Meridian.ui;
    const users = Meridian.state.users || [];
    Meridian.ui.openModal({
      title: id ? `Edit Customer: ${c.name}` : 'Add Customer Account',
      body: `
        <form id="cust-form" class="form-grid">
          <div class="form-group full"><label class="form-label">Customer / Account Name *</label><input class="form-input" name="name" required value="${esc(c.name || '')}" /></div>
          <div class="form-group"><label class="form-label">Account Type</label>
            <select class="form-select" name="customer_type">
              <option value="company" ${(c.customer_type || 'company') === 'company' ? 'selected' : ''}>Company</option>
              <option value="individual" ${c.customer_type === 'individual' ? 'selected' : ''}>Individual</option>
            </select>
          </div>
          <div class="form-group"><label class="form-label">Industry</label><input class="form-input" name="industry" value="${esc(c.industry || '')}" /></div>
          <div class="form-group"><label class="form-label">Email</label><input class="form-input" type="email" name="email" value="${esc(c.email || '')}" /></div>
          <div class="form-group"><label class="form-label">Phone</label><input class="form-input" name="phone" value="${esc(c.phone || '')}" /></div>
          <div class="form-group"><label class="form-label">Status</label>
            <select class="form-select" name="status">
              ${['active', 'vip', 'onboarding', 'at_risk', 'inactive', 'churned'].map((s) => `<option value="${s}" ${(c.status || 'active') === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Journey Stage</label>
            <select class="form-select" name="journey_stage">
              ${['onboarding', 'adoption', 'growth', 'renewal', 'advocacy', 'at_risk'].map((s) => `<option value="${s}" ${(c.journey_stage || 'onboarding') === s ? 'selected' : ''}>${s}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">City</label><input class="form-input" name="city" value="${esc(c.city || '')}" /></div>
          <div class="form-group"><label class="form-label">Country</label><input class="form-input" name="country" value="${esc(c.country || '')}" /></div>
          <div class="form-group full"><label class="form-label">Account Owner</label>
            <select class="form-select" name="assigned_to">
              <option value="">Unassigned</option>
              ${users.map((u) => `<option value="${u.id}" ${c.assigned_to === u.id ? 'selected' : ''}>${esc(u.full_name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group full"><label class="form-label">Notes</label><textarea class="form-textarea" name="notes">${esc(c.notes || '')}</textarea></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="cust-save-btn">Save Customer</button>`,
    });

    document.getElementById('cust-save-btn').onclick = async () => {
      const form = document.getElementById('cust-form');
      if (!form.reportValidity()) return;
      const payload = Meridian.ui.serializeForm(form);
      if (!payload.assigned_to) delete payload.assigned_to;
      try {
        if (id) await Meridian.api.patch(`/api/customers/${id}/`, payload);
        else await Meridian.api.post('/api/customers/', payload);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Customer saved.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  async function openProfile(id) {
    const prof = await Meridian.api.get(`/api/customers/${id}/profile/`);
    const c = prof.customer;
    const { esc, money, badge, formatDate, formatDateTime } = Meridian.ui;
    Meridian.ui.openDrawer({
      title: `360° Account — ${c.name}`,
      body: `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
          <div>${badge(c.status)} ${badge(c.churn_risk)} ${badge(c.journey_stage, 'primary')}</div>
          <strong class="font-display" style="font-size:20px;color:var(--success);">${money(c.lifetime_value)}</strong>
        </div>
        <div class="form-grid" style="font-size:13px;margin-bottom:16px;padding:12px;background:var(--bg-surface-2);border-radius:12px;">
          <div><strong>Health Score:</strong> ${c.health_score}/100</div>
          <div><strong>Industry:</strong> ${esc(c.industry || '—')}</div>
          <div><strong>Email:</strong> ${esc(c.email || '—')}</div>
          <div><strong>Phone:</strong> ${esc(c.phone || '—')}</div>
        </div>

        <h4>Contacts (${prof.contacts.length})</h4>
        ${prof.contacts.map((ct) => `<div style="padding:7px 0;border-bottom:1px solid var(--border);font-size:13px;"><strong>${esc(ct.full_name)}</strong> — ${esc(ct.job_title)} <span style="color:var(--text-muted);">${esc(ct.email)}</span></div>`).join('') || '<p style="color:var(--text-muted);font-size:12.5px;">No contacts linked.</p>'}

        <h4 style="margin-top:16px;">Deals (${prof.deals.length})</h4>
        ${prof.deals.map((d) => `<div style="display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--border);font-size:13px;"><span>${esc(d.title)}</span><span>${badge(d.status)} <strong>${money(d.value)}</strong></span></div>`).join('') || '<p style="color:var(--text-muted);font-size:12.5px;">No deals yet.</p>'}

        <h4 style="margin-top:16px;">Invoices (${prof.invoices.length})</h4>
        ${prof.invoices.map((i) => `<div style="display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--border);font-size:13px;"><span class="font-mono">${esc(i.invoice_number)}</span><span>${badge(i.status)} <strong>${money(i.total_amount)}</strong></span></div>`).join('') || '<p style="color:var(--text-muted);font-size:12.5px;">No invoices yet.</p>'}

        <h4 style="margin-top:16px;">Support Tickets (${prof.tickets.length})</h4>
        ${prof.tickets.map((t) => `<div style="display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--border);font-size:13px;"><span>${esc(t.ticket_number)}: ${esc(t.subject)}</span>${badge(t.status)}</div>`).join('') || '<p style="color:var(--text-muted);font-size:12.5px;">No tickets.</p>'}

        <h4 style="margin-top:16px;">Account Notes</h4>
        <div style="display:flex;gap:8px;margin-bottom:10px;">
          <input class="form-input" id="cust-new-note" placeholder="Add account note..." />
          <button class="btn btn-primary btn-sm" id="cust-add-note">Save</button>
        </div>
        ${prof.notes.map((n) => `<div style="padding:9px;border:1px solid var(--border);border-radius:10px;margin-bottom:7px;font-size:12.5px;">${esc(n.content)}<div style="color:var(--text-muted);margin-top:3px;">${esc(n.author_name)} &bull; ${formatDateTime(n.created_at)}</div></div>`).join('')}
      `,
    });
    document.getElementById('cust-add-note').onclick = async () => {
      const val = document.getElementById('cust-new-note').value.trim();
      if (!val) return;
      await Meridian.api.post(`/api/customers/${id}/notes/`, { content: val });
      Meridian.ui.toast('Account note added.', 'success');
      openProfile(id);
    };
  }

  async function deleteCustomer(id, name) {
    const ok = await Meridian.ui.confirmDialog({ title: 'Delete Customer', message: `Archive customer "${name}"?` });
    if (!ok) return;
    await Meridian.api.del(`/api/customers/${id}/`);
    Meridian.ui.toast('Customer archived.', 'success');
    if (lastContainer) render(lastContainer);
  }

  return { render, goPage, openForm, openProfile, deleteCustomer };
})();
