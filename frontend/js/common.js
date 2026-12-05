// AIRA Common Logic
window.SEM5_SUBJECTS = [
  'Industrial Robotics & Automation (OE)',
  'Foundation of Artificial Intelligence',
  'DBMS',
  'Compiler Design (CD)',
  'Computer Architecture & Organization (CAO)',
  'Data Science and Statistics (DSS)',
  'Introduction to Microprocessors',
  'Microcontroller Applications',
  'All Semester V Subjects'
];

window.airaIstToday = function () {
  try {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Kolkata',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    }).format(new Date());
  } catch (_) {
    return new Date().toISOString().split('T')[0];
  }
};

window.airaIstDateOffset = function (daysOffset = 0, baseDateStr = null) {
  const baseStr = baseDateStr || window.airaIstToday();
  const [y, m, d] = baseStr.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + Number(daysOffset || 0)));
  return dt.toISOString().slice(0, 10);
};

window.airaFormatIstTimestamp = function (isoStr) {
  if (!isoStr) return '';
  try {
    const dt = new Date(isoStr);
    if (isNaN(dt.getTime())) return isoStr;
    return dt.toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    }) + ' IST';
  } catch (_) {
    return isoStr;
  }
};

function escCommonHtml(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

document.addEventListener('DOMContentLoaded', () => {
  applySavedAppearance();
  setupGreeting();
  ensureGlobalTaskModals();
  ensureStudyTaskModalFields();
  setupSidebar();
  setupMobilePillNav();
  setupNotifications();
  setupGlobalModals();
  setupGlobalSearch();
  setupQuickCapture();
  populateCategorySelects();
});

// Dynamic Greeting & Date
function setupGreeting() {
  const greetingEl = document.getElementById('dynamic-greeting');
  const dateEl = document.getElementById('current-date');
  
  const now = new Date();
  const hour = now.getHours();
  let timeOfDay = 'Evening';
  if (hour >= 5 && hour < 12) timeOfDay = 'Morning';
  else if (hour >= 12 && hour < 17) timeOfDay = 'Afternoon';

  const userName = localStorage.getItem('aira_user_name') || localStorage.getItem('taskflow_user_name') || 'Shivam';

  if (greetingEl) {
    greetingEl.innerHTML = `Good ${timeOfDay}, ${userName}`;
  }

  if (dateEl) {
    const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
    dateEl.textContent = now.toLocaleDateString('en-US', options);
  }
}

// Mobile Sidebar Drawer with Backdrop & Scroll Lock + Mobile Topbar Enhancements
function setupSidebar() {
  const menuBtn = document.getElementById('menu-toggle-btn');
  const sidebar = document.getElementById('app-sidebar');
  if (menuBtn && sidebar) {
    let backdrop = document.getElementById('mobile-drawer-backdrop');
    if (!backdrop) {
      backdrop = document.createElement('div');
      backdrop.id = 'mobile-drawer-backdrop';
      backdrop.className = 'mobile-drawer-backdrop';
      document.body.appendChild(backdrop);
    }

    const closeDrawer = () => {
      sidebar.classList.remove('open');
      backdrop.classList.remove('active');
      document.body.style.overflow = '';
    };

    menuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const willOpen = !sidebar.classList.contains('open');
      sidebar.classList.toggle('open', willOpen);
      backdrop.classList.toggle('active', willOpen);
      document.body.style.overflow = willOpen ? 'hidden' : '';
    });

    backdrop.addEventListener('click', closeDrawer);

    // Close drawer when selecting any nav link
    sidebar.querySelectorAll('.nav-link').forEach(link => {
      link.addEventListener('click', closeDrawer);
      const label = link.querySelector('span')?.textContent?.trim();
      if (label && !link.getAttribute('data-tooltip')) {
        link.setAttribute('data-tooltip', label);
      }
    });

    // Desktop Expand/Collapse Sidebar & Collapsible Groups (remember preferences)
    try {
      if (localStorage.getItem('aira_sidebar_collapsed') === '1' && window.innerWidth > 768) {
        document.body.classList.add('sidebar-collapsed');
      }
      const collapsedGroups = JSON.parse(localStorage.getItem('aira_sidebar_groups') || '[]');
      if (Array.isArray(collapsedGroups)) {
        collapsedGroups.forEach(gName => {
          const gEl = sidebar.querySelector(`.sidebar-group[data-group="${gName}"]`);
          if (gEl) {
            gEl.classList.add('collapsed');
            gEl.querySelector('.sidebar-group-toggle')?.setAttribute('aria-expanded', 'false');
          }
        });
      }
    } catch (_) {}

    const collapseBtn = document.getElementById('sidebar-collapse-btn');
    if (collapseBtn) {
      collapseBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const isCollapsed = document.body.classList.toggle('sidebar-collapsed');
        collapseBtn.setAttribute('title', isCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar');
        try { localStorage.setItem('aira_sidebar_collapsed', isCollapsed ? '1' : '0'); } catch (_) {}
      });
    }

    sidebar.querySelectorAll('.sidebar-group-toggle').forEach(btn => {
      btn.addEventListener('click', () => {
        const group = btn.closest('.sidebar-group');
        if (!group) return;
        const willCollapse = !group.classList.contains('collapsed');
        group.classList.toggle('collapsed', willCollapse);
        btn.setAttribute('aria-expanded', willCollapse ? 'false' : 'true');
        try {
          const current = Array.from(sidebar.querySelectorAll('.sidebar-group.collapsed'))
            .map(g => g.getAttribute('data-group'))
            .filter(Boolean);
          localStorage.setItem('aira_sidebar_groups', JSON.stringify(current));
        } catch (_) {}
      });
    });

    // Sync active highlight when navigating with study.html#study-planner-hub
    const syncStudyPlannerHashActive = () => {
      if (window.location.pathname.endsWith('study.html')) {
        const plannerLink = sidebar.querySelector('a[href="study.html#study-planner-hub"]');
        const sessionsLink = sidebar.querySelector('a[href="study.html"]');
        if (window.location.hash === '#study-planner-hub' && plannerLink && sessionsLink) {
          sessionsLink.classList.remove('active');
          plannerLink.classList.add('active');
        } else if (plannerLink && sessionsLink) {
          plannerLink.classList.remove('active');
          sessionsLink.classList.add('active');
        }
      }
    };
    syncStudyPlannerHashActive();
    window.addEventListener('hashchange', syncStudyPlannerHashActive);

    // Mobile Quick Actions inside Sidebar Drawer (Create Mission + Import CSV)
    const sidebarNav = sidebar.querySelector('.sidebar-nav');
    if (sidebarNav && !sidebar.querySelector('.mobile-drawer-actions')) {
      const actionsBar = document.createElement('div');
      actionsBar.className = 'mobile-drawer-actions';
      actionsBar.innerHTML = `
        <button type="button" class="btn btn-primary" data-open-task-modal>
          <i class="fa-solid fa-plus"></i> Create Mission
        </button>
        <button type="button" class="btn btn-secondary" data-open-csv-modal title="Import CSV">
          <i class="fa-solid fa-file-csv"></i> CSV
        </button>
      `;
      sidebarNav.before(actionsBar);
      actionsBar.querySelectorAll('button').forEach(btn => {
        btn.addEventListener('click', closeDrawer);
      });
    }

    document.addEventListener('click', (e) => {
      if (window.innerWidth <= 768 && !sidebar.contains(e.target) && !menuBtn.contains(e.target)) {
        closeDrawer();
      }
    });
  }

  // Mobile Topbar Branding & Expandable AI Search Button
  const topbarLeft = document.querySelector('.topbar-left');
  if (topbarLeft && !document.getElementById('mobile-brand-chip')) {
    const brandChip = document.createElement('a');
    brandChip.id = 'mobile-brand-chip';
    brandChip.href = 'dashboard.html';
    brandChip.className = 'mobile-brand-chip';
    brandChip.innerHTML = `<span class="mobile-brand-icon"><img src="/assets/logo-mark.png" alt="AIRA" class="mobile-brand-mark"></span><span>AIRA</span>`;
    if (menuBtn) {
      menuBtn.after(brandChip);
    } else {
      topbarLeft.prepend(brandChip);
    }
  }
}

