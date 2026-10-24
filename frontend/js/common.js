// AIRA Common Logic
document.addEventListener('DOMContentLoaded', () => {
  setupGreeting();
  setupSidebar();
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

// Mobile Sidebar Drawer
function setupSidebar() {
  const menuBtn = document.getElementById('menu-toggle-btn');
  const sidebar = document.getElementById('app-sidebar');
  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      sidebar.classList.toggle('open');
    });

    document.addEventListener('click', (e) => {
      if (window.innerWidth <= 768 && !sidebar.contains(e.target) && !menuBtn.contains(e.target)) {
        sidebar.classList.remove('open');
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

  if (modal) modal.classList.add('active');
  const titleField = document.getElementById('task-title');
  if (titleField) setTimeout(() => titleField.focus(), 100);
}

function closeTaskModal() {
  const modal = document.getElementById('task-modal');
  if (modal) modal.classList.remove('active');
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
function openCsvModal() {
  const modal = document.getElementById('csv-modal');
  if (modal) modal.classList.add('active');
}

function closeCsvModal() {
  const modal = document.getElementById('csv-modal');
  if (modal) modal.classList.remove('active');
}

let selectedCsvFile = null;

function handleCsvFileSelected(file) {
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
    showToast(`Successfully imported ${res.imported_count} tasks! 🎉`, 'success');
    closeCsvModal();

    if (window.loadDashboard) window.loadDashboard();
    if (window.loadTasks) window.loadTasks();
    if (window.loadCalendar) window.loadCalendar();
  } catch (err) {
    showToast('Failed to import CSV. Check format and try again.', 'error');
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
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

