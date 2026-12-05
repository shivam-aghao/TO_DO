// Calendar View Logic (Asia/Kolkata, Study / Revision / Exam visual styles, zero duplicates)
const _initTodayIst = () => (window.airaIstToday ? window.airaIstToday() : new Date().toISOString().split('T')[0]);
let selectedDateStr = _initTodayIst();
let currentCalYear = Number(selectedDateStr.slice(0, 4));
let currentCalMonth = Number(selectedDateStr.slice(5, 7)); // 1-12
let currentCalView = 'month';
let lastMonthData = null;
let allTasksCache = [];
let allExamsCache = [];

function formatExamTimeShort(hhmm, endHhmm = '', label = '') {
  if (label) return label;
  const fmtOne = (val) => {
    if (!val) return '';
    const parts = String(val).split(':');
    let h = parseInt(parts[0], 10);
    const m = parseInt(parts[1] || '0', 10);
    if (isNaN(h)) return val;
    const ampm = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    return m ? `${h}:${String(m).padStart(2, '0')} ${ampm}` : `${h} ${ampm}`;
  };
  const s = fmtOne(hhmm);
  const e = fmtOne(endHhmm);
  return e ? `${s}–${e}` : s;
}

function getChipClassForTask(task) {
  const tt = (task.task_type || 'personal').toLowerCase();
  if (tt === 'exam') return 'cal-chip-exam';
  if (tt === 'revision' || tt === 'mock_test') return 'cal-chip-revision';
  if (tt === 'study') return 'cal-chip-study';
  return 'cal-chip-personal';
}

function dedupeDayTasksWithExams(dayTasks, dayExams) {
  if (!dayExams || !dayExams.length) return dayTasks || [];
  return (dayTasks || []).filter(t => (t.task_type || '').toLowerCase() !== 'exam');
}

