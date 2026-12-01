// AIRA — Practical Examination Preparation Controller
(function () {
  let overviewCache = null;

  document.addEventListener('DOMContentLoaded', () => {
    const todayStr = new Date().toISOString().split('T')[0];
    const chkDate = document.getElementById('pr-checklist-date');
    if (chkDate) chkDate.value = todayStr;
    const exDate = document.getElementById('pr-ex-date');
    if (exDate) exDate.value = '2026-12-14';

    bindEvents();
    loadPracticalsAll();
    window.addEventListener('aira:realtime', (e) => {
      const tbl = e?.detail?.table;
      if (!tbl || tbl === 'practical_exams' || tbl === 'practical_experiments' || e?.detail?.reconnected) {
        loadPracticalsAll();
      }
    });
  });

  function bindEvents() {
    const examModal = document.getElementById('pr-exam-modal');
    const expModal = document.getElementById('pr-exp-modal');
    document.getElementById('btn-add-practical-exam')?.addEventListener('click', () => examModal?.classList.add('active'));
    document.getElementById('pr-exam-close')?.addEventListener('click', () => examModal?.classList.remove('active'));
    document.getElementById('pr-exam-cancel')?.addEventListener('click', () => examModal?.classList.remove('active'));

    document.getElementById('btn-add-experiment')?.addEventListener('click', () => openExperimentModal());
    document.getElementById('pr-exp-close')?.addEventListener('click', () => expModal?.classList.remove('active'));
    document.getElementById('pr-exp-cancel')?.addEventListener('click', () => expModal?.classList.remove('active'));

    document.getElementById('pr-checklist-date')?.addEventListener('change', (e) => loadChecklist(e.target.value));
    document.getElementById('pr-filter-subject')?.addEventListener('change', () => renderExperiments());

    document.getElementById('pr-exam-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await api.post('/api/practicals/exams', {
        subject_name: document.getElementById('pr-ex-subject').value,
        exam_date: document.getElementById('pr-ex-date').value,
        exam_time: document.getElementById('pr-ex-time').value,
        notes: document.getElementById('pr-ex-notes').value,
      });
      e.target.reset();
      examModal?.classList.remove('active');
      if (typeof showToast === 'function') showToast('Practical exam added & synced to Calendar!', 'success');
      loadPracticalsAll();
    });

    document.getElementById('pr-exp-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const id = document.getElementById('pr-exp-id').value;
      const payload = {
        subject_name: document.getElementById('pr-exp-subj').value,
        experiment_number: document.getElementById('pr-exp-num').value,
        experiment_name: document.getElementById('pr-exp-name').value,
        status: document.getElementById('pr-exp-status').value,
        exam_date: document.getElementById('pr-exp-date').value || null,
        aim: document.getElementById('pr-exp-aim').value,
        requirements: document.getElementById('pr-exp-req').value,
        theory: document.getElementById('pr-exp-theory').value,
        algorithm: document.getElementById('pr-exp-algo').value,
        program_code: document.getElementById('pr-exp-code').value,
        expected_output: document.getElementById('pr-exp-out').value,
        result_text: document.getElementById('pr-exp-res').value,
        viva_questions: document.getElementById('pr-exp-viva').value,
      };
      if (id) {
        await api.put(`/api/practicals/experiments/${id}`, payload);
      } else {
        await api.post('/api/practicals/experiments', payload);
      }
      expModal?.classList.remove('active');
      if (typeof showToast === 'function') showToast('Practical experiment saved!', 'success');
      loadPracticalsAll();
    });
  }

  async function loadPracticalsAll() {
    try {
      overviewCache = await api.get('/api/practicals/overview');
      document.getElementById('pr-completed-count').textContent = `${overviewCache.completed_experiments} / ${overviewCache.total_experiments}`;
      document.getElementById('pr-prep-pct').textContent = `${overviewCache.preparation_pct}% Ready`;
      document.getElementById('pr-pending-count').textContent = overviewCache.pending_experiments;
      document.getElementById('pr-exams-count').textContent = (overviewCache.exams || []).length;

      renderPracticalExams(overviewCache.exams || []);
      populateSubjectFilter(overviewCache.experiments || []);
      renderExperiments();
      const d = document.getElementById('pr-checklist-date')?.value || new Date().toISOString().split('T')[0];
      loadChecklist(d);
    } catch (err) {
      console.error('Failed to load practicals:', err);
    }
  }

  function renderPracticalExams(exams) {
    const wrap = document.getElementById('pr-exams-list');
    if (!wrap) return;
    if (!exams.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">No practical exam dates added yet. Click "Add Practical Exam" to enter your official timetable.</div>';
      return;
    }
    wrap.innerHTML = exams.map(ex => `
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.28);">
        <div>
          <strong style="color:#F8FAFC;">${esc(ex.subject_name)}</strong>
          <div style="font-size:0.78rem; color:#FCD34D;">${ex.exam_date} at ${ex.exam_time || '10:00'} ${ex.notes ? `• ${esc(ex.notes)}` : ''}</div>
        </div>
        <button type="button" class="action-btn" onclick="window.deletePracticalExam('${ex.id}')" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
      </div>
    `).join('');
  }

  async function loadChecklist(dateStr) {
    const wrap = document.getElementById('pr-checklist-items');
    if (!wrap) return;
    const res = await api.get(`/api/practicals/checklist?date_str=${encodeURIComponent(dateStr)}`);
    const items = res.items || [];
    wrap.innerHTML = items.map((it, idx) => `
      <label style="display:flex; align-items:center; gap:10px; padding:10px 12px; border-radius:10px; background:rgba(255,255,255,0.03); border:1px solid ${it.done ? 'rgba(16,185,129,0.35)' : 'var(--border)'}; cursor:pointer;">
        <input type="checkbox" ${it.done ? 'checked' : ''} onchange="window.togglePracticalChecklist('${dateStr}', ${idx}, this.checked)">
        <div>
          <span style="font-size:0.72rem; font-weight:700; color:var(--cyan-400); text-transform:uppercase;">${esc(it.session)}</span>
          <div style="font-size:0.86rem; color:${it.done ? 'var(--text-muted)' : '#F8FAFC'}; ${it.done ? 'text-decoration:line-through;' : ''}">${esc(it.label)}</div>
        </div>
      </label>
    `).join('');
    wrap.dataset.itemsJson = JSON.stringify(items);
  }

  window.togglePracticalChecklist = async (dateStr, idx, done) => {
    const wrap = document.getElementById('pr-checklist-items');
    const items = JSON.parse(wrap?.dataset.itemsJson || '[]');
    if (items[idx]) items[idx].done = done;
    await api.put('/api/practicals/checklist', { date: dateStr, items });
    loadChecklist(dateStr);
  };

  function populateSubjectFilter(exps) {
    const sel = document.getElementById('pr-filter-subject');
    if (!sel) return;
    const cur = sel.value;
    const names = Array.from(new Set(exps.map(e => e.subject_name).filter(Boolean)));
    sel.innerHTML = '<option value="">All Practical Subjects</option>' + names.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join('');
    if (cur) sel.value = cur;
  }

  function renderExperiments() {
    const wrap = document.getElementById('pr-experiments-list');
    if (!wrap || !overviewCache) return;
    const filterSubj = document.getElementById('pr-filter-subject')?.value || '';
    const list = (overviewCache.experiments || []).filter(e => !filterSubj || e.subject_name === filterSubj);

    if (!list.length) {
      wrap.innerHTML = '<div style="color:var(--text-muted); padding:20px; text-align:center;">No practical experiments added yet. Click "Add Experiment" to record aims, algorithms, code & viva questions.</div>';
      return;
    }

    wrap.innerHTML = list.map(e => `
      <div class="glass-panel" style="padding:14px; border:1px solid ${e.status === 'Completed' ? 'rgba(16,185,129,0.35)' : 'var(--border)'};">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap;">
          <div>
            <span class="badge-subject">${esc(e.subject_name)} • Exp ${esc(e.experiment_number)}</span>
            <h4 style="margin:6px 0 2px; color:#F8FAFC;">${esc(e.experiment_name)}</h4>
            ${e.exam_date ? `<div style="font-size:0.75rem; color:#FBBF24;">Exam: ${e.exam_date}</div>` : ''}
          </div>
          <div style="display:flex; gap:6px; align-items:center;">
            <select onchange="window.updateExperimentStatus('${e.id}', this.value)" class="form-select" style="width:auto; padding:4px 8px; font-size:0.78rem;">
              <option value="Not Started" ${e.status === 'Not Started' ? 'selected' : ''}>Not Started</option>
              <option value="In Progress" ${e.status === 'In Progress' ? 'selected' : ''}>In Progress</option>
              <option value="Completed" ${e.status === 'Completed' ? 'selected' : ''}>Completed</option>
            </select>
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.editExperiment('${e.id}')"><i class="fa-solid fa-pen"></i></button>
            <button type="button" class="btn btn-secondary btn-sm" onclick="window.deleteExperiment('${e.id}')" style="color:#F87171;"><i class="fa-solid fa-trash-can"></i></button>
          </div>
        </div>
        ${e.aim ? `<div style="font-size:0.82rem; color:var(--text-secondary); margin-top:8px;"><strong>Aim:</strong> ${esc(e.aim)}</div>` : ''}
        ${e.viva_questions ? `<div style="font-size:0.8rem; color:var(--cyan-300); margin-top:6px;"><strong>Viva Qs:</strong> ${esc(e.viva_questions)}</div>` : ''}
      </div>
    `).join('');
  }

  function openExperimentModal(exp = null) {
    const modal = document.getElementById('pr-exp-modal');
    const form = document.getElementById('pr-exp-form');
    if (!modal || !form) return;
    form.reset();
    document.getElementById('pr-exp-id').value = exp ? exp.id : '';
    document.getElementById('pr-exp-modal-title').textContent = exp ? `Edit Exp ${exp.experiment_number}` : 'Add Practical Experiment';
    if (exp) {
      document.getElementById('pr-exp-subj').value = exp.subject_name || '';
      document.getElementById('pr-exp-num').value = exp.experiment_number || '1';
      document.getElementById('pr-exp-name').value = exp.experiment_name || '';
      document.getElementById('pr-exp-status').value = exp.status || 'Not Started';
      document.getElementById('pr-exp-date').value = exp.exam_date || '';
      document.getElementById('pr-exp-aim').value = exp.aim || '';
      document.getElementById('pr-exp-req').value = exp.requirements || '';
      document.getElementById('pr-exp-theory').value = exp.theory || '';
      document.getElementById('pr-exp-algo').value = exp.algorithm || '';
      document.getElementById('pr-exp-code').value = exp.program_code || '';
      document.getElementById('pr-exp-out').value = exp.expected_output || '';
      document.getElementById('pr-exp-res').value = exp.result_text || '';
      document.getElementById('pr-exp-viva').value = exp.viva_questions || '';
    }
    modal.classList.add('active');
  }

  window.editExperiment = (id) => {
    const exp = (overviewCache?.experiments || []).find(e => e.id === id);
    if (exp) openExperimentModal(exp);
  };

  window.updateExperimentStatus = async (id, status) => {
    await api.put(`/api/practicals/experiments/${id}`, { status });
    if (typeof showToast === 'function') showToast(`Experiment marked ${status}`, 'success');
    loadPracticalsAll();
  };

  window.deleteExperiment = async (id) => {
    if (!confirm('Delete this experiment?')) return;
    await api.delete(`/api/practicals/experiments/${id}`);
    loadPracticalsAll();
  };

  window.deletePracticalExam = async (id) => {
    if (!confirm('Delete this practical exam date?')) return;
    await api.delete(`/api/practicals/exams/${id}`);
    loadPracticalsAll();
  };

  function esc(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
})();
