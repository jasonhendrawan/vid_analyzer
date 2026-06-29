/**
 * VID ANALYZER — Clips Browser Module
 * Handles clip listing, search, keyword filtering, and detail modal.
 */
(function () {
  'use strict';

  // ── State ──
  let allClips       = [];
  let currentPage    = 1;
  const PAGE_SIZE    = 24;
  let activeKeyword  = 'all';
  let searchQuery    = '';
  let debounceTimer  = null;

  // ── Keyword tag color indices ──
  const KEYWORD_MAP = {
    'im the goat': 0,
    'im the best': 1,
    'kalma': 2,
    'im him': 3,
  };

  const KEYWORDS_LIST = ['im the goat', 'im the best', 'kalma', 'im him'];

  // ── DOM References ──
  const searchInput    = document.getElementById('clips-search-input');
  const filterChips    = document.getElementById('filter-chips');
  const clipsGrid      = document.getElementById('clips-grid');
  const clipsSkeleton  = document.getElementById('clips-skeleton');
  const emptyState     = document.getElementById('clips-empty-state');
  const emptyText      = document.getElementById('clips-empty-text');
  const emptyCta       = document.getElementById('clips-empty-cta');
  const loadMoreBtn    = document.getElementById('clips-load-more');
  const modalOverlay   = document.getElementById('clip-detail-modal');
  const modalCloseBtn  = document.getElementById('modal-close-btn');
  const modalTitle     = document.getElementById('modal-clip-title');
  const modalVideoSrc  = document.getElementById('modal-video-source');
  const modalVideo     = document.getElementById('modal-video-player');
  const modalTags      = document.getElementById('modal-clip-tags');
  const modalTranscription = document.getElementById('modal-transcription');

  // ──────────────────────────────────────────
  //  Fetch Clips
  // ──────────────────────────────────────────
  async function fetchClips() {
    showLoading();

    try {
      let url = '/api/clips?';
      const params = new URLSearchParams();
      if (activeKeyword && activeKeyword !== 'all') params.set('keyword', activeKeyword);
      if (searchQuery) params.set('search', searchQuery);
      url += params.toString();

      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      allClips = Array.isArray(data) ? data : (data.clips || []);
      currentPage = 1;
      renderClips();
    } catch (err) {
      console.error('Failed to fetch clips:', err);
      allClips = [];
      renderClips();
    }
  }

  // ──────────────────────────────────────────
  //  Search (debounced)
  // ──────────────────────────────────────────
  function searchClips(query) {
    searchQuery = query.trim();
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      if (searchQuery.length > 0) {
        fetchSearchResults(searchQuery);
      } else {
        fetchClips();
      }
    }, 300);
  }

  async function fetchSearchResults(query) {
    showLoading();

    try {
      const res = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      allClips = Array.isArray(data) ? data : (data.clips || data.results || []);
      currentPage = 1;
      renderClips();
    } catch (err) {
      console.error('Search failed:', err);
      allClips = [];
      renderClips();
    }
  }

  // ──────────────────────────────────────────
  //  Filter by Keyword
  // ──────────────────────────────────────────
  function filterByKeyword(keyword) {
    activeKeyword = keyword;

    // Update active chip UI
    filterChips.querySelectorAll('.chip').forEach(chip => {
      chip.classList.toggle('active', chip.dataset.keyword === keyword);
    });

    fetchClips();
  }

  // ──────────────────────────────────────────
  //  Render Clips
  // ──────────────────────────────────────────
  function renderClips() {
    hideLoading();

    if (allClips.length === 0) {
      clipsGrid.style.display = 'none';
      emptyState.classList.remove('hidden');
      loadMoreBtn.classList.add('hidden');

      if (searchQuery || (activeKeyword && activeKeyword !== 'all')) {
        emptyText.textContent = 'No clips match your search or filter.';
        emptyCta.textContent = 'Clear Filters';
        emptyCta.href = '#';
        emptyCta.onclick = (e) => {
          e.preventDefault();
          searchInput.value = '';
          searchQuery = '';
          filterByKeyword('all');
        };
      } else {
        emptyText.textContent = 'No clips processed yet — go to Processing to get started!';
        emptyCta.textContent = 'Start Processing';
        emptyCta.href = '/processing';
        emptyCta.onclick = null;
      }
      return;
    }

    emptyState.classList.add('hidden');
    clipsGrid.style.display = '';

    const pageClips = allClips.slice(0, currentPage * PAGE_SIZE);

    clipsGrid.innerHTML = pageClips.map((clip, i) => {
      const filename = clip.filename || clip.name || 'Unknown';
      const duration = clip.duration ? formatDuration(clip.duration) : '—';
      const status   = clip.status || 'completed';
      const keywords = clip.keywords || clip.matched_keywords || [];

      const tagHtml = keywords.map(kw => {
        const idx = KEYWORD_MAP[kw.toLowerCase()] ?? 4;
        return `<span class="tag tag--keyword-${idx}">${escapeHtml(kw)}</span>`;
      }).join('');

      const statusClass = status === 'completed' ? 'success' : (status === 'failed' ? 'failed' : 'processing');

      return `
        <div class="glass-card clip-card"
             data-clip-id="${clip.id || i}"
             style="animation-delay:${(i % 12) * 0.04}s"
             role="button"
             tabindex="0"
             aria-label="View details for ${escapeHtml(filename)}">
          <div class="clip-card-filename" title="${escapeHtml(filename)}">${escapeHtml(filename)}</div>
          <div class="clip-card-meta">
            <span>⏱ ${duration}</span>
            ${keywords.length > 0 ? `<span>🔑 ${keywords.length} match${keywords.length > 1 ? 'es' : ''}</span>` : ''}
          </div>
          <div class="clip-card-tags">${tagHtml || '<span class="tag tag--muted">no keywords</span>'}</div>
          <div class="clip-card-status">
            <span class="status-dot status-dot--${statusClass}"></span>
            <span style="color:var(--text-secondary);font-size:12px;">${capitalize(status)}</span>
          </div>
        </div>
      `;
    }).join('');

    // Show/hide load more
    if (currentPage * PAGE_SIZE < allClips.length) {
      loadMoreBtn.classList.remove('hidden');
    } else {
      loadMoreBtn.classList.add('hidden');
    }
  }

  // ──────────────────────────────────────────
  //  Clip Detail Modal
  // ──────────────────────────────────────────
  async function showClipDetail(clipId) {
    // Try to find clip data locally first
    let clip = allClips.find(c => String(c.id || '') === String(clipId)) || allClips[parseInt(clipId)] || null;

    // Attempt to fetch detailed data from API
    try {
      const res = await fetch(`/api/clips/${clipId}`);
      if (res.ok) {
        clip = await res.json();
      }
    } catch (e) {
      // Use local data if API fails
    }

    if (!clip) return;

    const filename = clip.filename || clip.name || 'Unknown';
    const keywords = clip.keywords || clip.matched_keywords || [];
    const transcription = clip.transcription || clip.transcript || '';

    // Populate modal
    modalTitle.textContent = filename;

    // Video source
    const videoFile = clip.video_path || clip.filename || filename;
    modalVideoSrc.src = `/video/${encodeURIComponent(videoFile)}`;
    modalVideo.load();

    // Tags
    modalTags.innerHTML = keywords.map(kw => {
      const idx = KEYWORD_MAP[kw.toLowerCase()] ?? 4;
      return `<span class="tag tag--keyword-${idx}">${escapeHtml(kw)}</span>`;
    }).join('') || '<span class="tag tag--muted">no keywords detected</span>';

    // Transcription with highlighted keywords
    if (transcription) {
      modalTranscription.innerHTML = highlightKeywords(transcription, keywords);
    } else {
      modalTranscription.innerHTML = '<span style="color:var(--text-muted);">No transcription available for this clip.</span>';
    }

    // Show modal
    modalOverlay.classList.add('visible');
    document.body.style.overflow = 'hidden';
  }

  function closeModal() {
    modalOverlay.classList.remove('visible');
    document.body.style.overflow = '';
    modalVideo.pause();
    modalVideoSrc.src = '';
  }

  // ──────────────────────────────────────────
  //  Keyword Highlighting
  // ──────────────────────────────────────────
  function highlightKeywords(text, keywords) {
    if (!keywords || keywords.length === 0) return escapeHtml(text);

    let html = escapeHtml(text);

    // Sort keywords by length (longest first) to avoid partial matches
    const sorted = [...keywords].sort((a, b) => b.length - a.length);

    sorted.forEach(kw => {
      const escaped = kw.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const regex = new RegExp(`(${escaped})`, 'gi');
      html = html.replace(regex, '<mark>$1</mark>');
    });

    return html;
  }

  // ──────────────────────────────────────────
  //  Loading States
  // ──────────────────────────────────────────
  function showLoading() {
    clipsSkeleton.style.display = '';
    clipsGrid.style.display = 'none';
    emptyState.classList.add('hidden');
  }

  function hideLoading() {
    clipsSkeleton.style.display = 'none';
  }

  // ──────────────────────────────────────────
  //  Helpers
  // ──────────────────────────────────────────
  function formatDuration(seconds) {
    if (typeof seconds !== 'number') return '—';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${String(s).padStart(2, '0')}`;
  }

  function capitalize(str) {
    return str.charAt(0).toUpperCase() + str.slice(1);
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // ──────────────────────────────────────────
  //  Event Listeners
  // ──────────────────────────────────────────
  document.addEventListener('DOMContentLoaded', () => {
    fetchClips();

    // Search input — debounced
    searchInput.addEventListener('input', (e) => {
      searchClips(e.target.value);
    });

    // Filter chip clicks — event delegation
    filterChips.addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (!chip) return;
      filterByKeyword(chip.dataset.keyword);
    });

    // Clip card clicks — event delegation
    clipsGrid.addEventListener('click', (e) => {
      const card = e.target.closest('.clip-card');
      if (!card) return;
      showClipDetail(card.dataset.clipId);
    });

    // Keyboard support for clip cards
    clipsGrid.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        const card = e.target.closest('.clip-card');
        if (!card) return;
        e.preventDefault();
        showClipDetail(card.dataset.clipId);
      }
    });

    // Load more
    loadMoreBtn.addEventListener('click', () => {
      currentPage++;
      renderClips();
    });

    // Modal close
    modalCloseBtn.addEventListener('click', closeModal);
    modalOverlay.addEventListener('click', (e) => {
      if (e.target === modalOverlay) closeModal();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeModal();
    });
  });
})();
