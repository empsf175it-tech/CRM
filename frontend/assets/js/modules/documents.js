/* Meridian CRM — Secure Document Vault & Versioning Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.documents = (function () {
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [docsResp, catsResp] = await Promise.all([
        Meridian.api.get('/api/documents/'),
        Meridian.api.get('/api/documents/categories/'),
      ]);
      const docs = docsResp.results || [];
      const cats = catsResp.results || [];
      const { esc, badge, formatDateTime } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Document Vault</h1>
            <div class="page-subtitle">Permission-enforced contracts, proposals, version histories, and customer files.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-primary btn-sm" id="doc-upload-btn"><i data-lucide="upload"></i>Upload Document</button>
          </div>
        </div>

        <div class="card"><div class="table-wrap">
          ${docs.length ? `<table class="data-table">
            <thead><tr><th>Title &amp; File</th><th>Category</th><th>Linked Account</th><th>Access</th><th>Version</th><th>Size</th><th>Updated</th><th style="text-align:right;">Actions</th></tr></thead>
            <tbody>
              ${docs.map((d) => `
                <tr>
                  <td><strong>${esc(d.title)}</strong><div class="font-mono" style="font-size:11.5px;color:var(--text-muted);">${esc(d.file_name)}</div></td>
                  <td>${badge(d.category_name || 'General', 'muted')}</td>
                  <td>${esc(d.customer_name || d.deal_title || 'Workspace')}</td>
                  <td>${badge(d.access_level, d.access_level === 'private' ? 'warning' : 'info')}</td>
                  <td><span class="badge badge-primary">v${d.version_number}</span></td>
                  <td class="font-mono">${(d.file_size / 1024).toFixed(1)} KB</td>
                  <td>${formatDateTime(d.updated_at)}</td>
                  <td style="text-align:right;white-space:nowrap;">
                    <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.documents.download('${d.id}','${esc(d.file_name)}')">Download</button>
                    <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.documents.uploadVersion('${d.id}','${esc(d.title)}')">+ Version</button>
                    <button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.documents.del('${d.id}','${esc(d.title)}')">Del</button>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>` : Meridian.ui.emptyState('folder-open', 'Document vault is empty', 'Upload customer agreements, invoices, or employee records securely.')}
        </div></div>
      `;
      Meridian.ui.icons();
      document.getElementById('doc-upload-btn').onclick = () => openUploadModal(cats);
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Document vault error', err.message);
    }
  }

  async function openUploadModal(cats) {
    const custResp = await Meridian.api.get('/api/customers/', { page_size: 100 });
    const customers = custResp.results || [];
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: 'Upload Secure Document',
      body: `<form id="doc-form">
        <div class="form-group"><label class="form-label">Document Title *</label><input class="form-input" name="title" required /></div>
        <div class="form-grid">
          <div class="form-group"><label class="form-label">Category</label><select class="form-select" name="category"><option value="">General</option>${cats.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div>
          <div class="form-group"><label class="form-label">Access Level</label><select class="form-select" name="access_level"><option value="company">Company-Wide</option><option value="private">Private (Owner &amp; Admins)</option><option value="restricted">Restricted</option></select></div>
        </div>
        <div class="form-group"><label class="form-label">Customer</label><select class="form-select" name="customer"><option value="">None</option>${customers.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">File (Max 20 MB) *</label><input class="form-input" type="file" name="file" id="doc-file-input" required /></div>
        <div class="form-group"><label class="form-label">Description</label><textarea class="form-textarea" name="description"></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="doc-save">Upload</button>`,
    });
    document.getElementById('doc-save').onclick = async () => {
      const f = document.getElementById('doc-form');
      if (!f.reportValidity()) return;
      const fd = new FormData(f);
      if (!fd.get('category')) fd.delete('category');
      if (!fd.get('customer')) fd.delete('customer');
      try {
        await Meridian.api.upload('/api/documents/', fd);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Document uploaded & versioned.', 'success');
        render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  function uploadVersion(id, title) {
    Meridian.ui.openModal({
      title: `Upload New Version — ${title}`,
      body: `<div class="form-group"><label class="form-label">Updated File *</label><input type="file" id="ver-file" class="form-input" /></div><div class="form-group"><label class="form-label">Change Notes</label><input class="form-input" id="ver-notes" placeholder="Updated pricing appendix" /></div>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="ver-save">Upload Version</button>`,
    });
    document.getElementById('ver-save').onclick = async () => {
      const file = document.getElementById('ver-file').files[0];
      if (!file) return Meridian.ui.toast('Choose a file.', 'warning');
      const fd = new FormData();
      fd.append('file', file);
      fd.append('change_notes', document.getElementById('ver-notes').value);
      try {
        await Meridian.api.upload(`/api/documents/${id}/upload-version/`, fd);
        Meridian.ui.closeModal();
        Meridian.ui.toast('New document version saved.', 'success');
        render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  function download(id, name) { Meridian.api.download(`/api/documents/${id}/download/`, name); }

  async function del(id, title) {
    if (!(await Meridian.ui.confirmDialog({ title: 'Delete Document', message: `Delete "${title}"?` }))) return;
    await Meridian.api.del(`/api/documents/${id}/`);
    Meridian.ui.toast('Document deleted.', 'success');
    render(lastContainer);
  }

  return { render, download, uploadVersion, del };
})();
