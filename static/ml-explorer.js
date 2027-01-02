/* ML News (mlnews.fyi) right-hand desktop explorer:
 *   - 3 tabs: Evals (default, List view default + Tiles toggle), Pricing, Releases
 *   - Global Provider & Model search filter across all 3 tabs
 *   - Rich per-eval Plain-English explainers (Toy Example + Real Benchmark Problems)
 *   - 3-level drill-down: All Evals -> Inside Eval (Chart + Explainer + Leaderboard) -> Model Detail
 */
(function () {
  'use strict';

  var THEME_KEY = 'ml-news.theme.v1';
  var PIN_KEY = 'ml-news.pinned-evals.v1';
  var VISITED_KEY = 'ml-news.visited.v1';
  var visitedUrlSet = null;
  var accountVisitedState = { loaded: false, signedIn: false, pending: [] };
  var VISITED_LINK_SELECTOR = 'a.vn-item-url, .feed-hl a, .titleline > a, a.vn-sub-link, a.company-article-link';
  var LUCIDE_CHECK_SVG = '<svg class="visited-check-ico" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';

  function normVisitedUrl(url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.origin);
      var src = (u.searchParams.get('utm_source') || '').toLowerCase();
      if (src === 'venturenews.fyi' || src === 'tradernews.fyi' || src === 'mlnews.fyi' || src === 'f1news.fyi') {
        u.searchParams.delete('utm_source');
      }
      var qs = u.searchParams.toString();
      return (u.origin + u.pathname + (qs ? '?' + qs : '')).replace(/\/+$/, '').toLowerCase();
    } catch (_) {
      return String(url).trim().replace(/\/+$/, '').toLowerCase();
    }
  }
  function loadVisitedUrls() {
    if (visitedUrlSet) return visitedUrlSet;
    visitedUrlSet = {};
    try {
      var arr = JSON.parse(localStorage.getItem(VISITED_KEY) || '[]');
      if (Array.isArray(arr)) arr.forEach(function (k) { if (typeof k === 'string' && k) visitedUrlSet[k] = true; });
    } catch (_) {}
    return visitedUrlSet;
  }
  function saveVisitedLocal() {
    if (!visitedUrlSet) return;
    try {
      var keys = Object.keys(visitedUrlSet);
      if (keys.length > 800) keys = keys.slice(keys.length - 800);
      localStorage.setItem(VISITED_KEY, JSON.stringify(keys));
    } catch (_) {}
  }
  function decorateVisitedLink(a) {
    if (!a) return;
    a.classList.add('is-visited');
    if (!a.classList.contains('vn-item-url') && !a.querySelector('.visited-check-badge')) {
      var badge = document.createElement('span');
      badge.className = a.classList.contains('vn-sub-link') ? 'visited-check-badge is-inline' : 'visited-check-badge';
      badge.setAttribute('aria-label', 'Visited');
      badge.title = 'Visited';
      badge.innerHTML = LUCIDE_CHECK_SVG;
      a.insertBefore(badge, a.firstChild);
    }
    if (a.matches && a.matches('.feed-hl a, .company-article-link')) {
      var card = a.closest('.feed-card');
      if (card) card.classList.add('is-visited-card');
    }
  }
  function pushVisitedToAccount(urls) {
    if (!urls || !urls.length) return;
    try {
      var body = new URLSearchParams();
      if (urls.length === 1) body.set('url', urls[0]);
      else body.set('urls', urls.slice(-200).join('\n'));
      fetch('/visited.json', {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body: body.toString()
      }).catch(function () {});
    } catch (_) {}
  }
  function syncAccountVisited() {
    fetch('/visited.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json().catch(function () { return null; }) : null; })
      .then(function (data) {
        accountVisitedState.loaded = true;
        if (!data || !data.ok || !(data.signedIn || data.signedin)) {
          accountVisitedState.signedIn = false;
          accountVisitedState.pending = [];
          return;
        }
        accountVisitedState.signedIn = true;
        var map = loadVisitedUrls();
        var serverSet = {};
        var serverUrls = Array.isArray(data.urls) ? data.urls : [];
        var mergedNewFromServer = false;
        serverUrls.forEach(function (raw) {
          var k = normVisitedUrl(raw);
          if (!k) return;
          serverSet[k] = true;
          if (!map[k]) {
            map[k] = true;
            mergedNewFromServer = true;
          }
        });
        if (mergedNewFromServer) {
          saveVisitedLocal();
          applyVisitedClasses(document);
        }
        var toUpload = [];
        Object.keys(map).forEach(function (k) {
          if (!serverSet[k]) toUpload.push(k);
        });
        accountVisitedState.pending.forEach(function (k) {
          if (k && !serverSet[k] && toUpload.indexOf(k) < 0) toUpload.push(k);
        });
        accountVisitedState.pending = [];
        if (toUpload.length) pushVisitedToAccount(toUpload);
      })
      .catch(function () {
        accountVisitedState.loaded = true;
      });
  }
  function markVisitedUrl(url) {
    var k = normVisitedUrl(url);
    if (!k) return;
    var map = loadVisitedUrls();
    if (!map[k]) {
      map[k] = true;
      saveVisitedLocal();
    }
    if (accountVisitedState.signedIn) {
      pushVisitedToAccount([k]);
    } else if (!accountVisitedState.loaded) {
      if (accountVisitedState.pending.indexOf(k) < 0) accountVisitedState.pending.push(k);
    }
    document.querySelectorAll(VISITED_LINK_SELECTOR).forEach(function (a) {
      if (normVisitedUrl(a.getAttribute('href')) === k) decorateVisitedLink(a);
    });
  }
  function applyVisitedClasses(root) {
    var map = loadVisitedUrls();
    var scope = root || document;
    scope.querySelectorAll(VISITED_LINK_SELECTOR).forEach(function (a) {
      var k = normVisitedUrl(a.getAttribute('href'));
      if (k && map[k]) decorateVisitedLink(a);
    });
  }
  function initVisitedTracking() {
    if (!document.__mlVisitedBound) {
      document.__mlVisitedBound = true;
      function onTrackVisited(ev) {
        var a = ev.target && ev.target.closest ? ev.target.closest(VISITED_LINK_SELECTOR) : null;
        if (!a) return;
        var href = a.getAttribute('href');
        if (href && href !== '#') markVisitedUrl(href);
        if (ev.detail > 0 && a.classList.contains('vn-item-url')) {
          window.setTimeout(function () { if (document.activeElement === a) a.blur(); }, 0);
        }
      }
      document.addEventListener('click', onTrackVisited);
      document.addEventListener('auxclick', onTrackVisited);
    }
    applyVisitedClasses(document);
    syncAccountVisited();
  }

  var state = {
    tab: 'evals',            // evals | traffic | pricing | releases
    viewMode: 'tiles',       // tiles (squares default on Level 0!) | list
    evalInnerView: 'list',   // list (default inside an eval!) | tiles
    range: '1y',             // 3m | 6m | 1y | all
    category: 'All',         // All | Coding | Reasoning | Agents | Science | Arena | Truth & Knowledge | Games & Spatial | Composite | Pinned
    provider: 'All',         // Global provider filter across all 4 tabs
    access: 'all',           // all | open | api
    query: '',               // Global model/eval search
    filtersOpen: false,      // Popover filter drawer (matching Venture News)
    pricingSort: 'blended',  // blended | smartest | newest | context | expensive
    trafficView: 'models',   // models | labs | apps | categories
    trafficSort: 'tokens',   // tokens | growth | requests | speed
    trafficChartMode: 'tokens', // tokens | spend | openClosed
    trafficHighlightLab: null,
    releaseTag: 'All',       // All | Reasoning | Vision | Tool Use | Audio | Video | 1M+ Ctx | Free
    selectedEvalSlug: null,
    selectedModelSlug: null,
    deckOpen: false,
    deckEvalSlug: null,
    deckSlideIdx: 0,
    expanded: false,
    slim: (function () { try { return localStorage.getItem('ml-news.pane-slim.v1') === '1'; } catch (_) { return false; } })(),
    mobileCollapsed: (typeof window !== 'undefined' && window.innerWidth < 1100),
    pinned: loadPins(),
    evalsData: null,
    evalDetailCache: {},
    modelDetailCache: {},
    trafficData: null,
    pricingData: null,
    releasesData: null,
    loading: false,
    error: ''
  };

  function syncUrlState(push) {
    if (!window.history || !window.history.replaceState) return;
    if (window.location.pathname !== '/' && window.location.pathname !== '/news') return;
    try {
      var u = new URL(window.location.href);
      var setOrDel = function (k, v) { if (v) u.searchParams.set(k, v); else u.searchParams.delete(k); };
      setOrDel('mltab', state.tab !== 'evals' ? state.tab : '');
      setOrDel('eval', state.selectedEvalSlug || '');
      setOrDel('model', state.selectedModelSlug || '');
      setOrDel('radar', state.expanded ? 'full' : '');
      setOrDel('range', state.range !== '1y' ? state.range : '');
      var nextUrl = u.pathname + (u.searchParams.toString() ? ('?' + u.searchParams.toString()) : '') + u.hash;
      var curUrl = window.location.pathname + window.location.search + window.location.hash;
      if (nextUrl !== curUrl) {
        if (push && window.history.pushState) window.history.pushState({ ml: true }, '', nextUrl);
        else window.history.replaceState({ ml: true }, '', nextUrl);
      }
      var title = 'ML News';
      if (state.selectedModelSlug) {
        var md = state.modelDetailCache[state.selectedModelSlug];
        title = ((md && md.model && md.model.name) || state.selectedModelSlug) + ' — ML News';
      } else if (state.selectedEvalSlug) {
        var ed = state.evalDetailCache[state.selectedEvalSlug + '|' + state.range];
        title = ((ed && ed.eval && ed.eval.shortName) || state.selectedEvalSlug) + ' Eval — ML News';
      } else if (state.tab === 'traffic') {
        title = 'OpenRouter LLM Traffic — ML News';
      } else if (state.tab === 'pricing') {
        title = 'LLM API Pricing — ML News';
      } else if (state.tab === 'releases') {
        title = 'Model Releases — ML News';
      }
      if (document.title !== title) document.title = title;
    } catch (_) {}
  }

  function hydrateFromUrl() {
    try {
      var p = new URLSearchParams(window.location.search);
      var tab = p.get('mltab');
      state.tab = (tab === 'traffic' || tab === 'pricing' || tab === 'releases') ? tab : 'evals';
      var rng = p.get('range');
      if (rng === '3m' || rng === '6m' || rng === '1y' || rng === 'all') state.range = rng;
      state.expanded = p.get('radar') === 'full' || p.get('view') === 'full';
      state.selectedEvalSlug = p.get('eval') || null;
      state.selectedModelSlug = p.get('model') || null;
      var hasDeepLink = !!(state.selectedEvalSlug || state.selectedModelSlug || state.expanded || tab);
      if (hasDeepLink) {
        state.mobileCollapsed = false;
      } else {
        try {
          var savedMob = sessionStorage.getItem('ml-news.mob-collapsed.v1');
          if (savedMob === '0') state.mobileCollapsed = false;
          else if (savedMob === '1') state.mobileCollapsed = true;
          else state.mobileCollapsed = window.innerWidth < 1100;
        } catch (_) {
          state.mobileCollapsed = window.innerWidth < 1100;
        }
      }
    } catch (_) {}
  }

  function loadPins() {
    try {
      var raw = JSON.parse(localStorage.getItem(PIN_KEY) || 'null');
      if (raw && typeof raw === 'object') return raw;
    } catch (_) {}
    return { 'epoch-eci': true, 'cursorbench': true, 'frontierswe': true };
  }

  function savePins() {
    try { localStorage.setItem(PIN_KEY, JSON.stringify(state.pinned)); } catch (_) {}
  }

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  var FALLBACK_PROVIDER_META = {
    'OpenAI':     { abbr: 'OA', color: '#18181b', logo: 'openai', mono: true },
    'Anthropic':  { abbr: 'AN', color: '#c26d1f', logo: 'anthropic', mono: true },
    'Google':     { abbr: 'GG', color: '#2563eb', logo: 'google', mono: false },
    'DeepSeek':   { abbr: 'DS', color: '#4f46e5', logo: 'deepseek', mono: false },
    'Qwen':       { abbr: 'QW', color: '#7c3aed', logo: 'qwen', mono: false },
    'xAI':        { abbr: 'xA', color: '#475569', logo: 'xai', mono: true },
    'Meta':       { abbr: 'MT', color: '#0284c7', logo: 'meta', mono: false },
    'Mistral':    { abbr: 'MI', color: '#ea580c', logo: 'mistral', mono: false },
    'Z.ai':       { abbr: 'ZA', color: '#0f766e', logo: 'z-ai', mono: false },
    'Moonshot':   { abbr: 'KM', color: '#0d9488', logo: 'moonshot', mono: true },
    'Moonshot AI':{ abbr: 'KM', color: '#0d9488', logo: 'moonshot', mono: true },
    'Xiaomi':     { abbr: 'MI', color: '#ff6900', logo: 'xiaomi', mono: false },
    'Cohere':     { abbr: 'CO', color: '#3f6212', logo: 'cohere', mono: false },
    'Amazon':     { abbr: 'AM', color: '#b45309', logo: 'amazon', mono: false },
    'NVIDIA':     { abbr: 'NV', color: '#15803d', logo: 'nvidia', mono: false },
    'MiniMax':    { abbr: 'MM', color: '#be185d', logo: 'minimax', mono: false },
    'ByteDance':  { abbr: 'BD', color: '#0369a1', logo: 'bytedance', mono: false },
    'Perplexity': { abbr: 'PX', color: '#1d4ed8', logo: 'perplexity', mono: false },
    'Microsoft':  { abbr: 'MS', color: '#0369a1', logo: 'microsoft', mono: false },
    'Tencent':    { abbr: 'TC', color: '#0284c7', logo: 'tencent', mono: false },
    'Baidu':      { abbr: 'BA', color: '#2563eb', logo: 'baidu', mono: false },
    'StepFun':    { abbr: 'SF', color: '#1d4ed8', logo: 'stepfun', mono: false },
    'Upstage':    { abbr: 'UP', color: '#6d28d9', logo: 'upstage', mono: false },
    'Reka':       { abbr: 'RK', color: '#334155', logo: 'reka', mono: true },
    'Liquid':     { abbr: 'LQ', color: '#334155', logo: 'liquid', mono: true },
    'IBM':        { abbr: 'IB', color: '#1d4ed8', logo: 'ibm', mono: true },
    'AI21':       { abbr: '21', color: '#4f46e5', logo: 'ai21', mono: true },
    'OpenRouter': { abbr: 'OR', color: '#475569', logo: 'openrouter', mono: true }
  };

  function providerInfo(provider) {
    var meta = (state.evalsData && state.evalsData.providerMeta) ||
               (state.trafficData && state.trafficData.providerMeta) ||
               (state.pricingData && state.pricingData.providerMeta) ||
               (state.releasesData && state.releasesData.providerMeta) || {};
    return meta[provider] || FALLBACK_PROVIDER_META[provider] || { abbr: (provider || 'ML').slice(0, 2).toUpperCase(), color: '#64748b', logo: '', mono: false };
  }

  /* Authentic Lucide icons (https://lucide.dev/icons/) per benchmark so readers
   * immediately recognize what kind of capability each eval tests. */
  var EVAL_ICONS = {
    'epoch-eci':          '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>', // gauge
    'cursorbench':        '<path d="m18 16 4-4-4-4"/><path d="m6 8-4 4 4 4"/><path d="m14.5 4-5 16"/>', // code-xml
    'frontierswe':        '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><line x1="6" x2="6" y1="9" y2="21"/>', // git-pull-request
    'swe-bench-verified': '<path d="m8 2 1.88 1.88"/><path d="M14.12 3.88 16 2"/><path d="M9 7.13v-1a3.003 3.003 0 1 1 6 0v1"/><path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6"/><path d="M12 20v-9"/><path d="M6.53 9C4.6 8.8 3 7.1 3 5"/><path d="M6 13H2"/><path d="M3 21c0-2.1 1.7-3.9 3.8-4"/><path d="M20.97 5c0 2.1-1.6 3.8-3.5 4"/><path d="M22 13h-4"/><path d="M17.2 17c2.1.1 3.8 1.9 3.8 4"/>', // bug
    'weirdml-v3':         '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2"/><path d="M15 20v2"/><path d="M2 15h2"/><path d="M2 9h2"/><path d="M20 15h2"/><path d="M20 9h2"/><path d="M9 2v2"/><path d="M9 20v2"/>', // cpu
    'terminalbench':      '<polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/>', // terminal
    'apex-agents':        '<path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/><rect width="20" height="14" x="2" y="6" rx="2"/>', // briefcase
    'vending-bench-2':    '<path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7"/><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4"/><path d="M2 7h20"/><path d="M22 7v3a2 2 0 0 1-2 2a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 16 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 12 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 8 12a2.7 2.7 0 0 1-1.59-.63.7.7 0 0 0-.82 0A2.7 2.7 0 0 1 4 12a2 2 0 0 1-2-2V7"/>', // store
    'metr-horizon':       '<line x1="10" x2="14" y1="2" y2="2"/><line x1="12" x2="15" y1="14" y2="11"/><circle cx="12" cy="14" r="8"/>', // timer
    'arc-agi-2':          '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/><path d="M15 3v18"/>', // grid-3x3
    'frontiermath-1-3':   '<path d="M18 7V5a1 1 0 0 0-1-1H6.5a.5.5 0 0 0-.4.8l4.5 6a2 2 0 0 1 0 2.4l-4.5 6a.5.5 0 0 0 .4.8H17a1 1 0 0 0 1-1v-2"/>', // sigma
    'frontiermath-t4':    '<path d="M3 12h3.28a1 1 0 0 1 .948.684l2.298 7.934a.5.5 0 0 0 .96-.044L13.82 4.771A1 1 0 0 1 14.792 4H21"/>', // radical
    'otis-mock-aime':     '<rect width="16" height="20" x="4" y="2" rx="2"/><line x1="8" x2="16" y1="6" y2="6"/><line x1="16" x2="16" y1="14" y2="18"/><path d="M16 10h.01"/><path d="M12 10h.01"/><path d="M8 10h.01"/><path d="M12 14h.01"/><path d="M8 14h.01"/><path d="M12 18h.01"/><path d="M8 18h.01"/>', // calculator
    'gpqa-diamond':       '<path d="M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2"/><path d="M6.453 15h11.094"/><path d="M8.5 2h7"/>', // flask-conical
    'critpt-v2':          '<circle cx="12" cy="12" r="1"/><path d="M20.2 20.2c2.04-2.03.02-7.36-4.5-11.9-4.54-4.52-9.87-6.54-11.9-4.5-2.04 2.03-.02 7.36 4.5 11.9 4.54 4.52 9.87 6.54 11.9 4.5Z"/><path d="M15.7 15.7c4.52-4.54 6.54-9.87 4.5-11.9-2.03-2.04-7.36-.02-11.9 4.5-4.52 4.54-6.54 9.87-4.5 11.9 2.03 2.04 7.36.02 11.9-4.5Z"/>', // atom
    'simpleqa-verified':  '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>', // shield-check
    'simplebench':        '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>', // lightbulb
    'webdev-arena':       '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M10 4v4"/><path d="M2 8h20"/><path d="M6 4v4"/>', // app-window
    'chess-puzzles':      '<path d="M11.562 3.266a.5.5 0 0 1 .876 0L15.39 8.87a1 1 0 0 0 1.516.294L21.183 5.5a.5.5 0 0 1 .798.519l-2.834 10.246a1 1 0 0 1-.956.734H5.81a1 1 0 0 1-.957-.734L2.02 6.02a.5.5 0 0 1 .798-.519l4.276 3.664a1 1 0 0 0 1.516-.294z"/><path d="M5 21h14"/>', // crown
    'furniture-assembly': '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>' // box
  };
  var CAT_ICON_THEME = {
    'Composite':         { fg: '#1e3a8a', bg: '#eff6ff', bd: '#dbeafe' },
    'Coding':            { fg: '#0f766e', bg: '#f0fdfa', bd: '#ccfbf1' },
    'Agents':            { fg: '#9a3412', bg: '#fff7ed', bd: '#ffedd5' },
    'Reasoning':         { fg: '#5b21b6', bg: '#f5f3ff', bd: '#ede9fe' },
    'Science':           { fg: '#0369a1', bg: '#f0f9ff', bd: '#e0f2fe' },
    'Truth & Knowledge': { fg: '#166534', bg: '#f0fdf4', bd: '#dcfce7' },
    'Arena':             { fg: '#9d174d', bg: '#fdf2f8', bd: '#fce7f3' },
    'Games & Spatial':   { fg: '#854d0e', bg: '#fefce8', bd: '#fef9c3' }
  };
  var EVAL_TESTS_LABEL = {
    'epoch-eci':          'Overall Index',
    'cursorbench':        'IDE Coding',
    'frontierswe':        'Software Eng',
    'swe-bench-verified': 'Bug Fixing',
    'weirdml-v3':         'ML Research',
    'terminalbench':      'Terminal Agents',
    'apex-agents':        'Office Agents',
    'vending-bench-2':    'Long-Run Agents',
    'metr-horizon':       'Long Tasks',
    'arc-agi-2':          'Reasoning',
    'frontiermath-1-3':   'Research Math',
    'frontiermath-t4':    'Frontier Math',
    'otis-mock-aime':     'Olympiad Math',
    'gpqa-diamond':       'PhD Science',
    'critpt-v2':          'PhD Physics',
    'simpleqa-verified':  'Factuality',
    'simplebench':        'Common Sense',
    'webdev-arena':       'Web Dev UI',
    'chess-puzzles':      'Chess Tactics',
    'furniture-assembly': '3D Spatial'
  };
  function evalTestsBadgeHtml(ev) {
    var what = EVAL_TESTS_LABEL[ev.slug] || ev.category || 'Capability';
    return '<span class="ml-tests-badge"><span class="ml-tests-k">Tests:</span> <strong>' + esc(what) + '</strong></span>';
  }

  function evalIconHtml(slug, category, size) {
    var paths = EVAL_ICONS[slug] || '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="m19 9-5 5-4-4-3 3"/>';
    var th = CAT_ICON_THEME[category] || { fg: '#3f3f46', bg: '#f4f4f5', bd: '#e4e4e7' };
    var sz = size || 13;
    return '<span class="ml-eval-ico-badge" style="color:' + th.fg + ';background:' + th.bg + ';border-color:' + th.bd + '" aria-hidden="true">' +
      '<svg width="' + sz + '" height="' + sz + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
        paths +
      '</svg></span>';
  }

  function labDot(provider, lg) {
    var info = providerInfo(provider);
    if (info.logo) {
      return '<span class="ml-lab-logo-wrap' + (lg ? ' is-lg' : '') + (info.mono ? ' is-mono-wrap' : '') + '" title="' + esc(provider || '') + '">' +
        '<img class="ml-lab-logo' + (info.mono ? ' is-mono' : '') + '" src="/logos/' + esc(info.logo) + '.svg" alt="' + esc(provider || '') + '" loading="lazy">' +
      '</span>';
    }
    return '<span class="ml-lab-dot' + (lg ? ' is-lg' : '') + '" style="background:' + esc(info.color) + '" title="' + esc(provider || '') + '">' + esc(info.abbr) + '</span>';
  }

  function fmtPrice(v) {
    if (v == null || isNaN(v)) return '—';
    if (v === 0) return '$0';
    if (v < 0.1) return '$' + v.toFixed(3);
    if (v < 10) return '$' + v.toFixed(2);
    return '$' + v.toFixed(1);
  }

  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function shortDate(d) {
    if (!d) return '';
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(d));
    if (!m) return d;
    var yr = parseInt(m[1], 10);
    var mo = MONTHS[parseInt(m[2], 10) - 1] || m[2];
    var day = parseInt(m[3], 10);
    var curYr = new Date().getFullYear();
    return yr === curYr ? (mo + ' ' + day) : (mo + ' ' + day + ', \'' + String(yr).slice(2));
  }

  function sparkSvg(vals, stroke, fill, w, h) {
    w = w || 86; h = h || 24;
    if (!vals || vals.length < 2) {
      return '<svg class="ml-spark-svg" viewBox="0 0 ' + w + ' ' + h + '" width="' + w + '" height="' + h + '"><line x1="2" y1="' + (h / 2) + '" x2="' + (w - 2) + '" y2="' + (h / 2) + '" stroke="#d6d0c4" stroke-dasharray="2 2"/></svg>';
    }
    var min = Math.min.apply(null, vals), max = Math.max.apply(null, vals);
    var span = (max - min) || 1;
    var padX = 2, padY = 3;
    var pts = vals.map(function (v, i) {
      var x = padX + (i / (vals.length - 1)) * (w - padX * 2);
      var y = h - padY - ((v - min) / span) * (h - padY * 2);
      return [x, y];
    });
    var line = pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    var area = 'M ' + pts[0][0].toFixed(1) + ',' + h + ' ' + pts.map(function (p) { return 'L ' + p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ') + ' L ' + pts[pts.length - 1][0].toFixed(1) + ',' + h + ' Z';
    var last = pts[pts.length - 1];
    return '<svg class="ml-spark-svg" viewBox="0 0 ' + w + ' ' + h + '" width="' + w + '" height="' + h + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<line class="ml-spark-base" x1="' + padX + '" y1="' + pts[0][1].toFixed(1) + '" x2="' + (w - padX) + '" y2="' + pts[0][1].toFixed(1) + '"/>' +
      '<path d="' + area + '" fill="' + (fill || 'rgba(31,122,63,0.10)') + '"/>' +
      '<polyline fill="none" stroke="' + (stroke || '#1f7a3f') + '" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" points="' + line + '"/>' +
      '<circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="2.3" fill="' + (stroke || '#1f7a3f') + '"/>' +
    '</svg>';
  }

  function fmtFrontierVal(v, unit) {
    if (v == null || isNaN(v)) return '—';
    if (unit === '$') return '$' + Math.round(v).toLocaleString();
    if (unit === '%') return (Math.round(v * 10) / 10) + '%';
    if (unit === 'hrs' || unit === 'h') return (Math.round(v * 10) / 10) + 'h';
    return String(Math.round(v * 10) / 10);
  }

  function renderFrontierLeaderCard(kind, pt, unit) {
    var isAll = kind === 'all';
    var badgeLbl = isAll ? '#1 Overall' : '#1 Open';
    if (!pt || !pt.model) {
      return '<div class="ml-frontier-lead is-' + kind + ' is-empty">' +
        '<span class="ml-frontier-lead-tag"><i class="ml-sw is-' + kind + '"></i>' + badgeLbl + '</span>' +
        '<div class="ml-frontier-lead-main"><span class="ml-frontier-lead-none">No open model yet</span></div>' +
      '</div>';
    }
    var slugAttr = pt.modelSlug ? ' data-ml-model="' + esc(pt.modelSlug) + '" role="button" tabindex="0"' : '';
    return '<div class="ml-frontier-lead is-' + kind + (pt.modelSlug ? ' is-clickable' : '') + '"' + slugAttr + '>' +
      '<div class="ml-frontier-lead-top">' +
        '<span class="ml-frontier-lead-tag"><i class="ml-sw is-' + kind + '"></i>' + badgeLbl + '</span>' +
        '<span class="ml-frontier-lead-score">' + esc(fmtFrontierVal(pt.score, unit)) + '</span>' +
      '</div>' +
      '<div class="ml-frontier-lead-main">' +
        labDot(pt.provider) +
        '<div class="ml-frontier-lead-txt">' +
          '<span class="ml-frontier-lead-model" title="' + esc(pt.model) + '">' + esc(pt.model) + '</span>' +
          '<span class="ml-frontier-lead-sub">' + esc(pt.provider || '') + (pt.date ? ' · ' + esc(shortDate(pt.date)) : '') + '</span>' +
        '</div>' +
      '</div>' +
    '</div>';
  }

  function frontierChartSvg(frontier, unit) {
    var pts = (frontier && frontier.points) || [];
    var opts = (frontier && frontier.openPoints) || [];
    if (pts.length < 2) {
      return '<div class="ml-empty-chart">Not enough dated history points for a curve yet.</div>';
    }
    var W = 460, H = 152, padL = 40, padR = 14, padT = 14, padB = 24;
    var plotW = W - padL - padR, plotH = H - padT - padB;

    var allScores = pts.map(function (p) { return p.score; }).concat(opts.map(function (p) { return p.score; }));
    var minY = Math.min.apply(null, allScores);
    var maxY = Math.max.apply(null, allScores);
    var pad = (maxY - minY) * 0.12 || 2;
    minY = Math.max(0, minY - pad);
    maxY = maxY + pad * 0.6;
    if (unit === '%' && maxY > 100) maxY = 100;
    var spanY = (maxY - minY) || 1;

    function toMs(d) {
      var t = Date.parse(d);
      return isNaN(t) ? 0 : t;
    }
    var allDates = pts.map(function (p) { return toMs(p.date); }).concat(opts.map(function (p) { return toMs(p.date); })).filter(Boolean);
    var minX = allDates.length ? Math.min.apply(null, allDates) : 0;
    var maxX = allDates.length ? Math.max.apply(null, allDates) : 1;
    var spanX = (maxX - minX) || 1;

    function xOf(p, idx, total) {
      var ms = toMs(p.date);
      if (ms && spanX > 1) return padL + ((ms - minX) / spanX) * plotW;
      return padL + (idx / Math.max(1, total - 1)) * plotW;
    }
    function yOf(sc) {
      return padT + (1 - (sc - minY) / spanY) * plotH;
    }

    function stepPath(list) {
      if (!list.length) return '';
      var parts = [];
      for (var i = 0; i < list.length; i++) {
        var x = xOf(list[i], i, list.length);
        var y = yOf(list[i].score);
        if (i === 0) {
          parts.push('M ' + x.toFixed(1) + ',' + y.toFixed(1));
        } else {
          var prevY = yOf(list[i - 1].score);
          parts.push('L ' + x.toFixed(1) + ',' + prevY.toFixed(1));
          parts.push('L ' + x.toFixed(1) + ',' + y.toFixed(1));
        }
      }
      return parts.join(' ');
    }

    var yTicks = [minY, (minY + maxY) / 2, maxY];
    var grid = yTicks.map(function (v) {
      var y = yOf(v);
      var lbl = unit === '$' ? '$' + Math.round(v).toLocaleString() : unit === '%' ? Math.round(v) + '%' : Math.round(v);
      return '<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + y.toFixed(1) + '" class="ml-chart-grid"/>' +
        '<text x="' + (padL - 5) + '" y="' + (y + 3).toFixed(1) + '" text-anchor="end" class="ml-chart-axis">' + esc(lbl) + '</text>';
    }).join('');

    var firstDate = pts[0].date || '';
    var midDate = pts[Math.floor(pts.length / 2)].date || '';
    var lastDate = pts[pts.length - 1].date || '';
    var xAxis =
      '<text x="' + padL + '" y="' + (H - 5) + '" text-anchor="start" class="ml-chart-axis">' + esc(firstDate.slice(0, 7)) + '</text>' +
      '<text x="' + (padL + plotW / 2).toFixed(1) + '" y="' + (H - 5) + '" text-anchor="middle" class="ml-chart-axis">' + esc(midDate.slice(0, 7)) + '</text>' +
      '<text x="' + (W - padR) + '" y="' + (H - 5) + '" text-anchor="end" class="ml-chart-axis">' + esc(lastDate.slice(0, 7)) + '</text>';

    var mainD = stepPath(pts);
    var firstX = xOf(pts[0], 0, pts.length);
    var lastX = xOf(pts[pts.length - 1], pts.length - 1, pts.length);
    var areaD = mainD + ' L ' + lastX.toFixed(1) + ',' + (H - padB) + ' L ' + firstX.toFixed(1) + ',' + (H - padB) + ' Z';
    var openD = opts.length >= 2 ? stepPath(opts) : '';

    var openDots = opts.map(function (p, i) {
      var x = xOf(p, i, opts.length);
      var y = yOf(p.score);
      var isLast = i === opts.length - 1;
      return '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (isLast ? 3.1 : 2.1) + '" fill="#2c46b8" stroke="#ffffff" stroke-width="1"/>';
    }).join('');

    var dots = pts.map(function (p, i) {
      var x = xOf(p, i, pts.length);
      var y = yOf(p.score);
      var isLast = i === pts.length - 1;
      return '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="' + (isLast ? 3.8 : 2.5) + '" fill="#1f7a3f" stroke="#ffffff" stroke-width="1.1"/>';
    }).join('');

    var latestAll = pts[pts.length - 1];
    var latestOpen = opts.length ? opts[opts.length - 1] : null;

    return '<svg id="ml-frontier-svg" class="ml-frontier-svg" viewBox="0 0 ' + W + ' ' + H + '" width="100%" data-min-x="' + minX + '" data-max-x="' + maxX + '" data-min-y="' + minY + '" data-max-y="' + maxY + '">' +
      grid +
      '<path d="' + areaD + '" fill="rgba(31,122,63,0.10)"/>' +
      (openD ? '<path d="' + openD + '" fill="none" stroke="#2c46b8" stroke-width="1.6" stroke-dasharray="4 3"/>' : '') +
      openDots +
      '<path d="' + mainD + '" fill="none" stroke="#1f7a3f" stroke-width="2.2" stroke-linejoin="round"/>' +
      dots +
      xAxis +
      '<line id="ml-frontier-crosshair" x1="0" y1="' + padT + '" x2="0" y2="' + (H - padB) + '" class="ml-frontier-crosshair" visibility="hidden"/>' +
      '<circle id="ml-frontier-active-open" cx="0" cy="0" r="4.5" fill="#2c46b8" stroke="#ffffff" stroke-width="1.8" visibility="hidden"/>' +
      '<circle id="ml-frontier-active-all" cx="0" cy="0" r="5" fill="#1f7a3f" stroke="#ffffff" stroke-width="1.8" visibility="hidden"/>' +
      '<rect id="ml-frontier-hover" x="' + padL + '" y="' + padT + '" width="' + plotW + '" height="' + plotH + '" fill="transparent" style="cursor:crosshair"/>' +
    '</svg>' +
    '<div id="ml-frontier-readout" class="ml-frontier-readout">' +
      '<div class="ml-frontier-stage-bar">' +
        '<span id="ml-frontier-stage-date" class="ml-frontier-stage-date">Latest · ' + esc(shortDate(lastDate) || lastDate) + '</span>' +
        '<span id="ml-frontier-stage-hint" class="ml-frontier-stage-hint">Hover chart to see who led at each stage</span>' +
      '</div>' +
      '<div id="ml-frontier-leads" class="ml-frontier-leads">' +
        renderFrontierLeaderCard('all', latestAll, unit) +
        renderFrontierLeaderCard('open', latestOpen, unit) +
      '</div>' +
    '</div>';
  }

  function wireFrontierChartHover() {
    var svg = document.getElementById('ml-frontier-svg');
    var hoverRect = document.getElementById('ml-frontier-hover');
    var crosshair = document.getElementById('ml-frontier-crosshair');
    var dotAll = document.getElementById('ml-frontier-active-all');
    var dotOpen = document.getElementById('ml-frontier-active-open');
    var dateEl = document.getElementById('ml-frontier-stage-date');
    var hintEl = document.getElementById('ml-frontier-stage-hint');
    var leadsEl = document.getElementById('ml-frontier-leads');
    if (!svg || !hoverRect || !crosshair || !leadsEl || !state.selectedEvalSlug) return;
    var data = state.evalDetailCache[state.selectedEvalSlug + '|' + state.range];
    if (!data || !data.frontier || !data.frontier.points || data.frontier.points.length < 2) return;

    var pts = data.frontier.points;
    var opts = data.frontier.openPoints || [];
    var unit = (data.eval && data.eval.unit) || '';
    var W = 460, H = 152, padL = 40, padR = 14, padT = 14, padB = 24;
    var plotW = W - padL - padR, plotH = H - padT - padB;
    var minX = parseFloat(svg.getAttribute('data-min-x')) || 0;
    var maxX = parseFloat(svg.getAttribute('data-max-x')) || 1;
    var minY = parseFloat(svg.getAttribute('data-min-y')) || 0;
    var maxY = parseFloat(svg.getAttribute('data-max-y')) || 1;
    var spanX = (maxX - minX) || 1;
    var spanY = (maxY - minY) || 1;

    function toMs(d) {
      var t = Date.parse(d);
      return isNaN(t) ? 0 : t;
    }
    function xOfMs(ms) {
      return padL + Math.max(0, Math.min(1, (ms - minX) / spanX)) * plotW;
    }
    function yOf(sc) {
      return padT + (1 - (sc - minY) / spanY) * plotH;
    }

    var latestAll = pts[pts.length - 1];
    var latestOpen = opts.length ? opts[opts.length - 1] : null;
    var defaultDateTxt = 'Latest · ' + (shortDate(latestAll.date) || latestAll.date);
    var defaultHintTxt = 'Hover chart to see who led at each stage';

    var milestones = pts.map(function (p, i) {
      var ms = toMs(p.date);
      return { ms: ms, x: xOfMs(ms), idx: i, date: p.date };
    });

    function leaderAt(list, targetMs) {
      if (!list.length) return null;
      var best = null;
      for (var i = 0; i < list.length; i++) {
        var ms = toMs(list[i].date);
        if (ms <= targetMs) best = list[i];
        else break;
      }
      return best;
    }

    var lastRenderKey = '';

    function applyAtClientX(clientX) {
      var rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      var svgX = ((clientX - rect.left) / rect.width) * W;
      var clampedX = Math.max(padL, Math.min(padL + plotW, svgX));
      var ratio = (clampedX - padL) / plotW;
      var targetMs = minX + ratio * spanX;

      // Magnetic snap to nearby overall SOTA milestones for crisp stage inspection
      var snapped = null;
      var bestDist = 11;
      for (var m = 0; m < milestones.length; m++) {
        var dist = Math.abs(milestones[m].x - clampedX);
        if (dist < bestDist) {
          bestDist = dist;
          snapped = milestones[m];
        }
      }
      if (snapped) {
        clampedX = snapped.x;
        targetMs = snapped.ms;
      }

      var allLead = leaderAt(pts, targetMs) || pts[0];
      var openLead = leaderAt(opts, targetMs);

      crosshair.setAttribute('x1', clampedX.toFixed(1));
      crosshair.setAttribute('x2', clampedX.toFixed(1));
      crosshair.setAttribute('visibility', 'visible');

      if (dotAll && allLead) {
        dotAll.setAttribute('cx', clampedX.toFixed(1));
        dotAll.setAttribute('cy', yOf(allLead.score).toFixed(1));
        dotAll.setAttribute('visibility', 'visible');
      }
      if (dotOpen) {
        if (openLead) {
          dotOpen.setAttribute('cx', clampedX.toFixed(1));
          dotOpen.setAttribute('cy', yOf(openLead.score).toFixed(1));
          dotOpen.setAttribute('visibility', 'visible');
        } else {
          dotOpen.setAttribute('visibility', 'hidden');
        }
      }

      var curIso = snapped ? snapped.date : new Date(targetMs).toISOString().slice(0, 10);
      if (dateEl) {
        dateEl.textContent = (snapped ? 'Milestone · ' : 'As of ') + shortDate(curIso);
        dateEl.classList.add('is-scrubbing');
      }
      if (hintEl) {
        var stageIdx = pts.indexOf(allLead);
        hintEl.textContent = snapped
          ? ('Stage ' + (stageIdx + 1) + ' of ' + pts.length + ' · New #1')
          : ('Stage ' + (stageIdx + 1) + ' of ' + pts.length);
      }

      var key = (allLead ? allLead.model + '|' + allLead.score : '') + '::' + (openLead ? openLead.model + '|' + openLead.score : '');
      if (key !== lastRenderKey) {
        lastRenderKey = key;
        leadsEl.innerHTML = renderFrontierLeaderCard('all', allLead, unit) + renderFrontierLeaderCard('open', openLead, unit);
      }
    }

    function resetReadout() {
      crosshair.setAttribute('visibility', 'hidden');
      if (dotAll) dotAll.setAttribute('visibility', 'hidden');
      if (dotOpen) dotOpen.setAttribute('visibility', 'hidden');
      if (dateEl) {
        dateEl.textContent = defaultDateTxt;
        dateEl.classList.remove('is-scrubbing');
      }
      if (hintEl) hintEl.textContent = defaultHintTxt;
      var defKey = (latestAll ? latestAll.model + '|' + latestAll.score : '') + '::' + (latestOpen ? latestOpen.model + '|' + latestOpen.score : '');
      if (lastRenderKey !== defKey) {
        lastRenderKey = defKey;
        leadsEl.innerHTML = renderFrontierLeaderCard('all', latestAll, unit) + renderFrontierLeaderCard('open', latestOpen, unit);
      }
    }

    hoverRect.addEventListener('mousemove', function (e) { applyAtClientX(e.clientX); });
    hoverRect.addEventListener('click', function (e) { applyAtClientX(e.clientX); });
    hoverRect.addEventListener('touchmove', function (e) {
      if (e.touches && e.touches[0]) applyAtClientX(e.touches[0].clientX);
    }, { passive: true });
    hoverRect.addEventListener('mouseleave', resetReadout);
  }

  function isDarkTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark';
  }
  var THEME_ICONS = {
    moon: '<svg class="theme-ico" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
    sun: '<svg class="theme-ico" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>'
  };
  function updateThemeToggle(btn) {
    if (!btn) btn = document.getElementById('theme-toggle');
    if (!btn) return;
    var dark = isDarkTheme();
    btn.innerHTML = dark ? THEME_ICONS.sun : THEME_ICONS.moon;
    btn.setAttribute('aria-pressed', dark ? 'true' : 'false');
    btn.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to night mode');
    btn.title = dark ? 'Switch to light mode' : 'Switch to night mode';
  }
  function setTheme(dark) {
    if (dark) document.documentElement.setAttribute('data-theme', 'dark');
    else document.documentElement.removeAttribute('data-theme');
    try { localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light'); } catch (_) {}
    updateThemeToggle();
  }

  var NAV_ICONS = {
    home: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
    new: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    threads: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z"/><path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"/></svg>',
    chat: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>',
    submit: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="M12 5v14"/></svg>'
  };
  var NAV_LABELS = { home: 'Home', new: 'New', threads: 'Threads', chat: 'Chat', submit: 'Submit' };

  /* Exact standard sticky topbar shared by tradernews.fyi and venturenews.fyi */
  function setupTopBar() {
    var headerRow = document.querySelector('#hnmain .hn-header-row');
    if (!headerRow || document.querySelector('.trader-topbar')) return;
    var bar = document.createElement('header'); bar.className = 'trader-topbar';
    var inner = document.createElement('div'); inner.className = 'trader-topbar-inner';
    var left = document.createElement('div'); left.className = 'trader-topbar-left';
    var navWrap = document.createElement('nav'); navWrap.className = 'trader-topbar-links';
    navWrap.setAttribute('aria-label', 'Primary navigation');
    var logoLink = headerRow.querySelector('td:first-child a');
    var brandSpan = headerRow.querySelector('.hn-brand-cell .pagetop');
    var accountSpan = headerRow.querySelector('.hn-account-cell .pagetop');
    if (logoLink) left.appendChild(logoLink);
    var path = (window.location && window.location.pathname || '/').replace(/\/+$/, '') || '/';
    var rawLinks = [];
    if (brandSpan) {
      var hnName = brandSpan.querySelector('.hnname');
      if (hnName) left.appendChild(hnName);
      var anchors = brandSpan.querySelectorAll('a');
      for (var i = 0; i < anchors.length; i++) rawLinks.push(anchors[i]);
    } else {
      var fb = document.createElement('b'); fb.className = 'hnname';
      var fa = document.createElement('a'); fa.href = '/'; fa.textContent = 'ML News';
      fb.appendChild(fa); left.appendChild(fb);
      [['Home', '/'], ['Chat', 'chat'], ['Submit', 'submit']].forEach(function (pair) {
        var a = document.createElement('a'); a.href = pair[1]; a.textContent = pair[0];
        rawLinks.push(a);
      });
    }
    rawLinks.forEach(function (a) {
      var key = (a.textContent || '').trim().toLowerCase();
      var href = a.getAttribute('href') || '';
      var isTopSel = !!(a.parentNode && a.parentNode.classList && a.parentNode.classList.contains('topsel'));
      var isActive = isTopSel
        || (key === 'home' && (path === '/' || path === '/news'))
        || (key === 'new' && path === '/newest')
        || (key === 'chat' && path === '/chat')
        || (key === 'submit' && (path === '/submit' || path === '/submitlink'))
        || (key === 'threads' && path === '/threads');
      var link = document.createElement('a');
      link.href = href;
      var safeKey = key.replace(/[^a-z0-9]+/g, '-');
      link.className = 'topbar-nav-link' + (safeKey ? ' is-' + safeKey : '') + (isActive ? ' is-active' : '');
      if (isActive) link.setAttribute('aria-current', 'page');
      var labelText = NAV_LABELS[key] || a.textContent.trim();
      link.setAttribute('aria-label', labelText);
      link.setAttribute('title', labelText);
      var icon = NAV_ICONS[key] || '';
      link.innerHTML = icon + '<span>' + esc(labelText) + '</span>';
      navWrap.appendChild(link);
    });
    var themeBtn = document.createElement('button');
    themeBtn.id = 'theme-toggle';
    themeBtn.type = 'button';
    themeBtn.className = 'theme-toggle-btn';
    updateThemeToggle(themeBtn);
    themeBtn.addEventListener('click', function () { setTheme(!isDarkTheme()); });
    left.appendChild(themeBtn);
    left.appendChild(navWrap);
    inner.appendChild(left);

    var right = document.createElement('div'); right.className = 'trader-topbar-right';
    var isSignedIn = Boolean(accountSpan && accountSpan.querySelector('#me'));
    [
      { href: 'https://tradernews.fyi', label: 'Trader News', cls: 'is-trader' },
      { href: 'https://venturenews.fyi', label: 'Venture News', cls: 'is-venture' },
      { href: 'https://f1news.fyi', label: 'F1 News', cls: 'is-f1' },
      { href: 'https://politicalnews.fyi', label: 'Political News', cls: 'is-political' }
    ].forEach(function (s) {
      var sisterLink = document.createElement('a');
      sisterLink.href = isSignedIn ? ('https://allthenews.fyi/go?to=' + encodeURIComponent(s.href + '/')) : s.href;
      sisterLink.target = '_blank';
      sisterLink.rel = 'noopener';
      sisterLink.className = 'topbar-sister-link ' + s.cls;
      sisterLink.innerHTML = '<span>' + esc(s.label) + '</span><svg class="topbar-sister-ico" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>';
      right.appendChild(sisterLink);
    });
    if (accountSpan) {
      var acctWrap = document.createElement('div'); acctWrap.className = 'trader-topbar-account';
      var meLink = accountSpan.querySelector('#me');
      var karmaEl = accountSpan.querySelector('#karma');
      var logoutLink = accountSpan.querySelector('#logout');
      var loginLink = accountSpan.querySelector('#login') || accountSpan.querySelector('a[href^="login"]');
      if (meLink) {
        var userPill = document.createElement('a');
        userPill.href = meLink.getAttribute('href') || '#';
        userPill.id = 'me';
        userPill.className = 'topbar-user-pill';
        var initial = (meLink.textContent || 'U').trim().charAt(0).toUpperCase();
        var karmaTxt = karmaEl ? karmaEl.textContent.trim() : '';
        userPill.innerHTML = '<span class="topbar-user-avatar">' + esc(initial) + '</span><span class="topbar-user-name">'
          + esc((meLink.textContent || '').trim()) + '</span>'
          + (karmaTxt ? '<span id="karma" class="topbar-user-karma">' + esc(karmaTxt) + '</span>' : '');
        acctWrap.appendChild(userPill);
        if (logoutLink) {
          var out = document.createElement('a');
          out.href = logoutLink.getAttribute('href') || 'logout';
          out.id = 'logout';
          out.className = 'topbar-auth-btn is-logout';
          out.textContent = 'Sign out';
          acctWrap.appendChild(out);
        }
      } else if (loginLink) {
        var sin = document.createElement('a');
        sin.href = loginLink.getAttribute('href') || 'login';
        sin.id = 'login';
        sin.className = 'topbar-auth-btn is-login' + (path === '/login' ? ' is-active' : '');
        sin.textContent = 'Sign in';
        acctWrap.appendChild(sin);
      } else {
        while (accountSpan.firstChild) acctWrap.appendChild(accountSpan.firstChild);
      }
      right.appendChild(acctWrap);
    }
    inner.appendChild(right);
    bar.appendChild(inner);
    document.body.insertBefore(bar, document.body.firstChild);
    document.body.classList.add('has-trader-topbar');
  }

  /* Mount right-hand sticky desktop split-screen layout (exact Trader News / Venture News shell) */
  function mountSplitLayout() {
    var main = document.getElementById('hnmain');
    var strip = document.getElementById('ml-strip');
    setupTopBar();
    if (!main || !strip || !main.parentNode || document.querySelector('.trader-layout')) return;

    var parent = main.parentNode;
    var layout = document.createElement('div');
    layout.className = 'trader-layout ml-layout';
    var newsPane = document.createElement('main');
    newsPane.className = 'trader-news-pane';
    var sidePane = document.createElement('aside');
    sidePane.className = 'trader-market-pane ml-side-pane';

    parent.insertBefore(layout, main);
    layout.appendChild(newsPane);
    layout.appendChild(sidePane);
    newsPane.appendChild(main);
    sidePane.appendChild(strip);

    var sidebarAd = document.getElementById('sponsor-sidebar') || main.querySelector('.ad-sidebar-card');
    if (sidebarAd) sidePane.appendChild(sidebarAd);
  }

  /* Data fetching */
  function fetchJson(url) {
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  function loadEvals() {
    var url = '/ml-evals?range=' + encodeURIComponent(state.range) +
              '&provider=' + encodeURIComponent(state.provider === 'All' ? '' : state.provider) +
              '&q=' + encodeURIComponent(state.query);
    state.loading = true;
    render();
    fetchJson(url).then(function (data) {
      state.loading = false;
      state.evalsData = data;
      state.error = data && data.ok === false ? (data.error || 'Unavailable') : '';
      render();
    }).catch(function (err) {
      state.loading = false;
      state.error = 'Could not load ML evals (' + err.message + ')';
      render();
    });
  }

  var sdocSdkPromise = null;
  var activeSdocView = null;
  var sdocRenderSeq = 0;

  function loadSdocSdk() {
    if (!sdocSdkPromise) {
      sdocSdkPromise = import('/sdoc-sdk/smalldocs.js');
    }
    return sdocSdkPromise;
  }

  function destroySdocView() {
    if (activeSdocView && typeof activeSdocView.destroy === 'function') {
      try { activeSdocView.destroy(); } catch (_) {}
    }
    activeSdocView = null;
  }

  function openSlideDeck(slug, slideIdx) {
    state.deckOpen = true;
    state.deckEvalSlug = slug;
    state.deckSlideIdx = slideIdx || 0;
    var key = slug + '|' + state.range;
    if (state.evalDetailCache[key]) {
      renderSlideDeckModal();
      return;
    }
    renderSlideDeckModal();
    fetchJson('/ml-eval?slug=' + encodeURIComponent(slug) + '&range=' + encodeURIComponent(state.range)).then(function (data) {
      if (data && data.ok) state.evalDetailCache[key] = data;
      if (state.deckOpen && state.deckEvalSlug === slug) renderSlideDeckModal();
    }).catch(function () {});
  }

  function closeSlideDeck() {
    state.deckOpen = false;
    destroySdocView();
    var existing = document.getElementById('ml-deck-modal');
    if (existing) existing.remove();
  }

  function renderSlideDeckModal() {
    if (!state.deckOpen || !state.deckEvalSlug) {
      closeSlideDeck();
      return;
    }
    var modal = document.getElementById('ml-deck-modal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'ml-deck-modal';
      modal.className = 'ml-deck-backdrop';
      modal.setAttribute('role', 'dialog');
      modal.setAttribute('aria-modal', 'true');
      document.body.appendChild(modal);
    }

    var key = state.deckEvalSlug + '|' + state.range;
    var data = state.evalDetailCache[key];
    if (!data || !data.eval) {
      modal.innerHTML = '<div class="ml-deck-shell"><div class="ml-deck-loading">Loading visual walkthrough…</div></div>';
      return;
    }

    var ev = data.eval;
    var slides = (ev.explainer && ev.explainer.slides) || [];
    if (!slides.length) {
      slides = [{ kicker: 'Overview', title: ev.name, markdown: (ev.explainer && ev.explainer.plainEnglish) || '' }];
    }
    if (state.deckSlideIdx < 0) state.deckSlideIdx = 0;
    if (state.deckSlideIdx >= slides.length) state.deckSlideIdx = slides.length - 1;

    var cur = slides[state.deckSlideIdx];
    var isFirst = state.deckSlideIdx === 0;
    var isLast = state.deckSlideIdx === slides.length - 1;

    modal.innerHTML = '' +
      '<div class="ml-deck-shell">' +
        '<div class="ml-deck-header">' +
          '<div class="ml-deck-head-left">' +
            evalIconHtml(ev.slug, ev.category, 14) +
            '<span class="ml-deck-eval-name">' + esc(ev.name) + '</span>' +
            '<span class="ml-cat-tag">' + esc(ev.category) + '</span>' +
            '<span class="ml-deck-count">' + (state.deckSlideIdx + 1) + ' / ' + slides.length + '</span>' +
          '</div>' +
          '<button type="button" class="ml-deck-close" data-ml-deck-close="1" title="Close (Esc)" aria-label="Close">×</button>' +
        '</div>' +

        '<div class="ml-deck-stepper" role="tablist">' +
          slides.map(function (sl, idx) {
            return '<button type="button" class="ml-deck-step' + (idx === state.deckSlideIdx ? ' is-active' : idx < state.deckSlideIdx ? ' is-done' : '') + '" data-ml-deck-goto="' + idx + '">' +
              '<span class="ml-step-num">' + (idx + 1) + '</span>' +
              '<span>' + esc(sl.kicker) + '</span>' +
            '</button>';
          }).join('') +
        '</div>' +

        '<div class="ml-deck-stage">' +
          '<div class="ml-slide-kicker">' + esc(cur.kicker) + '</div>' +
          '<h2 class="ml-slide-title">' + esc(cur.title) + '</h2>' +
          '<div id="ml-sdoc-canvas" class="ml-sdoc-canvas"><div class="ml-deck-loading">Rendering slide…</div></div>' +
        '</div>' +

        '<div class="ml-deck-footer">' +
          '<button type="button" class="ml-deck-nav" data-ml-deck-prev="1"' + (isFirst ? ' disabled' : '') + '>← Prev</button>' +
          '<div class="ml-deck-meta"><span>Use ← → keys</span> · <span class="ml-sdoc-badge">Rendered with SmallDocs SDK</span></div>' +
          (isLast
            ? '<button type="button" class="ml-deck-nav is-primary" data-ml-deck-finish="1">View Leaderboard →</button>'
            : '<button type="button" class="ml-deck-nav is-primary" data-ml-deck-next="1">Next →</button>') +
        '</div>' +
      '</div>';

    var seq = ++sdocRenderSeq;
    destroySdocView();
    var canvas = document.getElementById('ml-sdoc-canvas');
    if (!canvas) return;

    loadSdocSdk().then(function (sdk) {
      if (seq !== sdocRenderSeq || !state.deckOpen) return;
      return sdk.render(canvas, cur.markdown || '', {
        navigation: false,
        runnableHtml: true,
        sections: { collapsible: false, defaultOpen: true },
        controls: { copy: true, fullscreen: true, download: false }
      });
    }).then(function (view) {
      if (!view) return;
      if (seq !== sdocRenderSeq || !state.deckOpen) {
        try { view.destroy(); } catch (_) {}
        return;
      }
      activeSdocView = view;
    }).catch(function (err) {
      if (seq !== sdocRenderSeq || !canvas) return;
      canvas.innerHTML = '<div class="ml-deck-fallback">' + esc(cur.markdown || '') + '<div class="ml-muted-xs" style="margin-top:8px">SDK fallback: ' + esc(err && err.message ? err.message : 'unavailable') + '</div></div>';
    });
  }

  function loadSingleEval(slug, openDeck) {
    state.selectedEvalSlug = slug;
    state.selectedModelSlug = null;
    if (openDeck) {
      openSlideDeck(slug, 0);
      return;
    }
    var key = slug + '|' + state.range;
    if (state.evalDetailCache[key]) {
      render();
      return;
    }
    state.loading = true;
    render();
    fetchJson('/ml-eval?slug=' + encodeURIComponent(slug) + '&range=' + encodeURIComponent(state.range)).then(function (data) {
      state.loading = false;
      if (data && data.ok) state.evalDetailCache[key] = data;
      render();
    }).catch(function () {
      state.loading = false;
      render();
    });
  }

  function loadModelDetail(slug) {
    state.selectedModelSlug = slug;
    if (state.modelDetailCache[slug]) {
      render();
      return;
    }
    state.loading = true;
    render();
    fetchJson('/ml-model?slug=' + encodeURIComponent(slug)).then(function (data) {
      state.loading = false;
      if (data && data.ok) state.modelDetailCache[slug] = data;
      render();
    }).catch(function () {
      state.loading = false;
      render();
    });
  }

  function loadPricing() {
    var url = '/ml-pricing?provider=' + encodeURIComponent(state.provider === 'All' ? '' : state.provider) +
              '&access=' + encodeURIComponent(state.access) +
              '&sort=' + encodeURIComponent(state.pricingSort) +
              '&q=' + encodeURIComponent(state.query);
    state.loading = true;
    render();
    fetchJson(url).then(function (data) {
      state.loading = false;
      state.pricingData = data;
      render();
    }).catch(function () {
      state.loading = false;
      render();
    });
  }

  function loadTraffic() {
    var url = '/ml-traffic?range=' + encodeURIComponent(state.range) +
              '&provider=' + encodeURIComponent(state.provider === 'All' ? '' : state.provider) +
              '&access=' + encodeURIComponent(state.access) +
              '&sort=' + encodeURIComponent(state.trafficSort) +
              '&q=' + encodeURIComponent(state.query);
    state.loading = true;
    render();
    fetchJson(url).then(function (data) {
      state.loading = false;
      state.trafficData = data;
      render();
    }).catch(function () {
      state.loading = false;
      render();
    });
  }

  function loadReleases() {
    var url = '/ml-releases?provider=' + encodeURIComponent(state.provider === 'All' ? '' : state.provider) +
              '&access=' + encodeURIComponent(state.access) +
              '&q=' + encodeURIComponent(state.query);
    state.loading = true;
    render();
    fetchJson(url).then(function (data) {
      state.loading = false;
      state.releasesData = data;
      render();
    }).catch(function () {
      state.loading = false;
      render();
    });
  }

  function refreshActiveTab() {
    if (state.selectedModelSlug) { loadModelDetail(state.selectedModelSlug); return; }
    if (state.tab === 'evals') {
      if (state.selectedEvalSlug) loadSingleEval(state.selectedEvalSlug, false);
      else loadEvals();
    } else if (state.tab === 'traffic') {
      loadTraffic();
    } else if (state.tab === 'pricing') {
      loadPricing();
    } else {
      loadReleases();
    }
  }

  function activeFilterCount() {
    var n = 0;
    if (state.provider !== 'All') n++;
    if (state.access !== 'all') n++;
    if (state.tab === 'evals' && !state.selectedEvalSlug && !state.selectedModelSlug && state.category !== 'All') n++;
    if (state.tab === 'releases' && !state.selectedModelSlug && state.releaseTag !== 'All') n++;
    return n;
  }

  function renderActiveFilterStrip() {
    var chips = [];
    if (state.tab === 'evals' && !state.selectedEvalSlug && !state.selectedModelSlug && state.category !== 'All') {
      chips.push('<button type="button" class="ml-active-chip" data-ml-cat="All">' + esc(state.category === 'Pinned' ? '★ Pinned' : state.category) + ' <span aria-hidden="true">×</span></button>');
    }
    if (state.tab === 'releases' && !state.selectedModelSlug && state.releaseTag !== 'All') {
      chips.push('<button type="button" class="ml-active-chip" data-ml-rtag="All">' + esc(state.releaseTag) + ' <span aria-hidden="true">×</span></button>');
    }
    if (state.provider !== 'All') {
      chips.push('<button type="button" class="ml-active-chip" data-ml-prov="All">Lab: ' + esc(state.provider) + ' <span aria-hidden="true">×</span></button>');
    }
    if (state.access !== 'all') {
      chips.push('<button type="button" class="ml-active-chip" data-ml-access="all">' + (state.access === 'open' ? 'Open weights' : 'Proprietary API') + ' <span aria-hidden="true">×</span></button>');
    }
    if (!chips.length) return '';
    return '<div class="ml-active-filters">' +
      chips.join('') +
      '<button type="button" class="ml-active-clear" data-ml-reset="1">Clear all</button>' +
    '</div>';
  }

  /* Tight 2-Row Venture News / Trader News Header + Floating Filters Popover */
  function renderShellHeader() {
    var providers = (state.evalsData && state.evalsData.providers) || ['OpenAI', 'Anthropic', 'Google', 'DeepSeek', 'Qwen', 'xAI', 'Meta', 'Mistral'];
    var fCount = activeFilterCount();
    var showViewToggle = state.tab === 'evals' && !state.selectedModelSlug;
    var activeView = state.selectedEvalSlug ? state.evalInnerView : state.viewMode;
    var cats = ['All', 'Coding', 'Reasoning', 'Agents', 'Science', 'Truth & Knowledge', 'Arena', 'Games & Spatial', 'Composite'];
    var pinCount = Object.keys(state.pinned).filter(function (k) { return state.pinned[k]; }).length;
    var tagFilters = ['All', 'Reasoning', 'Vision', 'Tool Use', 'Audio', 'Video', '1M+ Ctx', 'Free'];
    var evalTotal = (state.evalsData && state.evalsData.evals && state.evalsData.evals.length) || 20;

    var searchPlaceholder = state.tab === 'traffic' ? 'Search models or labs…'
      : state.tab === 'pricing' ? 'Search models or pricing…'
      : state.tab === 'releases' ? 'Search releases…'
      : 'Search models or evals…';

    var fsIcon = state.expanded
      ? '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="14" x2="21" y1="10" y2="3"/><line x1="3" x2="10" y1="21" y2="14"/></svg>'
      : '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" x2="14" y1="3" y2="10"/><line x1="3" x2="10" y1="21" y2="14"/></svg>';

    var searchIcon = '<svg class="ml-search-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>';
    var filterIcon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="21" x2="14" y1="4" y2="4"/><line x1="10" x2="3" y1="4" y2="4"/><line x1="21" x2="12" y1="12" y2="12"/><line x1="8" x2="3" y1="12" y2="12"/><line x1="21" x2="16" y1="20" y2="20"/><line x1="12" x2="3" y1="20" y2="20"/><line x1="14" x2="14" y1="2" y2="6"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="16" x2="16" y1="18" y2="22"/></svg>';
    var gridIcon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>';
    var listIcon = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>';

    var popoverHtml = '';
    if (state.filtersOpen) {
      popoverHtml = '' +
        '<div id="ml-filters-popover" class="ml-filters-popover" role="dialog" aria-label="Filters">' +
          '<div class="ml-fp-row">' +
            '<div class="ml-fp-group">' +
              '<label class="ml-fp-label" for="ml-prov-select">Lab</label>' +
              '<select id="ml-prov-select" class="ml-prov-select">' +
                '<option value="All"' + (state.provider === 'All' ? ' selected' : '') + '>All labs</option>' +
                providers.map(function (p) {
                  return '<option value="' + esc(p) + '"' + (state.provider === p ? ' selected' : '') + '>' + esc(p) + '</option>';
                }).join('') +
              '</select>' +
            '</div>' +
            '<div class="ml-fp-group">' +
              '<span class="ml-fp-label">Weights</span>' +
              '<div class="ml-access-seg">' +
                [['all', 'All'], ['open', 'Open'], ['api', 'API']].map(function (p) {
                  return '<button type="button" class="ml-access-btn' + (state.access === p[0] ? ' is-selected' : '') + '" data-ml-access="' + p[0] + '">' + p[1] + '</button>';
                }).join('') +
              '</div>' +
            '</div>' +
          '</div>' +
          (state.tab === 'evals' && !state.selectedEvalSlug && !state.selectedModelSlug ? (
            '<div class="ml-fp-section">' +
              '<span class="ml-fp-label">Benchmark Category</span>' +
              '<div class="ml-cat-row">' +
                cats.map(function (c) {
                  return '<button type="button" class="ml-cat-pill' + (state.category === c ? ' is-selected' : '') + '" data-ml-cat="' + esc(c) + '">' + esc(c === 'All' ? 'All (' + evalTotal + ')' : c) + '</button>';
                }).join('') +
                (pinCount ? '<button type="button" class="ml-cat-pill' + (state.category === 'Pinned' ? ' is-selected' : '') + '" data-ml-cat="Pinned">★ Pinned (' + pinCount + ')</button>' : '') +
              '</div>' +
            '</div>'
          ) : '') +
          (state.tab === 'releases' && !state.selectedModelSlug ? (
            '<div class="ml-fp-section">' +
              '<span class="ml-fp-label">Capabilities</span>' +
              '<div class="ml-cat-row">' +
                tagFilters.map(function (t) {
                  return '<button type="button" class="ml-cat-pill' + (state.releaseTag === t ? ' is-selected' : '') + '" data-ml-rtag="' + esc(t) + '">' + esc(t) + '</button>';
                }).join('') +
              '</div>' +
            '</div>'
          ) : '') +
          '<div class="ml-fp-foot">' +
            '<button type="button" class="ml-clear-link" data-ml-reset="1">Reset all</button>' +
            '<button type="button" class="ml-fp-done" data-ml-filters-close="1">Done</button>' +
          '</div>' +
        '</div>';
    }

    var chevUp = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>';
    var slimIcon = state.slim
      ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M15 3v18"/><path d="m10 15-3-3 3-3"/></svg>'
      : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M15 3v18"/><path d="m8 9 3 3-3 3"/></svg>';

    return '' +
      '<div class="ml-hdr">' +
        '<div class="ml-hdr-row1">' +
          '<div class="ml-hdr-left">' +
            '<div class="pane-size-group" role="group" aria-label="Panel width">' +
              '<button type="button" class="pane-size-btn' + (state.slim && !state.expanded ? ' is-active' : '') + '" data-ml-slim="1" title="' + (state.slim ? 'Default split width' : 'Narrow sidebar (wider article feed)') + '" aria-label="' + (state.slim ? 'Default split width' : 'Narrow sidebar') + '" aria-pressed="' + (state.slim && !state.expanded ? 'true' : 'false') + '">' + slimIcon + '</button>' +
              '<button type="button" class="pane-size-btn' + (state.expanded ? ' is-active' : '') + '" data-ml-expand="1" title="' + (state.expanded ? 'Exit full screen (Esc)' : 'Full screen') + '" aria-label="' + (state.expanded ? 'Exit full screen' : 'Full screen') + '" aria-pressed="' + (state.expanded ? 'true' : 'false') + '">' + fsIcon + '</button>' +
            '</div>' +
            '<button type="button" class="ml-mob-toggle" data-ml-mob-toggle="1" aria-expanded="true" title="Hide ML Evals panel">' +
              chevUp + '<span>Hide</span>' +
            '</button>' +
            '<div class="ml-seg-tabs" role="tablist">' +
              '<button type="button" class="ml-seg-tab' + (state.tab === 'evals' ? ' is-active' : '') + '" data-ml-tab="evals">Evals</button>' +
              '<button type="button" class="ml-seg-tab' + (state.tab === 'traffic' ? ' is-active' : '') + '" data-ml-tab="traffic">Traffic</button>' +
              '<button type="button" class="ml-seg-tab' + (state.tab === 'pricing' ? ' is-active' : '') + '" data-ml-tab="pricing">Pricing</button>' +
              '<button type="button" class="ml-seg-tab' + (state.tab === 'releases' ? ' is-active' : '') + '" data-ml-tab="releases">Releases</button>' +
            '</div>' +
          '</div>' +
          '<div class="ml-seg-range" role="group" aria-label="Timeframe">' +
            [['3m', '3M'], ['6m', '6M'], ['1y', '1Y'], ['all', 'All']].map(function (r) {
              return '<button type="button" class="ml-seg-rbtn' + (state.range === r[0] ? ' is-selected' : '') + '" data-ml-range="' + r[0] + '">' + r[1] + '</button>';
            }).join('') +
          '</div>' +
        '</div>' +

        '<div class="ml-hdr-row2">' +
          '<div class="ml-search-wrap">' +
            searchIcon +
            '<input id="ml-global-search" type="text" class="ml-search-input" placeholder="' + searchPlaceholder + '" value="' + esc(state.query) + '" autocomplete="off">' +
            (state.query ? '<button type="button" class="ml-search-clear" data-ml-clear-q="1" aria-label="Clear search">×</button>' : '') +
          '</div>' +
          '<div class="ml-hdr-tools">' +
            '<div class="ml-filters-wrap">' +
              '<button type="button" class="ml-filters-btn' + (state.filtersOpen || fCount > 0 ? ' is-active' : '') + '" data-ml-filters-toggle="1" aria-expanded="' + (state.filtersOpen ? 'true' : 'false') + '">' +
                filterIcon + '<span>Filters</span>' +
                (fCount > 0 ? '<span class="ml-filters-count">' + fCount + '</span>' : '') +
              '</button>' +
              popoverHtml +
            '</div>' +
            (showViewToggle ? (
              '<div class="ml-icon-seg" role="group" aria-label="View mode">' +
                '<button type="button" class="ml-icon-btn' + (activeView === 'tiles' ? ' is-selected' : '') + '" data-ml-view="tiles" title="Tiles view" aria-label="Tiles view">' + gridIcon + '</button>' +
                '<button type="button" class="ml-icon-btn' + (activeView === 'list' ? ' is-selected' : '') + '" data-ml-view="list" title="List view" aria-label="List view">' + listIcon + '</button>' +
              '</div>'
            ) : '') +
          '</div>' +
        '</div>' +
      '</div>';
  }

  /* LEVEL 0: All Evals (Tiles default, sorted by most recent frontier change, with updates inside each square) */
  function renderEvalsOverview() {
    var data = state.evalsData;
    if (!data || !data.evals) {
      return '<div class="ml-loading">' + esc(state.error || 'Loading live Epoch AI benchmarks…') + '</div>';
    }

    var hasFocus = state.provider !== 'All' || !!state.query.trim();

    var evals = data.evals.filter(function (ev) {
      if (state.category === 'Pinned' && !state.pinned[ev.slug]) return false;
      if (state.category !== 'All' && state.category !== 'Pinned' && ev.category !== state.category) return false;
      if (state.access === 'open' && !ev.openLeader) return false;
      if (hasFocus && !ev.matched && ev.name.toLowerCase().indexOf(state.query.trim().toLowerCase()) < 0) return false;
      return true;
    });

    // Provider summary banner when a lab is selected
    var provBanner = '';
    if (state.provider !== 'All') {
      var rank1 = 0, top3 = 0, evaluated = 0;
      evals.forEach(function (ev) {
        if (ev.matched) {
          evaluated++;
          if (ev.matched.rank === 1) rank1++;
          if (ev.matched.rank <= 3) top3++;
        }
      });
      provBanner = '' +
        '<div class="ml-prov-banner">' +
          '<div class="ml-prov-banner-left">' +
            labDot(state.provider, true) +
            '<div>' +
              '<strong>' + esc(state.provider) + ' across ' + evaluated + ' evals</strong>' +
              '<div class="ml-muted-xs">#1 Leader on <b>' + rank1 + '</b> · Top-3 on <b>' + top3 + '</b></div>' +
            '</div>' +
          '</div>' +
          '<button type="button" class="ml-clear-link" data-ml-prov="All">Clear</button>' +
        '</div>';
    }

    var filterStrip = renderActiveFilterStrip();

    if (!evals.length) {
      return filterStrip + provBanner + '<div class="ml-empty">No benchmarks match your current filter. <button type="button" class="ml-clear-link" data-ml-reset="1">Reset filters</button></div>';
    }

    function tileUpdateHtml(ev) {
      var re = ev.recentEvent;
      if (!re) return '';
      var isOpenMv = re.type === 'NEW_OPEN_LEADER';
      var kind = isOpenMv ? 'Open #1' : 'New #1';
      var cls = 'ml-tile-update' + (re.isFresh ? (isOpenMv ? ' is-open' : ' is-fresh') : '');
      var deltaStr = re.deltaDisplay && re.deltaDisplay !== '0' ? (' ' + re.deltaDisplay) : '';
      return '<div class="' + cls + '" title="' + esc(re.summary || '') + '">' +
        '<span class="ml-tile-upd-tag">▲ ' + kind + '</span>' +
        '<span class="ml-tile-upd-meta">' + esc(shortDate(re.date)) + esc(deltaStr) + '</span>' +
      '</div>';
    }

    var contentHtml = '';
    if (state.viewMode === 'tiles') {
      /* DEFAULT on Level 0: Spacious rounded-square sparkline tiles with Lucide icons + embedded recent move */
      contentHtml = '<div class="mkt-tile-grid ml-tile-grid">' + evals.map(function (ev) {
        var focus = hasFocus && ev.matched;
        var isFresh = ev.recentEvent && ev.recentEvent.isFresh;
        var pinned = !!state.pinned[ev.slug];
        var primaryScore = focus ? ev.matched.scoreDisplay : (state.access === 'open' && ev.openLeader ? ev.openLeader.scoreDisplay : ev.leader.scoreDisplay);
        var primaryModel = focus ? ev.matched.modelName : (state.access === 'open' && ev.openLeader ? ev.openLeader.modelName : ev.leader.modelName);
        var primaryProv = focus ? ev.matched.provider : (state.access === 'open' && ev.openLeader ? ev.openLeader.provider : ev.leader.provider);
        var rightDelta = focus ? ('#' + ev.matched.rank + (ev.matched.rank === 1 ? ' #1' : ' · ' + ev.matched.gapDisplay)) : ev.periodDeltaDisplay;
        return '' +
          '<div class="mkt-chart-tile ml-eval-tile' + (isFresh || (focus && ev.matched.rank === 1) ? ' is-pos' : '') + '" data-ml-eval="' + esc(ev.slug) + '" role="button" tabindex="0">' +
            '<div>' +
              '<div class="mkt-tile-top">' +
                '<div class="ml-tile-head-id">' +
                  evalIconHtml(ev.slug, ev.category, 15) +
                  '<span class="mkt-tile-name">' + esc(ev.shortName) + '</span>' +
                '</div>' +
                '<button type="button" class="ml-pin-btn' + (pinned ? ' is-pinned' : '') + '" data-ml-pin="' + esc(ev.slug) + '" title="Pin eval">' + (pinned ? '★' : '☆') + '</button>' +
              '</div>' +
              '<div class="mkt-tile-sub">' +
                evalTestsBadgeHtml(ev) +
                '<button type="button" class="ml-explain-mini" data-ml-explain="' + esc(ev.slug) + '" title="Visual walkthrough + toy &amp; real examples">ⓘ Explain</button>' +
              '</div>' +
            '</div>' +
            '<div class="mkt-tile-spark">' + sparkSvg(ev.sparkPoints, isFresh ? '#1f7a3f' : '#2c46b8', isFresh ? 'rgba(31,122,63,0.10)' : 'rgba(44,70,184,0.08)', 180, 36) + '</div>' +
            '<div>' +
              '<div class="mkt-tile-bot">' +
                '<span class="mkt-tile-price">' + esc(primaryScore) + '</span>' +
                '<span class="mkt-tile-chg ' + (focus && ev.matched.rank > 1 ? 'is-muted' : 'is-up') + '">' + esc(rightDelta) + '</span>' +
              '</div>' +
              '<div class="ml-tile-leader">' + labDot(primaryProv) + '<span>' + esc(primaryModel) + '</span></div>' +
              tileUpdateHtml(ev) +
            '</div>' +
          '</div>';
      }).join('') + '</div>';
    } else {
      /* Alternate List View on Level 0 */
      contentHtml = '' +
        '<table class="ml-table ml-evals-table">' +
          '<thead><tr>' +
            '<th>Benchmark</th>' +
            '<th>' + (hasFocus ? esc(state.provider !== 'All' ? state.provider + ' Best' : 'Matched Model') : (state.access === 'open' ? '#1 Open Model' : '#1 Leader')) + '</th>' +
            '<th class="num">' + (hasFocus ? 'Score / Rank' : 'Score / Δ') + '</th>' +
          '</tr></thead>' +
          '<tbody>' +
            evals.map(function (ev) {
              var focus = hasFocus && ev.matched;
              var isFresh = ev.recentEvent && ev.recentEvent.isFresh;
              var pinned = !!state.pinned[ev.slug];
              var showModel = focus ? ev.matched : (state.access === 'open' && ev.openLeader ? ev.openLeader : ev.leader);
              var rowCls = (focus && ev.matched.rank === 1) || (!focus && isFresh) ? ' is-fresh-row' : '';
              var updTxt = ev.recentEvent ? ('▲ ' + shortDate(ev.recentEvent.date)) : '';
              return '' +
                '<tr class="ml-eval-row' + rowCls + '" data-ml-eval="' + esc(ev.slug) + '">' +
                  '<td class="ml-eval-name-cell">' +
                    '<div class="ml-eval-row-top">' +
                      '<button type="button" class="ml-pin-btn' + (pinned ? ' is-pinned' : '') + '" data-ml-pin="' + esc(ev.slug) + '" title="Pin">' + (pinned ? '★' : '☆') + '</button>' +
                      evalIconHtml(ev.slug, ev.category, 14) +
                      '<span class="ml-eval-title">' + esc(ev.shortName || ev.name) + '</span>' +
                    '</div>' +
                    '<div class="ml-eval-row-sub">' +
                      evalTestsBadgeHtml(ev) +
                      (updTxt ? '<span class="' + (isFresh ? 'is-up' : 'ml-muted-num') + '">' + esc(updTxt) + '</span>' : '') +
                      '<button type="button" class="ml-explain-mini" data-ml-explain="' + esc(ev.slug) + '" title="Visual walkthrough">ⓘ Explain</button>' +
                    '</div>' +
                  '</td>' +
                  '<td class="ml-leader-cell">' +
                    '<div class="ml-model-inline">' +
                      labDot(showModel.provider) +
                      '<div class="ml-model-txt">' +
                        '<div class="ml-model-nm">' + esc(showModel.modelName) + '</div>' +
                        '<div class="ml-model-sub">' + esc(showModel.provider) + (showModel.releaseDate ? ' · ' + esc(shortDate(showModel.releaseDate)) : '') + '</div>' +
                      '</div>' +
                    '</div>' +
                  '</td>' +
                  '<td class="num ml-score-cell">' +
                    '<div class="ml-score-top">' +
                      (focus ? '<span class="ml-rank-pill' + (ev.matched.rank === 1 ? ' is-gold' : ev.matched.rank <= 3 ? ' is-top3' : '') + '">#' + ev.matched.rank + '</span> ' : '') +
                      '<strong>' + esc(showModel.scoreDisplay) + '</strong>' +
                    '</div>' +
                    '<div class="ml-score-bot">' +
                      (focus
                        ? '<span class="' + (ev.matched.rank === 1 ? 'is-up' : 'ml-gap-sub') + '">' + esc(ev.matched.gapDisplay) + '</span>'
                        : '<span class="ml-delta-val' + (ev.periodDelta > 0 ? ' is-up' : '') + '">' + esc(ev.periodDeltaDisplay) + '</span>') +
                    '</div>' +
                  '</td>' +
                '</tr>';
            }).join('') +
          '</tbody>' +
        '</table>';
    }

    return filterStrip + provBanner + contentHtml +
      '<div class="ml-foot">' +
        '<span>Sorted by most recent #1 change · Click any eval for details</span>' +
        '<span>Epoch AI (CC BY 4.0) · ' + esc(data.syncedAt || 'live') + '</span>' +
      '</div>';
  }

  /* LEVEL 1: Inside a Single Eval (Explainer, SOTA Chart, Readable Recent Moves, Eval-Tied Leaderboard) */
  function renderEvalDetail() {
    var key = state.selectedEvalSlug + '|' + state.range;
    var data = state.evalDetailCache[key];
    if (!data || !data.eval) {
      return '<div class="ml-loading">Loading benchmark details…</div>';
    }
    var ev = data.eval;
    var ex = ev.explainer;
    var entries = (data.entries || []).filter(function (row) {
      if (state.provider !== 'All' && row.provider !== state.provider) return false;
      if (state.access === 'open' && !row.isOpen) return false;
      if (state.access === 'api' && row.isOpen) return false;
      if (state.query.trim()) {
        var q = state.query.trim().toLowerCase();
        if (row.modelName.toLowerCase().indexOf(q) < 0 && row.provider.toLowerCase().indexOf(q) < 0) return false;
      }
      return true;
    });

    /* Clean Benchmark Explainer Banner -> launches Big Visual Slide Deck (SmallDocs SDK) */
    var slideCount = (ex.slides && ex.slides.length) || 4;
    var explainerCard = '' +
      '<section class="ml-explainer-launch">' +
        '<div class="ml-explainer-launch-copy">' +
          '<div class="ml-explainer-kicker">✦ What is ' + esc(ev.shortName) + '?</div>' +
          '<p class="ml-explainer-plain">' + esc(ex.plainEnglish) + '</p>' +
        '</div>' +
        '<button type="button" class="ml-launch-slides-btn" data-ml-open-deck="' + esc(ev.slug) + '">' +
          '▶ Visual walkthrough (' + slideCount + ' slides)' +
        '</button>' +
      '</section>';

    /* Clear, Easy-to-Read Recent Frontier Moves inside this eval */
    var events = (data.events || []).slice(0, 4);
    var eventsHtml = events.length ? (
      '<div class="ml-diff-box">' +
        '<div class="ml-diff-title">Recent Lead Changes</div>' +
        '<div class="ml-move-list">' +
          events.map(function (item) {
            var isOpenMv = item.type === 'NEW_OPEN_LEADER';
            var badge = isOpenMv ? 'Open #1' : 'New #1';
            var overTxt = item.prevModelName ? (' over ' + item.prevModelName) : '';
            var deltaPart = item.deltaDisplay && item.deltaDisplay !== '0' ? (' (' + item.deltaDisplay + overTxt + ')') : (overTxt ? (' (' + overTxt.trim() + ')') : '');
            return '' +
              '<div class="ml-move-card">' +
                '<div class="ml-move-card-top">' +
                  '<div class="ml-move-card-who">' +
                    labDot(item.provider) +
                    '<strong class="ml-move-model">' + esc(item.modelName || '') + '</strong>' +
                    '<span class="ml-move-badge' + (isOpenMv ? ' is-open' : '') + '">' + badge + '</span>' +
                  '</div>' +
                  '<span class="ml-diff-date">' + esc(shortDate(item.date)) + '</span>' +
                '</div>' +
                '<div class="ml-move-card-body">' +
                  (item.scoreDisplay
                    ? ('Scored <strong>' + esc(item.scoreDisplay) + '</strong>' + esc(deltaPart))
                    : esc(item.summary)) +
                '</div>' +
              '</div>';
          }).join('') +
        '</div>' +
      '</div>'
    ) : '';

    function evalRowMetaChips(row) {
      var chips = [];
      if (row.harness) chips.push('<span class="ml-meta-chip">' + esc(row.harness) + '</span>');
      var rsn = row.reasoning || row.effort;
      if (rsn) chips.push('<span class="ml-meta-chip is-mono">' + esc(rsn) + '</span>');
      if (row.detail) chips.push('<span class="ml-meta-chip">' + esc(row.detail) + '</span>');
      if (row.extra) chips.push('<span class="ml-meta-chip">' + esc(row.extra) + '</span>');
      if (row.logUrl) {
        chips.push('<a class="ml-meta-link" href="' + esc(row.logUrl) + '" target="_blank" rel="noopener" data-ml-stop="1">Transcripts ↗</a>');
      }
      return chips.length ? ('<div class="ml-meta-chips">' + chips.join('') + '</div>') : '';
    }

    function evalRowRightSub(row) {
      var bits = [];
      if (row.evalCost) {
        bits.push('<span class="ml-eval-cost-val">' + esc(row.evalCost) + '</span>');
      } else if (row.rank === 1) {
        bits.push('<span class="is-up">#1 Leader</span>');
      } else {
        bits.push('<span class="ml-muted-num">' + esc(row.gapDisplay) + '</span>');
      }
      if (row.se) bits.push('<span class="ml-muted-num">' + esc(row.se) + '</span>');
      else if (row.ci) bits.push('<span class="ml-muted-num">CI ' + esc(row.ci) + '</span>');
      else if (row.evalCost && row.rank > 1) bits.push('<span class="ml-muted-num">' + esc(row.gapDisplay) + '</span>');
      else if (!row.evalCost && row.blendedPrice != null) bits.push('<span class="ml-muted-num">' + fmtPrice(row.blendedPrice) + '/1M</span>');
      return bits.join(' · ');
    }

    /* Leaderboard: List default (rich eval-tied rows) OR Tiles */
    var boardHtml = '';
    if (!entries.length) {
      boardHtml = '<div class="ml-empty">No models in this eval match your active filter. <button type="button" class="ml-clear-link" data-ml-reset="1">Clear filter</button></div>';
    } else if (state.evalInnerView === 'tiles') {
      boardHtml = '<div class="mkt-tile-grid ml-tile-grid">' +
        '<button type="button" class="mkt-chart-tile mkt-back-tile" data-ml-back-evals="1">' +
          '<span class="mkt-back-arrow">←</span><span class="mkt-back-label">Back</span><span class="mkt-back-sub">All evals</span>' +
        '</button>' +
        entries.slice(0, 35).map(function (row) {
          var tileInfo = row.evalCost || row.detail || (row.se ? row.se : (row.blendedPrice ? fmtPrice(row.blendedPrice) + '/1M' : shortDate(row.releaseDate)));
          return '' +
            '<div class="mkt-chart-tile ml-model-tile' + (row.rank === 1 ? ' is-pos' : '') + '" data-ml-model="' + esc(row.modelSlug) + '" role="button" tabindex="0">' +
              '<div>' +
                '<div class="mkt-tile-top">' +
                  '<span class="ml-tile-leader">' + labDot(row.provider) + '<span class="mkt-tile-name">' + esc(row.modelName) + '</span></span>' +
                  '<span class="ml-rank-pill' + (row.rank === 1 ? ' is-gold' : row.rank <= 3 ? ' is-top3' : '') + '">#' + row.rank + '</span>' +
                '</div>' +
                '<div class="mkt-tile-sub">' +
                  '<span class="' + (row.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (row.isOpen ? 'Open' : 'API') + '</span>' +
                  '<span class="mkt-tile-meta">' + esc(tileInfo) + '</span>' +
                '</div>' +
              '</div>' +
              '<div style="margin-top:12px">' +
                '<div class="mkt-tile-bot">' +
                  '<span class="mkt-tile-price">' + esc(row.scoreDisplay) + '</span>' +
                  '<span class="mkt-tile-chg ' + (row.rank === 1 ? 'is-up' : 'is-muted') + '">' + esc(row.gapDisplay) + '</span>' +
                '</div>' +
                '<div class="mkt-tile-meta">' + esc(row.provider) + (row.detail && row.evalCost ? ' · ' + esc(row.detail) : (row.harness ? ' · ' + esc(row.harness) : '')) + '</div>' +
              '</div>' +
            '</div>';
        }).join('') +
      '</div>';
    } else {
      boardHtml = '' +
        '<table class="ml-table ml-leaderboard-table">' +
          '<thead><tr>' +
            '<th class="ml-col-rank">#</th>' +
            '<th>Model &amp; Eval Run Details</th>' +
            '<th class="num">' + (ev.hasEvalCost ? 'Score &amp; Eval Cost' : 'Score &amp; Margin') + '</th>' +
          '</tr></thead>' +
          '<tbody>' +
            entries.slice(0, 60).map(function (row) {
              var dtStr = row.runDate || row.releaseDate;
              return '' +
                '<tr data-ml-model="' + esc(row.modelSlug) + '">' +
                  '<td class="ml-rank-td"><span class="ml-rank-pill' + (row.rank === 1 ? ' is-gold' : row.rank <= 3 ? ' is-top3' : '') + '">#' + row.rank + '</span></td>' +
                  '<td class="ml-lb-model-td">' +
                    '<div class="ml-model-inline">' +
                      labDot(row.provider) +
                      '<div class="ml-model-txt">' +
                        '<div class="ml-lb-name-row">' +
                          '<span class="ml-model-nm ml-lb-model-nm">' + esc(row.modelName) + '</span>' +
                          '<span class="' + (row.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (row.isOpen ? 'Open' : 'API') + '</span>' +
                        '</div>' +
                        '<div class="ml-model-sub">' + esc(row.provider) + (dtStr ? ' · ' + esc(shortDate(dtStr)) : '') + '</div>' +
                        evalRowMetaChips(row) +
                      '</div>' +
                    '</div>' +
                  '</td>' +
                  '<td class="num ml-lb-score-td">' +
                    '<div class="ml-lb-score-val">' + esc(row.scoreDisplay) + '</div>' +
                    '<div class="ml-lb-score-sub">' + evalRowRightSub(row) + '</div>' +
                  '</td>' +
                '</tr>';
            }).join('') +
          '</tbody>' +
        '</table>';
    }

    var totalEvals = (state.evalsData && state.evalsData.evals && state.evalsData.evals.length) || 20;

    return '' +
      '<button type="button" class="ml-back-bar" data-ml-back-evals="1">' +
        '<span class="ml-back-bar-left">' +
          '<span class="ml-back-bar-arrow" aria-hidden="true">←</span>' +
          '<span class="ml-back-bar-label">Back to All Evals</span>' +
        '</span>' +
        '<span class="ml-back-bar-sub">' + totalEvals + ' benchmarks</span>' +
      '</button>' +
      '<div class="ml-detail-head">' +
        '<div>' +
          '<h3 class="ml-detail-title">' + evalIconHtml(ev.slug, ev.category, 17) + '<span>' + esc(ev.name) + '</span> ' + evalTestsBadgeHtml(ev) + '</h3>' +
          '<div class="ml-muted-xs">Maintainer: ' + esc(ev.maintainer) + ' · ' + ev.modelsCount + ' evaluated models · <a href="' + esc(ev.url) + '" target="_blank" rel="noopener">Official source ↗</a></div>' +
        '</div>' +
      '</div>' +
      explainerCard +
      '<div class="ml-chart-card">' +
        '<div class="ml-chart-head">' +
          '<span>Frontier SOTA History (' + state.range.toUpperCase() + ')</span>' +
          '<span class="ml-chart-legend"><span><i class="ml-sw is-all"></i>#1 Overall</span><span><i class="ml-sw is-open"></i>#1 Open</span></span>' +
        '</div>' +
        frontierChartSvg(data.frontier, ev.unit) +
      '</div>' +
      eventsHtml +
      '<div class="ml-sec-bar"><span>Evaluated Models (' + entries.length + ')</span><span class="ml-muted-xs">Click any row for cross-eval scorecard</span></div>' +
      boardHtml;
  }

  /* LEVEL 2: Unified Model Detail (Cross-Eval Scorecard + Live Pricing + Context) */
  function renderModelDetail() {
    var data = state.modelDetailCache[state.selectedModelSlug];
    if (!data || !data.model) {
      return '<div class="ml-loading">Loading model scorecard…</div>';
    }
    var m = data.model;
    var scores = data.scores || [];
    var evCache = state.selectedEvalSlug ? state.evalDetailCache[state.selectedEvalSlug + '|' + state.range] : null;
    var backLabel = state.selectedEvalSlug
      ? ('Back to ' + ((evCache && evCache.eval && evCache.eval.shortName) || 'Eval'))
      : ('Back to ' + (state.tab === 'traffic' ? 'OpenRouter Traffic' : state.tab === 'pricing' ? 'Pricing' : state.tab === 'releases' ? 'Releases' : 'All Evals'));

    return '' +
      '<button type="button" class="ml-back-bar" data-ml-back-model="1">' +
        '<span class="ml-back-bar-left">' +
          '<span class="ml-back-bar-arrow" aria-hidden="true">←</span>' +
          '<span class="ml-back-bar-label">' + esc(backLabel) + '</span>' +
        '</span>' +
      '</button>' +
      '<div class="ml-detail-head">' +
        '<div class="ml-model-inline">' +
          labDot(m.provider, true) +
          '<div>' +
            '<h3 class="ml-detail-title">' + esc(m.name) + '</h3>' +
            '<div class="ml-muted-xs">' + esc(m.provider) + ' · ' + esc(m.modality) + (m.releaseDate ? ' · ' + esc(m.releaseDate) : '') + '</div>' +
          '</div>' +
        '</div>' +
        '<span class="' + (m.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (m.isOpen ? 'Open Weights' : 'Proprietary API') + '</span>' +
      '</div>' +
      (m.description ? '<p class="ml-model-desc">' + esc(m.description) + '</p>' : '') +
      '<div class="ml-stat-grid">' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Input / Output</div><div class="ml-stat-v">' + (m.inputPrice != null ? fmtPrice(m.inputPrice) + ' / ' + fmtPrice(m.outputPrice) : '—') + '</div><div class="ml-stat-s">per 1M tokens</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Cached Input</div><div class="ml-stat-v">' + (m.cachedPrice != null ? fmtPrice(m.cachedPrice) : '—') + '</div><div class="ml-stat-s">OpenRouter rate</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Context Window</div><div class="ml-stat-v">' + esc(m.contextDisplay) + '</div><div class="ml-stat-s">' + scores.length + ' tracked evals</div></div>' +
      '</div>' +
      (scores.length ? (
        '<div class="ml-sec-bar"><span>Cross-Eval Scorecard (' + scores.length + ' benchmarks)</span><span class="ml-muted-xs">Click any eval to inspect</span></div>' +
        '<table class="ml-table">' +
          '<thead><tr><th>Benchmark</th><th>Rank</th><th class="num">Score</th><th class="num">vs #1</th></tr></thead>' +
          '<tbody>' +
            scores.map(function (sc) {
              return '<tr data-ml-jump-eval="' + esc(sc.evalSlug) + '">' +
                '<td><strong>' + esc(sc.evalName) + '</strong> <span class="ml-cat-tag">' + esc(sc.category) + '</span></td>' +
                '<td><span class="ml-rank-pill' + (sc.rank === 1 ? ' is-gold' : sc.rank <= 3 ? ' is-top3' : '') + '">#' + sc.rank + '</span> <span class="ml-muted-xs">/ ' + sc.total + '</span></td>' +
                '<td class="num"><span class="ml-bar-bg"><span class="ml-bar-fg" style="width:' + sc.pctOfSota + '%"></span></span><strong>' + esc(sc.scoreDisplay) + '</strong></td>' +
                '<td class="num ' + (sc.rank === 1 ? 'is-up' : 'ml-muted-num') + '">' + esc(sc.gapDisplay) + '</td>' +
              '</tr>';
            }).join('') +
          '</tbody>' +
        '</table>'
      ) : '<div class="ml-empty">No Epoch AI benchmark rows linked to this model ID yet.</div>');
  }

  function fmtSharePct(v) {
    if (v == null || isNaN(v)) return '0%';
    return v >= 10 ? (Math.round(v) + '%') : (v.toFixed(1) + '%');
  }

  /* Editorial 100% Stacked Area Market Share Chart (TOKENS | SPEND | OPEN/API) */
  function renderStackedShareChart(data) {
    var charts = (data && data.charts) || {};
    var mode = state.trafficChartMode || 'tokens';
    var ch = charts[mode] || charts.tokens;
    if (!ch || !ch.dates || ch.dates.length < 2 || !ch.series || !ch.series.length) {
      return '';
    }
    var dates = ch.dates;
    var series = ch.series;
    var n = dates.length;
    var hl = state.trafficHighlightLab;

    var W = 600, H = 286;
    var padL = 38, padR = 166, padT = 12, padB = 28;
    var plotW = W - padL - padR;
    var plotH = H - padT - padB;
    var plotRight = padL + plotW;

    function xOf(i) {
      return padL + (i / Math.max(1, n - 1)) * plotW;
    }
    function yOf(pct) {
      var clamped = Math.max(0, Math.min(100, pct));
      return padT + (1 - clamped / 100) * plotH;
    }

    // Normalize each column to sum to exactly 100% and build cumulative stack envelopes
    var colTotals = [];
    for (var i = 0; i < n; i++) {
      var sum = 0;
      for (var sIdx = 0; sIdx < series.length; sIdx++) sum += (series[sIdx].values[i] || 0);
      colTotals.push(sum || 100);
    }

    var cum = [];
    for (var k = 0; k < n; k++) cum.push(0);

    var bandPaths = [];
    var sepLines = [];
    var callouts = [];

    for (var si = 0; si < series.length; si++) {
      var s = series[si];
      var y0 = cum.slice();
      var y1 = [];
      for (var j = 0; j < n; j++) {
        var normVal = ((s.values[j] || 0) / colTotals[j]) * 100;
        var next = (si === series.length - 1) ? 100 : Math.min(100, y0[j] + normVal);
        y1.push(next);
      }
      cum = y1;

      var topPts = [];
      var botPts = [];
      for (var j2 = 0; j2 < n; j2++) {
        topPts.push(xOf(j2).toFixed(1) + ',' + yOf(y1[j2]).toFixed(1));
      }
      for (var j3 = n - 1; j3 >= 0; j3--) {
        botPts.push(xOf(j3).toFixed(1) + ',' + yOf(y0[j3]).toFixed(1));
      }
      var d = 'M ' + topPts[0] + ' L ' + topPts.slice(1).join(' L ') + ' L ' + botPts.join(' L ') + ' Z';
      var isDim = hl && hl !== s.key;
      bandPaths.push(
        '<path d="' + d + '" fill="' + esc(s.color) + '" class="ml-stack-band' + (isDim ? ' is-dim' : '') + '" data-ml-band="' + esc(s.key) + '"/>'
      );
      if (si < series.length - 1) {
        sepLines.push(
          '<polyline fill="none" class="ml-stack-sep' + (isDim ? ' is-dim' : '') + '" points="' + topPts.join(' ') + '"/>'
        );
      }

      var lastPct = y1[n - 1] - y0[n - 1];
      if (lastPct >= 2.2 || (s.key === 'Other' && lastPct >= 1.5) || series.length <= 4) {
        var midPct = (y0[n - 1] + y1[n - 1]) / 2;
        callouts.push({
          key: s.key,
          label: s.label,
          color: s.color,
          pct: lastPct,
          rawY: yOf(midPct),
          y: yOf(midPct)
        });
      }
    }

    // Collision-avoidance on right-side direct callout labels (top-to-bottom)
    callouts.sort(function (a, b) { return a.rawY - b.rawY; });
    var minGap = 18.5;
    var minY = padT + 9;
    var maxY = padT + plotH - 5;
    for (var pass = 0; pass < 6; pass++) {
      for (var ci = 1; ci < callouts.length; ci++) {
        if (callouts[ci].y - callouts[ci - 1].y < minGap) {
          var diff = minGap - (callouts[ci].y - callouts[ci - 1].y);
          callouts[ci - 1].y -= diff * 0.45;
          callouts[ci].y += diff * 0.55;
        }
      }
      for (var cj = 0; cj < callouts.length; cj++) {
        if (callouts[cj].y < minY) callouts[cj].y = minY;
        if (callouts[cj].y > maxY) callouts[cj].y = maxY;
      }
      for (var ck = callouts.length - 2; ck >= 0; ck--) {
        if (callouts[ck + 1].y - callouts[ck].y < minGap) {
          callouts[ck].y = Math.max(minY, callouts[ck + 1].y - minGap);
        }
      }
    }

    // Y-axis ticks & crisp subtle gridlines
    var yAxisHtml = [0, 20, 40, 60, 80, 100].map(function (v) {
      var y = yOf(v);
      return '<text x="' + (padL - 7) + '" y="' + (y + 3.5).toFixed(1) + '" text-anchor="end" class="ml-stack-axis">' + v + '%</text>' +
        (v > 0 && v < 100 ? '<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + plotRight + '" y2="' + y.toFixed(1) + '" class="ml-stack-grid"/>' : '');
    }).join('');

    // X-axis month labels (Jan, Apr, Jul, Oct on 1Y; monthly on shorter ranges)
    var xAxisHtml = '';
    var seenMonths = {};
    var wantQuarterly = n > 28;
    for (var xi = 0; xi < n; xi++) {
      var dm = /^(\d{4})-(\d{2})-/.exec(dates[xi]);
      if (!dm) continue;
      var mNum = parseInt(dm[2], 10);
      var ym = dm[1] + '-' + dm[2];
      if (seenMonths[ym]) continue;
      if (wantQuarterly && mNum !== 1 && mNum !== 4 && mNum !== 7 && mNum !== 10) continue;
      seenMonths[ym] = true;
      var xx = xOf(xi);
      if (xx < padL + 10 || xx > plotRight - 10) continue;
      xAxisHtml += '<line x1="' + xx.toFixed(1) + '" y1="' + (padT + plotH) + '" x2="' + xx.toFixed(1) + '" y2="' + (padT + plotH + 5) + '" class="ml-stack-tick"/>' +
        '<text x="' + xx.toFixed(1) + '" y="' + (padT + plotH + 19) + '" text-anchor="middle" class="ml-stack-axis">' + MONTHS[mNum - 1] + '</text>';
    }

    // Right-side callout leader lines + colored dots + monospace labels
    var calloutHtml = callouts.map(function (c) {
      var isDim = hl && hl !== c.key;
      var dotX = plotRight + 16;
      return '<g class="ml-stack-callout' + (isDim ? ' is-dim' : '') + '">' +
        '<line x1="' + plotRight + '" y1="' + c.rawY.toFixed(1) + '" x2="' + (dotX - 4) + '" y2="' + c.y.toFixed(1) + '" stroke="' + esc(c.color) + '" stroke-width="1" opacity="0.72"/>' +
        '<circle cx="' + dotX + '" cy="' + c.y.toFixed(1) + '" r="3.2" fill="' + esc(c.color) + '"/>' +
        '<text x="' + (dotX + 7) + '" y="' + (c.y + 4).toFixed(1) + '" class="ml-stack-clabel">' + esc(c.label) + ' ' + fmtSharePct(c.pct) + '</text>' +
      '</g>';
    }).join('');

    function trafficLeaderIndex(weekIdx) {
      var bestIdx = -1;
      var bestVal = -1;
      for (var i = 0; i < series.length; i++) {
        if (series[i].key === 'Other') continue;
        var v = series[i].values[weekIdx] || 0;
        if (v > bestVal) { bestVal = v; bestIdx = i; }
      }
      return bestIdx;
    }
    var latestLeaderIdx = trafficLeaderIndex(n - 1);

    var legendHtml = '<div id="ml-stack-legend" class="ml-stack-legend">' +
      series.map(function (s, idx) {
        var active = hl === s.key;
        var dim = hl && !active;
        var pctVal = s.values[n - 1] || 0;
        var pInfo = (s.key !== 'Other' && mode !== 'openClosed') ? providerInfo(s.key) : null;
        var logoHtml = (pInfo && pInfo.logo)
          ? '<span class="ml-stack-leg-logo' + (pInfo.mono ? ' is-mono-wrap' : '') + '"><img class="ml-lab-logo' + (pInfo.mono ? ' is-mono' : '') + '" src="/logos/' + esc(pInfo.logo) + '.svg" alt="" loading="lazy"></span>'
          : '';
        return '<button type="button" class="ml-stack-leg-item' + (active ? ' is-active' : '') + (dim ? ' is-dim' : '') + (idx === latestLeaderIdx ? ' is-leader' : '') + '" data-ml-hl-lab="' + esc(s.key) + '" data-ml-leg-btn="' + idx + '" title="Click to spotlight ' + esc(s.label) + '">' +
          '<i class="ml-stack-swatch" style="background:' + esc(s.color) + '"></i>' +
          logoHtml +
          '<span>' + esc(s.label) + '</span>' +
          '<span class="ml-stack-leg-pct" data-ml-leg-idx="' + idx + '">' + fmtSharePct(pctVal) + '</span>' +
        '</button>';
      }).join('') +
    '</div>';

    var footNote = mode === 'spend'
      ? 'Estimated share (tokens × live OpenRouter median $/1M)'
      : mode === 'openClosed'
      ? 'Weekly Open-Weight vs Proprietary API token share'
      : 'Weekly token share by lab · Hover chart to scrub, click legend to spotlight';

    return '' +
      '<div class="ml-stack-card">' +
        '<div class="ml-stack-head">' +
          '<div class="ml-stack-modes" role="group" aria-label="Traffic chart metric">' +
            '<button type="button" class="ml-stack-mode-btn' + (mode === 'tokens' ? ' is-active' : '') + '" data-ml-tchart="tokens">Tokens</button>' +
            '<button type="button" class="ml-stack-mode-btn' + (mode === 'spend' ? ' is-active' : '') + '" data-ml-tchart="spend">Est. Spend</button>' +
            '<button type="button" class="ml-stack-mode-btn' + (mode === 'openClosed' ? ' is-active' : '') + '" data-ml-tchart="openClosed">Open / API</button>' +
          '</div>' +
          '<div id="ml-stack-date" class="ml-stack-readout">' + esc(shortDate(dates[0])) + ' – ' + esc(shortDate(dates[n - 1])) + '</div>' +
        '</div>' +
        '<div class="ml-stack-svg-wrap">' +
          '<svg id="ml-stack-svg" class="ml-stack-svg" viewBox="0 0 ' + W + ' ' + H + '" width="100%" data-pad-l="' + padL + '" data-plot-w="' + plotW + '">' +
            bandPaths.join('') +
            sepLines.join('') +
            yAxisHtml +
            '<line x1="' + padL + '" y1="' + (padT + plotH) + '" x2="' + plotRight + '" y2="' + (padT + plotH) + '" class="ml-stack-baseline"/>' +
            xAxisHtml +
            calloutHtml +
            '<line id="ml-stack-crosshair" x1="0" y1="' + padT + '" x2="0" y2="' + (padT + plotH) + '" class="ml-stack-crosshair" visibility="hidden"/>' +
            '<rect id="ml-stack-hover" x="' + padL + '" y="' + padT + '" width="' + plotW + '" height="' + plotH + '" fill="transparent" style="cursor:crosshair"/>' +
          '</svg>' +
        '</div>' +
        legendHtml +
        '<div class="ml-stack-foot">' +
          '<span class="ml-stack-note">' + esc(footNote) + '</span>' +
          '<a class="ml-stack-src-link" href="https://openrouter.ai/rankings" target="_blank" rel="noopener">OpenRouter ↗</a>' +
        '</div>' +
      '</div>';
  }

  function wireStackChartHover() {
    var hoverRect = document.getElementById('ml-stack-hover');
    var svg = document.getElementById('ml-stack-svg');
    var crosshair = document.getElementById('ml-stack-crosshair');
    var dateEl = document.getElementById('ml-stack-date');
    var legendEl = document.getElementById('ml-stack-legend');
    if (!hoverRect || !svg || !crosshair || !dateEl || !legendEl || !state.trafficData || !state.trafficData.charts) return;
    var ch = state.trafficData.charts[state.trafficChartMode || 'tokens'] || state.trafficData.charts.tokens;
    if (!ch || !ch.dates || ch.dates.length < 2) return;
    var dates = ch.dates;
    var series = ch.series;
    var n = dates.length;
    var padL = parseFloat(svg.getAttribute('data-pad-l')) || 38;
    var plotW = parseFloat(svg.getAttribute('data-plot-w')) || 396;
    var defaultDateTxt = shortDate(dates[0]) + ' – ' + shortDate(dates[n - 1]);
    var pctNodes = legendEl.querySelectorAll('[data-ml-leg-idx]');
    var btnNodes = legendEl.querySelectorAll('[data-ml-leg-btn]');

    function findLeaderIdx(weekIdx) {
      var bestIdx = -1;
      var bestVal = -1;
      for (var i = 0; i < series.length; i++) {
        if (series[i].key === 'Other') continue;
        var v = series[i].values[weekIdx] || 0;
        if (v > bestVal) { bestVal = v; bestIdx = i; }
      }
      return bestIdx;
    }

    function applyWeek(idx, isHover) {
      var leadIdx = findLeaderIdx(idx);
      if (isHover && leadIdx >= 0 && series[leadIdx]) {
        dateEl.textContent = shortDate(dates[idx]) + ' · #1 ' + series[leadIdx].label + ' ' + fmtSharePct(series[leadIdx].values[idx] || 0);
      } else {
        dateEl.textContent = isHover ? ('Week of ' + shortDate(dates[idx])) : defaultDateTxt;
      }
      dateEl.classList.toggle('is-scrubbing', !!isHover);
      for (var i = 0; i < pctNodes.length; i++) {
        var si = parseInt(pctNodes[i].getAttribute('data-ml-leg-idx'), 10);
        if (!isNaN(si) && series[si]) {
          pctNodes[i].textContent = fmtSharePct(series[si].values[idx] || 0);
        }
      }
      for (var b = 0; b < btnNodes.length; b++) {
        var bi = parseInt(btnNodes[b].getAttribute('data-ml-leg-btn'), 10);
        btnNodes[b].classList.toggle('is-leader', bi === leadIdx);
      }
    }

    hoverRect.addEventListener('mousemove', function (e) {
      var rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      var svgX = ((e.clientX - rect.left) / rect.width) * 600;
      var ratio = Math.max(0, Math.min(1, (svgX - padL) / plotW));
      var idx = Math.round(ratio * (n - 1));
      var snapX = padL + (idx / Math.max(1, n - 1)) * plotW;
      crosshair.setAttribute('x1', snapX.toFixed(1));
      crosshair.setAttribute('x2', snapX.toFixed(1));
      crosshair.setAttribute('visibility', 'visible');
      applyWeek(idx, true);
    });
    hoverRect.addEventListener('mouseleave', function () {
      crosshair.setAttribute('visibility', 'hidden');
      applyWeek(n - 1, false);
    });
  }

  /* TAB 2: Live OpenRouter Traffic (52-Week Stacked Market Share + Weekly Leaderboard, Lab Share, Apps, Workloads) */
  function renderTrafficTab() {
    var data = state.trafficData;
    if (!data || !data.topModels) {
      return '<div class="ml-loading">' + esc((data && data.error) || 'Loading live OpenRouter traffic telemetry…') + '</div>';
    }
    var s = data.summary || {};
    var views = [
      ['models', 'Top Models'],
      ['labs', 'By Lab'],
      ['apps', 'Top Apps'],
      ['categories', 'Workloads']
    ];
    var sorts = [
      ['tokens', 'By Tokens'],
      ['growth', 'Fastest Growing'],
      ['requests', 'Most Requests'],
      ['speed', 'Fastest tok/s']
    ];

    function fmtWow(chg) {
      if (chg == null) return '<span class="ml-wow-badge is-new">New</span>';
      var sign = chg > 0 ? '+' : '';
      var cls = chg >= 5 ? 'is-up' : chg <= -10 ? 'is-down' : 'is-flat';
      return '<span class="ml-wow-badge ' + cls + '">' + sign + (Math.abs(chg) >= 100 ? Math.round(chg) : chg.toFixed(1)) + '%</span>';
    }

    var body = '';
    if (state.trafficView === 'labs') {
      var labs = data.byLab || [];
      body = '<div class="ml-traffic-list">' + labs.map(function (lab, idx) {
        return '' +
          '<div class="ml-traffic-card" data-ml-prov="' + esc(lab.provider) + '" role="button" tabindex="0">' +
            '<div class="ml-traffic-row-top">' +
              '<div class="ml-model-inline">' +
                '<span class="ml-rank-pill' + (idx === 0 ? ' is-gold' : idx < 3 ? ' is-top3' : '') + '">#' + (idx + 1) + '</span>' +
                labDot(lab.provider, true) +
                '<div class="ml-model-txt">' +
                  '<div class="ml-model-nm">' + esc(lab.provider) + ' <span class="ml-muted-xs">(' + lab.modelsCount + (lab.modelsCount === 1 ? ' model' : ' models') + ')</span></div>' +
                  '<div class="ml-model-sub">Top: ' + esc(lab.topModel) + ' · ' + esc(lab.requestsDisplay) + ' reqs</div>' +
                '</div>' +
              '</div>' +
              '<div class="ml-traffic-right">' +
                '<div class="ml-lb-score-val">' + esc(lab.totalTokensDisplay) + '</div>' +
                '<div class="ml-muted-xs">' + lab.sharePct + '% share</div>' +
              '</div>' +
            '</div>' +
            '<div class="ml-tbar-track"><div class="ml-tbar-fill" style="width:' + lab.barPct + '%"></div></div>' +
          '</div>';
      }).join('') + '</div>';
    } else if (state.trafficView === 'apps') {
      var apps = data.topApps || [];
      body = '<div class="ml-traffic-list">' + apps.map(function (a) {
        return '' +
          '<div class="ml-traffic-card is-static">' +
            '<div class="ml-traffic-row-top">' +
              '<div class="ml-model-inline">' +
                '<span class="ml-rank-pill' + (a.rank === 1 ? ' is-gold' : a.rank <= 3 ? ' is-top3' : '') + '">#' + a.rank + '</span>' +
                '<div class="ml-model-txt">' +
                  '<div class="ml-model-nm">' +
                    (a.url ? '<a class="ml-app-link" href="' + esc(a.url) + '" target="_blank" rel="noopener">' + esc(a.title) + ' ↗</a>' : esc(a.title)) +
                  '</div>' +
                  (a.categories && a.categories.length
                    ? '<div class="ml-tag-row">' + a.categories.map(function (c) { return '<span class="ml-cap-tag">' + esc(c) + '</span>'; }).join('') + '</div>'
                    : '') +
                '</div>' +
              '</div>' +
              '<div class="ml-traffic-right">' +
                '<div class="ml-lb-score-val">' + esc(a.totalTokensDisplay) + '</div>' +
                '<div class="ml-muted-xs">' + esc(a.requestsDisplay) + ' reqs</div>' +
              '</div>' +
            '</div>' +
            '<div class="ml-tbar-track"><div class="ml-tbar-fill is-blue" style="width:' + a.barPct + '%"></div></div>' +
          '</div>';
      }).join('') + '</div>';
    } else if (state.trafficView === 'categories') {
      var cats = data.categories || [];
      body = '<div class="ml-traffic-list">' + cats.map(function (c) {
        var deltaTxt = c.deltaPp != null && Math.abs(c.deltaPp) >= 0.1
          ? '<span class="' + (c.deltaPp > 0 ? 'is-up' : 'ml-muted-num') + '">' + (c.deltaPp > 0 ? '+' : '') + c.deltaPp + ' pp</span>'
          : '';
        return '' +
          '<div class="ml-traffic-card is-static">' +
            '<div class="ml-traffic-row-top">' +
              '<div>' +
                '<div class="ml-model-nm">' + esc(c.label) + ' ' + deltaTxt + '</div>' +
                '<div class="ml-model-sub">Spend share: <strong>' + c.spendSharePct + '%</strong> of 30d OpenRouter spend</div>' +
              '</div>' +
              '<div class="ml-traffic-right">' +
                '<div class="ml-lb-score-val">' + c.tokenSharePct + '%</div>' +
                '<div class="ml-muted-xs">of tokens</div>' +
              '</div>' +
            '</div>' +
            '<div class="ml-tbar-track"><div class="ml-tbar-fill" style="width:' + Math.min(100, Math.max(4, Math.round(c.tokenSharePct * 1.6))) + '%"></div></div>' +
          '</div>';
      }).join('') + '</div>';
    } else {
      var models = data.topModels || [];
      body = '' +
        '<div class="ml-cat-row ml-sub-sorts">' +
          sorts.map(function (p) {
            return '<button type="button" class="ml-cat-pill' + (state.trafficSort === p[0] ? ' is-selected' : '') + '" data-ml-tsort="' + p[0] + '">' + p[1] + '</button>';
          }).join('') +
        '</div>' +
        (models.length ? (
          '<div class="ml-traffic-list">' +
            models.map(function (m) {
              var speedBits = [];
              if (m.throughput) speedBits.push(m.throughput + ' tok/s');
              if (m.latencyMs) speedBits.push(m.latencyMs + 'ms p50');
              return '' +
                '<div class="ml-traffic-card" data-ml-model="' + esc(m.modelSlug) + '" role="button" tabindex="0">' +
                  '<div class="ml-traffic-row-top">' +
                    '<div class="ml-model-inline">' +
                      '<span class="ml-rank-pill' + (m.rank === 1 ? ' is-gold' : m.rank <= 3 ? ' is-top3' : '') + '">#' + m.rank + '</span>' +
                      labDot(m.provider, true) +
                      '<div class="ml-model-txt">' +
                        '<div class="ml-lb-name-row">' +
                          '<span class="ml-model-nm">' + esc(m.name) + '</span>' +
                          '<span class="' + (m.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (m.isOpen ? 'Open' : 'API') + '</span>' +
                        '</div>' +
                        '<div class="ml-model-sub">' + esc(m.provider) + ' · ' + esc(m.requestsDisplay) + ' reqs' + (speedBits.length ? ' · ' + esc(speedBits.join(' · ')) : '') + '</div>' +
                      '</div>' +
                    '</div>' +
                    '<div class="ml-traffic-right">' +
                      '<div class="ml-lb-score-val">' + esc(m.totalTokensDisplay) + '</div>' +
                      '<div class="ml-traffic-wow">' + fmtWow(m.changePct) + ' <span class="ml-muted-xs">' + m.sharePct + '%</span></div>' +
                    '</div>' +
                  '</div>' +
                  '<div class="ml-tbar-track"><div class="ml-tbar-fill" style="width:' + m.barPct + '%"></div></div>' +
                '</div>';
            }).join('') +
          '</div>'
        ) : '<div class="ml-empty">No traffic rows match your filter.</div>');
    }

    return '' +
      renderStackedShareChart(data) +
      '<div class="ml-stat-grid">' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Weekly Tokens (Top 20)</div><div class="ml-stat-v is-up">' + esc(s.totalTokensDisplay || '—') + '</div><div class="ml-stat-s">As of ' + esc(shortDate(data.asOfDate) || 'today') + '</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Weekly Requests</div><div class="ml-stat-v">' + esc(s.totalRequestsDisplay || '—') + '</div><div class="ml-stat-s">Live routed calls</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">#1 Workload</div><div class="ml-stat-v">' + esc(s.topCategory || 'Software') + '</div><div class="ml-stat-s">' + (s.topCategoryShare || 0) + '% of 30d tokens</div></div>' +
      '</div>' +
      '<div class="ml-traffic-views">' +
        views.map(function (v) {
          return '<button type="button" class="ml-tview-btn' + (state.trafficView === v[0] ? ' is-selected' : '') + '" data-ml-tview="' + v[0] + '">' + v[1] + '</button>';
        }).join('') +
      '</div>' +
      body +
      '<div class="ml-foot">' +
        '<span>Live weekly token traffic across OpenRouter · Click any model for scorecard</span>' +
        '<span><a href="https://openrouter.ai/rankings" target="_blank" rel="noopener">OpenRouter Rankings ↗</a> · ' + esc(data.syncedAt || '') + '</span>' +
      '</div>';
  }

  /* TAB 3: Live OpenRouter Pricing */
  function renderPricingTab() {
    var data = state.pricingData;
    if (!data || !data.models) {
      return '<div class="ml-loading">Loading live OpenRouter pricing…</div>';
    }
    var s = data.summary || {};
    var sorts = [['blended', 'Cheapest'], ['smartest', 'Smartest'], ['newest', 'Newest'], ['context', 'Largest Ctx'], ['expensive', 'Premium']];

    return '' +
      '<div class="ml-stat-grid">' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Open-Weight Median</div><div class="ml-stat-v is-up">' + fmtPrice(s.medianOpen) + '</div><div class="ml-stat-s">' + (s.openCount || 0) + ' priced models / 1M</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Proprietary Median</div><div class="ml-stat-v">' + fmtPrice(s.medianApi) + '</div><div class="ml-stat-s">' + (s.apiCount || 0) + ' priced models / 1M</div></div>' +
        '<div class="ml-stat-box"><div class="ml-stat-k">Prompt Cache Save</div><div class="ml-stat-v is-up">-' + (s.medianCacheDiscount || 75) + '%</div><div class="ml-stat-s">Median cached discount</div></div>' +
      '</div>' +
      '<div class="ml-cat-row">' +
        sorts.map(function (p) {
          return '<button type="button" class="ml-cat-pill' + (state.pricingSort === p[0] ? ' is-selected' : '') + '" data-ml-psort="' + p[0] + '">' + p[1] + '</button>';
        }).join('') +
      '</div>' +
      (data.models.length ? (
        '<table class="ml-table ml-pricing-table">' +
          '<thead><tr><th>Model</th><th class="num">In / Out (1M)</th><th class="num">Ctx</th><th class="num"><button type="button" class="ml-th-explain" data-ml-explain="epoch-eci" title="Epoch Capabilities Index (ECI) — overall intelligence score across 30+ coding, math, and science evals. Click for visual explainer.">Score ⓘ</button></th></tr></thead>' +
          '<tbody>' +
            data.models.map(function (m) {
              return '<tr data-ml-model="' + esc(m.slug) + '">' +
                '<td>' +
                  '<div class="ml-model-inline">' +
                    labDot(m.provider) +
                    '<div class="ml-model-txt">' +
                      '<div class="ml-model-nm">' + esc(m.name) + '</div>' +
                      '<div class="ml-model-sub">' + esc(m.provider) + ' · <span class="' + (m.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (m.isOpen ? 'Open' : 'API') + '</span></div>' +
                    '</div>' +
                  '</div>' +
                '</td>' +
                '<td class="num">' +
                  '<div><strong>' + fmtPrice(m.inputPrice) + '</strong> / ' + fmtPrice(m.outputPrice) + '</div>' +
                  (m.cachedPrice != null ? '<div class="ml-price-cached is-up">Cached ' + fmtPrice(m.cachedPrice) + '</div>' : '') +
                '</td>' +
                '<td class="num ml-muted-num">' + esc(m.contextDisplay) + '</td>' +
                '<td class="num">' + (m.eciScore != null ? '<strong>' + m.eciScore + '</strong>' : '<span class="ml-muted-num">—</span>') + '</td>' +
              '</tr>';
            }).join('') +
          '</tbody>' +
        '</table>'
      ) : '<div class="ml-empty">No priced models match your filter.</div>') +
      '<div class="ml-foot"><span>All prices per 1M tokens · Click any model for eval scorecard</span><span>Source: OpenRouter Live API · ' + esc(data.syncedAt || '') + '</span></div>';
  }

  /* TAB 4: Live Model Releases (with Brand SVG Logos + Capability Tags + Filter Pills) */
  function releaseTagClass(tag) {
    var t = String(tag || '').toLowerCase();
    if (t === 'reasoning') return 'is-purple';
    if (t === 'vision' || t === 'video' || t === 'image gen') return 'is-blue';
    if (t === 'audio') return 'is-amber';
    if (t === 'coding' || t === 'tool use') return 'is-teal';
    if (t === 'free') return 'is-green';
    return '';
  }

  function renderReleasesTab() {
    var data = state.releasesData;
    if (!data || !data.releases) {
      return '<div class="ml-loading">Loading recent model releases…</div>';
    }
    var list = data.releases.filter(function (r) {
      if (state.releaseTag === 'All') return true;
      return (r.tags || []).indexOf(state.releaseTag) >= 0;
    });

    return renderActiveFilterStrip() +
      (list.length ? (
        '<div class="ml-release-list">' +
          list.map(function (r) {
            var capTags = (r.tags || []).map(function (t) {
              return '<span class="ml-cap-tag ' + releaseTagClass(t) + '">' + esc(t) + '</span>';
            }).join('');
            var evalBadges = (r.evalHighlights || []).map(function (h) {
              return '<span class="ml-hl-pill">' + esc(h) + '</span>';
            }).join('');
            return '' +
              '<div class="ml-release-row" data-ml-model="' + esc(r.slug) + '" role="button" tabindex="0">' +
                '<div class="ml-release-top">' +
                  '<div class="ml-model-inline">' +
                    labDot(r.provider, true) +
                    '<div class="ml-model-txt">' +
                      '<div class="ml-model-nm">' + esc(r.name) + '</div>' +
                      '<div class="ml-model-sub">' + esc(r.provider) + ' · ' + esc(r.contextDisplay) + ' ctx</div>' +
                    '</div>' +
                  '</div>' +
                  '<div class="ml-release-right">' +
                    '<span class="ml-release-date">' + esc(r.createdDate ? shortDate(r.createdDate) : 'Recent') + '</span>' +
                    '<span class="' + (r.isOpen ? 'ml-tag-open' : 'ml-tag-api') + '">' + (r.isOpen ? 'Open' : 'API') + '</span>' +
                  '</div>' +
                '</div>' +
                (capTags || evalBadges ? '<div class="ml-tag-row">' + capTags + evalBadges + '</div>' : '') +
                (r.description ? '<div class="ml-release-desc">' + esc(r.description) + '</div>' : '') +
                '<div class="ml-release-foot">' +
                  '<span class="ml-muted-xs">' + (r.blendedPrice > 0 ? (fmtPrice(r.inputPrice) + ' in / ' + fmtPrice(r.outputPrice) + ' out per 1M') : 'Free / custom pricing') + '</span>' +
                '</div>' +
              '</div>';
          }).join('') +
        '</div>'
      ) : '<div class="ml-empty">No recent releases match your filter.</div>') +
      '<div class="ml-foot"><span>Sorted newest first · Auto-detected from OpenRouter catalog</span><span>Source: OpenRouter + Epoch AI</span></div>';
  }

  function isMobileViewport() {
    return typeof window !== 'undefined' && window.innerWidth < 1100;
  }

  function renderMobileCollapsed() {
    var evals = (state.evalsData && state.evalsData.evals) || [];
    var freshCount = evals.filter(function (e) { return e.recentEvent && e.recentEvent.isFresh; }).length;
    var chevDown = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';

    var chipsHtml = '';
    if (evals.length) {
      chipsHtml = evals.slice(0, 10).map(function (ev) {
        var re = ev.recentEvent;
        var isFresh = !!(re && re.isFresh);
        var isOpenMv = !!(re && re.type === 'NEW_OPEN_LEADER');
        var ld = ev.leader || {};
        var deltaStr = (re && re.deltaDisplay && re.deltaDisplay !== '0') ? (' ' + re.deltaDisplay) : '';
        var footHtml = re
          ? ('<div class="ml-mob-chip-foot' + (isFresh ? (isOpenMv ? ' is-open' : ' is-fresh') : '') + '">' +
              '<span>▲ ' + (isOpenMv ? 'Open #1' : 'New #1') + '</span>' +
              '<span>' + esc(shortDate(re.date)) + esc(deltaStr) + '</span>' +
            '</div>')
          : '';
        return '' +
          '<button type="button" class="ml-mob-chip' + (isFresh ? ' is-fresh' : '') + '" data-ml-mob-eval="' + esc(ev.slug) + '">' +
            '<div class="ml-mob-chip-top">' +
              evalIconHtml(ev.slug, ev.category, 13) +
              '<span class="ml-mob-chip-name">' + esc(ev.shortName) + '</span>' +
            '</div>' +
            '<div class="ml-mob-chip-tests">' + evalTestsBadgeHtml(ev) + '</div>' +
            '<div class="ml-mob-chip-mid">' +
              '<span class="ml-mob-chip-score">' + esc(ld.scoreDisplay || '—') + '</span>' +
              '<span class="ml-mob-chip-delta is-up">' + esc(ev.periodDeltaDisplay || '') + '</span>' +
            '</div>' +
            '<div class="ml-mob-chip-bot">' +
              labDot(ld.provider) +
              '<span>' + esc(ld.modelName || '') + '</span>' +
            '</div>' +
            footHtml +
          '</button>';
      }).join('') +
      '<button type="button" class="ml-mob-chip is-jump" data-ml-mob-tab="traffic">' +
        '<div class="ml-mob-chip-top"><span class="ml-mob-chip-name">OpenRouter Traffic</span></div>' +
        '<div class="ml-mob-chip-mid"><span class="ml-mob-chip-score">52w Share</span></div>' +
        '<div class="ml-mob-chip-bot"><span>Live tokens &amp; spend →</span></div>' +
      '</button>' +
      '<button type="button" class="ml-mob-chip is-jump" data-ml-mob-tab="pricing">' +
        '<div class="ml-mob-chip-top"><span class="ml-mob-chip-name">API Pricing</span></div>' +
        '<div class="ml-mob-chip-mid"><span class="ml-mob-chip-score">$/1M tok</span></div>' +
        '<div class="ml-mob-chip-bot"><span>Compare 300+ models →</span></div>' +
      '</button>';
    } else {
      chipsHtml = '<div class="ml-mob-loading">Loading frontier LLM evals…</div>';
    }

    return '' +
      '<div class="ml-mob-collapsed">' +
        '<div class="ml-mob-bar">' +
          '<button type="button" class="ml-mob-title-btn" data-ml-mob-toggle="1">' +
            '<span class="ml-mob-dot"></span>' +
            '<span class="ml-mob-title">ML Evals &amp; Traffic</span>' +
            (evals.length ? '<span class="ml-mob-meta">' + evals.length + ' evals</span>' : '') +
          '</button>' +
          '<button type="button" class="ml-mob-toggle" data-ml-mob-toggle="1" aria-expanded="false" title="Show ML Evals & Traffic">' +
            '<span>Show</span>' + chevDown +
          '</button>' +
        '</div>' +
        '<div class="ml-mob-rail-wrap">' +
          '<div class="ml-mob-rail" role="list" aria-label="Frontier LLM eval highlights">' +
            chipsHtml +
          '</div>' +
        '</div>' +
      '</div>';
  }

  function render() {
    var root = document.getElementById('ml-explorer-root');
    if (!root) return;

    // Preserve search input focus/caret if user is actively typing
    var activeId = document.activeElement && document.activeElement.id;
    var caret = activeId === 'ml-global-search' ? document.activeElement.selectionStart : null;

    var mobCollapsed = isMobileViewport() && state.mobileCollapsed;
    var strip = document.getElementById('ml-strip');
    if (strip) strip.classList.toggle('is-collapsed', mobCollapsed);

    var layout = document.querySelector('.trader-layout');
    if (layout) {
      layout.classList.toggle('is-market-expanded', !mobCollapsed && state.expanded);
      layout.classList.toggle('is-market-slim', !mobCollapsed && !state.expanded && state.slim);
      layout.classList.toggle('is-market-collapsed', mobCollapsed);
    }

    if (mobCollapsed) {
      root.innerHTML = renderMobileCollapsed();
      return;
    }

    var bodyHtml = '';
    if (state.selectedModelSlug) {
      bodyHtml = renderModelDetail();
    } else if (state.tab === 'evals') {
      bodyHtml = state.selectedEvalSlug ? renderEvalDetail() : renderEvalsOverview();
    } else if (state.tab === 'traffic') {
      bodyHtml = renderTrafficTab();
    } else if (state.tab === 'pricing') {
      bodyHtml = renderPricingTab();
    } else {
      bodyHtml = renderReleasesTab();
    }

    root.innerHTML = renderShellHeader() + '<div class="ml-panel-body">' + bodyHtml + '</div>';
    if (state.tab === 'traffic' && !state.selectedModelSlug) {
      wireStackChartHover();
    } else if (state.tab === 'evals' && state.selectedEvalSlug && !state.selectedModelSlug) {
      wireFrontierChartHover();
    }

    if (activeId === 'ml-global-search') {
      var inp = document.getElementById('ml-global-search');
      if (inp) {
        inp.focus();
        if (caret != null) try { inp.setSelectionRange(caret, caret); } catch (_) {}
      }
    }
  }

  var searchTimer = null;

  function bindEvents() {
    document.addEventListener('click', function (ev) {
      /* Slide Deck Modal controls (mounted on document.body) */
      var deckModal = document.getElementById('ml-deck-modal');
      if (deckModal && deckModal.contains(ev.target)) {
        if (ev.target === deckModal || ev.target.closest('[data-ml-deck-close]')) {
          closeSlideDeck();
          return;
        }
        var gotoBtn = ev.target.closest('[data-ml-deck-goto]');
        if (gotoBtn) {
          state.deckSlideIdx = parseInt(gotoBtn.getAttribute('data-ml-deck-goto'), 10) || 0;
          renderSlideDeckModal();
          return;
        }
        if (ev.target.closest('[data-ml-deck-prev]')) {
          state.deckSlideIdx = Math.max(0, state.deckSlideIdx - 1);
          renderSlideDeckModal();
          return;
        }
        if (ev.target.closest('[data-ml-deck-next]')) {
          state.deckSlideIdx += 1;
          renderSlideDeckModal();
          return;
        }
        if (ev.target.closest('[data-ml-deck-finish]')) {
          var targetSlug = state.deckEvalSlug;
          closeSlideDeck();
          if (targetSlug) loadSingleEval(targetSlug, false);
          return;
        }
        return;
      }

      var root = document.getElementById('ml-explorer-root');
      if (!root || !root.contains(ev.target)) {
        if (state.filtersOpen) {
          state.filtersOpen = false;
          render();
        }
        return;
      }

      var mobToggle = ev.target.closest('[data-ml-mob-toggle]');
      if (mobToggle) {
        state.mobileCollapsed = !state.mobileCollapsed;
        try { sessionStorage.setItem('ml-news.mob-collapsed.v1', state.mobileCollapsed ? '1' : '0'); } catch (_) {}
        render();
        return;
      }

      var mobEval = ev.target.closest('[data-ml-mob-eval]');
      if (mobEval) {
        state.mobileCollapsed = false;
        try { sessionStorage.setItem('ml-news.mob-collapsed.v1', '0'); } catch (_) {}
        state.tab = 'evals';
        state.selectedModelSlug = null;
        state.selectedEvalSlug = mobEval.getAttribute('data-ml-mob-eval');
        syncUrlState(true);
        loadSingleEval(state.selectedEvalSlug, false);
        return;
      }

      var mobTab = ev.target.closest('[data-ml-mob-tab]');
      if (mobTab) {
        state.mobileCollapsed = false;
        try { sessionStorage.setItem('ml-news.mob-collapsed.v1', '0'); } catch (_) {}
        state.tab = mobTab.getAttribute('data-ml-mob-tab');
        state.selectedEvalSlug = null;
        state.selectedModelSlug = null;
        syncUrlState(true);
        refreshActiveTab();
        return;
      }

      var filtersToggle = ev.target.closest('[data-ml-filters-toggle]');
      if (filtersToggle) {
        ev.stopPropagation();
        state.filtersOpen = !state.filtersOpen;
        render();
        return;
      }

      if (ev.target.closest('[data-ml-filters-close]')) {
        state.filtersOpen = false;
        render();
        return;
      }

      if (state.filtersOpen && !ev.target.closest('#ml-filters-popover') && !ev.target.closest('[data-ml-filters-toggle]')) {
        state.filtersOpen = false;
        render();
      }

      if (ev.target.closest('[data-ml-stop]')) {
        ev.stopPropagation();
        return;
      }

      var pinBtn = ev.target.closest('[data-ml-pin]');
      if (pinBtn) {
        ev.stopPropagation();
        var slug = pinBtn.getAttribute('data-ml-pin');
        state.pinned[slug] = !state.pinned[slug];
        savePins();
        if (state.category === 'Pinned' && !Object.keys(state.pinned).some(function (k) { return state.pinned[k]; })) {
          state.category = 'All';
        }
        render();
        return;
      }

      var explainBtn = ev.target.closest('[data-ml-explain]');
      if (explainBtn) {
        ev.stopPropagation();
        openSlideDeck(explainBtn.getAttribute('data-ml-explain'), 0);
        return;
      }

      var openDeckBtn = ev.target.closest('[data-ml-open-deck]');
      if (openDeckBtn) {
        ev.stopPropagation();
        openSlideDeck(openDeckBtn.getAttribute('data-ml-open-deck'), 0);
        return;
      }

      var slimBtn = ev.target.closest('[data-ml-slim]');
      if (slimBtn) {
        if (state.expanded) {
          state.expanded = false;
          state.slim = true;
        } else {
          state.slim = !state.slim;
        }
        try { localStorage.setItem('ml-news.pane-slim.v1', state.slim ? '1' : '0'); } catch (_) {}
        state.filtersOpen = false;
        syncUrlState(true);
        render();
        return;
      }

      var expandBtn = ev.target.closest('[data-ml-expand]');
      if (expandBtn) {
        state.expanded = !state.expanded;
        state.filtersOpen = false;
        syncUrlState(true);
        render();
        return;
      }

      var tabBtn = ev.target.closest('[data-ml-tab]');
      if (tabBtn) {
        state.tab = tabBtn.getAttribute('data-ml-tab');
        state.selectedEvalSlug = null;
        state.selectedModelSlug = null;
        state.filtersOpen = false;
        syncUrlState(true);
        refreshActiveTab();
        return;
      }

      var rangeBtn = ev.target.closest('[data-ml-range]');
      if (rangeBtn) {
        state.range = rangeBtn.getAttribute('data-ml-range');
        syncUrlState(false);
        refreshActiveTab();
        return;
      }

      var viewBtn = ev.target.closest('[data-ml-view]');
      if (viewBtn) {
        var mode = viewBtn.getAttribute('data-ml-view');
        if (state.selectedEvalSlug) state.evalInnerView = mode;
        else state.viewMode = mode;
        render();
        return;
      }

      var provBtn = ev.target.closest('[data-ml-prov]');
      if (provBtn) {
        state.provider = provBtn.getAttribute('data-ml-prov');
        refreshActiveTab();
        return;
      }

      var accBtn = ev.target.closest('[data-ml-access]');
      if (accBtn) {
        state.access = accBtn.getAttribute('data-ml-access');
        refreshActiveTab();
        return;
      }

      var catBtn = ev.target.closest('[data-ml-cat]');
      if (catBtn) {
        state.category = catBtn.getAttribute('data-ml-cat');
        render();
        return;
      }

      var psortBtn = ev.target.closest('[data-ml-psort]');
      if (psortBtn) {
        state.pricingSort = psortBtn.getAttribute('data-ml-psort');
        loadPricing();
        return;
      }

      var tviewBtn = ev.target.closest('[data-ml-tview]');
      if (tviewBtn) {
        state.trafficView = tviewBtn.getAttribute('data-ml-tview');
        render();
        return;
      }

      var tsortBtn = ev.target.closest('[data-ml-tsort]');
      if (tsortBtn) {
        state.trafficSort = tsortBtn.getAttribute('data-ml-tsort');
        loadTraffic();
        return;
      }

      var tchartBtn = ev.target.closest('[data-ml-tchart]');
      if (tchartBtn) {
        state.trafficChartMode = tchartBtn.getAttribute('data-ml-tchart');
        state.trafficHighlightLab = null;
        render();
        return;
      }

      var hlLabBtn = ev.target.closest('[data-ml-hl-lab]');
      if (hlLabBtn) {
        var labKey = hlLabBtn.getAttribute('data-ml-hl-lab');
        state.trafficHighlightLab = (state.trafficHighlightLab === labKey) ? null : labKey;
        render();
        return;
      }

      var rtagBtn = ev.target.closest('[data-ml-rtag]');
      if (rtagBtn) {
        state.releaseTag = rtagBtn.getAttribute('data-ml-rtag');
        render();
        return;
      }

      var clearQ = ev.target.closest('[data-ml-clear-q]');
      if (clearQ) {
        state.query = '';
        refreshActiveTab();
        return;
      }

      var resetBtn = ev.target.closest('[data-ml-reset]');
      if (resetBtn) {
        state.provider = 'All';
        state.access = 'all';
        state.query = '';
        state.category = 'All';
        state.releaseTag = 'All';
        state.filtersOpen = false;
        refreshActiveTab();
        return;
      }

      var backEvals = ev.target.closest('[data-ml-back-evals]');
      if (backEvals) {
        state.selectedEvalSlug = null;
        state.selectedModelSlug = null;
        syncUrlState(true);
        if (!state.evalsData) loadEvals();
        else render();
        return;
      }

      var backModel = ev.target.closest('[data-ml-back-model]');
      if (backModel) {
        state.selectedModelSlug = null;
        syncUrlState(true);
        render();
        return;
      }

      var jumpEval = ev.target.closest('[data-ml-jump-eval]');
      if (jumpEval) {
        state.tab = 'evals';
        state.selectedModelSlug = null;
        state.selectedEvalSlug = jumpEval.getAttribute('data-ml-jump-eval');
        syncUrlState(true);
        loadSingleEval(state.selectedEvalSlug, false);
        return;
      }

      var evalRow = ev.target.closest('[data-ml-eval]');
      if (evalRow) {
        state.selectedEvalSlug = evalRow.getAttribute('data-ml-eval');
        state.filtersOpen = false;
        syncUrlState(true);
        loadSingleEval(state.selectedEvalSlug, false);
        return;
      }

      var modelRow = ev.target.closest('[data-ml-model]');
      if (modelRow) {
        state.selectedModelSlug = modelRow.getAttribute('data-ml-model');
        state.filtersOpen = false;
        syncUrlState(true);
        loadModelDetail(state.selectedModelSlug);
        return;
      }
    });

    document.addEventListener('change', function (ev) {
      if (ev.target && ev.target.id === 'ml-prov-select') {
        state.provider = ev.target.value || 'All';
        refreshActiveTab();
      }
    });

    document.addEventListener('input', function (ev) {
      if (ev.target && ev.target.id === 'ml-global-search') {
        state.query = ev.target.value;
        window.clearTimeout(searchTimer);
        searchTimer = window.setTimeout(function () {
          refreshActiveTab();
        }, 160);
      }
    });

    document.addEventListener('keydown', function (ev) {
      if (state.deckOpen) {
        if (ev.key === 'Escape') { closeSlideDeck(); return; }
        if (ev.key === 'ArrowRight') { state.deckSlideIdx += 1; renderSlideDeckModal(); return; }
        if (ev.key === 'ArrowLeft') { state.deckSlideIdx = Math.max(0, state.deckSlideIdx - 1); renderSlideDeckModal(); return; }
      } else if (ev.key === 'Escape' && state.filtersOpen) {
        state.filtersOpen = false;
        render();
      } else if (ev.key === 'Escape' && state.expanded) {
        state.expanded = false;
        syncUrlState(true);
        render();
      }
    });

    window.addEventListener('popstate', function () {
      hydrateFromUrl();
      refreshActiveTab();
    });

    var lastWasMob = isMobileViewport();
    window.addEventListener('resize', function () {
      var nowMob = isMobileViewport();
      if (nowMob !== lastWasMob) {
        lastWasMob = nowMob;
        render();
      }
    });
  }

  function bindFeedFilters() {
    var TAB_ALIASES = {
      all: 'all', paper: 'paper', papers: 'paper',
      opinion: 'opinion', opinions: 'opinion',
      systems: 'systems', system: 'systems',
      education: 'education', guide: 'education', guides: 'education',
      podcast: 'podcast', podcasts: 'podcast',
      eval: 'eval', evals: 'eval',
      release: 'release', releases: 'release'
    };
    var TAB_META = {
      paper:     { title: 'ML Papers', sub: 'Curated arXiv papers paired with 5-slide visual SmallDocs explainers.' },
      opinion:   { title: 'Researcher Opinions', sub: 'Broad-ML essays & analysis across robotics, RL, vision, theory, systems & AI.' },
      systems:   { title: 'ML Systems & Infrastructure', sub: 'Inference engines, kernels, compilers, and production ML engineering.' },
      education: { title: 'Guides & Tutorials', sub: 'Deep technical guides, lectures, and visual walk-throughs.' },
      podcast:   { title: 'ML Podcasts', sub: 'Long-form researcher & founder interviews (Spotify + Apple Podcasts quick-jump).' },
      eval:      { title: 'Benchmarks & Evals', sub: 'Evaluation releases, harness updates, and frontier benchmark analysis.' },
      release:   { title: 'Model Releases', sub: 'Frontier API and open-weights model launches.' }
    };
    var PER_PAGE = 40;
    var activeTab = 'all';
    var boardPage = 1;
    var feedQuery = '';
    var corpusCache = { articles: null, promise: null };

    function normTab(raw) {
      var k = String(raw || '').trim().toLowerCase();
      return TAB_ALIASES[k] || 'all';
    }

    function readFeedUrl() {
      try {
        var sp = new URLSearchParams(window.location.search || '');
        activeTab = normTab(sp.get('tab'));
        var p = parseInt(sp.get('p') || '1', 10);
        boardPage = (!isNaN(p) && p >= 1) ? p : 1;
      } catch (_) {
        activeTab = 'all';
        boardPage = 1;
      }
    }

    function syncFeedUrl(mode) {
      try {
        if (!window.history || (window.location.pathname !== '/' && window.location.pathname !== '/news')) return;
        var u = new URL(window.location.href);
        if (activeTab === 'all') {
          u.searchParams.delete('tab');
        } else {
          u.searchParams.set('tab', activeTab);
          if (boardPage > 1) u.searchParams.set('p', String(boardPage));
          else u.searchParams.delete('p');
        }
        var target = u.pathname + (u.searchParams.toString() ? '?' + u.searchParams.toString() : '') + u.hash;
        var cur = window.location.pathname + window.location.search + window.location.hash;
        if (target === cur) return;
        if (mode === 'replace') window.history.replaceState(null, '', target);
        else window.history.pushState(null, '', target);
      } catch (_) {}
    }

    function ensureCorpus() {
      if (corpusCache.articles) return Promise.resolve(corpusCache.articles);
      if (corpusCache.promise) return corpusCache.promise;
      corpusCache.promise = fetch('/articles.json?limit=500', { credentials: 'same-origin' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          var list = (d && Array.isArray(d.articles)) ? d.articles : [];
          corpusCache.articles = list;
          corpusCache.promise = null;
          return list;
        })
        .catch(function () {
          corpusCache.promise = null;
          return [];
        });
      return corpusCache.promise;
    }

    function ensureBoardPanel() {
      var panel = document.getElementById('ml-filtered-board');
      if (panel) return panel;
      var intro = document.getElementById('feed-intro');
      if (!intro || !intro.parentNode) return null;
      panel = document.createElement('div');
      panel.id = 'ml-filtered-board';
      panel.className = 'ml-filtered-board';
      intro.parentNode.insertBefore(panel, intro.nextSibling);
      return panel;
    }

    function relTime(ts) {
      if (!ts) return '';
      var sec = Math.max(0, Math.floor(Date.now() / 1000) - Number(ts));
      if (sec < 3600) return Math.max(1, Math.floor(sec / 60)) + 'm';
      if (sec < 86400) return Math.floor(sec / 3600) + 'h';
      return Math.floor(sec / 86400) + 'd';
    }

    function domainOf(url) {
      try { return new URL(url, window.location.origin).hostname.replace(/^www\./i, ''); } catch (_) { return ''; }
    }

    function matchesArticle(a) {
      if (!a || !a.title) return false;
      var cat = String(a.category || '').toLowerCase();
      var tags = Array.isArray(a.tags) ? a.tags.map(function (t) { return String(t).toLowerCase(); }) : [];
      var matchTab = activeTab === 'all' || cat === activeTab || tags.indexOf(activeTab) >= 0;
      if (!matchTab) return false;
      if (!feedQuery) return true;
      var hay = (a.title + ' ' + (a.source || '') + ' ' + (a.url || '') + ' ' + tags.join(' ')).toLowerCase();
      return hay.indexOf(feedQuery) >= 0;
    }

    function buildPaginationHtml(total, cur, per) {
      var pages = Math.max(1, Math.ceil(total / per));
      if (pages <= 1) return '';
      var pts = [];
      if (pages <= 7) {
        for (var i = 1; i <= pages; i++) pts.push(i);
      } else {
        var raw = [1, 2, cur - 1, cur, cur + 1, pages - 1, pages].filter(function (n) { return n >= 1 && n <= pages; });
        raw.sort(function (a, b) { return a - b; });
        var uniq = raw.filter(function (v, idx, arr) { return idx === 0 || arr[idx - 1] !== v; });
        for (var j = 0; j < uniq.length; j++) {
          if (j > 0 && uniq[j] - uniq[j - 1] > 1) pts.push('gap');
          pts.push(uniq[j]);
        }
      }
      var prevSvg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>';
      var nextSvg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>';
      var html = '<nav class="feed-pagination" aria-label="Board pagination"><div class="feed-pag-controls">';
      if (cur > 1) html += '<button type="button" class="feed-pag-btn is-nav" data-ml-page="' + (cur - 1) + '">' + prevSvg + '<span>Prev</span></button>';
      else html += '<span class="feed-pag-btn is-nav is-disabled" aria-disabled="true">' + prevSvg + '<span>Prev</span></span>';
      pts.forEach(function (tok) {
        if (tok === 'gap') html += '<span class="feed-pag-gap" aria-hidden="true">…</span>';
        else if (tok === cur) html += '<span class="feed-pag-btn is-page is-active" aria-current="page">' + tok + '</span>';
        else html += '<button type="button" class="feed-pag-btn is-page" data-ml-page="' + tok + '">' + tok + '</button>';
      });
      if (cur < pages) html += '<button type="button" class="feed-pag-btn is-nav" data-ml-page="' + (cur + 1) + '"><span>Next</span>' + nextSvg + '</button>';
      else html += '<span class="feed-pag-btn is-nav is-disabled" aria-disabled="true"><span>Next</span>' + nextSvg + '</span>';
      var start = (cur - 1) * per + 1;
      var stop = Math.min(total, cur * per);
      html += '</div><span class="feed-pag-meta">' + start + '–' + stop + ' of ' + total + '</span></nav>';
      return html;
    }

    function renderFilteredBoard(articles) {
      var box = document.getElementById('bigbox');
      var panel = ensureBoardPanel();
      if (!box || !panel) return;
      box.classList.add('is-ml-filtered');
      panel.style.display = 'block';

      var filtered = (articles || []).filter(matchesArticle);
      filtered.sort(function (a, b) { return (Number(b.time) || 0) - (Number(a.time) || 0); });
      var totalPages = Math.max(1, Math.ceil(filtered.length / PER_PAGE));
      if (boardPage > totalPages) boardPage = totalPages;
      if (boardPage < 1) boardPage = 1;
      var slice = filtered.slice((boardPage - 1) * PER_PAGE, boardPage * PER_PAGE);
      var meta = TAB_META[activeTab] || { title: 'Matching ML Stories', sub: 'Filtered across the full ML News archive.' };

      var rowsHtml = '';
      if (!slice.length) {
        rowsHtml = '<div class="company-articles-note" style="padding:18px 6px">No matching stories found in this category yet.</div>';
      } else {
        var TRI_SVG = '<svg class="feed-stub-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13.73 4a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/></svg>';
        var CMT_SVG = '<svg class="feed-ico-svg" width="13.5" height="13.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>';
        var EXT_ICO = '<svg class="ml-sdoc-ext" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>';
        var CAT_SET = { paper: 1, opinion: 1, systems: 1, education: 1, podcast: 1, eval: 1, release: 1, video: 1 };
        rowsHtml = slice.map(function (a) {
          var dom = domainOf(a.url) || a.source || '';
          var expl = String(a.explainerUrl || a.explainerurl || '').trim();
          var cat = String(a.category || 'paper').toLowerCase();
          var score = Math.max(1, Number(a.score || 1));
          var voteStub = '<button type="button" class="clicky vote-btn feed-stub" data-ml-vote-id="' + esc(a.id || '') + '" title="Upvote" aria-label="Upvote">' +
            TRI_SVG + '<span class="score feed-vote-count">' + score + '</span></button>';
          var favLetter = (dom ? dom.charAt(0) : 'M').toUpperCase();
          var favHtml = '<span class="feed-fav" aria-hidden="true"><span class="feed-fav-fb">' + esc(favLetter) + '</span>' +
            (dom ? '<img src="https://www.google.com/s2/favicons?domain=' + encodeURIComponent(dom) + '&sz=64" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.style.display=\'none\'">' : '') +
            '</span>';
          var explHtml = expl.indexOf('https://smalldocs.org/p/') === 0
            ? '<a class="ml-sdoc-pill" href="' + esc(expl) + '" target="_blank" rel="noopener" title="Read the visual SmallDocs explainer">' +
              '<svg class="ml-sdoc-ico" width="13" height="13" viewBox="0 0 32 32" fill="none" aria-hidden="true"><rect x="2" y="2" width="28" height="28" rx="7" fill="currentColor" fill-opacity=".14"/><rect x="2" y="2" width="28" height="28" rx="7" stroke="currentColor" stroke-width="2.4"/><path d="M9 11h14M9 16h11M9 21h8" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>' +
              '<span>SmallDocs explainer</span>' + EXT_ICO + '</a>'
            : '';
          var nCmt = Number(a.comments || 0);
          var itemLink = a.id
            ? ('<a class="feed-foot-link feed-comment-btn" href="/item?id=' + esc(a.id) + '" aria-label="' + (nCmt ? (nCmt + ' comments') : 'Comments') + '">' +
                CMT_SVG + (nCmt > 0 ? '<span class="feed-act-cnt">' + nCmt + '</span>' : '') + '</a>')
            : '';
          var topicTags = (Array.isArray(a.tags) ? a.tags : []).filter(function (t) {
            var low = String(t || '').toLowerCase();
            return low && !CAT_SET[low];
          }).slice(0, 2);
          var topicHtml = topicTags.length
            ? ('<span class="feed-topic-row">' + topicTags.map(function (t) {
                return '<a class="feed-topic-pill" href="/topic/' + encodeURIComponent(String(t).toLowerCase()) + '">' + esc(t) + '</a>';
              }).join('') + '</span>')
            : '';
          var age = relTime(a.time);
          var dispTitle = (function () {
            var t = String(a.title || '');
            var src = String(a.source || '').replace(/\s*\((?:youtube|apple(?:\s+podcasts)?|spotify|podcast|video|audio)\)\s*$/i, '').trim();
            var isGenericHost = /^(?:youtube\.com|youtu\.be|podcasts\.apple\.com|open\.spotify\.com|spotify\.com|overcast\.fm|pocketcasts\.com|transistor\.fm|simplecast\.com|megaphone\.fm|omny\.fm|anchor\.fm|vimeo\.com|medium\.com|substack\.com)$/i.test(dom);
            if (!src || (!isGenericHost && cat !== 'podcast')) return t;
            if (/^(?:podcast|podcasts|episode|video|youtube|apple podcasts|spotify|substack|medium|ml news)$/i.test(src)) return t;
            var tl = t.toLowerCase(), sl = src.toLowerCase(), fw = sl.split(/\s+/)[0] || '';
            if (tl.indexOf(sl) >= 0 || (fw.length >= 5 && tl.indexOf(fw) === 0)) return t;
            return src + ': ' + t;
          })();
          var outHref = a.url || ('/item?id=' + a.id);
          if (outHref && /^https?:\/\//i.test(outHref) && outHref.indexOf('utm_source=') < 0) {
            outHref += (outHref.indexOf('?') >= 0 ? '&' : '?') + 'utm_source=mlnews.fyi';
          }
          var catLabels = { paper: 'Paper', opinion: 'Opinion', systems: 'Systems', education: 'Education', podcast: 'Podcast', eval: 'Eval', release: 'Release' };
          var catLabel = catLabels[cat] || (cat.charAt(0).toUpperCase() + cat.slice(1));
          return '<article class="feed-card">' +
            voteStub +
            '<div class="feed-card-inner">' +
              '<div class="feed-body"><div class="feed-content">' +
                '<div class="feed-hl titleline"><a href="' + esc(outHref) + '" target="_blank" rel="noopener">' + esc(dispTitle) + '</a></div>' +
                '<div class="feed-foot subline">' +
                  favHtml +
                  (dom ? '<span class="feed-foot-domain"><a href="/from?site=' + encodeURIComponent(dom) + '">' + esc(dom) + '</a></span><span class="feed-dot feed-foot-domain-dot"> · </span>' : '') +
                  itemLink +
                  explHtml +
                  topicHtml +
                '</div>' +
              '</div></div>' +
              '<div class="feed-meta-col">' +
                '<span class="feed-pill ml-feed-pill is-' + esc(cat) + '">' + esc(catLabel) + '</span>' +
                (age ? '<div class="feed-meta-bot"><span class="age feed-meta-age">' + esc(age) + '</span></div>' : '') +
              '</div>' +
            '</div>' +
          '</article>';
        }).join('');
      }

      panel.innerHTML =
        '<div class="company-articles-head"><div><h2>' + esc(meta.title) + ' (' + filtered.length + ')</h2>' +
        '<p class="company-articles-note">' + esc(meta.sub) + '</p></div></div>' +
        '<div class="ml-board-list">' + rowsHtml + '</div>' +
        buildPaginationHtml(filtered.length, boardPage, PER_PAGE);

      panel.querySelectorAll('[data-ml-vote-id]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var sid = btn.getAttribute('data-ml-vote-id');
          if (!sid || btn.classList.contains('is-voted')) return;
          btn.classList.add('is-voted');
          var cnt = btn.querySelector('.feed-vote-count');
          if (cnt) cnt.textContent = String((parseInt(cnt.textContent, 10) || 1) + 1);
          fetch('/vote?id=' + encodeURIComponent(sid) + '&how=up&js=t', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: 'js=t'
          }).catch(function () {});
        });
      });

      panel.querySelectorAll('[data-ml-page]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var next = parseInt(btn.getAttribute('data-ml-page'), 10);
          if (!isNaN(next) && next >= 1) {
            boardPage = next;
            syncFeedUrl('push');
            renderFilteredBoard(articles);
            var intro = document.getElementById('feed-intro');
            if (intro && intro.scrollIntoView) intro.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        });
      });

      applyVisitedClasses(panel);
    }

    function applyFeedFilter() {
      document.querySelectorAll('[data-ml-feed-tab]').forEach(function (b) {
        b.classList.toggle('is-active', (b.getAttribute('data-ml-feed-tab') || 'all') === activeTab);
      });
      var box = document.getElementById('bigbox');
      var panel = document.getElementById('ml-filtered-board');
      if (activeTab === 'all' && !feedQuery) {
        if (box) box.classList.remove('is-ml-filtered');
        if (panel) panel.style.display = 'none';
        return;
      }
      if (corpusCache.articles) {
        renderFilteredBoard(corpusCache.articles);
      } else {
        var p = ensureBoardPanel();
        if (box) box.classList.add('is-ml-filtered');
        if (p) {
          p.style.display = 'block';
          p.innerHTML = '<div class="company-articles-loading">Loading stories…</div>';
        }
        ensureCorpus().then(function (list) {
          if (activeTab !== 'all' || feedQuery) renderFilteredBoard(list);
        });
      }
    }

    document.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('[data-ml-feed-tab]') : null;
      if (!btn) return;
      activeTab = normTab(btn.getAttribute('data-ml-feed-tab'));
      boardPage = 1;
      syncFeedUrl('push');
      applyFeedFilter();
    });

    window.addEventListener('popstate', function () {
      readFeedUrl();
      applyFeedFilter();
    });

    var feedSearch = document.getElementById('uf-search');
    if (feedSearch) {
      feedSearch.addEventListener('input', function () {
        feedQuery = (feedSearch.value || '').trim().toLowerCase();
        boardPage = 1;
        applyFeedFilter();
      });
    }

    readFeedUrl();
    if (activeTab !== 'all') applyFeedFilter();
  }

  function init() {
    initVisitedTracking();
    hydrateFromUrl();
    mountSplitLayout();
    bindEvents();
    bindFeedFilters();
    refreshActiveTab();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();

/* Related stories ("Keep reading on ML News") on /item?id=... pages to cut bounce rate */
(function () {
  if (window.location.pathname !== '/item') return;
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function tokenize(s) {
    return String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().split(/\s+/).filter(function (w) { return w.length >= 4; });
  }
  function run() {
    if (document.querySelector('.item-related-ssr')) return;
    var fat = document.querySelector('table.fatitem');
    if (!fat || document.getElementById('ml-item-related')) return;
    var titleEl = fat.querySelector('.titleline > a');
    var curTitle = titleEl ? titleEl.textContent.trim() : '';
    var curHref = titleEl ? (titleEl.getAttribute('href') || '') : '';
    var params = new URLSearchParams(window.location.search);
    var curId = params.get('id') || '';
    var words = tokenize(curTitle);

    fetch('/articles.json?limit=90', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !Array.isArray(data.articles)) return;
        var scored = data.articles.filter(function (a) {
          if (!a || !a.title) return false;
          if (curId && String(a.id) === curId) return false;
          if (curHref && a.url === curHref) return false;
          return true;
        }).map(function (a) {
          var s = 0;
          var aWords = tokenize(a.title + ' ' + (a.tags || []).join(' ') + ' ' + (a.source || ''));
          for (var i = 0; i < words.length; i++) {
            if (aWords.indexOf(words[i]) >= 0) s += 3;
          }
          if (a.explainer_url) s += 0.4;
          return { item: a, score: s };
        });
        scored.sort(function (x, y) { return (y.score - x.score) || ((y.item.time || 0) - (x.item.time || 0)); });
        var picks = scored.slice(0, 5).map(function (x) { return x.item; });
        if (!picks.length) return;

        var box = document.createElement('section');
        box.id = 'ml-item-related';
        box.className = 'item-related-box';
        box.innerHTML =
          '<div class="item-related-head">' +
            '<h3>Keep reading on ML News</h3>' +
            '<div class="item-related-links"><a href="/">Live Evals</a> · <a href="/evals">Benchmarks</a> · <a href="/traffic">Traffic</a> · <a href="/pricing">Pricing</a> · <a href="/open-weights">Open Weights</a></div>' +
          '</div>' +
          '<div class="item-related-list">' +
          picks.map(function (a) {
            var href = a.id ? ('/item?id=' + encodeURIComponent(a.id)) : (a.url || '/');
            var cat = a.category ? ('<span class="item-related-cat">' + esc(a.category) + '</span>') : '';
            var src = a.source ? ('<span>' + esc(a.source) + '</span>') : '';
            return '<a class="item-related-row" href="' + esc(href) + '">' +
              '<span class="item-related-title">' + esc(a.title) + '</span>' +
              '<span class="item-related-meta">' + cat + src + '</span>' +
            '</a>';
          }).join('') +
          '</div>';
        var bigboxTd = document.querySelector('#bigbox > td') || fat.parentNode;
        if (bigboxTd) bigboxTd.appendChild(box);
      })
      .catch(function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run);
  else run();
})();

/* Podcast quick-jump pills (Spotify + Apple Podcasts) & Video badges for Education stories */
(function () {
  var SPOTIFY_SVG = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm4.58 14.42a.75.75 0 0 1-1.03.25c-2.82-1.72-6.37-2.11-10.55-1.15a.75.75 0 1 1-.33-1.46c4.57-1.05 8.5-.6 11.66 1.33a.75.75 0 0 1 .25 1.03zm1.22-2.72a.94.94 0 0 1-1.29.31c-3.23-1.98-8.15-2.56-11.97-1.4a.94.94 0 1 1-.55-1.8c4.36-1.32 9.79-.68 13.5 1.6a.94.94 0 0 1 .31 1.29zm.1-2.83C14.03 8.57 7.64 8.36 3.94 9.48a1.12 1.12 0 1 1-.65-2.15c4.25-1.29 11.31-1.04 15.77 1.61a1.12 1.12 0 0 1-1.16 1.93z"/></svg>';
  var APPLE_SVG = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="11" r="2.2"/><path d="M12 13.5V21"/><path d="M7.5 16.2a7 7 0 1 1 9 0"/><path d="M9.6 13.8a3.8 3.8 0 1 1 4.8 0"/></svg>';
  var POD_HOST_RE = /(?:^|\.)(?:podcasts\.apple\.com|open\.spotify\.com|dwarkesh\.com|latent\.space|omny\.fm|transistor\.fm|megaphone\.fm|simplecast\.com|overcast\.fm|pocketcasts\.com)$/i;
  var VIDEO_HOST_RE = /(?:^|\.)(?:youtube\.com|youtu\.be|vimeo\.com)$/i;

  function cleanPodcastQuery(title, showName) {
    var t = String(title || '').replace(/\s+/g, ' ').trim();
    if (t.indexOf(' | ') > 18) t = t.split(' | ')[0].trim();
    t = t.replace(/\s+[—–-]\s+(?:podcast|episode)$/i, '').replace(/["“”]/g, '').trim();
    var show = String(showName || '').replace(/\s*\((?:youtube|apple(?:\s+podcasts)?|spotify|podcast|video|audio)\)\s*$/i, '').replace(/\s+/g, ' ').trim();
    if (show && /^(?:episode|podcast|guide|video|ml news)$/i.test(show)) show = '';
    var q = t;
    if (show && t.toLowerCase().indexOf(show.toLowerCase()) < 0) q = show + ' ' + t;
    if (q.length > 74) {
      var cut = q.slice(0, 74);
      var sp = cut.lastIndexOf(' ');
      q = (sp > 35 ? cut.slice(0, sp) : cut).trim();
    }
    return q;
  }

  function isPodcastUrl(href) {
    if (!href) return false;
    try {
      var u = new URL(href, window.location.origin);
      if (u.hostname.indexOf('open.spotify.com') >= 0) return /^\/(?:episode|show)\//i.test(u.pathname);
      return POD_HOST_RE.test(u.hostname);
    } catch (_) { return false; }
  }

  function isVideoUrl(href) {
    if (!href) return false;
    try {
      var u = new URL(href, window.location.origin);
      return VIDEO_HOST_RE.test(u.hostname);
    } catch (_) { return false; }
  }

  var EXT_SVG = '<svg class="pod-listen-ext" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>';
  var podLinksCache = {};

  function escAttr(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function renderListenPills(row, info) {
    var sp = info && info.spotifyUrl && /^https:\/\/open\.spotify\.com\/(?:episode|show)\//i.test(info.spotifyUrl) ? info.spotifyUrl : '';
    var ap = info && info.appleUrl && /^https:\/\/podcasts\.apple\.com\//i.test(info.appleUrl) ? info.appleUrl : '';
    if (!sp && !ap) {
      row.style.display = 'none';
      row.innerHTML = '';
      return;
    }
    row.style.display = '';
    var spTitle = (info && info.spotifyMatch === 'episode') ? 'Listen to episode on Spotify' : 'Open show on Spotify';
    var html = '<span class="pod-listen-lbl">Listen:</span>';
    if (sp) {
      html += '<a class="pod-listen-pill is-spotify" href="' + escAttr(sp) + '" target="_blank" rel="noopener" title="' + escAttr(spTitle) + '">' +
        SPOTIFY_SVG + '<span>Spotify</span>' + EXT_SVG + '</a>';
    }
    if (ap) {
      html += '<a class="pod-listen-pill is-apple" href="' + escAttr(ap) + '" target="_blank" rel="noopener" title="Listen on Apple Podcasts">' +
        APPLE_SVG + '<span>Apple Podcasts</span>' + EXT_SVG + '</a>';
    }
    row.innerHTML = html;
  }

  function seedInfoFromHref(href) {
    var isApple = /podcasts\.apple\.com\/[^?\s]+\/id\d+/i.test(href || '');
    var isSpotify = /open\.spotify\.com\/(?:episode|show)\/[A-Za-z0-9]{22}/i.test(href || '');
    return {
      spotifyUrl: isSpotify ? href : '',
      spotifyMatch: /open\.spotify\.com\/episode\//i.test(href || '') ? 'episode' : (isSpotify ? 'show' : 'none'),
      appleUrl: isApple ? href : '',
      appleMatch: isApple ? 'episode' : 'none'
    };
  }

  function resolvePendingRows(pending) {
    if (!pending.length) return;
    var toFetch = [];
    var byUrl = {};
    for (var i = 0; i < pending.length; i++) {
      var p = pending[i];
      if (podLinksCache[p.url]) {
        renderListenPills(p.row, podLinksCache[p.url]);
      } else {
        if (!byUrl[p.url]) {
          byUrl[p.url] = [];
          toFetch.push({ url: p.url, title: p.title, source: p.source });
        }
        byUrl[p.url].push(p.row);
      }
    }
    if (!toFetch.length) return;
    fetch('/podcast-links', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: toFetch })
    })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !data.ok || !data.links) return;
        Object.keys(data.links).forEach(function (u) {
          podLinksCache[u] = data.links[u];
          var rows = byUrl[u] || [];
          for (var j = 0; j < rows.length; j++) {
            renderListenPills(rows[j], data.links[u]);
          }
        });
      })
      .catch(function () {});
  }

  function buildListenRow(title, showName, href, pending) {
    var row = document.createElement('div');
    row.className = 'pod-listen-row';
    var seed = seedInfoFromHref(href);
    renderListenPills(row, podLinksCache[href] || seed);
    if (pending && (!seed.spotifyUrl || !seed.appleUrl)) {
      pending.push({ row: row, url: href, title: String(title || '').trim(), source: String(showName || '').trim() });
    }
    return row;
  }

  function enhanceCards(scope) {
    var root = scope || document;
    var cards = root.querySelectorAll ? root.querySelectorAll('.feed-card') : [];
    var pending = [];
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      if (card.dataset.mlMediaDone === '1') continue;
      var hl = card.querySelector('.feed-hl a');
      if (!hl) continue;
      var href = hl.getAttribute('href') || '';
      var isPod = !!card.querySelector('.feed-pill.is-podcast') || isPodcastUrl(href);
      var isEdu = !!card.querySelector('.feed-pill.is-education');
      card.dataset.mlMediaDone = '1';

      if (isPod) {
        var showEl = card.querySelector('.feed-meta-sub');
        var showName = showEl ? showEl.textContent : '';
        var row = buildListenRow(hl.textContent, showName, href, pending);
        var foot = card.querySelector('.feed-foot');
        if (row && foot) {
          row.classList.add('is-inline-foot');
          var moreBtn = foot.querySelector('.mob-more-btn');
          var mobAge = foot.querySelector('.mob-age');
          var anchor = mobAge || moreBtn;
          if (anchor && anchor.parentNode === foot) {
            foot.insertBefore(row, anchor);
          } else {
            foot.appendChild(row);
          }
        } else {
          var host = card.querySelector('.feed-content') || card.querySelector('.feed-body');
          if (row && host) host.appendChild(row);
        }
      }
    }
    var fat = root.querySelector ? root.querySelector('table.fatitem') : null;
    if (fat && fat.dataset.mlMediaDone !== '1') {
      var itemLink = fat.querySelector('.titleline > a');
      var itemHref = itemLink ? (itemLink.getAttribute('href') || '') : '';
      if (itemLink && isPodcastUrl(itemHref)) {
        fat.dataset.mlMediaDone = '1';
        var itemRow = buildListenRow(itemLink.textContent, '', itemHref, pending);
        var subTd = fat.querySelector('td.subtext');
        if (itemRow && subTd) subTd.appendChild(itemRow);
      }
    }
    resolvePendingRows(pending);
  }

  function boot() {
    enhanceCards(document);
    var target = document.getElementById('hnmain') || document.body;
    if (!target || typeof MutationObserver === 'undefined') return;
    var scheduled = false;
    var mo = new MutationObserver(function () {
      if (scheduled) return;
      scheduled = true;
      window.requestAnimationFrame(function () {
        scheduled = false;
        enhanceCards(target);
      });
    });
    mo.observe(target, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
