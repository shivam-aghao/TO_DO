// AIRA — Real AI Study Coach Controller (Gemini API)
(function () {
  let pendingSuggestions = [];

  document.addEventListener('DOMContentLoaded', () => {
    if (!document.getElementById('ai-study-coach-card')) return;
    loadCoachStatus();
    loadCoachPrompts();
    bindCoachEvents();
  });

  async function loadCoachStatus() {
    const badge = document.getElementById('ai-coach-status-badge');
    if (!badge) return;
    try {
      const data = await api.get('/api/ai/status');
      if (data.ai_configured) {
        badge.textContent = `Active • ${data.model || 'gemini-3.8-flash'}`;
        badge.style.background = 'rgba(16,185,129,0.16)';
        badge.style.color = '#34D399';
        badge.style.borderColor = 'rgba(16,185,129,0.35)';
      } else {
        badge.textContent = 'GEMINI_API_KEY Not Set';
        badge.style.background = 'rgba(245,158,11,0.16)';
        badge.style.color = '#FBBF24';
        badge.style.borderColor = 'rgba(245,158,11,0.35)';
      }
    } catch (e) {
      badge.textContent = 'Status Unavailable';
    }
  }

  async function loadCoachPrompts() {
    const wrap = document.getElementById('ai-coach-prompts');
    if (!wrap) return;
    let prompts = [
      'What should I study today?',
      'Which topics are pending?',
      'Prepare my revision schedule.',
      'Which subject needs more attention?',
      'Create a 3-day study plan.',
      'Prepare me for my next examination.',
      'Analyze my mock test performance.',
      'Suggest revision for my weak topics.',
    ];
    try {
      const res = await api.get('/api/ai/coach/prompts');
      if (Array.isArray(res) && res.length) prompts = res;
    } catch (e) {}

    wrap.innerHTML = prompts.map(p => `
      <button type="button" class="btn btn-secondary btn-sm ai-prompt-chip" data-prompt="${escapeAttr(p)}" style="font-size:0.75rem; padding:5px 10px; border-radius:999px;">
        ${escapeHtml(p)}
      </button>
    `).join('');

    wrap.querySelectorAll('.ai-prompt-chip').forEach(btn => {
      btn.addEventListener('click', () => {
        const input = document.getElementById('ai-coach-input');
        if (input) {
          input.value = btn.getAttribute('data-prompt') || '';
          submitCoachPrompt();
        }
      });
    });
  }

  function bindCoachEvents() {
    document.getElementById('ai-coach-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      submitCoachPrompt();
    });

    document.getElementById('ai-coach-accept-all-btn')?.addEventListener('click', async () => {
      const activeItems = collectEditedSuggestions().filter(x => !x._saved);
      if (!activeItems.length) return;
      await saveAcceptedPlans(activeItems, null);
    });
  }

  async function submitCoachPrompt() {
    const input = document.getElementById('ai-coach-input');
    const sendBtn = document.getElementById('ai-coach-send-btn');
    const errBox = document.getElementById('ai-coach-error');
    const hrsInput = document.getElementById('ai-daily-hours');
    const command = (input?.value || '').trim();
    if (!command) return;

    if (errBox) {
      errBox.style.display = 'none';
      errBox.textContent = '';
    }

    appendMessage('You', command, 'user');
    if (input) input.value = '';

    const origBtnHtml = sendBtn ? sendBtn.innerHTML : '';
    if (sendBtn) {
      sendBtn.disabled = true;
      sendBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Thinking...';
    }

    try {
      const dailyHours = parseFloat(hrsInput?.value || '3') || 3;
      const res = await api.post('/api/ai/command', {
        command,
        mode: 'study_coach',
        daily_hours: dailyHours,
      });

      if (!res.success) {
        const msg = res.error || res.reply || 'AI Study Coach could not respond.';
        if (errBox) {
          errBox.textContent = msg;
          errBox.style.display = 'block';
        }
        appendMessage('AIRA Coach', res.reply || msg, 'error');
        return;
      }

      let richReply = res.reply || '';
      if (res.strategy) richReply += `\n\nStrategy: ${res.strategy}`;
      if (res.weak_topic_recommendations?.length) {
        richReply += `\n\nWeak Topic Focus:\n• ${res.weak_topic_recommendations.join('\n• ')}`;
      }
      if (res.mock_test_suggestions?.length) {
        richReply += `\n\nMock Test Suggestions:\n• ${res.mock_test_suggestions.join('\n• ')}`;
      }
      appendMessage('AIRA Coach', richReply, 'assistant');

      pendingSuggestions = (res.recommended_plans || []).map((p, i) => ({
        ...p,
        _idx: i,
        _saved: false,
      }));
      renderPreviewList();

      const usageEl = document.getElementById('ai-coach-usage');
      if (usageEl && res.usage) {
        const u = res.usage;
        usageEl.textContent = `Model: ${u.model || 'gemini-3.8-flash'}${u.total_tokens ? ` • Tokens: ${u.total_tokens} (in: ${u.prompt_tokens ?? '-'}, out: ${u.candidates_tokens ?? '-'})` : ''}`;
        usageEl.style.display = 'block';
      }
    } catch (err) {
      const msg = err?.message || 'Failed to contact AI Study Coach.';
      if (errBox) {
        errBox.textContent = msg;
        errBox.style.display = 'block';
      }
    } finally {
      if (sendBtn) {
        sendBtn.disabled = false;
        sendBtn.innerHTML = origBtnHtml;
      }
    }
  }

  function appendMessage(sender, text, kind) {
    const box = document.getElementById('ai-coach-messages');
    if (!box) return;
    const div = document.createElement('div');
    const bg = kind === 'user'
      ? 'rgba(139, 92, 246, 0.14)'
      : (kind === 'error' ? 'rgba(239,68,68,0.1)' : 'rgba(34, 211, 238, 0.08)');
    const border = kind === 'user'
      ? 'rgba(139, 92, 246, 0.32)'
      : (kind === 'error' ? 'rgba(239,68,68,0.3)' : 'rgba(34, 211, 238, 0.25)');
    const nameColor = kind === 'user' ? '#C4B5FD' : (kind === 'error' ? '#FCA5A5' : '#67E8F9');

    div.style.cssText = `padding:10px 12px; border-radius:10px; background:${bg}; border:1px solid ${border}; font-size:0.84rem; color:#E2E8F0; white-space:pre-line; line-height:1.45;`;
    div.innerHTML = `<strong style="color:${nameColor};">${escapeHtml(sender)}:</strong> ${escapeHtml(text)}`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  function renderPreviewList() {
    const wrap = document.getElementById('ai-coach-preview-wrap');
    const list = document.getElementById('ai-coach-recommendations-list');
    if (!wrap || !list) return;

    if (!pendingSuggestions.length) {
      wrap.style.display = 'none';
      list.innerHTML = '';
      return;
    }

    wrap.style.display = 'block';
    list.innerHTML = pendingSuggestions.map((item, idx) => `
      <div class="ai-sug-row" data-idx="${idx}" style="padding:12px; border-radius:10px; background:var(--bg-primary); border:1px solid ${item._saved ? 'rgba(16,185,129,0.4)' : 'rgba(139, 92, 246, 0.28)'}; display:flex; flex-direction:column; gap:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <span style="font-size:0.68rem; font-weight:700; padding:2px 8px; border-radius:999px; background:rgba(139, 92, 246, 0.22); color:#C4B5FD; text-transform:uppercase;">
              AI Suggested • ${escapeHtml(item.kind || 'study_plan')}
            </span>
            <strong style="color:#F8FAFC; font-size:0.88rem;">${escapeHtml(item.subject_name)}</strong>
            ${item.unit_name ? `<span style="font-size:0.76rem; color:var(--text-muted);">(${escapeHtml(item.unit_name)})</span>` : ''}
          </div>
          ${item._saved
            ? '<span style="font-size:0.76rem; font-weight:700; color:#34D399;"><i class="fa-solid fa-check"></i> Saved to Planner &amp; Tasks</span>'
            : `<div style="display:flex; gap:6px;">
                 <button type="button" class="btn btn-primary btn-sm" onclick="window.aiAcceptOne(${idx})" style="padding:4px 10px; font-size:0.75rem;">
                   <i class="fa-solid fa-check"></i> Accept &amp; Save
                 </button>
                 <button type="button" class="btn btn-secondary btn-sm" onclick="window.aiRejectOne(${idx})" style="padding:4px 9px; font-size:0.75rem; color:#F87171;">
                   <i class="fa-solid fa-xmark"></i> Reject
                 </button>
               </div>`
          }
        </div>
        <div style="display:grid; grid-template-columns:2fr 1fr 0.8fr 0.7fr; gap:8px;">
          <input type="text" class="form-input ai-edit-title" value="${escapeAttr(item.chapter_title)}" ${item._saved ? 'disabled' : ''} style="padding:6px 8px; font-size:0.8rem;" title="Topic / Chapter">
          <input type="date" class="form-input ai-edit-date" value="${escapeAttr(item.planned_date)}" ${item._saved ? 'disabled' : ''} style="padding:6px 8px; font-size:0.8rem;">
          <input type="time" class="form-input ai-edit-time" value="${escapeAttr(item.planned_time || '17:00')}" ${item._saved ? 'disabled' : ''} style="padding:6px 8px; font-size:0.8rem;">
          <input type="number" class="form-input ai-edit-mins" value="${item.target_minutes || 45}" min="10" max="240" ${item._saved ? 'disabled' : ''} style="padding:6px 8px; font-size:0.8rem;" title="Minutes">
        </div>
        ${item.reason ? `<div style="font-size:0.75rem; color:var(--cyan-300);"><i class="fa-solid fa-lightbulb"></i> ${escapeHtml(item.reason)}</div>` : ''}
      </div>
    `).join('');
  }

  function collectEditedSuggestions() {
    const rows = document.querySelectorAll('#ai-coach-recommendations-list .ai-sug-row');
    return pendingSuggestions.map((item, idx) => {
      const row = rows[idx];
      if (!row) return item;
      return {
        ...item,
        chapter_title: row.querySelector('.ai-edit-title')?.value.trim() || item.chapter_title,
        planned_date: row.querySelector('.ai-edit-date')?.value || item.planned_date,
        planned_time: row.querySelector('.ai-edit-time')?.value || item.planned_time,
        target_minutes: parseInt(row.querySelector('.ai-edit-mins')?.value || item.target_minutes || '45', 10),
      };
    });
  }

  async function saveAcceptedPlans(items, singleIdx) {
    try {
      const payload = items.map(it => ({
        subject_name: it.subject_name,
        unit_name: it.unit_name || '',
        chapter_title: it.chapter_title,
        planned_date: it.planned_date,
        planned_time: it.planned_time || '17:00',
        target_minutes: it.target_minutes || 45,
        priority: it.priority || 'High',
        reason: it.reason || '',
        save_as_task: true,
      }));
      const res = await api.post('/api/ai/coach/accept', { plans: payload });
      if (singleIdx !== null) {
        pendingSuggestions[singleIdx] = { ...items[0], _saved: true };
      } else {
        pendingSuggestions = pendingSuggestions.map(s => ({ ...s, _saved: true }));
      }
      renderPreviewList();
      if (typeof showToast === 'function') {
        showToast(`Saved ${res.saved_plans_count} AI plan(s) to Study Planner & Tasks!`, 'success');
      }
      window.dispatchEvent(new CustomEvent('aira:realtime', { detail: { table: 'study_plans' } }));
    } catch (err) {
      if (typeof showToast === 'function') showToast(err?.message || 'Failed to save AI plan', 'error');
    }
  }

  window.aiAcceptOne = async (idx) => {
    const edited = collectEditedSuggestions();
    if (!edited[idx] || edited[idx]._saved) return;
    await saveAcceptedPlans([edited[idx]], idx);
  };

  window.aiRejectOne = (idx) => {
    pendingSuggestions.splice(idx, 1);
    renderPreviewList();
  };

  function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function escapeAttr(str) {
    return escapeHtml(str).replace(/'/g, '&#39;');
  }
})();
