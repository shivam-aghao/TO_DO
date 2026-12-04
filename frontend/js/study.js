// Study Mode Engine & UI Controller
let timerState = 'stopped'; // 'stopped', 'running', 'paused'
let timerMode = 'pomodoro'; // 'pomodoro', 'custom', 'stopwatch'
let pomodoroPhase = 'study'; // 'study', 'short_break', 'long_break'
let pomodoroCycleCount = 0;

// Default Pomodoro Settings (in minutes)
let pomodoroSettings = {
  study: 25,
  shortBreak: 5,
  longBreak: 15,
  cyclesBeforeLongBreak: 4
};

let customDurationMinutes = 45;
let timerSecondsRemaining = 25 * 60;
let stopwatchSecondsElapsed = 0;
let activeFocusSeconds = 0; // Counts ONLY active running focus seconds (never paused time!)
let timerInterval = null;
let currentSessionStartTime = null;

let studyLineChartInstance = null;
let studyDistChartInstance = null;

document.addEventListener('DOMContentLoaded', () => {
  setupTimerModeButtons();
  setupTimerControls();
  setupFocusMode();
  setupSubjectAndGoalModals();
  loadStudySubjects();
  loadStudyCourses();
  loadLinkedTasksDropdown();
  loadStudyDashboard();
  loadSubjectProgress();
  loadStudyGoals();
  loadStudyAnalytics();
  loadStudyHeatmap();
});

// --- TIMER CONTROLS & ENGINE ---

function setupTimerModeButtons() {
  const modeBtns = document.querySelectorAll('[data-timer-mode]');
  modeBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      if (timerState === 'running') {
        if (!confirm('A session is currently running. Switch mode and reset timer?')) return;
      }
      modeBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      timerMode = btn.getAttribute('data-timer-mode');
      resetTimer();
    });
  });

  // Quick presets (25m Focus, 5m Short Break, 50m Deep Work, 10m Long Break) & Custom input
  const customInput = document.getElementById('custom-timer-minutes-input');
  document.querySelectorAll('#study-quick-presets [data-preset-mins]').forEach(btn => {
    btn.addEventListener('click', () => {
      if (timerState === 'running' && !confirm('Switch preset and reset timer?')) return;
      const mins = parseInt(btn.getAttribute('data-preset-mins'), 10) || 25;
      const phase = btn.getAttribute('data-preset-phase') || 'study';
      clearInterval(timerInterval);
      timerState = 'stopped';
      if (phase === 'short_break') {
        timerMode = 'pomodoro';
        pomodoroPhase = 'short_break';
        pomodoroSettings.shortBreak = mins;
      } else if (phase === 'long_break') {
        timerMode = 'pomodoro';
        pomodoroPhase = 'long_break';
        pomodoroSettings.longBreak = mins;
      } else if (phase === 'deep') {
        timerMode = 'custom';
        if (customInput) customInput.value = mins;
      } else {
        timerMode = 'pomodoro';
        pomodoroPhase = 'study';
        pomodoroSettings.study = mins;
      }
      modeBtns.forEach(b => b.classList.toggle('active', b.getAttribute('data-timer-mode') === timerMode));
      resetTimer();
    });
  });
  if (customInput) {
    customInput.addEventListener('change', () => {
      timerMode = 'custom';
      modeBtns.forEach(b => b.classList.toggle('active', b.getAttribute('data-timer-mode') === 'custom'));
      if (timerState !== 'running') resetTimer();
    });
  }
}

function setupTimerControls() {
  const startPauseBtn = document.getElementById('timer-start-pause-btn');
  const stopBtn = document.getElementById('timer-stop-btn');
  const resetBtn = document.getElementById('timer-reset-btn');

  if (startPauseBtn) {
    startPauseBtn.addEventListener('click', () => {
      if (timerState === 'stopped' || timerState === 'paused') {
        startTimer();
      } else if (timerState === 'running') {
        pauseTimer();
      }
    });
  }

  if (stopBtn) {
    stopBtn.addEventListener('click', () => {
      if (timerState === 'stopped') return;
      if (confirm('Finish and record this study session?')) {
        finishSession(false);
      }
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      if (timerState === 'running') {
        if (!confirm('Are you sure you want to reset the current timer?')) return;
      }
      resetTimer();
    });
  }
}

