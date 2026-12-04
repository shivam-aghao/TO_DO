// Calendar View Logic
let currentCalYear = new Date().getFullYear();
let currentCalMonth = new Date().getMonth() + 1; // 1-12
let selectedDateStr = new Date().toISOString().split('T')[0];
let currentCalView = 'month';
let lastMonthData = null;

function formatExamTimeShort(hhmm) {
  if (!hhmm) return '';
  const parts = String(hhmm).split(':');
  let h = parseInt(parts[0], 10);
  const m = parseInt(parts[1] || '0', 10);
  if (isNaN(h)) return hhmm;
  const ampm = h >= 12 ? 'PM' : 'AM';
  h = h % 12 || 12;
  return m ? `${h}:${String(m).padStart(2, '0')} ${ampm}` : `${h} ${ampm}`;
}

document.addEventListener('DOMContentLoaded', () => {
  setupCalendarNav();
  setupViewTabs();
  loadCalendar();
  loadDateTasks(selectedDateStr);
});

function setupViewTabs() {
  const tabs = document.querySelectorAll('#cal-view-tabs [data-cal-view]');
  tabs.forEach(btn => {
    btn.addEventListener('click', () => {
      tabs.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentCalView = btn.getAttribute('data-cal-view') || 'month';
      renderActiveCalendarView();
    });
  });
}

function setupCalendarNav() {
  const prevBtn = document.getElementById('cal-prev-btn');
  const nextBtn = document.getElementById('cal-next-btn');
  const todayBtn = document.getElementById('cal-today-btn');

  if (prevBtn) {
    prevBtn.addEventListener('click', () => {
      currentCalMonth--;
      if (currentCalMonth < 1) {
        currentCalMonth = 12;
        currentCalYear--;
      }
      loadCalendar();
    });
  }

  if (nextBtn) {
    nextBtn.addEventListener('click', () => {
      currentCalMonth++;
      if (currentCalMonth > 12) {
        currentCalMonth = 1;
        currentCalYear++;
      }
      loadCalendar();
    });
  }

  if (todayBtn) {
    todayBtn.addEventListener('click', () => {
      const today = new Date();
      currentCalYear = today.getFullYear();
      currentCalMonth = today.getMonth() + 1;
      selectedDateStr = today.toISOString().split('T')[0];
      loadCalendar();
      loadDateTasks(selectedDateStr);
    });
  }
}

window.loadCalendar = async function() {
  const monthTitle = document.getElementById('cal-month-title');
  const gridContainer = document.getElementById('calendar-grid');
  if (!gridContainer) return;

  try {
    const data = await api.get(`/api/calendar/month?year=${currentCalYear}&month=${currentCalMonth}`);
    lastMonthData = data;
    
    if (monthTitle) {
      monthTitle.textContent = `${data.month_name} ${data.year}`;
    }

    renderActiveCalendarView();
  } catch (err) {
    console.error('Failed to load calendar:', err);
    showToast('Failed to load calendar', 'error');
  }
};

