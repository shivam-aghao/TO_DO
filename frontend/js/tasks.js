// Task Management Page Logic (Semester V + Personal Tasks)
let currentFilter = 'all';
let currentCategory = 'all';
let currentSubject = 'all';
let currentTaskType = 'all';
let currentSort = 'time';
let searchQuery = '';
let searchDebounceTimeout = null;
let tasksCache = [];

document.addEventListener('DOMContentLoaded', () => {
  setupFilterTabs();
  setupCategoryPills();
  setupSubjectAndTypeFilters();
  setupSearchAndSort();
  loadTasks();
  window.addEventListener('aira:task-saved', () => loadTasks());
});

function setupFilterTabs() {
  const tabs = document.querySelectorAll('[data-task-filter]');
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      currentFilter = tab.getAttribute('data-task-filter');
      loadTasks();
    });
  });
}

async function setupCategoryPills() {
  const container = document.getElementById('category-pills-wrap');
  if (!container) return;

  try {
    const categories = await api.get('/api/settings/categories');
    let html = `<button class="cat-pill active" data-cat="all">All</button>`;
    categories.forEach(c => {
      html += `<button class="cat-pill" data-cat="${escapeHtml(c.name)}"><i class="fa-solid fa-${escapeHtml(c.icon)}"></i> ${escapeHtml(c.name)}</button>`;
    });
    container.innerHTML = html;

    container.querySelectorAll('.cat-pill').forEach(pill => {
      pill.addEventListener('click', () => {
        container.querySelectorAll('.cat-pill').forEach(p => p.classList.remove('active'));
        pill.classList.add('active');
        currentCategory = pill.getAttribute('data-cat');
        loadTasks();
      });
    });
  } catch (err) {
    console.warn('Could not load categories:', err);
  }
}

function setupSubjectAndTypeFilters() {
  const subjSel = document.getElementById('task-subject-filter');
  if (subjSel) {
    const list = window.SEM5_SUBJECTS || [];
    subjSel.innerHTML = `<option value="all">All Subjects</option>` +
      list.map(s => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join('');
    subjSel.addEventListener('change', (e) => {
      currentSubject = e.target.value || 'all';
      loadTasks();
    });
  }

  const typeSel = document.getElementById('task-type-filter');
  if (typeSel) {
    typeSel.addEventListener('change', (e) => {
      currentTaskType = e.target.value || 'all';
      loadTasks();
    });
  }
}

function setupSearchAndSort() {
  const searchInput = document.getElementById('task-search-input');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      clearTimeout(searchDebounceTimeout);
      searchDebounceTimeout = setTimeout(() => {
        searchQuery = e.target.value.trim();
        loadTasks();
      }, 250);
    });
  }

  const sortSelect = document.getElementById('task-sort-select');
  if (sortSelect) {
    sortSelect.addEventListener('change', (e) => {
      currentSort = e.target.value;
      loadTasks();
    });
  }
}

window.loadTasks = async function () {
  const listContainer = document.getElementById('tasks-main-list');
  if (!listContainer) return;

  try {
    let url = `/api/tasks?sort_by=${encodeURIComponent(currentSort)}`;

    if (currentFilter === 'high-priority') {
      url += '&priority=High';
    } else if (currentFilter !== 'all') {
      url += `&status=${encodeURIComponent(currentFilter)}`;
    }

    if (currentCategory !== 'all') {
      url += `&category=${encodeURIComponent(currentCategory)}`;
    }
    if (currentSubject !== 'all') {
      url += `&subject=${encodeURIComponent(currentSubject)}`;
    }
    if (currentTaskType !== 'all') {
      url += `&task_type=${encodeURIComponent(currentTaskType)}`;
    }
    if (searchQuery) {
      url += `&search=${encodeURIComponent(searchQuery)}`;
    }

    const tasks = await api.get(url);
    tasksCache = tasks || [];
    renderTaskList(tasksCache);
    updateFilterCounts();
  } catch (err) {
    console.error('Failed to load tasks:', err);
    listContainer.innerHTML = `
      <div class="empty-state">
        <i class="fa-solid fa-triangle-exclamation empty-state-icon"></i>
        <p>Error loading tasks. Please make sure the backend server is running.</p>
      </div>
    `;
  }
};

async function updateFilterCounts() {
  try {
    const all = await api.get('/api/tasks');
    const todayStr = window.airaIstToday ? window.airaIstToday() : new Date().toISOString().split('T')[0];

    const counts = {
      all: all.length,
      pending: all.filter(t => !t.completed).length,
      in_progress: all.filter(t => !t.completed && (t.task_status || '').toLowerCase() === 'in progress').length,
      completed: all.filter(t => t.completed).length,
      today: all.filter(t => t.task_date === todayStr).length,
      'high-priority': all.filter(t => ['high', 'urgent'].includes((t.priority || '').toLowerCase())).length,
      upcoming: all.filter(t => t.task_date > todayStr).length,
      overdue: all.filter(t => !t.completed && t.task_date < todayStr).length
    };

    for (const [key, val] of Object.entries(counts)) {
      const el = document.getElementById(`count-${key}`);
      if (el) el.textContent = val;
    }
  } catch (e) {
    // ignore
  }
}