function startTimer() {
  if (timerState === 'stopped') {
    currentSessionStartTime = new Date();
  }
  timerState = 'running';
  updateTimerUI();

  clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    if (timerMode === 'stopwatch') {
      stopwatchSecondsElapsed++;
      activeFocusSeconds++;
      renderClockDisplay(stopwatchSecondsElapsed);
    } else {
      if (timerSecondsRemaining > 0) {
        timerSecondsRemaining--;
        if (!(timerMode === 'pomodoro' && (pomodoroPhase === 'short_break' || pomodoroPhase === 'long_break'))) {
          activeFocusSeconds++;
        }
        renderClockDisplay(timerSecondsRemaining);
      } else {
        // Countdown reached zero!
        handleTimerComplete();
      }
    }
  }, 1000);
}

function pauseTimer() {
  timerState = 'paused';
  clearInterval(timerInterval);
  updateTimerUI();
}

function resetTimer() {
  clearInterval(timerInterval);
  timerState = 'stopped';
  stopwatchSecondsElapsed = 0;
  activeFocusSeconds = 0;
  currentSessionStartTime = null;

  if (timerMode === 'pomodoro') {
    if (pomodoroPhase === 'study') {
      timerSecondsRemaining = pomodoroSettings.study * 60;
    } else if (pomodoroPhase === 'short_break') {
      timerSecondsRemaining = pomodoroSettings.shortBreak * 60;
    } else {
      timerSecondsRemaining = pomodoroSettings.longBreak * 60;
    }
  } else if (timerMode === 'custom') {
    const customInput = document.getElementById('custom-timer-minutes-input');
    const mins = customInput ? parseInt(customInput.value, 10) || 45 : 45;
    timerSecondsRemaining = mins * 60;
  } else {
    timerSecondsRemaining = 0;
  }

  renderClockDisplay(timerMode === 'stopwatch' ? 0 : timerSecondsRemaining);
  updateTimerUI();
}

function handleTimerComplete() {
  clearInterval(timerInterval);
  playChimeSound();

  if (timerMode === 'pomodoro') {
    if (pomodoroPhase === 'study') {
      pomodoroCycleCount++;
      finishSession(true); // Auto-save study session

      // Transition to break
      if (pomodoroCycleCount % pomodoroSettings.cyclesBeforeLongBreak === 0) {
        pomodoroPhase = 'long_break';
        timerSecondsRemaining = pomodoroSettings.longBreak * 60;
        showToast('Great job! 4 sessions completed. Time for a long break (15 min) ☕', 'success');
      } else {
        pomodoroPhase = 'short_break';
        timerSecondsRemaining = pomodoroSettings.shortBreak * 60;
        showToast('Study session complete! Take a short break (5 min) 🧘', 'success');
      }
    } else {
      // Break is over
      pomodoroPhase = 'study';
      timerSecondsRemaining = pomodoroSettings.study * 60;
      showToast('Break is over! Ready for the next study sprint? 🎯', 'info');
    }
    timerState = 'stopped';
    renderClockDisplay(timerSecondsRemaining);
    updateTimerUI();
  } else {
    // Custom timer reached zero
    finishSession(true);
    resetTimer();
  }
}

