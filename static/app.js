const state = {
  domain: 'all',
  lastQuery: '',
  allResults: [],
  currentPage: 1,
  pageSize: 6,
};

const els = {
  form: document.getElementById('searchForm'),
  queryInput: document.getElementById('queryInput'),
  sortBy: document.getElementById('sortBy'),
  limit: document.getElementById('limit'),
  minYear: document.getElementById('minYear'),
  minRating: document.getElementById('minRating'),
  exactMatch: document.getElementById('exactMatch'),
  titlesOnly: document.getElementById('titlesOnly'),
  includeOverview: document.getElementById('includeOverview'),
  includeKeywords: document.getElementById('includeKeywords'),
  includeGenres: document.getElementById('includeGenres'),
  releasedOnly: document.getElementById('releasedOnly'),
  toggleFilters: document.getElementById('toggleFilters'),
  advancedFilters: document.getElementById('advancedFilters'),
  suggestions: document.getElementById('suggestions'),
  loadingState: document.getElementById('loadingState'),
  emptyState: document.getElementById('emptyState'),
  resultsGrid: document.getElementById('resultsGrid'),
  resultsTitle: document.getElementById('resultsTitle'),
  resultsMeta: document.getElementById('resultsMeta'),
  countBadges: document.getElementById('countBadges'),
  statRecords: document.getElementById('statRecords'),
  statDomains: document.getElementById('statDomains'),
  previewMode: document.getElementById('previewMode'),
  surpriseBtn: document.getElementById('surpriseBtn'),
  clearSearch: document.getElementById('clearSearch'),
  mobileRailToggle: document.getElementById('mobileRailToggle'),
  sideRail: document.getElementById('sideRail'),
  paginationBar: document.getElementById('paginationBar'),
  prevPageBtn: document.getElementById('prevPageBtn'),
  nextPageBtn: document.getElementById('nextPageBtn'),
  pageInfo: document.getElementById('pageInfo'),
  toastStack: document.getElementById('toastStack'),
};