async function renderActiveCalendarView() {
  const gridContainer = document.getElementById('calendar-grid');
  if (!gridContainer || !lastMonthData) return;

  if (currentCalView === 'month') {
    gridContainer.style.display = 'grid';
    renderCalendarGrid(lastMonthData);
    return;
  }

  gridContainer.style.display = 'block';
  if (currentCalView === 'week') {
    const base = new Date(selectedDateStr + 'T00:00:00');
    const dayIdx = (base.getDay() + 6) % 7; // Mon=0
    const monday = new Date(base);
    monday.setDate(base.getDate() - dayIdx);
    const weekDays = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      weekDays.push(d.toISOString().split('T')[0]);
    }
    const [exams, allTasks] = await Promise.all([
      api.get('/api/exams/subjects').catch(() => []),
      api.get('/api/tasks').catch(() => [])
    ]);
    gridContainer.innerHTML = `<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px;">
      ${weekDays.map(ds => {
        const dayEx = (exams || []).filter(e => (e.exam_date || '').slice(0, 10) === ds);
        const dayTasks = (allTasks || []).filter(t => t.task_date === ds);
        const dt = new Date(ds + 'T00:00:00');
        const label = dt.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
        return `
          <div class="calendar-day-cell ${ds === selectedDateStr ? 'selected' : ''} ${dayEx.length ? 'has-exam' : ''}" onclick="selectCalendarDate('${ds}')" style="min-height:130px;">
            <div style="font-weight:700; font-size:0.82rem; color:#fff; margin-bottom:6px;">${label}</div>
            ${dayEx.map(ex => `<div class="cal-exam-chip">${escapeHtml(ex.subject_name)} Exam – ${formatExamTimeShort(ex.exam_time)}</div>`).join('')}
            ${dayTasks.slice(0, 3).map(t => `<div style="font-size:0.74rem; color:var(--text-secondary); margin-top:3px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">• ${escapeHtml(t.title)}</div>`).join('')}
            ${dayTasks.length > 3 ? `<div style="font-size:0.7rem; color:var(--text-muted);">+${dayTasks.length - 3} more</div>` : ''}
          </div>
        `;
      }).join('')}
    </div>`;
  } else if (currentCalView === 'day') {
    const dData = await api.get(`/api/calendar/date/${selectedDateStr}`).catch(() => ({ tasks: [], exams: [], study_sessions: [] }));
    gridContainer.innerHTML = `
      <div style="padding: 8px 0;">
        <h3 style="margin-bottom: 12px; color: #fff;">Schedule for ${selectedDateStr}</h3>
        ${(dData.exams || []).map(ex => `
          <div style="padding:14px; border-radius:12px; background:rgba(236,72,153,0.12); border:1px solid rgba(236,72,153,0.4); margin-bottom:10px;">
            <strong style="color:#FBCFE8;">${escapeHtml(ex.subject_name)} Examination – ${formatExamTimeShort(ex.exam_time)}</strong>
            <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:4px;">Units: ${ex.completed_units}/${ex.total_units} • Readiness: ${ex.readiness_pct}% • ${ex.days_left < 0 ? 'Completed' : ex.days_left + 'd left'}</div>
          </div>
        `).join('')}
        ${(dData.tasks || []).length ? dData.tasks.map(t => `
          <div style="padding:10px 14px; border-radius:10px; background:rgba(255,255,255,0.04); border:1px solid var(--border); margin-bottom:8px; display:flex; justify-content:space-between;">
            <span>${escapeHtml(t.title)}</span>
            <span style="font-size:0.78rem; color:var(--cyan-400);">${t.start_time || 'Anytime'} • ${t.priority}</span>
          </div>
        `).join('') : '<div style="color:var(--text-muted); font-size:0.86rem;">No tasks on this date.</div>'}
      </div>
    `;
  } else if (currentCalView === 'agenda') {
    const [exams, tasks] = await Promise.all([
      api.get('/api/exams/subjects').catch(() => []),
      api.get('/api/tasks?status=upcoming').catch(() => [])
    ]);
    const items = [];
    (exams || []).forEach(ex => items.push({ date: ex.exam_date, kind: 'Exam', title: `${ex.subject_name} Exam – ${formatExamTimeShort(ex.exam_time)}`, sub: `${ex.completed_units}/${ex.total_units} units • ${ex.readiness_pct}% ready`, color: '#EC4899' }));
    (tasks || []).slice(0, 20).forEach(t => items.push({ date: t.task_date || 'Unscheduled', kind: 'Task', title: t.title, sub: `${t.category} • ${t.priority}`, color: '#8B5CF6' }));
    items.sort((a, b) => (a.date || '').localeCompare(b.date || ''));
    gridContainer.innerHTML = items.length ? `
      <div style="display:flex; flex-direction:column; gap:8px;">
        ${items.map(it => `
          <div onclick="selectCalendarDate('${it.date}')" style="cursor:pointer; display:flex; justify-content:space-between; align-items:center; padding:12px 14px; border-radius:10px; background:rgba(255,255,255,0.03); border-left:3px solid ${it.color};">
            <div>
              <div style="font-weight:700; color:#fff;">${escapeHtml(it.title)}</div>
              <div style="font-size:0.76rem; color:var(--text-muted);">${it.date} • ${escapeHtml(it.sub)}</div>
            </div>
            <span style="font-size:0.72rem; padding:3px 8px; border-radius:999px; background:rgba(255,255,255,0.08);">${it.kind}</span>
          </div>
        `).join('')}
      </div>
    ` : '<div style="color:var(--text-muted); padding:20px;">No upcoming agenda items.</div>';
  }
}