document.addEventListener('DOMContentLoaded', () => {
  setupCalendarNav();
  setupViewTabs();
  loadCalendar();
  loadDateTasks(selectedDateStr);
  window.addEventListener('aira:task-saved', () => {
    loadCalendar();
    loadDateTasks(selectedDateStr);
  });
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

function stepDateAndReload(daysDelta) {
  const nextStr = window.airaIstDateOffset ? window.airaIstDateOffset(daysDelta, selectedDateStr) : selectedDateStr;
  selectedDateStr = nextStr;
  currentCalYear = Number(nextStr.slice(0, 4));
  currentCalMonth = Number(nextStr.slice(5, 7));
  loadCalendar();
  loadDateTasks(selectedDateStr);
}

function setupCalendarNav() {
  const prevBtn = document.getElementById('cal-prev-btn');
  const nextBtn = document.getElementById('cal-next-btn');
  const todayBtn = document.getElementById('cal-today-btn');

  if (prevBtn) {
    prevBtn.addEventListener('click', () => {
      if (currentCalView === 'week') return stepDateAndReload(-7);
      if (currentCalView === 'day') return stepDateAndReload(-1);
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
      if (currentCalView === 'week') return stepDateAndReload(7);
      if (currentCalView === 'day') return stepDateAndReload(1);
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
      const todayStr = _initTodayIst();
      selectedDateStr = todayStr;
      currentCalYear = Number(todayStr.slice(0, 4));
      currentCalMonth = Number(todayStr.slice(5, 7));
      loadCalendar();
      loadDateTasks(selectedDateStr);
    });
  }
}

window.loadCalendar = async function () {
  const monthTitle = document.getElementById('cal-month-title');
  const gridContainer = document.getElementById('calendar-grid');
  if (!gridContainer) return;

  try {
    const [data, tasks, exams] = await Promise.all([
      api.get(`/api/calendar/month?year=${currentCalYear}&month=${currentCalMonth}`),
      api.get('/api/tasks').catch(() => []),
      api.get('/api/exams/subjects').catch(() => [])
    ]);
    lastMonthData = data;
    allTasksCache = tasks || [];
    allExamsCache = exams || [];

    if (monthTitle) {
      monthTitle.textContent = `${data.month_name} ${data.year} (IST)`;
    }

    renderActiveCalendarView();
  } catch (err) {
    console.error('Failed to load calendar:', err);
    showToast('Failed to load calendar', 'error');
  }
};

window.openCalendarTaskById = function (taskId) {
  const full = allTasksCache.find(t => t.id === taskId);
  if (full && window.openTaskDetailDialog) {
    window.openTaskDetailDialog(full, () => {
      loadCalendar();
      loadDateTasks(selectedDateStr);
    });
    return;
  }
  api.get(`/api/tasks/${taskId}`).then(t => {
    if (window.openTaskDetailDialog) {
      window.openTaskDetailDialog(t, () => {
        loadCalendar();
        loadDateTasks(selectedDateStr);
      });
    }
  }).catch(() => {});
};

window.openCalendarExamById = function (examId) {
  const ex = allExamsCache.find(e => e.id === examId);
  if (!ex) return;
  const linkedExamTask = allTasksCache.find(t => (t.task_date || '') === (ex.exam_date || '').slice(0, 10) && (t.task_type || '').toLowerCase() === 'exam');

  let dlg = document.getElementById('aira-cal-exam-dialog');
  if (!dlg) {
    dlg = document.createElement('dialog');
    dlg.id = 'aira-cal-exam-dialog';
    dlg.className = 'aira-dialog';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'cal-ex-title');
    dlg.innerHTML = `
      <div class="modal-header">
        <h3 id="cal-ex-title">Examination Details</h3>
        <button type="button" class="modal-close" id="cal-ex-close" aria-label="Close">&times;</button>
      </div>
      <div class="modal-body" id="cal-ex-body" style="display:flex; flex-direction:column; gap:12px;"></div>
      <div class="modal-footer" id="cal-ex-footer"></div>
    `;
    document.body.appendChild(dlg);
    document.getElementById('cal-ex-close')?.addEventListener('click', () => dlg.close());
  }

  const label = ex.subject_code && ex.subject_code !== ex.subject_name
    ? `${ex.subject_code} (${ex.subject_name})`
    : ex.subject_name;
  document.getElementById('cal-ex-title').textContent = label;
  const timeStr = formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label);
  const daysTxt = ex.days_left < 0 ? 'Completed' : (ex.days_left === 0 ? 'TODAY' : `${ex.days_left} day(s) remaining`);

  document.getElementById('cal-ex-body').innerHTML = `
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <span class="badge badge-type-exam">Examination</span>
      <span class="badge badge-priority-${(ex.priority || 'high').toLowerCase()}">${escapeHtml(ex.priority || 'High')} Priority</span>
      <span class="badge badge-time">${escapeHtml(daysTxt)}</span>
    </div>
    <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; font-size:0.84rem;">
      <div style="padding:10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
        <div style="font-size:0.72rem; color:var(--text-muted);">EXAM DATE</div>
        <strong>${escapeHtml(ex.exam_date)}</strong>
      </div>
      <div style="padding:10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
        <div style="font-size:0.72rem; color:var(--text-muted);">TIME (IST)</div>
        <strong>${escapeHtml(timeStr)}</strong>
      </div>
    </div>
    <div style="font-size:0.84rem;">
      Units: <strong>${ex.completed_units ?? 0} / ${ex.total_units ?? 0}</strong> &nbsp;•&nbsp; Readiness: <strong style="color:var(--cyan-400);">${ex.readiness_pct ?? 0}%</strong>
    </div>
    ${ex.cheat_sheet ? `<div style="padding:10px; border-radius:10px; background:rgba(139,92,246,0.08); border:1px solid var(--border); font-size:0.82rem;">${escapeHtml(ex.cheat_sheet)}</div>` : ''}
  `;

  const footer = document.getElementById('cal-ex-footer');
  footer.innerHTML = `
    ${linkedExamTask ? `<button type="button" class="btn btn-secondary btn-sm" id="cal-ex-task-btn">Open Exam Task</button>` : ''}
    <a href="exams.html" class="btn btn-primary btn-sm">Open Exam Prep Tracker →</a>
  `;
  if (linkedExamTask) {
    document.getElementById('cal-ex-task-btn')?.addEventListener('click', () => {
      dlg.close();
      window.openCalendarTaskById(linkedExamTask.id);
    });
  }
  dlg.showModal();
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
  const monthTitle = document.getElementById('cal-month-title');

  if (currentCalView === 'week') {
    const [sy, sm, sd] = selectedDateStr.split('-').map(Number);
    const baseUtc = new Date(Date.UTC(sy, sm - 1, sd));
    const dayIdx = (baseUtc.getUTCDay() + 6) % 7; // Mon=0
    const weekDays = [];
    for (let i = 0; i < 7; i++) {
      weekDays.push(window.airaIstDateOffset(i - dayIdx, selectedDateStr));
    }
    if (monthTitle) monthTitle.textContent = `Week of ${weekDays[0]} – ${weekDays[6]} (IST)`;

    gridContainer.innerHTML = `<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(165px, 1fr)); gap:10px;">
      ${weekDays.map(ds => {
        const dayEx = allExamsCache.filter(e => (e.exam_date || '').slice(0, 10) === ds);
        const rawDayTasks = allTasksCache.filter(t => (t.task_date || '').slice(0, 10) === ds);
        const dayTasks = dedupeDayTasksWithExams(rawDayTasks, dayEx);
        const [y, m, d] = ds.split('-').map(Number);
        const label = new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'short', month: 'short', day: 'numeric' });
        const isToday = ds === _initTodayIst();
        return `
          <div class="calendar-day-cell ${isToday ? 'today' : ''} ${ds === selectedDateStr ? 'selected' : ''} ${dayEx.length ? 'has-exam' : ''}" onclick="selectCalendarDate('${ds}')" style="min-height:160px; justify-content:flex-start; gap:4px;">
            <div style="font-weight:700; font-size:0.82rem; color:#fff; margin-bottom:4px;">${label}</div>
            <div class="cal-events-stack">
              ${dayEx.map(ex => `<button type="button" class="cal-event-chip cal-chip-exam" onclick="event.stopPropagation(); openCalendarExamById('${ex.id}')">${escapeHtml(ex.subject_code || ex.subject_name)} (${escapeHtml(formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label))})</button>`).join('')}
              ${dayTasks.map(t => `<button type="button" class="cal-event-chip ${getChipClassForTask(t)} ${t.completed ? 'is-completed' : ''}" onclick="event.stopPropagation(); openCalendarTaskById('${t.id}')" title="${escapeHtml(t.title)}">${t.start_time ? escapeHtml(t.start_time) + ' ' : ''}${escapeHtml(t.title)}</button>`).join('')}
            </div>
            ${(!dayEx.length && !dayTasks.length) ? '<div style="font-size:0.72rem; color:var(--text-muted); margin-top:8px;">No events</div>' : ''}
          </div>
        `;
      }).join('')}
    </div>`;
  } else if (currentCalView === 'day') {
    const dData = await api.get(`/api/calendar/date/${selectedDateStr}`).catch(() => ({ tasks: [], exams: [], study_sessions: [] }));
    const dayExams = dData.exams || [];
    const dayTasks = dedupeDayTasksWithExams(dData.tasks || [], dayExams);
    if (monthTitle) monthTitle.textContent = `${selectedDateStr} Daily Schedule (IST)`;

    gridContainer.innerHTML = `
      <div style="padding: 4px 0; display:flex; flex-direction:column; gap:10px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <h3 style="margin:0; color:#fff;">${selectedDateStr} • Asia/Kolkata</h3>
          <button type="button" class="btn btn-primary btn-sm" onclick="openTaskModal('${selectedDateStr}')"><i class="fa-solid fa-plus"></i> Add Task</button>
        </div>
        ${dayExams.map(ex => `
          <div onclick="openCalendarExamById('${ex.id}')" style="cursor:pointer; padding:14px; border-radius:12px; background:rgba(236,72,153,0.14); border:1px solid rgba(236,72,153,0.45);">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <strong style="color:#FBCFE8;"><i class="fa-solid fa-graduation-cap"></i> ${escapeHtml(ex.subject_code || ex.subject_name)} Examination</strong>
              <span class="badge badge-type-exam">${escapeHtml(formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label))}</span>
            </div>
            <div style="font-size:0.82rem; color:var(--text-secondary); margin-top:4px;">Units: ${ex.completed_units}/${ex.total_units} • Readiness: ${ex.readiness_pct}% • ${ex.days_left < 0 ? 'Completed' : (ex.days_left === 0 ? 'TODAY' : ex.days_left + 'd left')}</div>
          </div>
        `).join('')}
        ${dayTasks.length ? dayTasks.map(t => {
          const tt = (t.task_type || 'personal').toLowerCase();
          const borderCol = tt === 'revision' ? '#A855F7' : (tt === 'study' ? '#22D3EE' : '#60A5FA');
          return `
            <div onclick="openCalendarTaskById('${t.id}')" style="cursor:pointer; padding:12px 14px; border-radius:10px; background:rgba(255,255,255,0.04); border:1px solid var(--border); border-left:4px solid ${borderCol}; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; ${t.completed ? 'opacity:0.6;' : ''}">
              <div>
                <div style="font-weight:700; color:#fff; ${t.completed ? 'text-decoration:line-through;' : ''}">${escapeHtml(t.title)}</div>
                <div style="font-size:0.78rem; color:var(--text-muted); margin-top:2px;">
                  ${t.subject ? escapeHtml(t.subject) : escapeHtml(t.category || 'Personal')}
                  ${t.unit_number ? ' • ' + escapeHtml(t.unit_number) : ''}
                  ${t.estimated_minutes ? ' • ' + t.estimated_minutes + 'm' : ''}
                </div>
              </div>
              <div style="display:flex; align-items:center; gap:6px;">
                <span class="badge badge-type-${escapeHtml(tt)}">${tt === 'revision' ? 'Revision' : (tt === 'study' ? 'Study' : 'Personal')}</span>
                <span style="font-size:0.78rem; color:var(--cyan-400);">${t.start_time || 'Anytime'} • ${escapeHtml(t.priority || 'Medium')}</span>
              </div>
            </div>
          `;
        }).join('') : (!dayExams.length ? '<div style="color:var(--text-muted); font-size:0.86rem; padding:16px 0;">No tasks or exams on this date.</div>' : '')}
      </div>
    `;
  } else if (currentCalView === 'agenda') {
    const items = [];
    const examDateSet = new Set();
    allExamsCache.forEach(ex => {
      const ed = (ex.exam_date || '').slice(0, 10);
      examDateSet.add(ed);
      items.push({
        kind: 'exam',
        id: ex.id,
        date: ed,
        time: ex.exam_time || '14:00',
        title: `${ex.subject_code || ex.subject_name} Exam`,
        sub: `${formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label)} • ${ex.completed_units}/${ex.total_units} units • ${ex.readiness_pct}% ready`,
        color: '#EC4899',
        badge: 'Exam'
      });
    });
    allTasksCache.forEach(t => {
      const tt = (t.task_type || 'personal').toLowerCase();
      const td = (t.task_date || '').slice(0, 10);
      if (tt === 'exam' && examDateSet.has(td)) return;
      items.push({
        kind: 'task',
        id: t.id,
        date: td || 'Unscheduled',
        time: t.start_time || '23:59',
        title: t.title,
        sub: `${t.subject || t.category || 'Personal'}${t.unit_number ? ' • ' + t.unit_number : ''}${t.estimated_minutes ? ' • ' + t.estimated_minutes + 'm' : ''} • ${t.completed ? 'Completed' : (t.task_status || 'Pending')}`,
        color: tt === 'revision' ? '#A855F7' : (tt === 'study' ? '#22D3EE' : '#60A5FA'),
        badge: tt === 'revision' ? 'Revision' : (tt === 'study' ? 'Study' : 'Personal'),
        completed: t.completed
      });
    });
    items.sort((a, b) => `${a.date} ${a.time}`.localeCompare(`${b.date} ${b.time}`));
    gridContainer.innerHTML = items.length ? `
      <div style="display:flex; flex-direction:column; gap:8px; max-height:620px; overflow-y:auto;">
        ${items.map(it => `
          <div onclick="${it.kind === 'exam' ? `openCalendarExamById('${it.id}')` : `openCalendarTaskById('${it.id}')`}" style="cursor:pointer; display:flex; justify-content:space-between; align-items:center; padding:12px 14px; border-radius:10px; background:rgba(255,255,255,0.03); border-left:3px solid ${it.color}; ${it.completed ? 'opacity:0.55;' : ''}">
            <div>
              <div style="font-weight:700; color:#fff; ${it.completed ? 'text-decoration:line-through;' : ''}">${escapeHtml(it.title)}</div>
              <div style="font-size:0.76rem; color:var(--text-muted);">${it.date} • ${escapeHtml(it.sub)}</div>
            </div>
            <span style="font-size:0.72rem; padding:3px 8px; border-radius:999px; background:rgba(255,255,255,0.08);">${it.badge}</span>
          </div>
        `).join('')}
      </div>
    ` : '<div style="color:var(--text-muted); padding:20px;">No agenda items.</div>';
  }
}