async function finishSession(completedNormally = true) {
  clearInterval(timerInterval);
  const now = new Date();
  const startTime = currentSessionStartTime || new Date(now.getTime() - 25 * 60000);

  // Compute actual duration strictly from active focus seconds (never paused time!)
  const durationMinutes = Math.max(1, Math.round(activeFocusSeconds / 60));

  const subjectSelect = document.getElementById('timer-subject-select');
  const courseSelect = document.getElementById('timer-course-select');
  const taskSelect = document.getElementById('timer-task-select');

  const subjectId = subjectSelect ? subjectSelect.value || null : null;
  const courseId = courseSelect ? courseSelect.value || null : null;
  const taskId = taskSelect ? taskSelect.value || null : null;
  const courseName = courseSelect && courseSelect.selectedIndex > 0 ? courseSelect.options[courseSelect.selectedIndex].text : '';

  const payload = {
    subject_id: subjectId,
    course_id: courseId,
    task_id: taskId,
    start_time: startTime.toISOString(),
    end_time: now.toISOString(),
    duration_minutes: durationMinutes,
    session_type: timerMode,
    notes: `Completed ${timerMode} focus session` + (courseName ? ` (${courseName})` : ''),
    completed: completedNormally,
    mark_task_completed: Boolean(taskId)
  };

  try {
    const createdSession = await api.post('/api/study/sessions', payload);
    showSessionCelebrationModal(createdSession);
    
    // Refresh study stats and dashboard
    loadStudyDashboard();
    loadSubjectProgress();
    loadStudyAnalytics();
    loadStudyHeatmap();
    if (window.loadDashboard) window.loadDashboard();
  } catch (err) {
    showToast('Failed to record session in database', 'error');
  }

  resetTimer();
}

function updateTimerUI() {
  const startPauseBtn = document.getElementById('timer-start-pause-btn');
  const badge = document.getElementById('timer-status-badge');

  if (startPauseBtn) {
    if (timerState === 'running') {
      startPauseBtn.innerHTML = '<i class="fa-solid fa-pause"></i> Pause';
      startPauseBtn.className = 'btn btn-warning btn-timer-primary';
    } else if (timerState === 'paused') {
      startPauseBtn.innerHTML = '<i class="fa-solid fa-play"></i> Resume';
      startPauseBtn.className = 'btn btn-primary btn-timer-primary';
    } else {
      startPauseBtn.innerHTML = '<i class="fa-solid fa-play"></i> Start';
      startPauseBtn.className = 'btn btn-primary btn-timer-primary';
    }
  }

  if (badge) {
    if (timerMode === 'pomodoro') {
      if (pomodoroPhase === 'study') {
        badge.textContent = `Study Sprint (Cycle #${pomodoroCycleCount + 1})`;
        badge.style.color = 'var(--primary)';
        badge.style.background = 'var(--primary-light)';
      } else if (pomodoroPhase === 'short_break') {
        badge.textContent = 'Short Break (5m)';
        badge.style.color = 'var(--success)';
        badge.style.background = 'var(--success-light)';
      } else {
        badge.textContent = 'Long Break (15m)';
        badge.style.color = 'var(--info)';
        badge.style.background = 'var(--info-light)';
      }
    } else if (timerMode === 'custom') {
      badge.textContent = 'Custom Study Timer';
      badge.style.color = 'var(--warning)';
      badge.style.background = 'var(--warning-light)';
    } else {
      badge.textContent = 'Stopwatch Mode';
      badge.style.color = '#ec4899';
      badge.style.background = 'rgba(236, 72, 153, 0.15)';
    }
  }

  // Focus mode sync
  const focusStartBtn = document.getElementById('focus-start-pause-btn');
  if (focusStartBtn) {
    focusStartBtn.innerHTML = timerState === 'running' 
      ? '<i class="fa-solid fa-pause"></i> Pause' 
      : '<i class="fa-solid fa-play"></i> Resume';
  }
}

function renderClockDisplay(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  const str = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;

  const clock = document.getElementById('timer-clock');
  const focusClock = document.getElementById('focus-mode-clock-display');

  if (clock) clock.textContent = str;
  if (focusClock) focusClock.textContent = str;
  document.title = timerState === 'running' ? `(${str}) Study Mode — AIRA` : 'Study Mode — AIRA';
}

