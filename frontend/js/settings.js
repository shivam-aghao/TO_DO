/**
 * AIRA — Enterprise Settings Controller
 * Loads & persists per-user Profile, Appearance, Notifications, Productivity, Security & Data.
 */
(function () {
  let currentPrefs = {};
  let selectedTheme = 'dark';
  let selectedAccent = '#6C63FF';

  function getUserIdParam() {
    const u = window.getCurrentUser ? window.getCurrentUser() : null;
    return u && u.id ? `?user_id=${encodeURIComponent(u.id)}` : '';
  }

  document.addEventListener('DOMContentLoaded', () => {
    bindTabNavigation();
    bindFormsAndActions();
    loadAllSettings();
  });

  function bindTabNavigation() {
    const btns = document.querySelectorAll('.settings-tab-btn');
    const panels = document.querySelectorAll('.settings-panel');
    btns.forEach(btn => {
      btn.addEventListener('click', () => {
        btns.forEach(b => b.classList.remove('active'));
        panels.forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById(btn.getAttribute('data-sec'));
        if (target) target.classList.add('active');
      });
    });
  }

  async function loadAllSettings() {
    try {
      const res = await fetch(`/api/settings/preferences${getUserIdParam()}`);
      if (!res.ok) throw new Error('Failed to load preferences');
      currentPrefs = await res.json();
      await populateUI(currentPrefs);
      loadCategories();
    } catch (e) {
      if (window.showToast) window.showToast('Failed to load settings', 'error');
    }
  }

  async function populateUI(prefs) {
    const p = prefs.profile || {};
    setVal('prof-name', p.full_name || 'Shivam');
    setVal('prof-email', p.email || '');
    setVal('prof-bio', p.bio || '');
    setVal('prof-avatar-url', p.avatar_url || '');
    const badge = document.getElementById('prof-created-badge');
    if (badge) badge.textContent = `Member since ${p.created_at || '2026-10-01'}`;
    updateAvatarPreview(p.full_name, p.avatar_url);

    const a = prefs.appearance || {};
    selectedTheme = a.theme || 'dark';
    selectedAccent = a.accent || '#6C63FF';
    document.querySelectorAll('.theme-choice-btn').forEach(b => b.classList.toggle('active', b.getAttribute('data-theme-val') === selectedTheme));
    document.querySelectorAll('.accent-swatch').forEach(s => s.classList.toggle('active', s.getAttribute('data-color').toLowerCase() === selectedAccent.toLowerCase()));
    setVal('app-density', a.layout_density || 'comfortable');
    setVal('app-fontsize', a.font_size || 'medium');

    const n = prefs.notifications || {};
    setCheck('n-task', n.task_reminders);
    setCheck('n-deadline', n.deadline_alerts);
    setCheck('n-study', n.study_reminders);
    setCheck('n-habit', n.habit_reminders);
    setCheck('n-goal', n.goal_notifications);
    setCheck('n-email', n.email_notifications);
    setCheck('n-push', n.browser_push);

    try {
      const dn = await api.get('/api/daily/notification-settings');
      setCheck('n-morning-en', dn.morning_planning_enabled);
      setVal('n-morning-time', dn.morning_planning_time || '07:00');
      setCheck('n-evening-en', dn.evening_review_enabled);
      setVal('n-evening-time', dn.evening_review_time || '21:30');
      setVal('n-study-time', dn.study_reminder_time || '08:30');
      setVal('n-rev-time', dn.revision_reminder_time || '18:00');
      setVal('n-exam-days', dn.exam_reminder_days ?? 3);
      setVal('n-lead-mins', dn.upcoming_session_lead_minutes ?? 30);
      setCheck('n-exam-en', dn.exam_reminders);
      setCheck('n-course-en', dn.course_lecture_reminders);
      setCheck('n-rev-en', dn.revision_reminders);
      setVal('n-tz', dn.timezone || 'Asia/Kolkata');
    } catch (_) {}
    updateBrowserNotifStatus();

    const pr = prefs.productivity || {};
    setVal('prod-priority', pr.default_priority || 'Medium');
    setVal('prod-view', pr.default_view || 'all');
    setVal('prod-week-start', pr.week_start || 'Monday');
    setVal('prod-task-target', pr.daily_task_target || 5);
    setVal('prod-study-target', pr.daily_study_target_hours || 4);
    setVal('prod-pomo-focus', pr.pomodoro_focus_min || 25);
    setVal('prod-short-break', pr.short_break_min || 5);
    setVal('prod-long-break', pr.long_break_min || 15);
    setCheck('prod-autobreak', pr.auto_start_break);
  }

  function updateAvatarPreview(name, url) {
    const el = document.getElementById('prof-avatar-preview');
    if (!el) return;
    if (url && url.trim()) {
      el.innerHTML = `<img src="${url.trim()}" alt="Avatar" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">`;
    } else {
      el.textContent = (name || 'S').trim().charAt(0).toUpperCase();
    }
  }

  function bindFormsAndActions() {
    document.getElementById('settings-profile-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const full_name = document.getElementById('prof-name').value.trim();
      const email = document.getElementById('prof-email').value.trim();
      const bio = document.getElementById('prof-bio').value.trim();
      const avatar_url = document.getElementById('prof-avatar-url').value.trim();
      if (!full_name || !email.includes('@')) {
        return showMsg('Please enter a valid name and email.', 'error');
      }
      await savePreferences({ profile: { full_name, email, bio, avatar_url } }, 'Profile updated!');
      localStorage.setItem('aira_user_name', full_name);
      updateAvatarPreview(full_name, avatar_url);
      const sideName = document.getElementById('sidebar-user-name');
      if (sideName) sideName.textContent = full_name;
    });

    document.querySelectorAll('.theme-choice-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        selectedTheme = btn.getAttribute('data-theme-val');
        document.querySelectorAll('.theme-choice-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        applyCurrentAppearance();
      });
    });

    document.querySelectorAll('.accent-swatch').forEach(sw => {
      sw.addEventListener('click', () => {
        selectedAccent = sw.getAttribute('data-color');
        document.querySelectorAll('.accent-swatch').forEach(s => s.classList.remove('active'));
        sw.classList.add('active');
        applyCurrentAppearance();
      });
    });

    document.getElementById('app-density')?.addEventListener('change', applyCurrentAppearance);
    document.getElementById('app-fontsize')?.addEventListener('change', applyCurrentAppearance);

    document.getElementById('save-appearance-btn')?.addEventListener('click', async () => {
      const appearance = getAppearancePayload();
      if (window.applyAppearancePreferences) window.applyAppearancePreferences(appearance);
      await savePreferences({ appearance }, 'Appearance preferences saved!');
    });

    document.getElementById('n-push')?.addEventListener('change', async (e) => {
      if (e.target.checked && 'Notification' in window) {
        const perm = await Notification.requestPermission();
        if (perm !== 'granted') {
          e.target.checked = false;
          showMsg('Browser notification permission was denied.', 'error');
        }
      }
    });

    document.getElementById('save-notifs-btn')?.addEventListener('click', async () => {
      await savePreferences({
        notifications: {
          task_reminders: isChecked('n-task'),
          deadline_alerts: isChecked('n-deadline'),
          study_reminders: isChecked('n-study'),
          habit_reminders: isChecked('n-habit'),
          goal_notifications: isChecked('n-goal'),
          email_notifications: isChecked('n-email'),
          browser_push: isChecked('n-push')
        }
      }, 'Notification settings saved!');
      try {
        await api.put('/api/daily/notification-settings', {
          morning_planning_enabled: isChecked('n-morning-en'),
          morning_planning_time: document.getElementById('n-morning-time')?.value || '07:00',
          evening_review_enabled: isChecked('n-evening-en'),
          evening_review_time: document.getElementById('n-evening-time')?.value || '21:30',
          study_reminder_time: document.getElementById('n-study-time')?.value || '08:30',
          revision_reminder_time: document.getElementById('n-rev-time')?.value || '18:00',
          exam_reminder_days: parseInt(document.getElementById('n-exam-days')?.value || '3', 10),
          upcoming_session_lead_minutes: parseInt(document.getElementById('n-lead-mins')?.value || '30', 10),
          task_deadline_reminders: isChecked('n-deadline'),
          exam_reminders: isChecked('n-exam-en'),
          course_lecture_reminders: isChecked('n-course-en'),
          revision_reminders: isChecked('n-rev-en'),
          browser_push_enabled: isChecked('n-push'),
          timezone: document.getElementById('n-tz')?.value || 'Asia/Kolkata',
        });
      } catch (_) {}
    });

    document.getElementById('req-browser-notif-btn')?.addEventListener('click', async () => {
      if (typeof Notification === 'undefined') {
        updateBrowserNotifStatus('This browser/device does not support Web Notifications.');
        return;
      }
      const perm = await Notification.requestPermission();
      if (perm === 'granted') {
        const pushEl = document.getElementById('n-push');
        if (pushEl) pushEl.checked = true;
        await api.put('/api/daily/notification-settings', { browser_push_enabled: true }).catch(() => {});
      }
      updateBrowserNotifStatus(perm === 'granted'
        ? 'Granted! In-session Web & PWA notifications enabled. Background delivery when closed requires an active SW/push server.'
        : `Permission: ${perm}. In-app notifications remain active.`);
    });

    document.getElementById('test-browser-notif-btn')?.addEventListener('click', async () => {
      if (typeof Notification === 'undefined') {
        showMsg('Web Notifications are not supported in this browser.', 'error');
        return;
      }
      if (Notification.permission !== 'granted') {
        const perm = await Notification.requestPermission();
        updateBrowserNotifStatus(`Permission: ${perm}`);
        if (perm !== 'granted') {
          showMsg(`Permission not granted (${perm}). Cannot deliver browser notification.`, 'error');
          return;
        }
      }
      try {
        if (navigator.serviceWorker && navigator.serviceWorker.controller) {
          const reg = await navigator.serviceWorker.ready;
          await reg.showNotification('AIRA Semester V Reminder', {
            body: 'Notifications are configured and working in Asia/Kolkata time.',
            icon: '/icons/icon-192.png',
            data: { url: new URL('tasks.html', window.location.href).href }
          });
        } else {
          new Notification('AIRA Semester V Reminder', {
            body: 'Notifications are configured and working in Asia/Kolkata time.',
            icon: '/icons/icon-192.png'
          });
        }
        showMsg('Test notification dispatched!', 'success');
      } catch (err) {
        showMsg('Notification dispatch blocked by browser/OS settings.', 'error');
      }
    });

    function updateBrowserNotifStatus(customMsg = '') {
      const el = document.getElementById('browser-notif-status');
      if (!el) return;
      if (customMsg) { el.textContent = customMsg; return; }
      if (typeof Notification === 'undefined') {
        el.textContent = 'Web Notifications unsupported in this browser (in-app alerts active).';
      } else {
        el.textContent = `Browser status: ${Notification.permission}`;
      }
    }

    document.getElementById('settings-prod-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await savePreferences({
        productivity: {
          default_priority: document.getElementById('prod-priority').value,
          default_view: document.getElementById('prod-view').value,
          week_start: document.getElementById('prod-week-start').value,
          daily_task_target: parseInt(document.getElementById('prod-task-target').value || '5', 10),
          daily_study_target_hours: parseInt(document.getElementById('prod-study-target').value || '4', 10),
          pomodoro_focus_min: parseInt(document.getElementById('prod-pomo-focus').value || '25', 10),
          short_break_min: parseInt(document.getElementById('prod-short-break').value || '5', 10),
          long_break_min: parseInt(document.getElementById('prod-long-break').value || '15', 10),
          auto_start_break: isChecked('prod-autobreak')
        }
      }, 'Productivity defaults saved!');
    });

    document.getElementById('change-password-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const p1 = document.getElementById('sec-new-pwd').value;
      const p2 = document.getElementById('sec-confirm-pwd').value;
      if (p1.length < 6) return showMsg('Password must be at least 6 characters.', 'error');
      if (p1 !== p2) return showMsg('Passwords do not match.', 'error');
      const res = await fetch('/api/settings/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_password: p1 })
      });
      const data = await res.json();
      if (!res.ok) return showMsg(data.detail || 'Password update failed.', 'error');
      e.target.reset();
      showMsg(data.message || 'Password updated!', 'success');
    });

    document.getElementById('btn-signout-all')?.addEventListener('click', async () => {
      await fetch('/api/settings/sign-out-all', { method: 'POST' });
      localStorage.removeItem('aira_user');
      localStorage.removeItem('aira_token');
      showMsg('Signed out from all devices. Redirecting...', 'info');
      setTimeout(() => { window.location.href = 'index.html'; }, 900);
    });

    document.getElementById('btn-delete-account')?.addEventListener('click', async () => {
      const typed = prompt('WARNING: This permanently deletes all your tasks, notes, habits, and preferences.\nType DELETE to confirm:');
      if (typed !== 'DELETE') {
        if (typed !== null) showMsg('Account deletion cancelled (must type DELETE).', 'info');
        return;
      }
      const res = await fetch('/api/settings/delete-account', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ confirmation: 'DELETE' })
      });
      if (res.ok) {
        localStorage.clear();
        window.location.href = 'index.html';
      }
    });

    document.getElementById('btn-clear-completed')?.addEventListener('click', async () => {
      if (!confirm('Clear all completed tasks?')) return;
      const res = await fetch('/api/settings/clear-completed', { method: 'DELETE' });
      const data = await res.json();
      showMsg(data.message || 'Completed tasks cleared!', 'success');
    });

    document.getElementById('btn-reset-prefs')?.addEventListener('click', async () => {
      if (!confirm('Reset all appearance, notification, and productivity preferences to default?')) return;
      const res = await fetch(`/api/settings/reset-preferences${getUserIdParam()}`, { method: 'POST' });
      const data = await res.json();
      if (data.preferences) {
        populateUI(data.preferences);
        if (window.applyAppearancePreferences) window.applyAppearancePreferences(data.preferences.appearance);
      }
      showMsg('Preferences reset to defaults.', 'info');
    });

    document.getElementById('add-category-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await fetch('/api/settings/categories', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: document.getElementById('new-cat-name').value.trim(),
          icon: document.getElementById('new-cat-icon').value.trim() || 'tag',
          color: document.getElementById('new-cat-color').value
        })
      });
      e.target.reset();
      loadCategories();
      showMsg('Category added!', 'success');
    });
  }

  function getAppearancePayload() {
    return {
      theme: selectedTheme,
      accent: selectedAccent,
      layout_density: document.getElementById('app-density')?.value || 'comfortable',
      font_size: document.getElementById('app-fontsize')?.value || 'medium'
    };
  }

  function applyCurrentAppearance() {
    if (window.applyAppearancePreferences) window.applyAppearancePreferences(getAppearancePayload());
  }

  async function savePreferences(partial, successMsg) {
    const res = await fetch(`/api/settings/preferences${getUserIdParam()}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(partial)
    });
    const data = await res.json();
    if (!res.ok) {
      showMsg(data.detail || 'Could not save settings.', 'error');
      return;
    }
    currentPrefs = data.preferences;
    showMsg(successMsg, 'success');
  }

  async function loadCategories() {
    const res = await fetch('/api/settings/categories');
    const cats = await res.json();
    const wrap = document.getElementById('categories-list');
    if (!wrap) return;
    wrap.innerHTML = cats.map(c => `
      <span style="display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;background:rgba(139, 92, 246, 0.14);border:1px solid var(--border);font-size:0.8rem;">
        <span style="width:10px;height:10px;border-radius:50%;background:${c.color || '#6C63FF'};"></span>
        ${c.name}
        ${!c.is_default ? `<button type="button" onclick="window.removeCat('${c.id}')" style="background:none;border:none;color:var(--text-muted);cursor:pointer;">&times;</button>` : ''}
      </span>
    `).join('');
  }

  window.removeCat = async (id) => {
    await fetch(`/api/settings/categories/${id}`, { method: 'DELETE' });
    loadCategories();
  };

  function setVal(id, v) { const el = document.getElementById(id); if (el) el.value = v; }
  function setCheck(id, v) { const el = document.getElementById(id); if (el) el.checked = !!v; }
  function isChecked(id) { return !!document.getElementById(id)?.checked; }
  function showMsg(msg, type) { if (window.showToast) window.showToast(msg, type); else alert(msg); }
})();
