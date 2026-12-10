/* Meridian CRM — Enterprise Settings, RBAC, Security (2FA/Sessions), Custom Fields/Modules, Integrations, API Keys & Audit */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.settings = (function () {
  let activeTab = 'company';
  let lastContainer = null;

  async function render(container, subRoute = '') {
    lastContainer = container;
    if (subRoute) activeTab = subRoute;
    container.innerHTML = Meridian.ui.skeletonPage();
    const { esc } = Meridian.ui;

    const tabs = [
      ['company', 'Company & Branches'],
      ['profile', 'Profile & Security (2FA)'],
      ['users', 'Users & RBAC Roles'],
      ['custom', 'Custom Fields & Modules'],
      ['integrations', 'Integrations & API Keys'],
      ['audit', 'Audit Trail & Backup'],
    ];

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Settings &amp; Administration</h1>
          <div class="page-subtitle">Multi-tenant configuration, RBAC governance, 2FA security, custom schemas, encrypted integrations, and audit trails.</div>
        </div>
      </div>
      <div class="tabs">
        ${tabs.map(([id, label]) => `<button class="tab-btn ${activeTab === id ? 'active' : ''}" data-stab="${id}">${esc(label)}</button>`).join('')}
      </div>
      <div id="settings-body">${Meridian.ui.skeletonPage()}</div>
    `;
    document.querySelectorAll('[data-stab]').forEach((b) => {
      b.onclick = () => { activeTab = b.dataset.stab; render(container); };
    });

    const body = document.getElementById('settings-body');
    try {
      if (activeTab === 'company') await renderCompanyTab(body);
      else if (activeTab === 'profile') await renderProfileTab(body);
      else if (activeTab === 'users') await renderUsersTab(body);
      else if (activeTab === 'custom') await renderCustomTab(body);
      else if (activeTab === 'integrations') await renderIntegrationsTab(body);
      else await renderAuditTab(body);
      Meridian.ui.icons();
    } catch (err) {
      body.innerHTML = Meridian.ui.emptyState('shield-alert', 'Access or load issue', err.message);
      Meridian.ui.icons();
    }
  }

  async function renderCompanyTab(body) {
    const [company, branchesResp] = await Promise.all([
      Meridian.api.get('/api/companies/current/'),
      Meridian.api.get('/api/branches/'),
    ]);
    const branches = branchesResp.results || [];
    const { esc, badge } = Meridian.ui;

    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3>Company Profile &amp; Defaults</h3></div>
          <div class="card-body">
            <form id="co-form" class="form-grid">
              <div class="form-group full"><label class="form-label">Company Name</label><input class="form-input" name="name" value="${esc(company.name)}" /></div>
              <div class="form-group"><label class="form-label">Industry</label><input class="form-input" name="industry" value="${esc(company.industry)}" /></div>
              <div class="form-group"><label class="form-label">Tax ID</label><input class="form-input" name="tax_id" value="${esc(company.tax_id)}" /></div>
              <div class="form-group"><label class="form-label">Default Currency</label><input class="form-input" name="default_currency" value="${esc(company.default_currency)}" /></div>
              <div class="form-group"><label class="form-label">Invoice Prefix</label><input class="form-input" name="invoice_prefix" value="${esc(company.invoice_prefix)}" /></div>
              <div class="form-group"><label class="form-label">Time Zone</label><input class="form-input" name="timezone" value="${esc(company.timezone)}" /></div>
              <div class="form-group"><label class="form-label">Language</label><input class="form-input" name="language" value="${esc(company.language)}" /></div>
              <div class="form-group full"><label class="form-label">Address</label><input class="form-input" name="address_line1" value="${esc(company.address_line1)}" /></div>
            </form>
            <button class="btn btn-primary" id="save-co-btn">Save Company Settings</button>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3>Branches (${branches.length})</h3><button class="btn btn-primary btn-sm" id="add-branch-btn">+ Branch</button></div>
          <div class="card-body">
            ${branches.map((b) => `
              <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
                <div><strong>${esc(b.name)}</strong> <span class="font-mono" style="font-size:11.5px;color:var(--text-muted);">${esc(b.code)}</span><div style="font-size:12px;color:var(--text-muted);">${esc(b.city)} ${esc(b.country)}</div></div>
                ${b.is_headquarters ? badge('HQ', 'primary') : badge('Branch', 'muted')}
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    `;
    document.getElementById('save-co-btn').onclick = async () => {
      try {
        await Meridian.api.patch('/api/companies/current/', Meridian.ui.serializeForm(document.getElementById('co-form')));
        Meridian.ui.toast('Company settings updated.', 'success');
      } catch (e) { Meridian.ui.toast(e.message, 'error'); }
    };
    document.getElementById('add-branch-btn').onclick = () => {
      Meridian.ui.openModal({
        title: 'Add Company Branch',
        body: `<form id="br-form" class="form-grid"><div class="form-group"><label class="form-label">Branch Name *</label><input class="form-input" name="name" required /></div><div class="form-group"><label class="form-label">Code</label><input class="form-input" name="code" placeholder="NYC-02" /></div><div class="form-group"><label class="form-label">City</label><input class="form-input" name="city" /></div><div class="form-group"><label class="form-label">Country</label><input class="form-input" name="country" /></div></form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-br">Create Branch</button>`,
      });
      document.getElementById('save-br').onclick = async () => {
        const f = document.getElementById('br-form');
        if (!f.reportValidity()) return;
        await Meridian.api.post('/api/branches/', Meridian.ui.serializeForm(f));
        Meridian.ui.closeModal();
        Meridian.ui.toast('Branch added.', 'success');
        render(lastContainer);
      };
    };
  }

  async function renderProfileTab(body) {
    const [me, sessData] = await Promise.all([
      Meridian.api.get('/api/auth/me/'),
      Meridian.api.get('/api/auth/sessions/'),
    ]);
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3>Personal Profile</h3></div>
          <div class="card-body">
            <form id="prof-form" class="form-grid">
              <div class="form-group"><label class="form-label">First Name</label><input class="form-input" name="first_name" value="${esc(me.first_name)}" /></div>
              <div class="form-group"><label class="form-label">Last Name</label><input class="form-input" name="last_name" value="${esc(me.last_name)}" /></div>
              <div class="form-group"><label class="form-label">Phone</label><input class="form-input" name="phone" value="${esc(me.phone)}" /></div>
              <div class="form-group"><label class="form-label">Job Title</label><input class="form-input" name="job_title" value="${esc(me.job_title)}" /></div>
            </form>
            <button class="btn btn-primary btn-sm" id="save-prof">Update Profile</button>

            <hr style="border:none;border-top:1px solid var(--border);margin:20px 0;" />
            <h4>Change Password</h4>
            <form id="pwd-form">
              <div class="form-group"><label class="form-label">Current Password</label><input class="form-input" type="password" name="current_password" required /></div>
              <div class="form-group"><label class="form-label">New Password (min 8 chars)</label><input class="form-input" type="password" name="new_password" required minlength="8" /></div>
              <button class="btn btn-secondary btn-sm" type="submit">Change Password</button>
            </form>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3>Two-Factor Authentication (TOTP)</h3>${badge(me.two_factor_enabled ? 'Enabled' : 'Disabled', me.two_factor_enabled ? 'success' : 'warning')}</div>
          <div class="card-body">
            <p style="font-size:13px;color:var(--text-secondary);margin-top:0;">Protect your account with Google Authenticator, Authy, or 1Password TOTP codes.</p>
            ${me.two_factor_enabled ? `
              <button class="btn btn-danger btn-sm" id="disable-2fa">Disable 2FA</button>
            ` : `
              <button class="btn btn-primary btn-sm" id="setup-2fa">Setup 2FA Secret</button>
              <div id="twofa-setup-box" style="margin-top:12px;"></div>
            `}
            <hr style="border:none;border-top:1px solid var(--border);margin:20px 0;" />
            <h4>Active Sessions (${sessData.sessions.length})</h4>
            ${sessData.sessions.slice(0, 5).map((s) => `
              <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);font-size:12.5px;">
                <div><strong>${esc(s.device_name)}</strong><div style="color:var(--text-muted);">${esc(s.ip_address || '')} &bull; ${formatDateTime(s.last_activity)}</div></div>
                <button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.settings.revokeSession('${s.id}')">Revoke</button>
              </div>
            `).join('')}
            <h4 style="margin-top:16px;">Recent Login History</h4>
            ${sessData.login_history.slice(0, 5).map((h) => `<div style="display:flex;justify-content:space-between;font-size:12px;padding:6px 0;border-bottom:1px solid var(--border);"><span>${esc(h.device_info || h.ip_address)}</span><span>${badge(h.success ? 'Success' : 'Failed', h.success ? 'success' : 'danger')}</span></div>`).join('')}
          </div>
        </div>
      </div>
    `;
    document.getElementById('save-prof').onclick = async () => {
      await Meridian.api.patch('/api/auth/me/', Meridian.ui.serializeForm(document.getElementById('prof-form')));
      Meridian.ui.toast('Profile updated.', 'success');
    };
    document.getElementById('pwd-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Meridian.api.post('/api/auth/change-password/', Meridian.ui.serializeForm(e.target));
        e.target.reset();
        Meridian.ui.toast('Password changed securely.', 'success');
      } catch (err) { Meridian.ui.toast(err.message, 'error'); }
    };
    document.getElementById('setup-2fa')?.addEventListener('click', async () => {
      const res = await Meridian.api.post('/api/auth/2fa/', { action: 'setup' });
      document.getElementById('twofa-setup-box').innerHTML = `
        <div style="padding:12px;border:1px solid var(--border);border-radius:10px;background:var(--bg-surface-2);">
          <div style="font-size:12px;color:var(--text-muted);">Secret Key (add to Authenticator App):</div>
          <div class="font-mono" style="font-weight:700;margin:6px 0;word-break:break-all;">${esc(res.secret)}</div>
          <div style="display:flex;gap:8px;margin-top:8px;">
            <input class="form-input font-mono" id="otp-verify-input" placeholder="Enter 6-digit code" />
            <button class="btn btn-success btn-sm" id="enable-2fa-btn">Verify &amp; Enable</button>
          </div>
        </div>
      `;
      document.getElementById('enable-2fa-btn').onclick = async () => {
        try {
          await Meridian.api.post('/api/auth/2fa/', { action: 'enable', code: document.getElementById('otp-verify-input').value.trim() });
          Meridian.ui.toast('2FA enabled!', 'success');
          render(lastContainer);
        } catch (err) { Meridian.ui.toast(err.message, 'error'); }
      };
    });
    document.getElementById('disable-2fa')?.addEventListener('click', async () => {
      const pwd = prompt('Confirm your password to disable 2FA:');
      if (!pwd) return;
      try {
        await Meridian.api.post('/api/auth/2fa/', { action: 'disable', password: pwd });
        Meridian.ui.toast('2FA disabled.', 'success');
        render(lastContainer);
      } catch (err) { Meridian.ui.toast(err.message, 'error'); }
    });
  }

  async function renderUsersTab(body) {
    const [usersResp, rolesResp] = await Promise.all([
      Meridian.api.get('/api/users/', { page_size: 100 }),
      Meridian.api.get('/api/users/roles/'),
    ]);
    const users = usersResp.results || [];
    const roles = rolesResp.results || [];
    const { esc, badge } = Meridian.ui;
    body.innerHTML = `
      <div class="card" style="margin-bottom:18px;">
        <div class="card-header"><h3>Workspace Users (${users.length})</h3><button class="btn btn-primary btn-sm" id="add-user-btn">+ Add User</button></div>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Branch</th><th>2FA</th><th>Status</th></tr></thead>
          <tbody>
            ${users.map((u) => `<tr><td><strong>${esc(u.full_name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">${esc(u.job_title)}</div></td><td>${esc(u.email)}</td><td>${badge(u.role_name, 'primary')}</td><td>${esc(u.branch_name || 'All')}</td><td>${u.two_factor_enabled ? badge('On', 'success') : badge('Off', 'muted')}</td><td>${badge(u.is_active ? 'active' : 'inactive')}</td></tr>`).join('')}
          </tbody>
        </table></div>
      </div>

      <div class="card">
        <div class="card-header"><h3>Role-Based Access Control (${roles.length} Roles)</h3></div>
        <div class="card-body"><div class="grid-3">
          ${roles.map((r) => `
            <div style="padding:12px;border:1px solid var(--border);border-radius:12px;">
              <div style="display:flex;justify-content:space-between;margin-bottom:6px;"><strong>${esc(r.name)}</strong>${badge(r.is_system ? 'System' : 'Custom', 'muted')}</div>
              <div style="font-size:12px;color:var(--text-secondary);">${r.permission_codes.length} granular backend permissions</div>
            </div>
          `).join('')}
        </div></div>
      </div>
    `;
    document.getElementById('add-user-btn').onclick = () => {
      Meridian.ui.openModal({
        title: 'Add Workspace User',
        body: `<form id="u-form" class="form-grid">
          <div class="form-group"><label class="form-label">First Name *</label><input class="form-input" name="first_name" required /></div>
          <div class="form-group"><label class="form-label">Last Name *</label><input class="form-input" name="last_name" required /></div>
          <div class="form-group full"><label class="form-label">Email *</label><input class="form-input" type="email" name="email" required /></div>
          <div class="form-group"><label class="form-label">Role *</label><select class="form-select" name="role_slug">${roles.filter((r) => r.slug !== 'super_admin').map((r) => `<option value="${r.slug}">${esc(r.name)}</option>`).join('')}</select></div>
          <div class="form-group"><label class="form-label">Job Title</label><input class="form-input" name="job_title" /></div>
          <div class="form-group full"><label class="form-label">Temporary Password *</label><input class="form-input" type="password" name="password" required minlength="8" /></div>
        </form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-u">Create User</button>`,
      });
      document.getElementById('save-u').onclick = async () => {
        const f = document.getElementById('u-form');
        if (!f.reportValidity()) return;
        try {
          await Meridian.api.post('/api/users/', Meridian.ui.serializeForm(f));
          Meridian.ui.closeModal();
          Meridian.ui.toast('User provisioned with RBAC permissions.', 'success');
          render(lastContainer);
        } catch (err) { Meridian.ui.toast(err.message, 'error'); }
      };
    };
  }

  async function renderCustomTab(body) {
    const [fieldsResp, modsResp] = await Promise.all([
      Meridian.api.get('/api/settings/custom-fields/'),
      Meridian.api.get('/api/settings/custom-modules/'),
    ]);
    const fields = fieldsResp.results || [];
    const mods = modsResp.results || [];
    const { esc, badge } = Meridian.ui;
    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3>Custom Fields (${fields.length})</h3><button class="btn btn-primary btn-sm" id="add-cf-btn">+ Custom Field</button></div>
          <div class="card-body">
            ${fields.map((f) => `<div style="display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid var(--border);"><div><strong>${esc(f.name)}</strong> <code style="font-size:11.5px;">${esc(f.slug)}</code></div><div>${badge(f.module, 'primary')} ${badge(f.field_type, 'muted')}</div></div>`).join('') || '<p style="color:var(--text-muted);">No custom fields yet.</p>'}
          </div>
        </div>
        <div class="card">
          <div class="card-header"><h3>Custom CRM Module Builder (${mods.length})</h3><button class="btn btn-primary btn-sm" id="add-cm-btn">+ New Module</button></div>
          <div class="card-body">
            ${mods.map((m) => `<div style="padding:10px;border:1px solid var(--border);border-radius:10px;margin-bottom:8px;"><div style="display:flex;justify-content:space-between;"><strong>${esc(m.name)}</strong><span class="badge badge-success">${m.records_count} records</span></div><div style="font-size:12px;color:var(--text-secondary);margin-top:3px;">${esc(m.description)}</div></div>`).join('') || '<p style="color:var(--text-muted);">Define custom business entities here.</p>'}
          </div>
        </div>
      </div>
    `;
    document.getElementById('add-cf-btn').onclick = () => {
      Meridian.ui.openModal({
        title: 'Create Custom Field',
        body: `<form id="cf-form" class="form-grid"><div class="form-group"><label class="form-label">Module</label><select class="form-select" name="module"><option value="lead">Lead</option><option value="customer">Customer</option><option value="contact">Contact</option><option value="deal">Deal</option><option value="ticket">Ticket</option></select></div><div class="form-group"><label class="form-label">Field Type</label><select class="form-select" name="field_type"><option value="text">Text</option><option value="number">Number</option><option value="date">Date</option><option value="select">Select</option><option value="boolean">Checkbox</option></select></div><div class="form-group full"><label class="form-label">Field Name *</label><input class="form-input" name="name" required placeholder="Contract Tier" /></div></form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-cf">Create</button>`,
      });
      document.getElementById('save-cf').onclick = async () => {
        const f = document.getElementById('cf-form');
        if (!f.reportValidity()) return;
        await Meridian.api.post('/api/settings/custom-fields/', Meridian.ui.serializeForm(f));
        Meridian.ui.closeModal();
        Meridian.ui.toast('Custom field created.', 'success');
        render(lastContainer);
      };
    };
    document.getElementById('add-cm-btn').onclick = () => {
      Meridian.ui.openModal({
        title: 'Create Custom CRM Module',
        body: `<form id="cm-form"><div class="form-group"><label class="form-label">Module Name *</label><input class="form-input" name="name" required placeholder="Vendor Contracts" /></div><div class="form-group"><label class="form-label">Description</label><textarea class="form-textarea" name="description"></textarea></div></form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-cm">Build Module</button>`,
      });
      document.getElementById('save-cm').onclick = async () => {
        const f = document.getElementById('cm-form');
        if (!f.reportValidity()) return;
        await Meridian.api.post('/api/settings/custom-modules/', Meridian.ui.serializeForm(f));
        Meridian.ui.closeModal();
        Meridian.ui.toast('Custom module created.', 'success');
        render(lastContainer);
      };
    };
  }

  async function renderIntegrationsTab(body) {
    const [intResp, keysResp] = await Promise.all([
      Meridian.api.get('/api/integrations/'),
      Meridian.api.get('/api/settings/api-keys/'),
    ]);
    const configs = intResp.results || [];
    const keys = keysResp.results || [];
    const { esc, badge, formatDateTime } = Meridian.ui;
    const providers = [
      ['ai_provider', 'AI Provider (OpenAI / Gemini / Anthropic / Ollama)', 'provider, model', 'api_key'],
      ['whatsapp', 'WhatsApp Business Cloud API', 'phone_number_id', 'access_token'],
      ['twilio_sms', 'Twilio SMS Gateway', 'account_sid, from_number', 'auth_token'],
      ['stripe', 'Stripe Payments', 'publishable_key', 'secret_key'],
      ['razorpay', 'Razorpay Payments', 'key_id', 'key_secret'],
      ['google_calendar', 'Google Calendar OAuth', 'client_id, redirect_uri', 'client_secret'],
    ];

    body.innerHTML = `
      <div class="card" style="margin-bottom:18px;">
        <div class="card-header"><h3>External Service Integrations (Fernet Encrypted)</h3></div>
        <div class="card-body"><div class="grid-3">
          ${providers.map(([code, name]) => {
            const existing = configs.find((c) => c.provider === code);
            return `
              <div style="padding:14px;border:1px solid var(--border);border-radius:12px;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <strong style="font-size:13.5px;">${esc(name)}</strong>
                  ${badge(existing && existing.is_active ? 'Configured' : 'Unconfigured', existing && existing.is_active ? 'success' : 'muted')}
                </div>
                <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.settings.configProvider('${code}','${esc(name)}')">Configure</button>
              </div>
            `;
          }).join('')}
        </div></div>
      </div>

      <div class="card">
        <div class="card-header"><h3>API Keys (${keys.length})</h3><button class="btn btn-primary btn-sm" id="new-apikey-btn">+ Generate API Key</button></div>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>Name</th><th>Prefix</th><th>Owner</th><th>Status</th><th>Last Used</th><th style="text-align:right;">Actions</th></tr></thead>
          <tbody>
            ${keys.map((k) => `<tr><td><strong>${esc(k.name)}</strong></td><td class="font-mono">${esc(k.prefix)}...</td><td>${esc(k.owner_name)}</td><td>${badge(k.is_active ? 'active' : 'revoked', k.is_active ? 'success' : 'danger')}</td><td>${formatDateTime(k.last_used_at)}</td><td style="text-align:right;">${k.is_active ? `<button class="btn btn-danger btn-sm" onclick="Meridian.modules.settings.revokeKey('${k.id}')">Revoke</button>` : '—'}</td></tr>`).join('') || '<tr><td colspan="6" style="text-align:center;color:var(--text-muted);">No API keys generated yet.</td></tr>'}
          </tbody>
        </table></div>
      </div>
    `;

    document.getElementById('new-apikey-btn').onclick = () => {
      Meridian.ui.openModal({
        title: 'Generate Enterprise API Key',
        body: `<form id="ak-form"><div class="form-group"><label class="form-label">Key Name *</label><input class="form-input" name="name" required placeholder="ERP Sync Worker" /></div></form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-ak">Generate</button>`,
      });
      document.getElementById('save-ak').onclick = async () => {
        const f = document.getElementById('ak-form');
        if (!f.reportValidity()) return;
        const res = await Meridian.api.post('/api/settings/api-keys/', Meridian.ui.serializeForm(f));
        Meridian.ui.openModal({
          title: 'Copy Your New API Key (Shown Once)',
          body: `<p style="font-size:13px;color:var(--text-secondary);">Store this key securely. It is hashed with SHA-256 and cannot be viewed again.</p><div class="font-mono" style="padding:12px;background:var(--bg-surface-2);border:1px solid var(--accent);border-radius:10px;word-break:break-all;">${esc(res.raw_key)}</div>`,
          footer: `<button class="btn btn-primary" onclick="Meridian.ui.closeModal();Meridian.modules.settings.reload()">Done</button>`,
        });
      };
    };
  }

  function configProvider(provider, label) {
    Meridian.ui.openModal({
      title: `Configure ${label}`,
      body: `<form id="prov-form">
        <div class="form-group"><label class="form-label">Provider / Identifier (non-secret JSON or value)</label><input class="form-input" name="cfg_val" placeholder="e.g. openai / phone_number_id / key_id" /></div>
        <div class="form-group"><label class="form-label">Model / Secondary Setting (optional)</label><input class="form-input" name="cfg_val2" placeholder="e.g. gpt-4o-mini or from_number" /></div>
        <div class="form-group"><label class="form-label">Secret Key / Token (stored Fernet-encrypted)</label><input class="form-input" type="password" name="secret_val" placeholder="Enter API key or secret" /></div>
        <label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" name="is_active" checked /> Enable Integration</label>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-prov">Save Encrypted</button>`,
    });
    document.getElementById('save-prov').onclick = async () => {
      const d = Meridian.ui.serializeForm(document.getElementById('prov-form'));
      const config_json = {};
      const secrets = {};
      if (provider === 'ai_provider') {
        config_json.provider = d.cfg_val || 'openai';
        config_json.model = d.cfg_val2 || '';
        if (d.secret_val) secrets.api_key = d.secret_val;
      } else if (provider === 'whatsapp') {
        config_json.phone_number_id = d.cfg_val;
        if (d.secret_val) secrets.access_token = d.secret_val;
      } else if (provider === 'twilio_sms') {
        config_json.account_sid = d.cfg_val;
        config_json.from_number = d.cfg_val2;
        if (d.secret_val) secrets.auth_token = d.secret_val;
      } else if (provider === 'stripe') {
        config_json.publishable_key = d.cfg_val;
        if (d.secret_val) secrets.secret_key = d.secret_val;
      } else if (provider === 'razorpay') {
        config_json.key_id = d.cfg_val;
        if (d.secret_val) secrets.key_secret = d.secret_val;
      } else {
        config_json.client_id = d.cfg_val;
        config_json.redirect_uri = d.cfg_val2;
        if (d.secret_val) secrets.client_secret = d.secret_val;
      }
      await Meridian.api.post('/api/integrations/upsert/', {
        provider, display_name: label, is_active: d.is_active, config_json, secrets,
      });
      Meridian.ui.closeModal();
      Meridian.ui.toast('Encrypted integration configuration saved.', 'success');
      render(lastContainer);
    };
  }

  async function renderAuditTab(body) {
    const logsResp = await Meridian.api.get('/api/settings/audit-logs/', { page_size: 40 });
    const logs = logsResp.results || [];
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `
      <div class="card" style="margin-bottom:18px;"><div class="card-body" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div><strong>Company Data Backup Snapshot</strong><div style="font-size:12.5px;color:var(--text-secondary);">Export a portable JSON backup of your company CRM records.</div></div>
        <button class="btn btn-primary btn-sm" id="dl-backup"><i data-lucide="download"></i>Download JSON Backup</button>
      </div></div>
      <div class="card">
        <div class="card-header"><h3>Security &amp; Data Audit Trail</h3></div>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Resource</th><th>Name</th><th>IP Address</th></tr></thead>
          <tbody>
            ${logs.map((l) => `<tr><td>${formatDateTime(l.created_at)}</td><td>${esc(l.user_name)}</td><td>${badge(l.action, 'primary')}</td><td>${esc(l.resource_type)}</td><td>${esc(l.resource_name)}</td><td class="font-mono">${esc(l.ip_address || '—')}</td></tr>`).join('')}
          </tbody>
        </table></div>
      </div>
    `;
    document.getElementById('dl-backup').onclick = () => Meridian.api.download('/api/settings/backup/', 'meridian_company_backup.json');
  }

  async function revokeSession(id) {
    await Meridian.api.del(`/api/auth/sessions/?session_id=${id}`);
    Meridian.ui.toast('Session revoked.', 'success');
    render(lastContainer);
  }
  async function revokeKey(id) {
    await Meridian.api.post(`/api/settings/api-keys/${id}/revoke/`, {});
    Meridian.ui.toast('API key revoked.', 'success');
    render(lastContainer);
  }
  function reload() { if (lastContainer) render(lastContainer); }

  return { render, configProvider, revokeSession, revokeKey, reload };
})();
