// AIRA — ARISE DASHBOARD SCRIPT
// Deep Black/Navy Foundation, Purple Atmosphere, Controlled Cyan Accents

let allMissionTasks = [];
let currentMissionFilter = 'all';
let trendChartInstance = null;
let currentTrendDays = 30;

document.addEventListener('DOMContentLoaded', () => {
  setupMissionTabs();
  setupTrendPills();
  setupGlobalDate();
  setupDashboardPomodoro();
  setupCardCustomization();
  loadDashboard();
});

function setupGlobalDate() {
  const dateEl = document.getElementById('current-date-formatted');
  if (dateEl) {
    const now = new Date();
    const options = { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' };
    dateEl.textContent = now.toLocaleDateString('en-US', options);
  }
}

window.loadDashboard = async function() {
  try {
    const [
      stats,
      todayData,
      studyToday,
      studyWeekly,
      studyStreak,
      combinedScore,
      upcomingTasks,
      trendData,
      heatmapData,
      examOverview,
      examSubjects,
      streakData,
      studyPlannerOverview,
      semesterProgress
    ] = await Promise.all([
      api.get('/api/dashboard/stats').catch(() => ({})),
      api.get('/api/dashboard/today').catch(() => ({})),
      api.get('/api/study/today').catch(() => ({})),
      api.get('/api/study/weekly').catch(() => ({})),
      api.get('/api/study/streak').catch(() => ({})),
      api.get('/api/study/score').catch(() => ({})),
      api.get('/api/tasks?status=upcoming').catch(() => []),
      api.get(`/api/analytics?days=${currentTrendDays}`).catch(() => ({})),
      api.get('/api/analytics/heatmap').catch(() => ({})),
      api.get('/api/exams/overview').catch(() => null),
      api.get('/api/exams/subjects').catch(() => null),
      api.get('/api/dashboard/streaks').catch(() => null),
      api.get('/api/study/planner/overview').catch(() => null),
      api.get('/api/semester/progress').catch(() => null)
    ]);

    const safeRun = (fn, name) => { try { fn(); } catch (e) { console.error(`Dashboard widget [${name}] error:`, e); } };
    safeRun(() => renderStatsBar(stats, studyToday, combinedScore), 'stats');
    safeRun(() => renderProgressRing(stats, studyToday, combinedScore), 'progress');
    safeRun(() => renderMissionTasks(todayData.all_tasks || []), 'mission');
    safeRun(() => renderStudyFocusCard(studyToday, studyWeekly), 'study');
    safeRun(() => renderConsistencyEngine(stats, streakData || studyStreak, heatmapData), 'consistency');
    safeRun(() => renderProductivityTrendChart(trendData), 'trend');
    safeRun(() => renderPurpleHeatmap(heatmapData), 'heatmap');
    safeRun(() => renderUpcomingSchedule(upcomingTasks || []), 'schedule');
    safeRun(() => renderDashboardExams(examOverview, examSubjects || []), 'exams');
    safeRun(() => renderDashboardSemesterProgress(semesterProgress), 'semester_progress');
    safeRun(() => renderDashboardStudyPlanner(studyPlannerOverview), 'study_planner');
  } catch (err) {
    console.error('Error loading dashboard:', err);
    showToast('Failed to load dashboard data', 'error');
  }
};

// 1. Horizontal Stats Bar (5 Overview Cards + Legacy IDs)
function renderStatsBar(stats, studyToday, combinedScore) {
  const ovTotal = document.getElementById('ov-total-tasks');
  const ovComp = document.getElementById('ov-completed-tasks');
  const ovPending = document.getElementById('ov-pending-tasks');
  const ovOverdue = document.getElementById('ov-overdue-tasks');

  if (ovTotal) ovTotal.textContent = stats.total_tasks ?? 0;
  if (ovComp) ovComp.textContent = stats.completed_tasks ?? stats.total_completed ?? 0;
  if (ovPending) ovPending.textContent = stats.pending_tasks ?? 0;
  if (ovOverdue) ovOverdue.textContent = stats.overdue_tasks ?? 0;

  const barTasks = document.getElementById('bar-today-tasks');
  const barFocus = document.getElementById('bar-focus-time');
  const barStreak = document.getElementById('bar-streak-days');
  const barProd = document.getElementById('bar-productivity-score');

  const comp = stats.today_completed ?? 0;
  const tot = stats.today_total ?? 0;
  if (barTasks) {
    barTasks.textContent = `${padZero(comp)} / ${padZero(tot)}`;
  }

  if (barFocus) {
    barFocus.textContent = studyToday.today_study_formatted || '00h 00m';
  }

  if (barStreak) {
    barStreak.textContent = `${stats.current_streak ?? 0} Days`;
  }

  if (barProd) {
    const scoreVal = combinedScore?.score !== undefined ? combinedScore.score : (stats.productivity_score ?? 0);
    barProd.textContent = `${Math.round(scoreVal)}%`;
  }
}

// 2. Circular Progress Ring & Metrics
function renderProgressRing(stats, studyToday, combinedScore) {
  const pct = Math.round(stats.today_progress_percent ?? 0);
  const ringFill = document.getElementById('ring-fill-element');
  const ringPct = document.getElementById('ring-progress-pct');
  const ringSub = document.getElementById('ring-progress-sub');

  if (ringPct) ringPct.textContent = `${pct}%`;
  if (ringSub) {
    ringSub.textContent = `${stats.today_completed ?? 0} of ${stats.today_total ?? 0} tasks completed`;
  }

  if (ringFill) {
    const circumference = 440; // 2 * pi * 70 approx
    const offset = Math.max(0, circumference - (pct / 100 * circumference));
    ringFill.style.strokeDashoffset = offset;
  }

  // Metrics List
  const metricTasks = document.getElementById('metric-tasks-val');
  const metricFocus = document.getElementById('metric-focus-val');
  const metricSessions = document.getElementById('metric-sessions-val');
  const metricScore = document.getElementById('metric-score-val');

  if (metricTasks) metricTasks.textContent = `${stats.today_completed ?? 0} / ${stats.today_total ?? 0}`;
  if (metricFocus) metricFocus.textContent = studyToday.today_study_formatted || '0m';
  if (metricSessions) metricSessions.textContent = `${studyToday.sessions_completed ?? 0}`;
  if (metricScore) {
    const scoreVal = combinedScore?.score !== undefined ? combinedScore.score : (stats.productivity_score ?? 0);
    metricScore.textContent = `${Math.round(scoreVal)}%`;
  }
}

// 3. Today's Mission Tasks & Tabs
function setupMissionTabs() {
  const tabs = document.querySelectorAll('[data-mission-filter]');
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      currentMissionFilter = tab.getAttribute('data-mission-filter');
      applyMissionFilter();
    });
  });
}

