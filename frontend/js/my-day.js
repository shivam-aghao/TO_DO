/**
 * AIRA — My Day & Smart Daily Planner Controller
 * Sections: Overview, Today's Tasks, Today's Learning, Reminders, Progress, Next Best Action, Smart Plan Proposal.
 */
(function () {
  let myDayCache = null;
  let proposedItems = [];
  let currentPlanDate = null;

  document.addEventListener('DOMContentLoaded', () => {
    bindEvents();
    loadMyDay();
  });

  function bindEvents() {
    document.getElementById('md-refresh-btn')?.addEventListener('click', loadMyDay);
    document.getElementById('md-smart-plan-btn')?.addEventListener('click', () => {
      const panel = document.getElementById('md-smart-planner-panel');
      if (panel) panel.style.display = 'block';
      generateSmartProposal();
    });
    document.getElementById('md-regen-plan-btn')?.addEventListener('click', generateSmartProposal);
    document.getElementById('md-approve-plan-btn')?.addEventListener('click', approveSmartProposal);
    document.getElementById('md-close-planner-btn')?.addEventListener('click', () => {
      const panel = document.getElementById('md-smart-planner-panel');
      if (panel) panel.style.display = 'none';
    });

    window.addEventListener('aira:realtime', () => loadMyDay());
    window.addEventListener('aira:task-saved', () => loadMyDay());
  }

  function esc(str) {
    return String(str || '').replace(/[&<>"']/g, s => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[s]));
  }

  async function loadMyDay() {
    try {
      const data = await api.get('/api/daily/my-day');
      myDayCache = data;
      currentPlanDate = data.date;
      renderOverview(data);
      renderNextBestAction(data.next_best_action);
      renderProgress(data.progress);
      renderTasks(data.tasks || []);
      renderLearning(data.learning || {});
      renderReminders(data.reminders || {});
    } catch (err) {
      const nba = document.getElementById('md-nba-body');
      if (nba) nba.innerHTML = `<span style="color:var(--danger);">Could not load My Day data: ${esc(err.message)}</span>`;
    }
  }

  function renderOverview(data) {
    const ov = data.overview || {};
    const greetEl = document.getElementById('md-greeting');
    const dateEl = document.getElementById('md-date-sub');
    if (greetEl) greetEl.textContent = ov.greeting || 'My Day';
    if (dateEl) dateEl.textContent = ov.date_formatted || data.date || '';

    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    set('md-kpi-score', `${Math.round(ov.daily_score || 0)}%`);
    set('md-kpi-score-sub', ov.overdue_count ? `${ov.overdue_count} overdue needing attention` : 'On track today');
    set('md-kpi-tasks', `${ov.completed_tasks || 0} / ${(ov.completed_tasks || 0) + (ov.remaining_tasks || 0)}`);
    set('md-kpi-remaining', `${ov.remaining_tasks || 0} remaining`);
    set('md-kpi-planned', `${ov.total_planned_minutes || 0}m`);
    set('md-kpi-study', `${ov.actual_study_minutes || 0}m`);
    set('md-kpi-focus-sessions', `${ov.focus_sessions_count || 0} focus sessions`);
  }

  function renderNextBestAction(nba) {
    const body = document.getElementById('md-nba-body');
    const src = document.getElementById('md-nba-source');
    if (!body || !nba) return;
    if (src) src.textContent = nba.source || 'Live Data';
    body.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:14px; flex-wrap:wrap;">
        <div style="min-width:0; flex:1;">
          <div style="font-size:1.05rem; font-weight:700; color:var(--text-primary); margin-bottom:4px;">${esc(nba.title)}</div>
          <div style="font-size:0.84rem; color:var(--text-muted);">${esc(nba.reason)}</div>
        </div>
        <a href="${esc(nba.action_url || 'tasks.html')}" class="btn btn-primary btn-sm" style="white-space:nowrap;">
          <i class="fa-solid fa-arrow-right"></i> ${esc(nba.action_label || 'Open')}
        </a>
      </div>
    `;
  }

  function renderProgress(prog) {
    const pct = Math.min(100, Math.max(0, prog.completion_pct || 0));
    const pctEl = document.getElementById('md-progress-pct');
    const fillEl = document.getElementById('md-progress-fill');
    const metaEl = document.getElementById('md-progress-meta');
    if (pctEl) pctEl.textContent = `${pct}%`;
    if (fillEl) fillEl.style.width = `${pct}%`;
    if (metaEl) metaEl.textContent = `${prog.completed_activities || 0} of ${prog.total_activities || 0} planned activities completed • ${prog.actual_focus_minutes || 0}m focus logged`;
  }

  function renderTasks(tasks) {
    const list = document.getElementById('md-tasks-list');
    if (!list) return;
    if (!tasks.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.86rem; padding:12px 0;">No tasks scheduled for today. Use <strong>Quick Add</strong> or <strong>Smart Plan</strong>.</div>';
      return;
    }
    list.innerHTML = tasks.map(t => `
      <div style="display:flex; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(17,22,42,0.78); border:1px solid ${t.is_overdue ? 'rgba(239,68,68,0.35)' : 'var(--border)'};">
        <input type="checkbox" class="md-task-cb" data-id="${esc(t.id)}" ${t.completed ? 'checked' : ''} style="width:17px; height:17px; cursor:pointer;">
        <div style="flex:1; min-width:0;">
          <div style="font-size:0.88rem; font-weight:600; color:var(--text-primary); ${t.completed ? 'text-decoration:line-through; opacity:0.6;' : ''}">${esc(t.title)}</div>
          <div style="font-size:0.75rem; color:var(--text-muted);">${esc(t.category || 'Personal')} • ${esc(t.priority || 'Medium')}${t.start_time ? ' • ' + esc(t.start_time.slice(0, 5)) : ''}${t.is_overdue ? ' • Overdue' : ''}</div>
        </div>
      </div>
    `).join('');

    list.querySelectorAll('.md-task-cb').forEach(cb => {
      cb.addEventListener('change', async () => {
        const tid = cb.getAttribute('data-id');
        try {
          await api.post(`/api/tasks/${encodeURIComponent(tid)}/toggle`, {});
          if (window.showToast) showToast('Task updated across AIRA', 'success');
          loadMyDay();
        } catch (e) {
          cb.checked = !cb.checked;
          if (window.showToast) showToast('Could not update task', 'error');
        }
      });
    });
  }

  function renderLearning(learning) {
    const list = document.getElementById('md-learning-list');
    if (!list) return;
    const rows = [];
    (learning.scheduled_lectures || []).forEach(l => {
      rows.push({
        badge: 'Course Lecture',
        title: l.title,
        meta: `${l.start_time ? l.start_time + ' • ' : ''}${l.duration_minutes || 75}m • ${l.completed ? 'Completed' : 'Pending'}`,
        href: 'courses.html',
        done: Boolean(l.completed),
      });
    });
    if (!rows.length && learning.continue_lecture) {
      const cl = learning.continue_lecture;
      rows.push({
        badge: 'Continue Course',
        title: `${cl.course_name}: #${cl.lecture_number} ${cl.title}`,
        meta: `${cl.total_duration_minutes || 75}m • Pending`,
        href: 'courses.html',
        done: false,
      });
    }
    (learning.study_plans || []).forEach(p => {
      rows.push({
        badge: p.subject_name || 'Study Plan',
        title: p.chapter_title,
        meta: `${p.planned_time || ''} • ${p.target_minutes || 60}m`,
        href: 'study.html#study-planner-hub',
        done: Boolean(p.completed),
      });
    });
    (learning.due_revisions || []).forEach(r => {
      rows.push({
        badge: 'Revision Due',
        title: `${r.subject_name}: ${r.chapter_title}`,
        meta: `${r.label || 'Revision'} • Due ${r.due_date}`,
        href: 'study.html#study-planner-hub',
        done: r.status === 'Completed',
      });
    });
    (learning.pending_practicals || []).slice(0, 2).forEach(pr => {
      rows.push({
        badge: 'Practical Prep',
        title: `${pr.subject_name}: Exp ${pr.experiment_number} — ${pr.experiment_name}`,
        meta: pr.status || 'Not Started',
        href: 'practicals.html',
        done: pr.status === 'Completed',
      });
    });

    if (!rows.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.86rem; padding:12px 0;">No scheduled learning items today. Visit Courses or Study Planner to schedule.</div>';
      return;
    }

    list.innerHTML = rows.map(r => `
      <a href="${esc(r.href)}" style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(17,22,42,0.78); border:1px solid var(--border); text-decoration:none; color:var(--text-primary);">
        <div style="min-width:0; flex:1;">
          <div style="font-size:0.86rem; font-weight:600; ${r.done ? 'text-decoration:line-through; opacity:0.6;' : ''}">${esc(r.title)}</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${esc(r.meta)}</div>
        </div>
        <span class="badge-subject">${esc(r.badge)}</span>
      </a>
    `).join('');
  }

  function renderReminders(reminders) {
    const list = document.getElementById('md-reminders-list');
    if (!list) return;
    const rows = [];
    (reminders.upcoming_deadlines || []).forEach(d => {
      rows.push({
        title: d.title,
        meta: d.days_left !== null && d.days_left !== undefined ? `${d.date} (${d.days_left}d left)` : `${d.date || 'Upcoming'}`,
        href: d.href || 'exams.html',
        tag: d.type === 'practical' ? 'Practical' : 'Exam',
      });
    });
    (reminders.unread_notifications || []).forEach(n => {
      rows.push({
        title: n.title,
        meta: n.message || '',
        href: n.action_url || 'my-day.html',
        tag: 'Alert',
      });
    });
    if (!rows.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.86rem; padding:12px 0;">No pending reminders or upcoming deadlines.</div>';
      return;
    }
    list.innerHTML = rows.slice(0, 8).map(r => `
      <a href="${esc(r.href)}" style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:9px 12px; border-radius:10px; background:rgba(17,22,42,0.78); border:1px solid var(--border); text-decoration:none; color:var(--text-primary);">
        <div style="min-width:0; flex:1;">
          <div style="font-size:0.85rem; font-weight:600;">${esc(r.title)}</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${esc(r.meta)}</div>
        </div>
        <span class="badge-subject">${esc(r.tag)}</span>
      </a>
    `).join('');
  }

  // Smart Daily Planner: Propose -> Review/Edit -> Approve (never silently overwrites)
  async function generateSmartProposal() {
    const hours = parseFloat(document.getElementById('md-avail-hours')?.value || '6') || 6;
    const capEl = document.getElementById('md-planner-capacity');
    const confEl = document.getElementById('md-planner-conflicts');
    const itemsEl = document.getElementById('md-planner-items');
    if (itemsEl) itemsEl.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">Building conflict-checked plan...</div>';

    try {
      const res = await api.post('/api/daily/smart-plan/propose', {
        plan_date: currentPlanDate,
        available_hours: hours,
      });
      proposedItems = (res.proposed_items || []).map(it => ({ ...it, selected: true }));
      if (capEl) {
        capEl.textContent = `Available: ${Math.round(res.available_minutes / 60 * 10) / 10}h (${res.available_minutes}m) • Existing plan: ${res.existing_planned_minutes}m (${res.existing_count} items kept) • Proposed: ${res.proposed_minutes}m • Free left: ${res.remaining_free_minutes}m`;
      }
      if (confEl) {
        if ((res.conflicts || []).length) {
          confEl.style.display = 'block';
          confEl.innerHTML = `<strong>Schedule Conflict Notes:</strong><ul style="margin:6px 0 0 18px;">${res.conflicts.map(c => `<li>${esc(c)}</li>`).join('')}</ul>`;
        } else {
          confEl.style.display = 'none';
        }
      }
      renderProposalRows();
    } catch (err) {
      if (itemsEl) itemsEl.innerHTML = `<div style="color:var(--danger); font-size:0.85rem;">Could not build proposal: ${esc(err.message)}</div>`;
    }
  }

  function renderProposalRows() {
    const itemsEl = document.getElementById('md-planner-items');
    if (!itemsEl) return;
    if (!proposedItems.length) {
      itemsEl.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">No additional unscheduled items needed or schedule is at capacity.</div>';
      return;
    }
    itemsEl.innerHTML = proposedItems.map((it, idx) => `
      <div style="display:grid; grid-template-columns:auto 1fr 110px 90px; gap:10px; align-items:center; padding:9px 12px; border-radius:10px; background:rgba(17,22,42,0.82); border:1px solid var(--border);">
        <input type="checkbox" class="md-prop-sel" data-idx="${idx}" ${it.selected ? 'checked' : ''}>
        <div>
          <input type="text" class="form-input md-prop-title" data-idx="${idx}" value="${esc(it.title)}" style="padding:5px 8px; font-size:0.84rem;">
          <div style="font-size:0.72rem; color:var(--text-muted); margin-top:3px;">${esc(it.category)} • ${esc(it.priority)} • ${esc(it.reason || '')}</div>
        </div>
        <input type="time" class="form-input md-prop-time" data-idx="${idx}" value="${esc(it.start_time || '')}" style="padding:5px 8px; font-size:0.8rem;">
        <input type="number" class="form-input md-prop-mins" data-idx="${idx}" value="${it.estimated_minutes || 30}" min="5" max="480" style="padding:5px 8px; font-size:0.8rem;" title="Minutes">
      </div>
    `).join('');

    itemsEl.querySelectorAll('.md-prop-sel').forEach(el => el.addEventListener('change', () => {
      proposedItems[+el.dataset.idx].selected = el.checked;
    }));
    itemsEl.querySelectorAll('.md-prop-title').forEach(el => el.addEventListener('input', () => {
      proposedItems[+el.dataset.idx].title = el.value;
    }));
    itemsEl.querySelectorAll('.md-prop-time').forEach(el => el.addEventListener('change', () => {
      proposedItems[+el.dataset.idx].start_time = el.value;
    }));
    itemsEl.querySelectorAll('.md-prop-mins').forEach(el => el.addEventListener('change', () => {
      proposedItems[+el.dataset.idx].estimated_minutes = parseInt(el.value, 10) || 30;
    }));
  }

  async function approveSmartProposal() {
    const chosen = proposedItems.filter(it => it.selected && (it.title || '').trim());
    if (!chosen.length) {
      if (window.showToast) showToast('Select at least one item to approve', 'error');
      return;
    }
    try {
      const res = await api.post('/api/daily/smart-plan/approve', {
        plan_date: currentPlanDate,
        overwrite_existing: false,
        items: chosen.map(it => ({
          source_task_id: it.source_task_id || null,
          title: it.title.trim(),
          category: it.category || 'Personal',
          priority: it.priority || 'Medium',
          estimated_minutes: parseInt(it.estimated_minutes, 10) || 30,
          start_time: it.start_time || '',
          deadline: it.deadline || currentPlanDate,
        })),
      });
      if (window.showToast) showToast(`Approved ${res.added_count} items (kept ${res.preserved_existing} existing)`, 'success');
      document.getElementById('md-smart-planner-panel').style.display = 'none';
      loadMyDay();
    } catch (err) {
      if (window.showToast) showToast(err.message || 'Could not save plan', 'error');
    }
  }
})();
