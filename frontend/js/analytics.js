// Analytics & Heatmap Logic
let currentAnalyticsDays = 30;
let lineChartInstance = null;
let categoryChartInstance = null;
let priorityChartInstance = null;

document.addEventListener('DOMContentLoaded', () => {
  setupRangeSelector();
  loadAnalytics();
  loadHeatmap();
});

function setupRangeSelector() {
  const btns = document.querySelectorAll('[data-analytics-days]');
  btns.forEach(btn => {
    btn.addEventListener('click', () => {
      btns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentAnalyticsDays = parseInt(btn.getAttribute('data-analytics-days'), 10);
      loadAnalytics();
    });
  });
}

async function loadAnalytics() {
  try {
    const data = await api.get(`/api/analytics?days=${currentAnalyticsDays}`);
    renderMetricBoxes(data);
    renderLineChart(data.daily_trends);
    renderCategoryChart(data.category_stats);
    renderPriorityChart(data.priority_stats);
  } catch (err) {
    console.error('Failed to load analytics:', err);
    showToast('Failed to load analytics data', 'error');
  }
}

function renderMetricBoxes(data) {
  const rateEl = document.getElementById('metric-completion-rate');
  const totalCompEl = document.getElementById('metric-grand-completed');
  const topCatEl = document.getElementById('metric-top-category');
  const bestDayEl = document.getElementById('metric-best-day');

  if (rateEl) rateEl.textContent = `${data.overall_completion_rate}%`;
  if (totalCompEl) totalCompEl.textContent = `${data.grand_completed} / ${data.grand_total}`;
  if (topCatEl) topCatEl.textContent = data.top_category || 'General';
  if (bestDayEl) bestDayEl.textContent = data.most_productive_day || 'Thursday';
}

function renderLineChart(trends) {
  const ctx = document.getElementById('dailyProductivityChart');
  if (!ctx) return;

  const labels = trends.map(t => t.display_date);
  const completionRates = trends.map(t => t.completion_rate);
  const completedCounts = trends.map(t => t.completed);

  if (lineChartInstance) {
    lineChartInstance.destroy();
  }

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const gridColor = isLight ? 'rgba(0, 0, 0, 0.06)' : 'rgba(255, 255, 255, 0.06)';
  const textColor = isLight ? '#475569' : '#9ca3af';

  lineChartInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Completion Rate (%)',
          data: completionRates,
          borderColor: '#6366f1',
          backgroundColor: 'rgba(99, 102, 241, 0.15)',
          borderWidth: 2.5,
          tension: 0.35,
          fill: true,
          yAxisID: 'y'
        },
        {
          label: 'Completed Tasks',
          data: completedCounts,
          borderColor: '#10b981',
          backgroundColor: 'rgba(16, 185, 129, 0.05)',
          borderWidth: 2,
          borderDash: [4, 4],
          tension: 0.2,
          fill: false,
          yAxisID: 'y1'
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: { color: textColor, font: { family: 'Inter', size: 12 } }
        },
        tooltip: {
          backgroundColor: 'rgba(17, 24, 39, 0.95)',
          titleFont: { family: 'Inter', size: 13, weight: 'bold' },
          bodyFont: { family: 'Inter', size: 12 },
          padding: 10,
          cornerRadius: 8
        }
      },
      scales: {
        x: {
          grid: { color: gridColor },
          ticks: { color: textColor, font: { family: 'Inter', size: 11 }, maxTicksLimit: 12 }
        },
        y: {
          type: 'linear',
          display: true,
          position: 'left',
          min: 0,
          max: 100,
          grid: { color: gridColor },
          ticks: { color: textColor, callback: v => `${v}%` }
        },
        y1: {
          type: 'linear',
          display: true,
          position: 'right',
          grid: { drawOnChartArea: false },
          ticks: { color: textColor, stepSize: 1 }
        }
      }
    }
  });
}

function renderCategoryChart(categoryStats) {
  const ctx = document.getElementById('categoryDoughnutChart');
  if (!ctx) return;

  if (categoryChartInstance) {
    categoryChartInstance.destroy();
  }

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const textColor = isLight ? '#475569' : '#9ca3af';

  const labels = categoryStats.map(c => c.category);
  const dataVals = categoryStats.map(c => c.completed);
  const colors = [
    '#6366f1', '#10b981', '#f59e0b', '#ec4899', '#0ea5e9', '#8b5cf6', '#64748b'
  ];

  categoryChartInstance = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: dataVals,
        backgroundColor: colors.slice(0, labels.length),
        borderWidth: 0
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { color: textColor, font: { family: 'Inter', size: 11 } }
        }
      },
      cutout: '68%'
    }
  });
}

function renderPriorityChart(priorityStats) {
  const ctx = document.getElementById('priorityBarChart');
  if (!ctx) return;

  if (priorityChartInstance) {
    priorityChartInstance.destroy();
  }

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const gridColor = isLight ? 'rgba(0, 0, 0, 0.06)' : 'rgba(255, 255, 255, 0.06)';
  const textColor = isLight ? '#475569' : '#9ca3af';

  const labels = priorityStats.map(p => p.priority);
  const totals = priorityStats.map(p => p.total);
  const completed = priorityStats.map(p => p.completed);

  priorityChartInstance = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Completed',
          data: completed,
          backgroundColor: '#10b981',
          borderRadius: 4
        },
        {
          label: 'Total',
          data: totals,
          backgroundColor: 'rgba(99, 102, 241, 0.35)',
          borderRadius: 4
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: { color: textColor, font: { family: 'Inter', size: 11 } }
        }
      },
      scales: {
        x: { grid: { color: gridColor }, ticks: { color: textColor } },
        y: { grid: { color: gridColor }, ticks: { color: textColor, stepSize: 1 } }
      }
    }
  });
}

// GitHub-Style Heatmap
async function loadHeatmap() {
  const container = document.getElementById('github-heatmap-grid');
  const countEl = document.getElementById('heatmap-total-count');
  if (!container) return;

  try {
    const res = await api.get('/api/analytics/heatmap');
    if (countEl) countEl.textContent = `${res.total_contributions} tasks completed in the last year`;

    container.innerHTML = res.data.map(item => `
      <div class="heatmap-cell" 
           data-level="${item.level}" 
           data-date="${item.date}"
           title="${item.count} tasks completed on ${item.formatted}">
      </div>
    `).join('');
  } catch (err) {
    console.error('Failed to load heatmap:', err);
  }
}