function renderMissionTasks(tasks) {
  allMissionTasks = tasks;
  
  // Update Tab Count Badges
  const allCount = tasks.length;
  const pendingCount = tasks.filter(t => !t.completed).length;
  const compCount = tasks.filter(t => t.completed).length;

  const allCountEl = document.getElementById('mission-all-count');
  const pendingCountEl = document.getElementById('mission-pending-count');
  const compCountEl = document.getElementById('mission-comp-count');

  if (allCountEl) allCountEl.textContent = allCount;
  if (pendingCountEl) pendingCountEl.textContent = pendingCount;
  if (compCountEl) compCountEl.textContent = compCount;

  applyMissionFilter();
}

function applyMissionFilter() {
  const container = document.getElementById('mission-tasks-container');
  if (!container) return;

  let filtered = allMissionTasks;
  if (currentMissionFilter === 'pending') {
    filtered = allMissionTasks.filter(t => !t.completed);
  } else if (currentMissionFilter === 'completed') {
    filtered = allMissionTasks.filter(t => t.completed);
  }

  if (filtered.length === 0) {
    container.innerHTML = `
      <div style="text-align: center; padding: 32px 16px; color: var(--text-dim); font-size: 0.85rem;">
        <i class="fa-solid fa-list-check" style="font-size: 1.8rem; margin-bottom: 8px; opacity: 0.4;"></i>
        <p>No ${currentMissionFilter} missions for today.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = filtered.map(t => {
    const isComp = Boolean(t.completed);
    const prio = (t.priority || 'Medium').toLowerCase();
    const timeFormatted = t.start_time ? `${t.start_time}${t.end_time ? ' - ' + t.end_time : ''}` : null;
    const cat = t.category || 'Mission';

    return `
      <div class="mission-task-card ${isComp ? 'completed' : ''}" id="mission-task-${t.id}">
        <button class="mission-check-btn" title="${isComp ? 'Mark as pending' : 'Complete task'}" onclick="toggleMissionComplete('${t.id}')">
          <i class="fa-solid fa-check"></i>
        </button>

        <div class="mission-task-info">
          <div class="mission-task-title" title="${escapeHtml(t.title)}">${escapeHtml(t.title)}</div>
          <div class="mission-task-meta">
            <span class="badge-subject">${escapeHtml(cat)}</span>
            <span class="badge-prio badge-prio-${prio}">${escapeHtml(t.priority || 'Medium')}</span>
            ${timeFormatted ? `<span class="mission-task-time"><i class="fa-regular fa-clock"></i> ${timeFormatted}</span>` : ''}
          </div>
        </div>

        <div class="mission-task-actions">
          <button class="action-btn" title="Edit" onclick="openTaskModal(null, ${escapeJsonAttr(t)})">
            <i class="fa-solid fa-pen-to-square"></i>
          </button>
        </div>
      </div>
    `;
  }).join('');
}

async function toggleMissionComplete(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-complete`);
    showToast(updated.completed ? 'Mission completed! 🚀' : 'Mission marked pending', 'success');
    loadDashboard();
  } catch (err) {
    showToast('Failed to toggle mission status', 'error');
  }
}

function quickLaunchFocus(category) {
  window.location.href = `study.html?subject=${encodeURIComponent(category)}`;
}

