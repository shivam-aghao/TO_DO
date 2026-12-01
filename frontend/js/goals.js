// AIRA — Goals & Milestones Controller
(function () {
  let activeTimeframe = 'all';

  async function loadGoals() {
    try {
      const res = await fetch(`/api/goals?timeframe=${encodeURIComponent(activeTimeframe)}`);
      if (!res.ok) throw new Error('Failed to load goals');
      const goals = await res.json();
      const grid = document.getElementById('goals-grid');
      if (!goals.length) {
        grid.innerHTML = `<div class="glass-panel" style="grid-column:1/-1; text-align:center; padding:42px; color:var(--text-muted);">No goals found for this timeframe. Click <strong>Add Goal</strong> to set a milestone!</div>`;
        return;
      }
      grid.innerHTML = goals.map(g => `
        <div class="glass-panel goal-card ${g.completed ? 'done' : ''}">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">
            <div>
              <span class="badge-subject">${g.timeframe} • ${g.category}</span>
              <h3 style="margin-top:8px; font-size:1.05rem;">${g.title}</h3>
              ${g.deadline ? `<div style="font-size:0.75rem; color:var(--text-muted); margin-top:4px;">Due: ${g.deadline}</div>` : ''}
            </div>
            <button class="action-btn" onclick="deleteGoal('${g.id}')" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
          </div>
          <div>
            <div style="display:flex; justify-content:space-between; font-size:0.8rem; margin-bottom:6px;">
              <span style="color:var(--text-muted);">${g.current_value} / ${g.target_value}</span>
              <strong style="color:var(--cyan-400);">${g.percentage}%</strong>
            </div>
            <div class="goal-bar-track"><div class="goal-bar-fill" style="width:${g.percentage}%"></div></div>
          </div>
          <div style="display:flex; gap:8px;">
            <button class="btn btn-secondary" style="flex:1;" onclick="bumpGoal('${g.id}', ${g.current_value}, ${g.target_value})">+25% Progress</button>
            <button class="btn ${g.completed ? 'btn-secondary' : 'btn-primary'}" onclick="toggleGoal('${g.id}', ${g.completed})">${g.completed ? 'Reopen' : 'Complete'}</button>
          </div>
        </div>
      `).join('');
    } catch (err) {
      console.error('Failed to load goals:', err);
      if (typeof showToast === 'function') showToast('Failed to load goals', 'error');
    }
  }

  window.bumpGoal = async (id, curr, target) => {
    const next = Math.min(curr + Math.max(Math.round(target * 0.25), 1), target);
    try {
      await fetch(`/api/goals/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_value: next })
      });
      loadGoals();
    } catch (err) {
      console.error('Failed to update goal progress:', err);
    }
  };

  window.toggleGoal = async (id, comp) => {
    try {
      await fetch(`/api/goals/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ completed: comp ? 0 : 1 })
      });
      loadGoals();
    } catch (err) {
      console.error('Failed to toggle goal:', err);
    }
  };

  window.deleteGoal = async (id) => {
    if (!confirm('Delete this goal?')) return;
    try {
      await fetch(`/api/goals/${id}`, { method: 'DELETE' });
      loadGoals();
    } catch (err) {
      console.error('Failed to delete goal:', err);
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('goal-modal');
    const openM = () => modal?.classList.add('active');
    const closeM = () => modal?.classList.remove('active');

    document.getElementById('open-goal-modal-btn')?.addEventListener('click', openM);
    document.getElementById('hero-add-goal-btn')?.addEventListener('click', openM);
    document.getElementById('goal-modal-close')?.addEventListener('click', closeM);
    document.getElementById('goal-modal-cancel')?.addEventListener('click', closeM);

    document.querySelectorAll('#goal-timeframe-tabs .mission-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#goal-timeframe-tabs .mission-tab').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeTimeframe = btn.getAttribute('data-tf');
        loadGoals();
      });
    });

    document.getElementById('goal-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await fetch('/api/goals', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: document.getElementById('g-title').value,
            timeframe: document.getElementById('g-tf').value,
            category: document.getElementById('g-cat').value,
            target_value: parseFloat(document.getElementById('g-target').value || '100'),
            deadline: document.getElementById('g-deadline').value || null
          })
        });
        e.target.reset();
        closeM();
        loadGoals();
      } catch (err) {
        console.error('Failed to create goal:', err);
      }
    });

    loadGoals();
  });
})();
