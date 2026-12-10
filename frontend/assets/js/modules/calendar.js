/* Meridian CRM — Interactive Calendar & Meetings Module */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.calendar = (function () {
  let cursor = new Date();
  let view = 'month'; // month | week | day
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [eventsResp, meetingsResp, googleStatus] = await Promise.all([
        Meridian.api.get('/api/calendar/events/', { page_size: 200 }),
        Meridian.api.get('/api/calendar/meetings/', { page_size: 50 }),
        Meridian.api.get('/api/calendar/google/oauth/'),
      ]);
      const events = eventsResp.results || [];
      const meetings = meetingsResp.results || [];
      const { esc, formatDateTime, badge } = Meridian.ui;
      const monthLabel = cursor.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Calendar &amp; Appointments</h1>
            <div class="page-subtitle">Monthly, weekly, and daily schedule with customer meetings and reminders.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="cal-google-btn"><i data-lucide="calendar-sync"></i>${googleStatus.configured ? 'Connect Google Calendar' : 'Google OAuth Status'}</button>
            <button class="btn btn-primary btn-sm" id="cal-new-meeting"><i data-lucide="plus"></i>Schedule Meeting</button>
          </div>
        </div>

        <div class="grid-12">
          <div class="card">
            <div class="card-header">
              <div style="display:flex;align-items:center;gap:8px;">
                <button class="btn btn-secondary btn-sm" id="cal-prev">&larr;</button>
                <button class="btn btn-secondary btn-sm" id="cal-today">Today</button>
                <button class="btn btn-secondary btn-sm" id="cal-next">&rarr;</button>
                <h3 style="margin-left:8px;">${esc(monthLabel)}</h3>
              </div>
              <div style="display:flex;gap:5px;">
                <button class="btn btn-sm ${view === 'month' ? 'btn-primary' : 'btn-secondary'}" data-cv="month">Month</button>
                <button class="btn btn-sm ${view === 'week' ? 'btn-primary' : 'btn-secondary'}" data-cv="week">Week</button>
                <button class="btn btn-sm ${view === 'day' ? 'btn-primary' : 'btn-secondary'}" data-cv="day">Day</button>
              </div>
            </div>
            <div id="calendar-body">
              ${view === 'month' ? renderMonthGrid(events) : renderAgendaList(events, view)}
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3>Scheduled Meetings (${meetings.length})</h3></div>
            <div class="card-body" style="padding:12px 16px;">
              ${meetings.length ? meetings.map((m) => `
                <div style="padding:10px 0;border-bottom:1px solid var(--border);">
                  <div style="display:flex;justify-content:space-between;gap:8px;">
                    <strong style="font-size:13.5px;">${esc(m.title)}</strong>
                    ${badge(m.status)}
                  </div>
                  <div style="font-size:12px;color:var(--text-muted);margin-top:3px;">${formatDateTime(m.start_time)} &bull; ${esc(m.customer_name || m.location || 'Internal')}</div>
                  ${m.meeting_link ? `<a href="${esc(m.meeting_link)}" target="_blank" style="font-size:12px;">Join Meeting Link &rarr;</a>` : ''}
                </div>
              `).join('') : Meridian.ui.emptyState('calendar', 'No meetings yet', 'Schedule customer demos and reviews directly here.')}
            </div>
          </div>
        </div>
      `;

      Meridian.ui.icons();
      document.getElementById('cal-prev').onclick = () => {
        if (view === 'month') cursor.setMonth(cursor.getMonth() - 1);
        else cursor.setDate(cursor.getDate() - (view === 'week' ? 7 : 1));
        render(container);
      };
      document.getElementById('cal-next').onclick = () => {
        if (view === 'month') cursor.setMonth(cursor.getMonth() + 1);
        else cursor.setDate(cursor.getDate() + (view === 'week' ? 7 : 1));
        render(container);
      };
      document.getElementById('cal-today').onclick = () => { cursor = new Date(); render(container); };
      document.querySelectorAll('[data-cv]').forEach((b) => { b.onclick = () => { view = b.dataset.cv; render(container); }; });
      document.getElementById('cal-new-meeting').onclick = openMeetingModal;
      document.getElementById('cal-google-btn').onclick = () => {
        if (googleStatus.configured && googleStatus.auth_url) {
          window.open(googleStatus.auth_url, '_blank');
        } else {
          Meridian.ui.toast(googleStatus.detail || 'Google Calendar OAuth requires GOOGLE_CLIENT_ID in settings.', 'warning', 'Integration Not Configured');
        }
      };
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Calendar error', err.message);
    }
  }

  function renderMonthGrid(events) {
    const year = cursor.getFullYear();
    const month = cursor.getMonth();
    const firstDay = new Date(year, month, 1);
    const startWeekday = firstDay.getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const todayStr = new Date().toISOString().slice(0, 10);
    const { esc } = Meridian.ui;

    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    let html = `<div class="calendar-grid">${days.map((d) => `<div class="calendar-day-head">${d}</div>`).join('')}`;

    for (let i = 0; i < startWeekday; i++) {
      html += `<div class="calendar-cell other-month"></div>`;
    }
    for (let day = 1; day <= daysInMonth; day++) {
      const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const dayEvents = events.filter((ev) => (ev.start_time || '').slice(0, 10) === dateStr);
      html += `
        <div class="calendar-cell ${dateStr === todayStr ? 'today' : ''}">
          <div style="font-size:12px;font-weight:700;">${day}</div>
          ${dayEvents.slice(0, 3).map((ev) => `<div class="cal-event-pill" style="background:${esc(ev.color || '#6366f1')};" title="${esc(ev.title)}">${esc(ev.title)}</div>`).join('')}
        </div>
      `;
    }
    html += `</div>`;
    return html;
  }

  function renderAgendaList(events, mode) {
    const { esc, formatDateTime, badge } = Meridian.ui;
    const start = new Date(cursor);
    start.setHours(0, 0, 0, 0);
    const end = new Date(start);
    end.setDate(end.getDate() + (mode === 'week' ? 7 : 1));
    const filtered = events.filter((e) => {
      const d = new Date(e.start_time);
      return d >= start && d < end;
    });
    if (!filtered.length) {
      return Meridian.ui.emptyState('calendar', `No events for this ${mode}`, 'Use Schedule Meeting to book an appointment.');
    }
    return `<div class="card-body">${filtered.map((e) => `
      <div style="display:flex;justify-content:space-between;padding:11px;border:1px solid var(--border);border-left:4px solid ${esc(e.color || '#6366f1')};border-radius:10px;margin-bottom:9px;">
        <div>
          <strong>${esc(e.title)}</strong>
          <div style="font-size:12px;color:var(--text-muted);">${formatDateTime(e.start_time)} &rarr; ${formatDateTime(e.end_time)}</div>
          <div style="font-size:12px;color:var(--text-secondary);">${esc(e.location || '')}</div>
        </div>
        ${badge(e.event_type, 'primary')}
      </div>
    `).join('')}</div>`;
  }

  async function openMeetingModal() {
    const custResp = await Meridian.api.get('/api/customers/', { page_size: 100 });
    const customers = custResp.results || [];
    const { esc } = Meridian.ui;
    const now = new Date();
    const defStart = new Date(now.getTime() + 3600000).toISOString().slice(0, 16);
    const defEnd = new Date(now.getTime() + 7200000).toISOString().slice(0, 16);

    Meridian.ui.openModal({
      title: 'Schedule Meeting / Appointment',
      body: `
        <form id="meet-form" class="form-grid">
          <div class="form-group full"><label class="form-label">Meeting Title *</label><input class="form-input" name="title" required placeholder="Q4 Product Demo & Pricing Review" /></div>
          <div class="form-group"><label class="form-label">Start Time *</label><input class="form-input" type="datetime-local" name="start_time" required value="${defStart}" /></div>
          <div class="form-group"><label class="form-label">End Time *</label><input class="form-input" type="datetime-local" name="end_time" required value="${defEnd}" /></div>
          <div class="form-group"><label class="form-label">Customer</label>
            <select class="form-select" name="customer">
              <option value="">Internal / General</option>
              ${customers.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}
            </select>
          </div>
          <div class="form-group"><label class="form-label">Location</label><input class="form-input" name="location" placeholder="Boardroom or Video" /></div>
          <div class="form-group full"><label class="form-label">Meeting Link</label><input class="form-input" type="url" name="meeting_link" placeholder="https://meet.meridian.io/..." /></div>
          <div class="form-group full"><label class="form-label">Agenda</label><textarea class="form-textarea" name="agenda"></textarea></div>
        </form>
      `,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="meet-save">Schedule</button>`,
    });
    document.getElementById('meet-save').onclick = async () => {
      const form = document.getElementById('meet-form');
      if (!form.reportValidity()) return;
      const p = Meridian.ui.serializeForm(form);
      if (!p.customer) delete p.customer;
      try {
        await Meridian.api.post('/api/calendar/meetings/', p);
        Meridian.ui.closeModal();
        Meridian.ui.toast('Meeting scheduled and added to calendar.', 'success');
        if (lastContainer) render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  return { render, openMeetingModal };
})();
