/* Meridian CRM — Employee, Team, Attendance & Productivity Analytics */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.employees = (function () {
  let tab = 'performance';
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [perf, attResp, deptsResp, teamsResp] = await Promise.all([
        Meridian.api.get('/api/employees/performance/'),
        Meridian.api.get('/api/employees/attendance/'),
        Meridian.api.get('/api/companies/departments/'),
        Meridian.api.get('/api/companies/teams/'),
      ]);
      const attendance = attResp.results || [];
      const depts = deptsResp.results || [];
      const teams = teamsResp.results || [];
      const { esc, money, badge, formatDate, formatDateTime } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Employees, Teams &amp; Performance</h1>
            <div class="page-subtitle">Real-time rep productivity, target attainment, attendance logs, and department hierarchy.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-success btn-sm" id="emp-checkin"><i data-lucide="log-in"></i>Check In</button>
            <button class="btn btn-secondary btn-sm" id="emp-checkout"><i data-lucide="log-out"></i>Check Out</button>
            <button class="btn btn-primary btn-sm" id="emp-add-dept"><i data-lucide="plus"></i>Add Department</button>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'performance' ? 'active' : ''}" data-et="performance">Productivity &amp; Sales (${perf.length})</button>
          <button class="tab-btn ${tab === 'attendance' ? 'active' : ''}" data-et="attendance">Attendance Overview (${attendance.length})</button>
          <button class="tab-btn ${tab === 'org' ? 'active' : ''}" data-et="org">Departments &amp; Teams (${depts.length + teams.length})</button>
        </div>

        <div id="emp-body"></div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-et]').forEach((b) => { b.onclick = () => { tab = b.dataset.et; render(container); }; });
      document.getElementById('emp-checkin').onclick = async () => {
        await Meridian.api.post('/api/employees/attendance/check-in/', { status: 'present' });
        Meridian.ui.toast('Checked in for today.', 'success');
        render(container);
      };
      document.getElementById('emp-checkout').onclick = async () => {
        try {
          await Meridian.api.post('/api/employees/attendance/check-out/', {});
          Meridian.ui.toast('Checked out & hours calculated.', 'success');
          render(container);
        } catch (e) { Meridian.ui.toast(e.message, 'warning'); }
      };
      document.getElementById('emp-add-dept').onclick = openDeptModal;

      const body = document.getElementById('emp-body');
      if (tab === 'performance') {
        body.innerHTML = `<div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Employee</th><th>Role / Dept</th><th>Deals Won</th><th>Revenue</th><th>Target Attainment</th><th>Leads Conv.</th><th>Tasks Done</th><th>Tickets</th></tr></thead>
          <tbody>
            ${perf.map((r) => `
              <tr>
                <td><strong>${esc(r.full_name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">${esc(r.job_title || r.email)}</div></td>
                <td>${badge(r.role_slug, 'primary')} <small style="color:var(--text-muted);">${esc(r.department)}</small></td>
                <td>${r.deals_won} <small style="color:var(--text-muted);">(${r.open_deals} open)</small></td>
                <td class="tabular-nums" style="color:var(--success);font-weight:700;">${money(r.revenue)}</td>
                <td>
                  ${r.monthly_target > 0 ? `<div style="display:flex;align-items:center;gap:6px;"><div class="progress-bar" style="width:65px;"><div class="progress-fill" style="width:${Math.min(100, r.target_attainment_pct)}%;"></div></div><span class="font-mono" style="font-size:12px;">${r.target_attainment_pct}%</span></div>` : '<span style="color:var(--text-muted);">—</span>'}
                </td>
                <td>${r.leads_converted}/${r.leads_assigned}</td>
                <td>${r.tasks_completed}</td>
                <td>${r.tickets_resolved}</td>
              </tr>
            `).join('')}
          </tbody>
        </table></div></div>`;
      } else if (tab === 'attendance') {
        body.innerHTML = `<div class="card"><div class="table-wrap"><table class="data-table">
          <thead><tr><th>Employee</th><th>Date</th><th>Status</th><th>Check In</th><th>Check Out</th><th>Hours</th></tr></thead>
          <tbody>
            ${attendance.map((a) => `<tr><td><strong>${esc(a.employee_name)}</strong></td><td>${formatDate(a.date)}</td><td>${badge(a.status)}</td><td>${formatDateTime(a.check_in)}</td><td>${formatDateTime(a.check_out)}</td><td class="font-mono">${a.work_hours}h</td></tr>`).join('')}
          </tbody>
        </table></div></div>`;
      } else {
        body.innerHTML = `
          <div class="grid-2">
            <div class="card"><div class="card-header"><h3>Departments (${depts.length})</h3></div><div class="card-body">
              ${depts.map((d) => `<div style="padding:10px 0;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;"><div><strong>${esc(d.name)}</strong> <span class="font-mono" style="font-size:11.5px;color:var(--text-muted);">${esc(d.code)}</span></div><span style="color:var(--text-muted);font-size:12.5px;">${esc(d.branch_name || 'Global')}</span></div>`).join('')}
            </div></div>
            <div class="card"><div class="card-header"><h3>Teams (${teams.length})</h3></div><div class="card-body">
              ${teams.map((t) => `<div style="padding:10px 0;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;"><div><strong>${esc(t.name)}</strong><div style="font-size:12px;color:var(--text-muted);">Lead: ${esc(t.lead_name || 'TBD')}</div></div><span class="badge badge-primary">${t.member_count} members</span></div>`).join('')}
            </div></div>
          </div>
        `;
      }
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load employees', err.message);
    }
  }

  function openDeptModal() {
    Meridian.ui.openModal({
      title: 'Create Department',
      body: `<form id="dept-form"><div class="form-group"><label class="form-label">Department Name *</label><input class="form-input" name="name" required /></div><div class="form-group"><label class="form-label">Code</label><input class="form-input" name="code" placeholder="ENG" /></div></form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-dept">Create</button>`,
    });
    document.getElementById('save-dept').onclick = async () => {
      const f = document.getElementById('dept-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/companies/departments/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Department created.', 'success');
      render(lastContainer);
    };
  }

  return { render };
})();