function renderCalendarGrid(data) {
  const gridContainer = document.getElementById('calendar-grid');
  if (!gridContainer) return;

  // Weekday headers
  const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  let html = weekdays.map(w => `<div class="calendar-weekday">${w}</div>`).join('');

  // Leading empty cells
  for (let i = 0; i < data.first_weekday; i++) {
    html += `<div class="calendar-day-cell empty"></div>`;
  }

  const todayStr = new Date().toISOString().split('T')[0];

  // Day cells
  data.days.forEach(d => {
    const isToday = d.date === todayStr;
    const isSelected = d.date === selectedDateStr;
    const exams = d.exams || [];
    const hasExam = exams.length > 0;
    const examChips = exams.map(ex => {
      const label = ex.linked_syllabus_subject ? `${ex.subject_name} (${ex.linked_syllabus_subject})` : ex.subject_name;
      return `<span class="cal-exam-chip" title="Exam: ${escapeHtml(label)} (${ex.readiness_pct}% ready)">${escapeHtml(label)} – ${formatExamTimeShort(ex.exam_time)}</span>`;
    }).join('');
    const revChip = d.revisions_due > 0
      ? `<span class="cal-exam-chip" style="background:rgba(167, 139, 250, 0.22); border-color:rgba(167, 139, 250, 0.45); color:#E9D5FF;">Rev (${d.revisions_due})</span>`
      : '';
    const pracChips = (d.practical_exams || []).map(pe =>
      `<span class="cal-exam-chip" style="background:rgba(245,158,11,0.18); border-color:rgba(245,158,11,0.45); color:#FCD34D;">Prac: ${escapeHtml(pe.subject_name)}</span>`
    ).join('');
    const lecChip = (d.lecture_targets && d.lecture_targets.target > 0)
      ? `<span class="cal-exam-chip" style="background:rgba(34, 211, 238, 0.16); border-color:rgba(34, 211, 238, 0.45); color:#A5F3FC;">WebDev ${d.lecture_targets.completed}/${d.lecture_targets.target}</span>`
      : '';

    html += `
      <div class="calendar-day-cell ${isToday ? 'today' : ''} ${isSelected ? 'selected' : ''} ${hasExam ? 'has-exam' : ''}" 
           onclick="selectCalendarDate('${d.date}')" id="day-${d.date}">
        <div class="cell-top">
          <span class="cell-number">${d.day}</span>
          <span class="cell-indicator ${d.indicator}" title="${d.indicator} productivity"></span>
        </div>
        ${examChips}${pracChips}${lecChip}${revChip}
        <div class="cell-bottom">
          <span>${d.total_tasks > 0 ? `${d.completed_tasks}/${d.total_tasks}` : (hasExam ? 'Exam' : '-')}</span>
          ${d.total_tasks > 0 ? `<span class="cell-completion-pct">${Math.round(d.completion_rate)}%</span>` : ''}
        </div>
      </div>
    `;
  });

  gridContainer.innerHTML = html;
}

window.selectCalendarDate = function(dateStr) {
  selectedDateStr = dateStr;
  document.querySelectorAll('.calendar-day-cell').forEach(c => c.classList.remove('selected'));
  const cell = document.getElementById(`day-${dateStr}`);
  if (cell) cell.classList.add('selected');
  loadDateTasks(dateStr);
};

