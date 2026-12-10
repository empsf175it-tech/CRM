/* Meridian CRM — Visual Drag-and-Drop Sales Pipeline & Deal Management */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.deals = (function () {
  let viewMode = 'kanban';
  let lastContainer = null;
  let draggedDealId = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [kanban, forecast] = await Promise.all([
        Meridian.api.get('/api/deals/kanban/'),
        Meridian.api.get('/api/deals/forecast/'),
      ]);
      const { esc, money, badge, formatDate } = Meridian.ui;
      const canCreate = Meridian.can('deals', 'create');
      const canEdit = Meridian.can('deals', 'edit');

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Sales Pipeline &amp; Deals</h1>
            <div class="page-subtitle">${esc(kanban.pipeline.name)} &bull; Drag deals across stages to update live probability &amp; forecasts.</div>
          </div>
          <div class="header-actions">
            <button class="btn ${viewMode === 'kanban' ? 'btn-primary' : 'btn-secondary'} btn-sm" id="deals-view-kanban"><i data-lucide="kanban"></i>Kanban</button>
            <button class="btn ${viewMode === 'list' ? 'btn-primary' : 'btn-secondary'} btn-sm" id="deals-view-list"><i data-lucide="list"></i>Table</button>
            ${Meridian.can('pipelines', 'manage') ? `<button class="btn btn-secondary btn-sm" id="deals-stages-btn"><i data-lucide="sliders"></i>Manage Stages</button>` : ''}
            ${canCreate ? `<button class="btn btn-primary btn-sm" id="deals-new-btn"><i data-lucide="plus"></i>New Deal</button>` : ''}
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Open Pipeline</div><div class="kpi-value">${money(forecast.total_pipeline_value)}</div><div class="kpi-sub">${forecast.open_deals_count} active opportunities</div></div>
          <div class="kpi-card"><div class="kpi-label">Weighted Forecast</div><div class="kpi-value" style="color:var(--accent);">${money(forecast.weighted_forecast_value)}</div><div class="kpi-sub">Probability-adjusted</div></div>
          <div class="kpi-card"><div class="kpi-label">Closed Won</div><div class="kpi-value" style="color:var(--success);">${money(forecast.won_value)}</div><div class="kpi-sub">Win rate: <strong>${forecast.win_rate}%</strong></div></div>
          <div class="kpi-card"><div class="kpi-label">Closed Lost</div><div class="kpi-value" style="color:var(--danger);">${money(forecast.lost_value)}</div></div>
        </div>

        ${viewMode === 'kanban' ? `
          <div class="kanban-board" id="kanban-board">
            ${kanban.columns.map((col) => `
              <div class="kanban-col" data-stage-id="${col.stage.id}">
                <div class="kanban-col-header">
                  <div>
                    <span class="kanban-stage-dot" style="background:${esc(col.stage.color)};"></span>
                    <strong style="font-size:13px;">${esc(col.stage.name)}</strong>
                    <span class="badge badge-muted" style="margin-left:4px;">${col.deal_count}</span>
                  </div>
                  <span class="font-mono" style="font-size:12px;color:var(--text-secondary);">${money(col.total_value)}</span>
                </div>
                <div class="kanban-cards">
                  ${col.deals.map((d) => `
                    <div class="deal-card" draggable="${canEdit ? 'true' : 'false'}" data-deal-id="${d.id}">
                      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;">
                        <strong style="font-size:13.5px;line-height:1.3;">${esc(d.title)}</strong>
                        ${canEdit ? `<button class="btn btn-ghost btn-sm" style="padding:2px 6px;" onclick="Meridian.modules.deals.openForm('${d.id}')">Edit</button>` : ''}
                      </div>
                      <div style="font-size:12px;color:var(--text-muted);margin:4px 0 8px;">${esc(d.customer_name || 'No customer')}</div>
                      <div style="display:flex;justify-content:space-between;align-items:center;">
                        <strong class="font-display tabular-nums" style="color:var(--accent);font-size:15px;">${money(d.value, d.currency)}</strong>
                        <span class="badge badge-muted">${d.probability}%</span>
                      </div>
                      <div style="display:flex;justify-content:space-between;margin-top:8px;padding-top:8px;border-top:1px solid var(--border);font-size:11.5px;color:var(--text-muted);">
                        <span>${esc(d.assigned_to_name || 'Unassigned')}</span>
                        <span>${formatDate(d.expected_close_date)}</span>
                      </div>
                    </div>
                  `).join('')}
                </div>
              </div>
            `).join('')}
          </div>
        ` : renderListTable(kanban)}
      `;

      Meridian.ui.icons();
      document.getElementById('deals-view-kanban').onclick = () => { viewMode = 'kanban'; render(container); };
      document.getElementById('deals-view-list').onclick = () => { viewMode = 'list'; render(container); };
      document.getElementById('deals-new-btn')?.addEventListener('click', () => openForm());
      document.getElementById('deals-stages-btn')?.addEventListener('click', () => openStagesModal(kanban.pipeline));

      if (viewMode === 'kanban' && canEdit) {
        bindDragAndDrop(container);
      }
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load pipeline', err.message);
    }
  }

  function renderListTable(kanban) {
    const allDeals = kanban.columns.flatMap((c) => c.deals);
    const { esc, money, badge, formatDate } = Meridian.ui;
    return `
      <div class="card"><div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Deal</th><th>Customer</th><th>Stage</th><th>Value</th><th>Prob.</th><th>Status</th><th>Close Date</th><th>Actions</th></tr></thead>
          <tbody>
            ${allDeals.map((d) => `
              <tr>
                <td><strong>${esc(d.title)}</strong></td>
                <td>${esc(d.customer_name || '—')}</td>
                <td><span class="badge badge-primary">${esc(d.stage_name)}</span></td>
                <td class="tabular-nums"><strong>${money(d.value)}</strong></td>
                <td>${d.probability}%</td>
                <td>${badge(d.status)}</td>
                <td>${formatDate(d.expected_close_date)}</td>
                <td>
                  <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.deals.openForm('${d.id}')">Edit</button>
                  <button class="btn btn-ghost btn-sm" style="color:var(--danger);" onclick="Meridian.modules.deals.del('${d.id}','${esc(d.title)}')">Del</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      </div></div>
    `;
  }

  function bindDragAndDrop(container) {
    document.querySelectorAll('.deal-card').forEach((card) => {
      card.addEventListener('dragstart', () => {
        draggedDealId = card.dataset.dealId;
        card.classList.add('dragging');
      });
      card.addEventListener('dragend', () => {
        card.classList.remove('dragging');
      });
    });

    document.querySelectorAll('.kanban-col').forEach((col) => {
      col.addEventListener('dragover', (e) => {
        e.preventDefault();
        col.classList.add('drag-over');
      });
      col.addEventListener('dragleave', () => col.classList.remove('drag-over'));
      col.addEventListener('drop', async (e) => {
        e.preventDefault();
        col.classList.remove('drag-over');
        const targetStageId = col.dataset.stageId;
        if (!draggedDealId || !targetStageId) return;
        try {
          await Meridian.api.post(`/api/deals/${draggedDealId}/move-stage/`, { stage_id: targetStageId });
          Meridian.ui.toast('Deal stage updated in database.', 'success');
          render(container);
        } catch (err) {
          Meridian.ui.toast(err.message, 'error');
        }
      });
    });
  }

  async function openForm(id = null) {
    const [deal, custResp, pipeResp] = await Promise.all([
      id ? Meridian.api.get(`/api/deals/${id}/`) : Promise.resolve({}),
      Meridian.api.get('/api/customers/', { page_size: 100 }),
      Meridian.api.get('/api/pipelines/'),
    ]);
    const customers = custResp.results || [];
    const pipeline = (pipeResp.results || [])[0];
    const stages = pipeline ? pipeline.stages : [];
    const users = Meridian.state.users || [];
    const { esc } = Meridian.ui;

    Meridian.ui.openModal({
      title: id ? `Edit Deal: ${deal.title}` : 'Create New Deal',
      body: `
        <form id="deal-form" class="form-grid">
          <div class="form-group full"><label class="form-label">Deal Title *</label><input class="form-input" name="title" required value="${esc(deal.title || '')}" /></div>
          <div class="form-group"><label class="form-label">Customer</label>
            <select class="form-select" name="customer">
              <option value="">Select Customer</option>
              ${customers.map((c) => `<option value="${c.id}" ${deal.customer === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Pipeline Stage</label>
            <select class="form-select" name="stage">
              ${stages.map((s) => `<option value="${s.id}" ${deal.stage === s.id ? 'selected' : ''}>${esc(s.name)} (${s.probability}%)</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Deal Value ($) *</label><input class="form-input" type="number" step="0.01" name="value" required value="${deal.value || 0}" /></div>
          <div class="form-group"><label class="form-label">Expected Close Date</label><input class="form-input" type="date" name="expected_close_date" value="${deal.expected_close_date || ''}" /></div>
          <div class="form-group"><label class="form-label">Priority</label>
            <select class="form-select" name="priority">
              ${['low', 'medium', 'high', 'critical'].map((p) => `<option value="${p}" ${(deal.priority || 'medium') === p ? 'selected' : ''}>${p}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Owner</label>
            <select class="form-select" name="assigned_to">
              <option value="">Unassigned</option>
              ${users.map((u) => `<option value="${u.id}" ${deal.assigned_to === u.id ? 'selected' : ''}>${esc(u.full_name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group full"><label class="form-label">Description</label><textarea class="form-textarea" name="description">${esc(deal.description || '')}</textarea></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="deal-save">Save Deal</button>`,
    });

    document.getElementById('deal-save').onclick = async () => {
      const form = document.getElementById('deal-form');
      if (!form.reportValidity()) return;
      const payload = Meridian.ui.serializeForm(form);
      if (pipeline) payload.pipeline = pipeline.id;
      ['customer', 'assigned_to', 'expected_close_date'].forEach((k) => { if (!payload[k]) delete payload[k]; });
      try {
        if (id) await Meridian.api.patch(`/api/deals/${id}/`, payload);
        else await Meridian.api.post('/api/deals/', payload);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Deal saved.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  function openStagesModal(pipeline) {
    const { esc } = Meridian.ui;
    Meridian.ui.openModal({
      title: `Customize Pipeline Stages — ${pipeline.name}`,
      body: `
        <div id="stages-list" style="display:grid;gap:8px;margin-bottom:16px;">
          ${pipeline.stages.map((s) => `
            <div style="display:flex;align-items:center;justify-content:space-between;padding:9px 12px;border:1px solid var(--border);border-radius:10px;">
              <div><span class="kanban-stage-dot" style="background:${esc(s.color)};"></span><strong>${esc(s.name)}</strong> <small style="color:var(--text-muted);">(${s.probability}%)</small></div>
              ${!s.is_won && !s.is_lost ? `<button class="btn btn-danger btn-sm" onclick="Meridian.modules.deals.deleteStage('${s.id}')">Remove</button>` : '<span class="badge badge-muted">Terminal</span>'}
            </div>
          `).join('')}
        </div>
        <h4 style="margin:0 0 8px;">Add Custom Stage</h4>
        <form id="new-stage-form" class="form-grid-3">
          <input class="form-input" name="name" placeholder="Stage name" required />
          <input class="form-input" name="probability" type="number" min="0" max="100" value="50" />
          <input class="form-input" name="color" type="color" value="#6366f1" style="height:38px;padding:3px;" />
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Close</button><button class="btn btn-primary" id="add-stage-btn">Add Stage</button>`,
    });
    document.getElementById('add-stage-btn').onclick = async () => {
      const form = document.getElementById('new-stage-form');
      if (!form.reportValidity()) return;
      const p = Meridian.ui.serializeForm(form);
      p.pipeline = pipeline.id;
      p.order = pipeline.stages.length + 1;
      await Meridian.api.post('/api/pipelines/stages/', p);
      Meridian.ui.closeModal();
      Meridian.ui.toast('Pipeline stage created.', 'success');
      if (lastContainer) render(lastContainer);
    };
  }

  async function deleteStage(id) {
    await Meridian.api.del(`/api/pipelines/stages/${id}/`);
    Meridian.ui.closeModal();
    Meridian.ui.toast('Stage removed.', 'success');
    if (lastContainer) render(lastContainer);
  }

  async function del(id, title) {
    if (!(await Meridian.ui.confirmDialog({ title: 'Delete Deal', message: `Delete deal "${title}"?` }))) return;
    await Meridian.api.del(`/api/deals/${id}/`);
    Meridian.ui.toast('Deal deleted.', 'success');
    if (lastContainer) render(lastContainer);
  }

  return { render, openForm, del, deleteStage };
})();