function renderCalendarGrid(data) {
  const gridContainer = document.getElementById('calendar-grid');
  if (!gridContainer) return;

  const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  let html = weekdays.map(w => `<div class="calendar-weekday">${w}</div>`).join('');

  for (let i = 0; i < data.first_weekday; i++) {
    html += `<div class="calendar-day-cell empty"></div>`;
  }

  const todayStr = _initTodayIst();

  data.days.forEach(d => {
    const isToday = d.date === todayStr;
    const isSelected = d.date === selectedDateStr;
    const exams = d.exams || [];
    const hasExam = exams.length > 0;

    const examChips = exams.map(ex => {
      const label = ex.subject_code && ex.subject_code !== ex.subject_name ? ex.subject_code : ex.subject_name;
      const tShort = formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label);
      return `<button type="button" class="cal-event-chip cal-chip-exam" onclick="event.stopPropagation(); openCalendarExamById('${ex.id}')" title="Exam: ${escapeHtml(label)} (${escapeHtml(tShort)})">${escapeHtml(label)} (${escapeHtml(tShort)})</button>`;
    }).join('');

    const dayEvents = dedupeDayTasksWithExams(d.events || [], exams);
    const maxVisible = hasExam ? 2 : 3;
    const visibleEvents = dayEvents.slice(0, maxVisible);
    const extraCount = Math.max(0, dayEvents.length - visibleEvents.length);

    const taskChips = visibleEvents.map(ev => `
      <button type="button" class="cal-event-chip ${getChipClassForTask(ev)} ${ev.completed ? 'is-completed' : ''}" onclick="event.stopPropagation(); openCalendarTaskById('${ev.id}')" title="${escapeHtml(ev.title)}">
        ${escapeHtml(ev.title)}
      </button>
    `).join('');

    const extraLabel = extraCount > 0 ? `<div class="cal-more-label">+${extraCount} more</div>` : '';

    html += `
      <div class="calendar-day-cell ${isToday ? 'today' : ''} ${isSelected ? 'selected' : ''} ${hasExam ? 'has-exam' : ''}" 
           onclick="selectCalendarDate('${d.date}')" id="day-${d.date}">
        <div class="cell-top">
          <span class="cell-number">${d.day}</span>
          <span class="cell-indicator ${d.indicator}" title="${d.indicator} productivity"></span>
        </div>
        <div class="cal-events-stack">
          ${examChips}${taskChips}${extraLabel}
        </div>
        <div class="cell-bottom">
          <span>${d.total_tasks > 0 ? `${d.completed_tasks}/${d.total_tasks}` : (hasExam ? 'Exam' : '-')}</span>
          ${d.total_tasks > 0 ? `<span class="cell-completion-pct">${Math.round(d.completion_rate)}%</span>` : ''}
        </div>
      </div>
    `;
  });

  gridContainer.innerHTML = html;
}