// Toast Notifications
function showToast(message, type = 'info') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;

  let icon = '<i class="fa-solid fa-circle-info"></i>';
  if (type === 'success') icon = '<i class="fa-solid fa-circle-check" style="color: var(--success);"></i>';
  else if (type === 'error') icon = '<i class="fa-solid fa-circle-exclamation" style="color: var(--danger);"></i>';

  toast.innerHTML = `${icon} <span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
    setTimeout(() => toast.remove(), 300);
  }, 3500);
}

// Ensure Create Mission & CSV Import modals exist on every page (so mobile + / drawer actions always work)
function ensureGlobalTaskModals() {
  const path = window.location.pathname.toLowerCase();
  if (path.endsWith('/index.html') || path === '/' || path.endsWith('/login.html')) return;

  if (!document.getElementById('task-modal')) {
    const taskModal = document.createElement('div');
    taskModal.className = 'modal-overlay';
    taskModal.id = 'task-modal';
    taskModal.innerHTML = `
      <div class="modal-card">
        <div class="modal-header">
          <h3 id="modal-title"><i class="fa-solid fa-bolt" style="color: var(--cyan-400);"></i> Create Mission</h3>
          <button type="button" class="modal-close" id="modal-close-btn" aria-label="Close">&times;</button>
        </div>
        <form id="task-form">
          <div class="modal-body">
            <input type="hidden" id="task-id-input">
            <div class="form-group">
              <label class="form-label" for="task-title">Mission Title *</label>
              <input type="text" id="task-title" class="form-input" placeholder="e.g., Complete DSA Linked List Assignment" required>
            </div>
            <div class="form-group">
              <label class="form-label" for="task-desc">Description</label>
              <textarea id="task-desc" class="form-textarea" placeholder="Subtasks or context..."></textarea>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label" for="task-date">Date</label>
                <input type="date" id="task-date" class="form-input" required>
              </div>
              <div class="form-group">
                <label class="form-label" for="task-priority">Priority</label>
                <select id="task-priority" class="form-select">
                  <option value="Low">Low</option>
                  <option value="Medium" selected>Medium</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label" for="task-start-time">Start Time</label>
                <input type="time" id="task-start-time" class="form-input">
              </div>
              <div class="form-group">
                <label class="form-label" for="task-end-time">End Time</label>
                <input type="time" id="task-end-time" class="form-input">
              </div>
            </div>
            <div class="form-group">
              <label class="form-label" for="task-category">Subject / Category</label>
              <select id="task-category" class="form-select">
                <option value="DSA">DSA</option>
                <option value="Java">Java</option>
                <option value="DBMS">DBMS</option>
                <option value="Coding">Coding</option>
                <option value="Project">Project</option>
                <option value="College">College</option>
                <option value="Gym">Gym</option>
                <option value="Personal">Personal</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" for="task-notes">Notes</label>
              <input type="text" id="task-notes" class="form-input" placeholder="Optional notes">
            </div>
            <label class="checkbox-label">
              <input type="checkbox" id="task-is-focus">
              <span>Pin as Today's Focus item</span>
            </label>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" id="modal-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="modal-submit-btn">Save Mission</button>
          </div>
        </form>
      </div>
    `;
    document.body.appendChild(taskModal);
  }

  if (!document.getElementById('csv-modal')) {
    const csvModal = document.createElement('div');
    csvModal.className = 'modal-overlay';
    csvModal.id = 'csv-modal';
    csvModal.innerHTML = `
      <div class="modal-card">
        <div class="modal-header">
          <h3><i class="fa-solid fa-file-csv" style="color: var(--cyan-400);"></i> Import Tasks from CSV</h3>
          <button type="button" class="modal-close" id="csv-modal-close" aria-label="Close">&times;</button>
        </div>
        <div class="modal-body">
          <div class="csv-dropzone" id="csv-dropzone" style="border: 2px dashed rgba(139, 92, 246, 0.35); border-radius: 14px; padding: 28px 18px; text-align: center; cursor: pointer;">
            <i class="fa-solid fa-cloud-arrow-up" style="font-size: 2rem; color: var(--cyan-400); margin-bottom: 10px;"></i>
            <p style="font-weight: 600; margin-bottom: 4px;">Tap to choose a CSV file</p>
            <span style="font-size: 0.82rem; color: var(--text-muted);">Supports title, task_date, priority, category, start_time</span>
            <input type="file" id="csv-file-input" accept=".csv,.txt" style="display: none;">
          </div>
          <div id="csv-selected-info" style="display: none; padding: 12px; background: rgba(255,255,255,0.03); border-radius: var(--radius-sm); font-size: 0.85rem;"></div>
          <div style="margin-top: 8px; display: flex; justify-content: space-between; align-items: center;">
            <a href="/api/tasks/sample-csv" download="sample_tasks.csv" style="color: var(--cyan-400); font-size: 0.85rem; font-weight: 500;">
              <i class="fa-solid fa-download"></i> Download Sample CSV
            </a>
          </div>
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary" id="csv-modal-cancel">Cancel</button>
          <button type="button" class="btn btn-primary" id="csv-submit-btn" disabled>Import Tasks</button>
        </div>
      </div>
    `;
    document.body.appendChild(csvModal);
  }
}

// Global Modals Setup
function setupGlobalModals() {
  // Add Task Modal
  const addTaskModal = document.getElementById('task-modal');
  const openTaskBtns = document.querySelectorAll('[data-open-task-modal]');
  const closeTaskBtn = document.getElementById('modal-close-btn');
  const cancelTaskBtn = document.getElementById('modal-cancel-btn');
  const taskForm = document.getElementById('task-form');

  if (openTaskBtns) {
    openTaskBtns.forEach(btn => {
      btn.addEventListener('click', () => openTaskModal());
    });
  }

  if (closeTaskBtn) closeTaskBtn.addEventListener('click', closeTaskModal);
  if (cancelTaskBtn) cancelTaskBtn.addEventListener('click', closeTaskModal);
  if (addTaskModal) {
    addTaskModal.addEventListener('click', (e) => {
      if (e.target === addTaskModal) closeTaskModal();
    });
  }

  if (taskForm) {
    taskForm.addEventListener('submit', handleTaskFormSubmit);
  }

  // Inline Quick Add Mission Form (Dashboard / Tasks)
  const quickTaskForm = document.getElementById('quick-task-form');
  if (quickTaskForm) {
    quickTaskForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const input = document.getElementById('quick-task-input');
      const title = input ? input.value.trim() : '';
      if (!title) return;

      const submitBtn = quickTaskForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;

      try {
        const todayStr = window.airaIstToday();
        await api.post('/api/tasks', {
          title,
          task_date: todayStr,
          priority: 'Medium',
          category: 'Personal',
          is_focus: false
        });
        if (input) input.value = '';
        showToast('Mission added for today!', 'success');
        if (window.loadDashboard) window.loadDashboard();
        if (window.loadTasks) window.loadTasks();
        if (window.loadCalendar) window.loadCalendar();
      } catch (err) {
        showToast('Failed to add mission. Please try again.', 'error');
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }

  // Upload CSV Modal
  const csvModal = document.getElementById('csv-modal');
  const openCsvBtns = document.querySelectorAll('[data-open-csv-modal]');
  const closeCsvBtn = document.getElementById('csv-modal-close');
  const cancelCsvBtn = document.getElementById('csv-modal-cancel');
  const csvFileInput = document.getElementById('csv-file-input');
  const csvDropzone = document.getElementById('csv-dropzone');
  const submitCsvBtn = document.getElementById('csv-submit-btn');

  if (openCsvBtns) {
    openCsvBtns.forEach(btn => btn.addEventListener('click', openCsvModal));
  }
  if (closeCsvBtn) closeCsvBtn.addEventListener('click', closeCsvModal);
  if (cancelCsvBtn) cancelCsvBtn.addEventListener('click', closeCsvModal);
  if (csvModal) {
    csvModal.addEventListener('click', (e) => {
      if (e.target === csvModal) closeCsvModal();
    });
  }

  if (csvDropzone && csvFileInput) {
    csvDropzone.addEventListener('click', () => csvFileInput.click());
    csvDropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      csvDropzone.classList.add('dragover');
    });
    csvDropzone.addEventListener('dragleave', () => csvDropzone.classList.remove('dragover'));
    csvDropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      csvDropzone.classList.remove('dragover');
      if (e.dataTransfer.files.length > 0) {
        csvFileInput.files = e.dataTransfer.files;
        handleCsvFileSelected(csvFileInput.files[0]);
      }
    });

    csvFileInput.addEventListener('change', () => {
      if (csvFileInput.files.length > 0) {
        handleCsvFileSelected(csvFileInput.files[0]);
      }
    });
  }

  if (submitCsvBtn) {
    submitCsvBtn.addEventListener('click', handleCsvUploadSubmit);
  }

  // Ensure API download links work even when frontend is served from a different origin/port
  if (typeof API_BASE === 'string' && API_BASE !== window.location.origin) {
    document.querySelectorAll('a[href^="/api/"]').forEach(link => {
      link.href = `${API_BASE}${link.getAttribute('href')}`;
    });
  }

  // Keyboard shortcut: Press 'Q' or 'N' to open Add Task
  document.addEventListener('keydown', (e) => {
    if ((e.key === 'q' || e.key === 'Q' || e.key === 'n' || e.key === 'N') && 
        !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) {
      e.preventDefault();
      openTaskModal();
    }
  });
}

let _modalChecklistItems = [];

function renderModalChecklist() {
  const listEl = document.getElementById('task-checklist-items');
  if (!listEl) return;
  if (!_modalChecklistItems.length) {
    listEl.innerHTML = '<div style="font-size:0.76rem; color:var(--text-muted);">No checklist items yet.</div>';
    return;
  }
  listEl.innerHTML = _modalChecklistItems.map((it, idx) => `
    <div style="display:flex; align-items:center; gap:8px; padding:4px 8px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
      <input type="checkbox" ${it.done ? 'checked' : ''} data-chk-toggle="${idx}">
      <span style="flex:1; font-size:0.8rem; ${it.done ? 'text-decoration:line-through; color:var(--text-muted);' : ''}">${escCommonHtml(it.text)}</span>
      <button type="button" data-chk-del="${idx}" style="background:none; border:none; color:#F87171; cursor:pointer; font-size:0.85rem;" title="Remove">&times;</button>
    </div>
  `).join('');
  listEl.querySelectorAll('[data-chk-toggle]').forEach(cb => {
    cb.addEventListener('change', () => {
      const i = Number(cb.getAttribute('data-chk-toggle'));
      if (_modalChecklistItems[i]) _modalChecklistItems[i].done = cb.checked;
      renderModalChecklist();
    });
  });
  listEl.querySelectorAll('[data-chk-del]').forEach(btn => {
    btn.addEventListener('click', () => {
      const i = Number(btn.getAttribute('data-chk-del'));
      _modalChecklistItems.splice(i, 1);
      renderModalChecklist();
    });
  });
}

function ensureStudyTaskModalFields() {
  const form = document.getElementById('task-form');
  if (!form) return;
  const body = form.querySelector('.modal-body');
  if (!body || document.getElementById('task-subject')) return;

  const studyFieldsWrap = document.createElement('div');
  studyFieldsWrap.id = 'task-study-fields-wrap';
  studyFieldsWrap.style.cssText = 'display:flex; flex-direction:column; gap:10px;';
  studyFieldsWrap.innerHTML = `
    <div class="form-row">
      <div class="form-group">
        <label class="form-label" for="task-type">Task Type</label>
        <select id="task-type" class="form-select">
          <option value="personal">Personal</option>
          <option value="study">Study</option>
          <option value="revision">Revision / Mock Test</option>
          <option value="exam">Exam</option>
        </select>
      </div>
      <div class="form-group">
        <label class="form-label" for="task-status-select">Status</label>
        <select id="task-status-select" class="form-select">
          <option value="Pending">Pending</option>
          <option value="In Progress">In Progress</option>
          <option value="Completed">Completed</option>
        </select>
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label" for="task-subject">Subject</label>
        <select id="task-subject" class="form-select">
          <option value="">None (Personal)</option>
          ${window.SEM5_SUBJECTS.map(s => `<option value="${escCommonHtml(s)}">${escCommonHtml(s)}</option>`).join('')}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label" for="task-unit-number">Unit Number</label>
        <input type="text" id="task-unit-number" class="form-input" placeholder="e.g., Unit 1–2">
      </div>
    </div>
    <div class="form-group">
      <label class="form-label" for="task-est-mins">Estimated Duration (minutes)</label>
      <input type="number" id="task-est-mins" class="form-input" min="5" max="720" step="5" placeholder="e.g., 120">
    </div>
  `;

  const catEl = document.getElementById('task-category')?.closest('.form-group');
  if (catEl) {
    catEl.after(studyFieldsWrap);
  } else {
    body.appendChild(studyFieldsWrap);
  }

  const checklistWrap = document.createElement('div');
  checklistWrap.className = 'form-group';
  checklistWrap.innerHTML = `
    <label class="form-label">Checklist</label>
    <div id="task-checklist-items" style="display:flex; flex-direction:column; gap:5px; margin-bottom:6px;"></div>
    <div style="display:flex; gap:6px;">
      <input type="text" id="task-checklist-new" class="form-input" placeholder="Add checklist step..." style="flex:1;">
      <button type="button" class="btn btn-secondary btn-sm" id="task-checklist-add-btn">+ Step</button>
    </div>
  `;
  const focusLabel = document.getElementById('task-is-focus')?.closest('label');
  if (focusLabel) focusLabel.before(checklistWrap);
  else body.appendChild(checklistWrap);

  document.getElementById('task-checklist-add-btn')?.addEventListener('click', () => {
    const inp = document.getElementById('task-checklist-new');
    const txt = (inp?.value || '').trim();
    if (!txt) return;
    _modalChecklistItems.push({ text: txt, done: false });
    if (inp) inp.value = '';
    renderModalChecklist();
  });

  const syncEndFromDuration = () => {
    const st = document.getElementById('task-start-time')?.value;
    const mins = parseInt(document.getElementById('task-est-mins')?.value || '', 10);
    const endEl = document.getElementById('task-end-time');
    if (st && mins > 0 && endEl) {
      const [h, m] = st.split(':').map(Number);
      const tot = Math.min(23 * 60 + 59, h * 60 + m + mins);
      endEl.value = `${String(Math.floor(tot / 60)).padStart(2, '0')}:${String(tot % 60).padStart(2, '0')}`;
    }
  };
  document.getElementById('task-est-mins')?.addEventListener('change', syncEndFromDuration);
  document.getElementById('task-start-time')?.addEventListener('change', syncEndFromDuration);
}

function openTaskModal(prefilledDate = null, taskData = null) {
  ensureStudyTaskModalFields();
  const modal = document.getElementById('task-modal');
  const titleEl = document.getElementById('modal-title');
  const idInput = document.getElementById('task-id-input');
  const taskDateInput = document.getElementById('task-date');

  if (taskData) {
    if (titleEl) titleEl.textContent = 'Edit Task';
    if (idInput) idInput.value = taskData.id || '';
    document.getElementById('task-title').value = taskData.title || '';
    document.getElementById('task-desc').value = taskData.description || '';
    document.getElementById('task-date').value = taskData.task_date || '';
    document.getElementById('task-start-time').value = taskData.start_time || '';
    document.getElementById('task-end-time').value = taskData.end_time || '';
    document.getElementById('task-priority').value = taskData.priority || 'Medium';
    const catSel = document.getElementById('task-category');
    if (catSel) {
      const val = taskData.category || 'Personal';
      if (!Array.from(catSel.options).some(o => o.value === val)) {
        const opt = document.createElement('option');
        opt.value = val;
        opt.textContent = val;
        catSel.appendChild(opt);
      }
      catSel.value = val;
    }
    document.getElementById('task-notes').value = taskData.notes || '';
    const subjSel = document.getElementById('task-subject');
    if (subjSel) {
      const sval = taskData.subject || '';
      if (sval && !Array.from(subjSel.options).some(o => o.value === sval)) {
        const opt = document.createElement('option');
        opt.value = sval;
        opt.textContent = sval;
        subjSel.appendChild(opt);
      }
      subjSel.value = sval;
    }
    const unitEl = document.getElementById('task-unit-number');
    if (unitEl) unitEl.value = taskData.unit_number || '';
    const minsEl = document.getElementById('task-est-mins');
    if (minsEl) minsEl.value = taskData.estimated_minutes || '';
    const typeEl = document.getElementById('task-type');
    if (typeEl) typeEl.value = taskData.task_type || 'personal';
    const statusEl = document.getElementById('task-status-select');
    if (statusEl) statusEl.value = taskData.completed ? 'Completed' : (taskData.task_status || 'Pending');
    _modalChecklistItems = Array.isArray(taskData.checklist) ? taskData.checklist.map(c => ({ text: c.text || '', done: !!c.done })) : [];
    renderModalChecklist();
    const focusCheck = document.getElementById('task-is-focus');
    if (focusCheck) focusCheck.checked = Boolean(taskData.is_focus);
  } else {
    if (titleEl) titleEl.textContent = 'Add New Task';
    if (idInput) idInput.value = '';
    const form = document.getElementById('task-form');
    if (form) form.reset();
    const todayStr = prefilledDate || window.airaIstToday();
    if (taskDateInput) taskDateInput.value = todayStr;
    const typeEl = document.getElementById('task-type');
    if (typeEl) typeEl.value = 'personal';
    const statusEl = document.getElementById('task-status-select');
    if (statusEl) statusEl.value = 'Pending';
    _modalChecklistItems = [];
    renderModalChecklist();
  }

  if (modal) {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }
  const titleField = document.getElementById('task-title');
  if (titleField) setTimeout(() => titleField.focus(), 100);
}

function closeTaskModal() {
  const modal = document.getElementById('task-modal');
  if (modal) modal.classList.remove('active');
  document.body.style.overflow = '';
}

async function handleTaskFormSubmit(e) {
  e.preventDefault();
  const id = document.getElementById('task-id-input').value;
  const estVal = parseInt(document.getElementById('task-est-mins')?.value || '', 10);
  const taskStatus = document.getElementById('task-status-select')?.value || 'Pending';
  const subjectVal = document.getElementById('task-subject')?.value || '';
  let taskType = document.getElementById('task-type')?.value || 'personal';
  if (subjectVal && taskType === 'personal') taskType = 'study';

  const payload = {
    title: document.getElementById('task-title').value.trim(),
    description: document.getElementById('task-desc').value.trim(),
    task_date: document.getElementById('task-date').value,
    start_time: document.getElementById('task-start-time').value || null,
    end_time: document.getElementById('task-end-time').value || null,
    estimated_minutes: !isNaN(estVal) && estVal >= 5 ? estVal : null,
    priority: document.getElementById('task-priority').value,
    category: document.getElementById('task-category').value,
    subject: subjectVal,
    unit_number: (document.getElementById('task-unit-number')?.value || '').trim(),
    task_type: taskType,
    task_status: taskStatus,
    completed: taskStatus === 'Completed',
    notes: document.getElementById('task-notes').value.trim(),
    checklist: _modalChecklistItems,
    is_focus: document.getElementById('task-is-focus')?.checked || false
  };

  try {
    if (id) {
      await api.put(`/api/tasks/${id}`, payload);
      showToast('Task updated successfully!', 'success');
    } else {
      await api.post('/api/tasks', payload);
      showToast('Task created successfully!', 'success');
    }
    closeTaskModal();

    if (window.loadDashboard) window.loadDashboard();
    if (window.loadTasks) window.loadTasks();
    if (window.loadCalendar) window.loadCalendar();
    window.dispatchEvent(new CustomEvent('aira:task-saved', { detail: payload }));
  } catch (err) {
    showToast('Failed to save task. Please try again.', 'error');
  }
}

function attachDialogLightDismiss(dialog) {
  if (!dialog || dialog._airaDismissBound) return;
  dialog._airaDismissBound = true;
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (ev) => {
      const r = dialog.getBoundingClientRect();
      return ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom;
    };
    let pressedOutside = false;
    dialog.addEventListener('pointerdown', (ev) => { pressedOutside = outside(ev); });
    dialog.addEventListener('pointerup', (ev) => { if (pressedOutside && outside(ev)) dialog.close(); });
  }
}

window.openRescheduleDialog = function (task, onSaved = null) {
  if (!task) return;
  let dlg = document.getElementById('aira-reschedule-dialog');
  if (!dlg) {
    dlg = document.createElement('dialog');
    dlg.id = 'aira-reschedule-dialog';
    dlg.className = 'aira-dialog';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'resched-dlg-title');
    dlg.innerHTML = `
      <div class="modal-header">
        <h3 id="resched-dlg-title"><i class="fa-regular fa-calendar-days" style="color:var(--cyan-400);"></i> Reschedule Task</h3>
        <button type="button" class="modal-close" id="resched-dlg-close" aria-label="Close">&times;</button>
      </div>
      <form id="resched-dlg-form">
        <div class="modal-body" style="display:flex; flex-direction:column; gap:12px;">
          <div id="resched-task-name" style="font-weight:700; color:#fff; font-size:0.95rem;"></div>
          <div class="form-row">
            <div class="form-group">
              <label class="form-label" for="resched-date">New Date *</label>
              <input type="date" id="resched-date" class="form-input" required autofocus>
            </div>
            <div class="form-group">
              <label class="form-label" for="resched-time">Start Time</label>
              <input type="time" id="resched-time" class="form-input">
            </div>
          </div>
          <div class="form-group">
            <label class="form-label" for="resched-mins">Estimated Duration (min)</label>
            <input type="number" id="resched-mins" class="form-input" min="5" max="720" step="5">
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button type="button" class="btn btn-secondary btn-sm" id="resched-today-btn">Today</button>
            <button type="button" class="btn btn-secondary btn-sm" id="resched-tomorrow-btn">Tomorrow</button>
          </div>
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary" id="resched-cancel-btn">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Schedule</button>
        </div>
      </form>
    `;
    document.body.appendChild(dlg);
    attachDialogLightDismiss(dlg);
    document.getElementById('resched-dlg-close')?.addEventListener('click', () => dlg.close());
    document.getElementById('resched-cancel-btn')?.addEventListener('click', () => dlg.close());
    document.getElementById('resched-today-btn')?.addEventListener('click', () => {
      document.getElementById('resched-date').value = window.airaIstToday();
    });
    document.getElementById('resched-tomorrow-btn')?.addEventListener('click', () => {
      document.getElementById('resched-date').value = window.airaIstDateOffset(1);
    });
  }

  document.getElementById('resched-task-name').textContent = task.title || '';
  document.getElementById('resched-date').value = task.task_date || window.airaIstToday();
  document.getElementById('resched-time').value = task.start_time || '';
  document.getElementById('resched-mins').value = task.estimated_minutes || '';

  const form = document.getElementById('resched-dlg-form');
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const newDate = document.getElementById('resched-date').value;
    const newTime = document.getElementById('resched-time').value || null;
    const newMins = parseInt(document.getElementById('resched-mins').value || '', 10);
    try {
      const updated = await api.put(`/api/tasks/${task.id}`, {
        task_date: newDate,
        start_time: newTime,
        estimated_minutes: !isNaN(newMins) && newMins >= 5 ? newMins : null,
      });
      dlg.close();
      showToast(`Rescheduled to ${newDate}`, 'success');
      if (typeof onSaved === 'function') onSaved(updated);
      if (window.loadTasks) window.loadTasks();
      if (window.loadCalendar) window.loadCalendar();
      if (window.loadDashboard) window.loadDashboard();
    } catch (_) {
      showToast('Failed to reschedule task', 'error');
    }
  };
  dlg.showModal();
};

window.openTaskDetailDialog = function (task, onChanged = null) {
  if (!task) return;
  let current = { ...task, checklist: Array.isArray(task.checklist) ? task.checklist.map(c => ({ ...c })) : [] };
  let dlg = document.getElementById('aira-task-detail-dialog');
  if (!dlg) {
    dlg = document.createElement('dialog');
    dlg.id = 'aira-task-detail-dialog';
    dlg.className = 'aira-dialog';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'td-dlg-title');
    dlg.innerHTML = `
      <div class="modal-header">
        <h3 id="td-dlg-title" style="font-size:1.05rem;">Task Details</h3>
        <button type="button" class="modal-close" id="td-dlg-close" aria-label="Close">&times;</button>
      </div>
      <div class="modal-body" id="td-dlg-body" style="display:flex; flex-direction:column; gap:12px;"></div>
      <div class="modal-footer" id="td-dlg-footer" style="flex-wrap:wrap;"></div>
    `;
    document.body.appendChild(dlg);
    attachDialogLightDismiss(dlg);
    document.getElementById('td-dlg-close')?.addEventListener('click', () => dlg.close());
  }

  const refreshAll = () => {
    if (typeof onChanged === 'function') onChanged(current);
    if (window.loadTasks) window.loadTasks();
    if (window.loadCalendar) window.loadCalendar();
    if (window.loadDashboard) window.loadDashboard();
  };

  const renderDetail = () => {
    const titleEl = document.getElementById('td-dlg-title');
    const bodyEl = document.getElementById('td-dlg-body');
    const footerEl = document.getElementById('td-dlg-footer');
    const isDone = Boolean(current.completed);
    const tType = (current.task_type || 'personal').toLowerCase();
    const typeLabel = tType === 'revision' ? 'Revision' : (tType === 'study' ? 'Study' : (tType === 'exam' ? 'Examination' : 'Personal'));
    titleEl.textContent = current.title || 'Task Details';

    bodyEl.innerHTML = `
      <div style="display:flex; flex-wrap:wrap; gap:6px;">
        <span class="badge badge-type-${escCommonHtml(tType)}">${typeLabel}</span>
        ${current.subject ? `<span class="badge badge-category">${escCommonHtml(current.subject)}</span>` : ''}
        ${current.unit_number ? `<span class="badge badge-unit">${escCommonHtml(current.unit_number)}</span>` : ''}
        <span class="badge badge-priority-${escCommonHtml((current.priority || 'medium').toLowerCase())}">${escCommonHtml(current.priority || 'Medium')}</span>
      </div>
      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:8px; font-size:0.82rem;">
        <div style="padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
          <div style="color:var(--text-muted); font-size:0.72rem;">SCHEDULED DATE</div>
          <strong>${escCommonHtml(current.task_date || 'Unscheduled')}</strong>
        </div>
        <div style="padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
          <div style="color:var(--text-muted); font-size:0.72rem;">TIME & DURATION</div>
          <strong>${escCommonHtml(current.start_time || 'Flexible')}${current.end_time ? '–' + escCommonHtml(current.end_time) : ''}${current.estimated_minutes ? ` (${current.estimated_minutes}m)` : ''}</strong>
        </div>
        <div style="padding:8px 10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
          <div style="color:var(--text-muted); font-size:0.72rem;">STATUS</div>
          <select id="td-status-select" class="form-select" style="padding:4px 8px; margin-top:2px; font-size:0.8rem;">
            <option value="Pending" ${(!isDone && current.task_status !== 'In Progress') ? 'selected' : ''}>Pending</option>
            <option value="In Progress" ${(!isDone && current.task_status === 'In Progress') ? 'selected' : ''}>In Progress</option>
            <option value="Completed" ${isDone ? 'selected' : ''}>Completed</option>
          </select>
        </div>
      </div>
      ${current.completed_at ? `<div style="font-size:0.78rem; color:var(--success);"><i class="fa-solid fa-circle-check"></i> Completed at: ${escCommonHtml(window.airaFormatIstTimestamp(current.completed_at))}</div>` : ''}
      ${current.description ? `<div style="font-size:0.84rem; color:var(--text-secondary); line-height:1.5;">${escCommonHtml(current.description)}</div>` : ''}
      ${current.notes ? `<div style="padding:8px 12px; border-radius:10px; background:rgba(139,92,246,0.08); border:1px solid var(--border); font-size:0.8rem;"><strong style="color:var(--purple-300);">Notes:</strong> ${escCommonHtml(current.notes)}</div>` : ''}
      <div>
        <div style="font-size:0.78rem; font-weight:700; color:var(--text-muted); text-transform:uppercase; margin-bottom:6px;">Checklist (${current.checklist.filter(c => c.done).length}/${current.checklist.length})</div>
        <div id="td-checklist-wrap" style="display:flex; flex-direction:column; gap:6px;">
          ${current.checklist.length ? current.checklist.map((it, idx) => `
            <label style="display:flex; align-items:center; gap:8px; padding:6px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border); cursor:pointer;">
              <input type="checkbox" data-td-chk="${idx}" ${it.done ? 'checked' : ''}>
              <span style="flex:1; font-size:0.82rem; ${it.done ? 'text-decoration:line-through; color:var(--text-muted);' : ''}">${escCommonHtml(it.text)}</span>
            </label>
          `).join('') : '<div style="font-size:0.8rem; color:var(--text-muted);">No checklist items.</div>'}
        </div>
        <div style="display:flex; gap:6px; margin-top:8px;">
          <input type="text" id="td-new-chk" class="form-input" placeholder="Add checklist item..." style="flex:1;">
          <button type="button" class="btn btn-secondary btn-sm" id="td-add-chk-btn">+ Add</button>
        </div>
      </div>
    `;

    footerEl.innerHTML = `
      <button type="button" class="btn ${isDone ? 'btn-secondary' : 'btn-primary'} btn-sm" id="td-toggle-done-btn">
        <i class="fa-solid ${isDone ? 'fa-rotate-left' : 'fa-check'}"></i> ${isDone ? 'Reopen' : 'Mark Completed'}
      </button>
      ${!isDone ? `<button type="button" class="btn btn-secondary btn-sm" id="td-resched-btn"><i class="fa-regular fa-calendar"></i> Reschedule</button>` : ''}
      <button type="button" class="btn btn-secondary btn-sm" id="td-edit-btn"><i class="fa-solid fa-pen"></i> Edit</button>
      <button type="button" class="btn btn-secondary btn-sm" id="td-del-btn" style="color:#F87171;"><i class="fa-solid fa-trash-can"></i> Delete</button>
    `;

    document.getElementById('td-status-select')?.addEventListener('change', async (e) => {
      const val = e.target.value;
      const updated = await api.put(`/api/tasks/${current.id}`, { task_status: val, completed: val === 'Completed' });
      current = updated;
      showToast(`Status updated to ${val}`, 'success');
      renderDetail();
      refreshAll();
    });

    bodyEl.querySelectorAll('[data-td-chk]').forEach(cb => {
      cb.addEventListener('change', async () => {
        const idx = Number(cb.getAttribute('data-td-chk'));
        current.checklist[idx].done = cb.checked;
        const updated = await api.put(`/api/tasks/${current.id}`, { checklist: current.checklist });
        current = updated;
        renderDetail();
        refreshAll();
      });
    });

    document.getElementById('td-add-chk-btn')?.addEventListener('click', async () => {
      const inp = document.getElementById('td-new-chk');
      const txt = (inp?.value || '').trim();
      if (!txt) return;
      current.checklist.push({ text: txt, done: false });
      const updated = await api.put(`/api/tasks/${current.id}`, { checklist: current.checklist });
      current = updated;
      renderDetail();
      refreshAll();
    });

    document.getElementById('td-toggle-done-btn')?.addEventListener('click', async () => {
      const updated = await api.patch(`/api/tasks/${current.id}/toggle-complete`);
      current = updated;
      showToast(current.completed ? 'Task completed!' : 'Task reopened', 'success');
      renderDetail();
      refreshAll();
    });

    document.getElementById('td-resched-btn')?.addEventListener('click', () => {
      dlg.close();
      window.openRescheduleDialog(current, onChanged);
    });

    document.getElementById('td-edit-btn')?.addEventListener('click', () => {
      dlg.close();
      openTaskModal(null, current);
    });

    document.getElementById('td-del-btn')?.addEventListener('click', async () => {
      if (!confirm('Delete this task permanently?')) return;
      await api.delete(`/api/tasks/${current.id}`);
      dlg.close();
      showToast('Task deleted', 'info');
      refreshAll();
    });
  };

  renderDetail();
  dlg.showModal();
};

// CSV Handlers
let selectedCsvFile = null;

function resetCsvSelection() {
  selectedCsvFile = null;
  const input = document.getElementById('csv-file-input');
  if (input) input.value = '';
  const preview = document.getElementById('csv-selected-info');
  if (preview) {
    preview.style.display = 'none';
    preview.innerHTML = '';
  }
  const submitBtn = document.getElementById('csv-submit-btn');
  if (submitBtn) submitBtn.disabled = true;
}

function openCsvModal() {
  resetCsvSelection();
  const modal = document.getElementById('csv-modal');
  if (modal) {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }
}

function closeCsvModal() {
  const modal = document.getElementById('csv-modal');
  if (modal) modal.classList.remove('active');
  document.body.style.overflow = '';
  resetCsvSelection();
}

function handleCsvFileSelected(file) {
  if (!file) return;
  const name = (file.name || '').toLowerCase();
  if (!name.endsWith('.csv') && !name.endsWith('.txt')) {
    showToast('Please select a valid .csv file', 'error');
    resetCsvSelection();
    return;
  }

  selectedCsvFile = file;
  const preview = document.getElementById('csv-selected-info');
  if (preview) {
    preview.style.display = 'block';
    preview.innerHTML = `<strong>Selected file:</strong> ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
  }
  const submitBtn = document.getElementById('csv-submit-btn');
  if (submitBtn) submitBtn.disabled = false;
}