// Web Audio API Synth Chime
function playChimeSound() {
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
    osc.frequency.setValueAtTime(880.00, ctx.currentTime + 0.15); // A5

    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 1.2);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start();
    osc.stop(ctx.currentTime + 1.2);
  } catch (e) {
    // Audio context policy
  }
}

// --- FOCUS MODE OVERLAY ---

function setupFocusMode() {
  const openBtn = document.getElementById('open-focus-mode-btn');
  const exitBtn = document.getElementById('exit-focus-mode-btn');
  const focusPauseBtn = document.getElementById('focus-start-pause-btn');
  const focusFinishBtn = document.getElementById('focus-finish-btn');
  const overlay = document.getElementById('focus-mode-overlay');

  if (openBtn) {
    openBtn.addEventListener('click', () => {
      syncFocusModeDetails();
      if (overlay) overlay.classList.add('active');
    });
  }

  if (exitBtn) {
    exitBtn.addEventListener('click', () => {
      if (overlay) overlay.classList.remove('active');
    });
  }

  if (focusPauseBtn) {
    focusPauseBtn.addEventListener('click', () => {
      if (timerState === 'running') pauseTimer();
      else startTimer();
    });
  }

  if (focusFinishBtn) {
    focusFinishBtn.addEventListener('click', () => {
      if (confirm('Finish this focus session?')) {
        finishSession(false);
        if (overlay) overlay.classList.remove('active');
      }
    });
  }
}

function syncFocusModeDetails() {
  const subSelect = document.getElementById('timer-subject-select');
  const taskSelect = document.getElementById('timer-task-select');
  const focusSubPill = document.getElementById('focus-mode-subject-pill');
  const focusTaskTitle = document.getElementById('focus-mode-task-title');

  if (subSelect && focusSubPill) {
    const selectedText = subSelect.options[subSelect.selectedIndex]?.text || 'General Study';
    focusSubPill.innerHTML = `<i class="fa-solid fa-book-open"></i> ${selectedText}`;
  }

  if (taskSelect && focusTaskTitle) {
    const selectedTask = taskSelect.options[taskSelect.selectedIndex]?.text || 'Deep Work Session';
    focusTaskTitle.textContent = selectedTask !== '-- Optional Link to Todo Task --' ? selectedTask : 'Deep Work Focus';
  }
}

// --- SESSION CELEBRATION MODAL ---

async function loadStudyCourses() {
  try {
    const courses = await api.get('/api/courses').catch(() => []);
    const sel = document.getElementById('timer-course-select');
    if (sel) {
      sel.innerHTML = '<option value="">-- Optional Link to Course --</option>' +
        (courses || []).map(c => `<option value="${c.id}">${c.name}</option>`).join('');
    }
  } catch (_) {}
}

function showSessionCelebrationModal(session) {
  const modal = document.getElementById('session-complete-modal');
  if (!modal) return;

  document.getElementById('celebrate-subject').textContent = session.subject_name || 'General Study';
  document.getElementById('celebrate-duration').textContent = `${session.duration_minutes} Minutes`;

  // Fetch updated stats for streak and daily total
  api.get('/api/study/today').then(todayStats => {
    document.getElementById('celebrate-streak').textContent = `${todayStats.current_streak} Days 🔥`;
    document.getElementById('celebrate-today-total').textContent = todayStats.today_study_formatted;
  });

  modal.classList.add('active');

  const closeBtn = document.getElementById('celebrate-modal-close');
  if (closeBtn) {
    closeBtn.onclick = () => modal.classList.remove('active');
  }
}

// --- DATA LOADERS ---

async function loadStudySubjects() {
  try {
    const subjects = await api.get('/api/study/subjects');
    const select = document.getElementById('timer-subject-select');
    const goalSelect = document.getElementById('goal-subject-select');

    if (select) {
      select.innerHTML = subjects.map(s => `
        <option value="${s.id}">${s.name}</option>
      `).join('');
    }

    if (goalSelect) {
      goalSelect.innerHTML = subjects.map(s => `
        <option value="${s.id}">${s.name}</option>
      `).join('');
    }
  } catch (err) {
    console.error('Failed to load study subjects:', err);
  }
}

