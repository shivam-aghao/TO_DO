// AIRA — My Courses, Lecture Manager, Video Timestamps & Scheduler Controller
(function () {
  let dashCache = null;
  let activeStatusFilter = 'all';
  let activeCourseId = null;
  let lecturesCache = [];
  let activeLectureId = null;

  document.addEventListener('DOMContentLoaded', () => {
    const todayStr = new Date().toISOString().split('T')[0];
    const schDate = document.getElementById('mc-sch-date');
    const revDate = document.getElementById('mc-rev-date');
    if (schDate) schDate.value = todayStr;
    if (revDate) revDate.value = todayStr;

    bindTabsAndForms();
    loadCoursesDashboard();
    window.addEventListener('aira:realtime', (e) => {
      const tbl = e?.detail?.table;
      if (!tbl || ['courses', 'course_lectures', 'lecture_timestamps', 'course_schedule', 'course_revisions'].includes(tbl) || e?.detail?.reconnected) {
        loadCoursesDashboard();
      }
    });
    window.addEventListener('aira:auth-changed', () => {
      dashCache = null;
      lecturesCache = [];
      activeCourseId = null;
      activeLectureId = null;
      loadCoursesDashboard();
    });
  });

  function bindTabsAndForms() {
    document.querySelectorAll('#mc-nav-tabs [data-mc-tab]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#mc-nav-tabs [data-mc-tab]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const t = btn.getAttribute('data-mc-tab');
        document.querySelectorAll('.mc-pane').forEach(p => { p.style.display = p.id === `mc-pane-${t}` ? 'block' : 'none'; });
      });
    });

    document.querySelectorAll('#mc-status-filters [data-cstatus]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('#mc-status-filters [data-cstatus]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeStatusFilter = btn.getAttribute('data-cstatus') || 'all';
        loadCoursesDashboard();
      });
    });

    const cModal = document.getElementById('mc-course-modal');
    document.getElementById('btn-add-course')?.addEventListener('click', () => openCourseModal());
    document.getElementById('mc-course-close')?.addEventListener('click', () => cModal?.classList.remove('active'));
    document.getElementById('mc-course-cancel')?.addEventListener('click', () => cModal?.classList.remove('active'));
    document.getElementById('mc-course-form')?.addEventListener('submit', saveCourseForm);

    document.getElementById('mc-lec-course-sel')?.addEventListener('change', (e) => {
      activeCourseId = e.target.value;
      loadCourseLectures(activeCourseId);
    });
    document.getElementById('mc-lec-filter')?.addEventListener('change', () => renderLecturesList());

    const lModal = document.getElementById('mc-lecture-modal');
    document.getElementById('btn-add-lecture')?.addEventListener('click', () => openLectureModal(null));
    document.getElementById('mc-lec-close')?.addEventListener('click', () => lModal?.classList.remove('active'));
    document.getElementById('mc-lec-form')?.addEventListener('submit', saveLectureForm);
    document.getElementById('mc-ts-form')?.addEventListener('submit', saveTimestampForm);
    document.getElementById('mc-save-pos-btn')?.addEventListener('click', saveWatchedPosition);

    document.getElementById('mc-sched-form')?.addEventListener('submit', saveScheduleForm);
    document.getElementById('mc-rev-form')?.addEventListener('submit', saveRevisionForm);
    document.getElementById('sm-link-form')?.addEventListener('submit', saveSmartLinkForm);
  }

  async function loadCoursesDashboard() {
    try {
      const q = activeStatusFilter && activeStatusFilter !== 'all' ? `?status=${encodeURIComponent(activeStatusFilter)}` : '';
      dashCache = await api.get(`/api/courses/dashboard${q}`);

      setText('mc-kpi-courses', dashCache.total_courses);
      setText('mc-kpi-courses-sub', `${dashCache.active_courses} Active • ${dashCache.completed_courses} Done`);
      setText('mc-kpi-lectures', `${dashCache.completed_lectures} / ${dashCache.total_lectures}`);
      setText('mc-kpi-pct', `${dashCache.overall_completion_pct}% Complete`);
      setText('mc-kpi-hours', `${dashCache.total_learning_hours}h`);
      setText('mc-kpi-weekly', `${dashCache.weekly_learning_hours}h this week`);
      setText('mc-kpi-upcoming', `${dashCache.upcoming_lectures} Upcoming`);
      setText('mc-kpi-overdue', `${dashCache.overdue_lectures} Overdue`);

      renderContinueLearning(dashCache.continue_learning);
      renderCoursesGrid(dashCache.courses || []);
      renderRecentlyCompleted(dashCache.recently_completed || []);
      populateCourseSelects(dashCache.courses || []);
      renderRevisions(dashCache.revisions || []);
      renderHistory(dashCache.history || []);
      loadScheduleList();
      loadSmartCombinedDashboard();

      if (!activeCourseId && dashCache.courses?.length) {
        activeCourseId = dashCache.courses[0].id;
      }
      if (activeCourseId && dashCache.courses?.some(c => c.id === activeCourseId)) {
        const sel = document.getElementById('mc-lec-course-sel');
        if (sel) sel.value = activeCourseId;
        await loadCourseLectures(activeCourseId);
      } else {
        activeCourseId = null;
        lecturesCache = [];
        renderLecturesList();
      }
    } catch (err) {
      console.error('Failed loading My Courses:', err);
      setText('mc-cont-title', 'Could not load courses');
      setText('mc-cont-meta', err?.message || 'Network or session error. Please retry.');
      const btn = document.getElementById('mc-cont-btn');
      if (btn) {
        btn.style.display = 'inline-flex';
        btn.innerHTML = '<i class="fa-solid fa-rotate-right"></i> Retry';
        btn.onclick = () => loadCoursesDashboard();
      }
      const grid = document.getElementById('mc-courses-grid');
      if (grid) {
        grid.innerHTML = `<div class="glass-panel" style="padding:24px; text-align:center; color:#FCA5A5; border:1px solid rgba(239,68,68,0.35);">
          <div style="margin-bottom:10px;">Failed to load courses: ${esc(err?.message || 'Connection error')}</div>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcRetryLoad()"><i class="fa-solid fa-rotate-right"></i> Retry</button>
        </div>`;
      }
    }
  }
  window.mcRetryLoad = () => loadCoursesDashboard();

  function renderContinueLearning(cl) {
    const titleEl = document.getElementById('mc-cont-title');
    const metaEl = document.getElementById('mc-cont-meta');
    const btn = document.getElementById('mc-cont-btn');
    if (!cl) {
      if (titleEl) titleEl.textContent = 'No pending lectures yet';
      if (metaEl) metaEl.textContent = 'Create a course or add lectures to begin.';
      if (btn) btn.style.display = 'none';
      return;
    }
    if (titleEl) titleEl.textContent = `${cl.course_name} — ${cl.lecture_title}`;
    if (metaEl) {
      metaEl.textContent = `Lecture #${cl.lecture_number} • ${cl.total_duration_minutes}m • Status: ${cl.status}${cl.last_watched_timestamp ? ` • Last position: ${cl.last_watched_timestamp}` : ''}`;
    }
    if (btn) {
      btn.style.display = 'inline-flex';
      btn.onclick = async () => {
        activeCourseId = cl.course_id;
        await loadCourseLectures(cl.course_id);
        const lec = lecturesCache.find(l => l.id === cl.lecture_id);
        if (lec) {
          await api.post(`/api/courses/lectures/${lec.id}/access`, {});
          openLectureModal(lec);
        }
      };
    }
  }

  function renderCoursesGrid(courses) {
    const grid = document.getElementById('mc-courses-grid');
    if (!grid) return;
    if (!courses.length) {
      grid.innerHTML = '<div class="glass-panel" style="padding:28px; text-align:center; color:var(--text-muted);">No courses added yet. Click <strong>+ Add Course</strong> to create your first personal course!</div>';
      return;
    }
    grid.innerHTML = courses.map(c => `
      <div class="glass-panel" style="padding:16px; display:flex; flex-direction:column; gap:10px; border:1px solid var(--border);">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
          <div>
            <span class="badge-subject">${esc(c.platform || 'Course')} • ${esc(c.status)}</span>
            <h4 style="margin:6px 0 2px; color:#F8FAFC;">${esc(c.name)}</h4>
            <div style="font-size:0.76rem; color:var(--text-muted);">${c.instructor ? esc(c.instructor) + ' • ' : ''}${c.target_date ? `Target: ${c.target_date}` : ''}</div>
          </div>
          <strong style="color:var(--cyan-400);">${c.completion_pct}%</strong>
        </div>
        <div style="font-size:0.78rem; color:var(--text-secondary);">
          ${c.completed_lectures}/${c.total_lectures} lectures • ${c.remaining_lectures} left • Est. ${c.estimated_remaining_hours}h
        </div>
        <div style="height:5px; border-radius:999px; background:rgba(255,255,255,0.08); overflow:hidden;">
          <div style="height:100%; width:${c.completion_pct}%; background:var(--gradient-primary);"></div>
        </div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary btn-sm" onclick="window.mcOpenLectures('${c.id}')" style="flex:1;">Lectures</button>
          ${c.course_url ? `<a href="${escAttr(c.course_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm" style="text-decoration:none;"><i class="fa-solid fa-up-right-from-square"></i> Open Course</a>` : ''}
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcSetStatus('${c.id}', '${c.status === 'Paused' ? 'In Progress' : 'Paused'}')" title="${c.status === 'Paused' ? 'Resume' : 'Pause'}">${c.status === 'Paused' ? 'Resume' : 'Pause'}</button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcSetStatus('${c.id}', 'Archived')" title="Archive">Archive</button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcEditCourse('${c.id}')" title="Edit"><i class="fa-solid fa-pen"></i></button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcDeleteCourse('${c.id}')" style="color:#F87171;" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
        </div>
      </div>
    `).join('');
  }

  function renderRecentlyCompleted(list) {
    const wrap = document.getElementById('mc-recent-completed-list');
    if (!wrap) return;
    if (!list.length) {
      wrap.innerHTML = 'No lectures completed recently.';
      return;
    }
    wrap.innerHTML = list.map(l => `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; padding:6px 10px; border-radius:8px; background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.22);">
        <span><strong style="color:#F8FAFC;">${esc(l.course_name || 'Course')}</strong> — #${l.lecture_number} ${esc(l.title)}</span>
        <span style="font-size:0.75rem; color:#34D399;">${(l.completed_at || '').slice(0, 10)}</span>
      </div>
    `).join('');
  }

  function populateCourseSelects(courses) {
    const opts = courses.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join('');
    ['mc-lec-course-sel', 'mc-sch-course', 'mc-rev-course'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = opts;
    });
  }

  async function loadCourseLectures(courseId) {
    lecturesCache = await api.get(`/api/courses/${courseId}/lectures`);
    const lecOpts = '<option value="">Optional: Link Lecture</option>' +
      lecturesCache.map(l => `<option value="${l.id}">#${l.lecture_number} ${esc(l.title)}</option>`).join('');
    const schL = document.getElementById('mc-sch-lecture');
    const revL = document.getElementById('mc-rev-lecture');
    if (schL) schL.innerHTML = lecOpts;
    if (revL) revL.innerHTML = lecOpts;
    renderLecturesList();
  }

  function renderLecturesList() {
    const wrap = document.getElementById('mc-lectures-list');
    if (!wrap) return;
    const filter = document.getElementById('mc-lec-filter')?.value || 'pending';
    const todayStr = new Date().toISOString().split('T')[0];

    const list = lecturesCache.filter(l => {
      if (filter === 'pending') return l.status !== 'Completed';
      if (filter === 'today') return (l.planned_date || '').slice(0, 10) === todayStr;
      if (filter === 'overdue') return l.status !== 'Completed' && l.planned_date && l.planned_date < todayStr;
      if (filter === 'completed') return l.status === 'Completed';
      return true;
    });

    if (!list.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); padding:16px; text-align:center;">No lectures match this filter.</div>';
      return;
    }

    wrap.innerHTML = list.map(l => {
      const isDone = l.status === 'Completed';
      return `
        <div style="padding:10px 12px; border-radius:10px; background:rgba(11, 16, 32, 0.85); border:1px solid ${isDone ? 'rgba(16,185,129,0.35)' : 'var(--border)'}; display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;">
          <div>
            <strong style="color:#F8FAFC;">#${l.lecture_number} ${esc(l.title)}</strong>
            <div style="font-size:0.76rem; color:var(--text-muted);">
              ${l.planned_date ? `Scheduled: ${l.planned_date}` : 'Unscheduled'} • ${l.total_duration_minutes || 75}m • ${(l.timestamps || []).length} timestamps
              ${l.last_watched_timestamp ? ` • Watched to ${l.last_watched_timestamp}` : ''}
            </div>
          </div>
          <div style="display:flex; gap:6px; align-items:center;">
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcOpenLecture('${l.id}')"><i class="fa-solid fa-play"></i> Open / Edit</button>
            <button type="button" class="btn ${isDone ? 'btn-secondary' : 'btn-primary'} btn-sm" onclick="window.mcToggleLecture('${l.id}', '${l.status}')">${isDone ? '✓ Done' : 'Complete'}</button>
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcDeleteLecture('${l.id}')" style="color:#F87171;"><i class="fa-solid fa-trash-can"></i></button>
          </div>
        </div>
      `;
    }).join('');
  }

  function openCourseModal(course = null) {
    const modal = document.getElementById('mc-course-modal');
    const form = document.getElementById('mc-course-form');
    if (!modal || !form) return;
    form.reset();
    document.getElementById('mc-c-id').value = course ? course.id : '';
    document.getElementById('mc-course-modal-title').textContent = course ? `Edit: ${course.name}` : 'Add Course';
    if (course) {
      document.getElementById('mc-c-name').value = course.name || '';
      document.getElementById('mc-c-platform').value = course.platform || 'YouTube';
      document.getElementById('mc-c-inst').value = course.instructor || '';
      document.getElementById('mc-c-total').value = course.total_lectures || 0;
      document.getElementById('mc-c-completed').value = course.completed_lectures || 0;
      document.getElementById('mc-c-avg').value = course.avg_lecture_minutes || 75;
      document.getElementById('mc-c-start').value = course.start_date || '';
      document.getElementById('mc-c-target').value = course.target_date || '';
      document.getElementById('mc-c-priority').value = course.priority || 'High';
      document.getElementById('mc-c-status').value = course.status || 'In Progress';
      document.getElementById('mc-c-url').value = course.course_url || '';
      document.getElementById('mc-c-thumb').value = course.thumbnail_url || '';
      document.getElementById('mc-c-desc').value = course.description || '';
    }
    modal.classList.add('active');
  }

  async function saveCourseForm(e) {
    e.preventDefault();
    const id = document.getElementById('mc-c-id').value;
    const payload = {
      name: document.getElementById('mc-c-name').value,
      platform: document.getElementById('mc-c-platform').value,
      instructor: document.getElementById('mc-c-inst').value,
      total_lectures: parseInt(document.getElementById('mc-c-total').value || '0', 10),
      completed_lectures: parseInt(document.getElementById('mc-c-completed').value || '0', 10),
      avg_lecture_minutes: parseInt(document.getElementById('mc-c-avg').value || '75', 10),
      start_date: document.getElementById('mc-c-start').value || null,
      target_date: document.getElementById('mc-c-target').value || null,
      priority: document.getElementById('mc-c-priority').value,
      status: document.getElementById('mc-c-status').value,
      course_url: document.getElementById('mc-c-url').value,
      thumbnail_url: document.getElementById('mc-c-thumb').value,
      description: document.getElementById('mc-c-desc').value,
    };
    try {
      if (id) {
        await api.put(`/api/courses/${id}`, payload);
      } else {
        await api.post('/api/courses', payload);
      }
      document.getElementById('mc-course-modal')?.classList.remove('active');
      if (typeof showToast === 'function') showToast('Course saved!', 'success');
      loadCoursesDashboard();
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Failed to save course', 'error');
    }
  }

  function extractYouTubeId(url) {
    if (!url) return null;
    const m = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([A-Za-z0-9_-]{11})/);
    return m ? m[1] : null;
  }

  function tsToSeconds(ts) {
    const parts = (ts || '0:0').split(':').map(n => parseInt(n, 10) || 0);
    if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
    if (parts.length === 2) return parts[0] * 60 + parts[1];
    return 0;
  }

  function renderVideoPlayer(url, startTs = '') {
    const wrap = document.getElementById('mc-video-player-wrap');
    const embed = document.getElementById('mc-video-embed');
    const openBtn = document.getElementById('mc-open-video-btn');
    if (!wrap || !embed || !openBtn) return;
    if (!url) {
      wrap.style.display = 'none';
      embed.innerHTML = '';
      return;
    }
    wrap.style.display = 'block';
    const sec = startTs ? tsToSeconds(startTs) : 0;
    const ytId = extractYouTubeId(url);
    if (ytId) {
      embed.innerHTML = `<iframe width="100%" height="260" src="https://www.youtube.com/embed/${ytId}?start=${sec}" frameborder="0" allowfullscreen></iframe>`;
      openBtn.href = `https://www.youtube.com/watch?v=${ytId}${sec ? `&t=${sec}s` : ''}`;
    } else {
      embed.innerHTML = `<div style="padding:18px; text-align:center; color:var(--text-secondary); font-size:0.84rem;">External video platform link saved. Click "Open Video in New Tab" to watch.</div>`;
      openBtn.href = url;
    }
  }

  function openLectureModal(lec) {
    const modal = document.getElementById('mc-lecture-modal');
    const form = document.getElementById('mc-lec-form');
    if (!modal || !form) return;
    form.reset();
    activeLectureId = lec ? lec.id : null;
    document.getElementById('mc-l-id').value = lec ? lec.id : '';
    document.getElementById('mc-l-course-id').value = lec ? lec.course_id : (activeCourseId || '');
    document.getElementById('mc-lec-modal-title').textContent = lec ? `Lecture #${lec.lecture_number}: ${lec.title}` : 'Add Lecture';
    document.getElementById('mc-ts-section').style.display = lec ? 'block' : 'none';

    if (lec) {
      document.getElementById('mc-l-title').value = lec.title || '';
      document.getElementById('mc-l-status').value = lec.status || 'Pending';
      document.getElementById('mc-l-diff').value = lec.difficulty || 'Medium';
      document.getElementById('mc-l-url').value = lec.video_url || '';
      document.getElementById('mc-l-date').value = (lec.planned_date || '').slice(0, 10);
      document.getElementById('mc-l-dur').value = lec.total_duration_minutes || 75;
      document.getElementById('mc-l-start-ts').value = lec.start_timestamp || '';
      document.getElementById('mc-l-end-ts').value = lec.end_timestamp || '';
      document.getElementById('mc-l-att').value = lec.attachments || '';
      document.getElementById('mc-l-notes').value = lec.notes || '';
      document.getElementById('mc-save-pos-input').value = lec.last_watched_timestamp || '';
      renderVideoPlayer(lec.video_url, lec.last_watched_timestamp || lec.start_timestamp);
      renderTimestampsList(lec.timestamps || [], lec.video_url || '');
    } else {
      renderVideoPlayer('', '');
    }
    modal.classList.add('active');
  }

  function renderTimestampsList(list, videoUrl) {
    const wrap = document.getElementById('mc-ts-list');
    if (!wrap) return;
    if (!list.length) {
      wrap.innerHTML = '<div style="font-size:0.78rem; color:var(--text-muted);">No timestamps added yet. Add entries like 05:30 – HTML Basics below.</div>';
      return;
    }
    wrap.innerHTML = list.map(ts => `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; padding:6px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border); font-size:0.82rem;">
        <div>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.mcJumpTimestamp('${escAttr(videoUrl)}', '${escAttr(ts.start_time)}')" style="padding:2px 8px; font-size:0.74rem; color:var(--cyan-300);">${esc(ts.start_time)}</button>
          <strong style="margin-left:6px; color:#F8FAFC;">${esc(ts.title)}</strong>
          ${ts.notes ? `<span style="color:var(--text-muted); margin-left:6px;">— ${esc(ts.notes)}</span>` : ''}
        </div>
        <button type="button" class="action-btn" onclick="window.mcDeleteTimestamp('${ts.id}')"><i class="fa-solid fa-trash-can"></i></button>
      </div>
    `).join('');
  }

  window.mcJumpTimestamp = (url, ts) => {
    renderVideoPlayer(url, ts);
    document.getElementById('mc-save-pos-input').value = ts;
  };

  async function saveWatchedPosition() {
    if (!activeLectureId) return;
    const ts = document.getElementById('mc-save-pos-input').value.trim();
    try {
      await api.post(`/api/courses/lectures/${activeLectureId}/access`, { watched_timestamp: ts || null });
      if (typeof showToast === 'function') showToast(`Saved watched position (${ts || 'start'}) for Continue Learning!`, 'success');
      loadCoursesDashboard();
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Invalid timestamp format (use MM:SS)', 'error');
    }
  }

  async function saveLectureForm(e) {
    e.preventDefault();
    const id = document.getElementById('mc-l-id').value;
    const cid = document.getElementById('mc-l-course-id').value || activeCourseId;
    const payload = {
      title: document.getElementById('mc-l-title').value,
      status: document.getElementById('mc-l-status').value,
      difficulty: document.getElementById('mc-l-diff').value,
      video_url: document.getElementById('mc-l-url').value,
      planned_date: document.getElementById('mc-l-date').value || null,
      total_duration_minutes: parseInt(document.getElementById('mc-l-dur').value || '75', 10),
      start_timestamp: document.getElementById('mc-l-start-ts').value,
      end_timestamp: document.getElementById('mc-l-end-ts').value,
      attachments: document.getElementById('mc-l-att').value,
      notes: document.getElementById('mc-l-notes').value,
    };
    try {
      if (id) {
        await api.put(`/api/courses/lectures/${id}`, payload);
      } else {
        await api.post(`/api/courses/${cid}/lectures`, payload);
      }
      document.getElementById('mc-lecture-modal')?.classList.remove('active');
      if (typeof showToast === 'function') showToast('Lecture saved!', 'success');
      loadCoursesDashboard();
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Failed to save lecture', 'error');
    }
  }

  async function saveTimestampForm(e) {
    e.preventDefault();
    if (!activeLectureId) return;
    try {
      await api.post(`/api/courses/lectures/${activeLectureId}/timestamps`, {
        start_time: document.getElementById('mc-ts-time').value,
        title: document.getElementById('mc-ts-title').value,
        notes: document.getElementById('mc-ts-notes').value,
      });
      e.target.reset();
      await loadCourseLectures(activeCourseId);
      const lec = lecturesCache.find(l => l.id === activeLectureId);
      if (lec) renderTimestampsList(lec.timestamps || [], lec.video_url || '');
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Invalid timestamp format (use MM:SS)', 'error');
    }
  }

  async function loadScheduleList() {
    const wrap = document.getElementById('mc-schedule-list');
    if (!wrap) return;
    const list = await api.get('/api/courses/schedule/all');
    if (!list.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem;">No custom course sessions scheduled yet.</div>';
      return;
    }
    wrap.innerHTML = list.map(s => `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border); flex-wrap:wrap;">
        <div>
          <span class="badge-subject">${esc(s.activity_type)}</span>
          <strong style="margin-left:6px; color:#F8FAFC;">${esc(s.title)}</strong>
          <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">${s.scheduled_date} • ${s.start_time} (${s.duration_minutes}m)</div>
        </div>
        <div style="display:flex; gap:6px; align-items:center;">
          <input type="date" value="${s.scheduled_date}" onchange="window.mcRescheduleItem('${s.id}', this.value)" class="form-input" style="width:auto; padding:4px 6px; font-size:0.76rem;">
          <button type="button" class="action-btn" onclick="window.mcDeleteSched('${s.id}')"><i class="fa-solid fa-trash-can"></i></button>
        </div>
      </div>
    `).join('');
  }

  async function saveScheduleForm(e) {
    e.preventDefault();
    const warn = document.getElementById('mc-sched-warning');
    if (warn) warn.style.display = 'none';
    try {
      const res = await api.post('/api/courses/schedule', {
        course_id: document.getElementById('mc-sch-course').value,
        lecture_id: document.getElementById('mc-sch-lecture').value || null,
        activity_type: document.getElementById('mc-sch-type').value,
        title: document.getElementById('mc-sch-title').value,
        scheduled_date: document.getElementById('mc-sch-date').value,
        start_time: document.getElementById('mc-sch-start').value,
        duration_minutes: parseInt(document.getElementById('mc-sch-mins').value || '75', 10),
      });
      if (res.workload_warning && warn) {
        warn.textContent = res.workload_warning;
        warn.style.display = 'block';
      }
      e.target.reset();
      loadScheduleList();
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Duplicate or invalid schedule', 'error');
    }
  }

  async function saveRevisionForm(e) {
    e.preventDefault();
    await api.post('/api/courses/revisions', {
      course_id: document.getElementById('mc-rev-course').value,
      lecture_id: document.getElementById('mc-rev-lecture').value || null,
      revision_date: document.getElementById('mc-rev-date').value,
      important_timestamps: document.getElementById('mc-rev-ts').value,
      key_concepts: document.getElementById('mc-rev-concepts').value,
      coding_exercises: document.getElementById('mc-rev-ex').value,
      notes: document.getElementById('mc-rev-notes').value,
    });
    e.target.reset();
    loadCoursesDashboard();
  }

  function renderRevisions(revs) {
    const wrap = document.getElementById('mc-revisions-list');
    if (!wrap) return;
    if (!revs.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem;">No course revisions added yet.</div>';
      return;
    }
    wrap.innerHTML = revs.map(r => `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid ${r.status === 'Completed' ? 'rgba(16,185,129,0.35)' : 'var(--border)'};">
        <div>
          <strong style="color:#F8FAFC;">${r.revision_date} — ${esc(r.key_concepts || r.notes || 'Course Revision')}</strong>
          <div style="font-size:0.76rem; color:var(--text-muted);">${r.important_timestamps ? `Timestamps: ${esc(r.important_timestamps)} • ` : ''}${r.coding_exercises ? `Practice: ${esc(r.coding_exercises)}` : ''}</div>
        </div>
        <button type="button" class="btn ${r.status === 'Completed' ? 'btn-secondary' : 'btn-primary'} btn-sm" onclick="window.mcToggleRevision('${r.id}')">${r.status}</button>
      </div>
    `).join('');
  }

  function renderHistory(hist) {
    const wrap = document.getElementById('mc-history-list');
    if (!wrap) return;
    if (!hist.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem;">No learning history recorded yet.</div>';
      return;
    }
    wrap.innerHTML = hist.map(h => `
      <div style="padding:8px 12px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border); font-size:0.82rem; display:flex; justify-content:space-between;">
        <span><strong>${esc(h.event_type)}</strong> — ${esc(h.notes || '')} ${h.watched_timestamp ? `(${esc(h.watched_timestamp)})` : ''}</span>
        <span style="color:var(--text-muted);">${(h.created_at || '').slice(0, 10)}</span>
      </div>
    `).join('');
  }

  // Global handlers
  window.mcOpenLectures = async (cid) => {
    activeCourseId = cid;
    document.querySelector('#mc-nav-tabs [data-mc-tab="lectures"]')?.click();
    const sel = document.getElementById('mc-lec-course-sel');
    if (sel) sel.value = cid;
    await loadCourseLectures(cid);
  };
  window.mcSetStatus = async (cid, status) => {
    await api.put(`/api/courses/${cid}`, { status });
    loadCoursesDashboard();
  };
  window.mcEditCourse = (cid) => {
    const c = (dashCache?.courses || []).find(x => x.id === cid);
    if (c) openCourseModal(c);
  };
  window.mcDeleteCourse = async (cid) => {
    if (!confirm('Delete this course and all its lectures?')) return;
    await api.delete(`/api/courses/${cid}`);
    if (activeCourseId === cid) activeCourseId = null;
    loadCoursesDashboard();
  };
  window.mcOpenLecture = async (lid) => {
    const lec = lecturesCache.find(l => l.id === lid);
    if (!lec) return;
    await api.post(`/api/courses/lectures/${lid}/access`, {});
    openLectureModal(lec);
  };
  window.mcToggleLecture = async (lid, curStatus) => {
    await api.put(`/api/courses/lectures/${lid}`, { status: curStatus === 'Completed' ? 'Pending' : 'Completed' });
    loadCoursesDashboard();
  };
  window.mcDeleteLecture = async (lid) => {
    if (!confirm('Delete this lecture?')) return;
    await api.delete(`/api/courses/lectures/${lid}`);
    loadCoursesDashboard();
  };
  window.mcDeleteTimestamp = async (tsId) => {
    await api.delete(`/api/courses/timestamps/${tsId}`);
    await loadCourseLectures(activeCourseId);
    const lec = lecturesCache.find(l => l.id === activeLectureId);
    if (lec) renderTimestampsList(lec.timestamps || [], lec.video_url || '');
  };
  window.mcRescheduleItem = async (id, d) => {
    await api.patch(`/api/courses/schedule/${id}/reschedule`, { scheduled_date: d });
    loadScheduleList();
  };
  window.mcDeleteSched = async (id) => {
    await api.delete(`/api/courses/schedule/${id}`);
    loadScheduleList();
  };
  window.mcToggleRevision = async (id) => {
    await api.patch(`/api/courses/revisions/${id}/toggle`);
    loadCoursesDashboard();
  };

  // --- Smart Combined Learning (Course + DBMS Syllabus) ---
  let smartCache = null;

  async function loadSmartCombinedDashboard() {
    if (!document.getElementById('mc-pane-smart')) return;
    try {
      smartCache = await api.get('/api/courses/smart-links');
      const a = smartCache.analytics || {};
      setText('sm-kpi-hours', `${a.total_combined_study_hours || 0}h`);
      setText('sm-kpi-prog', `${a.course_progress_pct || 0}% / ${a.dbms_coverage_pct || 0}%`);
      setText('sm-kpi-saved', `${a.duplicate_time_avoided_minutes || 0}m`);
      setText('sm-kpi-est-saved', `Est. ${a.estimated_time_saved_hours || 0}h saveable`);
      setText('sm-kpi-uncovered', `${a.remaining_uncovered_dbms_count || 0}`);

      const lecSel = document.getElementById('sm-lec-sel');
      const topSel = document.getElementById('sm-topic-sel');
      if (lecSel) {
        lecSel.innerHTML = (smartCache.user_lectures || []).map(l => `<option value="${l.id}">#${l.lecture_number} ${esc(l.title)}</option>`).join('');
      }
      if (topSel) {
        topSel.innerHTML = (smartCache.dbms_topics || []).map(t => `<option value="${t.id}">${esc(t.unit_name)} — ${esc(t.chapter_title)} (${t.status})</option>`).join('');
      }

      const mWrap = document.getElementById('sm-matches-list');
      if (mWrap) {
        const matches = smartCache.matches || [];
        mWrap.innerHTML = matches.length ? matches.map(m => {
          const stColor = m.match_status === 'Completed' ? '#34D399' : (m.match_status === 'Confirmed' ? '#22D3EE' : (m.match_status === 'Partially Covered' ? '#FBBF24' : '#F8FAFC'));
          return `
            <div style="padding:12px; border-radius:10px; background:rgba(11, 16, 32, 0.85); border:1px solid var(--border); display:flex; flex-direction:column; gap:8px;">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px; flex-wrap:wrap;">
                <div>
                  <span style="font-size:0.7rem; font-weight:700; padding:2px 8px; border-radius:999px; background:rgba(255,255,255,0.06); color:${stColor};">${esc(m.match_status)}</span>
                  <strong style="margin-left:6px; color:#F8FAFC;">${esc(m.course_name)} #${m.lecture_number}: ${esc(m.lecture_title)}</strong>
                  <div style="font-size:0.78rem; color:var(--cyan-300); margin-top:4px;">
                    <i class="fa-solid fa-arrows-left-right"></i> ${esc(m.unit_name)} — ${esc(m.syllabus_topic_title)} (${esc(m.topic_status)})
                  </div>
                </div>
                <div style="font-size:0.74rem; color:var(--text-muted);">Saved: ${m.saved_minutes || 0}m • Est: ${m.estimated_time_saved_minutes || 75}m</div>
              </div>
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.smSetStatus('${m.lecture_id}', '${m.topic_id || ''}', '${escAttr(m.syllabus_topic_title)}', 'Confirmed')">Confirm</button>
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.smSetStatus('${m.lecture_id}', '${m.topic_id || ''}', '${escAttr(m.syllabus_topic_title)}', 'Partially Covered')">Partial</button>
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.smSetStatus('${m.lecture_id}', '${m.topic_id || ''}', '${escAttr(m.syllabus_topic_title)}', 'Completed')">Full</button>
                <button type="button" class="btn btn-primary btn-sm" onclick="window.smLogSharedSession('${m.lecture_id}', '${m.topic_id || ''}', '${escAttr(m.syllabus_topic_title)}', ${m.estimated_time_saved_minutes || 75})"><i class="fa-solid fa-play"></i> Log 1 Shared Session</button>
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.smRemoveMatch('${m.id}')" style="color:#F87171;">Remove</button>
              </div>
            </div>
          `;
        }).join('') : '<div style="color:var(--text-muted); font-size:0.84rem;">No overlapping topics detected for your current courses.</div>';
      }

      const pWrap = document.getElementById('sm-planner-list');
      if (pWrap) {
        const blocks = smartCache.combined_planner_blocks || [];
        pWrap.innerHTML = blocks.length ? blocks.map(b => `
          <div style="padding:8px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid ${b.kind === 'combined_overlap' ? 'rgba(34, 211, 238, 0.14)' : 'var(--border)'};">
            <strong style="color:${b.kind === 'combined_overlap' ? 'var(--cyan-300)' : '#E2E8F0'};">${b.kind === 'combined_overlap' ? 'Combined Block' : 'DBMS Exam Task'}</strong>: ${esc(b.title)} (${b.estimated_minutes}m)
          </div>
        `).join('') : '<div style="color:var(--text-muted);">No pending combined blocks.</div>';
      }

      const uWrap = document.getElementById('sm-uncovered-list');
      if (uWrap) {
        const uncov = smartCache.uncovered_dbms_topics || [];
        uWrap.innerHTML = uncov.length ? uncov.map(u => `
          <div style="padding:6px 10px; border-radius:8px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
            <strong style="color:#F8FAFC;">${esc(u.chapter_title)}</strong> <span style="color:var(--text-muted);">(${esc(u.unit_name)} • ${esc(u.status)})</span>
          </div>
        `).join('') : '<div style="color:#34D399;">All DBMS topics covered!</div>';
      }
    } catch (err) {
      console.error('Failed loading Smart Combined Learning:', err);
    }
  }

  async function saveSmartLinkForm(e) {
    e.preventDefault();
    await api.post('/api/courses/smart-links', {
      lecture_id: document.getElementById('sm-lec-sel').value,
      topic_id: document.getElementById('sm-topic-sel').value,
      subject_name: 'DBMS',
      match_status: document.getElementById('sm-status-sel').value,
    });
    if (typeof showToast === 'function') showToast('Linked lecture to DBMS topic!', 'success');
    loadSmartCombinedDashboard();
  }

  window.smSetStatus = async (lectureId, topicId, title, status) => {
    await api.post('/api/courses/smart-links', {
      lecture_id: lectureId,
      topic_id: topicId || null,
      subject_name: 'DBMS',
      syllabus_topic_title: title,
      match_status: status,
    });
    if (typeof showToast === 'function') showToast(`Match updated to ${status}`, 'success');
    loadSmartCombinedDashboard();
  };

  window.smRemoveMatch = async (linkId) => {
    await api.delete(`/api/courses/smart-links/${linkId}`);
    if (typeof showToast === 'function') showToast('Match removed', 'info');
    loadSmartCombinedDashboard();
  };

  window.smLogSharedSession = async (lectureId, topicId, title, defaultMins) => {
    const minsStr = prompt(`Log ONE shared study session (minutes) for "${title}":`, String(defaultMins || 90));
    if (minsStr === null) return;
    const mins = Math.max(5, parseInt(minsStr, 10) || 90);
    const res = await api.post('/api/courses/smart-links/log-session', {
      lecture_id: lectureId,
      topic_id: topicId || null,
      syllabus_topic_title: title,
      duration_minutes: mins,
      complete_lecture: true,
      dbms_coverage_status: 'Partially Covered',
    });
    if (typeof showToast === 'function') showToast(`Logged ${res.counted_minutes}m ONCE — avoided ${res.avoided_duplicate_minutes}m duplicate study!`, 'success');
    loadCoursesDashboard();
  };

  function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }
  function esc(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function escAttr(str) { return esc(str).replace(/'/g, '&#39;'); }
})();