async function loadDateTasks(dateStr) {
  const dateTitle = document.getElementById('inspector-date-title');
  const dateStats = document.getElementById('inspector-stats-text');
  const tasksContainer = document.getElementById('inspector-tasks-list');
  const addTaskBtn = document.getElementById('inspector-add-task-btn');

  if (dateTitle) {
    const parts = dateStr.split('-');
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    dateTitle.textContent = d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
  }

  if (addTaskBtn) {
    addTaskBtn.onclick = () => openTaskModal(dateStr);
  }

  try {
    const data = await api.get(`/api/calendar/date/${dateStr}`);
    
    if (dateStats) {
      dateStats.textContent = `${data.completed} of ${data.total} tasks completed`;
    }

    if (!tasksContainer) return;

    const exams = data.exams || [];
    const studySessions = data.study_sessions || [];
    const revisions = data.revisions || [];
    const mockTests = data.mock_tests || [];
    const examHtml = exams.map(ex => `
      <div class="focus-card cal-inspector-exam-card" style="border-left: 3px solid #EC4899; background: rgba(236, 72, 153, 0.08);">
        <div class="focus-info" style="width:100%;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <div class="focus-title"><i class="fa-solid fa-graduation-cap" style="color:#F472B6;"></i> ${escapeHtml(ex.linked_syllabus_subject ? `${ex.subject_name} (${ex.linked_syllabus_subject})` : ex.subject_name)} Exam – ${formatExamTimeShort(ex.exam_time)}</div>
            <a href="exams.html" style="font-size:0.74rem; color:var(--cyan-400); text-decoration:none; font-weight:600;">Prep Tracker →</a>
          </div>
          <div class="focus-meta" style="margin-top:4px; flex-wrap:wrap; gap:8px;">
            <span><i class="fa-regular fa-calendar"></i> ${ex.exam_date}</span>
            <span>Units: <strong>${ex.completed_units ?? 0}/${ex.total_units ?? 0}</strong></span>
            <span>${ex.days_left < 0 ? 'Completed' : (ex.days_left === 0 ? 'TODAY' : `${ex.days_left} Days Left`)}</span>
            <span>Readiness: <strong style="color:var(--cyan-400);">${ex.readiness_pct ?? 0}%</strong></span>
          </div>
          ${ex.cheat_sheet ? `<div style="font-size:0.76rem; color:var(--text-secondary); margin-top:6px;">Notes: ${escapeHtml(ex.cheat_sheet)}</div>` : ''}
          <div style="height:5px; border-radius:999px; background:rgba(255,255,255,0.08); margin-top:8px; overflow:hidden;">
            <div style="height:100%; width:${Math.min(100, ex.readiness_pct ?? 0)}%; background:linear-gradient(90deg, #8B5CF6, #22D3EE);"></div>
          </div>
        </div>
      </div>
    `).join('');

    const pracHtml = (data.practical_exams || []).map(pe => `
      <div class="focus-card" style="border-left: 3px solid #F59E0B; background: rgba(245, 158, 11, 0.08);">
        <div class="focus-info">
          <div class="focus-title"><i class="fa-solid fa-flask" style="color:#FBBF24;"></i> Practical: ${escapeHtml(pe.subject_name)} (${formatExamTimeShort(pe.exam_time)})</div>
          <div class="focus-meta"><span>${pe.exam_date}</span>${pe.notes ? ` • <span>${escapeHtml(pe.notes)}</span>` : ''}</div>
        </div>
      </div>
    `).join('');

    const lecHtml = (data.lectures || []).map(l => `
      <div class="focus-card" style="border-left: 3px solid #22D3EE; background: rgba(34, 211, 238, 0.08);">
        <div class="focus-info" style="width:100%;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <div class="focus-title"><i class="fa-solid fa-laptop-code" style="color:#22D3EE;"></i> ${escapeHtml(l.course_name || 'Course')}: #${l.lecture_number} ${escapeHtml(l.title)}</div>
            <a href="courses.html" style="font-size:0.74rem; color:var(--cyan-400); text-decoration:none; font-weight:600;">Open Course →</a>
          </div>
          <div class="focus-meta" style="margin-top:4px; gap:8px; flex-wrap:wrap;">
            <span>${l.planned_date || ''}</span>
            ${l.scheduled_start_time ? `<span>${l.scheduled_start_time}${l.scheduled_end_time ? '–' + l.scheduled_end_time : ''}</span>` : ''}
            <span style="color:${l.status === 'Completed' ? '#34D399' : '#FBBF24'}; font-weight:600;">${escapeHtml(l.status || 'Pending')}</span>
          </div>
        </div>
      </div>
    `).join('');

    if (data.tasks.length === 0 && exams.length === 0 && !(data.practical_exams || []).length && !(data.lectures || []).length && studySessions.length === 0 && revisions.length === 0 && mockTests.length === 0) {
      tasksContainer.innerHTML = `
        <div class="empty-state" style="padding: 24px 0;">
          <i class="fa-regular fa-calendar-xmark empty-state-icon" style="font-size: 2rem;"></i>
          <p>No tasks, exams, revisions, or study sessions for this day.</p>
        </div>
      `;
      return;
    }

    const revHtml = revisions.map(r => `
      <div class="focus-card" style="border-left: 3px solid #A78BFA; background: rgba(139, 92, 246, 0.09);">
        <div class="focus-info">
          <div class="focus-title"><i class="fa-solid fa-repeat" style="color:#A78BFA;"></i> ${escapeHtml(r.chapter_title)} (${escapeHtml(r.subject_name)})</div>
          <div class="focus-meta"><span>${escapeHtml(r.label)}</span> • <strong>${escapeHtml(r.status)}</strong></div>
        </div>
      </div>
    `).join('');

    const mockHtml = mockTests.map(m => `
      <div class="focus-card" style="border-left: 3px solid #F59E0B; background: rgba(245, 158, 11, 0.08);">
        <div class="focus-info">
          <div class="focus-title"><i class="fa-solid fa-file-pen" style="color:#F59E0B;"></i> Mock Test: ${escapeHtml(m.subject_name)}</div>
          <div class="focus-meta"><span>Score: ${m.obtained_marks}/${m.total_marks} (${m.percentage}%)</span></div>
        </div>
      </div>
    `).join('');

    const studyHtml = studySessions.map(ss => `
      <div class="focus-card" style="border-left: 3px solid var(--cyan-400); background: rgba(34, 211, 238, 0.14);">
        <div class="focus-info">
          <div class="focus-title"><i class="fa-solid fa-stopwatch" style="color:var(--cyan-400);"></i> Study Session (${ss.duration_minutes || 0} min)</div>
          <div class="focus-meta">
            <span>${escapeHtml(ss.session_type || 'pomodoro')}</span>
            ${ss.notes ? `<span>• ${escapeHtml(ss.notes)}</span>` : ''}
          </div>
        </div>
      </div>
    `).join('');

    const tasksHtml = data.tasks.map(t => `
      <div class="focus-card ${t.completed ? 'completed' : ''}" style="border-left-color: ${t.completed ? 'var(--success)' : 'var(--primary)'};">
        <input type="checkbox" class="focus-checkbox" ${t.completed ? 'checked' : ''} onchange="toggleCalendarTaskComplete('${t.id}')">
        <div class="focus-info">
          <div class="focus-title">${escapeHtml(t.title)}</div>
          <div class="focus-meta">
            <span><i class="fa-solid fa-tag"></i> ${t.category}</span>
            ${t.start_time ? `<span><i class="fa-regular fa-clock"></i> ${t.start_time}</span>` : ''}
            <span class="badge badge-priority-${t.priority.toLowerCase()}">${t.priority}</span>
          </div>
        </div>
      </div>
    `).join('');

    tasksContainer.innerHTML = examHtml + pracHtml + lecHtml + revHtml + mockHtml + studyHtml + tasksHtml;
  } catch (err) {
    console.error('Failed to load date tasks:', err);
  }
}

async function toggleCalendarTaskComplete(taskId) {
  try {
    await api.patch(`/api/tasks/${taskId}/toggle-complete`);
    loadCalendar();
    loadDateTasks(selectedDateStr);
  } catch (err) {
    showToast('Failed to toggle task', 'error');
  }
}

function escapeHtml(text) {
  if (!text) return '';
  return text.replace(/[&<>"']/g, function(m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}

