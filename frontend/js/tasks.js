// Task Management Page Logic
let currentFilter = 'all';
let currentCategory = 'all';
let currentSort = 'time';
let searchQuery = '';
let searchDebounceTimeout = null;

document.addEventListener('DOMContentLoaded', () => {
  setupFilterTabs();
  setupCategoryPills();
  setupSearchAndSort();
  loadTasks();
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
      html += `<button class="cat-pill" data-cat="${c.name}"><i class="fa-solid fa-${c.icon}"></i> ${c.name}</button>`;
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

function setupSearchAndSort() {
  const searchInput = document.getElementById('task-search-input');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      clearTimeout(searchDebounceTimeout);
      searchDebounceTimeout = setTimeout(() => {
        searchQuery = e.target.value.trim();
        loadTasks();
      }, 300);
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

window.loadTasks = async function() {
  const listContainer = document.getElementById('tasks-main-list');
  if (!listContainer) return;

  try {
    let url = `/api/tasks?sort_by=${currentSort}`;
    
    if (currentFilter === 'high-priority') {
      url += '&priority=High';
    } else if (currentFilter !== 'all') {
      url += `&status=${currentFilter}`;
    }

    if (currentCategory !== 'all') {
      url += `&category=${encodeURIComponent(currentCategory)}`;
    }

    if (searchQuery) {
      url += `&search=${encodeURIComponent(searchQuery)}`;
    }

    const tasks = await api.get(url);
    renderTaskList(tasks);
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
    const todayStr = new Date().toISOString().split('T')[0];

    const counts = {
      all: all.length,
      pending: all.filter(t => !t.completed).length,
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

  listContainer.innerHTML = tasks.map(t => {
    const isCompleted = Boolean(t.completed);
    const prioClass = `badge-priority-${(t.priority || 'medium').toLowerCase()}`;
    const formattedDate = formatDateDisplay(t.task_date);

    return `
      <div class="task-card ${isCompleted ? 'completed' : ''}" id="task-${t.id}">
        <div class="task-checkbox-wrap">
          <button class="task-checkbox" title="${isCompleted ? 'Mark Pending' : 'Mark Completed'}" onclick="toggleTaskComplete('${t.id}')">
            ${isCompleted ? '<i class="fa-solid fa-check"></i>' : ''}
          </button>
        </div>
        <div class="task-body">
          <div class="task-title-row">
            <span class="task-title">${escapeHtml(t.title)}</span>
            <span class="badge ${prioClass}">${t.priority}</span>
            <span class="badge badge-category"><i class="fa-solid fa-folder"></i> ${t.category}</span>
            ${t.is_focus ? '<span class="badge" style="background: rgba(245,158,11,0.15); color: var(--warning);"><i class="fa-solid fa-star"></i> Focus</span>' : ''}
          </div>
          ${t.description ? `<p class="task-description">${escapeHtml(t.description)}</p>` : ''}
          <div class="task-meta-row">
            <span class="badge badge-time"><i class="fa-regular fa-calendar"></i> ${formattedDate}</span>
            ${t.start_time ? `<span class="badge badge-time"><i class="fa-regular fa-clock"></i> ${t.start_time}${t.end_time ? ' - ' + t.end_time : ''}</span>` : ''}
            ${t.notes ? `<span class="badge" title="${escapeHtml(t.notes)}"><i class="fa-regular fa-note-sticky"></i> Notes</span>` : ''}
            ${t.completed_at ? `<span class="badge" style="color: var(--success);"><i class="fa-solid fa-circle-check"></i> Completed</span>` : ''}
          </div>
        </div>
        <div class="task-actions">
          <button class="action-btn star-btn ${t.is_focus ? 'active' : ''}" title="${t.is_focus ? 'Remove Focus' : 'Add to Focus'}" onclick="toggleTaskFocus('${t.id}')">
            <i class="fa-${t.is_focus ? 'solid' : 'regular'} fa-star"></i>
          </button>
          <button class="action-btn" title="Edit" onclick="openTaskModal(null, ${escapeJsonAttr(t)})">
            <i class="fa-solid fa-pen-to-square"></i>
          </button>
          <button class="action-btn delete-btn" title="Delete Task" onclick="deleteTaskConfirm('${t.id}')">
            <i class="fa-solid fa-trash-can"></i>
          </button>
        </div>
      </div>
    `;
  }).join('');
}

async function toggleTaskComplete(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-complete`);
    showToast(updated.completed ? 'Task completed! 🎉' : 'Task reopened', 'success');
    loadTasks();
  } catch (err) {
    showToast('Failed to toggle task', 'error');
  }
}

async function toggleTaskFocus(taskId) {
  try {
    const updated = await api.patch(`/api/tasks/${taskId}/toggle-focus`);
    showToast(updated.is_focus ? 'Added to Today\'s Focus ⭐' : 'Removed from Focus', 'info');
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
  const todayStr = new Date().toISOString().split('T')[0];
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const tomorrowStr = tomorrow.toISOString().split('T')[0];

  if (dateStr === todayStr) return 'Today';
  if (dateStr === tomorrowStr) return 'Tomorrow';

  const parts = dateStr.split('-');
  if (parts.length === 3) {
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }
  return dateStr;
}

function escapeHtml(text) {
  if (!text) return '';
  return text.replace(/[&<>"']/g, function(m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}

function escapeJsonAttr(obj) {
  return JSON.stringify(obj).replace(/"/g, '&quot;');
}

