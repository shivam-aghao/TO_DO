// Settings & Database Manager Logic
document.addEventListener('DOMContentLoaded', () => {
  loadProfile();
  loadCategoriesManager();
  checkDatabaseStatus();
  setupSettingsForms();
});

async function loadProfile() {
  try {
    const prof = await api.get('/api/settings/profile');
    document.getElementById('setting-name').value = prof.name || 'Shivam';
    document.getElementById('setting-email').value = prof.email || '';
    document.getElementById('setting-target').value = prof.daily_target || 5;
    document.getElementById('setting-min-streak').value = prof.streak_min_tasks || 1;
  } catch (err) {
    console.error('Failed to load profile:', err);
  }
}

function setupSettingsForms() {
  const profForm = document.getElementById('profile-form');
  if (profForm) {
    profForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = {
        name: document.getElementById('setting-name').value.trim(),
        email: document.getElementById('setting-email').value.trim(),
        daily_target: parseInt(document.getElementById('setting-target').value, 10),
        streak_min_tasks: parseInt(document.getElementById('setting-min-streak').value, 10)
      };

      try {
        await api.put('/api/settings/profile', payload);
        localStorage.setItem('aira_user_name', payload.name);
        localStorage.setItem('taskflow_user_name', payload.name);
        showToast('Settings saved successfully!', 'success');
        setupGreeting();
      } catch (err) {
        showToast('Failed to save settings', 'error');
      }
    });
  }

  const catForm = document.getElementById('add-category-form');
  if (catForm) {
    catForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const nameInput = document.getElementById('new-cat-name');
      const iconInput = document.getElementById('new-cat-icon');
      const colorInput = document.getElementById('new-cat-color');

      try {
        await api.post('/api/settings/categories', {
          name: nameInput.value.trim(),
          icon: iconInput.value.trim() || 'tag',
          color: colorInput.value
        });
        showToast('Category created!', 'success');
        nameInput.value = '';
        loadCategoriesManager();
        populateCategorySelects();
      } catch (err) {
        showToast('Failed to create category', 'error');
      }
    });
  }

  const clearDataBtn = document.getElementById('clear-data-btn');
  if (clearDataBtn) {
    clearDataBtn.addEventListener('click', async () => {
      if (confirm('Are you sure you want to delete all tasks? This action cannot be undone.')) {
        try {
          await api.post('/api/settings/clear-data');
          showToast('All tasks cleared successfully', 'info');
          checkDatabaseStatus();
        } catch (err) {
          showToast('Failed to clear data', 'error');
        }
      }
    });
  }
}

async function loadCategoriesManager() {
  const container = document.getElementById('categories-list-manage');
  if (!container) return;

  try {
    const categories = await api.get('/api/settings/categories');
    container.innerHTML = categories.map(c => `
      <div style="display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-sm);">
        <div style="display: flex; align-items: center; gap: 10px;">
          <span style="width: 12px; height: 12px; border-radius: 50%; background: ${c.color};"></span>
          <i class="fa-solid fa-${c.icon}" style="color: ${c.color}; width: 16px;"></i>
          <span style="font-weight: 600; font-size: 0.9rem;">${escapeHtml(c.name)}</span>
          ${c.is_default ? '<span style="font-size: 0.7rem; color: var(--text-muted); background: var(--bg-secondary); padding: 2px 6px; border-radius: 4px;">Default</span>' : ''}
        </div>
        ${!c.is_default ? `
          <button class="action-btn delete-btn" title="Delete Category" onclick="deleteCategory('${c.id}')">
            <i class="fa-solid fa-trash-can"></i>
          </button>
        ` : ''}
      </div>
    `).join('');
  } catch (err) {
    console.error('Failed to load categories:', err);
  }
}

async function deleteCategory(catId) {
  if (confirm('Delete this custom category?')) {
    try {
      await api.delete(`/api/settings/categories/${catId}`);
      showToast('Category deleted', 'info');
      loadCategoriesManager();
      populateCategorySelects();
    } catch (err) {
      showToast('Failed to delete category', 'error');
    }
  }
}

