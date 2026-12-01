// AIRA — Streak Tracker & Achievements Controller
(function () {
  let heatmapYear = new Date().getFullYear();

  async function loadStreaksPage() {
    const user = window.getCurrentUser ? window.getCurrentUser() : null;
    const uidParam = user && user.id ? `?user_id=${encodeURIComponent(user.id)}` : '';
    try {
      const st = await api.get(`/api/dashboard/streaks${uidParam}`);
      renderStreakOverview(st);
      await loadHeatmapYear(heatmapYear, uidParam);
    } catch (err) {
      console.error('Failed to load streaks page:', err);
      if (typeof showToast === 'function') showToast('Failed to load streak data', 'error');
    }
  }

  function renderStreakOverview(st) {
    document.getElementById('st-current-big').textContent = `${st.current_streak} Day${st.current_streak === 1 ? '' : 's'}`;
    document.getElementById('st-best').textContent = `${st.best_streak} Days`;
    document.getElementById('st-total-days').textContent = `${st.total_active_days} Days`;
    document.getElementById('st-last-active').textContent = st.last_active_date || 'Never';
    document.getElementById('st-monthly-pct').textContent = `${st.monthly_pct ?? 0}%`;

    const pill = document.getElementById('st-today-pill');
    if (st.is_active_today) {
      pill.innerHTML = '<span style="color:var(--success); font-weight:700;"><i class="fa-solid fa-circle-check"></i> Today: Completed</span>';
    } else {
      pill.innerHTML = '<span style="color:var(--warning); font-weight:700;"><i class="fa-regular fa-clock"></i> Today: Not Completed Yet</span>';
    }

    // Weekly tracker
    document.getElementById('st-weekly-summary').textContent = `${st.weekly_active_days} / ${st.weekly_goal} Days (${st.weekly_pct}%)`;
    document.getElementById('st-weekly-bar').style.width = `${st.weekly_pct}%`;
    const weekRow = document.getElementById('st-week-row');
    weekRow.innerHTML = (st.weekly_tracker || []).map(w => `
      <div onclick="inspectDay('${w.date}')" style="cursor:pointer; text-align:center; padding:10px 4px; border-radius:12px; border:1px solid ${w.is_today ? 'var(--cyan-400)' : 'var(--border)'}; background:${w.active ? 'rgba(139,92,246,0.2)' : 'rgba(255,255,255,0.03)'};">
        <div style="font-size:0.72rem; font-weight:700; color:var(--text-muted); margin-bottom:6px;">${w.day.toUpperCase()}</div>
        <div style="font-size:1.1rem; color:${w.active ? 'var(--cyan-400)' : 'var(--text-dim)'};">
          <i class="fa-solid ${w.active ? 'fa-fire' : 'fa-minus'}"></i>
        </div>
      </div>
    `).join('');

    // Achievements
    const achGrid = document.getElementById('st-achievements-grid');
    achGrid.innerHTML = (st.achievements || []).map(a => `
      <div class="kpi-card" style="align-items:center; text-align:center; padding:18px; border-color:${a.unlocked ? 'rgba(34,211,238,0.45)' : 'var(--border)'}; opacity:${a.unlocked ? '1' : '0.6'};">
        <div style="font-size:1.7rem; margin-bottom:6px; color:${a.unlocked ? 'var(--cyan-400)' : 'var(--text-dim)'};"><i class="fa-solid ${a.icon}"></i></div>
        <strong style="font-size:0.95rem;">${a.title}</strong>
        <span style="font-size:0.76rem; color:var(--text-muted);">${a.days} Day${a.days === 1 ? '' : 's'}</span>
        <span style="font-size:0.74rem; margin-top:6px; color:${a.unlocked ? 'var(--success)' : 'var(--text-dim)'}; font-weight:600;">
          ${a.unlocked ? `<i class="fa-solid fa-check"></i> Unlocked (${a.unlocked_at || ''})` : 'Locked'}
        </span>
      </div>
    `).join('');

    // Populate settings form
    const cfg = st.settings || {};
    const qtypes = new Set(cfg.qualifying_activity_types || ['tasks', 'study_sessions', 'habits']);
    document.querySelectorAll('input[name="qtype"]').forEach(cb => { cb.checked = qtypes.has(cb.value); });
    document.getElementById('st-set-goal').value = cfg.weekly_goal || 5;
    document.getElementById('st-set-tz').value = cfg.timezone || 'Asia/Kolkata';
    document.getElementById('st-set-rem').checked = cfg.reminder_enabled !== false;
    document.getElementById('st-set-rem-time').value = cfg.reminder_time || '20:00';
  }

  async function loadHeatmapYear(year, uidParam = '') {
    document.getElementById('hm-year-label').textContent = year;
    const sep = uidParam ? '&' : '?';
    const hm = await api.get(`/api/dashboard/streaks/heatmap${uidParam}${sep}year=${year}`);
    const grid = document.getElementById('st-yearly-heatmap');
    const colors = ['rgba(255,255,255,0.05)', '#2E1065', '#5B21B6', '#7C3AED', '#22D3EE'];
    grid.innerHTML = (hm.days || []).map(d => `
      <div onclick="inspectDay('${d.date}')" title="${d.date}: ${d.count} qualifying activit${d.count === 1 ? 'y' : 'ies'}"
           style="width:13px; height:13px; border-radius:3px; cursor:pointer; background:${colors[d.level] || colors[0]}; border:${d.is_today ? '1.5px solid #22D3EE' : '1px solid rgba(255,255,255,0.04)'};"></div>
    `).join('');
  }

  window.inspectDay = async function (dateStr) {
    const box = document.getElementById('st-day-inspector');
    box.textContent = `Loading activity for ${dateStr}...`;
    try {
      const d = await api.get(`/api/dashboard/streaks/day/${dateStr}`);
      const parts = [];
      if (d.tasks.length) parts.push(`<strong>Tasks (${d.tasks.length}):</strong> ${d.tasks.map(t => t.title).join(', ')}`);
      if (d.study_sessions.length) parts.push(`<strong>Study Sessions (${d.study_sessions.length}):</strong> ${d.study_sessions.map(s => `${s.duration_minutes}m`).join(', ')}`);
      if (d.habits.length) parts.push(`<strong>Habits (${d.habits.length}):</strong> ${d.habits.map(h => h.title).join(', ')}`);
      box.innerHTML = parts.length
        ? `<div style="font-weight:700; color:#fff; margin-bottom:4px;">${dateStr}</div>${parts.join('<br>')}`
        : `<strong style="color:#fff;">${dateStr}:</strong> No completed qualifying activities recorded.`;
    } catch (e) {
      box.textContent = 'Failed to load day breakdown.';
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('hm-prev-year')?.addEventListener('click', () => { heatmapYear--; loadHeatmapYear(heatmapYear); });
    document.getElementById('hm-next-year')?.addEventListener('click', () => { heatmapYear++; loadHeatmapYear(heatmapYear); });
    document.getElementById('streak-settings-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const user = window.getCurrentUser ? window.getCurrentUser() : null;
      const qtypes = Array.from(document.querySelectorAll('input[name="qtype"]:checked')).map(c => c.value);
      try {
        const updated = await api.put('/api/dashboard/streaks/settings', {
          qualifying_activity_types: qtypes,
          weekly_goal: parseInt(document.getElementById('st-set-goal').value || '5', 10),
          timezone: document.getElementById('st-set-tz').value,
          reminder_enabled: document.getElementById('st-set-rem').checked,
          reminder_time: document.getElementById('st-set-rem-time').value,
          user_id: user && user.id ? user.id : null
        });
        renderStreakOverview(updated);
        await loadHeatmapYear(heatmapYear);
        if (typeof showToast === 'function') showToast('Streak settings saved & recalculated!', 'success');
      } catch (err) {
        if (typeof showToast === 'function') showToast('Failed to save streak settings', 'error');
      }
    });

    loadStreaksPage();
  });
})();
