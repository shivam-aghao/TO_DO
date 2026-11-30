// AIRA Common Logic
document.addEventListener('DOMContentLoaded', () => {
  applySavedAppearance();
  setupGreeting();
  ensureGlobalTaskModals();
  setupSidebar();
  setupMobilePillNav();
  setupNotifications();
  setupGlobalModals();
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
    });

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
    brandChip.innerHTML = `<span class="mobile-brand-icon"><i class="fa-solid fa-bolt"></i></span><span>AIRA</span>`;
    if (menuBtn) {
      menuBtn.after(brandChip);
    } else {
      topbarLeft.prepend(brandChip);
    }
  }

  const topbarRight = document.querySelector('.topbar-right');
  const aiOmnibox = document.querySelector('.topbar-ai-omnibox') || document.querySelector('.ai-quick-bar');
  if (topbarRight && aiOmnibox && !document.getElementById('mobile-ai-expand-btn')) {
    const aiToggleBtn = document.createElement('button');
    aiToggleBtn.id = 'mobile-ai-expand-btn';
    aiToggleBtn.type = 'button';
    aiToggleBtn.className = 'btn-icon-btn mobile-ai-toggle-btn';
    aiToggleBtn.title = 'Quick AI Search';
    aiToggleBtn.setAttribute('aria-label', 'Toggle AI Search');
    aiToggleBtn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i>`;
    topbarRight.prepend(aiToggleBtn);

    aiToggleBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const expanded = aiOmnibox.classList.toggle('mobile-expanded');
      if (expanded) {
        const inp = aiOmnibox.querySelector('input');
        if (inp) setTimeout(() => inp.focus(), 60);
      }
    });

    document.addEventListener('click', (e) => {
      if (window.innerWidth <= 768 && aiOmnibox.classList.contains('mobile-expanded') && !aiOmnibox.contains(e.target) && !aiToggleBtn.contains(e.target)) {
        aiOmnibox.classList.remove('mobile-expanded');
      }
    });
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

function openTaskModal(prefilledDate = null, taskData = null) {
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
    document.getElementById('task-category').value = taskData.category || 'Personal';
    document.getElementById('task-notes').value = taskData.notes || '';
    const focusCheck = document.getElementById('task-is-focus');
    if (focusCheck) focusCheck.checked = Boolean(taskData.is_focus);
  } else {
    if (titleEl) titleEl.textContent = 'Add New Task';
    if (idInput) idInput.value = '';
    const form = document.getElementById('task-form');
    if (form) form.reset();
    const todayStr = prefilledDate || new Date().toISOString().split('T')[0];
    if (taskDateInput) taskDateInput.value = todayStr;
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
  const payload = {
    title: document.getElementById('task-title').value.trim(),
    description: document.getElementById('task-desc').value.trim(),
    task_date: document.getElementById('task-date').value,
    start_time: document.getElementById('task-start-time').value || null,
    end_time: document.getElementById('task-end-time').value || null,
    priority: document.getElementById('task-priority').value,
    category: document.getElementById('task-category').value,
    notes: document.getElementById('task-notes').value.trim(),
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

    // Trigger page refresh if page handlers exist
    if (window.loadDashboard) window.loadDashboard();
    if (window.loadTasks) window.loadTasks();
    if (window.loadCalendar) window.loadCalendar();
  } catch (err) {
    showToast('Failed to save task. Please try again.', 'error');
  }
}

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
    const categories = await api.get('/api/settings/categories');
    const select = document.getElementById('task-category');
    if (select && categories.length > 0) {
      select.innerHTML = categories.map(c => `<option value="${c.name}">${c.name}</option>`).join('');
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
    <a href="tasks.html" class="mobile-pill-item ${isActive('tasks.html')}" data-idx="1" data-label="Tasks" title="Tasks">
      <i class="fa-solid fa-list-check"></i>
      <span class="pill-tooltip">Tasks</span>
    </a>
    <button type="button" id="mobile-pill-add-btn" class="mobile-pill-item mobile-pill-center" data-idx="2" data-label="Create Mission" title="Create Mission">
      <i class="fa-solid fa-circle-plus"></i>
      <span class="pill-tooltip">Create Mission</span>
    </button>
    <a href="exams.html" class="mobile-pill-item ${isActive('exams.html')}" data-idx="3" data-label="Sem Exams" title="Sem Exams">
      <i class="fa-solid fa-graduation-cap"></i>
      <span class="pill-tooltip">Sem Exams</span>
    </a>
    <a href="settings.html" class="mobile-pill-item ${isActive('settings.html')}" data-idx="4" data-label="Settings" title="Settings">
      <i class="fa-solid fa-gear"></i>
      <span class="pill-tooltip">Settings</span>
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
    const readIds = JSON.parse(localStorage.getItem('aira_read_notifs') || '[]');
    const unread = notifications.filter(n => !readIds.includes(n.id));
    const dot = bellBtn.querySelector('span');
    if (dot) dot.style.display = unread.length > 0 ? 'block' : 'none';

    popover.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; padding-bottom:8px; border-bottom:1px solid var(--border);">
        <strong style="font-size:0.9rem; color:var(--text-primary);">Notifications (${unread.length})</strong>
        <button type="button" id="aira-mark-read-btn" style="background:none; border:none; color:var(--cyan-400); font-size:0.78rem; font-weight:600; cursor:pointer;">Mark all read</button>
      </div>
      ${notifications.length === 0 ? '<div style="text-align:center; padding:20px; color:var(--text-muted); font-size:0.85rem;">All caught up! No upcoming alerts.</div>' : notifications.map(n => `
        <a href="${n.link}" style="display:block; padding:10px 12px; border-radius:10px; text-decoration:none; margin-bottom:6px; background:${readIds.includes(n.id) ? 'transparent' : 'rgba(108,99,255,0.12)'}; border:1px solid var(--border);">
          <div style="font-size:0.84rem; font-weight:600; color:var(--text-primary);">${n.title}</div>
          <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">${n.subtitle}</div>
        </a>
      `).join('')}
    `;

    document.getElementById('aira-mark-read-btn')?.addEventListener('click', (e) => {
      e.stopPropagation();
      localStorage.setItem('aira_read_notifs', JSON.stringify(notifications.map(n => n.id)));
      renderPopover();
    });
  };

  try {
    const res = await fetch('/api/notifications');
    if (res.ok) notifications = await res.json();
  } catch (e) {}
  renderPopover();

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
    root.style.setProperty('--bg-primary', '#090D18');
    root.style.setProperty('--bg-secondary', '#141B2D');
    root.style.setProperty('--bg-tertiary', '#171F33');
    root.style.setProperty('--surface', 'rgba(20, 27, 45, 0.78)');
    root.style.setProperty('--surface-card', 'rgba(23, 31, 51, 0.85)');
    root.style.setProperty('--surface-hover', 'rgba(34, 45, 74, 0.9)');
    root.style.setProperty('--surface-input', 'rgba(9, 13, 24, 0.85)');
    root.style.setProperty('--text-primary', '#F5F7FF');
    root.style.setProperty('--text-secondary', '#D4DCF0');
    root.style.setProperty('--text-muted', '#A0A8BD');
    root.style.setProperty('--border', 'rgba(255, 255, 255, 0.08)');
    document.body.style.backgroundColor = '#090D18';
    document.body.style.color = '#F5F7FF';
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

