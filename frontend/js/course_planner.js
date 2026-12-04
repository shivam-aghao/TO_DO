// AIRA — Morning Study Brief, Web Development 80-Lecture Tracker & Daily Timetable Controller
(function () {
  let courseCache = null;
  let lectureFilter = 'pending';
  let timetableSlots = [];

  document.addEventListener('DOMContentLoaded', () => {
    loadMorningBrief();
    if (document.getElementById('webdev-course-tracker')) {
      loadCourseOverview();
      bindCourseEvents();
    }
    if (document.getElementById('daily-timetable-card')) {
      loadDailyTimetable();
      bindTimetableEvents();
    }
    window.addEventListener('aira:realtime', (e) => {
      const tbl = e?.detail?.table;
      if (!tbl || ['course_lectures', 'study_plans', 'study_revisions', 'practical_exams', 'practical_experiments', 'exam_subjects'].includes(tbl) || e?.detail?.reconnected) {
        loadMorningBrief();
        if (document.getElementById('webdev-course-tracker')) loadCourseOverview();
      }
    });
  });

  async function loadMorningBrief() {
    const container = document.getElementById('aira-morning-brief-body');
    if (!container) return;
    try {
      const b = await api.get('/api/course/morning-brief');
      const wd = b.web_dev || {};
      const nx = b.nearest_exam;
      const pr = b.practicals || {};

      const statusBadge = wd.on_schedule
        ? `<span style="padding:3px 9px; border-radius:999px; font-size:0.72rem; font-weight:700; background:rgba(16,185,129,0.18); color:#34D399;">On Schedule for 9 Dec</span>`
        : `<span style="padding:3px 9px; border-radius:999px; font-size:0.72rem; font-weight:700; background:rgba(245,158,11,0.18); color:#FBBF24;">${wd.overdue_count} Missed • Need ${wd.required_daily_rate}/day</span>`;

      container.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
          <div style="font-size:0.84rem; color:var(--text-secondary);">${esc(wd.schedule_status_text || '')}</div>
          ${statusBadge}
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:10px; margin-bottom:14px;">
          <div style="padding:10px 12px; border-radius:10px; background:rgba(139, 92, 246, 0.16); border:1px solid rgba(139, 92, 246, 0.16);">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Web Dev Today</div>
            <div style="font-weight:800; font-size:1.05rem; color:#F8FAFC;">${wd.today_completed_count}/${wd.today_target_count} Lectures</div>
            <div style="font-size:0.74rem; color:var(--cyan-300);">${wd.completed_lectures}/${wd.total_lectures} total (${wd.completion_pct}%)</div>
          </div>
          <div style="padding:10px 12px; border-radius:10px; background:rgba(34, 211, 238, 0.14); border:1px solid rgba(34, 211, 238, 0.14);">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Semester Topics Today</div>
            <div style="font-weight:800; font-size:1.05rem; color:#F8FAFC;">${(b.today_plans || []).length} Planned</div>
            <div style="font-size:0.74rem; color:var(--text-secondary);">${b.pending_chapters || 0} chapters remaining</div>
          </div>
          <div style="padding:10px 12px; border-radius:10px; background:rgba(236,72,153,0.08); border:1px solid rgba(236,72,153,0.25);">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Revisions Due</div>
            <div style="font-weight:800; font-size:1.05rem; color:#F8FAFC;">${(b.today_revisions || []).length} Today • ${(b.overdue_revisions || []).length} Overdue</div>
            <div style="font-size:0.74rem; color:var(--text-secondary);">Spaced R1–R4 + Final</div>
          </div>
          <div style="padding:10px 12px; border-radius:10px; background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.25);">
            <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Next Exam &amp; Practicals</div>
            <div style="font-weight:800; font-size:1.05rem; color:#F8FAFC;">${nx ? `${esc(nx.subject_name)} (${nx.days_left}d)` : 'No exams'}</div>
            <div style="font-size:0.74rem; color:#FCD34D;">Practicals: ${pr.completed_experiments || 0}/${pr.total_experiments || 0} (${pr.preparation_pct || 0}%)</div>
          </div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:8px; margin-bottom:12px;">
          ${(b.goals || []).map(g => `
            <div style="padding:8px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
              <div style="display:flex; justify-content:space-between; font-size:0.75rem; font-weight:700; color:#E2E8F0;">
                <span>${esc(g.title)}</span><span style="color:var(--cyan-400);">${g.progress_pct}%</span>
              </div>
              <div style="font-size:0.7rem; color:var(--text-muted); margin-top:2px;">${esc(g.detail)}</div>
            </div>
          `).join('')}
        </div>
        <div style="display:flex; flex-wrap:wrap; gap:8px;">
          <a href="study.html#webdev-course-tracker" class="btn btn-primary btn-sm" style="text-decoration:none;"><i class="fa-solid fa-play"></i> Start / Complete Lecture</a>
          <a href="study.html#study-planner-hub" class="btn btn-secondary btn-sm" style="text-decoration:none;"><i class="fa-solid fa-rotate"></i> Start Revision</a>
          <a href="practicals.html" class="btn btn-secondary btn-sm" style="text-decoration:none;"><i class="fa-solid fa-flask"></i> Add Practical</a>
          <a href="exams.html" class="btn btn-secondary btn-sm" style="text-decoration:none;"><i class="fa-solid fa-book-open"></i> Exam Timetable</a>
        </div>
      `;
    } catch (err) {
      console.error('Morning brief error:', err);
    }
  }

  function bindCourseEvents() {
    document.querySelectorAll('[data-lec-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-lec-filter]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        lectureFilter = btn.getAttribute('data-lec-filter') || 'pending';
        renderLecturesList();
      });
    });

    document.getElementById('btn-reschedule-lectures')?.addEventListener('click', async () => {
      const target = parseInt(document.getElementById('wd-daily-target-input')?.value || '7', 10);
      const todayStr = new Date().toISOString().split('T')[0];
      const res = await api.post('/api/course/reschedule', { daily_target: target, start_date: todayStr });
      if (typeof showToast === 'function') showToast(`Rescheduled ${res.rescheduled_count} incomplete lecture(s) at ${target}/day!`, 'success');
      loadCourseOverview();
      loadMorningBrief();
    });

    document.getElementById('btn-seed-theory-plan')?.addEventListener('click', async () => {
      const res = await api.post('/api/course/theory-plan/seed', {});
      if (typeof showToast === 'function') showToast(`Synced 2–13 Dec Theory Exam Plan (${res.created_count} new items added).`, 'success');
      window.dispatchEvent(new CustomEvent('aira:realtime', { detail: { table: 'study_plans' } }));
    });
  }

  async function loadCourseOverview() {
    try {
      courseCache = await api.get('/api/course/overview');
      setText('wd-kpi-done', `${courseCache.completed_lectures} / ${courseCache.total_lectures}`);
      setText('wd-kpi-pct', `${courseCache.completion_pct}% Complete`);
      setText('wd-kpi-rem', `${courseCache.remaining_lectures} Left`);
      setText('wd-kpi-hrs', `Est. ${courseCache.estimated_remaining_hours_min}–${courseCache.estimated_remaining_hours_max}h`);
      setText('wd-kpi-today', `${courseCache.today_completed_count} / ${courseCache.today_target_count}`);
      setText('wd-schedule-banner', courseCache.schedule_status_text);

      const bar = document.getElementById('wd-progress-bar');
      if (bar) bar.style.width = `${courseCache.completion_pct}%`;

      const planWrap = document.getElementById('wd-daily-plan-pills');
      if (planWrap) {
        planWrap.innerHTML = (courseCache.daily_plan || []).map(d => {
          const allDone = d.completed >= d.target;
          return `<div style="padding:6px 10px; border-radius:8px; background:${allDone ? 'rgba(16,185,129,0.12)' : 'rgba(255,255,255,0.03)'}; border:1px solid ${allDone ? 'rgba(16,185,129,0.35)' : 'var(--border)'}; font-size:0.75rem;">
            <strong style="color:#F8FAFC;">${d.date.slice(5)}</strong>: <span style="color:var(--cyan-400);">${d.completed}/${d.target}</span>
          </div>`;
        }).join('');
      }
      renderLecturesList();
    } catch (err) {
      console.error('Failed loading Web Dev course:', err);
    }
  }

  function renderLecturesList() {
    const wrap = document.getElementById('wd-lectures-list');
    if (!wrap || !courseCache) return;
    const todayStr = courseCache.today_date;
    const all = courseCache.lectures || [];
    const filtered = all.filter(l => {
      if (lectureFilter === 'pending') return l.status !== 'Completed';
      if (lectureFilter === 'today') return (l.planned_date || '').slice(0, 10) === todayStr;
      if (lectureFilter === 'overdue') return l.status !== 'Completed' && l.planned_date && l.planned_date < todayStr;
      if (lectureFilter === 'completed') return l.status === 'Completed';
      return true;
    });

    if (!filtered.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); padding:16px; text-align:center;">No lectures match this filter.</div>';
      return;
    }

    wrap.innerHTML = filtered.map(l => {
      const isDone = l.status === 'Completed';
      return `
        <div style="padding:10px 12px; border-radius:10px; background:rgba(11, 16, 32, 0.85); border:1px solid ${isDone ? 'rgba(16,185,129,0.3)' : 'var(--border)'}; display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
            <div style="display:flex; align-items:center; gap:8px; flex:1; min-width:210px;">
              <span style="font-weight:800; color:var(--cyan-400); font-size:0.8rem;">#${l.lecture_number}</span>
              <input type="text" value="${escAttr(l.title)}" onchange="window.wdUpdateLecture('${l.id}', { title: this.value })" class="form-input" style="padding:4px 8px; font-size:0.84rem; flex:1;" title="Edit lecture title">
            </div>
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
              <input type="date" value="${escAttr((l.planned_date || '').slice(0, 10))}" onchange="window.wdUpdateLecture('${l.id}', { planned_date: this.value })" class="form-input" style="width:auto; padding:4px 6px; font-size:0.76rem;">
              <input type="number" value="${l.actual_duration_minutes || 0}" min="0" max="600" onchange="window.wdUpdateLecture('${l.id}', { actual_duration_minutes: parseInt(this.value || '0', 10) })" class="form-input" style="width:68px; padding:4px 6px; font-size:0.76rem;" title="Actual minutes">
              <label style="font-size:0.74rem; color:var(--text-secondary); display:flex; align-items:center; gap:4px; cursor:pointer;" title="Coding practice done">
                <input type="checkbox" ${l.coding_practice_done ? 'checked' : ''} onchange="window.wdUpdateLecture('${l.id}', { coding_practice_done: this.checked ? 1 : 0 })"> Practice
              </label>
              <button type="button" class="btn ${isDone ? 'btn-secondary' : 'btn-primary'} btn-sm" onclick="window.wdUpdateLecture('${l.id}', { status: '${isDone ? 'Pending' : 'Completed'}' })" style="padding:4px 10px; font-size:0.76rem;">
                ${isDone ? '✓ Completed' : 'Mark Done'}
              </button>
            </div>
          </div>
          <input type="text" value="${escAttr(l.notes || '')}" placeholder="Lecture notes or key takeaways..." onchange="window.wdUpdateLecture('${l.id}', { notes: this.value })" class="form-input" style="padding:4px 8px; font-size:0.76rem;">
        </div>
      `;
    }).join('');
  }

  window.wdUpdateLecture = async (id, patch) => {
    await api.patch(`/api/course/lectures/${id}`, patch);
    if (typeof showToast === 'function' && patch.status) {
      showToast(`Lecture marked ${patch.status}`, 'success');
    }
    await loadCourseOverview();
    loadMorningBrief();
  };

  // --- Daily Study Timetable ---
  function bindTimetableEvents() {
    document.getElementById('btn-tt-add-slot')?.addEventListener('click', () => {
      timetableSlots.push({ id: `slot_${Date.now()}`, start: '16:00', end: '17:00', activity: 'Study Session', category: 'Study', protected: false });
      renderTimetable();
    });
    document.getElementById('btn-tt-save')?.addEventListener('click', async () => {
      const rows = document.querySelectorAll('#tt-slots-list .tt-slot-row');
      const updated = Array.from(rows).map((r, i) => ({
        id: timetableSlots[i]?.id || `slot_${i+1}`,
        start: r.querySelector('.tt-start').value,
        end: r.querySelector('.tt-end').value,
        activity: r.querySelector('.tt-activity').value,
        category: r.querySelector('.tt-cat').value,
        protected: timetableSlots[i]?.protected || false,
      }));
      const res = await api.put('/api/course/timetable', { slots: updated });
      timetableSlots = res.slots || [];
      renderTimetable(res);
      if (typeof showToast === 'function') showToast('Daily Study Timetable saved!', 'success');
    });
  }

  async function loadDailyTimetable() {
    try {
      const res = await api.get('/api/course/timetable');
      timetableSlots = res.slots || [];
      renderTimetable(res);
    } catch (err) {
      console.error('Timetable load error:', err);
    }
  }

  function renderTimetable(meta = null) {
    const wrap = document.getElementById('tt-slots-list');
    const warnEl = document.getElementById('tt-warnings');
    if (!wrap) return;

    if (warnEl && meta) {
      const warns = meta.warnings || [];
      warnEl.innerHTML = warns.length
        ? warns.map(w => `<div style="padding:8px 10px; border-radius:8px; background:rgba(245,158,11,0.14); border:1px solid rgba(245,158,11,0.35); color:#FCD34D; font-size:0.8rem;"><i class="fa-solid fa-triangle-exclamation"></i> ${esc(w)}</div>`).join('')
        : `<div style="font-size:0.78rem; color:var(--cyan-300);">Study: <strong>${meta.total_study_hours}h/day</strong> • Sleep: <strong>${meta.sleep_hours}h</strong> (Protected)</div>`;
    }

    wrap.innerHTML = timetableSlots.map((s, idx) => `
      <div class="tt-slot-row" style="display:grid; grid-template-columns:95px 95px 1.6fr 110px 34px; gap:6px; align-items:center;">
        <input type="time" class="form-input tt-start" value="${escAttr(s.start)}" style="padding:5px 6px; font-size:0.78rem;">
        <input type="time" class="form-input tt-end" value="${escAttr(s.end)}" style="padding:5px 6px; font-size:0.78rem;">
        <input type="text" class="form-input tt-activity" value="${escAttr(s.activity)}" style="padding:5px 8px; font-size:0.8rem;">
        <select class="form-select tt-cat" style="padding:5px 6px; font-size:0.76rem;">
          ${['WebDev', 'Exam', 'Revision', 'Practice', 'College', 'Routine', 'Health', 'Sleep', 'Study'].map(c => `<option value="${c}" ${s.category === c ? 'selected' : ''}>${c}</option>`).join('')}
        </select>
        <button type="button" class="btn btn-secondary btn-sm" onclick="window.ttRemoveSlot(${idx})" style="padding:5px 8px; color:#F87171;">&times;</button>
      </div>
    `).join('');
  }

  window.ttRemoveSlot = (idx) => {
    timetableSlots.splice(idx, 1);
    renderTimetable();
  };

  function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }

  function esc(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function escAttr(str) {
    return esc(str).replace(/'/g, '&#39;');
  }
})();