function renderSingleTaskCard(t) {
  const isCompleted = Boolean(t.completed);
  const prioClass = `badge-priority-${(t.priority || 'medium').toLowerCase()}`;
  const tType = (t.task_type || 'personal').toLowerCase();
  const typeLabel = tType === 'revision' ? 'Revision' : (tType === 'study' ? 'Study' : (tType === 'exam' ? 'Exam' : 'Personal'));
  const formattedDate = formatDateDisplay(t.task_date);
  const chkList = Array.isArray(t.checklist) ? t.checklist : [];
  const chkDone = chkList.filter(c => c.done).length;
  const statusVal = isCompleted ? 'Completed' : (t.task_status === 'In Progress' ? 'In Progress' : 'Pending');

  return `
    <div class="task-card ${isCompleted ? 'completed' : ''}" id="task-${t.id}">
      <div class="task-checkbox-wrap">
        <button type="button" class="task-checkbox" title="${isCompleted ? 'Mark Pending' : 'Mark Completed'}" onclick="toggleTaskComplete('${t.id}')">
          ${isCompleted ? '<i class="fa-solid fa-check"></i>' : ''}
        </button>
      </div>
      <div class="task-body" style="cursor:pointer;" onclick="openTaskDetailsById('${t.id}')">
        <div class="task-title-row">
          <span class="task-title">${escapeHtml(t.title)}</span>
          <span class="badge badge-type-${escapeHtml(tType)}">${typeLabel}</span>
          ${t.subject ? `<span class="badge badge-category"><i class="fa-solid fa-book"></i> ${escapeHtml(t.subject)}</span>` : `<span class="badge badge-category"><i class="fa-solid fa-folder"></i> ${escapeHtml(t.category)}</span>`}
          ${t.unit_number ? `<span class="badge badge-unit">${escapeHtml(t.unit_number)}</span>` : ''}
          <span class="badge ${prioClass}">${escapeHtml(t.priority || 'Medium')}</span>
          ${t.is_focus ? '<span class="badge" style="background: rgba(245,158,11,0.15); color: var(--warning);"><i class="fa-solid fa-star"></i> Focus</span>' : ''}
        </div>
        ${t.description ? `<p class="task-description">${escapeHtml(t.description)}</p>` : ''}
        <div class="task-meta-row">
          <span class="badge badge-time"><i class="fa-regular fa-calendar"></i> ${formattedDate}</span>
          ${(t.start_time || t.estimated_minutes) ? `<span class="badge badge-time"><i class="fa-regular fa-clock"></i> ${t.start_time ? `${escapeHtml(t.start_time)}${t.end_time ? '–' + escapeHtml(t.end_time) : ''}` : 'Flexible'}${t.estimated_minutes ? ` • ${t.estimated_minutes}m` : ''}</span>` : ''}
          ${chkList.length ? `<span class="badge" style="background:rgba(34,211,238,0.1); color:var(--cyan-400);"><i class="fa-solid fa-list-check"></i> ${chkDone}/${chkList.length}</span>` : ''}
          ${t.notes ? `<span class="badge" title="${escapeHtml(t.notes)}"><i class="fa-regular fa-note-sticky"></i> ${escapeHtml(t.notes.length > 40 ? t.notes.slice(0, 40) + '…' : t.notes)}</span>` : ''}
          ${t.completed_at ? `<span class="badge" style="color: var(--success);"><i class="fa-solid fa-circle-check"></i> ${escapeHtml(window.airaFormatIstTimestamp ? window.airaFormatIstTimestamp(t.completed_at) : t.completed_at)}</span>` : ''}
        </div>
      </div>
      <div class="task-actions" onclick="event.stopPropagation()">
        <select class="task-status-select" aria-label="Task status" onchange="changeTaskStatus('${t.id}', this.value)">
          <option value="Pending" ${statusVal === 'Pending' ? 'selected' : ''}>Pending</option>
          <option value="In Progress" ${statusVal === 'In Progress' ? 'selected' : ''}>In Progress</option>
          <option value="Completed" ${statusVal === 'Completed' ? 'selected' : ''}>Completed</option>
        </select>
        ${!isCompleted ? `<button type="button" class="action-btn" title="Reschedule" onclick="rescheduleTaskById('${t.id}')"><i class="fa-regular fa-calendar-plus"></i></button>` : ''}
        <button type="button" class="action-btn" title="Checklist & Details" onclick="openTaskDetailsById('${t.id}')">
          <i class="fa-solid fa-list-check"></i>
        </button>
        <button type="button" class="action-btn star-btn ${t.is_focus ? 'active' : ''}" title="${t.is_focus ? 'Remove Focus' : 'Add to Focus'}" onclick="toggleTaskFocus('${t.id}')">
          <i class="fa-${t.is_focus ? 'solid' : 'regular'} fa-star"></i>
        </button>
        <button type="button" class="action-btn" title="Edit" onclick="openEditTaskById('${t.id}')">
          <i class="fa-solid fa-pen-to-square"></i>
        </button>
        <button type="button" class="action-btn delete-btn" title="Delete Task" onclick="deleteTaskConfirm('${t.id}')">
          <i class="fa-solid fa-trash-can"></i>
        </button>
      </div>
    </div>
  `;
}