// 4. Study // Focus System Card
function renderStudyFocusCard(studyToday, studyWeekly) {
  const hoursEl = document.getElementById('study-focus-hours');
  const subjectListEl = document.getElementById('study-subject-list');

  if (hoursEl) {
    hoursEl.textContent = studyToday.today_study_formatted || '00h 00m';
  }

  if (subjectListEl) {
    const subjects = studyWeekly.subject_progress || [];
    const topSubjects = subjects.slice(0, 3);

    if (topSubjects.length === 0) {
      subjectListEl.innerHTML = `
        <div style="font-size: 0.8rem; color: var(--text-dim); padding: 8px 0;">
          No subject sessions recorded this week.
        </div>
      `;
      return;
    }

    subjectListEl.innerHTML = topSubjects.map(s => {
      const col = s.color || '#A78BFA';
      const pct = Math.min(100, Math.round(s.progress_percentage || 0));
      return `
        <div style="margin-bottom: 8px;">
          <div class="subject-breakdown-row" style="margin-bottom: 4px;">
            <div class="subject-dot-name">
              <span class="subject-dot" style="background: ${col};"></span>
              <span>${escapeHtml(s.name)}</span>
            </div>
            <span class="subject-duration-val">${s.this_week_formatted}</span>
          </div>
          <div style="height: 4px; width: 100%; background: rgba(255, 255, 255, 0.05); border-radius: 2px; overflow: hidden;">
            <div style="height: 100%; width: ${pct}%; background: ${col}; border-radius: 2px; transition: width 0.5s ease;"></div>
          </div>
        </div>
      `;
    }).join('');
  }
}

// 5. Consistency Engine Card
function renderConsistencyEngine(stats, studyStreak, heatmapData) {
  const currEl = document.getElementById('engine-current-streak');
  const bestEl = document.getElementById('engine-best-streak');
  const nodesEl = document.getElementById('engine-week-nodes');

  const curr = stats.current_streak ?? 0;
  const best = stats.best_streak ?? 0;

  if (currEl) currEl.textContent = `${curr} Days`;
  if (bestEl) bestEl.textContent = `${best} Days`;

  if (nodesEl) {
    const days = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
    const today = new Date();
    // Monday of current week
    const currentDay = today.getDay(); // 0 is Sunday, 1 is Monday...
    const mondayOffset = (currentDay === 0 ? -6 : 1) - currentDay;
    const monday = new Date(today);
    monday.setDate(today.getDate() + mondayOffset);

    // Build active dates map from heatmapData
    const activeDates = new Set();
    if (heatmapData && heatmapData.data) {
      heatmapData.data.forEach(item => {
        if (item.count > 0) activeDates.add(item.date);
      });
    }

    nodesEl.innerHTML = days.map((dayLetter, index) => {
      const nodeDate = new Date(monday);
      nodeDate.setDate(monday.getDate() + index);
      const isoDate = nodeDate.toISOString().split('T')[0];
      const isPastOrToday = nodeDate <= today;
      const isActive = activeDates.has(isoDate) || (isPastOrToday && curr > (6 - index));

      return `
        <div class="week-day-node">
          <span class="day-letter">${dayLetter}</span>
          <div class="day-check-circle ${isActive ? 'checked' : ''}">
            <i class="fa-solid fa-check"></i>
          </div>
        </div>
      `;
    }).join('');
  }
}

// 6. Productivity Trend Chart (Chart.js)
function setupTrendPills() {
  const pills = document.querySelectorAll('[data-trend-days]');
  pills.forEach(pill => {
    pill.addEventListener('click', async () => {
      pills.forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      currentTrendDays = parseInt(pill.getAttribute('data-trend-days'), 10) || 30;
      try {
        const trendData = await api.get(`/api/analytics?days=${currentTrendDays}`);
        renderProductivityTrendChart(trendData);
      } catch (e) {
        console.error('Failed to update trend range:', e);
      }
    });
  });
}

function renderProductivityTrendChart(trendData) {
  const canvas = document.getElementById('productivityTrendCanvas');
  if (!canvas || !window.Chart) return;

  const trends = trendData?.daily_trends || [];
  const labels = trends.map(t => t.display_date);
  const dataPoints = trends.map(t => t.completion_rate);

  if (trendChartInstance) {
    trendChartInstance.destroy();
  }

  const ctx = canvas.getContext('2d');
  const gradient = ctx.createLinearGradient(0, 0, 0, 180);
  gradient.addColorStop(0, 'rgba(167, 139, 250, 0.35)');
  gradient.addColorStop(1, 'rgba(167, 139, 250, 0.0)');

  trendChartInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: 'Productivity %',
        data: dataPoints,
        borderColor: '#A78BFA',
        borderWidth: 2,
        backgroundColor: gradient,
        fill: true,
        tension: 0.35,
        pointRadius: 2.5,
        pointHoverRadius: 6,
        pointBackgroundColor: '#22D3EE',
        pointBorderColor: '#05050F',
        pointBorderWidth: 2
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(13, 11, 26, 0.95)',
          titleColor: '#FFFFFF',
          bodyColor: '#A78BFA',
          borderColor: 'rgba(168, 85, 247, 0.3)',
          borderWidth: 1,
          padding: 8,
          callbacks: {
            label: context => ` Score: ${context.parsed.y}%`
          }
        }
      },
      scales: {
        x: {
          grid: { color: 'rgba(255, 255, 255, 0.03)' },
          ticks: { color: 'rgba(255, 255, 255, 0.4)', font: { size: 10 } }
        },
        y: {
          min: 0,
          max: 100,
          grid: { color: 'rgba(255, 255, 255, 0.03)' },
          ticks: {
            color: 'rgba(255, 255, 255, 0.4)',
            font: { size: 10 },
            callback: v => `${v}%`
          }
        }
      }
    }
  });
}

