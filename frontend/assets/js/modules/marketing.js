/* Meridian CRM — Marketing Automation, Audiences, Sequences & Web Forms */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.marketing = (function () {
  let tab = 'campaigns';
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [camps, auds, seqs, pages, forms, analytics] = await Promise.all([
        Meridian.api.get('/api/marketing/campaigns/'),
        Meridian.api.get('/api/marketing/audiences/'),
        Meridian.api.get('/api/marketing/sequences/'),
        Meridian.api.get('/api/marketing/landing-pages/'),
        Meridian.api.get('/api/marketing/forms/'),
        Meridian.api.get('/api/marketing/campaigns/analytics/'),
      ]);
      const { esc, money, badge } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Marketing Automation</h1>
            <div class="page-subtitle">Campaigns, CRM audience segmentation, lead-nurturing sequences, landing pages, and web forms.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="mkt-new-aud"><i data-lucide="users"></i>New Audience</button>
            <button class="btn btn-secondary btn-sm" id="mkt-new-form"><i data-lucide="file-input"></i>New Web Form</button>
            <button class="btn btn-primary btn-sm" id="mkt-new-camp"><i data-lucide="megaphone"></i>New Campaign</button>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Campaigns</div><div class="kpi-value">${analytics.campaigns_count}</div><div class="kpi-sub">${analytics.active_count} active</div></div>
          <div class="kpi-card"><div class="kpi-label">Attributed Revenue</div><div class="kpi-value" style="color:var(--success);">${money(analytics.total_revenue)}</div><div class="kpi-sub">Budget: ${money(analytics.total_budget)}</div></div>
          <div class="kpi-card"><div class="kpi-label">Messages Dispatched</div><div class="kpi-value">${analytics.total_sent.toLocaleString()}</div><div class="kpi-sub">${analytics.total_opens.toLocaleString()} opens</div></div>
          <div class="kpi-card"><div class="kpi-label">Conversions</div><div class="kpi-value" style="color:var(--accent);">${analytics.total_conversions}</div></div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'campaigns' ? 'active' : ''}" data-mt="campaigns">Campaigns (${camps.results.length})</button>
          <button class="tab-btn ${tab === 'audiences' ? 'active' : ''}" data-mt="audiences">Audiences (${auds.results.length})</button>
          <button class="tab-btn ${tab === 'sequences' ? 'active' : ''}" data-mt="sequences">Email Sequences (${seqs.results.length})</button>
          <button class="tab-btn ${tab === 'forms' ? 'active' : ''}" data-mt="forms">Landing Pages &amp; Web Forms (${forms.results.length})</button>
        </div>

        <div id="mkt-body"></div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-mt]').forEach((b) => { b.onclick = () => { tab = b.dataset.mt; render(container); }; });
      document.getElementById('mkt-new-camp').onclick = () => openCampaignModal(auds.results);
      document.getElementById('mkt-new-aud').onclick = openAudienceModal;
      document.getElementById('mkt-new-form').onclick = openWebFormModal;

      const body = document.getElementById('mkt-body');
      if (tab === 'campaigns') {
        body.innerHTML = `<div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Campaign</th><th>Channel</th><th>Status</th><th>Budget</th><th>Revenue</th><th>ROI</th><th>Open / Click</th><th style="text-align:right;">Actions</th></tr></thead>
          <tbody>
            ${camps.results.map((c) => `
              <tr>
                <td><strong>${esc(c.name)}</strong><div style="font-size:12px;color:var(--text-muted);">${esc(c.audience_name || 'All CRM')}</div></td>
                <td>${badge(c.channel, 'muted')}</td>
                <td>${badge(c.status)}</td>
                <td>${money(c.budget)}</td>
                <td style="color:var(--success);font-weight:600;">${money(c.revenue_generated)}</td>
                <td><span class="badge ${c.roi_percent >= 0 ? 'badge-success' : 'badge-danger'}">${c.roi_percent}%</span></td>
                <td>${c.open_rate}% / ${c.click_rate}%</td>
                <td style="text-align:right;"><button class="btn btn-primary btn-sm" onclick="Meridian.modules.marketing.launch('${c.id}')">Launch</button></td>
              </tr>
            `).join('')}
          </tbody>
        </table></div></div>`;
      } else if (tab === 'audiences') {
        body.innerHTML = `<div class="grid-3">${auds.results.map((a) => `
          <div class="card"><div class="card-body">
            <div style="display:flex;justify-content:space-between;"><strong>${esc(a.name)}</strong>${badge(a.target_type, 'primary')}</div>
            <p style="font-size:12.5px;color:var(--text-secondary);">${esc(a.description || 'Dynamic CRM segment')}</p>
            <div style="font-size:22px;font-weight:700;" class="font-display">${a.estimated_size} <span style="font-size:12px;color:var(--text-muted);font-weight:400;">matched contacts</span></div>
          </div></div>
        `).join('')}</div>`;
      } else if (tab === 'sequences') {
        body.innerHTML = `<div class="grid-2">${seqs.results.map((s) => `
          <div class="card"><div class="card-header"><h3>${esc(s.name)}</h3>${badge(s.is_active ? 'active' : 'paused')}</div>
          <div class="card-body">
            <div style="font-size:12px;color:var(--text-muted);margin-bottom:10px;">Trigger: <code>${esc(s.trigger_event)}</code> &bull; Enrolled: <strong>${s.enrolled_count}</strong></div>
            ${(s.steps || []).map((st, idx) => `<div style="padding:8px 10px;border:1px solid var(--border);border-radius:8px;margin-bottom:6px;font-size:13px;"><strong>Step ${idx + 1} (Day ${st.delay_days}):</strong> ${esc(st.subject)}</div>`).join('')}
          </div></div>
        `).join('')}</div>`;
      } else {
        body.innerHTML = `
          <div class="grid-2">
            <div class="card"><div class="card-header"><h3>Lead Capture Web Forms</h3></div><div class="card-body">
              ${forms.results.map((f) => `
                <div style="padding:12px;border:1px solid var(--border);border-radius:12px;margin-bottom:10px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong>${esc(f.name)}</strong>
                    <span class="badge badge-success">${f.submissions_count} leads captured</span>
                  </div>
                  <div class="font-mono" style="font-size:11.5px;color:var(--text-muted);margin:6px 0;">POST /api/marketing/forms/${esc(f.slug)}/submit/</div>
                  <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.marketing.testForm('${esc(f.slug)}','${esc(f.name)}')">Test Live Submission</button>
                </div>
              `).join('')}
            </div></div>
            <div class="card"><div class="card-header"><h3>Landing Pages</h3></div><div class="card-body">
              ${pages.results.map((p) => `
                <div style="padding:12px;border:1px solid var(--border);border-radius:12px;margin-bottom:10px;">
                  <div style="display:flex;justify-content:space-between;"><strong>${esc(p.title)}</strong>${badge(p.is_published ? 'active' : 'draft')}</div>
                  <div style="font-size:12.5px;color:var(--text-secondary);margin-top:4px;">${esc(p.headline)}</div>
                  <small style="color:var(--text-muted);">${p.views_count} views &bull; ${p.submissions_count} conversions</small>
                </div>
              `).join('')}
            </div></div>
          </div>
        `;
      }
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Marketing module error', err.message);
    }
  }

  async function launch(id) {
    const res = await Meridian.api.post(`/api/marketing/campaigns/${id}/launch/`, {});
    Meridian.ui.toast(res.detail, 'success');
    render(lastContainer);
  }

  function openCampaignModal(audiences) {
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: 'Create Marketing Campaign',
      body: `<form id="camp-form" class="form-grid">
        <div class="form-group full"><label class="form-label">Campaign Name *</label><input class="form-input" name="name" required /></div>
        <div class="form-group"><label class="form-label">Channel</label><select class="form-select" name="channel"><option value="email">Email</option><option value="newsletter">Newsletter</option><option value="webinar">Webinar</option><option value="social">Social</option><option value="paid_ads">Paid Ads</option></select></div>
        <div class="form-group"><label class="form-label">Target Audience</label><select class="form-select" name="audience"><option value="">All Contacts</option>${audiences.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Budget ($)</label><input class="form-input" type="number" name="budget" value="5000" /></div>
        <div class="form-group"><label class="form-label">Subject Line</label><input class="form-input" name="subject_line" /></div>
        <div class="form-group full"><label class="form-label">Email Content</label><textarea class="form-textarea" name="content_html"></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-camp">Create Campaign</button>`,
    });
    document.getElementById('save-camp').onclick = async () => {
      const f = document.getElementById('camp-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      if (!p.audience) delete p.audience;
      await Meridian.api.post('/api/marketing/campaigns/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Campaign created.', 'success');
      render(lastContainer);
    };
  }

  function openAudienceModal() {
    Meridian.ui.openModal({
      title: 'Create Dynamic Audience Segment',
      body: `<form id="aud-form">
        <div class="form-group"><label class="form-label">Audience Name *</label><input class="form-input" name="name" required /></div>
        <div class="form-group"><label class="form-label">Target CRM Records</label><select class="form-select" name="target_type"><option value="leads">Leads</option><option value="customers">Customers</option><option value="mixed">Leads &amp; Customers</option><option value="contacts">Contacts</option></select></div>
        <div class="form-group"><label class="form-label">Description</label><textarea class="form-textarea" name="description"></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-aud">Create</button>`,
    });
    document.getElementById('save-aud').onclick = async () => {
      const f = document.getElementById('aud-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/marketing/audiences/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Audience segment built from CRM data.', 'success');
      render(lastContainer);
    };
  }

  function openWebFormModal() {
    Meridian.ui.openModal({
      title: 'Build Lead Capture Web Form',
      body: `<form id="wf-create-form">
        <div class="form-group"><label class="form-label">Form Name *</label><input class="form-input" name="name" required placeholder="Enterprise Contact Form" /></div>
        <div class="form-group"><label class="form-label">Success Message</label><input class="form-input" name="success_message" value="Thanks! We will contact you shortly." /></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-wf">Create Form</button>`,
    });
    document.getElementById('save-wf').onclick = async () => {
      const f = document.getElementById('wf-create-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      p.fields_schema = [
        { name: 'first_name', label: 'First Name', type: 'text', required: true },
        { name: 'email', label: 'Email', type: 'email', required: true },
        { name: 'company_name', label: 'Company', type: 'text', required: false },
      ];
      await Meridian.api.post('/api/marketing/forms/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Web form published.', 'success');
      render(lastContainer);
    };
  }

  function testForm(slug, name) {
    Meridian.ui.openModal({
      title: `Submit Test Lead — ${name}`,
      body: `<form id="test-sub-form" class="form-grid">
        <div class="form-group"><label class="form-label">First Name *</label><input class="form-input" name="first_name" required value="Jordan" /></div>
        <div class="form-group"><label class="form-label">Last Name</label><input class="form-input" name="last_name" value="Lee" /></div>
        <div class="form-group full"><label class="form-label">Work Email *</label><input class="form-input" name="email" type="email" required value="jordan.lee@example.io" /></div>
        <div class="form-group full"><label class="form-label">Company</label><input class="form-input" name="company_name" value="Horizon Dynamics" /></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="run-sub">Submit Form</button>`,
    });
    document.getElementById('run-sub').onclick = async () => {
      const f = document.getElementById('test-sub-form');
      if (!f.reportValidity()) return;
      const res = await Meridian.api.post(`/api/marketing/forms/${slug}/submit/`, Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast(`${res.detail} (Lead created in CRM!)`, 'success');
      render(lastContainer);
    };
  }

  return { render, launch, testForm };
})();