async function handleCsvUploadSubmit() {
  if (!selectedCsvFile) {
    showToast('Please select a CSV file first', 'error');
    return;
  }

  const submitBtn = document.getElementById('csv-submit-btn');
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Importing...';
  }

  try {
    const res = await api.uploadFile('/api/tasks/upload-csv', selectedCsvFile);
    if (res.imported_count > 0) {
      const skippedNote = res.skipped_count > 0 ? ` (${res.skipped_count} skipped)` : '';
      showToast(`Successfully imported ${res.imported_count} task(s)!${skippedNote}`, 'success');
      closeCsvModal();

      if (window.loadDashboard) window.loadDashboard();
      if (window.loadTasks) window.loadTasks();
      if (window.loadCalendar) window.loadCalendar();
      if (window.loadHistory) window.loadHistory();
    } else {
      const detail = res.errors && res.errors.length > 0 ? res.errors[0] : 'No valid task rows found.';
      showToast(`No tasks imported: ${detail}`, 'error');
    }
  } catch (err) {
    showToast('Failed to import CSV. Check format and try again.', 'error');
  } finally {
    if (submitBtn) {
      submitBtn.disabled = !selectedCsvFile;
      submitBtn.innerHTML = 'Import Tasks';
    }
  }
}

async function populateCategorySelects() {
  try {
    const [categories, exams] = await Promise.all([
      api.get('/api/settings/categories').catch(() => []),
      api.get('/api/exams/subjects').catch(() => [])
    ]);
    const select = document.getElementById('task-category');
    if (select) {
      const names = new Set((categories || []).map(c => c.name));
      (exams || []).forEach(ex => { if (ex.subject_name) names.add(ex.subject_name); });
      if (names.size > 0) {
        select.innerHTML = Array.from(names).map(n => `<option value="${n}">${n}</option>`).join('');
      }
    }
  } catch (e) {
    // defaults already in HTML
  }
}

