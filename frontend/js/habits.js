// AIRA — Habit Tracker Controller
(function () {
  const DAY_LABELS = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];

  async function loadHabits() {
    try {
      const res = await fetch('/api/habits');
      if (!res.ok) throw new Error('Failed to load habits');
      const habits = await res.json();
      const todayIso = new Date().toISOString().split('T')[0];

      // Update Habit Statistics Bar
      const total = habits.length;
      const doneToday = habits.filter(h => h.completed_today).length;
      const missedToday = Math.max(0, total - doneToday);
      const bestStreak = habits.reduce((mx, h) => Math.max(mx, h.best_streak || h.streak || 0), 0);
      const avgRate = total ? Math.round(habits.reduce((s, h) => s + (h.completion_rate || 0), 0) / total) : 0;

      document.getElementById('hab-stat-total').textContent = total;
      document.getElementById('hab-stat-done').textContent = doneToday;
      document.getElementById('hab-stat-missed').textContent = missedToday;
      document.getElementById('hab-stat-best').textContent = `${bestStreak}d`;
      document.getElementById('hab-stat-avg').textContent = `${avgRate}%`;

      const grid = document.getElementById('habits-grid');
      if (!habits.length) {
        grid.innerHTML = `<div class="glass-panel" style="grid-column:1/-1; text-align:center; padding:42px; color:var(--text-muted);">No habits created yet. Click <strong>New Habit</strong> to build your daily routine!</div>`;
        return;
      }

      grid.innerHTML = habits.map(h => {
        const missedDays = (h.week_status || []).filter(w => !w.done && w.date < todayIso).length;
        return `
        <div class="glass-panel habit-card">
          <div class="habit-top">
            <div class="habit-title-wrap">
              <div class="habit-icon"><i class="fa-solid ${h.icon || 'fa-check-double'}"></i></div>
              <div>
                <div class="habit-title">${h.title}</div>
                <div class="habit-meta">${h.category} • 🔥 ${h.streak}d streak (Best: ${h.best_streak || h.streak}d) • ${missedDays} missed</div>
              </div>
            </div>
            <button class="action-btn" onclick="deleteHabit('${h.id}')" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
          </div>
          <div style="margin: 2px 0 6px;">
            <div style="display:flex; justify-content:space-between; font-size:0.75rem; color:var(--text-muted); margin-bottom:4px;">
              <span>Weekly Progress</span><span>${h.completion_rate}%</span>
            </div>
            <div style="height:6px; border-radius:999px; background:rgba(255,255,255,0.08); overflow:hidden;">
              <div style="height:100%; width:${Math.min(100, h.completion_rate || 0)}%; background:var(--gradient-primary); border-radius:999px;"></div>
            </div>
          </div>
          <div class="habit-week-row">
            ${h.week_status.map((w, i) => `
              <button type="button" class="habit-day-btn ${w.done ? 'done' : ''}" style="${!w.done && w.date < todayIso ? 'border-color: rgba(239,68,68,0.4);' : ''}" onclick="toggleHabit('${h.id}', '${w.date}')">
                <span>${DAY_LABELS[i]}</span>
                <span class="habit-day-dot"><i class="fa-solid ${w.done ? 'fa-check' : (w.date < todayIso ? 'fa-xmark' : 'fa-minus')}"></i></span>
              </button>
            `).join('')}
          </div>
          <button type="button" class="btn ${h.completed_today ? 'btn-secondary' : 'btn-primary'}" style="width:100%;" onclick="toggleHabit('${h.id}')">
            <i class="fa-solid ${h.completed_today ? 'fa-check' : 'fa-bolt'}"></i>
            ${h.completed_today ? 'Completed Today' : 'Mark Done Today'}
          </button>
        </div>
      `;
      }).join('');
    } catch (err) {
      console.error('Failed to load habits:', err);
      if (typeof showToast === 'function') showToast('Failed to load habits', 'error');
    }
  }

  window.toggleHabit = async (id, logDate = null) => {
    try {
      await fetch(`/api/habits/${id}/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(logDate ? { log_date: logDate } : {})
      });
      loadHabits();
    } catch (err) {
      console.error('Failed to toggle habit:', err);
    }
  };

  window.deleteHabit = async (id) => {
    if (!confirm('Delete this habit?')) return;
    try {
      await fetch(`/api/habits/${id}`, { method: 'DELETE' });
      loadHabits();
    } catch (err) {
      console.error('Failed to delete habit:', err);
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('habit-modal');
    const openModal = () => modal?.classList.add('active');
    const closeModal = () => modal?.classList.remove('active');

    document.getElementById('open-habit-modal-btn')?.addEventListener('click', openModal);
    document.getElementById('hero-add-habit-btn')?.addEventListener('click', openModal);
    document.getElementById('habit-modal-close')?.addEventListener('click', closeModal);
    document.getElementById('habit-modal-cancel')?.addEventListener('click', closeModal);

    document.getElementById('habit-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await fetch('/api/habits', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: document.getElementById('habit-title').value,
            category: document.getElementById('habit-category').value,
            target_per_week: parseInt(document.getElementById('habit-target').value || '7', 10)
          })
        });
        e.target.reset();
        closeModal();
        loadHabits();
      } catch (err) {
        console.error('Failed to create habit:', err);
      }
    });

    loadHabits();
  });
})();
