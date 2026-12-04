// AIRA — Smart Daily Planner, Today's Focus, Evening Daily Review & Performance Controller
(function () {
  let focusCache = null;
  let morningCache = null;

  document.addEventListener('DOMContentLoaded', () => {
    if (!document.getElementById('daily-todays-focus-card')) return;
    loadTodaysFocus();
    loadDailyPerformance();
    bindDailyEvents();

    if (window.location.hash === '#daily-planning') openMorningModal();
    if (window.location.hash === '#daily-review') openEveningModal();

    window.addEventListener('aira:realtime', () => {
      loadTodaysFocus();
      loadDailyPerformance();
    });
  });

  function bindDailyEvents() {
    document.getElementById('btn-open-morning-plan')?.addEventListener('click', openMorningModal);
    document.getElementById('dp-morning-close')?.addEventListener('click', () => document.getElementById('dp-morning-modal')?.classList.remove('active'));
    document.getElementById('dp-morning-form')?.addEventListener('submit', handleSetTodaysPlan);

    document.getElementById('btn-open-evening-review')?.addEventListener('click', openEveningModal);
    document.getElementById('dp-evening-close')?.addEventListener('click', () => document.getElementById('dp-evening-modal')?.classList.remove('active'));
    document.getElementById('dp-evening-form')?.addEventListener('submit', handleSaveReview);
    document.getElementById('btn-move-tomorrow')?.addEventListener('click', handleMoveTomorrow);
  }

  async function loadTodaysFocus() {
    try {
      focusCache = await api.get('/api/daily/focus');
      setText('df-total', focusCache.total_planned);
      setText('df-comp', focusCache.completed);
      setText('df-pend', focusCache.pending);
      setText('df-prog', focusCache.in_progress);
      setText('df-over', focusCache.overdue);
      setText('df-time', `${focusCache.actual_minutes}m / ${focusCache.estimated_minutes}m`);
      setText('df-pct', `${focusCache.completion_pct}%`);
      const bar = document.getElementById('df-bar');
      if (bar) bar.style.width = `${focusCache.completion_pct}%`;

      const list = document.getElementById('df-tasks-list');
      if (!list) return;
      const tasks = focusCache.tasks || [];
      if (!tasks.length) {
        list.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem; padding:12px 0;">No tasks in Today\'s Plan yet. Click <strong>Morning Plan</strong> to select or add tasks for today!</div>';
        return;
      }
      list.innerHTML = tasks.map(t => {
        const isDone = t.status === 'Completed';
        const isProg = t.status === 'In Progress';
        return `
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; padding:10px 12px; border-radius:10px; background:rgba(11, 16, 32, 0.85); border:1px solid ${isDone ? 'rgba(16,185,129,0.35)' : (isProg ? 'rgba(34, 211, 238, 0.14)' : 'var(--border)')}; flex-wrap:wrap;">
            <div>
              <strong style="color:${isDone ? 'var(--text-muted)' : '#F8FAFC'}; ${isDone ? 'text-decoration:line-through;' : ''}">${esc(t.title)}</strong>
              <div style="font-size:0.74rem; color:var(--text-muted);">
                ${esc(t.category)} • ${esc(t.priority)} • ${t.estimated_minutes}m ${t.start_time ? `• ${t.start_time}` : ''} • <span style="color:var(--cyan-400);">${esc(t.status)}</span>
              </div>
            </div>
            <div style="display:flex; gap:5px; flex-wrap:wrap;">
              ${!isDone && !isProg ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.dpTaskAction('${t.id}', 'start')" style="padding:4px 8px; font-size:0.74rem;">Start</button>` : ''}
              ${!isDone ? `<button type="button" class="btn btn-primary btn-sm" onclick="window.dpTaskAction('${t.id}', 'complete', ${t.estimated_minutes})" style="padding:4px 8px; font-size:0.74rem;">Complete</button>` : ''}
              ${!isDone ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.dpTaskAction('${t.id}', 'postpone')" style="padding:4px 8px; font-size:0.74rem;">Tomorrow</button>` : ''}
              <button type="button" class="btn btn-secondary btn-sm" onclick="window.dpDeleteTask('${t.id}')" style="padding:4px 8px; font-size:0.74rem; color:#F87171;">&times;</button>
            </div>
          </div>
        `;
      }).join('');
    } catch (err) {
      console.error('Failed loading Today\'s Focus:', err);
    }
  }

  window.dpTaskAction = async (id, action, estMins = 30) => {
    if (action === 'start') {
      await api.patch(`/api/daily/plan-tasks/${id}`, { status: 'In Progress' });
    } else if (action === 'complete') {
      await api.patch(`/api/daily/plan-tasks/${id}`, { status: 'Completed', actual_minutes: estMins });
    } else if (action === 'postpone') {
      const tom = new Date(Date.now() + 86400000).toISOString().split('T')[0];
      await api.patch(`/api/daily/plan-tasks/${id}`, { postpone_to_date: tom });
      if (typeof showToast === 'function') showToast(`Moved task to ${tom}`, 'info');
    }
    loadTodaysFocus();
    loadDailyPerformance();
  };

  window.dpDeleteTask = async (id) => {
    await api.delete(`/api/daily/plan-tasks/${id}`);
    loadTodaysFocus();
    loadDailyPerformance();
  };

  async function openMorningModal() {
    const modal = document.getElementById('dp-morning-modal');
    if (!modal) return;
    modal.classList.add('active');
    morningCache = await api.get('/api/daily/morning-plan');
    setText('dp-m-date', morningCache.today_date);

    const ctxEl = document.getElementById('dp-m-context');
    if (ctxEl) {
      ctxEl.innerHTML = `
        <span>Exams: <strong>${(morningCache.upcoming_exams || []).length}</strong></span>
        <span>Pending Lectures: <strong>${(morningCache.pending_lectures || []).length}</strong></span>
        <span>Overdue Tasks: <strong>${(morningCache.overdue_tasks || []).length}</strong></span>
        <span>Due Revisions: <strong>${(morningCache.pending_revisions || []).length}</strong></span>
        <span>Habits: <strong>${(morningCache.habits || []).length}</strong></span>
      `;
    }

    const sugWrap = document.getElementById('dp-m-suggestions');
    if (sugWrap) {
      const sugs = morningCache.smart_suggestions || [];
      sugWrap.innerHTML = sugs.length ? sugs.map((s, idx) => `
        <label style="display:flex; align-items:flex-start; gap:8px; padding:8px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border); cursor:pointer; font-size:0.82rem;">
          <input type="checkbox" class="dp-sug-cb" data-idx="${idx}" checked>
          <div>
            <strong style="color:#F8FAFC;">${esc(s.title)}</strong>
            <div style="font-size:0.74rem; color:var(--cyan-300);">${esc(s.category)} • ${s.priority} • ${s.estimated_minutes}m ${s.start_time ? `@ ${s.start_time}` : ''} — ${esc(s.reason)}</div>
          </div>
        </label>
      `).join('') : '<div style="font-size:0.82rem; color:var(--text-muted);">No smart suggestions right now — add a custom task below!</div>';
    }
  }

  async function handleSetTodaysPlan(e) {
    e.preventDefault();
    const tasks = [];
    document.querySelectorAll('.dp-sug-cb:checked').forEach(cb => {
      const s = morningCache?.smart_suggestions?.[parseInt(cb.getAttribute('data-idx'), 10)];
      if (s) tasks.push(s);
    });
    const customTitle = document.getElementById('dp-m-title')?.value.trim();
    if (customTitle) {
      tasks.push({
        title: customTitle,
        category: document.getElementById('dp-m-cat').value,
        priority: document.getElementById('dp-m-prio').value,
        estimated_minutes: parseInt(document.getElementById('dp-m-mins').value || '30', 10),
        start_time: document.getElementById('dp-m-start').value || '',
        deadline: document.getElementById('dp-m-deadline').value || morningCache?.today_date || '',
      });
    }
    if (!tasks.length) {
      if (typeof showToast === 'function') showToast('Select a suggestion or enter a task title', 'error');
      return;
    }
    await api.post('/api/daily/plan', {
      plan_date: morningCache?.today_date || new Date().toISOString().split('T')[0],
      tasks,
    });
    document.getElementById('dp-morning-form')?.reset();
    document.getElementById('dp-morning-modal')?.classList.remove('active');
    if (typeof showToast === 'function') showToast(`Today's Plan updated with ${tasks.length} task(s)!`, 'success');
    loadTodaysFocus();
    loadDailyPerformance();
  }

  async function openEveningModal() {
    const modal = document.getElementById('dp-evening-modal');
    if (!modal) return;
    modal.classList.add('active');
    const [focus, tom, revs] = await Promise.all([
      api.get('/api/daily/focus'),
      api.get('/api/daily/tomorrow-preview'),
      api.get('/api/daily/reviews'),
    ]);

    const tWrap = document.getElementById('dp-e-tasks');
    if (tWrap) {
      tWrap.innerHTML = (focus.tasks || []).length ? focus.tasks.map(t => `
        <div style="padding:8px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border); font-size:0.82rem; display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <span><strong>${esc(t.title)}</strong> (${esc(t.status)})</span>
          <select onchange="window.dpReviewStatus('${t.id}', this.value)" class="form-select" style="width:auto; padding:3px 6px; font-size:0.75rem;">
            <option value="Pending" ${t.status === 'Pending' ? 'selected' : ''}>Pending</option>
            <option value="Partially Completed" ${t.status === 'Partially Completed' ? 'selected' : ''}>Partially Completed</option>
            <option value="Completed" ${t.status === 'Completed' ? 'selected' : ''}>Completed</option>
          </select>
        </div>
      `).join('') : '<div style="font-size:0.82rem; color:var(--text-muted);">No planned tasks for today.</div>';
    }

    const tomWrap = document.getElementById('dp-e-tomorrow-list');
    if (tomWrap) {
      const unfin = tom.unfinished_tasks || [];
      tomWrap.dataset.tomDate = tom.tomorrow_date;
      tomWrap.innerHTML = unfin.length ? unfin.map(u => `
        <label style="display:flex; align-items:center; gap:8px; font-size:0.82rem;">
          <input type="checkbox" class="dp-tom-cb" value="${u.id}" checked>
          <span>${esc(u.title)} (${esc(u.category)})</span>
        </label>
      `).join('') : '<div style="font-size:0.8rem; color:#34D399;">All planned tasks completed!</div>';
    }

    const histWrap = document.getElementById('dp-e-history');
    if (histWrap) {
      histWrap.innerHTML = (revs || []).slice(0, 5).map(r => `
        <div style="padding:6px 10px; border-radius:8px; background:rgba(255,255,255,0.03); font-size:0.78rem;">
          <strong>${r.review_date}</strong> (${r.completion_pct}% • ${r.actual_study_hours}h): ${esc(r.biggest_achievement || r.completed_summary || 'Reviewed')}
        </div>
      `).join('') || '<div style="font-size:0.78rem; color:var(--text-muted);">No past reviews yet.</div>';
    }
  }

  window.dpReviewStatus = async (id, status) => {
    await api.patch(`/api/daily/plan-tasks/${id}`, { status });
    loadTodaysFocus();
  };

  async function handleSaveReview(e) {
    e.preventDefault();
    await api.post('/api/daily/review', {
      completed_summary: document.getElementById('dp-e-q1').value,
      pending_summary: document.getElementById('dp-e-q2').value,
      biggest_achievement: document.getElementById('dp-e-q3').value,
      tomorrow_first_priority: document.getElementById('dp-e-q4').value,
      actual_study_hours: parseFloat(document.getElementById('dp-e-hours').value || '0'),
      extra_completed_activities: document.getElementById('dp-e-extra').value,
    });
    if (typeof showToast === 'function') showToast('Daily Review saved to History!', 'success');
    loadDailyPerformance();
    openEveningModal();
  }

  async function handleMoveTomorrow() {
    const tomWrap = document.getElementById('dp-e-tomorrow-list');
    const tomDate = tomWrap?.dataset.tomDate;
    const ids = Array.from(document.querySelectorAll('.dp-tom-cb:checked')).map(c => c.value);
    if (!ids.length || !tomDate) return;
    const res = await api.post('/api/daily/move-to-tomorrow', { task_ids: ids, tomorrow_date: tomDate });
    if (typeof showToast === 'function') showToast(`Moved ${res.moved_count} unfinished task(s) to ${tomDate}!`, 'success');
    loadTodaysFocus();
    openEveningModal();
  }

  async function loadDailyPerformance() {
    const wrap = document.getElementById('dp-performance-summary');
    if (!wrap) return;
    try {
      const a = await api.get('/api/daily/analytics');
      const tf = a.today_focus || {};
      wrap.innerHTML = `
        <span>Today: <strong>${tf.completed || 0}/${tf.total_planned || 0} (${tf.completion_pct || 0}%)</strong></span>
        <span>Courses: <strong>${a.course_progress_pct || 0}%</strong></span>
        <span>Exam Readiness: <strong>${a.exam_readiness_pct || 0}%</strong></span>
        <span>Reviews Logged: <strong>${(a.daily_reviews || []).length}</strong></span>
      `;
    } catch (e) {}
  }

  function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }
  function esc(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
})();
