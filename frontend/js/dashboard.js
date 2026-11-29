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
      heatmapData
    ] = await Promise.all([
      api.get('/api/dashboard/stats').catch(() => ({})),
      api.get('/api/dashboard/today').catch(() => ({})),
      api.get('/api/study/today').catch(() => ({})),
      api.get('/api/study/weekly').catch(() => ({})),
      api.get('/api/study/streak').catch(() => ({})),
      api.get('/api/study/score').catch(() => ({})),
      api.get('/api/tasks?status=upcoming').catch(() => []),
      api.get(`/api/analytics?days=${currentTrendDays}`).catch(() => ({})),
      api.get('/api/analytics/heatmap').catch(() => ({}))
    ]);

    renderStatsBar(stats, studyToday, combinedScore);
    renderProgressRing(stats, studyToday, combinedScore);
    renderMissionTasks(todayData.all_tasks || []);
    renderStudyFocusCard(studyToday, studyWeekly);
    renderConsistencyEngine(stats, studyStreak, heatmapData);
    renderProductivityTrendChart(trendData);
    renderPurpleHeatmap(heatmapData);
    renderUpcomingSchedule(upcomingTasks || []);
  } catch (err) {
    console.error('Error loading dashboard:', err);
    showToast('Failed to load dashboard data', 'error');
  }
};

// 1. Horizontal Stats Bar
function renderStatsBar(stats, studyToday, combinedScore) {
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