const surpriseQueries = [
  'interstellar', 'the last of us', 'counter strike', 'dua lipa', 'breaking bad', 'elden ring', 'romantic comedy', 'cyberpunk'
];

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}
function clampText(text, maxLength = 200) {
  const normalized = String(text || '').trim();
  return normalized.length <= maxLength ? normalized : `${normalized.slice(0, maxLength - 1).trim()}…`;
}
function formatNumber(value) {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return '—';
  return new Intl.NumberFormat().format(num);
}
function formatScore(value) {
  if (value === undefined || value === null || Number.isNaN(Number(value))) return '—';
  return `${(Number(value) * 100).toFixed(0)}% match`;
}
function formatRuntimeMinutes(value) {
  const mins = Number(value || 0);
  if (!mins) return '—';
  return `${Math.floor(mins / 60)}h ${mins % 60}m`;
}
function formatDurationMs(value) {
  const ms = Number(value || 0);
  if (!ms) return '—';
  const totalSeconds = Math.floor(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}
function showToast(title, message) {
  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.innerHTML = `<strong>${escapeHtml(title)}</strong><div>${escapeHtml(message)}</div>`;
  els.toastStack.appendChild(toast);
  setTimeout(() => toast.remove(), 3200);
}
function domainInfo(type) {
  if (type === 'movie') return { label: 'Movie', icon: '🎬', accent: 'movie' };
  if (type === 'tv') return { label: 'TV Show', icon: '📺', accent: 'tv' };
  if (type === 'game') return { label: 'Game', icon: '🎮', accent: 'game' };
  if (type === 'music') return { label: 'Music', icon: '🎵', accent: 'music' };
  return { label: 'Media', icon: '✨', accent: 'generic' };
}
function buildPosterUrl(result) {
  if (result.poster_path) {
    const poster = String(result.poster_path);
    if (poster.startsWith('http') || poster.startsWith('data:') || poster.startsWith('/music-images/') || poster.startsWith('/static/')) return poster;
    return `https://image.tmdb.org/t/p/w500${poster}`;
  }
  return createGeneratedCover(result);
}
function createGeneratedCover(result) {
  const info = domainInfo(result.media_type);
  const title = String(result.title || 'Untitled');
  const subtitle = result.media_type === 'music' ? (result.creator || result.original_title || '') : result.media_type === 'game' ? (result.developer || result.original_title || '') : (result.genres || '');
  const svg = `
  <svg xmlns="http://www.w3.org/2000/svg" width="520" height="780" viewBox="0 0 520 780">
    <defs>
      <linearGradient id="g" x1="0" x2="1" y1="0" y2="1">
        <stop offset="0%" stop-color="#0b1220"/>
        <stop offset="55%" stop-color="#243d7d"/>
        <stop offset="100%" stop-color="#14b8a6"/>
      </linearGradient>
    </defs>
    <rect width="520" height="780" fill="url(#g)"/>
    <text x="48" y="116" font-size="76" font-family="Inter, Arial, sans-serif">${info.icon}</text>
    <foreignObject x="42" y="248" width="436" height="286"><div xmlns="http://www.w3.org/1999/xhtml" style="font-family:Inter,Arial,sans-serif;color:white;font-size:42px;line-height:1.18;font-weight:800;">${escapeHtml(title)}</div></foreignObject>
    <foreignObject x="42" y="566" width="436" height="120"><div xmlns="http://www.w3.org/1999/xhtml" style="font-family:Inter,Arial,sans-serif;color:#dbeafe;font-size:24px;line-height:1.35;">${escapeHtml(subtitle)}</div></foreignObject>
  </svg>`;
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}
function resultSubtitle(result) {
  if (result.media_type === 'music') return [result.creator, result.album_name || result.album].filter(Boolean).join(' • ') || 'Music result';
  if (result.media_type === 'game') return [result.developer, result.publisher].filter(Boolean).join(' • ') || 'Game result';
  return result.original_title && result.original_title !== result.title ? result.original_title : (result.status || 'Entertainment result');
}
function buildDetailChips(result) {
  const chips = [];
  if (result.genres) chips.push(`<span class="detail-chip">${escapeHtml(result.genres)}</span>`);
  if (result.release_year) chips.push(`<span class="detail-chip">${escapeHtml(result.release_year)}</span>`);
  if (result.media_type === 'music' && result.subgenre) chips.push(`<span class="detail-chip">${escapeHtml(result.subgenre)}</span>`);
  if (result.media_type === 'game' && result.platforms) chips.push(`<span class="detail-chip">${escapeHtml(String(result.platforms).replaceAll(';', ' • '))}</span>`);
  if (result.media_type === 'tv' && result.number_of_seasons) chips.push(`<span class="detail-chip">${escapeHtml(`${result.number_of_seasons} season(s)`)}</span>`);
  return chips.slice(0, 4).join('');
}
function buildQuickFacts(result) {
  if (result.media_type === 'game') return [['Developer', result.developer || '—'], ['Publisher', result.publisher || '—'], ['Owners', result.owners || '—'], ['Price', result.price !== undefined && result.price !== null ? `$${Number(result.price).toFixed(2)}` : '—']];
  if (result.media_type === 'music') return [['Artist', result.creator || '—'], ['Album', result.album_name || result.album || '—'], ['Genre', result.genres || '—'], ['Subgenre', result.subgenre || '—']];
  if (result.media_type === 'movie') return [['Original title', result.original_title || '—'], ['Release date', result.release_date || result.release_year || '—'], ['Genres', result.genres || '—'], ['Keywords', result.keywords || '—']];
  return [['Original title', result.original_title || '—'], ['Last air / release', result.last_air_date || result.release_date || result.release_year || '—'], ['Genres', result.genres || '—'], ['Status', result.status || '—']];
}
function metaBlocks(result) {
  const blocks = [];
  if (result.media_type === 'movie' || result.media_type === 'tv') {
    blocks.push({ label: 'Rating', value: result.vote_average ? Number(result.vote_average).toFixed(1) : '—' });
    blocks.push({ label: 'Votes', value: formatNumber(result.vote_count) });
    blocks.push({ label: result.media_type === 'movie' ? 'Runtime' : 'Seasons', value: result.runtime ? formatRuntimeMinutes(result.runtime) : (result.number_of_seasons || '—') });
    blocks.push({ label: 'Release', value: result.release_date || result.release_year || '—' });
  } else if (result.media_type === 'game') {
    blocks.push({ label: 'Approval', value: result.vote_average ? `${Number(result.vote_average).toFixed(1)}%` : '—' });
    blocks.push({ label: 'Owners', value: result.owners || '—' });
    blocks.push({ label: 'Price', value: result.price !== undefined && result.price !== null ? `$${Number(result.price).toFixed(2)}` : '—' });
    blocks.push({ label: 'Playtime', value: result.average_playtime ? `${formatNumber(result.average_playtime)} min` : '—' });
  } else if (result.media_type === 'music') {
    blocks.push({ label: 'Popularity', value: result.vote_average ? Number(result.vote_average).toFixed(0) : '—' });
    blocks.push({ label: 'Release', value: result.release_date || result.release_year || '—' });
    blocks.push({ label: 'Album', value: result.album_name || result.album || '—' });
    blocks.push({ label: 'Duration', value: result.track_duration_ms ? formatDurationMs(result.track_duration_ms) : (result.duration_ms ? formatDurationMs(result.duration_ms) : '—') });
  }
  blocks.push({ label: 'Relevancy', value: formatScore(result.score) });
  return blocks.slice(0, 5).map((item) => `<div class="meta-item"><small>${escapeHtml(item.label)}</small><strong>${escapeHtml(item.value)}</strong></div>`).join('');
}
function quickFactsMarkup(result) {
  return buildQuickFacts(result).map(([label, value]) => `<div class="fact-row"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join('');
}
function attachImageFallback(imageEl, result) {
  imageEl.addEventListener('error', () => { imageEl.src = createGeneratedCover(result); }, { once: true });
}
function renderPage(results, countsByDomain = {}) {
  els.resultsGrid.innerHTML = '';
  els.countBadges.innerHTML = '';

  const badgeOrder = ['movies', 'tvshows', 'games', 'music'];
  badgeOrder.forEach((key) => {
    if (countsByDomain[key] !== undefined) {
      const badge = document.createElement('div');
      badge.className = 'count-badge';
      badge.textContent = `${key.replace('tvshows', 'TV shows')}: ${countsByDomain[key]}`;
      els.countBadges.appendChild(badge);
    }
  });

  if (!results.length) {
    els.emptyState.classList.remove('hidden');
    els.paginationBar.classList.add('hidden');
    return;
  }
  els.emptyState.classList.add('hidden');

  const totalPages = Math.max(1, Math.ceil(state.allResults.length / state.pageSize));
  const start = (state.currentPage - 1) * state.pageSize;
  const visible = state.allResults.slice(start, start + state.pageSize);
  els.pageInfo.textContent = `Page ${state.currentPage} of ${totalPages}`;
  els.paginationBar.classList.toggle('hidden', totalPages <= 1);
  els.prevPageBtn.disabled = state.currentPage === 1;
  els.nextPageBtn.disabled = state.currentPage === totalPages;

  visible.forEach((result, index) => {
    const info = domainInfo(result.media_type);
    const card = document.createElement('article');
    card.className = `result-card accent-${info.accent}`;
    const imageUrl = buildPosterUrl(result);
    const subtitle = resultSubtitle(result);
    const chips = buildDetailChips(result);
    const storeLink = result.store_url ? `<a class="card-link" href="${escapeHtml(result.store_url)}" target="_blank" rel="noreferrer">Open source ↗</a>` : '';
    card.innerHTML = `
      <div class="poster-wrap">
        <img src="${imageUrl}" alt="${escapeHtml(result.title || 'Poster')}" class="poster-img" loading="lazy" />
        <div class="poster-overlay">
          <span class="media-badge">${info.icon} ${info.label}</span>
          <span class="rank-badge">#${start + index + 1}</span>
        </div>
      </div>
      <div class="card-body">
        <div class="card-topline">
          <div class="card-title-wrap">
            <h3 class="result-title">${escapeHtml(result.title || 'Untitled')}</h3>
            <p class="result-subtitle">${escapeHtml(subtitle)}</p>
          </div>
          <div class="score-pill">${formatScore(result.score)}</div>
        </div>
        <div class="detail-chips">${chips}</div>
        <p class="result-overview">${escapeHtml(clampText(result.overview || result.keywords || result.genres || subtitle, 240))}</p>
        <div class="meta-grid">${metaBlocks(result)}</div>
        <div class="facts-panel">${quickFactsMarkup(result)}</div>
        <div class="card-actions">${storeLink}</div>
      </div>`;
    const imageEl = card.querySelector('.poster-img');
    attachImageFallback(imageEl, result);
    els.resultsGrid.appendChild(card);
  });
}
async function fetchStats() {
  try {
    const response = await fetch('/api/stats');
    const data = await response.json();
    els.statRecords.textContent = formatNumber(data.total_records || 0);
    els.statDomains.textContent = Object.keys(data.domains || {}).length;
  } catch {
    els.statRecords.textContent = 'Unavailable';
  }
}
async function fetchSuggestions(query) {
  const value = String(query || '').trim();
  if (value.length < 2) {
    els.suggestions.classList.remove('show');
    els.suggestions.innerHTML = '';
    return;
  }
  const params = new URLSearchParams({ q: value, domain: state.domain, limit: '7' });
  try {
    const response = await fetch(`/api/suggest?${params.toString()}`);
    const data = await response.json();
    const suggestions = data.suggestions || [];
    if (!suggestions.length) {
      els.suggestions.classList.remove('show');
      els.suggestions.innerHTML = '';
      return;
    }
    els.suggestions.innerHTML = suggestions.map((item) => `<button type="button" class="suggestion-item" data-value="${escapeHtml(item)}">${escapeHtml(item)}</button>`).join('');
    els.suggestions.classList.add('show');
    els.suggestions.querySelectorAll('.suggestion-item').forEach((button) => {
      button.addEventListener('click', () => {
        els.queryInput.value = button.dataset.value;
        els.suggestions.classList.remove('show');
        runSearch();
      });
    });
  } catch {
    els.suggestions.classList.remove('show');
  }
}
async function runSearch() {
  const query = els.queryInput.value.trim();
  if (!query) {
    showToast('Empty search', 'Type something fun first — maybe a title, genre, or artist.');
    return;
  }
  state.lastQuery = query;
  state.currentPage = 1;
  els.previewMode.textContent = state.domain === 'all' ? 'All domains' : state.domain;
  els.loadingState.classList.remove('hidden');
  els.emptyState.classList.add('hidden');
  const params = new URLSearchParams({
    query,
    domain: state.domain,
    limit: els.limit.value,
    sort_by: els.sortBy.value,
    exact_match: String(els.exactMatch.checked),
    titles_only: String(els.titlesOnly.checked),
    include_overview: String(els.includeOverview.checked),
    include_keywords: String(els.includeKeywords.checked),
    include_genres: String(els.includeGenres.checked),
    released_only: String(els.releasedOnly.checked),
  });
  if (els.minYear.value) params.set('min_year', els.minYear.value);
  if (els.minRating.value) params.set('min_rating', els.minRating.value);
  try {
    const response = await fetch(`/search/all?${params.toString()}`);
    const data = await response.json();
    state.allResults = data.results || [];
    state.pageSize = Math.min(8, Number(els.limit.value) || 8);
    els.resultsTitle.textContent = `Results for “${query}”`;
    els.resultsMeta.textContent = `${data.count || 0} result(s) ranked by ${els.sortBy.options[els.sortBy.selectedIndex].text.toLowerCase()}.`;
    renderPage(state.allResults, data.counts_by_domain || {});
    showToast('Search complete', `${data.count || 0} ranked result(s) loaded.`);
  } catch {
    els.resultsTitle.textContent = 'Search failed';
    els.resultsMeta.textContent = 'The API returned an error. Please check the backend and try again.';
    state.allResults = [];
    renderPage([], {});
    showToast('Oops', 'The search API did not answer correctly.');
  } finally {
    els.loadingState.classList.add('hidden');
  }
}
function setDomain(domain) {
  state.domain = domain;
  document.querySelectorAll('.chip').forEach((item) => item.classList.toggle('active', item.dataset.domain === domain));
  els.previewMode.textContent = domain === 'all' ? 'All domains' : domain;
  showToast('Domain changed', `Now searching in ${domain === 'all' ? 'all datasets' : domain}.`);
}

document.querySelectorAll('.chip').forEach((chip) => chip.addEventListener('click', () => { setDomain(chip.dataset.domain); if (state.lastQuery) runSearch(); }));
document.querySelectorAll('[data-quick-query]').forEach((button) => button.addEventListener('click', () => { els.queryInput.value = button.dataset.quickQuery || ''; const domainTarget = button.dataset.domainTarget; if (domainTarget) setDomain(domainTarget); runSearch(); }));
document.querySelectorAll('[data-domain]').forEach((button) => button.addEventListener('click', () => { setDomain(button.dataset.domain); }));
document.querySelectorAll('[data-scroll-target]').forEach((button) => button.addEventListener('click', () => {
  document.getElementById(button.dataset.scrollTarget)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  document.querySelectorAll('.rail-link').forEach((item) => item.classList.toggle('active', item === button));
  els.sideRail.classList.remove('open');
}));

els.form.addEventListener('submit', (event) => { event.preventDefault(); els.suggestions.classList.remove('show'); runSearch(); });
els.queryInput.addEventListener('input', (event) => fetchSuggestions(event.target.value));
els.toggleFilters.addEventListener('click', () => els.advancedFilters.classList.toggle('hidden'));
els.clearSearch.addEventListener('click', () => { els.queryInput.value = ''; els.queryInput.focus(); showToast('Cleared', 'Search field reset. Ready for a new mission.'); });
els.surpriseBtn.addEventListener('click', () => { const pick = surpriseQueries[Math.floor(Math.random() * surpriseQueries.length)]; els.queryInput.value = pick; showToast('Surprise query', `Trying “${pick}”.`); runSearch(); });
els.mobileRailToggle.addEventListener('click', () => els.sideRail.classList.toggle('open'));
els.prevPageBtn.addEventListener('click', () => { if (state.currentPage > 1) { state.currentPage -= 1; renderPage(state.allResults); window.scrollTo({ top: document.getElementById('resultsPanel').offsetTop - 20, behavior: 'smooth' }); } });
els.nextPageBtn.addEventListener('click', () => { const totalPages = Math.max(1, Math.ceil(state.allResults.length / state.pageSize)); if (state.currentPage < totalPages) { state.currentPage += 1; renderPage(state.allResults); window.scrollTo({ top: document.getElementById('resultsPanel').offsetTop - 20, behavior: 'smooth' }); } });
document.addEventListener('click', (event) => { if (!els.suggestions.contains(event.target) && event.target !== els.queryInput) els.suggestions.classList.remove('show'); });

fetchStats();
showToast('Ready to play', 'Your entertainment engine is live. Try a search and enjoy the new UI.');
