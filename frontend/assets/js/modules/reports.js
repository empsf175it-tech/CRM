/* Meridian CRM — Reports Builder & Multi-Format Analytics Exports */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.reports = (function () {
  let reportType = 'sales';
  let startDate = '';
  let endDate = '';
  let lastContainer = null;

  const REPORT_TYPES = [
    ['sales', 'Sales Report'],
    ['leads', 'Lead Conversion Report'],
    ['customers', 'Customer Health & LTV Report'],
    ['revenue', 'Revenue Report'],
    ['employees', 'Employee Performance Report'],
    ['deals', 'Deal Pipeline Report'],
    ['marketing', 'Marketing ROI Report'],
    ['activities', 'Activity Log Report'],
    ['support', 'Customer Support & SLA Report'],
    ['invoices', 'Invoice Billing Report'],
    ['payments', 'Payments Collection Report'],
  ];

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [report, savedResp] = await Promise.all([
        Meridian.api.get('/api/reports/generate/', { type: reportType, start_date: startDate, end_date: endDate }),
        Meridian.api.get('/api/reports/saved/'),
      ]);
      const saved = savedResp.results || [];
      const { esc } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Reports &amp; Advanced Analytics</h1>
            <div class="page-subtitle">Real-time SQL reports across all 11 business domains with PDF, Excel, and CSV export.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="rep-save-btn"><i data-lucide="bookmark"></i>Save Report</button>
            <button class="btn btn-secondary btn-sm" id="rep-exp-csv"><i data-lucide="download"></i>CSV</button>
            <button class="btn btn-secondary btn-sm" id="rep-exp-xlsx"><i data-lucide="file-spreadsheet"></i>Excel</button>
            <button class="btn btn-primary btn-sm" id="rep-exp-pdf"><i data-lucide="file-text"></i>PDF</button>
          </div>
        </div>

        <div class="card" style="margin-bottom:18px;">
          <div class="toolbar">
            <div class="toolbar-filters">
              <select class="form-select" id="rep-type" style="min-width:230px;">
                ${REPORT_TYPES.map(([k, l]) => `<option value="${k}" ${reportType === k ? 'selected' : ''}>${l}</option>`).join('')}
              </select>
              <input class="form-input" type="date" id="rep-start" value="${esc(startDate)}" title="Start Date" />
              <input class="form-input" type="date" id="rep-end" value="${esc(endDate)}" title="End Date" />
              <button class="btn btn-primary btn-sm" id="rep-run">Run Query</button>
            </div>
          </div>
        </div>

        <div class="kpi-grid">
          ${Object.entries(report.summary || {}).slice(0, 4).map(([k, v]) => `
            <div class="kpi-card">
              <div class="kpi-label">${esc(k.replace(/_/g, ' '))}</div>
              <div class="kpi-value">${typeof v === 'number' ? v.toLocaleString() : esc(v)}</div>
            </div>
          `).join('')}
        </div>

        <div class="grid-12">
          <div class="card">
            <div class="card-header"><h3>Report Visualization</h3></div>
            <div class="card-body"><div class="chart-box"><canvas id="rep-chart"></canvas></div></div>
          </div>
          <div class="card">
            <div class="card-header"><h3>Saved Reports (${saved.length})</h3></div>
            <div class="card-body" style="padding:12px 16px;">
              ${saved.map((s) => `
                <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);">
                  <div><strong style="font-size:13px;">${esc(s.name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">${esc(s.report_type)} &bull; ${esc(s.schedule_frequency)}</div></div>
                  <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.reports.loadSaved('${s.report_type}')">Run</button>
                </div>
              `).join('') || '<p style="color:var(--text-muted);font-size:13px;">No saved reports yet.</p>'}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3>Detailed Records (${report.rows.length})</h3></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr>${report.columns.map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead>
              <tbody>
                ${report.rows.map((r) => `<tr>${r.map((cell) => `<td>${esc(cell)}</td>`).join('')}</tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;

      Meridian.ui.icons();
      const ch = report.chart || [];
      if (ch.length) {
        const labels = ch.map((x) => x.status || x.source || x.category || x.payment_method || x.activity_type || x.name || 'Item');
        const vals = ch.map((x) => (x.total !== undefined ? x.total : x.count));
        Meridian.charts.render('rep-chart', {
          type: 'bar',
          data: { labels, datasets: [{ label: reportType.toUpperCase(), data: vals, backgroundColor: '#6366f1', borderRadius: 6 }] },
        });
      }

      const exportUrl = (fmt) => `/api/reports/generate/?type=${encodeURIComponent(reportType)}&start_date=${encodeURIComponent(startDate)}&end_date=${encodeURIComponent(endDate)}&export=${fmt}`;
      document.getElementById('rep-run').onclick = () => {
        reportType = document.getElementById('rep-type').value;
        startDate = document.getElementById('rep-start').value;
        endDate = document.getElementById('rep-end').value;
        render(container);
      };
      document.getElementById('rep-exp-csv').onclick = () => Meridian.api.download(exportUrl('csv'), `${reportType}_report.csv`);
      document.getElementById('rep-exp-xlsx').onclick = () => Meridian.api.download(exportUrl('xlsx'), `${reportType}_report.xlsx`);
      document.getElementById('rep-exp-pdf').onclick = () => Meridian.api.download(exportUrl('pdf'), `${reportType}_report.pdf`);
      document.getElementById('rep-save-btn').onclick = openSaveModal;
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Report generation error', err.message);
    }
  }

  function loadSaved(type) { reportType = type; if (lastContainer) render(lastContainer); }

  function openSaveModal() {
    Meridian.ui.openModal({
      title: 'Save Custom Report',
      body: `<form id="save-rep-form">
        <div class="form-group"><label class="form-label">Report Name *</label><input class="form-input" name="name" required value="${reportType.toUpperCase()} Custom Report" /></div>
        <div class="form-group"><label class="form-label">Schedule Frequency</label><select class="form-select" name="schedule_frequency"><option value="none">Manual Only</option><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></div>
        <div class="form-group"><label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" name="is_shared" checked /> Share with company roles</label></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="confirm-save-rep">Save</button>`,
    });
    document.getElementById('confirm-save-rep').onclick = async () => {
      const f = document.getElementById('save-rep-form');
      if (!f.reportValidity()) return;
      const p = Meridian.ui.serializeForm(f);
      p.report_type = reportType;
      p.config = { start_date: startDate, end_date: endDate };
      await Meridian.api.post('/api/reports/saved/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Report saved.', 'success');
      render(lastContainer);
    };
  }

  return { render, loadSaved };
})();