async function checkDatabaseStatus() {
  const supaStatusEl = document.getElementById('supabase-status-badge');
  const supaDetailsEl = document.getElementById('supabase-status-details');
  const localTasksCountEl = document.getElementById('local-tasks-count');

  try {
    const res = await api.get('/api/settings/database-status');
    
    if (localTasksCountEl) {
      localTasksCountEl.textContent = `${res.local_storage.total_tasks_stored} tasks`;
    }

    if (supaStatusEl) {
      const s = res.supabase.status;
      if (s === 'fully_operational') {
        supaStatusEl.className = 'badge';
        supaStatusEl.style.background = 'rgba(6, 182, 212, 0.15)';
        supaStatusEl.style.color = 'var(--cyan-400)';
        supaStatusEl.innerHTML = '<i class="fa-solid fa-circle-check"></i> Connected & Operational';
      } else if (s === 'rls_restricted') {
        supaStatusEl.className = 'badge';
        supaStatusEl.style.background = 'rgba(245, 158, 11, 0.15)';
        supaStatusEl.style.color = '#f59e0b';
        supaStatusEl.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> RLS Restricted (Writes Blocked)';
      } else if (s === 'connected') {
        supaStatusEl.className = 'badge';
        supaStatusEl.style.background = 'rgba(168, 85, 247, 0.15)';
        supaStatusEl.style.color = 'var(--purple-300)';
        supaStatusEl.innerHTML = '<i class="fa-solid fa-circle-check"></i> Connected';
      } else {
        supaStatusEl.className = 'badge';
        supaStatusEl.style.background = 'rgba(239, 68, 68, 0.15)';
        supaStatusEl.style.color = '#ef4444';
        supaStatusEl.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Connection Error';
      }
    }

    if (supaDetailsEl) {
      const s = res.supabase.status;
      if (s === 'fully_operational') {
        supaDetailsEl.innerHTML = '<strong style="color: var(--cyan-400);">Fully Connected</strong> — Read and write permissions verified on Supabase PostgreSQL.';
      } else if (s === 'rls_restricted') {
        supaDetailsEl.innerHTML = '<strong style="color: #f59e0b;">Connected (RLS Enabled)</strong> — Supabase is reachable, but Row-Level Security is blocking inserts. Disable RLS in SQL Editor or provide the service_role key below.';
      } else if (s === 'connected') {
        supaDetailsEl.textContent = 'Connected to Supabase PostgreSQL.';
      } else {
        supaDetailsEl.textContent = res.supabase.message || 'Supabase PostgreSQL';
      }
    }
  } catch (err) {
    console.error('Failed to fetch DB status:', err);
  }
}

async function syncToSupabaseNow() {
  const btn = document.getElementById('btn-sync-supabase');
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Syncing...';
  }

  try {
    const res = await api.post('/api/settings/supabase/sync', {});
    if (res.total_synced > 0) {
      showToast(`Successfully synced ${res.total_synced} items to Supabase! 🚀`, 'success');
    } else if (res.total_failed > 0) {
      showToast(`Sync encountered errors: ${res.details.tasks.errors[0] || 'Check RLS or service key'}`, 'error');
    } else {
      showToast('All data already in sync with Supabase.', 'info');
    }
    loadDatabaseStatus();
  } catch (err) {
    showToast('Failed to sync to Supabase. Check RLS or keys.', 'error');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-up"></i> Sync Now to Supabase';
    }
  }
}

async function saveServiceRoleKey() {
  const input = document.getElementById('input-service-key');
  const keyVal = input ? input.value.trim() : '';
  if (!keyVal) {
    showToast('Please enter your service_role key first', 'error');
    return;
  }

  try {
    const res = await api.post('/api/settings/supabase/save-service-key', { service_role_key: keyVal });
    showToast('Service role key saved! Reconnected to Supabase 🎉', 'success');
    if (input) input.value = '';
    loadDatabaseStatus();
  } catch (err) {
    showToast('Failed to save service key. Check format.', 'error');
  }
}

async function copySupabaseSql() {
  try {
    const res = await api.get('/api/settings/supabase/schema-sql');
    if (res.sql) {
      navigator.clipboard.writeText(res.sql);
      showToast('Full Supabase Schema SQL copied to clipboard! Paste in SQL Editor.', 'success');
    } else {
      const fallback = `ALTER TABLE public.tasks DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.categories DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.daily_productivity DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.subjects DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.study_sessions DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.study_goals DISABLE ROW LEVEL SECURITY;`;
      navigator.clipboard.writeText(fallback);
      showToast('Supabase SQL copied to clipboard!', 'success');
    }
  } catch (e) {
    const fallback = `ALTER TABLE public.tasks DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.categories DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.daily_productivity DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.subjects DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.study_sessions DISABLE ROW LEVEL SECURITY;\nALTER TABLE public.study_goals DISABLE ROW LEVEL SECURITY;`;
    navigator.clipboard.writeText(fallback);
    showToast('Supabase SQL copied to clipboard!', 'success');
  }
}

function escapeHtml(text) {
  if (!text) return '';
  return text.replace(/[&<>"']/g, function(m) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[m];
  });
}

