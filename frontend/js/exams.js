/**
 * AIRA — Semester Exam Planner & Readiness Controller
 */
(function () {
  let subjectsCache = [];
  let examFilterMode = 'all';
  let examSearchQuery = '';

  document.addEventListener('DOMContentLoaded', () => {
    bindEvents();
    refreshAll();
    window.addEventListener('aira:realtime', (e) => {
      const tbl = e?.detail?.table;
      if (!tbl || tbl === 'exam_subjects' || e?.detail?.reconnected) {
        refreshAll();
      }
    });
  });

  async function refreshAll() {
    await Promise.all([
      loadOverview(),
      loadSubjects(),
      loadPlanner(),
      loadHeatmap()
    ]);
  }

  function bindEvents() {
    // Add Subject Modal
    const addSubjBtn = document.getElementById('btn-add-subject');
    const subjModal = document.getElementById('subject-modal-overlay');
    const subjForm = document.getElementById('subject-form');
    document.getElementById('subj-modal-close')?.addEventListener('click', () => subjModal.classList.remove('active'));
    document.getElementById('subj-modal-cancel')?.addEventListener('click', () => subjModal.classList.remove('active'));
    addSubjBtn?.addEventListener('click', () => {
      subjForm.reset();
      const editId = document.getElementById('ex-edit-id');
      if (editId) editId.value = '';
      setText('ex-modal-title', 'ADD SEMESTER EXAM SUBJECT');
      const unitsInput = document.getElementById('ex-units-count');
      if (unitsInput) unitsInput.disabled = false;
      const d = new Date();
      d.setDate(d.getDate() + 5);
      document.getElementById('ex-date').value = d.toISOString().split('T')[0];
      subjModal.classList.add('active');
    });
    subjForm?.addEventListener('submit', handleCreateSubject);

    document.getElementById('ex-search-input')?.addEventListener('input', (e) => {
      examSearchQuery = (e.target.value || '').trim().toLowerCase();
      renderSubjectsAndTimetable();
    });

    document.querySelectorAll('.ex-filter-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.ex-filter-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        examFilterMode = btn.getAttribute('data-ex-filter') || 'all';
        renderSubjectsAndTimetable();
      });
    });

    // Log Study Hours Modal
    const logBtn = document.getElementById('btn-log-hours');
    const logModal = document.getElementById('log-modal-overlay');
    const logForm = document.getElementById('log-form');
    document.getElementById('log-modal-close')?.addEventListener('click', () => logModal.classList.remove('active'));
    document.getElementById('log-modal-cancel')?.addEventListener('click', () => logModal.classList.remove('active'));
    logBtn?.addEventListener('click', () => {
      populateSubjectDropdown();
      document.getElementById('log-date').value = new Date().toISOString().split('T')[0];
      logModal.classList.add('active');
    });
    logForm?.addEventListener('submit', handleLogHours);

    // Auto-Generate Plan
    document.getElementById('btn-auto-plan')?.addEventListener('click', async () => {
      const res = await fetch('/api/exams/planner/auto-generate', { method: 'POST' });
      const data = await res.json();
      if (window.showToast) window.showToast(`Auto-scheduled ${data.scheduled_units} units before exams!`, 'success');
      refreshAll();
    });

    // Shift Missed to Today
    document.getElementById('btn-shift-missed')?.addEventListener('click', async () => {
      const res = await fetch('/api/exams/planner/shift-missed', { method: 'POST' });
      const data = await res.json();
      if (window.showToast) window.showToast(`Moved ${data.moved_count} missed unit(s) to today.`, 'info');
      refreshAll();
    });
  }

  async function loadOverview() {
    try {
      const res = await fetch('/api/exams/overview');
      const data = await res.json();

      if (data.nearest_exam) {
        const d = data.nearest_exam.days_left;
        const dText = d === 0 ? 'TODAY!' : (d === 1 ? '1 DAY' : `${d} DAYS`);
        setText('kpi-nearest-days', dText);
        setText('kpi-nearest-subj', `${data.nearest_exam.subject_name} (${data.nearest_exam.exam_date})`);
      } else {
        setText('kpi-nearest-days', '--');
        setText('kpi-nearest-subj', 'No upcoming exams');
      }

      setText('kpi-readiness', `${data.overall_readiness}%`);
      setText('kpi-subjects-count', `${data.total_subjects} Active Subjects`);

      setText('kpi-streak', `${data.streak.current_streak} DAYS`);
      setText('kpi-best-streak', `Best: ${data.streak.best_streak} Days`);

      setText('kpi-hours', `${data.total_hours_logged}h`);

      // Week dots
      const weekWrap = document.getElementById('ex-week-row');
      if (weekWrap && data.streak.week_activity) {
        weekWrap.innerHTML = data.streak.week_activity.map(w => `
          <div class="ex-week-col">
            <span>${w.day}</span>
            <div class="ex-week-dot ${w.active ? 'active' : ''} ${w.is_today ? 'is-today' : ''}" title="${w.date}">
              <i class="fa-solid fa-check"></i>
            </div>
          </div>
        `).join('');
      }

      // Insight
      const insightEl = document.getElementById('ex-insight-body');
      if (insightEl && data.insight) {
        insightEl.innerHTML = `
          <p style="margin: 0 0 10px 0; color: var(--text-primary); font-weight: 600;">${escapeHtml(data.insight.summary)}</p>
          <div style="padding: 10px 14px; background: rgba(34, 211, 238, 0.08); border-left: 3px solid var(--cyan-400); border-radius: 6px; color: var(--cyan-300); font-size: 0.85rem;">
            <i class="fa-solid fa-lightbulb"></i> ${escapeHtml(data.insight.recommendation)}
          </div>
        `;
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function loadSubjects() {
    try {
      const res = await fetch('/api/exams/subjects');
      subjectsCache = await res.json();
      renderSubjectsAndTimetable();
    } catch (err) {
      console.error(err);
    }
  }

  function renderSubjectsAndTimetable() {
    const grid = document.getElementById('ex-subjects-grid');
    if (!grid) return;

    const filtered = subjectsCache.filter(s => {
      if (examFilterMode === 'upcoming' && s.days_left < 0) return false;
      if (examFilterMode === 'past' && s.days_left >= 0) return false;
      if (examSearchQuery) {
        const hay = `${s.subject_name || ''} ${s.subject_code || ''}`.toLowerCase();
        if (!hay.includes(examSearchQuery)) return false;
      }
      return true;
    });

    const tb = document.getElementById('ex-timetable-body');
    if (tb) {
      if (!filtered.length) {
        tb.innerHTML = '<tr><td colspan="7" style="padding: 16px 8px; color: var(--text-muted);">No matching exams found.</td></tr>';
      } else {
        const nextUpcoming = subjectsCache.find(x => x.days_left >= 0);
        tb.innerHTML = filtered.map(s => {
          const isNext = nextUpcoming && nextUpcoming.id === s.id;
          const cdTxt = s.days_left < 0 ? 'Completed' : (s.days_left === 0 ? 'TODAY' : `${s.days_left}d left`);
          const statusColor = s.prep_status === 'Completed' ? 'var(--success)' : (s.prep_status === 'In Progress' ? 'var(--cyan-400)' : 'var(--text-muted)');
          return `
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.05); ${isNext ? 'background: rgba(34,211,238,0.06);' : ''}">
              <td style="padding: 10px 8px; font-family: 'JetBrains Mono', monospace;">${s.exam_date}</td>
              <td style="padding: 10px 8px;">${s.exam_time || '10:00'}</td>
              <td style="padding: 10px 8px; font-weight: 700; color: #fff;">
                ${escapeHtml(s.subject_name)}
                ${isNext ? '<span style="margin-left:6px; font-size:0.68rem; padding:2px 6px; border-radius:999px; background:rgba(34,211,238,0.18); color:var(--cyan-400);">NEXT</span>' : ''}
              </td>
              <td style="padding: 10px 8px; color: ${s.days_left <= 3 && s.days_left >= 0 ? '#F472B6' : 'var(--cyan-400)'}; font-weight:600;">${cdTxt}</td>
              <td style="padding: 10px 8px;">${s.readiness_pct}% (${s.completed_units}/${s.total_units})</td>
              <td style="padding: 10px 8px;"><span style="color:${statusColor}; font-weight:600;">${escapeHtml(s.prep_status || 'Not Started')}</span></td>
              <td style="padding: 10px 8px; white-space: nowrap;">
                <button class="btn btn-secondary btn-sm" onclick="window.openEditExamModal('${s.id}')" title="Edit Exam" style="padding:4px 8px;"><i class="fa-solid fa-pen"></i></button>
                <button class="btn btn-secondary btn-sm" onclick="window.deleteExamSubject('${s.id}')" title="Delete Exam" style="padding:4px 8px;"><i class="fa-solid fa-trash-can"></i></button>
              </td>
            </tr>
          `;
        }).join('');
      }
    }

    if (filtered.length === 0) {
      grid.innerHTML = `<div class="ex-card" style="grid-column: 1/-1; text-align: center; color: var(--text-dim); padding: 40px;">No semester subjects match your filter. Click "+ Add Subject" to add one!</div>`;
      return;
    }

      grid.innerHTML = filtered.map(s => {
        const cdClass = s.days_left <= 3 ? 'cd-urgent' : (s.days_left <= 7 ? 'cd-soon' : 'cd-safe');
        const cdText = s.days_left < 0 ? 'Completed' : (s.days_left === 0 ? 'EXAM TODAY' : `${s.days_left} Days Left`);

        const unitsHtml = s.units.map(u => `
          <div class="ex-unit-row">
            <span class="ex-unit-name">${escapeHtml(u.unit_name)}</span>
            ${u.planned_date ? `<span class="ex-unit-date">${u.planned_date}</span>` : ''}
            <div class="ex-stage-pills">
              <button class="ex-stage-btn ${u.reading_done ? 'done-read' : ''}" onclick="window.toggleUnitStage('${u.id}', 'reading_done', ${u.reading_done})">
                ${u.reading_done ? '✓ ' : ''}Read
              </button>
              <button class="ex-stage-btn ${u.revision_done ? 'done-rev' : ''}" onclick="window.toggleUnitStage('${u.id}', 'revision_done', ${u.revision_done})">
                ${u.revision_done ? '✓ ' : ''}Revise
              </button>
              <button class="ex-stage-btn ${u.pyq_done ? 'done-pyq' : ''}" onclick="window.toggleUnitStage('${u.id}', 'pyq_done', ${u.pyq_done})">
                ${u.pyq_done ? '✓ ' : ''}PYQ
              </button>
            </div>
          </div>
        `).join('');

        const pyqsHtml = s.pyqs.map(p => `
          <button class="ex-pyq-chip ${p.solved ? 'solved' : ''}" onclick="window.toggleExamPyq('${p.id}')">
            ${p.solved ? '<i class="fa-solid fa-check"></i> ' : ''}${escapeHtml(p.paper_label)}
          </button>
        `).join('');

        return `
          <div class="ex-subject-card" style="border-top: 3px solid ${s.color || '#8B5CF6'};">
            <div class="ex-subj-top">
              <div>
                <h3 class="ex-subj-name">${escapeHtml(s.subject_name)} ${s.subject_code ? `<span style="font-size: 0.78rem; color: var(--purple-300); font-weight: 600;">(${escapeHtml(s.subject_code)})</span>` : ''}</h3>
                <div class="ex-subj-meta">
                  <span><i class="fa-regular fa-calendar"></i> ${s.exam_date} at ${s.exam_time}</span>
                  <span><i class="fa-regular fa-clock"></i> ${s.studied_hours} / ${s.target_hours} hrs</span>
                  <span><i class="fa-solid fa-flag"></i> ${s.priority}</span>
                </div>
              </div>
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                <span class="ex-countdown-pill ${cdClass}">${cdText}</span>
                <button class="btn btn-secondary btn-sm" onclick="window.openEditExamModal('${s.id}')" title="Edit Exam" style="padding: 5px 8px;">
                  <i class="fa-solid fa-pen"></i>
                </button>
                <button class="btn btn-secondary btn-sm" onclick="window.createStudyTaskForSubject('${s.id}')" title="Create Study Task in Tasks" style="padding: 5px 8px;">
                  <i class="fa-solid fa-list-check"></i>
                </button>
                <button class="btn btn-secondary btn-sm" onclick="window.deleteExamSubject('${s.id}')" title="Delete Subject" style="padding: 5px 8px;">
                  <i class="fa-solid fa-trash-can"></i>
                </button>
              </div>
            </div>

            <div class="ex-readiness-wrap">
              <div class="ex-readiness-meta">
                <span style="color: var(--text-muted);">Exam Readiness (${s.completed_units}/${s.total_units} Units Read)</span>
                <span style="color: var(--cyan-400);">${s.readiness_pct}%</span>
              </div>
              <div class="ex-bar-track">
                <div class="ex-bar-fill" style="width: ${s.readiness_pct}%; background: linear-gradient(90deg, ${s.color || '#8B5CF6'}, #22D3EE);"></div>
              </div>
            </div>

            <div class="ex-units-list">${unitsHtml}</div>

            <div style="display: flex; gap: 8px;">
              <input type="text" id="new-unit-${s.id}" class="lc-input" placeholder="Add unit/topic..." style="flex: 1; padding: 7px 10px; font-size: 0.8rem;">
              <button class="btn btn-secondary btn-sm" onclick="window.addExamUnit('${s.id}')">+ Unit</button>
            </div>

            <div>
              <div style="font-size: 0.72rem; font-weight: 700; color: var(--text-dim); text-transform: uppercase; margin-bottom: 6px;">Past Year Papers (PYQs)</div>
              <div class="ex-pyq-row">
                ${pyqsHtml}
                <button class="ex-pyq-chip" onclick="window.promptAddPyq('${s.id}')" style="border-style: dashed;">+ Add PYQ</button>
              </div>
            </div>

            ${s.cheat_sheet ? `<div class="ex-cheat-box"><strong style="color: var(--purple-300); font-size: 0.72rem; text-transform: uppercase;">Quick Formula / Notes:</strong><br>${escapeHtml(s.cheat_sheet)}</div>` : ''}
            <div style="display: flex; gap: 8px; margin-top: 6px;">
              <button class="btn btn-secondary btn-sm" onclick="window.editSubjectNotes('${s.id}')" style="flex: 1;">
                <i class="fa-regular fa-note-sticky"></i> ${s.cheat_sheet ? 'Edit Notes' : 'Add Notes'}
              </button>
              <span style="font-size: 0.75rem; align-self: center; color: var(--text-muted);">Status: <strong style="color: var(--cyan-400);">${escapeHtml(s.prep_status || 'Not Started')}</strong></span>
            </div>
          </div>
        `;
      }).join('');
  }

  async function loadPlanner() {
    try {
      const res = await fetch('/api/exams/planner');
      const data = await res.json();

      const todayEl = document.getElementById('ex-planner-today');
      const upcomingEl = document.getElementById('ex-planner-upcoming');
      const shiftBtn = document.getElementById('btn-shift-missed');

      if (shiftBtn) {
        shiftBtn.style.display = data.overdue.length > 0 ? 'inline-flex' : 'none';
        shiftBtn.innerHTML = `<i class="fa-solid fa-forward-step"></i> Shift ${data.overdue.length} Missed to Today`;
      }

      if (todayEl) {
        let html = '';
        if (data.overdue.length > 0) {
          html += data.overdue.map(u => `
            <div class="ex-plan-item overdue">
              <div>
                <div style="font-size: 0.85rem; font-weight: 700; color: #F472B6;">[OVERDUE: ${u.planned_date}] ${escapeHtml(u.subject_name)}</div>
                <div style="font-size: 0.8rem; color: var(--text-secondary);">${escapeHtml(u.unit_name)}</div>
              </div>
              <button class="ex-stage-btn ${u.reading_done ? 'done-read' : ''}" onclick="window.toggleUnitStage('${u.id}', 'reading_done', ${u.reading_done})">Mark Read</button>
            </div>
          `).join('');
        }
        if (data.today.length > 0) {
          html += data.today.map(u => `
            <div class="ex-plan-item">
              <div>
                <div style="font-size: 0.85rem; font-weight: 700; color: var(--cyan-400);">${escapeHtml(u.subject_name)}</div>
                <div style="font-size: 0.8rem; color: var(--text-primary);">${escapeHtml(u.unit_name)}</div>
              </div>
              <div class="ex-stage-pills">
                <button class="ex-stage-btn ${u.reading_done ? 'done-read' : ''}" onclick="window.toggleUnitStage('${u.id}', 'reading_done', ${u.reading_done})">Read</button>
                <button class="ex-stage-btn ${u.revision_done ? 'done-rev' : ''}" onclick="window.toggleUnitStage('${u.id}', 'revision_done', ${u.revision_done})">Revise</button>
              </div>
            </div>
          `).join('');
        } else if (data.overdue.length === 0) {
          html = `
            <div style="padding: 18px 14px; border-radius: 12px; background: rgba(255,255,255,0.02); border: 1px dashed var(--border); text-align: center;">
              <div style="font-weight: 700; color: var(--text-primary); margin-bottom: 4px;">No study tasks scheduled for today</div>
              <div style="font-size: 0.82rem; color: var(--text-muted); margin-bottom: 12px;">Distribute pending syllabus units automatically before each exam date.</div>
              <button type="button" class="btn btn-primary btn-sm" onclick="document.getElementById('btn-auto-plan')?.click()">
                <i class="fa-solid fa-wand-magic-sparkles"></i> Auto-Plan Schedule
              </button>
            </div>`;
        }
        todayEl.innerHTML = html;
      }

      if (upcomingEl) {
        if (!data.upcoming || data.upcoming.length === 0) {
          upcomingEl.innerHTML = `<div style="color: var(--text-dim); font-size: 0.85rem;">No upcoming planned dates yet.</div>`;
        } else {
          upcomingEl.innerHTML = data.upcoming.slice(0, 6).map(dayGroup => `
            <div style="margin-bottom: 12px;">
              <div style="font-size: 0.75rem; font-weight: 800; color: var(--purple-300); margin-bottom: 6px; text-transform: uppercase;">${dayGroup.date}</div>
              ${dayGroup.units.map(u => `
                <div class="ex-plan-item" style="margin-bottom: 6px; padding: 8px 12px;">
                  <span style="font-size: 0.82rem; color: var(--text-primary);"><strong>${escapeHtml(u.subject_name)}</strong>: ${escapeHtml(u.unit_name)}</span>
                  <span style="font-size: 0.72rem; color: var(--text-dim);">Exam: ${u.exam_date}</span>
                </div>
              `).join('')}
            </div>
          `).join('');
        }
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function loadHeatmap() {
    try {
      const res = await fetch('/api/exams/heatmap?days=90');
      const cells = await res.json();
      const grid = document.getElementById('ex-heatmap-grid');
      if (!grid) return;
      grid.innerHTML = cells.map(c => `
        <div class="ex-heat-cell" data-level="${c.level}" title="${c.formatted_date}: ${c.hours} hrs studied"></div>
      `).join('');
    } catch (err) {
      console.error(err);
    }
  }

  window.openEditExamModal = function (subjectId) {
    const subj = subjectsCache.find(s => s.id === subjectId);
    if (!subj) return;
    document.getElementById('ex-edit-id').value = subj.id;
    setText('ex-modal-title', `EDIT EXAM: ${subj.subject_name}`);
    document.getElementById('ex-name').value = subj.subject_name || '';
    document.getElementById('ex-code').value = subj.subject_code || '';
    document.getElementById('ex-date').value = subj.exam_date || '';
    document.getElementById('ex-time').value = subj.exam_time || '10:00';
    document.getElementById('ex-prio').value = subj.priority || 'High';
    document.getElementById('ex-hours').value = subj.target_hours || 15;
    const unitsInput = document.getElementById('ex-units-count');
    if (unitsInput) {
      unitsInput.value = subj.total_units || 5;
      unitsInput.disabled = true;
    }
    document.getElementById('ex-cheat').value = subj.cheat_sheet || '';
    document.getElementById('subject-modal-overlay').classList.add('active');
  };

  async function handleCreateSubject(e) {
    e.preventDefault();
    const editId = document.getElementById('ex-edit-id')?.value || '';
    const payload = {
      subject_name: document.getElementById('ex-name').value.trim(),
      subject_code: document.getElementById('ex-code').value.trim(),
      exam_date: document.getElementById('ex-date').value,
      exam_time: document.getElementById('ex-time').value || '10:00',
      priority: document.getElementById('ex-prio').value,
      target_hours: parseFloat(document.getElementById('ex-hours').value || '15'),
      cheat_sheet: document.getElementById('ex-cheat').value.trim()
    };
    if (!editId) {
      payload.num_units = parseInt(document.getElementById('ex-units-count').value || '5', 10);
    }

    const url = editId ? `/api/exams/subjects/${editId}` : '/api/exams/subjects';
    const method = editId ? 'PUT' : 'POST';
    const res = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      document.getElementById('subject-modal-overlay').classList.remove('active');
      if (window.showToast) window.showToast(editId ? 'Exam updated!' : 'Exam subject added!', 'success');
      refreshAll();
    } else {
      let msg = 'Failed to save exam.';
      try {
        const err = await res.json();
        if (err && err.detail) msg = err.detail;
      } catch (_) {}
      if (window.showToast) window.showToast(msg, 'error');
    }
  }

  async function handleLogHours(e) {
    e.preventDefault();
    const payload = {
      subject_id: document.getElementById('log-subject').value,
      hours: parseFloat(document.getElementById('log-hours').value),
      log_date: document.getElementById('log-date').value,
      notes: document.getElementById('log-notes').value.trim()
    };
    const res = await fetch('/api/exams/logs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      document.getElementById('log-modal-overlay').classList.remove('active');
      if (window.showToast) window.showToast('Study hours logged & streak updated!', 'success');
      refreshAll();
    }
  }

  function populateSubjectDropdown() {
    const sel = document.getElementById('log-subject');
    if (!sel) return;
    sel.innerHTML = subjectsCache.map(s => `<option value="${s.id}">${escapeHtml(s.subject_name)}</option>`).join('');
  }

  window.toggleUnitStage = async function (unitId, field, currentVal) {
    const newVal = currentVal ? 0 : 1;
    await fetch(`/api/exams/units/${unitId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ [field]: newVal })
    });
    refreshAll();
  };

  window.addExamUnit = async function (subjectId) {
    const inp = document.getElementById(`new-unit-${subjectId}`);
    if (!inp || !inp.value.trim()) return;
    await fetch(`/api/exams/subjects/${subjectId}/units`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ unit_name: inp.value.trim() })
    });
    inp.value = '';
    refreshAll();
  };

  window.toggleExamPyq = async function (pyqId) {
    await fetch(`/api/exams/pyqs/${pyqId}/toggle`, { method: 'PATCH' });
    refreshAll();
  };

  window.promptAddPyq = async function (subjectId) {
    const label = prompt('Enter PYQ Paper Name (e.g. 2025 End-Sem Paper):');
    if (!label || !label.trim()) return;
    await fetch(`/api/exams/subjects/${subjectId}/pyqs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paper_label: label.trim() })
    });
    refreshAll();
  };

  window.deleteExamSubject = async function (subjectId) {
    if (!confirm('Delete this exam subject and all its units?')) return;
    await fetch(`/api/exams/subjects/${subjectId}`, { method: 'DELETE' });
    refreshAll();
  };

  window.createStudyTaskForSubject = async function (subjectId) {
    const subj = subjectsCache.find(s => s.id === subjectId);
    if (!subj) return;
    const pendingUnit = (subj.units || []).find(u => !u.reading_done);
    const defaultTitle = pendingUnit ? `Study ${subj.subject_name}: ${pendingUnit.unit_name}` : `Revise ${subj.subject_name} for Exam`;
    const title = prompt(`Create study task for ${subj.subject_name}:`, defaultTitle);
    if (!title || !title.trim()) return;
    const todayStr = new Date().toISOString().split('T')[0];
    await api.post('/api/tasks', {
      title: title.trim(),
      task_date: todayStr,
      priority: subj.days_left <= 3 ? 'Urgent' : 'High',
      category: 'Study',
      notes: `Exam: ${subj.subject_name} (${subj.exam_date})`
    });
    if (window.showToast) window.showToast('Study task added to Tasks & Study Mode!', 'success');
  };

  window.editSubjectNotes = async function (subjectId) {
    const subj = subjectsCache.find(s => s.id === subjectId);
    if (!subj) return;
    const updated = prompt(`Personal notes / key formulas for ${subj.subject_name}:`, subj.cheat_sheet || '');
    if (updated === null) return;
    await fetch(`/api/exams/subjects/${subjectId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cheat_sheet: updated })
    });
    if (window.showToast) window.showToast('Subject notes saved!', 'success');
    refreshAll();
  };

  function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
})();
