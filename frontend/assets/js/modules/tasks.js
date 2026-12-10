/* Meridian CRM — Tasks & Activities Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.tasks = (function () {
  let tab = 'tasks';
  let filters = { status: '', priority: '', search: '' };
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [tasksResp, actsResp] = await Promise.all([
        Meridian.api.get('/api/tasks/', filters),
        Meridian.api.get('/api/activities/', { page_size: 40 }),
      ]);
      const tasks = tasksResp.results || [];
      const acts = actsResp.results || [];
      const { esc, badge, formatDateTime } = Meridian.ui;
      const overdueCount = tasks.filter((t) => t.is_overdue).length;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Tasks &amp; Activity Timeline</h1>
            <div class="page-subtitle">Schedule follow-ups, recurring actions, deadlines, and customer interactions.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="act-new-btn"><i data-lucide="activity"></i>Log Activity</button>
            <button class="btn btn-primary btn-sm" id="task-new-btn"><i data-lucide="plus"></i>New Task</button>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'tasks' ? 'active' : ''}" data-t="tasks">Tasks (${tasks.length}) ${overdueCount ? `<span class="badge badge-danger" style="margin-left:4px;">${overdueCount} overdue</span>` : ''}</button>
          <button class="tab-btn ${tab === 'activities' ? 'active' : ''}" data-t="activities">Activity Stream (${acts.length})</button>
        </div>

        ${tab === 'tasks' ? `
          <div class="card">
            <div class="toolbar">
              <div class="toolbar-filters">
                <input class="form-input" id="t-search" placeholder="Search tasks..." value="${esc(filters.search)}" />
                <select class="form-select" id="t-status">
                  <option value="">All Statuses</option>
                  ${['todo', 'in_progress', 'completed', 'cancelled'].map((s) => `<option value="${s}" ${filters.status === s ? 'selected' : ''}>${s.replace(/_/g, ' ')}</option>`).join('')}
                </select>
                <select class="form-select" id="t-priority">
                  <option value="">All Priorities</option>
                  ${['low', 'medium', 'high', 'urgent'].map((p) => `<option value="${p}" ${filters.priority === p ? 'selected' : ''}>${p}</option>`).join('')}
                </select>
              </div>
            </div>
            <div class="table-wrap">
              ${tasks.length ? `
                <table class="data-table">
                  <thead><tr><th>Task</th><th>Type</th><th>Linked Record</th><th>Priority</th><th>Status</th><th>Due Date</th><th>Assignee</th><th style="text-align:right;">Actions</th></tr></thead>
                  <tbody>
                    ${tasks.map((t) => `
                      <tr>
                        <td><strong>${esc(t.title)}</strong>${t.is_recurring ? ` <span class="badge badge-info">${esc(t.recurrence_rule)}</span>` : ''}</td>
                        <td>${badge(t.task_type, 'muted')}</td>
                        <td>${esc(t.customer_name || t.deal_title || t.lead_name || '—')}</td>
                        <td>${badge(t.priority)}</td>
                        <td>${badge(t.status)} ${t.is_overdue ? badge('Overdue', 'danger') : ''}</td>
                        <td>${formatDateTime(t.due_date)}</td>
                        <td>${esc(t.assigned_to_name || 'Unassigned')}</td>
                        <td style="text-align:right;white-space:nowrap;">
                          ${t.status !== 'completed' ? `<button class="btn btn-success btn-sm" onclick="Meridian.modules.tasks.complete('${t.id}')">Done</button>` : ''}
                          <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.tasks.openComments('${t.id}','${esc(t.title)}')">Comments (${t.comments_count})</button>
                          <button class="btn btn-ghost btn-sm" onclick="Meridian.modules.tasks.openForm('${t.id}')">Edit</button>
                        </td>
                      </tr>
                    `).join('')}
                  </tbody>
                </table>
              ` : Meridian.ui.emptyState('check-square', 'No tasks found', 'Create a task or follow-up reminder to keep deals moving.')}
            </div>
          </div>
        ` : `
          <div class="card"><div class="card-body">
            ${acts.length ? acts.map((a) => `
              <div style="display:flex;justify-content:space-between;align-items:flex-start;padding:12px 0;border-bottom:1px solid var(--border);gap:14px;">
                <div>
                  <div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;">${badge(a.activity_type)}<strong>${esc(a.title)}</strong></div>
                  <div style="font-size:13px;color:var(--text-secondary);">${esc(a.description || a.outcome || '')}</div>
                  <small style="color:var(--text-muted);">${esc(a.user_name)} &bull; ${esc(a.customer_name || a.lead_name || a.deal_title || 'Workspace')}</small>
                </div>
                <small style="color:var(--text-muted);white-space:nowrap;">${formatDateTime(a.performed_at)}</small>
              </div>
            `).join('') : Meridian.ui.emptyState('activity', 'No activities logged', 'Log calls, emails, or meetings to maintain a complete audit trail.')}
          </div></div>
        `}
      `;

      Meridian.ui.icons();
      document.querySelectorAll('.tab-btn').forEach((b) => { b.onclick = () => { tab = b.dataset.t; render(container); }; });
      document.getElementById('task-new-btn').onclick = () => openForm();
      document.getElementById('act-new-btn').onclick = openActivityModal;
      let st;
      document.getElementById('t-search')?.addEventListener('input', (e) => { clearTimeout(st); st = setTimeout(() => { filters.search = e.target.value.trim(); render(container); }, 280); });
      document.getElementById('t-status')?.addEventListener('change', (e) => { filters.status = e.target.value; render(container); });
      document.getElementById('t-priority')?.addEventListener('change', (e) => { filters.priority = e.target.value; render(container); });
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load tasks', err.message);
    }
  }

  async function openForm(id = null) {
    const [task, custResp] = await Promise.all([
      id ? Meridian.api.get(`/api/tasks/${id}/`) : Promise.resolve({}),
      Meridian.api.get('/api/customers/', { page_size: 100 }),
    ]);
    const users = Meridian.state.users || [];
    const customers = custResp.results || [];
    const { esc } = Meridian.ui;
    const dueVal = task.due_date ? task.due_date.slice(0, 16) : '';

    Meridian.ui.openModal({
      title: id ? 'Edit Task' : 'Create Task',
      body: `
        <form id="task-form" class="form-grid">
          <div class="form-group full"><label class="form-label">Title *</label><input class="form-input" name="title" required value="${esc(task.title || '')}" /></div>
          <div class="form-group"><label class="form-label">Type</label>
            <select class="form-select" name="task_type">
              ${['task', 'follow_up', 'call', 'email', 'meeting'].map((x) => `<option value="${x}" ${(task.task_type || 'task') === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Priority</label>
            <select class="form-select" name="priority">
              ${['low', 'medium', 'high', 'urgent'].map((x) => `<option value="${x}" ${(task.priority || 'medium') === x ? 'selected' : ''}>${x}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Status</label>
            <select class="form-select" name="status">
              ${['todo', 'in_progress', 'completed', 'cancelled'].map((x) => `<option value="${x}" ${(task.status || 'todo') === x ? 'selected' : ''}>${x.replace(/_/g, ' ')}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Due Date &amp; Time</label><input class="form-input" type="datetime-local" name="due_date" value="${dueVal}" /></div>
          <div class="form-group"><label class="form-label">Assignee</label>
            <select class="form-select" name="assigned_to">
              <option value="">Unassigned</option>
              ${users.map((u) => `<option value="${u.id}" ${task.assigned_to === u.id ? 'selected' : ''}>${esc(u.full_name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Linked Customer</label>
            <select class="form-select" name="customer">
              <option value="">None</option>
              ${customers.map((c) => `<option value="${c.id}" ${task.customer === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label style="display:flex;gap:8px;align-items:center;"><input type="checkbox" name="is_recurring" ${task.is_recurring ? 'checked' : ''} /> Recurring Task</label></div>
          <div class="form-group"><label class="form-label">Recurrence</label>
            <select class="form-select" name="recurrence_rule">
              <option value="">None</option>
              <option value="daily" ${task.recurrence_rule === 'daily' ? 'selected' : ''}>Daily</option>
              <option value="weekly" ${task.recurrence_rule === 'weekly' ? 'selected' : ''}>Weekly</option>
              <option value="monthly" ${task.recurrence_rule === 'monthly' ? 'selected' : ''}>Monthly</option>
            </select>
          </div>
          <div class="form-group full"><label class="form-label">Description</label><textarea class="form-textarea" name="description">${esc(task.description || '')}</textarea></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="task-save">Save Task</button>`,
    });
    document.getElementById('task-save').onclick = async () => {
      const form = document.getElementById('task-form');
      if (!form.reportValidity()) return;
      const p = Meridian.ui.serializeForm(form);
      ['assigned_to', 'customer', 'due_date'].forEach((k) => { if (!p[k]) delete p[k]; });
      try {
        if (id) await Meridian.api.patch(`/api/tasks/${id}/`, p);
        else await Meridian.api.post('/api/tasks/', p);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Task saved.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  async function complete(id) {
    await Meridian.api.post(`/api/tasks/${id}/complete/`, {});
    Meridian.ui.toast('Task completed!', 'success');
    if (lastContainer) render(lastContainer);
  }

  async function openComments(id, title) {
    const comments = await Meridian.api.get(`/api/tasks/${id}/comments/`);
    const { esc, formatDateTime } = Meridian.ui;
    Meridian.ui.openDrawer({
      title: `Task Comments — ${title}`,
      body: `
        <div style="display:flex;gap:8px;margin-bottom:16px;">
          <input class="form-input" id="tc-input" placeholder="Write a comment..." />
          <button class="btn btn-primary btn-sm" id="tc-send">Post</button>
        </div>
        ${comments.map((c) => `<div style="padding:10px;border:1px solid var(--border);border-radius:10px;margin-bottom:8px;"><div>${esc(c.content)}</div><small style="color:var(--text-muted);">${esc(c.author_name)} &bull; ${formatDateTime(c.created_at)}</small></div>`).join('') || '<p style="color:var(--text-muted);">No comments yet.</p>'}
      `,
    });
    document.getElementById('tc-send').onclick = async () => {
      const val = document.getElementById('tc-input').value.trim();
      if (!val) return;
      await Meridian.api.post(`/api/tasks/${id}/comments/`, { content: val });
      openComments(id, title);
    };
  }

  function openActivityModal() {
    Meridian.ui.openModal({
      title: 'Log CRM Activity',
      body: `
        <form id="act-form" class="form-grid">
          <div class="form-group full"><label class="form-label">Activity Title *</label><input class="form-input" name="title" required /></div>
          <div class="form-group"><label class="form-label">Type</label>
            <select class="form-select" name="activity_type">
              ${['call', 'email', 'meeting', 'note', 'deal_update'].map((t) => `<option value="${t}">${t}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Outcome</label><input class="form-input" name="outcome" placeholder="e.g. Demo booked" /></div>
          <div class="form-group full"><label class="form-label">Details</label><textarea class="form-textarea" name="description"></textarea></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="act-save">Save Activity</button>`,
    });
    document.getElementById('act-save').onclick = async () => {
      const form = document.getElementById('act-form');
      if (!form.reportValidity()) return;
      await Meridian.api.post('/api/activities/', Meridian.ui.serializeForm(form));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Activity logged.', 'success');
      if (lastContainer) render(lastContainer);
    };
  }

  return { render, openForm, complete, openComments };
})();
