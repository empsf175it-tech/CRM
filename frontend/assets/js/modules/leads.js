/* Meridian CRM — Lead Management Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.leads = (function () {
  let state = { page: 1, search: '', status: '', source: '', priority: '' };
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [data, analytics] = await Promise.all([
        Meridian.api.get('/api/leads/', state),
        Meridian.api.get('/api/leads/analytics/'),
      ]);
      const { esc, money, badge, paginationHtml } = Meridian.ui;
      const canCreate = Meridian.can('leads', 'create');
      const canEdit = Meridian.can('leads', 'edit');
      const canDelete = Meridian.can('leads', 'delete');

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Lead Management</h1>
            <div class="page-subtitle">Capture, score, distribute, and convert inbound and outbound opportunities.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="lead-dup-btn"><i data-lucide="copy"></i>Duplicates</button>
            ${canCreate ? `<button class="btn btn-secondary btn-sm" id="lead-import-btn"><i data-lucide="upload"></i>Import CSV/XLSX</button>` : ''}
            <button class="btn btn-secondary btn-sm" id="lead-export-csv"><i data-lucide="download"></i>CSV</button>
            <button class="btn btn-secondary btn-sm" id="lead-export-xlsx"><i data-lucide="file-spreadsheet"></i>Excel</button>
            ${canCreate ? `<button class="btn btn-primary btn-sm" id="lead-new-btn"><i data-lucide="plus"></i>New Lead</button>` : ''}
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Leads</div><div class="kpi-value">${analytics.total_leads}</div></div>
          <div class="kpi-card"><div class="kpi-label">Converted</div><div class="kpi-value" style="color:var(--success);">${analytics.converted_leads}</div><div class="kpi-sub">${analytics.conversion_rate}% conversion rate</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg Response Time</div><div class="kpi-value">${analytics.avg_response_time_minutes !== null ? analytics.avg_response_time_minutes + 'm' : '—'}</div></div>
          <div class="kpi-card"><div class="kpi-label">Inactive Leads</div><div class="kpi-value" style="color:var(--warning);">${analytics.inactive_leads}</div></div>
        </div>

        <div class="card">
          <div class="toolbar">
            <div class="toolbar-filters">
              <input class="form-input" id="lead-search" placeholder="Search name, email, company..." value="${esc(state.search)}" />
              <select class="form-select" id="lead-status">
                <option value="">All Statuses</option>
                ${['new', 'contacted', 'qualified', 'proposal', 'negotiation', 'converted', 'unqualified', 'lost'].map((s) => `<option value="${s}" ${state.status === s ? 'selected' : ''}>${s}</option>`).join('')}
              </select>
              <select class="form-select" id="lead-source">
                <option value="">All Sources</option>
                ${['website', 'referral', 'linkedin', 'cold_call', 'email_campaign', 'trade_show', 'partner', 'web_form', 'other'].map((s) => `<option value="${s}" ${state.source === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
              </select>
              <select class="form-select" id="lead-priority">
                <option value="">All Priorities</option>
                ${['low', 'medium', 'high', 'urgent'].map((p) => `<option value="${p}" ${state.priority === p ? 'selected' : ''}>${p}</option>`).join('')}
              </select>
            </div>
          </div>

          <div class="table-wrap">
            ${data.results.length ? `
              <table class="data-table">
                <thead>
                  <tr>
                    <th>Lead</th><th>Company &amp; Title</th><th>Source</th><th>Status</th><th>Priority</th><th>Score</th><th>Est. Value</th><th>Owner</th><th style="text-align:right;">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  ${data.results.map((l) => `
                    <tr>
                      <td>
                        <a href="#" onclick="event.preventDefault();Meridian.modules.leads.openProfile('${l.id}')" style="font-weight:600;color:var(--text-primary);">${esc(l.full_name)}</a>
                        <div style="font-size:12px;color:var(--text-muted);">${esc(l.email || l.phone || '—')}</div>
                      </td>
                      <td>${esc(l.company_name || '—')}<div style="font-size:11.5px;color:var(--text-muted);">${esc(l.job_title)}</div></td>
                      <td>${badge(l.source, 'muted')}</td>
                      <td>${badge(l.status)}</td>
                      <td>${badge(l.priority)}</td>
                      <td>
                        <div style="display:flex;align-items:center;gap:6px;">
                          <div class="progress-bar" style="width:52px;"><div class="progress-fill" style="width:${l.score}%;background:${l.score >= 70 ? 'var(--success)' : l.score >= 45 ? 'var(--warning)' : 'var(--danger)'};"></div></div>
                          <span class="font-mono" style="font-size:12px;font-weight:700;">${l.score}</span>
                        </div>
                      </td>
                      <td class="tabular-nums">${money(l.estimated_value)}</td>
                      <td>${esc(l.assigned_to_name || 'Unassigned')}</td>
                      <td style="text-align:right;white-space:nowrap;">
                        ${canEdit && l.status !== 'converted' ? `<button class="btn btn-success btn-sm" onclick="Meridian.modules.leads.convertLead('${l.id}')" title="Convert to Customer & Deal">Convert</button>` : ''}
                        <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.leads.openProfile('${l.id}')">View</button>
                        ${canEdit ? `<button class="btn btn-ghost btn-sm" onclick="Meridian.modules.leads.openForm('${l.id}')">Edit</button>` : ''}
                        ${canDelete ? `<button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.leads.deleteLead('${l.id}','${esc(l.full_name)}')">Del</button>` : ''}
                      </td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            ` : Meridian.ui.emptyState('user-plus', 'No leads found', 'Adjust your filters or add a new lead to begin tracking opportunities.')}
          </div>
          ${paginationHtml(data, 'Meridian.modules.leads.goPage')}
        </div>
      `;

      Meridian.ui.icons();
      let st;
      document.getElementById('lead-search')?.addEventListener('input', (e) => {
        clearTimeout(st);
        st = setTimeout(() => { state.search = e.target.value.trim(); state.page = 1; render(container); }, 280);
      });
      ['status', 'source', 'priority'].forEach((k) => {
        document.getElementById('lead-' + k)?.addEventListener('change', (e) => { state[k] = e.target.value; state.page = 1; render(container); });
      });
      document.getElementById('lead-new-btn')?.addEventListener('click', () => openForm());
      document.getElementById('lead-export-csv')?.addEventListener('click', () => Meridian.api.download('/api/leads/export/?format=csv', 'meridian_leads.csv'));
      document.getElementById('lead-export-xlsx')?.addEventListener('click', () => Meridian.api.download('/api/leads/export/?format=xlsx', 'meridian_leads.xlsx'));
      document.getElementById('lead-import-btn')?.addEventListener('click', openImportModal);
      document.getElementById('lead-dup-btn')?.addEventListener('click', showDuplicates);
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Could not load leads', err.message);
      Meridian.ui.icons();
    }
  }

  function goPage(p) { state.page = p; if (lastContainer) render(lastContainer); }

  async function openForm(id = null) {
    let lead = {};
    if (id) lead = await Meridian.api.get(`/api/leads/${id}/`);
    const { esc } = Meridian.ui;
    const users = Meridian.state.users || [];

    Meridian.ui.openModal({
      title: id ? `Edit Lead: ${lead.full_name}` : 'Create New Lead',
      body: `
        <form id="lead-form" class="form-grid">
          <div class="form-group"><label class="form-label">First Name *</label><input class="form-input" name="first_name" required value="${esc(lead.first_name || '')}" /></div>
          <div class="form-group"><label class="form-label">Last Name</label><input class="form-input" name="last_name" value="${esc(lead.last_name || '')}" /></div>
          <div class="form-group"><label class="form-label">Email</label><input class="form-input" type="email" name="email" value="${esc(lead.email || '')}" /></div>
          <div class="form-group"><label class="form-label">Phone</label><input class="form-input" name="phone" value="${esc(lead.phone || '')}" /></div>
          <div class="form-group"><label class="form-label">Company Name</label><input class="form-input" name="company_name" value="${esc(lead.company_name || '')}" /></div>
          <div class="form-group"><label class="form-label">Job Title</label><input class="form-input" name="job_title" value="${esc(lead.job_title || '')}" /></div>
          <div class="form-group"><label class="form-label">Source</label>
            <select class="form-select" name="source">
              ${['website', 'referral', 'linkedin', 'cold_call', 'email_campaign', 'trade_show', 'partner', 'web_form', 'other'].map((s) => `<option value="${s}" ${(lead.source || 'website') === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Status</label>
            <select class="form-select" name="status">
              ${['new', 'contacted', 'qualified', 'proposal', 'negotiation', 'unqualified', 'lost'].map((s) => `<option value="${s}" ${(lead.status || 'new') === s ? 'selected' : ''}>${s}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Priority</label>
            <select class="form-select" name="priority">
              ${['low', 'medium', 'high', 'urgent'].map((p) => `<option value="${p}" ${(lead.priority || 'medium') === p ? 'selected' : ''}>${p}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Estimated Value ($)</label><input class="form-input" type="number" step="0.01" name="estimated_value" value="${lead.estimated_value || 0}" /></div>
          <div class="form-group full"><label class="form-label">Assign Owner (leave blank for auto round-robin)</label>
            <select class="form-select" name="assigned_to">
              <option value="">Auto Round-Robin Assignment</option>
              ${users.map((u) => `<option value="${u.id}" ${lead.assigned_to === u.id ? 'selected' : ''}>${esc(u.full_name)} (${esc(u.role_name)})</option>`).join('')}
            </select>
          </div>
          <div class="form-group full"><label class="form-label">Notes</label><textarea class="form-textarea" name="notes">${esc(lead.notes || '')}</textarea></div>
        </form>
      `,
      footer: `
        <button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button>
        <button class="btn btn-primary" id="lead-save-btn">${id ? 'Update Lead' : 'Create Lead'}</button>
      `,
    });

    document.getElementById('lead-save-btn').onclick = async () => {
      const form = document.getElementById('lead-form');
      if (!form.reportValidity()) return;
      const payload = Meridian.ui.serializeForm(form);
      if (!payload.assigned_to) delete payload.assigned_to;
      try {
        if (id) await Meridian.api.patch(`/api/leads/${id}/`, payload);
        else await Meridian.api.post('/api/leads/', payload);
        Meridian.ui.closeModal();
        Meridian.ui.toast(id ? 'Lead updated.' : 'Lead created & scored.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  async function openProfile(id) {
    const [lead, notes, timeline] = await Promise.all([
      Meridian.api.get(`/api/leads/${id}/`),
      Meridian.api.get(`/api/leads/${id}/notes/`),
      Meridian.api.get(`/api/leads/${id}/timeline/`),
    ]);
    const { esc, money, badge, formatDateTime } = Meridian.ui;
    Meridian.ui.openDrawer({
      title: `Lead Profile — ${lead.full_name}`,
      body: `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
          <div>${badge(lead.status)} ${badge(lead.priority)}</div>
          <strong class="font-display" style="font-size:18px;color:var(--accent);">Score ${lead.score}/100</strong>
        </div>
        ${lead.follow_up_recommendation ? `<div class="tenant-pill" style="margin-bottom:14px;border-color:var(--accent);"><div><strong style="font-size:12px;">Smart Recommendation</strong><div style="font-size:12.5px;color:var(--text-secondary);">${esc(lead.follow_up_recommendation)}</div></div></div>` : ''}
        <div class="form-grid" style="margin-bottom:16px;font-size:13px;">
          <div><span style="color:var(--text-muted);">Company:</span> <strong>${esc(lead.company_name || '—')}</strong></div>
          <div><span style="color:var(--text-muted);">Value:</span> <strong>${money(lead.estimated_value)}</strong></div>
          <div><span style="color:var(--text-muted);">Email:</span> ${esc(lead.email || '—')}</div>
          <div><span style="color:var(--text-muted);">Phone:</span> ${esc(lead.phone || '—')}</div>
          <div><span style="color:var(--text-muted);">Source:</span> ${esc(lead.source)}</div>
          <div><span style="color:var(--text-muted);">Owner:</span> ${esc(lead.assigned_to_name || 'Unassigned')}</div>
        </div>
        ${lead.status !== 'converted' ? `<button class="btn btn-success btn-sm" style="margin-bottom:16px;width:100%;" onclick="Meridian.modules.leads.convertLead('${lead.id}')">Convert into Customer, Contact &amp; Deal</button>` : ''}
        <h4 style="margin:12px 0 8px;">Add Lead Note</h4>
        <div style="display:flex;gap:8px;margin-bottom:14px;">
          <input class="form-input" id="new-lead-note" placeholder="Log call outcome or follow-up note..." />
          <button class="btn btn-primary btn-sm" id="add-lead-note-btn">Add</button>
        </div>
        <h4 style="margin:14px 0 8px;">Notes (${notes.length})</h4>
        ${notes.map((n) => `<div style="padding:10px;border:1px solid var(--border);border-radius:10px;margin-bottom:8px;font-size:13px;"><div>${esc(n.content)}</div><small style="color:var(--text-muted);">${esc(n.author_name)} &bull; ${formatDateTime(n.created_at)}</small></div>`).join('') || '<p style="color:var(--text-muted);font-size:13px;">No notes yet.</p>'}
        <h4 style="margin:14px 0 8px;">Activity Timeline</h4>
        ${timeline.map((t) => `<div style="padding:8px 0;border-bottom:1px solid var(--border);font-size:12.5px;"><strong>${esc(t.title)}</strong><div style="color:var(--text-secondary);">${esc(t.description)}</div><small style="color:var(--text-muted);">${formatDateTime(t.timestamp)}</small></div>`).join('') || '<p style="color:var(--text-muted);font-size:13px;">No activity yet.</p>'}
      `,
    });
    document.getElementById('add-lead-note-btn').onclick = async () => {
      const val = document.getElementById('new-lead-note').value.trim();
      if (!val) return;
      await Meridian.api.post(`/api/leads/${id}/notes/`, { content: val });
      Meridian.ui.toast('Note added.', 'success');
      openProfile(id);
    };
  }

  async function convertLead(id) {
    const ok = await Meridian.ui.confirmDialog({
      title: 'Convert Lead to Customer & Deal',
      message: 'This creates a new Customer account, primary Contact, and Deal in your default pipeline.',
      confirmText: 'Convert Lead',
      danger: false,
    });
    if (!ok) return;
    try {
      await Meridian.api.post(`/api/leads/${id}/convert/`, { create_deal: true });
      Meridian.ui.closeDrawer();
      Meridian.ui.toast('Lead converted into Customer, Contact, and Deal!', 'success');
      if (lastContainer) render(lastContainer);
    } catch (err) {
      Meridian.ui.toast(err.message, 'error');
    }
  }

  async function deleteLead(id, name) {
    const ok = await Meridian.ui.confirmDialog({ title: 'Delete Lead', message: `Remove lead "${name}"?` });
    if (!ok) return;
    await Meridian.api.del(`/api/leads/${id}/`);
    Meridian.ui.toast('Lead deleted.', 'success');
    if (lastContainer) render(lastContainer);
  }

  function openImportModal() {
    Meridian.ui.openModal({
      title: 'Import Leads (CSV or Excel XLSX)',
      body: `
        <p style="font-size:13px;color:var(--text-secondary);margin-top:0;">Upload a CSV or XLSX file with columns: <code>first_name, last_name, email, phone, company_name, job_title, source, estimated_value</code>. Duplicates by email are automatically skipped.</p>
        <input type="file" id="lead-import-file" accept=".csv,.xlsx" class="form-input" />
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="run-lead-import">Import File</button>`,
    });
    document.getElementById('run-lead-import').onclick = async () => {
      const f = document.getElementById('lead-import-file').files[0];
      if (!f) return Meridian.ui.toast('Select a file first.', 'warning');
      const fd = new FormData();
      fd.append('file', f);
      try {
        const res = await Meridian.api.upload('/api/leads/import/', fd);
        Meridian.ui.closeModal();
        Meridian.ui.toast(`Imported ${res.created} leads (${res.skipped_duplicates} duplicates skipped).`, 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  async function showDuplicates() {
    const dups = await Meridian.api.get('/api/leads/duplicates/');
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: `Duplicate Lead Scanner (${dups.length} found)`,
      body: dups.length
        ? dups.map((l) => `<div style="padding:10px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;"><div><strong>${esc(l.full_name)}</strong> (${esc(l.email)})</div><span class="badge badge-warning">${esc(l.status)}</span></div>`).join('')
        : Meridian.ui.emptyState('shield-check', 'Zero duplicate leads detected', 'Your lead database is completely clean.'),
      footer: `<button class="btn btn-primary" onclick="Meridian.ui.closeModal()">Close</button>`,
    });
  }

  return { render, goPage, openForm, openProfile, convertLead, deleteLead };
})();
