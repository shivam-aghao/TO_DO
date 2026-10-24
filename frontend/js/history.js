// AIRA — Historical Daily Log Logic
let allHistoryTasks = [];
let activeRange = 'all';
let filterSearchQuery = '';
let filterDateVal = '';

document.addEventListener('DOMContentLoaded', () => {
  setupHistoryFilters();
  setupGlobalDate();
  loadHistory();
});

function setupGlobalDate() {
  const dateEl = document.getElementById('current-date-formatted');
  if (dateEl) {
    const now = new Date();
    const options = { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' };
    dateEl.textContent = now.toLocaleDateString('en-US', options);
  }
}

function setupHistoryFilters() {
  const dateInput = document.getElementById('history-date-picker');
  const clearBtn = document.getElementById('history-clear-filter-btn');
  const searchInput = document.getElementById('history-filter-search');
  const globalSearch = document.getElementById('global-search-input');
  const pills = document.querySelectorAll('[data-history-range]');

  if (dateInput) {
    dateInput.addEventListener('change', () => {
      filterDateVal = dateInput.value;
      // deactivate pills when picking specific date
      pills.forEach(p => p.classList.remove('active'));
      renderHistoryView();
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      if (dateInput) dateInput.value = '';
      filterDateVal = '';
      pills.forEach(p => p.classList.remove('active'));
      const allPill = document.querySelector('[data-history-range="all"]');
      if (allPill) allPill.classList.add('active');
      activeRange = 'all';
      renderHistoryView();
    });
  }

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      filterSearchQuery = e.target.value.toLowerCase().trim();
      renderHistoryView();
    });
  }

  if (globalSearch) {
    globalSearch.addEventListener('input', (e) => {
      filterSearchQuery = e.target.value.toLowerCase().trim();
      if (searchInput) searchInput.value = e.target.value;
      renderHistoryView();
    });
  }

  pills.forEach(pill => {
    pill.addEventListener('click', () => {
      pills.forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      activeRange = pill.getAttribute('data-history-range');
      if (dateInput) dateInput.value = '';
      filterDateVal = '';
      renderHistoryView();
    });
  });
}

async function loadHistory() {
  const container = document.getElementById('history-days-container');
  if (!container) return;

  try {
    const allTasks = await api.get('/api/tasks?sort_by=time');
    allHistoryTasks = allTasks || [];
    renderHistoryView();
  } catch (err) {
    console.error('Failed to load history:', err);
    showToast('Failed to load history records', 'error');
  }
}