// 7. Activity Heatmap (PURPLE Palette)
function renderPurpleHeatmap(heatmapData) {
  const container = document.getElementById('dashboard-heatmap-grid');
  if (!container) return;

  const rawData = heatmapData?.data || [];
  // For dashboard display, show last 20 weeks (140 days) for crisp layout
  const displayDays = rawData.slice(-140);

  container.innerHTML = displayDays.map(item => `
    <div 
      class="heatmap-cell" 
      data-level="${item.level}" 
      title="${item.formatted}: ${item.count} contribution${item.count === 1 ? '' : 's'}"
    ></div>
  `).join('');
}

// 8. Upcoming Schedule Timeline
function renderUpcomingSchedule(upcomingTasks) {
  const container = document.getElementById('upcoming-timeline-list');
  if (!container) return;

  const items = upcomingTasks.slice(0, 5);

  if (items.length === 0) {
    container.innerHTML = `
      <div style="text-align: center; padding: 24px 0; color: var(--text-dim); font-size: 0.8rem;">
        <i class="fa-regular fa-calendar-check" style="font-size: 1.6rem; opacity: 0.4; margin-bottom: 6px;"></i>
        <p>No upcoming missions scheduled.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = items.map(t => {
    const prio = (t.priority || 'Medium').toLowerCase();
    const prioColors = {
      urgent: '#F472B6',
      high: '#A78BFA',
      medium: '#60A5FA',
      low: '#64748B'
    };
    const nodeColor = prioColors[prio] || '#A78BFA';
    const timeDisplay = t.start_time || 'All Day';

    // Format date nicely
    let dateLabel = t.task_date;
    try {
      const d = new Date(t.task_date + 'T00:00:00');
      const today = new Date();
      const tomorrow = new Date();
      tomorrow.setDate(today.getDate() + 1);

      if (d.toDateString() === tomorrow.toDateString()) {
        dateLabel = 'Tomorrow';
      } else {
        dateLabel = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
      }
    } catch (e) {}

    return `
      <div class="timeline-item">
        <div class="timeline-time">${escapeHtml(timeDisplay)}</div>
        <div class="timeline-node" style="color: ${nodeColor}; background: ${nodeColor};"></div>
        <div class="timeline-content">
          <div class="timeline-title">${escapeHtml(t.title)}</div>
          <div class="timeline-sub">
            <span>${escapeHtml(dateLabel)}</span> &nbsp;•&nbsp; 
            <span style="color: var(--purple-300);">${escapeHtml(t.category || 'Mission')}</span>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

// Utilities
function padZero(num) {
  return String(num).padStart(2, '0');
}

function escapeHtml(text) {
  if (!text) return '';
  return String(text).replace(/[&<>"']/g, function(m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}

function escapeJsonAttr(obj) {
  return JSON.stringify(obj).replace(/"/g, '&quot;');
}

async function renderLeetCodeDashboardCard() {
  try {
    const res = await fetch('/api/leetcode/stats');
    if (!res.ok) return;
    const data = await res.json();
    const totalEl = document.getElementById('dash-lc-total');
    const streakEl = document.getElementById('dash-lc-streak');
    const todayEl = document.getElementById('dash-lc-today');
    const barEl = document.getElementById('dash-lc-bar');

    if (totalEl) totalEl.textContent = data.total_solved;
    if (streakEl) streakEl.innerHTML = `🔥 ${data.current_streak} Days`;
    if (todayEl) todayEl.textContent = `${data.today_solved} / ${data.daily_goal} Solved`;
    if (barEl) {
      const pct = Math.min(Math.round((data.today_solved / Math.max(data.daily_goal, 1)) * 100), 100);
      barEl.style.width = `${pct}%`;
    }
  } catch (e) {
    console.debug('LeetCode card load skipped:', e);
  }
}

// 8. Dashboard Pomodoro Focus Widget
function setupDashboardPomodoro() {
  const timeEl = document.getElementById('dash-pomo-time');
  const toggleBtn = document.getElementById('dash-pomo-toggle');
  const resetBtn = document.getElementById('dash-pomo-reset');
  const presetBtns = document.querySelectorAll('#dash-pomo-presets .pomo-preset-btn');
  if (!timeEl || !toggleBtn || !resetBtn) return;

  let totalMinutes = 25;
  let secondsLeft = totalMinutes * 60;
  let modeName = 'Focus';
  let timerId = null;

  const formatTime = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  const render = () => {
    timeEl.textContent = formatTime(secondsLeft);
    toggleBtn.innerHTML = timerId
      ? '<i class="fa-solid fa-pause"></i> <span>Pause</span>'
      : '<i class="fa-solid fa-play"></i> <span>Start</span>';
  };

  const playChime = () => {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      [523.25, 659.25, 783.99].forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.12, ctx.currentTime + i * 0.14);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.14 + 0.45);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + i * 0.14);
        osc.stop(ctx.currentTime + i * 0.14 + 0.45);
      });
    } catch (e) {}
  };

  const stopTimer = () => {
    if (timerId) {
      clearInterval(timerId);
      timerId = null;
    }
  };

  presetBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      stopTimer();
      presetBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      totalMinutes = parseInt(btn.getAttribute('data-mins'), 10) || 25;
      modeName = btn.getAttribute('data-mode') || 'Focus';
      secondsLeft = totalMinutes * 60;
      render();
    });
  });

  toggleBtn.addEventListener('click', () => {
    if (timerId) {
      stopTimer();
      render();
      return;
    }
    timerId = setInterval(async () => {
      secondsLeft -= 1;
      if (secondsLeft <= 0) {
        stopTimer();
        secondsLeft = 0;
        render();
        playChime();
        const isBreak = modeName.toLowerCase().includes('break');
        if (!isBreak) {
          try {
            await api.post('/api/study/sessions', {
              duration_minutes: totalMinutes,
              session_type: 'pomodoro',
              notes: `Dashboard ${modeName}`,
              completed: true
            });
            showToast(`${modeName} (${totalMinutes}m) saved!`, 'success');
            if (window.loadDashboard) window.loadDashboard();
          } catch (e) {
            showToast(`${modeName} complete!`, 'info');
          }
        } else {
          showToast(`${modeName} complete! Ready to focus.`, 'info');
        }
        secondsLeft = totalMinutes * 60;
        render();
        return;
      }
      render();
    }, 1000);
    render();
  });

  resetBtn.addEventListener('click', () => {
    stopTimer();
    secondsLeft = totalMinutes * 60;
    render();
  });

  render();
}