function renderTaskList(tasks) {
  const listContainer = document.getElementById('tasks-main-list');
  if (!listContainer) return;

  if (tasks.length === 0) {
    listContainer.innerHTML = `
      <div class="empty-state">
        <i class="fa-regular fa-clipboard empty-state-icon"></i>
        <p>No tasks found matching your filters.</p>
        <button class="btn btn-primary" onclick="openTaskModal()"><i class="fa-solid fa-plus"></i> Add New Task</button>
      </div>
    `;
    return;
  }

  // Separate Today, Overdue, and Upcoming clearly when viewing All
  if (currentFilter === 'all' && currentSort === 'time') {
    const todayStr = window.airaIstToday ? window.airaIstToday() : new Date().toISOString().split('T')[0];
    const overdue = tasks.filter(t => !t.completed && (t.task_date || '') < todayStr);
    const today = tasks.filter(t => (t.task_date || '') === todayStr);
    const upcoming = tasks.filter(t => (t.task_date || '') > todayStr);
    const pastDone = tasks.filter(t => t.completed && (t.task_date || '') < todayStr);

    const renderGroup = (title, items, cls = '') => items.length ? `
      <section class="tasks-section-group">
        <div class="tasks-section-header ${cls}">
          <span>${title}</span>
          <span>${items.length}</span>
        </div>
        ${items.map(renderSingleTaskCard).join('')}
      </section>
    ` : '';

    listContainer.innerHTML =
      renderGroup('Overdue / Unfinished Tasks', overdue, 'is-overdue') +
      renderGroup("Today's Tasks", today, 'is-today') +
      renderGroup('Upcoming Study & Personal Tasks', upcoming) +
      renderGroup('Earlier Completed Tasks', pastDone);
    return;
  }

  listContainer.innerHTML = tasks.map(renderSingleTaskCard).join('');
}

window.openTaskDetailsById = function (taskId) {
  const t = tasksCache.find(x => x.id === taskId);
  if (t && window.openTaskDetailDialog) {
    window.openTaskDetailDialog(t, () => loadTasks());
  }
};

window.openEditTaskById = function (taskId) {
  const t = tasksCache.find(x => x.id === taskId);
  if (t) openTaskModal(null, t);
};

window.rescheduleTaskById = function (taskId) {
  const t = tasksCache.find(x => x.id === taskId);
  if (t && window.openRescheduleDialog) {
    window.openRescheduleDialog(t, () => loadTasks());
  }
};

window.changeTaskStatus = async function (taskId, newStatus) {
  try {
    await api.put(`/api/tasks/${taskId}`, {
      task_status: newStatus,
      completed: newStatus === 'Completed'
    });
    showToast(`Status set to ${newStatus}`, 'success');
    loadTasks();
  } catch (err) {
    showToast('Failed to update status', 'error');
  }
};

async function toggleTaskComplete(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-complete`);
    showToast(updated.completed ? 'Task completed!' : 'Task reopened', 'success');
    loadTasks();
  } catch (err) {
    showToast('Failed to toggle task', 'error');
  }
}

async function toggleTaskFocus(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-focus`);
    showToast(updated.is_focus ? "Added to Today's Focus" : 'Removed from Focus', 'info');
    loadTasks();
  } catch (err) {
    showToast('Failed to toggle focus', 'error');
  }
}

async function deleteTaskConfirm(taskId) {
  if (confirm('Are you sure you want to delete this task?')) {
    try {
      await api.delete(`/api/tasks/${taskId}`);
      showToast('Task deleted successfully', 'info');
      loadTasks();
    } catch (err) {
      showToast('Failed to delete task', 'error');
    }
  }
}

function formatDateDisplay(dateStr) {
  if (!dateStr) return 'No Date';
  const todayStr = window.airaIstToday ? window.airaIstToday() : new Date().toISOString().split('T')[0];
  const tomorrowStr = window.airaIstDateOffset ? window.airaIstDateOffset(1, todayStr) : '';

  if (dateStr === todayStr) return 'Today';
  if (tomorrowStr && dateStr === tomorrowStr) return 'Tomorrow';

  const parts = dateStr.split('-');
  if (parts.length === 3) {
    const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: parts[0] !== todayStr.slice(0, 4) ? 'numeric' : undefined });
  }
  return dateStr;
}

function escapeHtml(text) {
  if (!text) return '';
  return String(text).replace(/[&<>"']/g, function (m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}
