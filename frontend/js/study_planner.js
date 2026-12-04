// AIRA — Semester Study Planner, Automatic Revision Manager & Mock Test Controller
(function () {
  let examSubjects = [];
  let allTopicsCache = [];
  let subjectProgressCache = [];

  document.addEventListener('DOMContentLoaded', () => {
    setupPlannerTabs();
    bindPlannerForms();
    const todayStr = new Date().toISOString().split('T')[0];
    const pd = document.getElementById('sp-plan-date');
    const md = document.getElementById('sp-mock-date');
    if (pd) pd.value = todayStr;
    if (md) md.value = todayStr;
    loadStudyPlannerAll();
    window.addEventListener('aira:realtime', () => loadStudyPlannerAll());
  });

  function setupPlannerTabs() {
    const btns = document.querySelectorAll('#sp-tabs [data-sp-tab]');
    btns.forEach(b => {
      b.addEventListener('click', () => {
        btns.forEach(x => x.classList.remove('active'));
        b.classList.add('active');
        const target = b.getAttribute('data-sp-tab');
        document.querySelectorAll('#study-planner-hub .sp-pane').forEach(p => {
          p.style.display = p.id === `sp-pane-${target}` ? 'block' : 'none';
        });
      });
    });
  }

  async function loadStudyPlannerAll() {
    try {
      const [exams, subjProg, topics, revs, plans, suggestions, mocks] = await Promise.all([
        api.get('/api/exams/subjects').catch(() => []),
        api.get('/api/study/subjects-progress').catch(() => []),
        api.get('/api/study/topics').catch(() => []),
        api.get('/api/study/revisions').catch(() => ({ today: [], overdue: [], upcoming: [], completed: [] })),
        api.get('/api/study/plans').catch(() => []),
        api.get('/api/study/suggestions').catch(() => []),
        api.get('/api/study/mock-tests').catch(() => []),
      ]);

      examSubjects = exams || [];
      subjectProgressCache = subjProg || [];
      allTopicsCache = topics || [];
      populateExamSubjectSelects();
      renderSubjectProgress(subjectProgressCache);
      renderTopics();
      renderRevisions(revs);
      renderSuggestions(suggestions || []);
      renderPlans(plans || []);
      renderMockTests(mocks || []);
    } catch (err) {
      console.error('Failed to load study planner:', err);
    }
  }

  function populateExamSubjectSelects() {
    const names = subjectProgressCache.length
      ? subjectProgressCache.map(s => s.subject_name)
      : (examSubjects.length ? examSubjects.map(s => s.subject_name) : ['Industrial Robotics and Automation', 'DBMS', 'Compiler Design', 'CAO', 'DSS', 'Introduction to Microprocessors', 'Microcontroller Applications']);
    ['sp-topic-subject', 'sp-plan-subject', 'sp-mock-subject'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = names.map(n => `<option value="${n}">${n}</option>`).join('');
    });
    const filterSel = document.getElementById('sp-filter-subject');
    if (filterSel) {
      const cur = filterSel.value;
      filterSel.innerHTML = `<option value="">All ${names.length} Subjects</option>` + names.map(n => `<option value="${n}">${n}</option>`).join('');
      if (cur) filterSel.value = cur;
    }
  }

  function renderSubjectProgress(list) {
    const grid = document.getElementById('sp-subject-progress-grid');
    if (!grid) return;
    if (!list.length) {
      grid.innerHTML = '<div style="color:var(--text-muted);">No subjects found.</div>';
      return;
    }
    grid.innerHTML = list.map(s => `
      <div class="glass-panel" style="padding:16px; display:flex; flex-direction:column; gap:10px; border:1px solid var(--border);">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
          <div>
            <div style="font-weight:800; font-size:0.98rem; color:#fff;">${s.subject_name}</div>
            <div style="font-size:0.74rem; color:var(--text-muted);">
              ${s.exam_date
                ? `<span style="color:var(--cyan-300); font-weight:600;">${s.linked_exam_name ? s.linked_exam_name + ' • ' : ''}Exam: ${s.exam_date} (${s.days_left >= 0 ? s.days_left + 'd left' : 'Completed'})</span>`
                : `<span>Unlinked (MDM / Elective) • <a href="exams.html" style="color:var(--cyan-400); text-decoration:none; font-weight:600;">Link to Exam →</a></span>`}
            </div>
          </div>
          <span style="font-weight:800; color:var(--cyan-400); font-size:0.95rem;">${s.preparation_pct}%</span>
        </div>
        <div style="display:flex; gap:10px; flex-wrap:wrap; font-size:0.75rem; color:var(--text-secondary);">
          <span>Units: <strong>${s.completed_units}/${s.total_units}</strong></span>
          <span>Topics: <strong>${s.completed_topics}/${s.total_topics}</strong></span>
          <span>Revisions: <strong>${s.revision_completion_pct}%</strong></span>
        </div>
        <div style="display:flex; flex-direction:column; gap:5px;">
          ${(s.units || []).map(u => `
            <div>
              <div style="display:flex; justify-content:space-between; font-size:0.7rem; color:var(--text-muted);">
                <span style="white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:210px;">${u.unit_name}</span>
                <span>${u.completed}/${u.total}</span>
              </div>
              <div style="height:4px; border-radius:999px; background:rgba(255,255,255,0.07); overflow:hidden;">
                <div style="height:100%; width:${u.pct}%; background:var(--gradient-primary);"></div>
              </div>
            </div>
          `).join('')}
        </div>
        <div style="display:flex; gap:8px; margin-top:4px;">
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.spOpenSubjectTopics('${s.subject_name.replace(/'/g, "\\'")}')" style="flex:1;">
            View All ${s.total_topics} Topics →
          </button>
          ${s.is_custom ? `<button type="button" class="btn btn-secondary btn-sm" onclick="window.spOpenCustomSubjectModal('${s.subject_name.replace(/'/g, "\\'")}')" title="Edit Custom Syllabus"><i class="fa-solid fa-pen-to-square"></i></button>` : ''}
        </div>
      </div>
    `).join('');
  }

  window.spOpenSubjectTopics = function (subjectName) {
    const sel = document.getElementById('sp-filter-subject');
    if (sel) sel.value = subjectName;
    const topicsTab = document.querySelector('#sp-tabs [data-sp-tab="topics"]');
    if (topicsTab) topicsTab.click();
    renderTopics();
  };

  function renderTopics() {
    const list = document.getElementById('sp-topics-list');
    if (!list) return;
    const subFilter = document.getElementById('sp-filter-subject')?.value || '';
    const q = (document.getElementById('sp-filter-search')?.value || '').trim().toLowerCase();
    const topics = allTopicsCache.filter(t => {
      if (subFilter && t.subject_name !== subFilter) return false;
      if (q && !`${t.chapter_title} ${t.unit_name} ${t.subject_name}`.toLowerCase().includes(q)) return false;
      return true;
    });
    if (!topics.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.86rem; padding:12px 0;">No chapters/topics match your filter.</div>';
      return;
    }
    list.innerHTML = topics.map(t => {
      const isDone = t.status === 'Completed';
      return `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; padding:12px 14px; border-radius:12px; background:rgba(255,255,255,0.03); border:1px solid var(--border);">
          <div>
            <div style="font-weight:700; color:#fff;">${t.chapter_title} <span style="font-size:0.74rem; color:var(--cyan-400);">[${t.subject_name} • ${t.unit_name}]</span></div>
            <div style="font-size:0.76rem; color:var(--text-muted);">Difficulty: ${t.difficulty} • Status: <strong style="color:${isDone ? 'var(--success)' : 'var(--purple-300)'};">${t.status}</strong></div>
          </div>
          <div style="display:flex; gap:6px;">
            ${!isDone ? `<button type="button" class="btn btn-primary btn-sm" onclick="window.spCompleteTopic('${t.id}')"><i class="fa-solid fa-check"></i> Mark Learned</button>` : '<span style="font-size:0.76rem; color:var(--success); align-self:center;"><i class="fa-solid fa-repeat"></i> Revisions Active</span>'}
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.spDeleteTopic('${t.id}')"><i class="fa-solid fa-trash-can"></i></button>
          </div>
        </div>
      `;
    }).join('');
  }

  function renderRevisions(revs) {
    const badge = document.getElementById('sp-rev-badge');
    const dueCount = (revs.today?.length || 0) + (revs.overdue?.length || 0);
    if (badge) badge.textContent = dueCount > 0 ? `(${dueCount})` : '';

    const list = document.getElementById('sp-revisions-list');
    if (!list) return;

    const section = (title, items, color, allowActions = true) => `
      <div>
        <h4 style="margin-bottom:8px; color:${color}; font-size:0.85rem; text-transform:uppercase;">${title} (${items.length})</h4>
        ${items.length ? items.map(r => `
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; padding:10px 14px; border-radius:10px; background:rgba(255,255,255,0.03); border-left:3px solid ${color}; margin-bottom:6px;">
            <div>
              <div style="font-weight:700; color:#fff;">${r.chapter_title} <span style="font-size:0.75rem; color:var(--text-muted);">(${r.subject_name})</span></div>
              <div style="font-size:0.75rem; color:var(--text-muted);">${r.label} • Due: ${r.due_date}</div>
            </div>
            ${allowActions ? `
              <div style="display:flex; gap:6px;">
                <button type="button" class="btn btn-primary btn-sm" onclick="window.spCompleteRevision('${r.id}')"><i class="fa-solid fa-check"></i> Complete</button>
                <button type="button" class="btn btn-secondary btn-sm" onclick="window.spRescheduleRevision('${r.id}', '${r.due_date}')">Reschedule</button>
              </div>
            ` : `<span style="font-size:0.74rem; color:var(--success);"><i class="fa-solid fa-check"></i> Done</span>`}
          </div>
        `).join('') : '<div style="font-size:0.8rem; color:var(--text-dim); padding-bottom:6px;">None</div>'}
      </div>
    `;

    list.innerHTML =
      section('Overdue Revisions', revs.overdue || [], 'var(--danger)') +
      section("Today's Revisions", revs.today || [], 'var(--cyan-400)') +
      section('Upcoming Revisions', (revs.upcoming || []).slice(0, 10), 'var(--purple-400)') +
      section('Completed Revisions', (revs.completed || []).slice(0, 8), 'var(--success)', false);
  }

  function renderSuggestions(suggestions) {
    const el = document.getElementById('sp-suggestions-list');
    if (!el) return;
    if (!suggestions.length) {
      el.innerHTML = '<div style="color:var(--text-muted); font-size:0.82rem;">No upcoming exam suggestions.</div>';
      return;
    }
    el.innerHTML = suggestions.map(s => `
      <div style="padding:10px 12px; border-radius:10px; background:rgba(34, 211, 238, 0.14); border:1px solid rgba(34, 211, 238, 0.14); display:flex; justify-content:space-between; align-items:center; gap:8px;">
        <div>
          <div style="font-weight:700; font-size:0.86rem; color:#fff;">${s.chapter_title}</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${s.reason}</div>
        </div>
        <button type="button" class="btn btn-primary btn-sm" onclick="window.spAcceptSuggestion('${s.subject_name.replace(/'/g, "\\'")}', '${s.chapter_title.replace(/'/g, "\\'")}', ${s.target_minutes})">Accept</button>
      </div>
    `).join('');
  }

  function renderPlans(plans) {
    const el = document.getElementById('sp-plans-list');
    if (!el) return;
    if (!plans.length) {
      el.innerHTML = '<div style="color:var(--text-muted); font-size:0.82rem;">No study sessions scheduled yet.</div>';
      return;
    }
    el.innerHTML = plans.map(p => `
      <div style="padding:10px 12px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; gap:8px;">
        <div>
          <div style="font-weight:700; font-size:0.86rem; color:#fff; ${p.completed ? 'text-decoration:line-through; opacity:0.65;' : ''}">${p.chapter_title} (${p.subject_name})</div>
          <div style="font-size:0.74rem; color:var(--text-muted);">${p.planned_date} at ${p.planned_time} • ${p.target_minutes}m</div>
        </div>
        <div style="display:flex; gap:6px;">
          <button type="button" class="btn ${p.completed ? 'btn-secondary' : 'btn-primary'} btn-sm" onclick="window.spTogglePlan('${p.id}')">${p.completed ? 'Done' : 'Complete'}</button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="window.spDeletePlan('${p.id}')"><i class="fa-solid fa-trash-can"></i></button>
        </div>
      </div>
    `).join('');
  }

  function renderMockTests(mocks) {
    const el = document.getElementById('sp-mocks-list');
    if (!el) return;
    if (!mocks.length) {
      el.innerHTML = '<div style="color:var(--text-muted); font-size:0.84rem;">No mock tests recorded yet.</div>';
      return;
    }
    el.innerHTML = mocks.map(m => `
      <div style="padding:12px 14px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
          <div style="font-weight:700; color:#fff;">${m.subject_name} ${m.unit_name ? `(${m.unit_name})` : ''} — <span style="color:${m.percentage >= 60 ? 'var(--success)' : 'var(--warning)'};">${m.obtained_marks}/${m.total_marks} (${m.percentage}%)</span></div>
          <div style="font-size:0.75rem; color:var(--text-muted);">${m.test_date} ${m.weak_topics ? `• Weak: ${m.weak_topics}` : ''}</div>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" onclick="window.spDeleteMock('${m.id}')"><i class="fa-solid fa-trash-can"></i></button>
      </div>
    `).join('');
  }

  function bindPlannerForms() {
    document.getElementById('sp-topic-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await api.post('/api/study/topics', {
        subject_name: document.getElementById('sp-topic-subject').value,
        unit_name: document.getElementById('sp-topic-unit').value,
        chapter_title: document.getElementById('sp-topic-title').value,
        difficulty: document.getElementById('sp-topic-diff').value,
        status: document.getElementById('sp-topic-status').value,
      });
      document.getElementById('sp-topic-title').value = '';
      showToast('Topic saved! Spaced revisions generated if marked Completed.', 'success');
      loadStudyPlannerAll();
    });

    document.getElementById('sp-plan-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await api.post('/api/study/plans', {
        subject_name: document.getElementById('sp-plan-subject').value,
        chapter_title: document.getElementById('sp-plan-chapter').value,
        planned_date: document.getElementById('sp-plan-date').value,
        planned_time: document.getElementById('sp-plan-time').value,
        target_minutes: parseInt(document.getElementById('sp-plan-mins').value || '60', 10),
      });
      document.getElementById('sp-plan-chapter').value = '';
      showToast('Study session scheduled!', 'success');
      loadStudyPlannerAll();
    });

    document.getElementById('sp-mock-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await api.post('/api/study/mock-tests', {
        subject_name: document.getElementById('sp-mock-subject').value,
        unit_name: document.getElementById('sp-mock-unit').value,
        test_date: document.getElementById('sp-mock-date').value,
        obtained_marks: parseFloat(document.getElementById('sp-mock-obt').value),
        total_marks: parseFloat(document.getElementById('sp-mock-tot').value || '100'),
        weak_topics: document.getElementById('sp-mock-weak').value,
      });
      e.target.reset();
      showToast('Mock test recorded!', 'success');
      loadStudyPlannerAll();
    });

    document.getElementById('sp-filter-subject')?.addEventListener('change', renderTopics);
    document.getElementById('sp-filter-search')?.addEventListener('input', renderTopics);

    document.getElementById('sp-auto-schedule-btn')?.addEventListener('click', async () => {
      const hrs = parseFloat(document.getElementById('sp-auto-hours')?.value || '3');
      const res = await api.post(`/api/study/plans/auto-schedule?daily_hours=${encodeURIComponent(hrs)}`);
      showToast(`Scheduled ${res.scheduled_count || 0} study topic(s) across upcoming days!`, 'success');
      loadStudyPlannerAll();
    });

    document.getElementById('sp-reset-plans-btn')?.addEventListener('click', async () => {
      if (!confirm('Reset all scheduled daily study plans? Your syllabus topics and revisions will be preserved.')) return;
      await api.post('/api/study/plans/reset');
      showToast('Scheduled study plans reset.', 'info');
      loadStudyPlannerAll();
    });
  }

  window.spCompleteTopic = async (id) => {
    await api.put(`/api/study/topics/${id}`, { status: 'Completed' });
    showToast('Topic marked learned — 5 spaced revisions scheduled!', 'success');
    loadStudyPlannerAll();
  };
  window.spDeleteTopic = async (id) => {
    if (!confirm('Delete this topic and its revisions?')) return;
    await api.delete(`/api/study/topics/${id}`);
    loadStudyPlannerAll();
  };
  window.spCompleteRevision = async (id) => {
    await api.patch(`/api/study/revisions/${id}/complete`);
    showToast('Revision completed & streak updated!', 'success');
    loadStudyPlannerAll();
  };
  window.spRescheduleRevision = async (id, curDate) => {
    const next = prompt('Reschedule revision to date (YYYY-MM-DD):', curDate);
    if (!next) return;
    await api.patch(`/api/study/revisions/${id}/reschedule`, { due_date: next });
    showToast('Revision rescheduled!', 'success');
    loadStudyPlannerAll();
  };
  window.spAcceptSuggestion = async (subject, chapter, mins) => {
    const todayStr = new Date().toISOString().split('T')[0];
    await api.post('/api/study/plans', { subject_name: subject, chapter_title: chapter, planned_date: todayStr, target_minutes: mins });
    await api.post('/api/tasks', { title: chapter, task_date: todayStr, priority: 'High', category: subject });
    showToast('Added to Daily Study Plan & Tasks!', 'success');
    loadStudyPlannerAll();
  };
  window.spTogglePlan = async (id) => {
    await api.patch(`/api/study/plans/${id}/toggle`);
    loadStudyPlannerAll();
  };
  window.spDeletePlan = async (id) => {
    if (!confirm('Delete this scheduled study plan?')) return;
    await api.delete(`/api/study/plans/${id}`);
    loadStudyPlannerAll();
  };
  window.spDeleteMock = async (id) => {
    if (!confirm('Delete this mock test record?')) return;
    await api.delete(`/api/study/mock-tests/${id}`);
    loadStudyPlannerAll();
  };

  // Custom Subject & Syllabus Builder in Study Mode
  document.getElementById('sp-open-custom-subject-btn')?.addEventListener('click', () => window.spOpenCustomSubjectModal());
  document.getElementById('sp-cs-modal-close')?.addEventListener('click', () => document.getElementById('sp-custom-subject-modal')?.classList.remove('active'));
  document.getElementById('sp-cs-cancel-btn')?.addEventListener('click', () => document.getElementById('sp-custom-subject-modal')?.classList.remove('active'));
  document.getElementById('sp-cs-add-unit-btn')?.addEventListener('click', () => spAddCustomUnitRow());
  document.getElementById('sp-cs-form')?.addEventListener('submit', spHandleSaveCustomSubject);

  window.spOpenCustomSubjectModal = async (existingSubjectName = '') => {
    const modal = document.getElementById('sp-custom-subject-modal');
    const form = document.getElementById('sp-cs-form');
    if (!modal || !form) return;
    form.reset();

    document.getElementById('sp-cs-prev-name').value = existingSubjectName || '';
    document.getElementById('sp-cs-name').value = existingSubjectName || '';
    const titleEl = document.getElementById('sp-cs-modal-title');
    if (titleEl) {
      titleEl.innerHTML = existingSubjectName
        ? `<i class="fa-solid fa-pen-to-square" style="color: var(--cyan-400);"></i> Edit Syllabus: ${existingSubjectName}`
        : `<i class="fa-solid fa-wand-magic-sparkles" style="color: var(--cyan-400);"></i> Custom Subject &amp; Syllabus`;
    }

    const examSel = document.getElementById('sp-cs-exam-select');
    if (examSel) {
      examSel.innerHTML = '<option value="">Create / Update Standalone Exam Record</option>' +
        examSubjects.map(ex => `<option value="${ex.id}">${ex.subject_name} (${ex.exam_date})</option>`).join('');
      const match = subjectProgressCache.find(s => s.subject_name.toLowerCase() === (existingSubjectName || '').toLowerCase());
      if (match?.linked_exam_id) examSel.value = match.linked_exam_id;
      if (match?.exam_date) document.getElementById('sp-cs-exam-date').value = match.exam_date;
    }
    if (!existingSubjectName) {
      document.getElementById('sp-cs-exam-date').value = new Date(Date.now() + 7 * 86400000).toISOString().split('T')[0];
    }

    const builder = document.getElementById('sp-cs-units-builder');
    builder.innerHTML = '';
    if (existingSubjectName) {
      const existingTopics = allTopicsCache.filter(t => t.subject_name.toLowerCase() === existingSubjectName.toLowerCase());
      const byUnit = {};
      existingTopics.forEach(t => {
        const un = t.unit_name || 'Unit 1';
        if (!byUnit[un]) byUnit[un] = [];
        byUnit[un].push({ chapter_title: t.chapter_title, difficulty: t.difficulty || 'Medium' });
      });
      const entries = Object.entries(byUnit);
      if (entries.length) {
        entries.forEach(([un, tlist]) => spAddCustomUnitRow(un, tlist));
      } else {
        spAddCustomUnitRow('Unit 1', [{ chapter_title: '', difficulty: 'Medium' }]);
      }
    } else {
      spAddCustomUnitRow('Unit 1', [{ chapter_title: '', difficulty: 'Medium' }]);
    }

    modal.classList.add('active');
  };

  function spAddCustomUnitRow(unitName = '', topicsList = []) {
    const builder = document.getElementById('sp-cs-units-builder');
    if (!builder) return;
    const idx = builder.children.length + 1;
    const div = document.createElement('div');
    div.className = 'sp-cs-unit-block';
    div.style.cssText = 'padding:10px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.1); display:flex; flex-direction:column; gap:8px;';
    div.innerHTML = `
      <div style="display:flex; gap:8px; align-items:center;">
        <input type="text" class="form-input sp-cs-unit-name" placeholder="Unit ${idx}: Title" value="${(unitName || `Unit ${idx}`).replace(/"/g, '&quot;')}" required style="flex:1;">
        <button type="button" class="btn btn-secondary btn-sm sp-cs-add-topic">+ Topic</button>
        <button type="button" class="btn btn-secondary btn-sm sp-cs-remove-unit" style="color:#F87171;">&times;</button>
      </div>
      <div class="sp-cs-topics-list" style="display:flex; flex-direction:column; gap:6px; padding-left:10px;"></div>
    `;
    builder.appendChild(div);
    const topicsWrap = div.querySelector('.sp-cs-topics-list');
    const items = topicsList.length ? topicsList : [{ chapter_title: '', difficulty: 'Medium' }];
    items.forEach(tp => spAddCustomTopicRow(topicsWrap, tp.chapter_title || '', tp.difficulty || 'Medium'));
    div.querySelector('.sp-cs-add-topic').addEventListener('click', () => spAddCustomTopicRow(topicsWrap));
    div.querySelector('.sp-cs-remove-unit').addEventListener('click', () => div.remove());
  }

  function spAddCustomTopicRow(container, title = '', difficulty = 'Medium') {
    const row = document.createElement('div');
    row.className = 'sp-cs-topic-row';
    row.style.cssText = 'display:flex; gap:6px; align-items:center;';
    row.innerHTML = `
      <input type="text" class="form-input sp-cs-topic-title" placeholder="Chapter / Topic title" value="${(title || '').replace(/"/g, '&quot;')}" required style="flex:1;">
      <select class="form-select sp-cs-topic-diff" style="width:110px;">
        <option value="Easy" ${difficulty === 'Easy' ? 'selected' : ''}>Easy</option>
        <option value="Medium" ${difficulty === 'Medium' ? 'selected' : ''}>Medium</option>
        <option value="Hard" ${difficulty === 'Hard' ? 'selected' : ''}>Hard</option>
      </select>
      <button type="button" class="btn btn-secondary btn-sm sp-cs-remove-topic" style="color:#F87171;">&times;</button>
    `;
    row.querySelector('.sp-cs-remove-topic').addEventListener('click', () => row.remove());
    container.appendChild(row);
  }

  async function spHandleSaveCustomSubject(e, allowDuplicate = false) {
    if (e && e.preventDefault) e.preventDefault();
    const subjectName = document.getElementById('sp-cs-name').value.trim();
    const examDate = document.getElementById('sp-cs-exam-date').value || null;
    const prevName = document.getElementById('sp-cs-prev-name').value.trim() || null;
    const linkExamId = document.getElementById('sp-cs-exam-select').value || null;

    const units = [];
    document.querySelectorAll('#sp-cs-units-builder .sp-cs-unit-block').forEach(uEl => {
      const uname = uEl.querySelector('.sp-cs-unit-name')?.value.trim();
      if (!uname) return;
      const topics = [];
      uEl.querySelectorAll('.sp-cs-topic-row').forEach(tEl => {
        const title = tEl.querySelector('.sp-cs-topic-title')?.value.trim();
        const diff = tEl.querySelector('.sp-cs-topic-diff')?.value || 'Medium';
        if (title) topics.push({ chapter_title: title, difficulty: diff });
      });
      units.push({ unit_name: uname, topics });
    });

    const res = await fetch('/api/study/custom-subject', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        subject_name: subjectName,
        exam_date: examDate,
        link_exam_id: linkExamId,
        previous_subject_name: prevName,
        allow_duplicate: allowDuplicate,
        units,
      })
    });
    if (res.status === 409) {
      const conflict = await res.json();
      if (confirm(`${conflict.detail}\n\nLink "${subjectName}" to both exams anyway?`)) {
        return spHandleSaveCustomSubject(null, true);
      }
      return;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || 'Failed to save custom subject', 'error');
      return;
    }
    document.getElementById('sp-custom-subject-modal')?.classList.remove('active');
    showToast(`Saved "${subjectName}" & synced across Study Mode, Planner & Calendar!`, 'success');
    await loadStudyPlannerAll();
    if (typeof loadStudySubjects === 'function') loadStudySubjects();
  }
})();