window.selectCalendarDate = function (dateStr) {
  selectedDateStr = dateStr;
  document.querySelectorAll('.calendar-day-cell').forEach(c => c.classList.remove('selected'));
  const cell = document.getElementById(`day-${dateStr}`);
  if (cell) cell.classList.add('selected');
  if (currentCalView === 'day' || currentCalView === 'week') {
    renderActiveCalendarView();
  }
  loadDateTasks(dateStr);
};

async function loadDateTasks(dateStr) {
  const dateTitle = document.getElementById('inspector-date-title');
  const dateStats = document.getElementById('inspector-stats-text');
  const tasksContainer = document.getElementById('inspector-tasks-list');
  const addTaskBtn = document.getElementById('inspector-add-task-btn');

  if (dateTitle) {
    const parts = dateStr.split('-').map(Number);
    const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    dateTitle.textContent = d.toLocaleDateString('en-US', { timeZone: 'UTC', weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
  }

  if (addTaskBtn) {
    addTaskBtn.onclick = () => openTaskModal(dateStr);
  }

  try {
    const data = await api.get(`/api/calendar/date/${dateStr}`);
    const exams = data.exams || [];
    const visibleTasks = dedupeDayTasksWithExams(data.tasks || [], exams);

    if (dateStats) {
      const doneCnt = visibleTasks.filter(t => t.completed).length;
      dateStats.textContent = `${doneCnt} of ${visibleTasks.length} tasks completed${exams.length ? ` • ${exams.length} exam` : ''}`;
    }

    if (!tasksContainer) return;

    const studySessions = data.study_sessions || [];
    const examHtml = exams.map(ex => `
      <div class="focus-card cal-inspector-exam-card" style="cursor:pointer; border-left: 3px solid #EC4899; background: rgba(236, 72, 153, 0.10);" onclick="openCalendarExamById('${ex.id}')">
        <div class="focus-info" style="width:100%;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <div class="focus-title"><i class="fa-solid fa-graduation-cap" style="color:#F472B6;"></i> ${escapeHtml(ex.subject_code || ex.subject_name)} Exam</div>
            <span class="badge badge-type-exam">${escapeHtml(formatExamTimeShort(ex.exam_time, ex.exam_time_end, ex.exam_time_label))}</span>
          </div>
          <div class="focus-meta" style="margin-top:4px; flex-wrap:wrap; gap:8px;">
            <span>Units: <strong>${ex.completed_units ?? 0}/${ex.total_units ?? 0}</strong></span>
            <span>${ex.days_left < 0 ? 'Completed' : (ex.days_left === 0 ? 'TODAY' : `${ex.days_left} Days Left`)}</span>
            <span>Readiness: <strong style="color:var(--cyan-400);">${ex.readiness_pct ?? 0}%</strong></span>
          </div>
        </div>
      </div>
    `).join('');

    const tasksHtml = visibleTasks.map(t => {
      const tt = (t.task_type || 'personal').toLowerCase();
      const borderCol = t.completed ? 'var(--success)' : (tt === 'revision' ? '#A855F7' : (tt === 'study' ? '#22D3EE' : 'var(--primary)'));
      return `
        <div class="focus-card ${t.completed ? 'completed' : ''}" style="cursor:pointer; border-left: 3px solid ${borderCol};" onclick="openCalendarTaskById('${t.id}')">
          <input type="checkbox" class="focus-checkbox" ${t.completed ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleCalendarTaskComplete('${t.id}')">
          <div class="focus-info" style="flex:1;">
            <div class="focus-title">${escapeHtml(t.title)}</div>
            <div class="focus-meta" style="flex-wrap:wrap; gap:6px;">
              <span class="badge badge-type-${escapeHtml(tt)}">${tt === 'revision' ? 'Revision' : (tt === 'study' ? 'Study' : 'Personal')}</span>
              ${t.subject ? `<span>${escapeHtml(t.subject)}</span>` : `<span>${escapeHtml(t.category || 'Personal')}</span>`}
              ${t.start_time ? `<span><i class="fa-regular fa-clock"></i> ${escapeHtml(t.start_time)}${t.estimated_minutes ? ` (${t.estimated_minutes}m)` : ''}</span>` : ''}
            </div>
          </div>
          ${!t.completed ? `<button type="button" class="action-btn" title="Reschedule" onclick="event.stopPropagation(); rescheduleCalendarTaskById('${t.id}')"><i class="fa-regular fa-calendar-plus"></i></button>` : ''}
        </div>
      `;
    }).join('');

    const studyHtml = studySessions.map(ss => `
      <div class="focus-card" style="border-left: 3px solid var(--cyan-400); background: rgba(34, 211, 238, 0.12);">
        <div class="focus-info">
          <div class="focus-title"><i class="fa-solid fa-stopwatch" style="color:var(--cyan-400);"></i> Study Session (${ss.duration_minutes || 0} min)</div>
          <div class="focus-meta"><span>${escapeHtml(ss.session_type || 'pomodoro')}</span>${ss.notes ? ` • <span>${escapeHtml(ss.notes)}</span>` : ''}</div>
        </div>
      </div>
    `).join('');

    if (!examHtml && !tasksHtml && !studyHtml) {
      tasksContainer.innerHTML = `
        <div class="empty-state" style="padding: 24px 0;">
          <i class="fa-regular fa-calendar-xmark empty-state-icon" style="font-size: 2rem;"></i>
          <p>No tasks or exams for this day.</p>
        </div>
      `;
      return;
    }

    tasksContainer.innerHTML = examHtml + tasksHtml + studyHtml;
  } catch (err) {
    console.error('Failed to load date tasks:', err);
  }
}

window.rescheduleCalendarTaskById = function (taskId) {
  const full = allTasksCache.find(t => t.id === taskId);
  if (full && window.openRescheduleDialog) {
    window.openRescheduleDialog(full, () => {
      loadCalendar();
      loadDateTasks(selectedDateStr);
    });
  }
};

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
  return String(text).replace(/[&<>"']/g, function (m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}