async function loadLinkedTasksDropdown() {
  const select = document.getElementById('timer-task-select');
  if (!select) return;

  try {
    const tasks = await api.get('/api/tasks?status=pending');
    let html = `<option value="">-- Optional Link to Todo Task --</option>`;
    tasks.forEach(t => {
      html += `<option value="${t.id}">${escapeHtml(t.title)} (${t.category})</option>`;
    });
    select.innerHTML = html;
  } catch (err) {
    console.error('Failed to load tasks for study timer:', err);
  }
}

async function loadStudyDashboard() {
  try {
    const [today, weekly, monthly, streak, score] = await Promise.all([
      api.get('/api/study/today'),
      api.get('/api/study/weekly'),
      api.get('/api/study/monthly'),
      api.get('/api/study/streak'),
      api.get('/api/study/score')
    ]);

    // Cards
    const todayEl = document.getElementById('study-stat-today');
    const weeklyEl = document.getElementById('study-stat-weekly');
    const monthlyEl = document.getElementById('study-stat-monthly');
    const streakEl = document.getElementById('study-stat-streak');
    const focusEl = document.getElementById('study-stat-focus');
    const avgDurationEl = document.getElementById('study-stat-avg-duration');
    const scoreEl = document.getElementById('study-stat-score');

    if (todayEl) todayEl.textContent = today.today_study_formatted;
    if (weeklyEl) weeklyEl.textContent = weekly.this_week_formatted;
    if (monthlyEl) monthlyEl.textContent = monthly.total_formatted;
    if (streakEl) streakEl.textContent = `${streak.current_streak} Days`;
    if (focusEl) focusEl.textContent = today.focus_time_formatted;
    if (avgDurationEl) avgDurationEl.textContent = `${today.avg_session_duration_minutes}m`;
    if (scoreEl) scoreEl.textContent = `${score.score} / 100`;

    // Weekly Study Goal Card
    const weekTargetEl = document.getElementById('weekly-goal-target');
    const weekCurrentEl = document.getElementById('weekly-goal-current');
    const weekPctEl = document.getElementById('weekly-goal-pct');
    const weekFill = document.getElementById('weekly-goal-fill');

    if (weekTargetEl) weekTargetEl.textContent = weekly.target_formatted;
    if (weekCurrentEl) weekCurrentEl.textContent = weekly.this_week_formatted;
    if (weekPctEl) weekPctEl.textContent = `${Math.round(weekly.progress_percentage)}%`;
    if (weekFill) weekFill.style.width = `${weekly.progress_percentage}%`;
  } catch (err) {
    console.error('Failed to load study dashboard:', err);
  }
}

