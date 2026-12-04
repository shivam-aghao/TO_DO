/**
 * AIRA — Weekly Review Controller
 * Computes real 7-day metrics, week-over-week delta, Midnight Steel charts, and saved weekly reflections.
 */
(function () {
  let chartInstance = null;
  let currentReport = null;

  document.addEventListener('DOMContentLoaded', () => {
    const picker = document.getElementById('wr-week-picker');
    if (picker) {
      const now = new Date();
      picker.value = toIsoWeek(now);
      picker.addEventListener('change', () => loadWeeklyReview(picker.value));
    }
    document.getElementById('wr-refresh-btn')?.addEventListener('click', () => loadWeeklyReview(picker?.value));
    document.getElementById('wr-save-btn')?.addEventListener('click', () => {
      document.getElementById('wr-reflection-form')?.requestSubmit();
    });
    document.getElementById('wr-reflection-form')?.addEventListener('submit', saveReport);
    loadWeeklyReview(picker?.value);
  });

  function toIsoWeek(d) {
    const tmp = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    tmp.setUTCDate(tmp.getUTCDate() + 4 - (tmp.getUTCDay() || 7));
    const yearStart = new Date(Date.UTC(tmp.getUTCFullYear(), 0, 1));
    const wk = Math.ceil((((tmp - yearStart) / 86400000) + 1) / 7);
    return `${tmp.getUTCFullYear()}-W${String(wk).padStart(2, '0')}`;
  }

  function esc(str) {
    return String(str || '').replace(/[&<>"']/g, s => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[s]));
  }

  async function loadWeeklyReview(weekVal = '') {
    try {
      const qs = weekVal ? `?week=${encodeURIComponent(weekVal)}` : '';
      const data = await api.get(`/api/daily/weekly-review${qs}`);
      currentReport = data;
      renderKPIs(data);
      renderInsights(data);
      renderChart(data.daily_breakdown || []);
      renderPriorities(data.upcoming_priorities || []);
      renderSavedHistory(data.saved_reports || []);

      if (data.current_saved) {
        const w = document.getElementById('wr-wins');
        const im = document.getElementById('wr-improve');
        const nf = document.getElementById('wr-next-focus');
        if (w) w.value = data.current_saved.wins || '';
        if (im) im.value = data.current_saved.improvements || '';
        if (nf) nf.value = data.current_saved.next_week_focus || '';
      }
    } catch (err) {
      if (window.showToast) showToast('Failed to load weekly review', 'error');
    }
  }

  function renderKPIs(d) {
    const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    set('wr-range-subtitle', `${d.week_start} to ${d.week_end}`);
    set('wr-tasks-done', d.tasks_completed ?? 0);
    set('wr-tasks-missed', `${d.tasks_missed ?? 0} missed / incomplete`);
    set('wr-study-hours', `${d.study_hours ?? 0}h`);
    set('wr-focus-sessions', `${d.focus_sessions ?? 0} focus sessions`);
    set('wr-lectures-done', d.lectures_completed ?? 0);

    const cmp = d.comparison || {};
    const sign = (n) => (n > 0 ? `+${n}` : `${n}`);
    set('wr-wow-diff', `vs last week: ${sign(cmp.tasks_delta || 0)} tasks, ${sign(cmp.study_hours_delta || 0)}h`);
    set('wr-habit-pct', `${d.habit_consistency_pct ?? 0}%`);
    set('wr-goals-achieved', `${d.goals_achieved ?? 0} goals achieved`);
  }

  function renderInsights(d) {
    const box = document.getElementById('wr-insights-body');
    if (!box) return;
    const best = d.best_productive_day
      ? `<strong>Best Productive Day:</strong> ${esc(d.best_productive_day.label)} (${esc(d.best_productive_day.date)}) — ${d.best_productive_day.tasks_completed} tasks, ${d.best_productive_day.study_minutes}m focus, ${d.best_productive_day.lectures_completed} lectures`
      : '<strong>Best Productive Day:</strong> No completed activities logged this week yet.';
    const imps = (d.areas_needing_improvement || []).map(x => `<li>${esc(x)}</li>`).join('');
    const sugs = (d.suggestions_next_week || []).map(x => `<li>${esc(x)}</li>`).join('');
    box.innerHTML = `
      <div>${best}</div>
      <div><strong>Areas Needing Improvement:</strong><ul style="margin:4px 0 0 18px;">${imps}</ul></div>
      <div><strong>Suggestions for Next Week:</strong><ul style="margin:4px 0 0 18px;">${sugs}</ul></div>
    `;
  }

  function renderChart(days) {
    const canvas = document.getElementById('wr-daily-chart');
    if (!canvas || typeof Chart === 'undefined') return;
    if (chartInstance) chartInstance.destroy();
    chartInstance = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: days.map(d => d.label),
        datasets: [
          {
            label: 'Tasks Done',
            data: days.map(d => d.tasks_completed),
            backgroundColor: '#22D3EE',
            borderRadius: 4,
          },
          {
            label: 'Focus Hours',
            data: days.map(d => Math.round((d.study_minutes / 60) * 10) / 10),
            backgroundColor: '#8B5CF6',
            borderRadius: 4,
          },
          {
            label: 'Lectures',
            data: days.map(d => d.lectures_completed),
            backgroundColor: '#A78BFA',
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { labels: { color: '#F8FAFC', font: { family: 'Inter', size: 11 } } } },
        scales: {
          x: { grid: { color: 'rgba(139, 92, 246, 0.14)' }, ticks: { color: '#A1A1AA' } },
          y: { grid: { color: 'rgba(139, 92, 246, 0.14)' }, ticks: { color: '#A1A1AA', beginAtZero: true } },
        },
      },
    });
  }

  function renderPriorities(items) {
    const el = document.getElementById('wr-priorities-list');
    if (!el) return;
    if (!items.length) {
      el.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">No urgent upcoming priorities.</div>';
      return;
    }
    el.innerHTML = items.map(it => `
      <a href="${esc(it.href)}" style="display:flex; justify-content:space-between; align-items:center; padding:9px 12px; border-radius:10px; background:rgba(17,22,42,0.78); border:1px solid var(--border); text-decoration:none; color:var(--text-primary);">
        <div>
          <div style="font-size:0.86rem; font-weight:600;">${esc(it.title)}</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${esc(it.meta)}</div>
        </div>
        <span class="badge-subject">${esc(it.type)}</span>
      </a>
    `).join('');
  }

  function renderSavedHistory(reports) {
    const el = document.getElementById('wr-history-list');
    if (!el) return;
    if (!reports.length) {
      el.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">No saved weekly reports yet. Save your first report above!</div>';
      return;
    }
    el.innerHTML = reports.map(r => `
      <div style="padding:10px 12px; border-radius:10px; background:rgba(17,22,42,0.78); border:1px solid var(--border); display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px;">
        <div>
          <strong style="color:var(--text-primary); font-size:0.88rem;">${esc(r.week_start)} to ${esc(r.week_end)}</strong>
          <div style="font-size:0.78rem; color:var(--text-muted); margin-top:2px;">${r.tasks_completed} tasks • ${r.study_hours}h study • ${r.lectures_completed} lectures • ${r.habit_consistency_pct}% habits</div>
          ${r.next_week_focus ? `<div style="font-size:0.78rem; color:var(--ms-silver); margin-top:3px;">Next Focus: ${esc(r.next_week_focus)}</div>` : ''}
        </div>
      </div>
    `).join('');
  }

  async function saveReport(e) {
    e.preventDefault();
    if (!currentReport) return;
    try {
      await api.post('/api/daily/weekly-review', {
        week_start: currentReport.week_start,
        week_end: currentReport.week_end,
        wins: document.getElementById('wr-wins')?.value || '',
        improvements: document.getElementById('wr-improve')?.value || '',
        next_week_focus: document.getElementById('wr-next-focus')?.value || '',
      });
      if (window.showToast) showToast('Weekly report saved!', 'success');
      loadWeeklyReview(document.getElementById('wr-week-picker')?.value);
    } catch (err) {
      if (window.showToast) showToast(err.message || 'Failed to save weekly report', 'error');
    }
  }
})();