function renderHistoryView() {
  const container = document.getElementById('history-days-container');
  if (!container) return;

  const todayStr = new Date().toISOString().split('T')[0];
  let tasks = allHistoryTasks;

  // 1. Filter by specific date if picked
  if (filterDateVal) {
    tasks = tasks.filter(t => t.task_date === filterDateVal);
  } else if (activeRange !== 'all') {
    const now = new Date();
    if (activeRange === '7') {
      const past7 = new Date();
      past7.setDate(now.getDate() - 7);
      const past7Str = past7.toISOString().split('T')[0];
      tasks = tasks.filter(t => t.task_date >= past7Str && t.task_date <= todayStr);
    } else if (activeRange === '30') {
      const past30 = new Date();
      past30.setDate(now.getDate() - 30);
      const past30Str = past30.toISOString().split('T')[0];
      tasks = tasks.filter(t => t.task_date >= past30Str && t.task_date <= todayStr);
    } else if (activeRange === 'month') {
      const yearMonth = todayStr.substring(0, 7);
      tasks = tasks.filter(t => (t.task_date || '').startsWith(yearMonth));
    }
  }

  // 2. Filter by search query
  if (filterSearchQuery) {
    tasks = tasks.filter(t => 
      (t.title || '').toLowerCase().includes(filterSearchQuery) ||
      (t.category || '').toLowerCase().includes(filterSearchQuery) ||
      (t.notes || '').toLowerCase().includes(filterSearchQuery) ||
      (t.description || '').toLowerCase().includes(filterSearchQuery)
    );
  }

  // 3. Group tasks by task_date
  const grouped = {};
  tasks.forEach(t => {
    const d = t.task_date || 'No Date';
    if (!grouped[d]) grouped[d] = [];
    grouped[d].push(t);
  });

  const sortedDates = Object.keys(grouped).sort((a, b) => b.localeCompare(a));

  // Update Summary Metrics
  const totalDays = sortedDates.length;
  let totalTasks = 0;
  let totalCompleted = 0;

  tasks.forEach(t => {
    totalTasks++;
    if (t.completed) totalCompleted++;
  });

  const avgRate = totalTasks > 0 ? Math.round((totalCompleted / totalTasks) * 100) : 0;

  const daysEl = document.getElementById('hist-total-days');
  const tasksEl = document.getElementById('hist-total-tasks');
  const rateEl = document.getElementById('hist-avg-rate');

  if (daysEl) daysEl.textContent = totalDays;
  if (tasksEl) tasksEl.textContent = totalCompleted;
  if (rateEl) rateEl.textContent = `${avgRate}%`;

  if (sortedDates.length === 0) {
    container.innerHTML = `
      <div class="history-empty-state">
        <i class="fa-solid fa-clock-rotate-left"></i>
        <h3>No Historical Records</h3>
        <p>No tasks matched your date or search filters. Try selecting a different range or clear the search.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = sortedDates.map(dStr => {
    const dayTasks = grouped[dStr];
    const completed = dayTasks.filter(t => t.completed).length;
    const total = dayTasks.length;
    const rate = Math.round((completed / total) * 100);

    // Date formatting
    let dateFormatted = dStr;
    let calMonth = 'DATE';
    let calDay = '01';

    try {
      const parts = dStr.split('-');
      if (parts.length === 3) {
        const dateObj = new Date(parts[0], parts[1] - 1, parts[2]);
        dateFormatted = dateObj.toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
        calMonth = dateObj.toLocaleDateString('en-US', { month: 'short' });
        calDay = parts[2];
      }
    } catch (e) {}

    // Rate pill styling
    let rateClass = 'rate-low';
    let rateIcon = '<i class="fa-solid fa-circle"></i>';
    if (rate === 100) {
      rateClass = 'rate-perfect';
      rateIcon = '<i class="fa-solid fa-sparkles"></i>';
    } else if (rate >= 80) {
      rateClass = 'rate-high';
      rateIcon = '<i class="fa-solid fa-circle-check"></i>';
    } else if (rate >= 50) {
      rateClass = 'rate-medium';
      rateIcon = '<i class="fa-solid fa-arrow-trend-up"></i>';
    }

    let completionStatus = 'partial';
    if (rate === 100) completionStatus = 'all';
    else if (rate < 50) completionStatus = 'low';

    return `
      <div class="history-day-card" data-completed="${completionStatus}">
        <div class="history-day-header">
          <div class="history-day-title-wrap">
            <div class="history-calendar-badge">
              <span class="cal-month">${calMonth}</span>
              <span class="cal-day">${calDay}</span>
            </div>
            <div class="history-date-text">
              <h3>${escapeHtml(dateFormatted)}</h3>
              <p>${completed} of ${total} missions completed (${rate}%)</p>
            </div>
          </div>

          <div class="history-rate-pill ${rateClass}">
            ${rateIcon} <span>${rate}% Accomplished</span>
          </div>
        </div>

        <div class="history-progress-track">
          <div class="history-progress-fill" style="width: ${rate}%;"></div>
        </div>

        <div class="history-tasks-list">
          ${dayTasks.map(t => {
            const isComp = Boolean(t.completed);
            const prio = (t.priority || 'Medium').toLowerCase();
            const timeStr = t.start_time ? `${t.start_time}${t.end_time ? ' - ' + t.end_time : ''}` : null;

            return `
              <div class="history-task-row ${isComp ? 'completed' : ''}" id="hist-task-${t.id}">
                <button class="history-check-btn" title="${isComp ? 'Mark as pending' : 'Mark completed'}" onclick="toggleHistoryTask('${t.id}')">
                  <i class="fa-solid fa-check"></i>
                </button>

                <div class="history-task-info">
                  <div class="history-task-title" title="${escapeHtml(t.title)}">${escapeHtml(t.title)}</div>
                  <div class="history-task-meta">
                    <span class="badge-subject">${escapeHtml(t.category || 'Mission')}</span>
                    <span class="badge-prio badge-prio-${prio}">${escapeHtml(t.priority || 'Medium')}</span>
                    ${timeStr ? `<span style="color: var(--text-dim);"><i class="fa-regular fa-clock"></i> ${timeStr}</span>` : ''}
                    ${t.completed_at ? `<span style="color: var(--cyan-400);"><i class="fa-solid fa-check-double"></i> Completed</span>` : ''}
                  </div>
                </div>

                <div class="history-task-actions">
                  <button class="action-btn" title="Edit" onclick="openTaskModal(null, ${escapeJsonAttr(t)})">
                    <i class="fa-solid fa-pen-to-square"></i>
                  </button>
                </div>
              </div>
            `;
          }).join('')}
        </div>
      </div>
    `;
  }).join('');
}

async function toggleHistoryTask(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-complete`);
    showToast(updated.completed ? 'Mission marked completed! 🚀' : 'Mission marked pending', 'success');
    // Update local state without full reload
    const target = allHistoryTasks.find(t => t.id === taskId);
    if (target) {
      target.completed = updated.completed;
      target.completed_at = updated.completed_at;
    }
    renderHistoryView();
  } catch (err) {
    showToast('Failed to toggle mission status', 'error');
  }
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
