/* Meridian CRM — Visual Node-Based Drag-and-Drop Workflow Automation Builder */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.automation = (function () {
  let tab = 'builder';
  let workflows = [];
  let meta = null;
  let activeWorkflow = null;
  let graph = { nodes: [], edges: [] };
  let selectedNodeId = null;
  let connectSourceId = null;
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [wfResp, metaResp, logsResp] = await Promise.all([
        Meridian.api.get('/api/automations/'),
        Meridian.api.get('/api/automations/metadata/'),
        Meridian.api.get('/api/automations/logs/'),
      ]);
      workflows = wfResp.results || [];
      meta = metaResp;
      const logs = logsResp.results || [];

      if (!activeWorkflow && workflows.length) {
        loadWorkflowIntoCanvas(workflows[0]);
      } else if (!activeWorkflow) {
        newBlankWorkflow();
      }
      const { esc, badge, formatDateTime } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Workflow Automation Studio</h1>
            <div class="page-subtitle">Visual drag-and-drop node engine backed by Celery with deduplication and infinite-loop guards.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="wf-new-btn"><i data-lucide="file-plus"></i>New Workflow</button>
            <button class="btn btn-primary btn-sm" id="wf-save-btn"><i data-lucide="save"></i>Save Workflow</button>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'builder' ? 'active' : ''}" data-at="builder">Visual Flow Builder</button>
          <button class="tab-btn ${tab === 'list' ? 'active' : ''}" data-at="list">Saved Workflows (${workflows.length})</button>
          <button class="tab-btn ${tab === 'logs' ? 'active' : ''}" data-at="logs">Execution &amp; Failure Logs (${logs.length})</button>
        </div>

        <div id="wf-tab-body"></div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-at]').forEach((b) => { b.onclick = () => { tab = b.dataset.at; render(container); }; });
      document.getElementById('wf-new-btn').onclick = () => { newBlankWorkflow(); tab = 'builder'; render(container); };
      document.getElementById('wf-save-btn').onclick = saveWorkflow;

      const body = document.getElementById('wf-tab-body');
      if (tab === 'builder') renderBuilder(body);
      else if (tab === 'list') renderList(body);
      else renderLogs(body, logs);
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Automation studio error', err.message);
    }
  }

  function newBlankWorkflow() {
    activeWorkflow = { id: null, name: 'Untitled Workflow', description: '', is_active: true };
    graph = {
      nodes: [
        { id: 'n1', kind: 'trigger', type: 'lead_created', label: 'New Lead Created', x: 50, y: 120 },
        { id: 'n2', kind: 'condition', field: 'lead_score', operator: 'gte', value: 50, label: 'Lead Score >= 50', x: 320, y: 120 },
        { id: 'n3', kind: 'action', type: 'create_follow_up', label: 'Create Follow-Up', x: 590, y: 120, config: { due_in_days: 1, priority: 'high' } },
      ],
      edges: [{ from: 'n1', to: 'n2' }, { from: 'n2', to: 'n3' }],
    };
    selectedNodeId = 'n1';
  }

  function loadWorkflowIntoCanvas(wf) {
    activeWorkflow = wf;
    if (wf.graph_json && Array.isArray(wf.graph_json.nodes) && wf.graph_json.nodes.length) {
      graph = JSON.parse(JSON.stringify(wf.graph_json));
    } else {
      const nodes = [];
      const edges = [];
      let prevId = null;
      (wf.triggers || []).forEach((t, i) => {
        const nid = 't' + (i + 1);
        nodes.push({ id: nid, kind: 'trigger', type: t.trigger_type, label: t.trigger_type.replace(/_/g, ' '), x: 50, y: 100 + i * 110 });
        prevId = nid;
      });
      (wf.conditions || []).forEach((c, i) => {
        const nid = 'c' + (i + 1);
        nodes.push({ id: nid, kind: 'condition', field: c.field, operator: c.operator, value: c.value, label: `${c.field} ${c.operator} ${c.value}`, x: 320, y: 100 + i * 110 });
        if (prevId) edges.push({ from: prevId, to: nid });
        prevId = nid;
      });
      (wf.actions || []).forEach((a, i) => {
        const nid = 'a' + (i + 1);
        nodes.push({ id: nid, kind: 'action', type: a.action_type, label: a.action_type.replace(/_/g, ' '), config: a.config || {}, x: 590, y: 80 + i * 120 });
        if (prevId) edges.push({ from: prevId, to: nid });
      });
      graph = { nodes, edges };
    }
    selectedNodeId = graph.nodes[0] ? graph.nodes[0].id : null;
  }

  function renderBuilder(body) {
    const { esc } = Meridian.ui;
    body.innerHTML = `
      <div class="card" style="margin-bottom:14px;"><div class="card-body" style="padding:12px 16px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;">
        <select class="form-select" id="wf-picker" style="width:auto;min-width:220px;">
          <option value="">— Select Existing Workflow —</option>
          ${workflows.map((w) => `<option value="${w.id}" ${activeWorkflow && activeWorkflow.id === w.id ? 'selected' : ''}>${esc(w.name)} (${w.is_active ? 'Active' : 'Paused'})</option>`).join('')}
        </select>
        <input class="form-input" id="wf-name-input" value="${esc(activeWorkflow.name || '')}" placeholder="Workflow Name" style="max-width:280px;" />
        <label style="display:flex;gap:6px;align-items:center;font-size:13px;"><input type="checkbox" id="wf-active-cb" ${activeWorkflow.is_active ? 'checked' : ''} /> Active</label>
        <span style="font-size:12px;color:var(--text-muted);margin-left:auto;">Drag nodes to reposition &bull; Click "Connect" to link nodes</span>
      </div></div>

      <div class="workflow-workspace">
        <!-- Node Palette -->
        <div class="card">
          <div class="card-header"><h3>Node Palette</h3></div>
          <div class="card-body" style="padding:12px;display:flex;flex-direction:column;gap:8px;">
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#06b6d4;">Triggers</div>
            ${meta.triggers.slice(0, 6).map((t) => `<button class="btn btn-secondary btn-sm" style="justify-content:flex-start;" onclick="Meridian.modules.automation.addNode('trigger','${t.value}','${esc(t.label)}')">+ ${esc(t.label)}</button>`).join('')}
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#f59e0b;margin-top:6px;">Conditions</div>
            <button class="btn btn-secondary btn-sm" style="justify-content:flex-start;" onclick="Meridian.modules.automation.addNode('condition','lead_score','Lead Score >= 60')">+ Add Condition Rule</button>
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#10b981;margin-top:6px;">Actions</div>
            ${meta.actions.map((a) => `<button class="btn btn-secondary btn-sm" style="justify-content:flex-start;" onclick="Meridian.modules.automation.addNode('action','${a.value}','${esc(a.label)}')">+ ${esc(a.label)}</button>`).join('')}
          </div>
        </div>

        <!-- Interactive SVG + Draggable Node Canvas -->
        <div class="workflow-canvas-wrap" id="wf-canvas">
          <svg class="workflow-svg" id="wf-svg"></svg>
          <div id="wf-nodes-layer" style="position:relative;min-width:900px;min-height:520px;"></div>
        </div>

        <!-- Node Inspector -->
        <div class="card">
          <div class="card-header"><h3>Node Inspector</h3></div>
          <div class="card-body" id="wf-inspector"></div>
        </div>
      </div>
    `;

    document.getElementById('wf-picker').onchange = (e) => {
      const found = workflows.find((w) => w.id === e.target.value);
      if (found) { loadWorkflowIntoCanvas(found); renderBuilder(body); }
    };
    document.getElementById('wf-name-input').oninput = (e) => { activeWorkflow.name = e.target.value; };
    document.getElementById('wf-active-cb').onchange = (e) => { activeWorkflow.is_active = e.target.checked; };

    drawCanvas();
  }

  function drawCanvas() {
    const layer = document.getElementById('wf-nodes-layer');
    const svg = document.getElementById('wf-svg');
    if (!layer || !svg) return;
    const { esc } = Meridian.ui;
    layer.innerHTML = '';

    graph.nodes.forEach((node) => {
      const el = document.createElement('div');
      el.className = 'wf-node' + (node.id === selectedNodeId ? ' selected' : '');
      el.dataset.kind = node.kind;
      el.style.left = (node.x || 40) + 'px';
      el.style.top = (node.y || 40) + 'px';
      el.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span class="wf-node-kind">${esc(node.kind)}</span>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:11px;" data-connect="${node.id}">${connectSourceId === node.id ? 'Linking...' : 'Link'}</button>
        </div>
        <div class="wf-node-title">${esc(node.label || node.type || node.field)}</div>
      `;

      // Drag node smoothly across canvas
      el.addEventListener('mousedown', (e) => {
        if (e.target.dataset.connect) return;
        if (connectSourceId && connectSourceId !== node.id) {
          if (!graph.edges.some((ed) => ed.from === connectSourceId && ed.to === node.id)) {
            graph.edges.push({ from: connectSourceId, to: node.id });
          }
          connectSourceId = null;
          drawCanvas();
          return;
        }
        selectedNodeId = node.id;
        renderInspector();
        document.querySelectorAll('.wf-node').forEach((n) => n.classList.remove('selected'));
        el.classList.add('selected');

        const startX = e.clientX;
        const startY = e.clientY;
        const origX = node.x;
        const origY = node.y;
        function onMove(mv) {
          node.x = Math.max(12, origX + (mv.clientX - startX));
          node.y = Math.max(12, origY + (mv.clientY - startY));
          el.style.left = node.x + 'px';
          el.style.top = node.y + 'px';
          drawEdges();
        }
        function onUp() {
          window.removeEventListener('mousemove', onMove);
          window.removeEventListener('mouseup', onUp);
        }
        window.addEventListener('mousemove', onMove);
        window.addEventListener('mouseup', onUp);
      });

      el.querySelector('[data-connect]').onclick = (e) => {
        e.stopPropagation();
        connectSourceId = connectSourceId === node.id ? null : node.id;
        if (connectSourceId) Meridian.ui.toast('Click another node to connect.', 'info');
        drawCanvas();
      };

      layer.appendChild(el);
    });

    drawEdges();
    renderInspector();
  }

  function drawEdges() {
    const svg = document.getElementById('wf-svg');
    if (!svg) return;
    svg.setAttribute('width', '960');
    svg.setAttribute('height', '540');
    svg.innerHTML = graph.edges.map((ed) => {
      const a = graph.nodes.find((n) => n.id === ed.from);
      const b = graph.nodes.find((n) => n.id === ed.to);
      if (!a || !b) return '';
      const x1 = a.x + 210;
      const y1 = a.y + 34;
      const x2 = b.x;
      const y2 = b.y + 34;
      const cx = (x1 + x2) / 2;
      return `<path d="M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}" fill="none" stroke="var(--accent)" stroke-width="2.5" stroke-dasharray="4 2" />`;
    }).join('');
  }

  function renderInspector() {
    const el = document.getElementById('wf-inspector');
    if (!el) return;
    const node = graph.nodes.find((n) => n.id === selectedNodeId);
    if (!node) {
      el.innerHTML = `<p style="color:var(--text-muted);font-size:13px;">Select a node on the canvas to configure its properties.</p>`;
      return;
    }
    const { esc } = Meridian.ui;
    let fieldsHtml = '';
    if (node.kind === 'trigger') {
      fieldsHtml = `<div class="form-group"><label class="form-label">Trigger Event</label>
        <select class="form-select" id="ni-type">
          ${meta.triggers.map((t) => `<option value="${t.value}" ${node.type === t.value ? 'selected' : ''}>${esc(t.label)}</option>`).join('')}
        </select></div>`;
    } else if (node.kind === 'condition') {
      fieldsHtml = `
        <div class="form-group"><label class="form-label">Field</label><select class="form-select" id="ni-field">${meta.condition_fields.map((f) => `<option value="${f.value}" ${node.field === f.value ? 'selected' : ''}>${esc(f.label)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Operator</label><select class="form-select" id="ni-op">${meta.operators.map((o) => `<option value="${o.value}" ${node.operator === o.value ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Value</label><input class="form-input" id="ni-val" value="${esc(node.value ?? '')}" /></div>
      `;
    } else {
      const cfg = node.config || {};
      fieldsHtml = `
        <div class="form-group"><label class="form-label">Action Type</label><select class="form-select" id="ni-type">${meta.actions.map((a) => `<option value="${a.value}" ${node.type === a.value ? 'selected' : ''}>${esc(a.label)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Task / Alert Title</label><input class="form-input" id="ni-cfg-title" value="${esc(cfg.title || '')}" placeholder="Optional custom title" /></div>
        <div class="form-group"><label class="form-label">Due In Days</label><input class="form-input" type="number" id="ni-cfg-days" value="${cfg.due_in_days || 1}" /></div>
      `;
    }

    el.innerHTML = `
      <div class="form-group"><label class="form-label">Node Label</label><input class="form-input" id="ni-label" value="${esc(node.label || '')}" /></div>
      ${fieldsHtml}
      <div style="display:flex;gap:8px;margin-top:12px;">
        <button class="btn btn-primary btn-sm" id="ni-apply" style="flex:1;">Apply</button>
        <button class="btn btn-danger btn-sm" id="ni-remove">Delete</button>
      </div>
    `;
    document.getElementById('ni-apply').onclick = () => {
      node.label = document.getElementById('ni-label').value.trim() || node.label;
      if (node.kind === 'trigger') node.type = document.getElementById('ni-type').value;
      else if (node.kind === 'condition') {
        node.field = document.getElementById('ni-field').value;
        node.operator = document.getElementById('ni-op').value;
        node.value = document.getElementById('ni-val').value;
        node.label = `${node.field} ${node.operator} ${node.value}`;
      } else {
        node.type = document.getElementById('ni-type').value;
        node.config = {
          ...(node.config || {}),
          title: document.getElementById('ni-cfg-title').value.trim(),
          due_in_days: Number(document.getElementById('ni-cfg-days').value || 1),
        };
      }
      drawCanvas();
      Meridian.ui.toast('Node updated.', 'success');
    };
    document.getElementById('ni-remove').onclick = () => {
      graph.nodes = graph.nodes.filter((n) => n.id !== node.id);
      graph.edges = graph.edges.filter((ed) => ed.from !== node.id && ed.to !== node.id);
      selectedNodeId = graph.nodes[0] ? graph.nodes[0].id : null;
      drawCanvas();
    };
  }

  function addNode(kind, typeOrField, label) {
    const id = 'n' + (Date.now() % 100000);
    const x = kind === 'trigger' ? 50 : kind === 'condition' ? 320 : 590;
    const y = 70 + (graph.nodes.filter((n) => n.kind === kind).length * 105);
    const node = kind === 'condition'
      ? { id, kind, field: typeOrField, operator: 'gte', value: 60, label, x, y }
      : { id, kind, type: typeOrField, label, x, y, config: {} };
    graph.nodes.push(node);
    // Auto-connect from previous logical node if available
    const prev = graph.nodes.filter((n) => n.id !== id).slice(-1)[0];
    if (prev && prev.kind !== kind) graph.edges.push({ from: prev.id, to: id });
    selectedNodeId = id;
    drawCanvas();
  }

  async function saveWorkflow() {
    const triggers = graph.nodes.filter((n) => n.kind === 'trigger').map((n) => ({ trigger_type: n.type, config: n.config || {} }));
    const conditions = graph.nodes.filter((n) => n.kind === 'condition').map((n) => ({ field: n.field, operator: n.operator, value: n.value }));
    const actions = graph.nodes.filter((n) => n.kind === 'action').map((n, idx) => ({ action_type: n.type, order: idx + 1, config: n.config || {} }));
    if (!triggers.length || !actions.length) {
      return Meridian.ui.toast('Add at least one Trigger node and one Action node.', 'warning');
    }
    const payload = {
      name: (document.getElementById('wf-name-input')?.value || activeWorkflow.name || 'Workflow').trim(),
      description: activeWorkflow.description || '',
      is_active: activeWorkflow.is_active,
      graph_json: graph,
      conditions,
      triggers,
      actions,
    };
    try {
      if (activeWorkflow.id) {
        activeWorkflow = await Meridian.api.put(`/api/automations/${activeWorkflow.id}/`, payload);
      } else {
        activeWorkflow = await Meridian.api.post('/api/automations/', payload);
      }
      Meridian.ui.toast('Workflow automation saved and armed!', 'success');
      render(lastContainer);
    } catch (err) {
      Meridian.ui.toast(err.message, 'error');
    }
  }

  function renderList(body) {
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `<div class="card"><div class="table-wrap"><table class="data-table">
      <thead><tr><th>Workflow</th><th>Triggers</th><th>Actions</th><th>Runs</th><th>Status</th><th>Last Run</th><th style="text-align:right;">Controls</th></tr></thead>
      <tbody>
        ${workflows.map((w) => `
          <tr>
            <td><strong>${esc(w.name)}</strong><div style="font-size:12px;color:var(--text-muted);">${esc(w.description)}</div></td>
            <td>${(w.triggers || []).map((t) => badge(t.trigger_type, 'info')).join(' ')}</td>
            <td>${(w.actions || []).map((a) => badge(a.action_type, 'success')).join(' ')}</td>
            <td class="font-mono">${w.execution_count}</td>
            <td>${badge(w.is_active ? 'active' : 'paused')}</td>
            <td>${formatDateTime(w.last_executed_at)}</td>
            <td style="text-align:right;white-space:nowrap;">
              <button class="btn btn-secondary btn-sm" onclick="Meridian.modules.automation.editWf('${w.id}')">Open Builder</button>
              <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.automation.toggleWf('${w.id}')">${w.is_active ? 'Pause' : 'Activate'}</button>
            </td>
          </tr>
        `).join('')}
      </tbody>
    </table></div></div>`;
  }

  function renderLogs(body, logs) {
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `<div class="card"><div class="table-wrap">
      ${logs.length ? `<table class="data-table">
        <thead><tr><th>Workflow</th><th>Trigger</th><th>Target</th><th>Status</th><th>Steps / Error</th><th>Time</th><th style="text-align:right;">Retry</th></tr></thead>
        <tbody>
          ${logs.map((l) => `
            <tr>
              <td><strong>${esc(l.automation_name)}</strong></td>
              <td><code>${esc(l.trigger_event)}</code></td>
              <td>${esc(l.resource_type)}</td>
              <td>${badge(l.status)}</td>
              <td style="font-size:12px;">${l.error_message ? `<span style="color:var(--danger);">${esc(l.error_message)}</span>` : esc((l.steps_log || []).map((s) => s.result).join(' • '))}</td>
              <td>${formatDateTime(l.created_at)}</td>
              <td style="text-align:right;">${l.status === 'failed' ? `<button class="btn btn-warning btn-sm" onclick="Meridian.modules.automation.retryLog('${l.id}')">Retry</button>` : '—'}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>` : Meridian.ui.emptyState('zap', 'No automation runs yet', 'Trigger an active workflow (e.g. create a high-score lead) to view live execution logs.')}
    </div></div>`;
  }

  function editWf(id) {
    const found = workflows.find((w) => w.id === id);
    if (found) { loadWorkflowIntoCanvas(found); tab = 'builder'; render(lastContainer); }
  }

  async function toggleWf(id) {
    await Meridian.api.post(`/api/automations/${id}/toggle/`, {});
    Meridian.ui.toast('Workflow status toggled.', 'success');
    render(lastContainer);
  }

  async function retryLog(id) {
    await Meridian.api.post(`/api/automations/logs/${id}/retry/`, {});
    Meridian.ui.toast('Workflow execution retried.', 'success');
    render(lastContainer);
  }

  return { render, addNode, editWf, toggleWf, retryLog };
})();
