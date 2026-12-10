/* Meridian CRM — Multi-Channel Communications & Real-Time Team Chat */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.communications = (function () {
  let tab = 'email';
  let activeRoomId = null;
  let lastContainer = null;

  async function render(container) {
    lastContainer = container;
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const [templatesResp, emailsResp, logsResp, roomsResp] = await Promise.all([
        Meridian.api.get('/api/communications/templates/'),
        Meridian.api.get('/api/communications/emails/'),
        Meridian.api.get('/api/communications/logs/'),
        Meridian.api.get('/api/communications/chat-rooms/'),
      ]);
      const templates = templatesResp.results || [];
      const emails = emailsResp.results || [];
      const logs = logsResp.results || [];
      const rooms = roomsResp.results || [];
      if (!activeRoomId && rooms.length) activeRoomId = rooms[0].id;
      const { esc, badge, formatDateTime } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>Communications Hub</h1>
            <div class="page-subtitle">Unified Email, Call Logs, WhatsApp Business API, Twilio SMS, and real-time Internal Team Chat.</div>
          </div>
          <div class="header-actions">
            <button class="btn btn-secondary btn-sm" id="comm-log-call"><i data-lucide="phone-call"></i>Log Call / Note</button>
            <button class="btn btn-primary btn-sm" id="comm-new-tpl"><i data-lucide="file-plus"></i>New Email Template</button>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${tab === 'email' ? 'active' : ''}" data-ct="email">Email &amp; Templates</button>
          <button class="tab-btn ${tab === 'messaging' ? 'active' : ''}" data-ct="messaging">WhatsApp &amp; SMS</button>
          <button class="tab-btn ${tab === 'logs' ? 'active' : ''}" data-ct="logs">Communication History (${logs.length})</button>
          <button class="tab-btn ${tab === 'chat' ? 'active' : ''}" data-ct="chat">Team Chat (${rooms.length})</button>
        </div>

        <div id="comm-tab-body"></div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('[data-ct]').forEach((b) => { b.onclick = () => { tab = b.dataset.ct; render(container); }; });
      document.getElementById('comm-log-call').onclick = openCallModal;
      document.getElementById('comm-new-tpl').onclick = openTemplateModal;

      const body = document.getElementById('comm-tab-body');
      if (tab === 'email') renderEmailTab(body, templates, emails);
      else if (tab === 'messaging') renderMessagingTab(body);
      else if (tab === 'logs') renderLogsTab(body, logs);
      else renderChatTab(body, rooms);
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'Failed to load communications', err.message);
    }
  }

  function renderEmailTab(body, templates, emails) {
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3>Compose &amp; Send Email</h3></div>
          <div class="card-body">
            <form id="send-email-form">
              <div class="form-group"><label class="form-label">Use Template</label>
                <select class="form-select" id="email-tpl-select">
                  <option value="">Blank Email</option>
                  ${templates.map((t) => `<option value="${t.id}" data-subj="${esc(t.subject)}" data-body="${esc(t.body_html)}">${esc(t.name)}</option>`).join('')}
                </select>
              </div>
              <div class="form-group"><label class="form-label">Recipient Email *</label><input class="form-input" type="email" name="to_email" required placeholder="customer@company.com" /></div>
              <div class="form-group"><label class="form-label">Subject *</label><input class="form-input" id="email-subj" name="subject" required /></div>
              <div class="form-group"><label class="form-label">Message Body *</label><textarea class="form-textarea" id="email-body" name="body" rows="5" required></textarea></div>
              <button class="btn btn-primary" type="submit">Send Email via SMTP</button>
            </form>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3>Sent Email History &amp; Open Tracking</h3></div>
          <div class="table-wrap">
            ${emails.length ? `<table class="data-table">
              <thead><tr><th>To</th><th>Subject</th><th>Status</th><th>Opens</th><th>Sent</th></tr></thead>
              <tbody>
                ${emails.map((e) => `<tr><td>${esc(e.to_email)}</td><td>${esc(e.subject)}</td><td>${badge(e.status)}</td><td>${e.open_count}</td><td>${formatDateTime(e.sent_at)}</td></tr>`).join('')}
              </tbody>
            </table>` : Meridian.ui.emptyState('mail', 'No emails sent yet', 'Compose an email on the left to dispatch and track delivery.')}
          </div>
        </div>
      </div>
    `;
    document.getElementById('email-tpl-select').onchange = (e) => {
      const opt = e.target.selectedOptions[0];
      if (opt && opt.value) {
        document.getElementById('email-subj').value = opt.dataset.subj || '';
        document.getElementById('email-body').value = (opt.dataset.body || '').replace(/<[^>]+>/g, '');
      }
    };
    document.getElementById('send-email-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Meridian.api.post('/api/communications/send-email/', Meridian.ui.serializeForm(e.target));
        Meridian.ui.toast('Email dispatched and logged.', 'success');
        render(lastContainer);
      } catch (err) {
        Meridian.ui.toast(err.message, 'error');
      }
    };
  }

  function renderMessagingTab(body) {
    body.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3>WhatsApp Business API</h3><span class="badge badge-info">Meta Graph API</span></div>
          <div class="card-body">
            <p style="font-size:12.5px;color:var(--text-secondary);margin-top:0;">Requires official WhatsApp Cloud API credentials configured in Settings &rarr; Integrations or environment variables.</p>
            <form id="wa-form">
              <div class="form-group"><label class="form-label">Recipient Phone (E.164) *</label><input class="form-input" name="to_phone" required placeholder="+14155551234" /></div>
              <div class="form-group"><label class="form-label">Message *</label><textarea class="form-textarea" name="message" required></textarea></div>
              <button class="btn btn-primary" type="submit">Send WhatsApp Message</button>
            </form>
          </div>
        </div>
        <div class="card">
          <div class="card-header"><h3>Twilio SMS Gateway</h3><span class="badge badge-info">Twilio REST API</span></div>
          <div class="card-body">
            <p style="font-size:12.5px;color:var(--text-secondary);margin-top:0;">Requires Twilio Account SID, Auth Token, and From Number configured in Settings &rarr; Integrations.</p>
            <form id="sms-form">
              <div class="form-group"><label class="form-label">Recipient Phone *</label><input class="form-input" name="to_phone" required placeholder="+14155551234" /></div>
              <div class="form-group"><label class="form-label">SMS Content *</label><textarea class="form-textarea" name="message" required></textarea></div>
              <button class="btn btn-primary" type="submit">Send SMS</button>
            </form>
          </div>
        </div>
      </div>
    `;
    document.getElementById('wa-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Meridian.api.post('/api/communications/send-whatsapp/', Meridian.ui.serializeForm(e.target));
        Meridian.ui.toast('WhatsApp message sent via Meta API.', 'success');
      } catch (err) {
        Meridian.ui.toast(err.message, 'warning', 'WhatsApp API');
      }
    };
    document.getElementById('sms-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await Meridian.api.post('/api/communications/send-sms/', Meridian.ui.serializeForm(e.target));
        Meridian.ui.toast('SMS sent via Twilio API.', 'success');
      } catch (err) {
        Meridian.ui.toast(err.message, 'warning', 'Twilio SMS');
      }
    };
  }

  function renderLogsTab(body, logs) {
    const { esc, badge, formatDateTime } = Meridian.ui;
    body.innerHTML = `<div class="card"><div class="table-wrap">
      ${logs.length ? `<table class="data-table">
        <thead><tr><th>Channel</th><th>Direction</th><th>Subject / Outcome</th><th>Recipient</th><th>Logged By</th><th>Date</th></tr></thead>
        <tbody>
          ${logs.map((l) => `<tr><td>${badge(l.channel, 'primary')}</td><td>${badge(l.direction, 'muted')}</td><td><strong>${esc(l.subject || l.channel)}</strong><div style="font-size:12px;color:var(--text-secondary);">${esc(l.content.slice(0, 110))}</div></td><td>${esc(l.recipient_address || l.customer_name || '—')}</td><td>${esc(l.author_name)}</td><td>${formatDateTime(l.created_at)}</td></tr>`).join('')}
        </tbody>
      </table>` : Meridian.ui.emptyState('messages-square', 'No communication logs yet', 'Log calls, emails, or meeting notes to view history.')}
    </div></div>`;
  }

  async function renderChatTab(body, rooms) {
    const { esc, formatDateTime } = Meridian.ui;
    body.innerHTML = `
      <div class="grid-12" style="grid-template-columns:260px 1fr;">
        <div class="card">
          <div class="card-header"><h3>Channels</h3><button class="btn btn-primary btn-sm" id="new-room-btn">+ Room</button></div>
          <div class="card-body" style="padding:8px;">
            ${rooms.map((r) => `
              <div class="nav-item ${r.id === activeRoomId ? 'active' : ''}" onclick="Meridian.modules.communications.selectRoom('${r.id}')">
                <span># ${esc(r.name)}</span>
              </div>
            `).join('')}
          </div>
        </div>
        <div class="card" style="display:flex;flex-direction:column;height:500px;">
          <div class="card-header"><h3 id="chat-room-title">Team Chat</h3><span class="badge badge-success">WebSocket Live</span></div>
          <div class="card-body" id="chat-messages" style="flex:1;overflow-y:auto;"></div>
          <form id="chat-send-form" style="padding:12px;border-top:1px solid var(--border);display:flex;gap:8px;">
            <input class="form-input" id="chat-input" placeholder="Message team..." autocomplete="off" />
            <button class="btn btn-primary" type="submit">Send</button>
          </form>
        </div>
      </div>
    `;
    document.getElementById('new-room-btn').onclick = async () => {
      Meridian.ui.openModal({
        title: 'Create Team Chat Channel',
        body: `<form id="room-form"><div class="form-group"><label class="form-label">Channel Name *</label><input class="form-input" name="name" required /></div><div class="form-group"><label class="form-label">Description</label><input class="form-input" name="description" /></div></form>`,
        footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-room">Create</button>`,
      });
      document.getElementById('save-room').onclick = async () => {
        const f = document.getElementById('room-form');
        if (!f.reportValidity()) return;
        const r = await Meridian.api.post('/api/communications/chat-rooms/', Meridian.ui.serializeForm(f));
        activeRoomId = r.id;
        Meridian.ui.closeModal();
        render(lastContainer);
      };
    };

    if (activeRoomId) {
      const room = rooms.find((r) => r.id === activeRoomId);
      if (room) document.getElementById('chat-room-title').textContent = '# ' + room.name;
      const msgs = await Meridian.api.get(`/api/communications/chat-rooms/${activeRoomId}/messages/`);
      const box = document.getElementById('chat-messages');
      const appendMsg = (m) => {
        const el = document.createElement('div');
        el.style.cssText = 'padding:9px 12px;border:1px solid var(--border);border-radius:10px;margin-bottom:8px;background:var(--bg-surface-2);';
        el.innerHTML = `<div style="display:flex;justify-content:space-between;font-size:12px;"><strong style="color:var(--accent);">${esc(m.sender_name || 'User')}</strong><span style="color:var(--text-muted);">${formatDateTime(m.created_at)}</span></div><div style="margin-top:3px;font-size:13.5px;">${esc(m.content)}</div>`;
        box.appendChild(el);
        box.scrollTop = box.scrollHeight;
      };
      box.innerHTML = '';
      msgs.forEach(appendMsg);
      Meridian.ws.connectChat(activeRoomId, appendMsg);

      document.getElementById('chat-send-form').onsubmit = async (e) => {
        e.preventDefault();
        const input = document.getElementById('chat-input');
        const text = input.value.trim();
        if (!text) return;
        input.value = '';
        await Meridian.api.post(`/api/communications/chat-rooms/${activeRoomId}/messages/`, { content: text });
        const refreshed = await Meridian.api.get(`/api/communications/chat-rooms/${activeRoomId}/messages/`);
        box.innerHTML = '';
        refreshed.forEach(appendMsg);
      };
    }
  }

  function selectRoom(id) { activeRoomId = id; render(lastContainer); }

  function openCallModal() {
    Meridian.ui.openModal({
      title: 'Log Call / Meeting Note',
      body: `<form id="call-form" class="form-grid">
        <div class="form-group"><label class="form-label">Channel</label><select class="form-select" name="channel"><option value="call">Phone Call</option><option value="meeting_note">Meeting Note</option><option value="email">Email</option></select></div>
        <div class="form-group"><label class="form-label">Direction</label><select class="form-select" name="direction"><option value="outbound">Outbound</option><option value="inbound">Inbound</option></select></div>
        <div class="form-group full"><label class="form-label">Subject *</label><input class="form-input" name="subject" required /></div>
        <div class="form-group"><label class="form-label">Recipient / Phone</label><input class="form-input" name="recipient_address" /></div>
        <div class="form-group"><label class="form-label">Outcome</label><input class="form-input" name="call_outcome" placeholder="Interested / Voicemail" /></div>
        <div class="form-group full"><label class="form-label">Notes *</label><textarea class="form-textarea" name="content" required></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-call">Save Log</button>`,
    });
    document.getElementById('save-call').onclick = async () => {
      const f = document.getElementById('call-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/communications/logs/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Communication logged.', 'success');
      render(lastContainer);
    };
  }

  function openTemplateModal() {
    Meridian.ui.openModal({
      title: 'Create Email Template',
      body: `<form id="tpl-form">
        <div class="form-group"><label class="form-label">Template Name *</label><input class="form-input" name="name" required /></div>
        <div class="form-group"><label class="form-label">Category</label><select class="form-select" name="category"><option value="sales">Sales</option><option value="onboarding">Onboarding</option><option value="support">Support</option><option value="marketing">Marketing</option></select></div>
        <div class="form-group"><label class="form-label">Subject *</label><input class="form-input" name="subject" required /></div>
        <div class="form-group"><label class="form-label">Body HTML / Text *</label><textarea class="form-textarea" name="body_html" required></textarea></div>
      </form>`,
      footer: `<button class="btn btn-secondary" onclick="Meridian.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-tpl">Save Template</button>`,
    });
    document.getElementById('save-tpl').onclick = async () => {
      const f = document.getElementById('tpl-form');
      if (!f.reportValidity()) return;
      await Meridian.api.post('/api/communications/templates/', Meridian.ui.serializeForm(f));
      Meridian.ui.closeModal();
      Meridian.ui.toast('Email template created.', 'success');
      render(lastContainer);
    };
  }

  return { render, selectRoom };
})();
