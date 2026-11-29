/**
 * AIRA — LeetCode DSA Tracker Controller
 * Handles live statistics, charts, heatmaps, problem records, and AI insights.
 */

(function () {
  let progressChartInstance = null;
  let activeRange = '30D';
  let currentPage = 1;
  let editingProblemId = null;

  document.addEventListener('DOMContentLoaded', () => {
    initLeetCodeApp();
  });

  async function initLeetCodeApp() {
    bindEvents();
    await Promise.all([
      loadStats(),
      loadStreak(),
      loadHeatmap(),
      loadProgressGraph(activeRange),
      loadTopics(),
      loadGoals(),
      loadInsight(),
      loadProblems(1)
    ]);
  }

  function bindEvents() {
    // Open Add Problem Modal
    const addBtn = document.getElementById('btn-add-problem');
    const modal = document.getElementById('problem-modal-overlay');
    const closeBtn = document.getElementById('modal-close-btn');
    const cancelBtn = document.getElementById('modal-cancel-btn');
    const form = document.getElementById('problem-form');

    if (addBtn) {
      addBtn.addEventListener('click', () => openProblemModal());
    }

    if (closeBtn) closeBtn.addEventListener('click', () => closeProblemModal());
    if (cancelBtn) cancelBtn.addEventListener('click', () => closeProblemModal());
    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) closeProblemModal();
      });
    }

    if (form) {
      form.addEventListener('submit', handleProblemFormSubmit);
    }

    // Range buttons
    document.querySelectorAll('.lc-range-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.lc-range-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeRange = btn.getAttribute('data-range');
        loadProgressGraph(activeRange);
      });
    });

    // Search and filter inputs
    const searchInput = document.getElementById('lc-search-input');
    const diffFilter = document.getElementById('lc-filter-difficulty');
    const topicFilter = document.getElementById('lc-filter-topic');

    let debounceTimer;
    if (searchInput) {
      searchInput.addEventListener('input', () => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          currentPage = 1;
          loadProblems(1);
        }, 300);
      });
    }

    if (diffFilter) {
      diffFilter.addEventListener('change', () => {
        currentPage = 1;
        loadProblems(1);
      });
    }

    if (topicFilter) {
      topicFilter.addEventListener('change', () => {
        currentPage = 1;
        loadProblems(1);
      });
    }

    // Add Goal form
    const goalForm = document.getElementById('add-goal-form');
    if (goalForm) {
      goalForm.addEventListener('submit', handleAddGoalSubmit);
    }
  }

  /**
   * Load Overall Stats & Progress
   */
  async function loadStats() {
    try {
      const res = await fetch('/api/leetcode/stats');
      if (!res.ok) throw new Error('Failed to load LeetCode statistics');
      const data = await res.json();

      // Top Cards
      setText('stat-total-solved', data.total_solved);
      setText('stat-easy', data.easy_count);
      setText('stat-medium', data.medium_count);
      setText('stat-hard', data.hard_count);
      setText('stat-streak-val', `${data.current_streak} DAYS`);

      // Progress Block
      setText('progress-fraction', `${data.total_solved} / ${data.total_target}`);
      setText('progress-pct-label', `${data.total_progress_pct}%`);
      setText('bar-easy-count', data.easy_count);
      setText('bar-med-count', data.medium_count);
      setText('bar-hard-count', data.hard_count);

      // SVG Ring
      const circle = document.getElementById('progress-ring-fill');
      if (circle) {
        const radius = circle.r.baseVal.value;
        const circumference = 2 * Math.PI * radius;
        circle.style.strokeDasharray = `${circumference} ${circumference}`;
        const offset = circumference - (data.total_progress_pct / 100) * circumference;
        circle.style.strokeDashoffset = offset;
      }

      // Bar fills
      const total = Math.max(data.total_solved, 1);
      setBarWidth('bar-easy-fill', (data.easy_count / total) * 100);
      setBarWidth('bar-med-fill', (data.medium_count / total) * 100);
      setBarWidth('bar-hard-fill', (data.hard_count / total) * 100);

      // Daily Goal Progress
      setText('goal-today-solved', data.today_solved);
      setText('goal-target-val', data.daily_goal);
      const goalPct = Math.min(Math.round((data.today_solved / Math.max(data.daily_goal, 1)) * 100), 100);
      setText('goal-pct-label', `${goalPct}%`);
      setBarWidth('goal-fill-bar', goalPct);

    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load Streak Card & 7-Day Indicators
   */
  async function loadStreak() {
    try {
      const res = await fetch('/api/leetcode/streak');
      if (!res.ok) return;
      const data = await res.json();

      setText('streak-main-val', `${data.current_streak} DAYS`);
      setText('best-streak-val', `${data.best_streak} DAYS`);

      const container = document.getElementById('week-tracker-row');
      if (container && data.week_activity) {
        container.innerHTML = data.week_activity.map(d => `
          <div class="lc-week-day-col">
            <span class="lc-week-day-name">${d.day}</span>
            <div class="lc-week-dot ${d.active ? 'active' : ''} ${d.is_today ? 'is-today' : ''}" 
                 title="${d.date}: ${d.active ? 'Solved problems' : 'No solves'}">
              <i class="fa-solid fa-check"></i>
            </div>
          </div>
        `).join('');
      }
    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load GitHub-style Heatmap
   */
  async function loadHeatmap() {
    try {
      const res = await fetch('/api/leetcode/heatmap?days=180');
      if (!res.ok) return;
      const data = await res.json();

      const grid = document.getElementById('heatmap-grid');
      if (!grid) return;

      grid.innerHTML = data.map(item => `
        <div class="lc-heat-cell" 
             data-level="${item.level}" 
             data-date="${item.date}" 
             data-count="${item.count}"
             title="${item.formatted_date}\n${item.count} Problem${item.count === 1 ? '' : 's'} Solved">
        </div>
      `).join('');
    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load Progress Chart via Chart.js
   */
  async function loadProgressGraph(range) {
    try {
      const res = await fetch(`/api/leetcode/progress?range=${range}`);
      if (!res.ok) return;
      const data = await res.json();

      setText('chart-period-total', `${data.total_in_period} Solved`);
      setText('chart-daily-avg', `${data.daily_avg} / day`);

      const ctx = document.getElementById('leetcode-progress-chart');
      if (!ctx) return;

      if (progressChartInstance) {
        progressChartInstance.destroy();
      }

      progressChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
          labels: data.labels,
          datasets: [
            {
              label: 'Cumulative Solved',
              data: data.cumulative,
              borderColor: '#8B5CF6',
              backgroundColor: 'rgba(139, 92, 246, 0.12)',
              borderWidth: 2.5,
              tension: 0.35,
              fill: true,
              pointBackgroundColor: '#22D3EE',
              pointRadius: data.labels.length > 40 ? 0 : 3.5,
              pointHoverRadius: 6,
              yAxisID: 'y'
            },
            {
              label: 'Daily Solved',
              data: data.daily,
              borderColor: '#22D3EE',
              backgroundColor: 'rgba(34, 211, 238, 0.7)',
              borderWidth: 1.5,
              type: 'bar',
              borderRadius: 3,
              yAxisID: 'y1'
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: {
            mode: 'index',
            intersect: false,
          },
          plugins: {
            legend: {
              display: true,
              position: 'top',
              labels: {
                color: '#94A3B8',
                font: { size: 11, family: 'Inter', weight: '600' },
                boxWidth: 12
              }
            },
            tooltip: {
              backgroundColor: 'rgba(13, 11, 26, 0.95)',
              titleColor: '#FFFFFF',
              bodyColor: '#CBD5E1',
              borderColor: 'rgba(168, 85, 247, 0.4)',
              borderWidth: 1,
              padding: 10,
              displayColors: true
            }
          },
          scales: {
            x: {
              grid: { color: 'rgba(255, 255, 255, 0.04)' },
              ticks: { color: '#64748B', font: { size: 10 }, maxRotation: 0 }
            },
            y: {
              position: 'left',
              grid: { color: 'rgba(255, 255, 255, 0.04)' },
              ticks: { color: '#94A3B8', font: { size: 10 } },
              title: { display: true, text: 'Total Solved', color: '#64748B', font: { size: 10 } }
            },
            y1: {
              position: 'right',
              grid: { display: false },
              ticks: { color: '#22D3EE', font: { size: 10 }, stepSize: 1 },
              title: { display: true, text: 'Daily Solves', color: '#22D3EE', font: { size: 10 } }
            }
          }
        }
      });
    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load Topics Progress Bars
   */
  async function loadTopics() {
    try {
      const res = await fetch('/api/leetcode/topics');
      if (!res.ok) return;
      const topics = await res.json();

      const container = document.getElementById('lc-topics-list');
      if (!container) return;

      container.innerHTML = topics.map(t => `
        <div class="lc-topic-item">
          <div class="lc-topic-head">
            <span class="lc-topic-name">${t.topic}</span>
            <span class="lc-topic-counts">${t.solved} / ${t.target} (${t.percentage}%)</span>
          </div>
          <div class="lc-bar-track">
            <div class="lc-bar-fill" style="width: ${t.percentage}%; background: linear-gradient(90deg, #6366F1, #A855F7);"></div>
          </div>
        </div>
      `).join('');
    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load AIRA AI Insight
   */
  async function loadInsight() {
    try {
      const res = await fetch('/api/leetcode/insight');
      if (!res.ok) return;
      const data = await res.json();

      const bodyEl = document.getElementById('lc-insight-body');
      if (bodyEl) {
        bodyEl.innerHTML = `
          <p>You've solved <strong>${data.solved_this_week} problem${data.solved_this_week === 1 ? '' : 's'}</strong> this week.</p>
          <p>Your strongest topic is <strong>${data.strongest_topic}</strong>.</p>
          <p>Your weakest topic is <strong>${data.weakest_topic}</strong>.</p>
          <div class="lc-insight-tip">
            <i class="fa-solid fa-lightbulb"></i> ${data.recommendation}
          </div>
        `;
      }
    } catch (err) {
      console.error(err);
    }
  }

  /**
   * Load Custom Goals
   */
  async function loadGoals() {
    try {
      const res = await fetch('/api/leetcode/goals');
      if (!res.ok) return;
      const goals = await res.json();

      const container = document.getElementById('lc-goals-list');
      if (!container) return;

      if (goals.length === 0) {
        container.innerHTML = `<div style="color: var(--text-dim); font-size: 0.85rem; padding: 8px 0;">No active goals yet. Add one below!</div>`;
        return;
      }

      container.innerHTML = goals.map(g => `
        <div class="lc-goal-item ${g.completed ? 'completed' : ''}" data-id="${g.id}">
          <div class="lc-goal-left">
            <button type="button" class="lc-goal-check" onclick="window.toggleLeetCodeGoal('${g.id}')" title="Toggle Goal">
              <i class="fa-solid fa-check"></i>
            </button>
            <span class="lc-goal-title">${escapeHtml(g.title)}</span>
          </div>
          <button type="button" class="lc-goal-del" onclick="window.deleteLeetCodeGoal('${g.id}')" title="Delete Goal">
            <i class="fa-solid fa-trash-can"></i>
          </button>
        </div>
      `).join('');
    } catch (err) {
      console.error(err);
    }
  }

  async function handleAddGoalSubmit(e) {
    e.preventDefault();
    const input = document.getElementById('new-goal-title');
    if (!input || !input.value.trim()) return;

    try {
      const res = await fetch('/api/leetcode/goals', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: input.value.trim() })
      });
      if (res.ok) {
        input.value = '';
        loadGoals();
        if (window.showToast) window.showToast('Goal added!', 'success');
      }
    } catch (err) {
      console.error(err);
    }
  }

  window.toggleLeetCodeGoal = async function (id) {
    try {
      const res = await fetch(`/api/leetcode/goals/${id}/toggle`, { method: 'PATCH' });
      if (res.ok) loadGoals();
    } catch (err) {
      console.error(err);
    }
  };

  window.deleteLeetCodeGoal = async function (id) {
    if (!confirm('Delete this goal?')) return;
    try {
      const res = await fetch(`/api/leetcode/goals/${id}`, { method: 'DELETE' });
      if (res.ok) {
        loadGoals();
        if (window.showToast) window.showToast('Goal removed', 'info');
      }
    } catch (err) {
      console.error(err);
    }
  };

  /**
   * Load Problems History
   */
  async function loadProblems(page = 1) {
    currentPage = page;
    const search = document.getElementById('lc-search-input')?.value.trim() || '';
    const diff = document.getElementById('lc-filter-difficulty')?.value || 'all';
    const topic = document.getElementById('lc-filter-topic')?.value || 'all';

    let url = `/api/leetcode/problems?page=${page}&limit=15`;
    if (search) url += `&search=${encodeURIComponent(search)}`;
    if (diff && diff !== 'all') url += `&difficulty=${encodeURIComponent(diff)}`;
    if (topic && topic !== 'all') url += `&topic=${encodeURIComponent(topic)}`;

    try {
      const res = await fetch(url);
      if (!res.ok) return;
      const data = await res.json();

      const tbody = document.getElementById('lc-problems-tbody');
      if (!tbody) return;

      if (!data.problems || data.problems.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--text-dim); padding: 32px;">No problems match your query.</td></tr>`;
        renderPagination(data.total, data.page, data.limit);
        return;
      }

      tbody.innerHTML = data.problems.map(p => {
        const diffClass = `lc-badge-${p.difficulty.toLowerCase()}`;
        const extLink = p.leetcode_url ? `<a href="${p.leetcode_url}" target="_blank" rel="noopener noreferrer" class="lc-prob-link" title="Open in LeetCode">${escapeHtml(p.problem_name)} <i class="fa-solid fa-arrow-up-right-from-square" style="font-size: 0.7rem; color: var(--cyan-400);"></i></a>` : `<span style="font-weight: 700; color: #FFF;">${escapeHtml(p.problem_name)}</span>`;
        
        return `
          <tr>
            <td>
              <div class="lc-problem-title-cell">
                <div>${extLink}</div>
                ${p.notes ? `<div class="lc-prob-notes">${escapeHtml(p.notes)}</div>` : ''}
              </div>
            </td>
            <td><span class="lc-badge ${diffClass}">${p.difficulty}</span></td>
            <td><span style="color: var(--text-secondary);">${escapeHtml(p.topic)}</span></td>
            <td><span style="font-family: monospace; color: var(--purple-300);">${escapeHtml(p.language)}</span></td>
            <td><span style="color: var(--text-muted); font-size: 0.8rem;">${formatDateString(p.solved_at)}</span></td>
            <td>
              <div class="lc-actions-cell">
                <button type="button" class="lc-btn-action" onclick="window.editProblem('${p.id}')" title="Edit Problem">
                  <i class="fa-solid fa-pen-to-square"></i>
                </button>
                <button type="button" class="lc-btn-action lc-btn-del" onclick="window.deleteProblem('${p.id}')" title="Delete Problem">
                  <i class="fa-solid fa-trash-can"></i>
                </button>
              </div>
            </td>
          </tr>
        `;
      }).join('');

      renderPagination(data.total, data.page, data.limit);

    } catch (err) {
      console.error(err);
    }
  }

  function renderPagination(total, page, limit) {
    const wrap = document.getElementById('lc-pagination-wrap');
    if (!wrap) return;

    const totalPages = Math.ceil(total / limit) || 1;
    if (totalPages <= 1) {
      wrap.innerHTML = `<span style="font-size: 0.8rem; color: var(--text-dim);">Showing ${total} items</span>`;
      return;
    }

    wrap.innerHTML = `
      <div style="display: flex; align-items: center; justify-content: space-between; width: 100%; font-size: 0.825rem; color: var(--text-muted);">
        <span>Page ${page} of ${totalPages} (${total} total)</span>
        <div style="display: flex; gap: 8px;">
          <button class="btn btn-secondary btn-sm" ${page <= 1 ? 'disabled' : ''} onclick="window.loadProblemsPage(${page - 1})">
            <i class="fa-solid fa-chevron-left"></i> Prev
          </button>
          <button class="btn btn-secondary btn-sm" ${page >= totalPages ? 'disabled' : ''} onclick="window.loadProblemsPage(${page + 1})">
            Next <i class="fa-solid fa-chevron-right"></i>
          </button>
        </div>
      </div>
    `;
  }

  window.loadProblemsPage = function (page) {
    loadProblems(page);
  };

  /**
   * Modal Management & CRUD
   */
  function openProblemModal(item = null) {
    const modal = document.getElementById('problem-modal-overlay');
    const title = document.getElementById('modal-title-text');
    const form = document.getElementById('problem-form');
    if (!modal) return;

    editingProblemId = item ? item.id : null;
    title.textContent = item ? 'EDIT LEETCODE PROBLEM' : 'ADD LEETCODE PROBLEM';

    if (item) {
      document.getElementById('p-name').value = item.problem_name || '';
      document.getElementById('p-url').value = item.leetcode_url || '';
      document.getElementById('p-diff').value = item.difficulty || 'Easy';
      document.getElementById('p-topic').value = item.topic || 'Arrays';
      document.getElementById('p-date').value = item.solved_at || new Date().toISOString().split('T')[0];
      document.getElementById('p-lang').value = item.language || 'Java';
      document.getElementById('p-notes').value = item.notes || '';
    } else {
      form.reset();
      document.getElementById('p-date').value = new Date().toISOString().split('T')[0];
    }

    modal.classList.add('active');
  }

  function closeProblemModal() {
    const modal = document.getElementById('problem-modal-overlay');
    if (modal) modal.classList.remove('active');
    editingProblemId = null;
  }

  async function handleProblemFormSubmit(e) {
    e.preventDefault();

    const payload = {
      problem_name: document.getElementById('p-name').value.trim(),
      leetcode_url: document.getElementById('p-url').value.trim(),
      difficulty: document.getElementById('p-diff').value,
      topic: document.getElementById('p-topic').value,
      solved_at: document.getElementById('p-date').value,
      language: document.getElementById('p-lang').value,
      notes: document.getElementById('p-notes').value.trim()
    };

    if (!payload.problem_name) {
      alert('Please enter a problem name.');
      return;
    }

    try {
      const url = editingProblemId ? `/api/leetcode/problems/${editingProblemId}` : '/api/leetcode/problems';
      const method = editingProblemId ? 'PUT' : 'POST';

      const res = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Failed to save problem');
      }

      closeProblemModal();
      if (window.showToast) window.showToast('Problem saved successfully!', 'success');

      // Refresh data
      await Promise.all([
        loadStats(),
        loadStreak(),
        loadHeatmap(),
        loadProgressGraph(activeRange),
        loadTopics(),
        loadInsight(),
        loadProblems(currentPage)
      ]);

    } catch (err) {
      alert(err.message);
    }
  }

  window.editProblem = async function (id) {
    try {
      const res = await fetch(`/api/leetcode/problems/${id}`);
      if (!res.ok) return;
      const item = await res.json();
      openProblemModal(item);
    } catch (err) {
      console.error(err);
    }
  };

  window.deleteProblem = async function (id) {
    if (!confirm('Are you sure you want to delete this solved problem record?')) return;
    try {
      const res = await fetch(`/api/leetcode/problems/${id}`, { method: 'DELETE' });
      if (res.ok) {
        if (window.showToast) window.showToast('Problem deleted', 'info');
        await Promise.all([
          loadStats(),
          loadStreak(),
          loadHeatmap(),
          loadProgressGraph(activeRange),
          loadTopics(),
          loadInsight(),
          loadProblems(currentPage)
        ]);
      }
    } catch (err) {
      console.error(err);
    }
  };

  /**
   * Helper Utilities
   */
  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function setBarWidth(id, pct) {
    const el = document.getElementById(id);
    if (el) el.style.width = `${Math.min(Math.max(pct, 0), 100)}%`;
  }

  function formatDateString(iso) {
    if (!iso) return '';
    try {
      const parts = iso.split('-');
      const d = new Date(parts[0], parts[1] - 1, parts[2]);
      return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    } catch (e) {
      return iso;
    }
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

})();