// Floating Bottom Pill Navigation Bar (Mobile View with Smooth Sliding Spotlight)
function setupMobilePillNav() {
  const path = window.location.pathname.toLowerCase();
  if (path.endsWith('/index.html') || path === '/' || path.endsWith('/login.html')) return;
  if (document.getElementById('mobile-pill-nav')) return;

  const isActive = (page) => path.includes(page) ? 'active' : '';

  const nav = document.createElement('nav');
  nav.id = 'mobile-pill-nav';
  nav.className = 'mobile-pill-nav';
  nav.setAttribute('aria-label', 'Bottom Navigation');
  nav.innerHTML = `
    <div class="mobile-pill-spotlight" id="mobile-pill-spotlight"></div>
    <a href="dashboard.html" class="mobile-pill-item ${isActive('dashboard.html')}" data-idx="0" data-label="Home" title="Home">
      <i class="fa-solid fa-house"></i>
      <span class="pill-tooltip">Home</span>
    </a>
    <a href="my-day.html" class="mobile-pill-item ${isActive('my-day.html')}" data-idx="1" data-label="My Day" title="My Day">
      <i class="fa-solid fa-sun"></i>
      <span class="pill-tooltip">My Day</span>
    </a>
    <button type="button" id="mobile-pill-add-btn" class="mobile-pill-item mobile-pill-center" data-idx="2" data-label="Quick Capture" title="Quick Capture" data-open-quick-capture>
      <i class="fa-solid fa-circle-plus"></i>
      <span class="pill-tooltip">Quick Add</span>
    </button>
    <a href="courses.html" class="mobile-pill-item ${isActive('courses.html')}" data-idx="3" data-label="Courses" title="Courses">
      <i class="fa-solid fa-layer-group"></i>
      <span class="pill-tooltip">Courses</span>
    </a>
    <a href="study.html" class="mobile-pill-item ${isActive('study.html')}" data-idx="4" data-label="Study" title="Study">
      <i class="fa-solid fa-graduation-cap"></i>
      <span class="pill-tooltip">Study</span>
    </a>
  `;

  document.body.appendChild(nav);

  const spotlight = document.getElementById('mobile-pill-spotlight');
  const items = nav.querySelectorAll('.mobile-pill-item');
  let activeIdx = 0;
  items.forEach((el, idx) => {
    if (el.classList.contains('active')) activeIdx = idx;
  });
  if (!nav.querySelector('.mobile-pill-item.active')) {
    activeIdx = 2; // Center fallback on sub-pages
  }

  const prevIdxRaw = sessionStorage.getItem('aira_pill_idx');
  const prevIdx = prevIdxRaw !== null ? parseInt(prevIdxRaw, 10) : activeIdx;

  if (spotlight) {
    spotlight.style.transition = 'none';
    spotlight.style.left = `${prevIdx * 20}%`;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        spotlight.style.transition = 'left 0.38s cubic-bezier(0.34, 1.56, 0.64, 1)';
        spotlight.style.left = `${activeIdx * 20}%`;
        sessionStorage.setItem('aira_pill_idx', String(activeIdx));
      });
    });
  }

  items.forEach((el, idx) => {
    el.addEventListener('click', (e) => {
      if (spotlight) {
        spotlight.style.left = `${idx * 20}%`;
        sessionStorage.setItem('aira_pill_idx', String(idx));
      }
      items.forEach(i => i.classList.remove('active'));
      el.classList.add('active');

      if (el.tagName === 'A') {
        const href = el.getAttribute('href');
        if (href && !path.includes(href)) {
          e.preventDefault();
          setTimeout(() => { window.location.href = href; }, 160);
        }
      }
    });
  });

  const addBtn = document.getElementById('mobile-pill-add-btn');
  if (addBtn) {
    addBtn.addEventListener('click', () => {
      const pagePrimaryCreate =
        document.getElementById('open-goal-modal-btn') ||
        document.getElementById('open-habit-modal-btn') ||
        document.getElementById('open-note-modal-btn') ||
        document.getElementById('btn-add-subject') ||
        document.getElementById('btn-add-problem') ||
        document.getElementById('open-add-subject-modal-btn');

      if (pagePrimaryCreate && !path.includes('dashboard.html') && !path.includes('tasks.html')) {
        pagePrimaryCreate.click();
      } else if (document.getElementById('task-modal')) {
        openTaskModal();
      } else if (pagePrimaryCreate) {
        pagePrimaryCreate.click();
      } else {
        window.location.href = 'tasks.html';
      }
    });
  }
}