async function loadSubjectProgress() {
  const container = document.getElementById('subjects-progress-grid');
  if (!container) return;

  try {
    const weekly = await api.get('/api/study/weekly');
    const subjects = weekly.subject_progress || [];

    if (subjects.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <i class="fa-solid fa-book empty-state-icon"></i>
          <p>No subjects found. Create subjects to track study hours!</p>
        </div>
      `;
      return;
    }

    container.innerHTML = subjects.map(s => `
      <div class="subject-card">
        <div class="subject-card-header">
          <div class="subject-badge-title">
            <div class="subject-icon-box" style="background: ${s.color};">
              <i class="fa-solid fa-${s.icon}"></i>
            </div>
            <div>
              <div class="subject-name">${escapeHtml(s.name)}</div>
              <div style="font-size: 0.75rem; color: var(--text-muted);">${escapeHtml(s.description || 'Weekly Target: ' + s.target_formatted)}</div>
            </div>
          </div>
          <button class="action-btn" title="Edit Subject" onclick="openEditSubjectModal('${s.subject_id}')">
            <i class="fa-solid fa-pen-to-square"></i>
          </button>
        </div>

        <div>
          <div class="subject-hours-meta">
            <span class="subject-hours-current">${s.this_week_formatted}</span>
            <span class="subject-hours-target">Target: ${s.target_formatted} (${s.remaining_formatted} left)</span>
          </div>
          <div class="progress-bar-track" style="margin-top: 8px;">
            <div class="progress-bar-fill" style="width: ${s.progress_percentage}%; background: ${s.color};"></div>
          </div>
        </div>

        <div style="display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; color: var(--text-secondary);">
          <span>Progress</span>
          <span style="font-weight: 700; color: var(--text-primary);">${Math.round(s.progress_percentage)}%</span>
        </div>
      </div>
    `).join('');
  } catch (err) {
    console.error('Failed to load subject progress:', err);
  }
}

async function loadStudyGoals() {
  const container = document.getElementById('study-goals-grid');
  if (!container) return;

  try {
    const goals = await api.get('/api/study/goals');

    if (goals.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <i class="fa-solid fa-bullseye empty-state-icon"></i>
          <p>No active study goals. Set a target like "Complete Java Playlist" or "100 Coding Problems"!</p>
        </div>
      `;
      return;
    }

    container.innerHTML = goals.map(g => `
      <div class="goal-card">
        <div class="goal-card-header">
          <div>
            <span class="badge" style="background: ${g.subject_color || 'var(--primary)'}22; color: ${g.subject_color || 'var(--primary)'}; margin-bottom: 6px;">
              ${escapeHtml(g.subject_name || 'General')}
            </span>
            <h4 class="goal-title">${escapeHtml(g.title)}</h4>
          </div>
          <button class="action-btn delete-btn" title="Delete Goal" onclick="deleteStudyGoal('${g.id}')">
            <i class="fa-solid fa-trash-can"></i>
          </button>
        </div>

        ${g.description ? `<p style="font-size: 0.825rem; color: var(--text-secondary); line-height: 1.4;">${escapeHtml(g.description)}</p>` : ''}

        <div class="goal-progress-stats">
          <span style="font-weight: 700; font-size: 1.1rem; color: var(--text-primary);">
            ${Math.round(g.current_value)} / ${Math.round(g.target_value)} ${escapeHtml(g.unit)}
          </span>
          <span style="font-weight: 700; color: var(--primary);">${Math.round(g.progress_percentage)}%</span>
        </div>

        <div class="progress-bar-track">
          <div class="progress-bar-fill" style="width: ${g.progress_percentage}%; background: ${g.subject_color || 'var(--primary)'};"></div>
        </div>

        <div class="goal-actions-row">
          <span style="font-size: 0.775rem; color: var(--text-muted);">
            ${g.deadline ? `<i class="fa-regular fa-clock"></i> Deadline: ${g.deadline}` : 'No deadline'}
          </span>
          <button class="btn btn-secondary" style="padding: 4px 10px; font-size: 0.75rem;" onclick="incrementGoalProgress('${g.id}', ${g.current_value})">
            <i class="fa-solid fa-plus"></i> +1 ${escapeHtml(g.unit)}
          </button>
        </div>
      </div>
    `).join('');
  } catch (err) {
    console.error('Failed to load study goals:', err);
  }
}

async function incrementGoalProgress(goalId, currentVal) {
  try {
    await api.put(`/api/study/goals/${goalId}`, {
      current_value: currentVal + 1
    });
    showToast('Goal progress updated!', 'success');
    loadStudyGoals();
  } catch (err) {
    showToast('Failed to update goal', 'error');
  }
}

async function deleteStudyGoal(goalId) {
  if (confirm('Delete this study goal?')) {
    try {
      await api.delete(`/api/study/goals/${goalId}`);
      showToast('Goal deleted', 'info');
      loadStudyGoals();
    } catch (err) {
      showToast('Failed to delete goal', 'error');
    }
  }
}

// --- STUDY ANALYTICS & HEATMAP ---