// 9. Dashboard Semester Exams & Live Countdown Widget
let _examCountdownInterval = null;
function formatExamDateLong(dateStr) {
  if (!dateStr) return '--';
  try {
    const dt = new Date(`${dateStr.slice(0, 10)}T00:00:00+05:30`);
    return dt.toLocaleDateString('en-US', { weekday: 'long', day: '2-digit', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata' });
  } catch (_) {
    return dateStr;
  }
}

function formatExamTime12h(hhmm) {
  if (!hhmm) return '11:00 AM';
  const [hStr, mStr] = String(hhmm).split(':');
  let h = parseInt(hStr, 10);
  const m = parseInt(mStr || '0', 10);
  if (isNaN(h)) return hhmm;
  const ampm = h >= 12 ? 'PM' : 'AM';
  h = h % 12 || 12;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')} ${ampm}`;
}

function renderDashboardExams(overview, subjectsFallback = []) {
  const totalEl = document.getElementById('dash-exams-total');
  const compEl = document.getElementById('dash-exams-completed');
  const remEl = document.getElementById('dash-exams-remaining');
  const nameEl = document.getElementById('dash-next-exam-name');
  const metaEl = document.getElementById('dash-next-exam-meta');
  const cdEl = document.getElementById('dash-next-exam-countdown');
  const listEl = document.getElementById('dash-upcoming-exams-list');
  const alertEl = document.getElementById('dash-exam-alert-banner');

  if (overview === null && subjectsFallback === null) {
    if (nameEl) nameEl.textContent = 'Unable to load exams';
    if (metaEl) metaEl.innerHTML = 'Database request failed. <button type="button" class="btn btn-secondary btn-sm" onclick="window.loadDashboard()" style="margin-left:8px; padding:3px 10px;">Retry</button>';
    if (cdEl) cdEl.textContent = '--';
    if (listEl) listEl.innerHTML = '<div style="color:var(--danger); font-size:0.84rem; padding:10px 0;">Failed to load upcoming exams. <button type="button" class="btn btn-secondary btn-sm" onclick="window.loadDashboard()">Retry</button></div>';
    return;
  }

  const subjects = Array.isArray(subjectsFallback) ? subjectsFallback : [];
  const upcomingFromSubs = subjects.filter(s => (s.days_left ?? 0) >= 0);
  const completedFromSubs = subjects.filter(s => (s.days_left ?? 0) < 0);

  const upcoming = (overview?.upcoming_exams && overview.upcoming_exams.length)
    ? [...overview.upcoming_exams]
    : [...upcomingFromSubs];
  upcoming.sort((a, b) => (a.exam_date || '').localeCompare(b.exam_date || ''));

  const totalCount = overview?.total_subjects ?? subjects.length;
  const compCount = overview?.completed_exams ?? completedFromSubs.length;
  const remCount = overview?.remaining_exams ?? upcoming.length;

  if (totalEl) totalEl.textContent = totalCount;
  if (compEl) compEl.textContent = compCount;
  if (remEl) remEl.textContent = remCount;

  const nearest = overview?.nearest_exam || upcoming[0] || null;
  if (_examCountdownInterval) clearInterval(_examCountdownInterval);

  if (nearest && nameEl && metaEl && cdEl) {
    const matchedSub = subjects.find(s => s.subject_name === nearest.subject_name && s.exam_date === nearest.exam_date);
    const examTime = nearest.exam_time || matchedSub?.exam_time || '11:00';
    const timeLabel = nearest.exam_time_label || matchedSub?.exam_time_label || formatExamTime12h(examTime);
    nameEl.textContent = (matchedSub?.subject_code && matchedSub.subject_code !== nearest.subject_name)
      ? `${nearest.subject_name} — ${matchedSub.subject_code}`
      : nearest.subject_name;
    metaEl.textContent = `${formatExamDateLong(nearest.exam_date)} • ${timeLabel} • Readiness: ${nearest.readiness_pct ?? 0}%`;

    const daysPill = document.getElementById('dash-next-exam-days-pill');
    const progBar = document.getElementById('dash-next-exam-progress');
    if (daysPill) {
      daysPill.textContent = nearest.days_left < 0 ? 'Completed' : (nearest.days_left === 0 ? 'Exam Today' : `${nearest.days_left} Days Left`);
    }
    if (progBar) {
      const readiness = Math.min(100, Math.max(0, Number(nearest.readiness_pct ?? 0)));
      progBar.style.width = `${readiness}%`;
    }

    const targetMs = new Date(`${nearest.exam_date}T${examTime.padStart(5, '0')}:00+05:30`).getTime();
    const tick = () => {
      const diff = targetMs - Date.now();
      if (diff <= 0) {
        cdEl.textContent = nearest.days_left === 0 ? 'Exam Started / Today' : 'Completed';
        if (_examCountdownInterval) {
          clearInterval(_examCountdownInterval);
          _examCountdownInterval = null;
        }
        return;
      }
      const d = Math.floor(diff / 86400000);
      const h = Math.floor((diff % 86400000) / 3600000);
      const m = Math.floor((diff % 3600000) / 60000);
      const s = Math.floor((diff % 60000) / 1000);
      cdEl.textContent = `${String(d).padStart(2, '0')}d : ${String(h).padStart(2, '0')}h : ${String(m).padStart(2, '0')}m : ${String(s).padStart(2, '0')}s`;
    };
    tick();
    _examCountdownInterval = setInterval(tick, 1000);
  } else if (nameEl) {
    nameEl.textContent = 'No upcoming examinations';
    if (metaEl) metaEl.textContent = 'Add your exam timetable in Sem Exams.';
    if (cdEl) cdEl.textContent = '--';
  }

  if (alertEl) {
    const urgent = upcoming.filter(ex => ex.days_left >= 0 && ex.days_left <= 7);
    if (urgent.length > 0) {
      const first = urgent[0];
      const msg = first.days_left === 0
        ? `Exam TODAY: ${first.subject_name} (${first.exam_date})`
        : first.days_left === 1
          ? `Exam TOMORROW: ${first.subject_name} (${first.exam_date})`
          : `Upcoming Exam Alert: ${first.subject_name} in ${first.days_left} days (${first.exam_date})`;
      alertEl.style.display = 'flex';
      alertEl.innerHTML = `<span><i class="fa-solid fa-bell"></i> ${msg}</span><a href="exams.html" style="color:var(--cyan-400); text-decoration:none;">Open Prep Tracker →</a>`;
    } else {
      alertEl.style.display = 'none';
    }
  }

  if (listEl) {
    if (!upcoming.length) {
      listEl.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem; padding:10px 0;">All exams completed or none scheduled.</div>';
      return;
    }
    listEl.innerHTML = upcoming.slice(0, 8).map((ex, idx) => `
      <div class="dash-upcoming-exam-row" style="${idx === 0 ? 'border-color: rgba(34,211,238,0.45); background: rgba(34,211,238,0.06);' : ''}">
        <div>
          <div style="font-weight:700; font-size:0.88rem; color:#fff;">${escapeHtml(ex.subject_code && ex.subject_code !== ex.subject_name ? `${ex.subject_name} (${ex.subject_code})` : ex.subject_name)} ${idx === 0 ? '<span style="font-size:0.65rem; padding:2px 6px; border-radius:999px; background:rgba(34,211,238,0.2); color:var(--cyan-400); margin-left:4px;">NEXT</span>' : ''}</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${ex.exam_date} • ${escapeHtml(ex.exam_time_label || formatExamTime12h(ex.exam_time))} • ${ex.days_left === 0 ? 'Exam Today' : `${ex.days_left}d left`}</div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:0.78rem; font-weight:700; color:var(--cyan-400);">${ex.readiness_pct}%</div>
          <div style="font-size:0.68rem; color:var(--text-muted);">${ex.prep_status || 'Not Started'}</div>
        </div>
      </div>
    `).join('');
  }
}

let _lastSemesterProgress = null;

function renderDashboardSemesterProgress(sp) {
  if (!sp) return;
  _lastSemesterProgress = sp;

  const setT = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  setT('sem-total-tasks', sp.total_study_tasks ?? 0);
  setT('sem-completed-tasks', sp.completed_tasks ?? 0);
  setT('sem-pending-tasks', sp.pending_tasks ?? 0);
  setT('sem-overdue-tasks', sp.overdue_tasks ?? 0);
  setT('sem-syllabus-pct', `${sp.syllabus_completion_pct ?? 0}%`);
  setT('sem-syllabus-fraction', `${sp.syllabus_tasks_completed ?? 0} / ${sp.syllabus_tasks_total ?? 0} syllabus tasks`);

  const sylBar = document.getElementById('sem-syllabus-bar');
  if (sylBar) sylBar.style.width = `${Math.min(100, sp.syllabus_completion_pct ?? 0)}%`;

  const nx = sp.next_exam;
  if (nx) {
    setT('sem-next-exam-name', nx.subject_code || nx.subject_name);
    const dl = sp.days_remaining_next_exam;
    setT('sem-next-exam-days', dl === 0 ? 'Exam Today!' : (dl === 1 ? '1 day left' : `${dl} days left • ${nx.exam_date}`));
  } else {
    setT('sem-next-exam-name', 'All Exams Done');
    setT('sem-next-exam-days', '--');
  }

  const filterSel = document.getElementById('sem-subject-filter');
  const subs = sp.subject_breakdown || [];
  if (filterSel && !filterSel._bound) {
    filterSel._bound = true;
    subs.forEach(s => {
      const opt = document.createElement('option');
      opt.value = s.subject;
      opt.textContent = s.subject;
      filterSel.appendChild(opt);
    });
    filterSel.addEventListener('change', () => renderSemesterSubjectBars());
  }
  renderSemesterSubjectBars();

  const targetsEl = document.getElementById('sem-today-targets');
  if (targetsEl) {
    const targets = sp.today_targets || [];
    if (!targets.length) {
      targetsEl.innerHTML = `
        <div style="padding:12px; border-radius:10px; background:rgba(255,255,255,0.02); border:1px dashed var(--border); font-size:0.8rem; color:var(--text-muted);">
          No study tasks scheduled for today (${escapeHtml(sp.today_date || '')}). <a href="tasks.html" style="color:var(--cyan-400); text-decoration:none; font-weight:600;">View full study schedule →</a>
        </div>
      `;
    } else {
      targetsEl.innerHTML = targets.map(t => `
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; padding:9px 11px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
          <div style="display:flex; align-items:center; gap:9px; min-width:0; flex:1;">
            <input type="checkbox" ${t.completed ? 'checked' : ''} onchange="toggleMissionComplete('${t.id}')" aria-label="Toggle ${escapeHtml(t.title)}">
            <div style="min-width:0;">
              <div style="font-size:0.83rem; font-weight:600; color:#fff; ${t.completed ? 'text-decoration:line-through; opacity:0.6;' : ''}">${escapeHtml(t.title)}</div>
              <div style="font-size:0.72rem; color:var(--text-muted);">${escapeHtml(t.subject || t.category || 'Study')}${t.unit_number ? ' • ' + escapeHtml(t.unit_number) : ''}${t.start_time ? ' • ' + escapeHtml(t.start_time) : ''}${t.estimated_minutes ? ' (' + t.estimated_minutes + 'm)' : ''}</div>
            </div>
          </div>
          <span class="badge-prio badge-prio-${(t.priority || 'medium').toLowerCase()}">${escapeHtml(t.priority || 'Medium')}</span>
        </div>
      `).join('');
    }
  }
}

function renderSemesterSubjectBars() {
  const wrap = document.getElementById('sem-subject-bars');
  if (!wrap || !_lastSemesterProgress) return;
  const fVal = document.getElementById('sem-subject-filter')?.value || 'all';
  let subs = _lastSemesterProgress.subject_breakdown || [];
  if (fVal === 'top6') subs = subs.filter(s => s.total_units >= 6);
  else if (fVal === 'sec3') subs = subs.filter(s => s.total_units <= 3 && s.exam_date > '2026-12-09');
  else if (fVal !== 'all') subs = subs.filter(s => s.subject === fVal);

  wrap.innerHTML = subs.map(s => `
    <div style="padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; font-size:0.78rem; margin-bottom:4px;">
        <span style="font-weight:700; color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(s.subject)}</span>
        <span style="color:var(--text-muted); white-space:nowrap;">Units ${s.completed_units}/${s.total_units} • ${s.completion_pct}%</span>
      </div>
      <div style="height:5px; border-radius:999px; background:rgba(255,255,255,0.07); overflow:hidden;">
        <div style="height:100%; width:${Math.min(100, s.completion_pct || 0)}%; background:${s.color || 'var(--cyan-400)'}; transition:width 0.4s ease;"></div>
      </div>
      <div style="display:flex; justify-content:space-between; font-size:0.68rem; color:var(--text-muted); margin-top:4px;">
        <span>${escapeHtml(s.priority_tier || s.priority)} • ${s.planned_hours}h planned</span>
        <span>${s.days_left < 0 ? 'Completed' : (s.days_left === 0 ? 'Exam Today' : `${s.days_left}d left`)}</span>
      </div>
    </div>
  `).join('');
}

function renderDashboardStudyPlanner(sp) {
  if (!sp) return;
  const plansEl = document.getElementById('dash-sp-plans');
  const revsEl = document.getElementById('dash-sp-revs');
  const prepEl = document.getElementById('dash-sp-prep');
  const pendEl = document.getElementById('dash-sp-pending');
  const weakEl = document.getElementById('dash-sp-weak');

  if (plansEl) plansEl.textContent = (sp.today_plans || []).length;
  const dueRevs = (sp.today_revisions || []).length + (sp.overdue_revisions || []).length;
  if (revsEl) revsEl.textContent = dueRevs;
  if (prepEl) prepEl.textContent = `${sp.overall_preparation_pct ?? 0}%`;
  if (pendEl) pendEl.textContent = sp.pending_chapters ?? 0;
  if (weakEl) weakEl.textContent = (sp.weak_topics && sp.weak_topics.length) ? sp.weak_topics.slice(0, 2).join(', ') : 'None';
}

// 10. Dashboard Card Customization (Persisted in /api/settings/preferences)
function setupCardCustomization() {
  const btn = document.getElementById('customize-cards-btn');
  if (!btn) return;

  const sections = [
    { key: 'stats', selector: '.stats-bar', label: 'Task & Productivity Overview' },
    { key: 'semester_progress', selector: '#dash-semester-progress-card', label: 'Semester Preparation Progress' },
    { key: 'exams', selector: '.dash-exams-section', label: 'Exam Countdown & Upcoming Exams' },
    { key: 'core', selector: '.dashboard-columns-grid', label: 'Progress, Mission & Focus Timer' },
    { key: 'bottom', selector: '.bottom-columns-grid', label: 'Trend, Heatmap & Upcoming Schedule' },
  ];

  const applyHidden = (hiddenKeys = []) => {
    sections.forEach(s => {
      const el = document.querySelector(s.selector);
      if (el) el.style.display = hiddenKeys.includes(s.key) ? 'none' : '';
    });
  };

  let currentPrefs = {};
  (async () => {
    try {
      const prefs = await api.get('/api/settings/preferences');
      currentPrefs = prefs || {};
      const hidden = (prefs?.appearance?.hidden_cards) || [];
      applyHidden(hidden);
    } catch (_) {}
  })();

  let modal = document.getElementById('customize-cards-modal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'customize-cards-modal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="max-width:440px;">
        <div class="modal-header">
          <h3><i class="fa-solid fa-sliders" style="color:var(--cyan-400);"></i> Customize Dashboard Cards</h3>
          <button type="button" class="modal-close" id="cust-cards-close">&times;</button>
        </div>
        <div class="modal-body" id="cust-cards-list"></div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary" id="cust-cards-cancel">Close</button>
          <button type="button" class="btn btn-primary" id="cust-cards-save">Save Layout</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  const close = () => { modal.classList.remove('active'); document.body.style.overflow = ''; };
  document.getElementById('cust-cards-close')?.addEventListener('click', close);
  document.getElementById('cust-cards-cancel')?.addEventListener('click', close);
  modal.addEventListener('click', (e) => { if (e.target === modal) close(); });

  btn.addEventListener('click', () => {
    const hidden = (currentPrefs?.appearance?.hidden_cards) || [];
    const list = document.getElementById('cust-cards-list');
    list.innerHTML = sections.map(s => `
      <label class="checkbox-label" style="padding:10px 12px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border); display:flex; align-items:center; gap:10px; cursor:pointer;">
        <input type="checkbox" data-card-key="${s.key}" ${!hidden.includes(s.key) ? 'checked' : ''}>
        <span>${s.label}</span>
      </label>
    `).join('');
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  });

  document.getElementById('cust-cards-save')?.addEventListener('click', async () => {
    const hidden = [];
    modal.querySelectorAll('input[data-card-key]').forEach(cb => {
      if (!cb.checked) hidden.push(cb.getAttribute('data-card-key'));
    });
    applyHidden(hidden);
    currentPrefs.appearance = { ...(currentPrefs.appearance || {}), hidden_cards: hidden };
    try {
      await api.put('/api/settings/preferences', { appearance: currentPrefs.appearance });
      showToast('Dashboard layout saved!', 'success');
    } catch (_) {
      showToast('Layout updated locally.', 'info');
    }
    close();
  });
}
