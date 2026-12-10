/* Meridian CRM — Theme-Aware Chart.js Wrapper */
window.Meridian = window.Meridian || {};

Meridian.charts = (function () {
  const instances = {};

  function destroyAll() {
    Object.values(instances).forEach((c) => {
      try { c.destroy(); } catch (_) {}
    });
    Object.keys(instances).forEach((k) => delete instances[k]);
  }

  function getColors() {
    const cs = getComputedStyle(document.documentElement);
    return {
      accent: cs.getPropertyValue('--accent').trim() || '#6366f1',
      text: cs.getPropertyValue('--text-secondary').trim() || '#94a3b8',
      grid: cs.getPropertyValue('--border').trim() || 'rgba(148,163,184,0.12)',
      palette: ['#6366f1', '#06b6d4', '#10b981', '#f59e0b', '#f43f5e', '#8b5cf6', '#3b82f6'],
    };
  }

  function render(canvasId, config) {
    if (!window.Chart) return null;
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;
    if (instances[canvasId]) {
      try { instances[canvasId].destroy(); } catch (_) {}
    }
    const c = getColors();
    const baseOptions = {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 550, easing: 'easeOutQuart' },
      plugins: {
        legend: {
          labels: { color: c.text, boxWidth: 11, font: { family: 'Plus Jakarta Sans', size: 12 } },
        },
        tooltip: {
          backgroundColor: 'rgba(15, 23, 42, 0.94)',
          titleColor: '#f8fafc',
          bodyColor: '#e2e8f0',
          padding: 10,
          cornerRadius: 8,
        },
      },
    };
    if (config.type !== 'doughnut' && config.type !== 'pie') {
      baseOptions.scales = {
        x: { ticks: { color: c.text, font: { size: 11 } }, grid: { display: false } },
        y: { ticks: { color: c.text, font: { size: 11 } }, grid: { color: c.grid } },
      };
    }

    const merged = {
      ...config,
      options: Object.assign({}, baseOptions, config.options || {}),
    };
    instances[canvasId] = new Chart(canvas.getContext('2d'), merged);
    return instances[canvasId];
  }

  return { render, destroyAll, getColors };
})();