// In-App Notification Center
async function setupNotifications() {
  const bellBtn = document.querySelector('button[title="Notifications"]');
  if (!bellBtn) return;

  let popover = document.getElementById('aira-notif-popover');
  if (!popover) {
    popover = document.createElement('div');
    popover.id = 'aira-notif-popover';
    popover.style.cssText = 'display:none; position:fixed; top:68px; right:16px; width:min(340px, calc(100vw - 32px)); max-height:420px; overflow-y:auto; background:var(--bg-secondary); border:1px solid var(--border-purple); border-radius:16px; box-shadow:var(--shadow-lg); z-index:200; padding:16px;';
    document.body.appendChild(popover);
  }

  let notifications = [];
  const renderPopover = () => {
    const unread = notifications.filter(n => !n.is_read);
    const dot = bellBtn.querySelector('span');
    if (dot) dot.style.display = unread.length > 0 ? 'block' : 'none';

    popover.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; padding-bottom:8px; border-bottom:1px solid var(--border); gap:8px; flex-wrap:wrap;">
        <strong style="font-size:0.9rem; color:var(--text-primary);">Notifications (${unread.length})</strong>
        <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
          ${(typeof Notification !== 'undefined' && Notification.permission !== 'granted') ? '<button type="button" id="aira-req-notif-perm-btn" style="background:rgba(139,92,246,0.18); border:1px solid rgba(139,92,246,0.35); border-radius:999px; color:#C4B5FD; padding:2px 8px; font-size:0.7rem; font-weight:600; cursor:pointer;">Enable Alerts</button>' : ''}
          <a href="settings.html#sec-notifications" style="color:var(--text-muted); font-size:0.74rem; text-decoration:none;">Times</a>
          <button type="button" id="aira-mark-read-btn" style="background:none; border:none; color:var(--cyan-400); font-size:0.78rem; font-weight:600; cursor:pointer;">Mark all read</button>
        </div>
      </div>
      ${notifications.length === 0 ? '<div style="text-align:center; padding:20px; color:var(--text-muted); font-size:0.85rem;">All caught up! No upcoming alerts.</div>' : notifications.map(n => `
        <a href="${escapeHtml(n.action_url || n.link || 'dashboard.html')}" data-nid="${escapeHtml(String(n.id || ''))}" class="aira-notif-item" style="display:block; padding:10px 12px; border-radius:10px; text-decoration:none; margin-bottom:6px; background:${n.is_read ? 'transparent' : 'rgba(108,99,255,0.12)'}; border:1px solid var(--border);">
          <div style="font-size:0.84rem; font-weight:600; color:var(--text-primary);">${escapeHtml(n.title || '')}</div>
          <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">${escapeHtml(n.message || n.subtitle || '')}</div>
        </a>
      `).join('')}
    `;

    popover.querySelectorAll('.aira-notif-item').forEach(a => {
      a.addEventListener('click', () => {
        const nid = a.getAttribute('data-nid');
        if (nid) fetch(`/api/daily/notifications/${nid}/read`, { method: 'PATCH' }).catch(() => {});
      });
    });

    document.getElementById('aira-req-notif-perm-btn')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      if (typeof Notification === 'undefined') return;
      const perm = await Notification.requestPermission();
      if (perm === 'granted') {
        await api.put('/api/daily/notification-settings', { browser_push_enabled: true }).catch(() => {});
        showToast('Browser/PWA notifications enabled!', 'success');
        await refreshNotifications(true);
      } else {
        showToast(`Notification permission: ${perm}`, 'info');
      }
      renderPopover();
    });

    document.getElementById('aira-mark-read-btn')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await fetch('/api/daily/notifications/read-all', { method: 'POST' }).catch(() => {});
      notifications = notifications.map(n => ({ ...n, is_read: true }));
      renderPopover();
    });
  };

  const getDeliveredSet = () => {
    try {
      const arr = JSON.parse(localStorage.getItem('aira_delivered_notif_ids') || '[]');
      return Array.isArray(arr) ? arr : [];
    } catch (_) {
      return [];
    }
  };
  const saveDeliveredSet = (arr) => {
    try {
      localStorage.setItem('aira_delivered_notif_ids', JSON.stringify(arr.slice(-100)));
    } catch (_) {}
  };

  const deliverBrowserNotifications = async (items, cfg) => {
    const pushAllowed = typeof Notification !== 'undefined' && Notification.permission === 'granted';
    if (!pushAllowed || cfg.browser_push_enabled === false) return;

    const allowedKinds = new Set([
      'study_target_today',
      'upcoming_study_session',
      'task_due_today',
      'overdue_task',
      'exam_alert',
      'revision_due',
      'morning_plan',
      'evening_review',
    ]);
    const delivered = getDeliveredSet();
    const toSend = items.filter(n => {
      if (n.is_read) return false;
      const key = String(n.notif_key || n.id || '');
      if (!key || delivered.includes(key)) return false;
      return allowedKinds.has(n.kind) || key.includes('sem5');
    });
    if (!toSend.length) return;

    let swReg = null;
    try {
      if (navigator.serviceWorker && navigator.serviceWorker.controller) {
        swReg = await navigator.serviceWorker.ready;
      }
    } catch (_) {}

    for (const item of toSend.slice(0, 3)) {
      const key = String(item.notif_key || item.id);
      const targetHref = new URL(item.action_url || item.link || 'dashboard.html', window.location.href).href;
      try {
        const opts = {
          body: item.message || '',
          icon: '/icons/icon-192.png',
          badge: '/icons/icon-192.png',
          tag: key,
          data: { url: targetHref },
        };
        if (swReg && typeof swReg.showNotification === 'function') {
          await swReg.showNotification(item.title, opts);
        } else {
          const notif = new Notification(item.title, opts);
          notif.onclick = () => {
            window.focus();
            window.location.href = targetHref;
          };
        }
        delivered.push(key);
      } catch (_) {}
    }
    saveDeliveredSet(delivered);
  };

  async function refreshNotifications(deliverNew = false) {
    try {
      const [res, cfgRes] = await Promise.all([
        fetch('/api/daily/notifications'),
        fetch('/api/daily/notification-settings').catch(() => null),
      ]);
      const cfg = (cfgRes && cfgRes.ok) ? await cfgRes.json() : {};
      if (res.ok) {
        notifications = await res.json();
        if (deliverNew) {
          await deliverBrowserNotifications(notifications, cfg);
        }
      }
    } catch (_) {}
    renderPopover();
  }

  await refreshNotifications(true);
  if (!window.__airaNotifPollTimer) {
    window.__airaNotifPollTimer = setInterval(() => {
      refreshNotifications(true).catch(() => {});
    }, 60000);
  }

  bellBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    popover.style.display = popover.style.display === 'none' ? 'block' : 'none';
  });
  document.addEventListener('click', (e) => {
    if (!popover.contains(e.target) && !bellBtn.contains(e.target)) {
      popover.style.display = 'none';
    }
  });
}

// Global Appearance Applier (Theme, Accent Color, Density, Font Size)
window.applyAppearancePreferences = function (app) {
  if (!app) return;
  localStorage.setItem('aira_appearance', JSON.stringify(app));
  const root = document.documentElement;

  let effectiveTheme = app.theme || 'dark';
  if (effectiveTheme === 'system') {
    effectiveTheme = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  }

  if (effectiveTheme === 'light') {
    root.style.setProperty('--bg-primary', '#F5F8FA');
    root.style.setProperty('--bg-secondary', '#FFFFFF');
    root.style.setProperty('--bg-tertiary', '#EDF2F5');
    root.style.setProperty('--surface', '#FFFFFF');
    root.style.setProperty('--surface-card', '#FFFFFF');
    root.style.setProperty('--surface-hover', '#EDF3F6');
    root.style.setProperty('--surface-input', '#FFFFFF');
    root.style.setProperty('--text-primary', '#101C25');
    root.style.setProperty('--text-secondary', '#354956');
    root.style.setProperty('--text-muted', '#526574');
    root.style.setProperty('--border', '#DFE7EC');
    document.body.style.backgroundColor = '#F5F8FA';
    document.body.style.color = '#101C25';
  } else {
    root.style.setProperty('--bg-primary', '#080B16');
    root.style.setProperty('--bg-secondary', '#0D1020');
    root.style.setProperty('--bg-tertiary', '#11172A');
    root.style.setProperty('--surface', 'rgba(13, 16, 32, 0.85)');
    root.style.setProperty('--surface-card', 'rgba(17, 23, 42, 0.92)');
    root.style.setProperty('--surface-hover', 'rgba(23, 29, 52, 0.96)');
    root.style.setProperty('--surface-input', 'rgba(8, 11, 22, 0.88)');
    root.style.setProperty('--text-primary', '#F8FAFC');
    root.style.setProperty('--text-secondary', '#A1A1AA');
    root.style.setProperty('--text-muted', '#717B91');
    root.style.setProperty('--border', 'rgba(139, 92, 246, 0.20)');
    document.body.style.backgroundColor = '#080B16';
    document.body.style.color = '#F8FAFC';
  }

  if (app.accent) {
    root.style.setProperty('--purple-500', app.accent);
    root.style.setProperty('--purple-600', app.accent);
    root.style.setProperty('--border-purple', app.accent);
  }

  // Font Size
  const fsMap = { small: '14px', medium: '16px', large: '18px' };
  root.style.fontSize = fsMap[app.font_size] || '16px';

  // Layout Density
  document.body.classList.toggle('layout-compact', app.layout_density === 'compact');
};

async function applySavedAppearance() {
  try {
    const cached = localStorage.getItem('aira_appearance');
    if (cached) window.applyAppearancePreferences(JSON.parse(cached));
    const user = window.getCurrentUser ? window.getCurrentUser() : null;
    const uid = user && user.id ? `?user_id=${encodeURIComponent(user.id)}` : '';
    const res = await fetch(`/api/settings/preferences${uid}`);
    if (res.ok) {
      const prefs = await res.json();
      if (prefs.appearance) window.applyAppearancePreferences(prefs.appearance);
    }
  } catch (e) {}
}

// Global Command Palette & Search (Ctrl+K or Topbar Search Button)
function setupGlobalSearch() {
  const path = window.location.pathname.toLowerCase();
  if (path.endsWith('/index.html') || path === '/' || path.endsWith('/login.html')) return;

  const topbarRight = document.querySelector('.topbar-right');
  if (topbarRight && !document.getElementById('global-search-trigger')) {
    const searchBtn = document.createElement('button');
    searchBtn.id = 'global-search-trigger';
    searchBtn.type = 'button';
    searchBtn.className = 'btn-icon-btn';
    searchBtn.title = 'Command Palette & Global Search (Ctrl+K)';
    searchBtn.setAttribute('aria-label', 'Global Search');
    searchBtn.innerHTML = '<i class="fa-solid fa-magnifying-glass"></i>';
    topbarRight.prepend(searchBtn);
  }

  // Global Escape key closes any active modal overlay
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      const openModals = document.querySelectorAll('.modal-overlay.active');
      if (openModals.length) {
        openModals.forEach(m => m.classList.remove('active'));
        document.body.style.overflow = '';
      }
    }
  });

  let modal = document.getElementById('global-search-modal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'global-search-modal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="max-width: 640px;">
        <div class="modal-header">
          <h3><i class="fa-solid fa-magnifying-glass"></i> Command Palette &amp; Global Search</h3>
          <button type="button" class="modal-close" id="global-search-close" aria-label="Close">&times;</button>
        </div>
        <div class="modal-body" style="gap:12px;">
          <input type="text" id="global-search-input" class="form-input" placeholder="Search tasks, courses, lectures, notes, exams, subjects, goals..." autocomplete="off">
          <div class="mission-tabs" id="gs-cat-filters" style="gap:6px;">
            <button type="button" class="mission-tab active" data-gscat="all">All</button>
            <button type="button" class="mission-tab" data-gscat="task">Tasks</button>
            <button type="button" class="mission-tab" data-gscat="course">Courses</button>
            <button type="button" class="mission-tab" data-gscat="lecture">Lectures</button>
            <button type="button" class="mission-tab" data-gscat="note">Notes</button>
            <button type="button" class="mission-tab" data-gscat="exam">Exams</button>
            <button type="button" class="mission-tab" data-gscat="subject">Subjects</button>
            <button type="button" class="mission-tab" data-gscat="goal">Goals</button>
          </div>
          <div style="display:flex; flex-wrap:wrap; gap:6px; padding-bottom:6px; border-bottom:1px solid var(--border);">
            <span style="font-size:0.72rem; color:var(--text-muted); align-self:center; margin-right:4px;">Quick Create:</span>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="task">+ Task</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="reminder">+ Reminder</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="note">+ Note</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="course">+ Course</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="lecture">+ Lecture</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="study_session">+ Focus</button>
            <button type="button" class="btn btn-secondary btn-sm" data-qc-preset="goal">+ Goal</button>
          </div>
          <div id="global-search-results" style="display:flex; flex-direction:column; gap:7px; max-height:310px; overflow-y:auto;"></div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  const input = document.getElementById('global-search-input');
  const resultsEl = document.getElementById('global-search-results');
  let activeCat = 'all';
  let activeResultIdx = -1;

  const esc = (s) => String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const runSearch = async () => {
    const q = (input?.value || '').trim();
    if (!q && activeCat === 'all') {
      resultsEl.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem;">Type a keyword or select a category above, or use Quick Create actions. Use ↑/↓ and Enter to navigate.</div>';
      activeResultIdx = -1;
      return;
    }
    try {
      const res = await api.get(`/api/search?q=${encodeURIComponent(q)}&category=${encodeURIComponent(activeCat)}`);
      const items = res.results || [];
      if (!items.length) {
        resultsEl.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem; padding:12px 0;">No matching items found.</div>';
        activeResultIdx = -1;
        return;
      }
      activeResultIdx = 0;
      resultsEl.innerHTML = items.map((it, idx) => `
        <a href="${esc(it.href)}" class="gs-result-item" data-idx="${idx}" style="display:flex; justify-content:space-between; align-items:center; padding:10px 12px; border-radius:10px; background:${idx === 0 ? 'rgba(139,92,246,0.18)' : 'rgba(17,22,42,0.78)'}; border:1px solid ${idx === 0 ? 'var(--cyan-400)' : 'var(--border)'}; text-decoration:none; color:var(--text-primary);">
          <div style="min-width:0; flex:1;">
            <div style="font-weight:600; font-size:0.88rem;">${esc(it.title)}</div>
            <div style="font-size:0.75rem; color:var(--text-muted);">${esc(it.subtitle)}</div>
          </div>
          <span class="badge-subject">${esc(it.category)}</span>
        </a>
      `).join('');
    } catch (e) {
      resultsEl.innerHTML = '<div style="color:var(--danger); font-size:0.84rem;">Search failed. Please try again.</div>';
    }
  };

  const highlightIdx = () => {
    const els = resultsEl.querySelectorAll('.gs-result-item');
    els.forEach((el, i) => {
      const sel = i === activeResultIdx;
      el.style.background = sel ? 'rgba(139,92,246,0.18)' : 'rgba(17,22,42,0.78)';
      el.style.borderColor = sel ? 'var(--cyan-400)' : 'var(--border)';
      if (sel) el.scrollIntoView({ block: 'nearest' });
    });
  };

  const openSearch = async () => {
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
    if (input) {
      input.value = '';
      setTimeout(() => input.focus(), 60);
    }
    runSearch();
  };

  const closeSearch = () => {
    modal.classList.remove('active');
    document.body.style.overflow = '';
  };

  document.getElementById('global-search-trigger')?.addEventListener('click', openSearch);
  document.getElementById('global-search-close')?.addEventListener('click', closeSearch);
  modal.addEventListener('click', (e) => { if (e.target === modal) closeSearch(); });

  modal.querySelectorAll('[data-gscat]').forEach(btn => {
    btn.addEventListener('click', () => {
      modal.querySelectorAll('[data-gscat]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeCat = btn.getAttribute('data-gscat') || 'all';
      runSearch();
    });
  });

  modal.querySelectorAll('[data-qc-preset]').forEach(btn => {
    btn.addEventListener('click', () => {
      const t = btn.getAttribute('data-qc-preset');
      closeSearch();
      if (window.openQuickCaptureModal) window.openQuickCaptureModal(t);
    });
  });

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openSearch();
    }
  });

  input?.addEventListener('keydown', (e) => {
    const els = resultsEl.querySelectorAll('.gs-result-item');
    if (!els.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeResultIdx = (activeResultIdx + 1) % els.length;
      highlightIdx();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeResultIdx = (activeResultIdx - 1 + els.length) % els.length;
      highlightIdx();
    } else if (e.key === 'Enter' && activeResultIdx >= 0 && els[activeResultIdx]) {
      e.preventDefault();
      els[activeResultIdx].click();
    }
  });

  let debounceTimer = null;
  input?.addEventListener('input', () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(runSearch, 180);
  });
}

// Global Quick Capture Modal (Task, Reminder, Note, Course, Lecture, Study Session, Goal)
function setupQuickCapture() {
  const path = window.location.pathname.toLowerCase();
  if (path.endsWith('/index.html') || path === '/' || path.endsWith('/login.html')) return;

  if (!document.getElementById('quick-capture-modal')) {
    const modal = document.createElement('div');
    modal.id = 'quick-capture-modal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="max-width:560px;">
        <div class="modal-header">
          <h3><i class="fa-solid fa-bolt"></i> Quick Capture</h3>
          <button type="button" class="modal-close" id="qc-close-btn" aria-label="Close">&times;</button>
        </div>
        <form id="qc-form">
          <div class="modal-body" style="gap:12px;">
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Type</label>
                <select id="qc-type" class="form-select">
                  <option value="task">Task</option>
                  <option value="reminder">Reminder</option>
                  <option value="note">Note</option>
                  <option value="course">Course</option>
                  <option value="lecture">Lecture</option>
                  <option value="study_session">Study Session</option>
                  <option value="goal">Goal</option>
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Priority / Timeframe</label>
                <select id="qc-priority" class="form-select">
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                  <option value="Low">Low</option>
                </select>
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Title *</label>
              <input type="text" id="qc-title" class="form-input" placeholder="What do you want to capture?" required>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Date</label>
                <input type="date" id="qc-date" class="form-input">
              </div>
              <div class="form-group" id="qc-time-wrap">
                <label class="form-label">Time / Duration (min)</label>
                <div style="display:flex; gap:6px;">
                  <input type="time" id="qc-time" class="form-input">
                  <input type="number" id="qc-mins" class="form-input" value="30" min="5" max="480" style="width:84px;" title="Duration in minutes">
                </div>
              </div>
            </div>
            <div class="form-row" id="qc-extra-row" style="display:none;">
              <div class="form-group" id="qc-course-wrap" style="display:none;">
                <label class="form-label">Course</label>
                <select id="qc-course" class="form-select"></select>
              </div>
              <div class="form-group" id="qc-subject-wrap" style="display:none;">
                <label class="form-label">Subject</label>
                <select id="qc-subject" class="form-select"></select>
              </div>
              <div class="form-group" id="qc-url-wrap" style="display:none;">
                <label class="form-label">URL</label>
                <input type="url" id="qc-url" class="form-input" placeholder="https://...">
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Category / Details</label>
              <input type="text" id="qc-category" class="form-input" value="Personal" placeholder="Category (e.g. Study, Coding, Personal)">
              <textarea id="qc-desc" class="form-textarea" rows="2" placeholder="Optional notes or details..."></textarea>
            </div>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" id="qc-cancel-btn">Cancel</button>
            <button type="submit" class="btn btn-primary" id="qc-submit-btn"><i class="fa-solid fa-check"></i> Save to AIRA</button>
          </div>
        </form>
      </div>
    `;
    document.body.appendChild(modal);
  }

  const modal = document.getElementById('quick-capture-modal');
  const typeSel = document.getElementById('qc-type');
  const extraRow = document.getElementById('qc-extra-row');
  const courseWrap = document.getElementById('qc-course-wrap');
  const subjectWrap = document.getElementById('qc-subject-wrap');
  const urlWrap = document.getElementById('qc-url-wrap');

  const syncFields = async () => {
    const t = typeSel.value;
    courseWrap.style.display = t === 'lecture' ? 'flex' : 'none';
    subjectWrap.style.display = t === 'study_session' ? 'flex' : 'none';
    urlWrap.style.display = (t === 'course' || t === 'lecture') ? 'flex' : 'none';
    extraRow.style.display = (t === 'lecture' || t === 'study_session' || t === 'course') ? 'grid' : 'none';

    if (t === 'lecture') {
      const cSel = document.getElementById('qc-course');
      if (cSel && !cSel.options.length) {
        const list = await api.get('/api/courses').catch(() => []);
        cSel.innerHTML = (list || []).map(c => `<option value="${c.id}">${c.name}</option>`).join('') || '<option value="">No courses found</option>';
      }
    } else if (t === 'study_session') {
      const sSel = document.getElementById('qc-subject');
      if (sSel && !sSel.options.length) {
        const list = await api.get('/api/study/subjects').catch(() => []);
        sSel.innerHTML = '<option value="">General Focus</option>' + (list || []).map(s => `<option value="${s.id}">${s.name}</option>`).join('');
      }
    }
  };

  window.openQuickCaptureModal = (presetType = 'task') => {
    const dInput = document.getElementById('qc-date');
    if (dInput && !dInput.value) dInput.value = new Date().toISOString().split('T')[0];
    if (typeSel) typeSel.value = presetType;
    syncFields();
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
    setTimeout(() => document.getElementById('qc-title')?.focus(), 60);
  };

  typeSel?.addEventListener('change', syncFields);
  document.querySelectorAll('[data-open-quick-capture]').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      window.openQuickCaptureModal('task');
    });
  });

  const closeQC = () => {
    modal.classList.remove('active');
    document.body.style.overflow = '';
  };
  document.getElementById('qc-close-btn')?.addEventListener('click', closeQC);
  document.getElementById('qc-cancel-btn')?.addEventListener('click', closeQC);
  modal.addEventListener('click', (e) => { if (e.target === modal) closeQC(); });

  document.getElementById('qc-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('qc-submit-btn');
    const payload = {
      type: typeSel.value,
      title: document.getElementById('qc-title').value.trim(),
      description: document.getElementById('qc-desc').value.trim(),
      date: document.getElementById('qc-date').value || null,
      time: document.getElementById('qc-time').value || '',
      duration_minutes: parseInt(document.getElementById('qc-mins').value, 10) || 30,
      priority: document.getElementById('qc-priority').value,
      category: document.getElementById('qc-category').value.trim() || 'Personal',
      url: document.getElementById('qc-url').value.trim(),
      course_id: document.getElementById('qc-course').value || null,
      subject_id: document.getElementById('qc-subject').value || null,
    };
    if (!payload.title) return;
    if (btn) btn.disabled = true;
    try {
      await api.post('/api/capture', payload);
      showToast(`Saved ${payload.type.replace('_', ' ')} to AIRA`, 'success');
      document.getElementById('qc-title').value = '';
      document.getElementById('qc-desc').value = '';
      closeQC();
      window.dispatchEvent(new CustomEvent('aira:task-saved', { detail: payload }));
      if (typeof window.loadDashboard === 'function') window.loadDashboard();
    } catch (err) {
      showToast(err.message || 'Quick capture failed', 'error');
    } finally {
      if (btn) btn.disabled = false;
    }
  });
}

