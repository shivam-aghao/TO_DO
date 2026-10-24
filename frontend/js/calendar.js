// Calendar View Logic
let currentCalYear = new Date().getFullYear();
let currentCalMonth = new Date().getMonth() + 1; // 1-12
let selectedDateStr = new Date().toISOString().split('T')[0];

document.addEventListener('DOMContentLoaded', () => {
  setupCalendarNav();
  loadCalendar();
  loadDateTasks(selectedDateStr);
});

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
    
    if (monthTitle) {
      monthTitle.textContent = `${data.month_name} ${data.year}`;
    }

    renderCalendarGrid(data);
  } catch (err) {
    console.error('Failed to load calendar:', err);
    showToast('Failed to load calendar', 'error');
  }
};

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

    html += `
      <div class="calendar-day-cell ${isToday ? 'today' : ''} ${isSelected ? 'selected' : ''}" 
           onclick="selectCalendarDate('${d.date}')" id="day-${d.date}">
        <div class="cell-top">
          <span class="cell-number">${d.day}</span>
          <span class="cell-indicator ${d.indicator}" title="${d.indicator} productivity"></span>
        </div>
        <div class="cell-bottom">
          <span>${d.total_tasks > 0 ? `${d.completed_tasks}/${d.total_tasks}` : '-'}</span>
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

    if (data.tasks.length === 0) {
      tasksContainer.innerHTML = `
        <div class="empty-state" style="padding: 24px 0;">
          <i class="fa-regular fa-calendar-xmark empty-state-icon" style="font-size: 2rem;"></i>
          <p>No tasks scheduled for this day.</p>
        </div>
      `;
      return;
    }

    tasksContainer.innerHTML = data.tasks.map(t => `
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