async function loadStudyAnalytics() {
  try {
    const data = await api.get('/api/study/analytics');

    // Weekly comparison badge
    const thisWeekEl = document.getElementById('compare-this-week');
    const lastWeekEl = document.getElementById('compare-last-week');
    const changeBadge = document.getElementById('compare-pct-badge');

    if (thisWeekEl) thisWeekEl.textContent = data.this_week_formatted;
    if (lastWeekEl) lastWeekEl.textContent = data.last_week_formatted;
    if (changeBadge) {
      const up = data.pct_change >= 0;
      changeBadge.innerHTML = `${up ? '↑' : '↓'} ${Math.abs(data.pct_change)}%`;
      changeBadge.style.color = up ? 'var(--success)' : 'var(--danger)';
      changeBadge.style.background = up ? 'var(--success-light)' : 'var(--danger-light)';
    }

    renderStudyHoursLineChart(data.daily_chart);
    renderSubjectDistChart(data.distribution);
  } catch (err) {
    console.error('Failed to load study analytics:', err);
  }
}

function renderStudyHoursLineChart(dailyData) {
  const ctx = document.getElementById('studyHoursChart');
  if (!ctx) return;

  const labels = dailyData.map(d => `${d.day} (${d.formatted})`);
  const hours = dailyData.map(d => d.hours);

  if (studyLineChartInstance) {
    studyLineChartInstance.destroy();
  }

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const gridColor = isLight ? 'rgba(0,0,0,0.06)' : 'rgba(255,255,255,0.06)';
  const textColor = isLight ? '#475569' : '#9ca3af';

  studyLineChartInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: 'Study Hours',
        data: hours,
        borderColor: '#6366f1',
        backgroundColor: 'rgba(99, 102, 241, 0.2)',
        borderWidth: 3,
        tension: 0.35,
        fill: true,
        pointBackgroundColor: '#6366f1',
        pointRadius: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.parsed.y} Hours`
          }
        }
      },
      scales: {
        x: { grid: { color: gridColor }, ticks: { color: textColor } },
        y: {
          min: 0,
          grid: { color: gridColor },
          ticks: { color: textColor, callback: v => `${v}h` }
        }
      }
    }
  });
}

function renderSubjectDistChart(distribution) {
  const ctx = document.getElementById('subjectDistChart');
  if (!ctx) return;

  if (studyDistChartInstance) {
    studyDistChartInstance.destroy();
  }

  const labels = distribution.map(d => d.subject);
  const dataVals = distribution.map(d => d.minutes);
  const colors = distribution.map(d => d.color || '#6366f1');

  studyDistChartInstance = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: dataVals,
        backgroundColor: colors,
        borderWidth: 0
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'right',
          labels: { font: { family: 'Inter', size: 11 }, boxWidth: 12 }
        },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const item = distribution[ctx.dataIndex];
              return `${item.subject}: ${item.formatted} (${item.percentage}%)`;
            }
          }
        }
      },
      cutout: '65%'
    }
  });
}

async function loadStudyHeatmap() {
  const container = document.getElementById('study-heatmap-grid');
  const countEl = document.getElementById('study-heatmap-total-hours');
  if (!container) return;

  try {
    const res = await api.get('/api/study/heatmap');
    if (countEl) countEl.textContent = `${res.total_study_hours} study hours logged in the past year`;

    container.innerHTML = res.data.map(item => `
      <div class="heatmap-cell" 
           data-level="${item.level}" 
           data-date="${item.date}"
           title="${item.formatted} | Study: ${item.study_time_formatted} | Sessions: ${item.sessions} | Tasks: ${item.tasks_completed}">
      </div>
    `).join('');
  } catch (err) {
    console.error('Failed to load study heatmap:', err);
  }
}

// --- SUBJECT & GOAL MODALS ---

function setupSubjectAndGoalModals() {
  const addSubjectBtn = document.getElementById('open-add-subject-modal-btn');
  const subjectModal = document.getElementById('subject-modal');
  const subjectForm = document.getElementById('subject-form');
  const closeSubjectBtn = document.getElementById('subject-modal-close');

  if (addSubjectBtn && subjectModal) {
    addSubjectBtn.addEventListener('click', () => {
      document.getElementById('subject-form').reset();
      document.getElementById('subject-id-input').value = '';
      document.getElementById('subject-modal-title').textContent = 'Add New Subject';
      subjectModal.classList.add('active');
    });
  }

  if (closeSubjectBtn && subjectModal) {
    closeSubjectBtn.addEventListener('click', () => subjectModal.classList.remove('active'));
  }

  if (subjectForm) {
    subjectForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const id = document.getElementById('subject-id-input').value;
      const payload = {
        name: document.getElementById('subject-name-input').value.trim(),
        icon: document.getElementById('subject-icon-input').value.trim() || 'book',
        color: document.getElementById('subject-color-input').value,
        description: document.getElementById('subject-desc-input').value.trim(),
        target_weekly_hours: parseFloat(document.getElementById('subject-target-input').value) || 8.0
      };

      try {
        if (id) {
          await api.put(`/api/study/subjects/${id}`, payload);
          showToast('Subject updated successfully', 'success');
        } else {
          await api.post('/api/study/subjects', payload);
          showToast('Subject added successfully', 'success');
        }
        subjectModal.classList.remove('active');
        loadStudySubjects();
        loadSubjectProgress();
      } catch (err) {
        showToast('Failed to save subject', 'error');
      }
    });
  }

  // Goal Modal
  const addGoalBtn = document.getElementById('open-add-goal-modal-btn');
  const goalModal = document.getElementById('goal-modal');
  const goalForm = document.getElementById('goal-form');
  const closeGoalBtn = document.getElementById('goal-modal-close');

  if (addGoalBtn && goalModal) {
    addGoalBtn.addEventListener('click', () => {
      document.getElementById('goal-form').reset();
      goalModal.classList.add('active');
    });
  }

  if (closeGoalBtn && goalModal) {
    closeGoalBtn.addEventListener('click', () => goalModal.classList.remove('active'));
  }

  if (goalForm) {
    goalForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = {
        subject_id: document.getElementById('goal-subject-select').value,
        title: document.getElementById('goal-title-input').value.trim(),
        description: document.getElementById('goal-desc-input').value.trim(),
        target_value: parseFloat(document.getElementById('goal-target-input').value) || 100,
        current_value: parseFloat(document.getElementById('goal-current-input').value) || 0,
        unit: document.getElementById('goal-unit-input').value.trim() || 'Chapters',
        deadline: document.getElementById('goal-deadline-input').value || null
      };

      try {
        await api.post('/api/study/goals', payload);
        showToast('Study goal created! 🎯', 'success');
        goalModal.classList.remove('active');
        loadStudyGoals();
      } catch (err) {
        showToast('Failed to create goal', 'error');
      }
    });
  }
}

async function openEditSubjectModal(subId) {
  try {
    const subjects = await api.get('/api/study/subjects');
    const sub = subjects.find(s => s.id === subId);
    if (!sub) return;

    document.getElementById('subject-id-input').value = sub.id;
    document.getElementById('subject-name-input').value = sub.name;
    document.getElementById('subject-icon-input').value = sub.icon || 'book';
    document.getElementById('subject-color-input').value = sub.color || '#6366f1';
    document.getElementById('subject-desc-input').value = sub.description || '';
    document.getElementById('subject-target-input').value = sub.target_weekly_hours || 8.0;

    document.getElementById('subject-modal-title').textContent = 'Edit Subject';
    const modal = document.getElementById('subject-modal');
    if (modal) modal.classList.add('active');
  } catch (err) {
    showToast('Failed to load subject for editing', 'error');
  }
}

function escapeHtml(text) {
  if (!text) return '';
  return text.replace(/[&<>"']/g, function(m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}

