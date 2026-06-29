/**
 * VID ANALYZER — Dashboard Module
 * Fetches stats from /api/stats and renders cards, charts, and recent matches.
 */
(function () {
  'use strict';

  // ── Chart instances (for teardown on refresh) ──
  let wordChart = null;
  let keywordChart = null;

  // ── Chart.js global defaults ──
  Chart.defaults.color = '#888';
  Chart.defaults.font.family = "'Inter', sans-serif";
  Chart.defaults.font.size = 12;

  // ── Neon Color Palette ──
  const NEON_COLORS = [
    '#00f0ff', // cyan
    '#ff006e', // magenta
    '#00ff88', // green
    '#ffaa00', // amber
    '#a064ff', // purple
    '#ff6b6b', // coral
    '#00d4aa', // teal
    '#ff9f43', // orange
  ];

  // ── Keyword → consistent tag class index ──
  const KEYWORD_MAP = {
    'im the goat': 0,
    'im the best': 1,
    'kalma': 2,
    'im him': 3,
  };

  // ──────────────────────────────────────────
  //  Fetch Stats
  // ──────────────────────────────────────────
  async function fetchStats() {
    try {
      const res = await fetch('/api/stats');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      populateStatCards(data);
      renderWordChart(data.top_words || []);
      renderKeywordChart(data.keyword_distribution || {});
      renderRecentMatches(data.recent_matches || []);
    } catch (err) {
      console.error('Failed to fetch stats:', err);
      showEmptyDashboard();
    }
  }

  // ──────────────────────────────────────────
  //  Stat Cards
  // ──────────────────────────────────────────
  function populateStatCards(data) {
    // Remove skeletons
    document.querySelectorAll('.stat-card.skeleton').forEach(el => el.classList.remove('skeleton'));

    const totalClips = data.total_clips ?? 0;
    const keywordsFound = data.keywords_found ?? 0;
    const mostUsed = data.most_used_phrase || '—';
    const status = data.processing_status || 'idle';

    animateNumber('stat-total-clips-value', totalClips);
    animateNumber('stat-keywords-found-value', keywordsFound);

    const mostUsedEl = document.getElementById('stat-most-used-value');
    mostUsedEl.textContent = mostUsed !== '—' ? `"${mostUsed}"` : '—';

    const statusEl = document.getElementById('stat-processing-status-value');
    const statusLabel = document.getElementById('stat-processing-status-label');
    statusEl.textContent = capitalize(status);
    statusLabel.textContent = status === 'processing' ? 'clips being analyzed' : 'system status';

    if (status === 'processing') {
      statusEl.style.color = 'var(--accent-warning)';
    } else if (status === 'completed') {
      statusEl.style.color = 'var(--accent-success)';
    } else {
      statusEl.style.color = 'var(--text-primary)';
    }
  }

  function animateNumber(elementId, target) {
    const el = document.getElementById(elementId);
    if (!el) return;
    if (target === 0) { el.textContent = '0'; return; }

    let current = 0;
    const step = Math.max(1, Math.floor(target / 40));
    const interval = setInterval(() => {
      current += step;
      if (current >= target) {
        current = target;
        clearInterval(interval);
      }
      el.textContent = current.toLocaleString();
    }, 25);
  }

  // ──────────────────────────────────────────
  //  Top Words — Horizontal Bar Chart
  // ──────────────────────────────────────────
  function renderWordChart(topWords) {
    const ctx = document.getElementById('chart-top-words');
    if (!ctx) return;

    if (wordChart) { wordChart.destroy(); }

    const labels = topWords.map(w => w.word || w[0]);
    const counts = topWords.map(w => w.count || w[1]);

    wordChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          label: 'Frequency',
          data: counts,
          backgroundColor: NEON_COLORS.slice(0, labels.length).map(c => c + '33'),
          borderColor: NEON_COLORS.slice(0, labels.length),
          borderWidth: 1,
          borderRadius: 4,
          barPercentage: 0.7,
        }],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: 'rgba(18, 18, 26, 0.95)',
            borderColor: 'rgba(0, 240, 255, 0.2)',
            borderWidth: 1,
            titleColor: '#e0e0e0',
            bodyColor: '#00f0ff',
            padding: 12,
            cornerRadius: 8,
            displayColors: false,
          },
        },
        scales: {
          x: {
            grid: { color: 'rgba(255,255,255,0.04)', drawBorder: false },
            ticks: { color: '#555' },
          },
          y: {
            grid: { display: false },
            ticks: { color: '#aaa', font: { weight: 500 } },
          },
        },
        animation: {
          duration: 800,
          easing: 'easeOutQuart',
        },
      },
    });
  }

  // ──────────────────────────────────────────
  //  Keyword Distribution — Doughnut Chart
  // ──────────────────────────────────────────
  function renderKeywordChart(distribution) {
    const ctx = document.getElementById('chart-keyword-dist');
    if (!ctx) return;

    if (keywordChart) { keywordChart.destroy(); }

    const labels = Object.keys(distribution);
    const counts = Object.values(distribution);

    if (labels.length === 0) {
      // Show empty state in chart area
      return;
    }

    keywordChart = new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels,
        datasets: [{
          data: counts,
          backgroundColor: labels.map((_, i) => NEON_COLORS[i % NEON_COLORS.length] + '66'),
          borderColor: labels.map((_, i) => NEON_COLORS[i % NEON_COLORS.length]),
          borderWidth: 2,
          hoverOffset: 8,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '65%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              color: '#aaa',
              padding: 16,
              usePointStyle: true,
              pointStyleWidth: 10,
              font: { size: 12, weight: 500 },
            },
          },
          tooltip: {
            backgroundColor: 'rgba(18, 18, 26, 0.95)',
            borderColor: 'rgba(0, 240, 255, 0.2)',
            borderWidth: 1,
            titleColor: '#e0e0e0',
            bodyColor: '#00f0ff',
            padding: 12,
            cornerRadius: 8,
          },
        },
        animation: {
          animateRotate: true,
          duration: 1000,
          easing: 'easeOutQuart',
        },
      },
    });
  }

  // ──────────────────────────────────────────
  //  Recent Matches
  // ──────────────────────────────────────────
  function renderRecentMatches(matches) {
    const list = document.getElementById('recent-matches-list');
    const empty = document.getElementById('recent-matches-empty');

    if (!matches || matches.length === 0) {
      empty.classList.remove('hidden');
      list.innerHTML = '';
      return;
    }

    empty.classList.add('hidden');

    list.innerHTML = matches.map((m, i) => {
      const keywords = (m.keywords || []).map(kw => {
        const idx = KEYWORD_MAP[kw.toLowerCase()] ?? 4;
        return `<span class="tag tag--keyword-${idx}">${escapeHtml(kw)}</span>`;
      }).join('');

      return `
        <div class="match-item" style="animation-delay:${i * 0.04}s">
          <span class="match-item-index">${String(i + 1).padStart(2, '0')}</span>
          <div class="match-item-info">
            <div class="match-item-name">${escapeHtml(m.filename || m.name || 'Unknown')}</div>
            <div class="match-item-tags">${keywords}</div>
          </div>
          <span class="tag tag--success" style="flex-shrink:0;">matched</span>
        </div>
      `;
    }).join('');
  }

  // ──────────────────────────────────────────
  //  Empty / Fallback
  // ──────────────────────────────────────────
  function showEmptyDashboard() {
    document.querySelectorAll('.stat-card.skeleton').forEach(el => el.classList.remove('skeleton'));
  }

  // ──────────────────────────────────────────
  //  Helpers
  // ──────────────────────────────────────────
  function capitalize(str) {
    return str.charAt(0).toUpperCase() + str.slice(1);
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // ──────────────────────────────────────────
  //  Init
  // ──────────────────────────────────────────
  document.addEventListener('DOMContentLoaded', () => {
    fetchStats();

    // Auto-refresh every 30 seconds
    setInterval(fetchStats, 30000);
  });
})();
