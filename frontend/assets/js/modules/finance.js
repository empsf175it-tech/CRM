/* Meridian CRM — Invoices, PDF Billing, Payments & Tax Rates */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.finance = (function () {
  let tab = 'invoices';
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [invResp, summary, payResp, taxResp] = await Promise.all([
        Meridian.api.get('/api/invoices/'),
        Meridian.api.get('/api/invoices/summary/'),
        Meridian.api.get('/api/payments/'),
        Meridian.api.get('/api/invoices/tax-rates/'),
      ]);
      const invoices = invResp.results || [];
      const payments = payResp.results || [];
      const taxes = taxResp.results || [];
      const { esc, money, badge, formatDate } = Meridian.ui;
      const canCreate = Meridian.can('invoices', 'create');

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Invoices &amp; Payment Operations</h1>
            <div class="page-subtitle">Decimal-precision billing, ReportLab PDF invoices, payment reconciliation, and Stripe/Razorpay architecture.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="fin-new-tax"><i data-lucide="percent"></i>Add Tax Rate</button>
            ${canCreate ? `<button class="btn btn-primary btn-sm" id="fin-new-inv"><i data-lucide="plus"></i>Create Invoice</button>` : ''}
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Invoiced</div><div class="kpi-value">${money(summary.total_invoiced)}</div><div class="kpi-sub">${summary.total_invoices} invoices</div></div>
          <div class="kpi-card"><div class="kpi-label">Total Collected</div><div class="kpi-value" style="color:var(--success);">${money(summary.total_collected)}</div></div>
          <div class="kpi-card"><div class="kpi-label">Pending Balance</div><div class="kpi-value" style="color:var(--warning);">${money(summary.pending_balance)}</div></div>
          <div class="kpi-card"><div class="kpi-label">Overdue</div><div class="kpi-value" style="color:var(--danger);">${money(summary.overdue_total)}</div><div class="kpi-sub">${summary.overdue_count} overdue invoices</div></div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'invoices' ? 'active' : ''}" data-ft="invoices">Invoices (${invoices.length})</button>
          <button class="tab-btn ${tab === 'payments' ? 'active' : ''}" data-ft="payments">Payment Ledger (${payments.length})</button>
          <button class="tab-btn ${tab === 'taxes' ? 'active' : ''}" data-ft="taxes">Tax Rates (${taxes.length})</button>
        </div>

        <div id="fin-body"></div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-ft]').forEach((b) => { b.onclick = () => { tab = b.dataset.ft; render(container); }; });
      document.getElementById('fin-new-inv')?.addEventListener('click', () => openInvoiceModal(taxes));
      document.getElementById('fin-new-tax')?.addEventListener('click', openTaxModal);

      const body = document.getElementById('fin-body');
      if (tab === 'invoices') {
        body.innerHTML = `<div class="card"><div class="table-wrap">
          ${invoices.length ? `<table class="data-table">
            <thead><tr><th>Invoice #</th><th>Customer</th><th>Status</th><th>Issue / Due</th><th>Total</th><th>Paid</th><th>Balance</th><th style="text-align:right;">Actions</th></tr></thead>
            <tbody>
              ${invoices.map((i) => `
                <tr>
                  <td class="font-mono" style="font-weight:700;">${esc(i.invoice_number)}</td>
                  <td><strong>${esc(i.customer_name)}</strong></td>
                  <td>${badge(i.status)}</td>
                  <td>${formatDate(i.issue_date)}<div style="font-size:11.5px;color:var(--text-muted);">Due ${formatDate(i.due_date)}</div></td>
                  <td class="tabular-nums"><strong>${money(i.total_amount, i.currency)}</strong></td>
                  <td class="tabular-nums" style="color:var(--success);">${money(i.amount_paid, i.currency)}</td>
                  <td class="tabular-nums">${money(i.balance_due, i.currency)}</td>
                  <td style="text-align:right;white-space:nowrap;">
                    <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.finance.downloadPdf('${i.id}','${esc(i.invoice_number)}')">PDF</button>
                    ${Number(i.balance_due) > 0 && i.status !== 'cancelled' ? `<button class="btn btn-success btn-sm" onclick="Meridian.modules.finance.openPaymentModal('${i.id}','${esc(i.invoice_number)}',${i.balance_due})">Record Pay</button>` : ''}
                    ${Number(i.balance_due) > 0 ? `<button class="btn btn-ghost btn-sm" onclick="Meridian.modules.finance.checkGateway('${i.id}','stripe')">Stripe</button>` : ''}
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>` : Meridian.ui.emptyState('file-spreadsheet', 'No invoices yet', 'Create your first customer invoice with automatic PDF export.')}
        </div></div>`;
      } else if (tab === 'payments') {
        body.innerHTML = `<div class="card"><div class="table-wrap">
          ${payments.length ? `<table class="data-table">
            <thead><tr><th>Date</th><th>Invoice #</th><th>Customer</th><th>Method</th><th>Status</th><th>Reference</th><th>Amount</th></tr></thead>
            <tbody>
              ${payments.map((p) => `<tr><td>${formatDate(p.payment_date)}</td><td class="font-mono">${esc(p.invoice_number)}</td><td>${esc(p.customer_name)}</td><td>${badge(p.payment_method, 'muted')}</td><td>${badge(p.status)}</td><td class="font-mono">${esc(p.transaction_reference || '—')}</td><td class="tabular-nums" style="color:var(--success);font-weight:700;">${money(p.amount, p.currency)}</td></tr>`).join('')}
            </tbody>
          </table>` : Meridian.ui.emptyState('credit-card', 'No payments recorded', 'Record payments on invoices to track cash collection.')}
        </div></div>`;
      } else {
        body.innerHTML = `<div class="grid-3">${taxes.map((t) => `<div class="card"><div class="card-body"><div style="display:flex;justify-content:space-between;"><strong>${esc(t.name)}</strong>${t.is_default ? badge('Default', 'primary') : ''}</div><div class="font-display" style="font-size:26px;font-weight:700;margin-top:6px;">${t.rate}%</div></div></div>`).join('')}</div>`;
      }
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Finance error', err.message);
    }
  }

  function downloadPdf(id, num) {
    Meridian.api.download(`/api/invoices/${id}/pdf/`, `${num}.pdf`);
  }

  async function checkGateway(id, gw) {
    try {
      const res = await Meridian.api.post(`/api/invoices/${id}/initiate-gateway/`, { gateway: gw });
      Meridian.ui.toast(res.detail, 'success');
    } catch (err) {
      Meridian.ui.toast(err.message, 'warning', 'Payment Gateway Configuration');
    }
  }

  async function openInvoiceModal(taxes = []) {
    const custResp = await Meridian.api.get('/api/customers/', { page_size: 100 });
    const customers = custResp.results || [];
    const { esc } = Meridian.ui;
    const today = new Date().toISOString().slice(0, 10);
    const due = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
    const defTax = (taxes.find((t) => t.is_default) || {}).rate || 0;

    Meridian.ui.openModal({
      title: 'Create New Invoice',
      large: true,
      body: `<form id="inv-form">
        <div class="form-grid-3">
          <div class="form-group"><label class="form-label">Customer *</label>
            <select class="form-select" name="customer" required>
              <option value="">Select Customer</option>
              ${customers.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Issue Date *</label><input class="form-input" type="date" name="issue_date" required value="${today}" /></div>
          <div class="form-group"><label class="form-label">Due Date *</label><input class="form-input" type="date" name="due_date" required value="${due}" /></div>
          <div class="form-group"><label class="form-label">Status</label><select class="form-select" name="status"><option value="sent">Sent</option><option value="draft">Draft</option></select></div>
          <div class="form-group"><label class="form-label">Tax Rate (%)</label><input class="form-input" type="number" step="0.01" name="tax_rate" value="${defTax}" /></div>
          <div class="form-group"><label class="form-label">Discount ($)</label><input class="form-input" type="number" step="0.01" name="discount_amount" value="0" /></div>
        </div>
        <h4 style="margin:10px 0 8px;">Line Items</h4>
        <div id="inv-items-list">
          <div class="inv-item-row form-grid-3" style="margin-bottom:8px;">
            <input class="form-input item-desc" placeholder="Item / Service Description *" required />
            <input class="form-input item-qty" type="number" step="0.01" value="1" placeholder="Qty" required />
            <input class="form-input item-price" type="number" step="0.01" value="1000" placeholder="Unit Price" required />
          </div>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" id="add-inv-item">+ Add Line Item</button>
        <div class="form-group" style="margin-top:12px;"><label class="form-label">Notes</label><textarea class="form-textarea" name="notes"></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-inv-btn">Create Invoice</button>`,
    });

    document.getElementById('add-inv-item').onclick = () => {
      const row = document.createElement('div');
      row.className = 'inv-item-row form-grid-3';
      row.style.marginBottom = '8px';
      row.innerHTML = `<input class="form-input item-desc" placeholder="Item description" required /><input class="form-input item-qty" type="number" step="0.01" value="1" required /><input class="form-input item-price" type="number" step="0.01" value="0" required />`;
      document.getElementById('inv-items-list').appendChild(row);
    };

    document.getElementById('save-inv-btn').onclick = async () => {
      const f = document.getElementById('inv-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      p.items = Array.from(document.querySelectorAll('.inv-item-row')).map((r) => ({
        description: r.querySelector('.item-desc').value.trim(),
        quantity: r.querySelector('.item-qty').value,
        unit_price: r.querySelector('.item-price').value,
      }));
      try {
        await Meridian.api.post('/api/invoices/', p);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Invoice generated with precision totals.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  function openPaymentModal(invoiceId, invNum, balanceDue) {
    Meridian.ui.openModal({
      title: `Record Payment — ${invNum}`,
      body: `<form id="pay-form" class="form-grid">
        <div class="form-group"><label class="form-label">Amount ($) *</label><input class="form-input" type="number" step="0.01" name="amount" required value="${balanceDue}" /></div>
        <div class="form-group"><label class="form-label">Payment Method</label><select class="form-select" name="payment_method"><option value="bank_transfer">Bank Transfer</option><option value="wire">Wire Transfer</option><option value="stripe">Stripe</option><option value="razorpay">Razorpay</option><option value="check">Check</option><option value="cash">Cash</option></select></div>
        <div class="form-group full"><label class="form-label">Transaction Reference</label><input class="form-input" name="transaction_reference" placeholder="WIRE-2026-0092" /></div>
        <div class="form-group full"><label class="form-label">Notes</label><textarea class="form-textarea" name="notes"></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-success" id="save-pay">Record Payment</button>`,
    });
    document.getElementById('save-pay').onclick = async () => {
      const f = document.getElementById('pay-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      p.invoice = invoiceId;
      await Meridian.api.post('/api/payments/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Payment recorded & invoice status updated.', 'success');
      if (lastContainer) render(lastContainer);
    };
  }

  function openTaxModal() {
    Meridian.ui.openModal({
      title: 'Add Tax Rate',
      body: `<form id="tax-form"><div class="form-group"><label class="form-label">Name *</label><input class="form-input" name="name" required placeholder="EU VAT" /></div><div class="form-group"><label class="form-label">Rate (%) *</label><input class="form-input" type="number" step="0.01" name="rate" required value="10" /></div></form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-tax">Save</button>`,
    });
    document.getElementById('save-tax').onclick = async () => {
      const f = document.getElementById('tax-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/invoices/tax-rates/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Tax rate added.', 'success');
      render(lastContainer);
    };
  }

  return { render, openInvoiceModal, openPaymentModal, downloadPdf, checkGateway };
})();
