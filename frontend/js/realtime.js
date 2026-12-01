/**
 * AIRA — Centralized Multi-Device Supabase Realtime Sync Manager (Phase 1)
 * Subscribes to authenticated user's tasks, exam_subjects, and study_sessions.
 */
(function () {
  let sbClient = null;
  let activeChannel = null;
  let activeUserId = null;
  let reconnectTimer = null;
  let reconnectAttempt = 0;
  let debounceTimer = null;
  let isCleanedUp = false;
  let currentStatus = 'connecting';
  const seenEvents = [];

  function setStatus(state, label) {
    currentStatus = state;
    const el = document.getElementById('aira-sync-status');
    if (!el) return;
    const colors = {
      live: '#22C55E',
      connecting: '#F59E0B',
      offline: '#EF4444'
    };
    const dotColor = colors[state] || '#717B91';
    el.innerHTML = `<span style="width:7px;height:7px;border-radius:50%;background:${dotColor};display:inline-block;"></span><span>${label}</span>`;
    el.title = `Realtime Sync: ${label}`;
  }

  function ensureStatusPill() {
    const topbarRight = document.querySelector('.topbar-right');
    if (!topbarRight || document.getElementById('aira-sync-status')) return;
    const pill = document.createElement('div');
    pill.id = 'aira-sync-status';
    pill.style.cssText = 'display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:rgba(255,255,255,0.04);border:1px solid var(--border);font-size:0.72rem;font-weight:600;color:var(--text-secondary);white-space:nowrap;';
    topbarRight.prepend(pill);
    setStatus('connecting', 'Connecting');
  }

  function loadSupabaseSdk() {
    if (window.supabase && typeof window.supabase.createClient === 'function') {
      return Promise.resolve();
    }
    return new Promise((resolve, reject) => {
      const existing = document.querySelector('script[data-aira-sb-sdk]');
      if (existing) {
        existing.addEventListener('load', resolve);
        existing.addEventListener('error', reject);
        return;
      }
      const s = document.createElement('script');
      s.src = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/umd/supabase.min.js';
      s.async = true;
      s.setAttribute('data-aira-sb-sdk', '1');
      s.onload = resolve;
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  function isDuplicateEvent(payload) {
    const rec = payload.new || payload.old || {};
    const sig = `${payload.table}:${payload.eventType}:${rec.id || ''}:${payload.commit_timestamp || ''}`;
    if (seenEvents.includes(sig)) return true;
    seenEvents.push(sig);
    if (seenEvents.length > 100) seenEvents.shift();
    return false;
  }

  function triggerPageRefresh(detail = {}) {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      if (typeof window.loadDashboard === 'function') window.loadDashboard();
      if (typeof window.loadTasks === 'function') window.loadTasks();
      if (typeof window.loadCalendar === 'function') window.loadCalendar();
      if (typeof window.loadStudyDashboard === 'function') window.loadStudyDashboard();
      if (typeof window.loadStreaksPage === 'function') window.loadStreaksPage();
      if (typeof window.loadAnalytics === 'function') window.loadAnalytics();
      if (typeof window.loadHistory === 'function') window.loadHistory();
      window.dispatchEvent(new CustomEvent('aira:realtime', { detail }));
    }, 250);
  }

  function cleanup() {
    isCleanedUp = true;
    clearTimeout(reconnectTimer);
    clearTimeout(debounceTimer);
    if (sbClient && activeChannel) {
      try { sbClient.removeChannel(activeChannel); } catch (_) {}
    }
    if (sbClient) {
      try { sbClient.removeAllChannels(); } catch (_) {}
    }
    activeChannel = null;
    activeUserId = null;
  }

  function scheduleReconnect() {
    if (isCleanedUp) return;
    clearTimeout(reconnectTimer);
    if (!navigator.onLine) {
      setStatus('offline', 'Offline');
      return;
    }
    const delay = Math.min(30000, 2000 * Math.pow(2, reconnectAttempt));
    reconnectAttempt += 1;
    setStatus('connecting', 'Reconnecting...');
    reconnectTimer = setTimeout(() => {
      initRealtime(true);
    }, delay);
  }

  async function initRealtime(isReconnect = false) {
    const path = window.location.pathname.toLowerCase();
    if (path.endsWith('/index.html') || path === '/' || path.endsWith('/login.html')) return;

    const token = (() => { try { return localStorage.getItem('aira_token'); } catch (_) { return null; } })();
    if (!token) return;

    isCleanedUp = false;
    ensureStatusPill();

    if (!navigator.onLine) {
      setStatus('offline', 'Offline');
      return;
    }

    try {
      const res = await fetch('/api/auth/realtime-config');
      if (!res.ok) {
        setStatus('offline', 'Sync Paused');
        return;
      }
      const cfg = await res.json();
      if (!cfg.enabled || !cfg.url || !cfg.anon_key || !cfg.user_id) {
        setStatus('offline', 'Sync Unconfigured');
        return;
      }

      await loadSupabaseSdk();
      if (isCleanedUp) return;

      // Clean old channel if account switched or reconnecting
      if (sbClient && activeChannel) {
        try { sbClient.removeChannel(activeChannel); } catch (_) {}
        activeChannel = null;
      }

      activeUserId = cfg.user_id;
      const isJwt = token.split('.').length === 3;
      sbClient = window.supabase.createClient(cfg.url, cfg.anon_key, {
        auth: { persistSession: false, autoRefreshToken: false },
        global: isJwt ? { headers: { Authorization: `Bearer ${token}` } } : {}
      });

      if (isJwt && sbClient.realtime && typeof sbClient.realtime.setAuth === 'function') {
        sbClient.realtime.setAuth(token);
      }

      const filter = `user_id=eq.${activeUserId}`;
      activeChannel = sbClient
        .channel(`aira-sync-${activeUserId}`)
        .on('postgres_changes', { event: '*', schema: 'public', table: 'tasks', filter }, (payload) => {
          if (!isDuplicateEvent(payload)) triggerPageRefresh({ table: 'tasks', payload });
        })
        .on('postgres_changes', { event: '*', schema: 'public', table: 'exam_subjects', filter }, (payload) => {
          if (!isDuplicateEvent(payload)) triggerPageRefresh({ table: 'exam_subjects', payload });
        })
        .on('postgres_changes', { event: '*', schema: 'public', table: 'study_sessions', filter }, (payload) => {
          if (!isDuplicateEvent(payload)) triggerPageRefresh({ table: 'study_sessions', payload });
        })
        .subscribe((status) => {
          if (status === 'SUBSCRIBED') {
            reconnectAttempt = 0;
            setStatus('live', 'Live');
            if (isReconnect) {
              triggerPageRefresh({ reconnected: true });
            }
          } else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT' || status === 'CLOSED') {
            scheduleReconnect();
          }
        });
    } catch (err) {
      console.warn('Realtime init error:', err);
      scheduleReconnect();
    }
  }

  window.addEventListener('online', () => {
    reconnectAttempt = 0;
    initRealtime(true);
  });
  window.addEventListener('offline', () => {
    setStatus('offline', 'Offline');
  });
  window.addEventListener('beforeunload', cleanup);
  document.addEventListener('DOMContentLoaded', () => initRealtime(false));

  window.airaRealtime = {
    cleanup,
    refreshPage: () => triggerPageRefresh({ manual: true }),
    getStatus: () => currentStatus
  };
})();
