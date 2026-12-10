/* Meridian CRM — Contact Management Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.contacts = (function () {
  let state = { page: 1, search: '' };
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const data = await Meridian.api.get('/api/contacts/', state);
      const { esc, badge, paginationHtml } = Meridian.ui;
      const canCreate = Meridian.can('contacts', 'create');
      const canEdit = Meridian.can('contacts', 'edit');
      const canDelete = Meridian.can('contacts', 'delete');

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Contacts Directory</h1>
            <div class="page-subtitle">Stakeholders, decision makers, and multi-contact company relationships.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="ct-export"><i data-lucide="download"></i>Export CSV</button>
            ${canCreate ? `<button class="btn btn-primary btn-sm" id="ct-new"><i data-lucide="plus"></i>Add Contact</button>` : ''}
          </div>
        </div>

        <div class="card">
          <div class="toolbar">
            <div class="toolbar-filters">
              <input class="form-input" id="ct-search" placeholder="Search contacts, email, company..." value="${esc(state.search)}" />
            </div>
          </div>
          <div class="table-wrap">
            ${data.results.length ? `
              <table class="data-table">
                <thead><tr><th>Name</th><th>Account</th><th>Job Title</th><th>Email &amp; Phone</th><th>Flags</th><th style="text-align:right;">Actions</th></tr></thead>
                <tbody>
                  ${data.results.map((ct) => `
                    <tr>
                      <td><strong>${esc(ct.full_name)}</strong></td>
                      <td>${esc(ct.customer_name || '—')}</td>
                      <td>${esc(ct.job_title || '—')}</td>
                      <td><div>${esc(ct.email || '—')}</div><small style="color:var(--text-muted);">${esc(ct.phone || ct.mobile || '')}</small></td>
                      <td>${ct.is_primary ? badge('Primary', 'primary') : ''} ${ct.is_decision_maker ? badge('Decision Maker', 'success') : ''}</td>
                      <td style="text-align:right;">
                        ${canEdit ? `<button class="btn btn-ghost btn-sm" onclick="Meridian.modules.contacts.openForm('${ct.id}')">Edit</button>` : ''}
                        ${canDelete ? `<button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.contacts.del('${ct.id}','${esc(ct.full_name)}')">Del</button>` : ''}
                      </td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            ` : Meridian.ui.emptyState('contact', 'No contacts found', 'Add contacts to track every stakeholder at your accounts.')}
          </div>
          ${paginationHtml(data, 'Meridian.modules.contacts.goPage')}
        </div>
      `;
      Meridian.ui.icons();
      let t;
      document.getElementById('ct-search')?.addEventListener('input', (e) => {
        clearTimeout(t);
        t = setTimeout(() => { state.search = e.target.value.trim(); state.page = 1; render(container); }, 280);
      });
      document.getElementById('ct-new')?.addEventListener('click', () => openForm());
      document.getElementById('ct-export')?.addEventListener('click', () => Meridian.api.download('/api/contacts/export/', 'meridian_contacts.csv'));
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load contacts', err.message);
    }
  }

  function goPage(p) { state.page = p; if (lastContainer) render(lastContainer); }

  async function openForm(id = null) {
    const [ct, custResp] = await Promise.all([
      id ? Meridian.api.get(`/api/contacts/${id}/`) : Promise.resolve({}),
      Meridian.api.get('/api/customers/', { page_size: 100 }),
    ]);
    const customers = custResp.results || [];
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: id ? `Edit Contact: ${ct.full_name}` : 'New Contact',
      body: `
        <form id="ct-form" class="form-grid">
          <div class="form-group"><label class="form-label">First Name *</label><input class="form-input" name="first_name" required value="${esc(ct.first_name || '')}" /></div>
          <div class="form-group"><label class="form-label">Last Name</label><input class="form-input" name="last_name" value="${esc(ct.last_name || '')}" /></div>
          <div class="form-group full"><label class="form-label">Customer Account</label>
            <select class="form-select" name="customer">
              <option value="">Independent Contact</option>
              ${customers.map((c) => `<option value="${c.id}" ${ct.customer === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Email</label><input class="form-input" type="email" name="email" value="${esc(ct.email || '')}" /></div>
          <div class="form-group"><label class="form-label">Phone</label><input class="form-input" name="phone" value="${esc(ct.phone || '')}" /></div>
          <div class="form-group"><label class="form-label">Job Title</label><input class="form-input" name="job_title" value="${esc(ct.job_title || '')}" /></div>
          <div class="form-group"><label class="form-label">Mobile</label><input class="form-input" name="mobile" value="${esc(ct.mobile || '')}" /></div>
          <div class="form-group"><label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" name="is_primary" ${ct.is_primary ? 'checked' : ''} /> Primary Contact</label></div>
          <div class="form-group"><label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" name="is_decision_maker" ${ct.is_decision_maker ? 'checked' : ''} /> Decision Maker</label></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="ct-save">Save Contact</button>`,
    });
    document.getElementById('ct-save').onclick = async () => {
      const form = document.getElementById('ct-form');
      if (!form.reportValidity()) return;
      const payload = Meridian.ui.serializeForm(form);
      if (!payload.customer) delete payload.customer;
      try {
        if (id) await Meridian.api.patch(`/api/contacts/${id}/`, payload);
        else await Meridian.api.post('/api/contacts/', payload);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Contact saved.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  async function del(id, name) {
    if (!(await Meridian.ui.confirmDialog({ title: 'Delete Contact', message: `Remove contact "${name}"?` }))) return;
    await Meridian.api.del(`/api/contacts/${id}/`);
    Meridian.ui.toast('Contact removed.', 'success');
    if (lastContainer) render(lastContainer);
  }

  return { render, goPage, openForm, del };
})();
