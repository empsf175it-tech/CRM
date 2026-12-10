/* Meridian CRM — Intelligent Customizable Executive Dashboard */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.dashboard = (function () {
  let currentPeriod = 'month';
  let customStart = '';
  let customEnd = '';
  let visibleWidgets = ['kpis', 'revenue_chart', 'pipeline_chart', 'weekly_chart', 'win_loss_chart', 'lead_sources', 'leaderboard', 'tasks_meetings', 'recent_records'];

  async function render(container) {
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const params = { period: currentPeriod };
      if (currentPeriod === 'custom') {
        if (customStart) params.start_date = customStart;
        if (customEnd) params.end_date = customEnd;
      }
      const data = await Meridian.api.get('/api/dashboard/', params);
      if (Array.isArray(data.dashboard_layout) && data.dashboard_layout.length) {
        visibleWidgets = data.dashboard_layout;
      }
      const k = data.kpis;
      const w = data.widgets;
      const c = data.charts;
      const { esc, money, formatDateTime, badge } = Meridian.ui;
      const show = (id) => visibleWidgets.includes(id);

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Executive Command Center</h1>
            <div class="page-subtitle">Live telemetry calculated from verified database records &bull; Weighted Forecast: <strong style="color:var(--accent);">${money(k.weighted_forecast)}</strong></div>
          </div>
          <div class="header-actions">
            <select class="form-select" id="dash-period" style="width:auto;min-width:145px;">
              <option value="today" ${currentPeriod === 'today' ? 'selected' : ''}>Today</option>
              <option value="week" ${currentPeriod === 'week' ? 'selected' : ''}>This Week</option>
              <option value="month" ${currentPeriod === 'month' ? 'selected' : ''}>This Month</option>
              <option value="quarter" ${currentPeriod === 'quarter' ? 'selected' : ''}>This Quarter</option>
              <option value="year" ${currentPeriod === 'year' ? 'selected' : ''}>This Year</option>
              <option value="custom" ${currentPeriod === 'custom' ? 'selected' : ''}>Custom Range</option>
            </select>
            ${currentPeriod === 'custom' ? `
              <input type="date" class="form-input" id="dash-start" value="${esc(customStart)}" style="width:auto;" />
              <input type="date" class="form-input" id="dash-end" value="${esc(customEnd)}" style="width:auto;" />
              <button class="btn btn-primary btn-sm" id="dash-apply-range">Apply</button>
            ` : ''}
            <button class="btn btn-secondary btn-sm" id="dash-customize-btn"><i data-lucide="layout-grid"></i>Customize Widgets</button>
          </div>
        </div>

        ${show('kpis') ? `
        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-top"><span class="kpi-label">Total Revenue</span><div class="kpi-icon"><i data-lucide="dollar-sign"></i></div></div>
            <div class="kpi-value" data-count-to="${k.total_revenue}" data-count-format="money">$0</div>
            <div class="kpi-sub">Monthly sales: <strong>${money(k.monthly_sales)}</strong></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-top"><span class="kpi-label">Active Deals</span><div class="kpi-icon" style="background:var(--info-soft);color:var(--info);"><i data-lucide="briefcase"></i></div></div>
            <div class="kpi-value" data-count-to="${k.active_deals}">0</div>
            <div class="kpi-sub">Forecast: <strong>${money(k.weighted_forecast)}</strong></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-top"><span class="kpi-label">Total Customers</span><div class="kpi-icon" style="background:var(--success-soft);color:var(--success);"><i data-lucide="building-2"></i></div></div>
            <div class="kpi-value" data-count-to="${k.total_customers}">0</div>
            <div class="kpi-sub">Total Leads: <strong>${k.total_leads}</strong></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-top"><span class="kpi-label">Conversion Rate</span><div class="kpi-icon" style="background:var(--warning-soft);color:var(--warning);"><i data-lucide="trending-up"></i></div></div>
            <div class="kpi-value" data-count-to="${k.conversion_rate}" data-count-format="pct">0%</div>
            <div class="kpi-sub">Pending Tasks: <strong>${k.pending_tasks}</strong> &bull; Open Tickets: <strong>${k.open_tickets}</strong></div>
          </div>
        </div>` : ''}

        <div class="grid-12">
          ${show('revenue_chart') ? `
          <div class="card">
            <div class="card-header"><h3>Monthly Revenue &amp; Sales Velocity</h3><span class="badge badge-primary">Live DB</span></div>
            <div class="card-body"><div class="chart-box"><canvas id="chart-monthly-rev"></canvas></div></div>
          </div>` : ''}
          ${show('pipeline_chart') ? `
          <div class="card">
            <div class="card-header"><h3>Sales Pipeline Overview</h3><a href="#deals" class="btn btn-ghost btn-sm">Open Kanban</a></div>
            <div class="card-body"><div class="chart-box"><canvas id="chart-pipeline"></canvas></div></div>
          </div>` : ''}
        </div>

        <div class="grid-3">
          ${show('weekly_chart') ? `
          <div class="card">
            <div class="card-header"><h3>Weekly Sales Performance</h3></div>
            <div class="card-body"><div class="chart-box"><canvas id="chart-weekly"></canvas></div></div>
          </div>` : ''}
          ${show('win_loss_chart') ? `
          <div class="card">
            <div class="card-header"><h3>Deal Win / Loss Analysis</h3></div>
            <div class="card-body"><div class="chart-box"><canvas id="chart-winloss"></canvas></div></div>
          </div>` : ''}
          ${show('lead_sources') ? `
          <div class="card">
            <div class="card-header"><h3>Lead Conversion by Source</h3></div>
            <div class="card-body"><div class="chart-box"><canvas id="chart-sources"></canvas></div></div>
          </div>` : ''}
        </div>

        ${show('tasks_meetings') ? `
        <div class="grid-3">
          <div class="card">
            <div class="card-header"><h3>Today's Priority Tasks</h3><a href="#tasks" class="btn btn-ghost btn-sm">All Tasks</a></div>
            <div class="card-body" style="padding:12px 16px;">
              ${w.todays_tasks.length ? w.todays_tasks.map((t) => `
                <div style="display:flex;justify-content:space-between;align-items:center;padding:9px 0;border-bottom:1px solid var(--border);gap:10px;">
                  <div>
                    <div style="font-weight:600;font-size:13px;">${esc(t.title)}</div>
                    <div style="font-size:11.5px;color:var(--text-muted);">${esc(t.assigned_to_name || 'Unassigned')} &bull; ${formatDateTime(t.due_date)}</div>
                  </div>
                  ${badge(t.priority)}
                </div>
              `).join('') : Meridian.ui.emptyState('check-circle', 'All caught up', 'No tasks due today.')}
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3>Upcoming Meetings</h3><a href="#calendar" class="btn btn-ghost btn-sm">Calendar</a></div>
            <div class="card-body" style="padding:12px 16px;">
              ${w.upcoming_meetings.length ? w.upcoming_meetings.map((m) => `
                <div style="padding:9px 0;border-bottom:1px solid var(--border);">
                  <div style="font-weight:600;font-size:13px;">${esc(m.title)}</div>
                  <div style="font-size:11.5px;color:var(--text-muted);">${formatDateTime(m.start_time)} &bull; ${esc(m.customer_name || m.location || 'Internal')}</div>
                </div>
              `).join('') : Meridian.ui.emptyState('calendar', 'Clear schedule', 'No upcoming meetings scheduled.')}
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3>Sales Leaderboard</h3><a href="#employees" class="btn btn-ghost btn-sm">Team</a></div>
            <div class="card-body" style="padding:12px 16px;">
              ${w.sales_leaderboard.length ? w.sales_leaderboard.map((r, i) => `
                <div style="display:flex;align-items:center;justify-content:space-between;padding:9px 0;border-bottom:1px solid var(--border);">
                  <div style="display:flex;align-items:center;gap:10px;">
                    <span class="badge badge-primary">#${i + 1}</span>
                    <div>
                      <div style="font-weight:600;font-size:13px;">${esc(r.name)}</div>
                      <div style="font-size:11.5px;color:var(--text-muted);">${r.deals_won} won deals</div>
                    </div>
                  </div>
                  <strong class="font-display tabular-nums" style="color:var(--success);">${money(r.revenue)}</strong>
                </div>
              `).join('') : Meridian.ui.emptyState('award', 'No closed deals yet', 'Won deals will rank reps here.')}
            </div>
          </div>
        </div>` : ''}

        ${show('recent_records') ? `
        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3>Recent Leads</h3><a href="#leads" class="btn btn-ghost btn-sm">Manage Leads</a></div>
            <div class="table-wrap">
              <table class="data-table">
                <thead><tr><th>Lead</th><th>Status</th><th>Score</th><th>Est. Value</th></tr></thead>
                <tbody>
                  ${w.recent_leads.map((l) => `
                    <tr style="cursor:pointer;" onclick="location.hash='#leads'">
                      <td><strong>${esc(l.full_name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">${esc(l.company_name || l.source)}</div></td>
                      <td>${badge(l.status)}</td>
                      <td><span class="font-mono" style="font-weight:700;">${l.score}</span>/100</td>
                      <td class="tabular-nums">${money(l.estimated_value)}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3>Recent Activities &amp; Customers</h3><a href="#customers" class="btn btn-ghost btn-sm">Customers</a></div>
            <div class="card-body" style="padding:12px 16px;">
              ${w.recent_activities.slice(0, 6).map((a) => `
                <div style="display:flex;gap:10px;padding:8px 0;border-bottom:1px solid var(--border);">
                  ${badge(a.activity_type)}
                  <div style="flex:1;">
                    <div style="font-weight:600;font-size:13px;">${esc(a.title)}</div>
                    <div style="font-size:11.5px;color:var(--text-muted);">${esc(a.user_name)} &bull; ${formatDateTime(a.created_at)}</div>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        </div>` : ''}
      `;

      Meridian.ui.icons();
      Meridian.ui.animateCounters(container);

      // Render Live Chart.js Visualizations
      const colors = Meridian.charts.getColors();
      if (show('revenue_chart')) {
        Meridian.charts.render('chart-monthly-rev', {
          type: 'line',
          data: {
            labels: c.monthly_revenue.length ? c.monthly_revenue.map((x) => x.label) : ['Current'],
            datasets: [{
              label: 'Won Revenue',
              data: c.monthly_revenue.length ? c.monthly_revenue.map((x) => x.revenue) : [k.monthly_sales],
              borderColor: colors.accent,
              backgroundColor: 'rgba(99, 102, 241, 0.18)',
              fill: true,
              tension: 0.35,
              borderWidth: 2.5,
            }],
          },
        });
      }
      if (show('pipeline_chart')) {
        Meridian.charts.render('chart-pipeline', {
          type: 'bar',
          data: {
            labels: c.pipeline_overview.map((x) => x.stage__name),
            datasets: [{
              label: 'Stage Value ($)',
              data: c.pipeline_overview.map((x) => x.value),
              backgroundColor: c.pipeline_overview.map((x) => x.stage__color || colors.accent),
              borderRadius: 6,
            }],
          },
          options: { indexAxis: 'y' },
        });
      }
      if (show('weekly_chart')) {
        Meridian.charts.render('chart-weekly', {
          type: 'bar',
          data: {
            labels: c.weekly_sales.map((x) => x.label),
            datasets: [
              { label: 'Won', data: c.weekly_sales.map((x) => x.won_value), backgroundColor: '#10b981', borderRadius: 5 },
              { label: 'Open Pipeline', data: c.weekly_sales.map((x) => x.pipeline_value), backgroundColor: '#6366f1', borderRadius: 5 },
            ],
          },
        });
      }
      if (show('win_loss_chart')) {
        Meridian.charts.render('chart-winloss', {
          type: 'doughnut',
          data: {
            labels: ['Won', 'Open', 'Lost'],
            datasets: [{
              data: [c.win_loss.won, c.win_loss.open, c.win_loss.lost],
              backgroundColor: ['#10b981', '#6366f1', '#ef4444'],
              borderWidth: 0,
            }],
          },
          options: { cutout: '64%' },
        });
      }
      if (show('lead_sources')) {
        Meridian.charts.render('chart-sources', {
          type: 'bar',
          data: {
            labels: c.lead_sources.map((x) => x.source.replace(/_/g, ' ')),
            datasets: [
              { label: 'Total Leads', data: c.lead_sources.map((x) => x.total), backgroundColor: '#06b6d4', borderRadius: 5 },
              { label: 'Converted', data: c.lead_sources.map((x) => x.converted), backgroundColor: '#10b981', borderRadius: 5 },
            ],
          },
        });
      }

      // Bind Controls
      document.getElementById('dash-period')?.addEventListener('change', (e) => {
        currentPeriod = e.target.value;
        render(container);
      });
      document.getElementById('dash-apply-range')?.addEventListener('click', () => {
        customStart = document.getElementById('dash-start').value;
        customEnd = document.getElementById('dash-end').value;
        render(container);
      });
      document.getElementById('dash-customize-btn')?.addEventListener('click', () => openCustomizeModal(container));
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load dashboard', err.message);
      Meridian.ui.icons();
    }
  }

  function openCustomizeModal(container) {
    const allWidgets = [
      { id: 'kpis', label: 'KPI Summary Cards' },
      { id: 'revenue_chart', label: 'Monthly Revenue Graph' },
      { id: 'pipeline_chart', label: 'Sales Pipeline Overview' },
      { id: 'weekly_chart', label: 'Weekly Sales Performance' },
      { id: 'win_loss_chart', label: 'Deal Win/Loss Analysis' },
      { id: 'lead_sources', label: 'Lead Conversion by Source' },
      { id: 'tasks_meetings', label: 'Today Tasks, Meetings & Leaderboard' },
      { id: 'recent_records', label: 'Recent Leads & Activity Stream' },
    ];
    Meridian.ui.openModal({
      title: 'Customize Dashboard Layout',
      body: `<div style="display:grid;gap:10px;">
        ${allWidgets.map((w) => `
          <label style="display:flex;align-items:center;gap:10px;padding:10px 12px;border:1px solid var(--border);border-radius:10px;cursor:pointer;">
            <input type="checkbox" class="dash-w-cb" value="${w.id}" ${visibleWidgets.includes(w.id) ? 'checked' : ''} />
            <span>${w.label}</span>
          </label>
        `).join('')}
      </div>`,
      footer: `
        <button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button>
        <button class="btn btn-primary" id="save-dash-layout">Save Layout</button>
      `,
    });
    document.getElementById('save-dash-layout').onclick = async () => {
      const selected = Array.from(document.querySelectorAll('.dash-w-cb:checked')).map((el) => el.value);
      visibleWidgets = selected.length ? selected : ['kpis'];
      await Meridian.api.put('/api/dashboard/layout/', { dashboard_layout: visibleWidgets });
      Meridian.ui.closeModal();
      Meridian.ui.toast('Dashboard layout saved.', 'success');
      render(container);
    };
  }

  return { render };
})();
