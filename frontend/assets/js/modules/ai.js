/* Meridian CRM — AI Assistant & Intelligence Hub (Verified Data vs AI Separation) */
window.Meridian = window.Meridian || {};
Meridian.modules = Meridian.modules || {};

Meridian.modules.ai = (function () {
  const messages = [];

  const QUICK_PROMPTS = [
    'Show my highest-value customers',
    'Which leads need follow-up today?',
    "Predict this month's sales",
    'Show deals likely to close this week',
    'Identify inactive customers',
    'Generate a professional follow-up email',
  ];

  async function render(container) {
    container.innerHTML = Meridian.ui.skeletonPage();
    try {
      const intel = await Meridian.api.get('/api/ai/intelligence/');
      const status = intel.ai_provider_status;
      const { esc, money, badge } = Meridian.ui;

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h1>AI CRM Assistant &amp; Intelligence</h1>
            <div class="page-subtitle">Permission-scoped enterprise intelligence with transparent separation between verified DB records and AI outputs.</div>
          </div>
          <div class="header-actions">
            <span class="badge ${status.configured ? 'badge-success' : 'badge-warning'}">${status.configured ? `AI Active: ${esc(status.provider)}` : 'External AI Provider: Not Configured'}</span>
            <a href="#settings/integrations" class="btn btn-secondary btn-sm"><i data-lucide="key-round"></i>Configure AI Provider</a>
          </div>
        </div>

        ${!status.configured ? `
          <div class="card" style="margin-bottom:18px;border-color:var(--warning);background:var(--warning-soft);">
            <div class="card-body" style="padding:13px 18px;display:flex;align-items:center;justify-content:space-between;gap:14px;">
              <div style="font-size:13px;"><strong>AI Provider Notice:</strong> ${esc(status.message)}</div>
              <a href="#settings/integrations" class="btn btn-secondary btn-sm">Setup Provider</a>
            </div>
          </div>
        ` : ''}

        <div class="grid-12">
          <!-- Conversational CRM Assistant -->
          <div class="card" style="display:flex;flex-direction:column;">
            <div class="card-header">
              <h3>Conversational CRM Assistant</h3>
              <span class="badge badge-primary">RBAC &amp; Tenant Scoped</span>
            </div>
            <div style="padding:10px 16px;border-bottom:1px solid var(--border);display:flex;flex-wrap:wrap;gap:6px;">
              ${QUICK_PROMPTS.map((q) => `<button class="btn btn-secondary btn-sm ai-chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')}
            </div>
            <div class="ai-chat-box" id="ai-chat-box">
              ${messages.length ? messages.map(renderMessageHtml).join('') : `
                <div class="ai-msg assistant">
                  <div style="margin-bottom:6px;"><span class="ai-tag-verified">Verified CRM Access Active</span></div>
                  <div style="font-size:13.5px;">Ask me about your customers, leads, revenue forecast, churn risks, or email drafts. I query live database records strictly within your authorized role and company scope.</div>
                </div>
              `}
            </div>
            <form id="ai-chat-form" style="padding:14px 16px;border-top:1px solid var(--border);display:flex;gap:8px;">
              <input class="form-input" id="ai-prompt-input" placeholder="Ask about your customers, deals, pipeline, or request an email draft..." required autocomplete="off" />
              <button class="btn btn-primary" type="submit" id="ai-send-btn"><i data-lucide="sparkles"></i>Ask</button>
            </form>
          </div>

          <!-- Deterministic Intelligence Side Panel -->
          <div style="display:flex;flex-direction:column;gap:16px;">
            <div class="card">
              <div class="card-header"><h3>Weighted Sales Forecast</h3><span class="ai-tag-verified">Verified DB</span></div>
              <div class="card-body">
                <div style="font-size:12px;color:var(--text-muted);">Won Revenue (Verified)</div>
                <div class="font-display" style="font-size:24px;font-weight:700;color:var(--success);margin-bottom:10px;">${money(intel.sales_forecast_telemetry.verified_won)}</div>
                <div style="font-size:12px;color:var(--text-muted);">Deterministic Weighted Open Pipeline</div>
                <div class="font-display" style="font-size:22px;font-weight:700;color:var(--accent);">${money(intel.sales_forecast_telemetry.weighted_estimate)}</div>
                <small style="color:var(--text-muted);">Unweighted open pipeline: ${money(intel.sales_forecast_telemetry.open_unweighted)}</small>
              </div>
            </div>

            <div class="card">
              <div class="card-header"><h3>Lead Priority Ranking</h3><span class="badge badge-muted">Scoring Engine</span></div>
              <div class="card-body" style="padding:10px 16px;">
                ${intel.lead_priority_ranking.slice(0, 5).map((l) => `
                  <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);font-size:13px;">
                    <div><strong>${esc(l.name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">${esc(l.company || l.recommendation)}</div></div>
                    <span class="badge badge-primary">${l.score}/100</span>
                  </div>
                `).join('')}
              </div>
            </div>

            <div class="card">
              <div class="card-header"><h3>Churn Risk Watchlist</h3><span class="badge badge-danger">Retention</span></div>
              <div class="card-body" style="padding:10px 16px;">
                ${intel.customer_churn_watchlist.slice(0, 5).map((c) => `
                  <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border);font-size:13px;">
                    <div><strong>${esc(c.name)}</strong><div style="font-size:11.5px;color:var(--text-muted);">Health: ${c.health_score}/100 &bull; ${money(c.lifetime_value)}</div></div>
                    ${badge(c.churn_risk)}
                  </div>
                `).join('')}
              </div>
            </div>
          </div>
        </div>
      `;

      Meridian.ui.icons();
      document.querySelectorAll('.ai-chip').forEach((btn) => {
        btn.onclick = () => sendPrompt(btn.dataset.q);
      });
      document.getElementById('ai-chat-form').onsubmit = (e) => {
        e.preventDefault();
        const input = document.getElementById('ai-prompt-input');
        const q = input.value.trim();
        if (!q) return;
        input.value = '';
        sendPrompt(q);
      };
    } catch (err) {
      container.innerHTML = Meridian.ui.emptyState('alert-triangle', 'AI Hub error', err.message);
    }
  }

  function renderMessageHtml(m) {
    const { esc } = Meridian.ui;
    if (m.role === 'user') {
      return `<div class="ai-msg user">${esc(m.text)}</div>`;
    }
    const r = m.payload;
    const vd = r.verified_crm_data || {};
    const rows = vd.verified_records || [];
    return `
      <div class="ai-msg assistant">
        <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
          <span class="ai-tag-verified">Verified CRM Database Data</span>
          ${r.ai_configured && r.ai_generated_response ? `<span class="ai-tag-prediction">AI-Generated Analysis (${esc(r.ai_provider)})</span>` : `<span class="badge badge-warning">LLM Unconfigured — Verified Query Only</span>`}
        </div>
        <div style="font-size:13.5px;margin-bottom:10px;"><strong>${esc(vd.summary || '')}</strong></div>
        ${rows.length ? `
          <div class="table-wrap" style="margin-bottom:10px;border:1px solid var(--border);border-radius:10px;">
            <table class="data-table" style="font-size:12.5px;">
              <thead><tr>${Object.keys(rows[0]).filter((k) => k !== 'id').map((k) => `<th>${esc(k.replace(/_/g, ' '))}</th>`).join('')}</tr></thead>
              <tbody>
                ${rows.slice(0, 6).map((row) => `<tr>${Object.entries(row).filter(([k]) => k !== 'id').map(([, v]) => `<td>${esc(v ?? '—')}</td>`).join('')}</tr>`).join('')}
              </tbody>
            </table>
          </div>
        ` : ''}
        ${r.ai_generated_response ? `
          <div style="padding:11px 13px;border-radius:10px;border:1px solid var(--warning);background:var(--warning-soft);white-space:pre-wrap;font-size:13px;margin-bottom:8px;">${esc(r.ai_generated_response)}</div>
        ` : ''}
        <div style="font-size:12px;color:var(--text-muted);">${esc(r.ai_notice || '')}</div>
      </div>
    `;
  }

  async function sendPrompt(prompt) {
    const box = document.getElementById('ai-chat-box');
    const btn = document.getElementById('ai-send-btn');
    messages.push({ role: 'user', text: prompt });
    box.innerHTML = messages.map(renderMessageHtml).join('') + `<div class="ai-msg assistant" id="ai-loading">Querying authorized CRM records...</div>`;
    box.scrollTop = box.scrollHeight;
    if (btn) btn.disabled = true;
    try {
      const resp = await Meridian.api.post('/api/ai/chat/', { prompt });
      messages.push({ role: 'assistant', payload: resp });
    } catch (err) {
      messages.push({ role: 'assistant', payload: { verified_crm_data: { summary: err.message }, ai_configured: false, ai_notice: 'Query failed.' } });
    } finally {
      if (btn) btn.disabled = false;
      box.innerHTML = messages.map(renderMessageHtml).join('');
      box.scrollTop = box.scrollHeight;
    }
  }

  return { render };
})();
