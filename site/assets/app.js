/**
 * 具身智能与标准动态雷达 — Core Business Logic & Interactive UI
 * Pure modular vanilla ES module (zero runtime dependencies, works in browser & Node tests)
 */

export const PAGE_SIZE = 50;

export const TRACK_META = Object.freeze({
  committee: { label: '标委会', short: '标委会' },
  standard: { label: '标准追踪', short: '标准' },
  policy: { label: '政策法规', short: '政策' },
  tech: { label: '前沿技术', short: '技术' },
});

export const CANONICAL_LEVELS = Object.freeze(['国标', '行标', '团标', '国际']);

export const CANONICAL_STATUSES = Object.freeze([
  '拟立项',
  '征求意见',
  '正在审批',
  '即将实施',
  '现行',
  '废止',
]);

/* ==========================================================================
   1. Security & Formatting Utilities (Pure, Exported for Unit Tests)
   ========================================================================== */

/**
 * Strictly validate an external URL for safe navigation.
 * Allows only http:// and https://, rejects control chars, javascript:/data:/file:,
 * userinfo (@) in authority, backslashes in authority, and malformed URLs.
 * Returns normalized URL string or null.
 */
export function safeExternalUrl(raw) {
  if (typeof raw !== 'string') return null;
  if (/[\u0000-\u001F\u007F]/.test(raw)) return null;

  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (!/^https?:\/\//i.test(trimmed)) return null;

  const schemeEnd = trimmed.indexOf('://');
  const afterScheme = trimmed.slice(schemeEnd + 3);
  const authority = afterScheme.split(/[/?#]/)[0];
  if (!authority || authority.includes('@') || authority.includes('\\')) {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(trimmed);
  } catch {
    return null;
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return null;
  }
  if (parsed.username || parsed.password) {
    return null;
  }
  if (!parsed.hostname || /\s/.test(parsed.hostname)) {
    return null;
  }
  return parsed.href;
}

/**
 * Strict HTML entity escaping helper.
 */
export function escapeHtml(value) {
  if (value == null) return '';
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

function parseTimestampMs(input) {
  if (typeof input !== 'string') return NaN;
  const trimmed = input.trim();
  if (!trimmed) return NaN;

  // Handle naive "YYYY-MM-DD HH:mm(:ss)?" as CST (+08:00)
  if (/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$/.test(trimmed)) {
    return Date.parse(trimmed.replace(' ', 'T') + '+08:00');
  }
  return Date.parse(trimmed);
}

/**
 * Format a date or ISO timestamp as YYYY-MM-DD (in CST / UTC+8 without drift).
 */
export function formatDateShort(input) {
  if (typeof input !== 'string') return '';
  const trimmed = input.trim();
  if (!trimmed) return '';

  // Plain date string: preserve directly without timezone conversion
  const plainMatch = trimmed.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/);
  if (plainMatch) {
    return `${plainMatch[1]}-${pad2(Number(plainMatch[2]))}-${pad2(Number(plainMatch[3]))}`;
  }

  const ms = parseTimestampMs(trimmed);
  if (!Number.isFinite(ms)) return '';

  const cst = new Date(ms + 8 * 3600 * 1000);
  return `${cst.getUTCFullYear()}-${pad2(cst.getUTCMonth() + 1)}-${pad2(cst.getUTCDate())}`;
}

/**
 * Format an ISO timestamp in China Standard Time: "YYYY-MM-DD HH:mm CST".
 */
export function formatDateTimeCST(input) {
  if (typeof input !== 'string') return '—';
  const trimmed = input.trim();
  if (!trimmed) return '—';

  if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
    return trimmed;
  }

  const ms = parseTimestampMs(trimmed);
  if (!Number.isFinite(ms)) return trimmed;

  const cst = new Date(ms + 8 * 3600 * 1000);
  const datePart = `${cst.getUTCFullYear()}-${pad2(cst.getUTCMonth() + 1)}-${pad2(cst.getUTCDate())}`;
  const timePart = `${pad2(cst.getUTCHours())}:${pad2(cst.getUTCMinutes())}`;
  return `${datePart} ${timePart} CST`;
}

/**
 * Format latency in milliseconds cleanly.
 */
export function formatLatency(ms) {
  if (ms == null || ms === '') return '—';
  const num = Number(ms);
  if (!Number.isFinite(num) || num < 0) return '—';
  if (num < 1000) return `${Math.round(num)} ms`;
  return `${(num / 1000).toFixed(2)} s`;
}

/* ==========================================================================
   2. Domain Normalization & Semantics (Pure, Exported)
   ========================================================================== */

export function normalizeLevel(raw) {
  if (typeof raw !== 'string') return '';
  const s = raw.trim();
  if (!s) return '';

  const upper = s.toUpperCase();
  if (
    s === '国标' ||
    s.includes('国家标准') ||
    upper === 'GB' ||
    upper.startsWith('GB/')
  ) {
    return '国标';
  }
  if (
    s === '行标' ||
    s.includes('行业标准') ||
    /^(YD|SJ|JB|QB|GA|JT|NB|DL|MT|HG|YS)(\/T)?$/i.test(upper)
  ) {
    return '行标';
  }
  if (s === '团标' || s.includes('团体标准')) {
    return '团标';
  }
  if (
    s === '国际' ||
    s.includes('国际标准') ||
    /^(ISO|IEC|ITU|IEEE)/i.test(upper)
  ) {
    return '国际';
  }
  return s;
}

export function normalizeStatusMeta(rawStatus) {
  const label = typeof rawStatus === 'string' && rawStatus.trim() ? rawStatus.trim() : '动态';
  const lower = label.toLowerCase();

  if (
    label.includes('废止') ||
    label.includes('终止') ||
    label.includes('撤销') ||
    lower.includes('withdrawn')
  ) {
    return { label, tone: 'deprecated' };
  }
  if (label.includes('即将实施')) {
    return { label, tone: 'upcoming' };
  }
  if (
    label.includes('现行') ||
    label.includes('已发布') ||
    label.includes('正式发布') ||
    label.includes('政策发布') ||
    label.includes('版本发布') ||
    label === '发布'
  ) {
    return { label, tone: 'active' };
  }
  if (
    label.includes('征求意见') ||
    label.includes('正在审批') ||
    label.includes('报批') ||
    label.includes('公示') ||
    label.includes('审查')
  ) {
    return { label, tone: 'review' };
  }
  if (
    label.includes('拟立项') ||
    label.includes('立项') ||
    label.includes('正在起草') ||
    label.includes('起草') ||
    label.includes('计划') ||
    label.includes('征集')
  ) {
    return { label, tone: 'draft' };
  }
  return { label, tone: 'neutral' };
}

export function normalizeDraftingOrgs(raw) {
  if (!raw) return [];
  const list = Array.isArray(raw)
    ? raw
    : typeof raw === 'string'
      ? raw.split(/[、,，;；\n]+/)
      : [];
  const seen = new Set();
  const out = [];
  for (const entry of list) {
    if (typeof entry !== 'string') continue;
    const cleaned = entry.trim();
    if (cleaned && !seen.has(cleaned)) {
      seen.add(cleaned);
      out.push(cleaned);
    }
  }
  return out;
}

export function normalizeItem(raw = {}) {
  const publishedAt = formatDateShort(raw.published_at || '');
  const firstSeen = typeof raw.first_seen === 'string' ? raw.first_seen.trim() : '';
  const lastSeen = typeof raw.last_seen === 'string' ? raw.last_seen.trim() : '';
  const effectiveDate = publishedAt || formatDateShort(firstSeen);

  const rawEvents = Array.isArray(raw.events) ? raw.events : [];
  const events = rawEvents
    .filter((ev) => ev && typeof ev === 'object')
    .map((ev) => ({
      date: formatDateShort(ev.date || ev.event_date || '') || String(ev.date || ev.event_date || '').trim(),
      type: String(ev.type || ev.event_type || '动态').trim(),
      source_name: String(ev.source_name || raw.source_name || '').trim(),
      url: typeof ev.url === 'string' ? ev.url.trim() : '',
    }))
    .sort((a, b) => (b.date || '').localeCompare(a.date || ''));

  const rawAttachments = Array.isArray(raw.attachments) ? raw.attachments : [];
  const attachments = rawAttachments
    .filter((a) => a && typeof a === 'object' && typeof a.url === 'string')
    .map((a) => ({
      label: String(a.label || a.name || a.title || '官方附件').trim(),
      url: a.url.trim(),
    }));

  const rawTags = Array.isArray(raw.tags) ? raw.tags : [];
  const tags = rawTags
    .map((t) => (typeof t === 'string' ? t.trim() : ''))
    .filter(Boolean);

  const rawLevel = typeof raw.level === 'string' ? raw.level.trim() : '';
  const track = typeof raw.track === 'string' && TRACK_META[raw.track] ? raw.track : 'standard';

  return {
    id: raw.id != null ? String(raw.id) : '',
    project_key: typeof raw.project_key === 'string' ? raw.project_key.trim() : '',
    track,
    relevance: raw.relevance === 'core' ? 'core' : 'related',
    level: rawLevel,
    level_canonical: normalizeLevel(rawLevel),
    std_code: typeof raw.std_code === 'string' ? raw.std_code.trim() : '',
    plan_code: typeof raw.plan_code === 'string' ? raw.plan_code.trim() : '',
    status: typeof raw.status === 'string' ? raw.status.trim() : '',
    title: typeof raw.title === 'string' ? raw.title.trim() : '(无标题)',
    summary: typeof raw.summary === 'string' ? raw.summary.trim() : '',
    org: typeof raw.org === 'string' ? raw.org.trim() : '',
    drafting_orgs: normalizeDraftingOrgs(raw.drafting_orgs),
    published_at: publishedAt,
    first_seen: firstSeen,
    last_seen: lastSeen,
    effective_date: effectiveDate,
    source_id: typeof raw.source_id === 'string' ? raw.source_id.trim() : '',
    source_name: typeof raw.source_name === 'string' ? raw.source_name.trim() : '',
    url: typeof raw.url === 'string' ? raw.url.trim() : '',
    attachments,
    tags,
    is_new: Boolean(raw.is_new),
    events,
  };
}

export function normalizeSource(raw = {}) {
  const statusRaw = typeof raw.status === 'string' ? raw.status.trim().toLowerCase() : 'ok';
  let status = 'error';
  if (statusRaw === 'ok' || statusRaw === 'healthy') status = 'ok';
  else if (statusRaw === 'degraded' || statusRaw === 'warning') status = 'degraded';

  return {
    id: typeof raw.id === 'string' ? raw.id.trim() : '',
    name: typeof raw.name === 'string' ? raw.name.trim() : '(未命名信源)',
    track: typeof raw.track === 'string' && TRACK_META[raw.track] ? raw.track : 'standard',
    adapter: typeof raw.adapter === 'string' ? raw.adapter.trim() : '',
    url: typeof raw.url === 'string' ? raw.url.trim() : '',
    homepage: typeof raw.homepage === 'string' ? raw.homepage.trim() : '',
    status,
    http_status: raw.http_status != null && raw.http_status !== '' ? Number(raw.http_status) : null,
    latency_ms: raw.latency_ms != null && raw.latency_ms !== '' ? Number(raw.latency_ms) : null,
    fetched_count: Number.isFinite(Number(raw.fetched_count)) ? Number(raw.fetched_count) : 0,
    kept_count: Number.isFinite(Number(raw.kept_count)) ? Number(raw.kept_count) : 0,
    new_count: Number.isFinite(Number(raw.new_count)) ? Number(raw.new_count) : 0,
    consecutive_failures: Number.isFinite(Number(raw.consecutive_failures))
      ? Number(raw.consecutive_failures)
      : 0,
    last_checked: typeof raw.last_checked === 'string' ? raw.last_checked.trim() : '',
    last_success: typeof raw.last_success === 'string' ? raw.last_success.trim() : '',
    error: typeof raw.error === 'string' ? raw.error.trim() : '',
  };
}

/* ==========================================================================
   3. Filtering, Sorting, Counting & Pagination (Pure, Exported)
   ========================================================================== */

export function resolveDefaultRelevance(items) {
  if (!Array.isArray(items) || items.length === 0) return 'all';
  return items.some((it) => it && it.relevance === 'core') ? 'core' : 'all';
}

export function computeTrackCounts(items, { relevance = 'all' } = {}) {
  const counts = { all: 0, committee: 0, standard: 0, policy: 0, tech: 0 };
  if (!Array.isArray(items)) return counts;

  for (const item of items) {
    if (!item) continue;
    if (relevance === 'core' && item.relevance !== 'core') continue;
    counts.all += 1;
    if (Object.prototype.hasOwnProperty.call(counts, item.track)) {
      counts[item.track] += 1;
    }
  }
  return counts;
}

export function computeRelevanceCounts(items, { track = 'all' } = {}) {
  let core = 0;
  let all = 0;
  if (!Array.isArray(items)) return { core, all };

  for (const item of items) {
    if (!item) continue;
    if (track && track !== 'all' && item.track !== track) continue;
    all += 1;
    if (item.relevance === 'core') core += 1;
  }
  return { core, all };
}

export function computeSourceHealthSummary(sources, meta = null) {
  let ok = 0;
  let degraded = 0;
  let error = 0;

  if (Array.isArray(sources) && sources.length > 0) {
    for (const s of sources) {
      if (!s) continue;
      if (s.status === 'ok') ok += 1;
      else if (s.status === 'degraded') degraded += 1;
      else error += 1;
    }
  } else if (meta && typeof meta === 'object') {
    ok = Number(meta.healthy_sources) || 0;
    degraded = Number(meta.degraded_sources) || 0;
    error = Number(meta.error_sources) || 0;
  }

  const total = ok + degraded + error;
  let overallStatus = 'loading';
  let pillLabel = '暂无信源';

  if (total > 0) {
    if (error > 0) {
      overallStatus = 'error';
      pillLabel = degraded > 0
        ? `${ok}/${total} 正常 · ${degraded} 降级 · ${error} 异常`
        : `${ok}/${total} 正常 · ${error} 异常`;
    } else if (degraded > 0) {
      overallStatus = 'degraded';
      pillLabel = `${ok}/${total} 正常 · ${degraded} 降级`;
    } else {
      overallStatus = 'ok';
      pillLabel = `${ok}/${total} 信源正常`;
    }
  }

  return { total, ok, degraded, error, overallStatus, pillLabel };
}

export function matchesQuery(item, query) {
  if (!query || !query.trim()) return true;
  const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return true;

  const haystack = [
    item.title,
    item.std_code,
    item.plan_code,
    item.org,
    ...(Array.isArray(item.drafting_orgs) ? item.drafting_orgs : []),
    item.summary,
    ...(Array.isArray(item.tags) ? item.tags : []),
    item.source_name,
    item.level,
    item.status,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();

  return tokens.every((tok) => haystack.includes(tok));
}

export function matchesStatusFilter(itemStatus, filterStatus) {
  if (!filterStatus) return true;
  const s = (itemStatus || '').trim();
  if (!s) return false;
  if (s === filterStatus) return true;
  if (filterStatus === '征求意见') return s.includes('征求意见');
  if (filterStatus === '正在审批') return s.includes('审批') || s.includes('报批');
  if (filterStatus === '拟立项') return s.includes('拟立项') || s.includes('立项');
  if (filterStatus === '即将实施') return s.includes('即将实施');
  if (filterStatus === '现行') return s === '现行' || s.includes('现行');
  if (filterStatus === '废止') return s.includes('废止') || s.includes('终止');
  return s.includes(filterStatus);
}

export function filterItems(items, filters = {}) {
  if (!Array.isArray(items)) return [];
  const {
    track = 'all',
    relevance = 'all',
    level = '',
    status = '',
    sourceId = '',
    onlyNew = false,
    query = '',
  } = filters;

  const normalizedFilterLevel = level ? normalizeLevel(level) : '';

  return items.filter((item) => {
    if (!item) return false;
    if (track && track !== 'all' && track !== 'sources' && item.track !== track) return false;
    if (relevance === 'core' && item.relevance !== 'core') return false;
    if (normalizedFilterLevel) {
      const itemCanon = item.level_canonical || normalizeLevel(item.level || '');
      if (itemCanon !== normalizedFilterLevel && item.level !== level) return false;
    }
    if (status && !matchesStatusFilter(item.status, status)) return false;
    if (sourceId && item.source_id !== sourceId) return false;
    if (onlyNew && !item.is_new) return false;
    if (query && !matchesQuery(item, query)) return false;
    return true;
  });
}

/**
 * Natural alphanumeric comparison for standard/plan codes.
 * Items with a code rank ahead of items without a code.
 */
export function compareStandardCodes(codeA, codeB) {
  const a = (codeA || '').trim();
  const b = (codeB || '').trim();
  if (!a && !b) return 0;
  if (!a) return 1;
  if (!b) return -1;

  const partsA = a.match(/(\d+|\D+)/g) || [a];
  const partsB = b.match(/(\d+|\D+)/g) || [b];
  const len = Math.max(partsA.length, partsB.length);

  for (let i = 0; i < len; i += 1) {
    const pa = partsA[i];
    const pb = partsB[i];
    if (pa === undefined) return -1;
    if (pb === undefined) return 1;

    const numA = /^\d+$/.test(pa);
    const numB = /^\d+$/.test(pb);
    if (numA && numB) {
      const diff = Number(pa) - Number(pb);
      if (diff !== 0) return diff;
    } else {
      const cmp = pa.toUpperCase().localeCompare(pb.toUpperCase(), 'en');
      if (cmp !== 0) return cmp;
    }
  }
  return 0;
}

export function sortItems(items, sortBy = 'published_at') {
  if (!Array.isArray(items)) return [];
  const copy = items.slice();

  const dateKey = (it) => it.effective_date || formatDateShort(it.published_at || '') || formatDateShort(it.first_seen || '');
  const relRank = (it) => (it.relevance === 'core' ? 0 : 1);

  copy.sort((a, b) => {
    if (sortBy === 'first_seen') {
      const fsCmp = (b.first_seen || '').localeCompare(a.first_seen || '');
      if (fsCmp !== 0) return fsCmp;
      const dCmp = dateKey(b).localeCompare(dateKey(a));
      if (dCmp !== 0) return dCmp;
      const rCmp = relRank(a) - relRank(b);
      if (rCmp !== 0) return rCmp;
      return (a.title || '').localeCompare(b.title || '', 'zh-CN');
    }

    if (sortBy === 'std_code') {
      const codeCmp = compareStandardCodes(
        a.std_code || a.plan_code,
        b.std_code || b.plan_code,
      );
      if (codeCmp !== 0) return codeCmp;
      const dCmp = dateKey(b).localeCompare(dateKey(a));
      if (dCmp !== 0) return dCmp;
      return (a.title || '').localeCompare(b.title || '', 'zh-CN');
    }

    // Default: 'published_at' (COALESCE(published_at, first_seen[:10]) DESC, core first)
    const dCmp = dateKey(b).localeCompare(dateKey(a));
    if (dCmp !== 0) return dCmp;
    const rCmp = relRank(a) - relRank(b);
    if (rCmp !== 0) return rCmp;
    const fsCmp = (b.first_seen || '').localeCompare(a.first_seen || '');
    if (fsCmp !== 0) return fsCmp;
    return (a.title || '').localeCompare(b.title || '', 'zh-CN');
  });

  return copy;
}

export function sortSources(sources) {
  if (!Array.isArray(sources)) return [];
  const severity = { error: 0, degraded: 1, ok: 2 };
  return sources.slice().sort((a, b) => {
    const sA = severity[a.status] ?? 3;
    const sB = severity[b.status] ?? 3;
    if (sA !== sB) return sA - sB;
    const failDiff = (b.consecutive_failures || 0) - (a.consecutive_failures || 0);
    if (failDiff !== 0) return failDiff;
    return (a.name || '').localeCompare(b.name || '', 'zh-CN');
  });
}

export function paginateItems(items, visibleCount = PAGE_SIZE) {
  const list = Array.isArray(items) ? items : [];
  const limit = Math.max(1, Number(visibleCount) || PAGE_SIZE);
  const visibleItems = list.slice(0, limit);
  const total = list.length;
  const shown = visibleItems.length;
  const remaining = Math.max(0, total - shown);
  return {
    visibleItems,
    total,
    shown,
    remaining,
    hasMore: remaining > 0,
  };
}

export function findItemForChange(items, change) {
  if (!change || typeof change !== 'object') return null;
  const list = Array.isArray(items) ? items : [];

  if (change.project_key) {
    const byKey = list.find((it) => it.project_key && it.project_key === change.project_key);
    if (byKey) return byKey;
  }
  if (change.id) {
    const byId = list.find((it) => it.id && String(it.id) === String(change.id));
    if (byId) return byId;
  }
  if (change.url) {
    const byUrl = list.find((it) => it.url && it.url === change.url);
    if (byUrl) return byUrl;
  }
  if (change.title) {
    const byTitle = list.find((it) => it.title === change.title);
    if (byTitle) return byTitle;
  }

  // Graceful synthetic item for changes not present in radar.json
  return normalizeItem({
    project_key: change.project_key || '',
    title: change.title || '(状态变更记录)',
    status: change.new_status || change.status || '',
    published_at: formatDateShort(change.changed_at || change.published_at || ''),
    first_seen: change.changed_at || change.first_seen || '',
    url: change.url || '',
    source_name: change.source_name || '',
    track: change.track || 'standard',
    relevance: change.relevance || 'core',
    events: change.old_status && change.new_status
      ? [
          {
            date: formatDateShort(change.changed_at || ''),
            type: `${change.old_status} → ${change.new_status}`,
            source_name: change.source_name || '系统监测',
            url: change.url || '',
          },
        ]
      : [],
  });
}

/* ==========================================================================
   4. Safe DOM Builders & Interactive Application Controller (Browser Only)
   ========================================================================== */

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function createSafeLink(url, label, className) {
  const safeHref = safeExternalUrl(url);
  if (!safeHref) return null;
  const a = el('a', className, label);
  a.href = safeHref;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
}

function createStatusPill(statusText) {
  const meta = normalizeStatusMeta(statusText);
  return el('span', `pill pill--status-${meta.tone}`, meta.label);
}

function createTrackChip(track) {
  const info = TRACK_META[track] || { short: track || '其他' };
  return el('span', `track-chip track-chip--${TRACK_META[track] ? track : 'standard'}`, info.short);
}

function createHealthPillBadge(status) {
  const labels = { ok: '健康', degraded: '降级', error: '异常' };
  const pill = el('span', `pill pill--health-${status}`);
  pill.appendChild(el('span', `dot dot--${status}`));
  pill.appendChild(document.createTextNode(labels[status] || status));
  return pill;
}

function initApp() {
  const dom = {
    lastUpdated: document.getElementById('last-updated'),
    healthPill: document.getElementById('health-pill'),
    healthPillText: document.getElementById('health-pill-text'),
    refreshBtn: document.getElementById('refresh-btn'),
    refreshBtnLabel: document.getElementById('refresh-btn-label'),
    refreshFeedback: document.getElementById('refresh-feedback'),

    kpiTotalValue: document.getElementById('kpi-total-value'),
    kpiTotalSub: document.getElementById('kpi-total-sub'),
    kpiNewCard: document.getElementById('kpi-new-card'),
    kpiNewValue: document.getElementById('kpi-new-value'),
    kpiNewSub: document.getElementById('kpi-new-sub'),
    kpiChangesCard: document.getElementById('kpi-changes-card'),
    kpiChangesValue: document.getElementById('kpi-changes-value'),
    kpiChangesSub: document.getElementById('kpi-changes-sub'),
    kpiHealthCard: document.getElementById('kpi-health-card'),
    kpiHealthValue: document.getElementById('kpi-health-value'),
    kpiHealthSub: document.getElementById('kpi-health-sub'),

    navTabs: Array.from(document.querySelectorAll('.nav-tab')),
    tabSourcesDot: document.getElementById('tab-sources-dot'),
    badges: {
      all: document.getElementById('badge-all'),
      committee: document.getElementById('badge-committee'),
      standard: document.getElementById('badge-standard'),
      policy: document.getElementById('badge-policy'),
      tech: document.getElementById('badge-tech'),
      sources: document.getElementById('badge-sources'),
    },

    errorBanner: document.getElementById('error-banner'),
    changesStrip: document.getElementById('changes-strip'),
    changesSummary: document.getElementById('changes-summary'),
    changesToggleBtn: document.getElementById('changes-toggle-btn'),
    changesBody: document.getElementById('changes-body'),

    radarView: document.getElementById('radar-view'),
    searchInput: document.getElementById('search-input'),
    searchClearBtn: document.getElementById('search-clear-btn'),
    segButtons: Array.from(document.querySelectorAll('.seg-btn')),
    countCore: document.getElementById('count-core'),
    countAll: document.getElementById('count-all'),
    viewButtons: Array.from(document.querySelectorAll('.view-btn')),

    filterLevel: document.getElementById('filter-level'),
    filterStatus: document.getElementById('filter-status'),
    filterSource: document.getElementById('filter-source'),
    filterSort: document.getElementById('filter-sort'),
    filterOnlyNew: document.getElementById('filter-only-new'),
    filteredCount: document.getElementById('filtered-count'),
    resetFiltersBtn: document.getElementById('reset-filters-btn'),

    loadingState: document.getElementById('loading-state'),
    emptyState: document.getElementById('empty-state'),
    tableContainer: document.getElementById('table-container'),
    radarTbody: document.getElementById('radar-tbody'),
    cardsContainer: document.getElementById('cards-container'),
    paginationBar: document.getElementById('pagination-bar'),
    paginationInfo: document.getElementById('pagination-info'),
    loadMoreBtn: document.getElementById('load-more-btn'),

    sourcesView: document.getElementById('sources-view'),
    sourceFilterPills: Array.from(document.querySelectorAll('.source-filter-pill')),
    srcCountAll: document.getElementById('src-count-all'),
    srcCountOk: document.getElementById('src-count-ok'),
    srcCountDegraded: document.getElementById('src-count-degraded'),
    srcCountError: document.getElementById('src-count-error'),
    sourcesMetaNote: document.getElementById('sources-meta-note'),
    sourcesEmptyState: document.getElementById('sources-empty-state'),
    sourcesTableContainer: document.getElementById('sources-table-container'),
    sourcesTbody: document.getElementById('sources-tbody'),
    sourcesCardsContainer: document.getElementById('sources-cards-container'),

    footerRunId: document.getElementById('footer-run-id'),

    drawerBackdrop: document.getElementById('drawer-backdrop'),
    detailDrawer: document.getElementById('detail-drawer'),
    drawerCloseBtn: document.getElementById('drawer-close-btn'),
    drawerBadges: document.getElementById('drawer-badges'),
    drawerTitle: document.getElementById('drawer-title'),
    drawerCodes: document.getElementById('drawer-codes'),
    drawerBody: document.getElementById('drawer-body'),
  };

  const state = {
    meta: null,
    items: [],
    sources: [],
    changes: { new_items: [], status_changes: [] },

    activeTab: 'all', // all | committee | standard | policy | tech | sources
    relevance: 'core', // core | all (auto-resolved after initial load)
    relevanceTouched: false,
    viewMode: 'table', // table | cards
    query: '',
    level: '',
    status: '',
    sourceId: '',
    onlyNew: false,
    sortBy: 'published_at',
    visibleCount: PAGE_SIZE,

    changesCollapsed: false,
    changesExpandedAll: false,
    sourceStatusFilter: 'all', // all | ok | degraded | error

    loading: true,
    refreshing: false,
    loadError: null,
    activeDrawerItem: null,
    lastFocusedElement: null,
  };

  /* ---- Data Fetching ---- */

  async function fetchJson(path, { noStore = false } = {}) {
    const res = await fetch(path, noStore ? { cache: 'no-store' } : {});
    if (!res.ok) {
      throw new Error(`${path} 返回 HTTP ${res.status}`);
    }
    return res.json();
  }

  async function loadAllData({ noStore = false } = {}) {
    state.loading = true;
    state.loadError = null;
    renderLoading();

    const results = await Promise.allSettled([
      fetchJson('./data/meta.json', { noStore }),
      fetchJson('./data/radar.json', { noStore }),
      fetchJson('./data/sources.json', { noStore }),
      fetchJson('./data/changes.json', { noStore }),
    ]);

    const [metaRes, radarRes, sourcesRes, changesRes] = results;

    state.meta = metaRes.status === 'fulfilled' && metaRes.value && typeof metaRes.value === 'object'
      ? metaRes.value
      : null;

    if (radarRes.status === 'fulfilled' && radarRes.value && Array.isArray(radarRes.value.items)) {
      state.items = radarRes.value.items.map(normalizeItem);
    } else {
      state.items = [];
    }

    if (sourcesRes.status === 'fulfilled' && sourcesRes.value && Array.isArray(sourcesRes.value.sources)) {
      state.sources = sourcesRes.value.sources.map(normalizeSource);
    } else {
      state.sources = [];
    }

    if (changesRes.status === 'fulfilled' && changesRes.value && typeof changesRes.value === 'object') {
      state.changes = {
        generated_at: changesRes.value.generated_at || '',
        new_items: Array.isArray(changesRes.value.new_items) ? changesRes.value.new_items : [],
        status_changes: Array.isArray(changesRes.value.status_changes) ? changesRes.value.status_changes : [],
      };
    } else {
      state.changes = {
        generated_at: state.meta?.generated_at || '',
        new_items: state.items.filter((it) => it.is_new),
        status_changes: [],
      };
    }

    const allFailed = results.every((r) => r.status === 'rejected');
    const radarFailed = radarRes.status === 'rejected';

    if (allFailed || radarFailed) {
      const reasons = results
        .filter((r) => r.status === 'rejected')
        .map((r) => r.reason?.message || '读取失败');
      state.loadError = reasons.join('；');
    }

    if (!state.relevanceTouched) {
      state.relevance = resolveDefaultRelevance(state.items);
    }

    state.loading = false;
    populateDynamicSelects();
    renderAll();
  }

  async function probeLocalApi() {
    try {
      const res = await fetch('./api/health', { cache: 'no-store' });
      if (!res.ok) return;
      const contentType = res.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) return;
      const data = await res.json();
      if (data && typeof data === 'object' && data.ok === true) {
        dom.refreshBtn.hidden = false;
      }
    } catch {
      // Static host (GitHub Pages / Cloudflare Pages): keep refresh button hidden
    }
  }

  async function triggerLocalRefresh() {
    if (state.refreshing) return;
    state.refreshing = true;
    dom.refreshBtn.disabled = true;
    dom.refreshBtn.classList.add('is-loading');
    dom.refreshBtnLabel.textContent = '抓取更新中…';
    setRefreshFeedback('正在向本地服务端请求重新抓取最新动态…', '');

    try {
      const res = await fetch('./api/refresh', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: '{}',
      });
      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          const payload = await res.json();
          if (payload && typeof payload.error === 'string' && payload.error.trim()) {
            detail = payload.error.trim();
          }
        } catch {
          // ignore non-JSON error body
        }
        throw new Error(detail);
      }
      let result = null;
      try {
        result = await res.json();
      } catch {
        // ignore
      }
      await loadAllData({ noStore: true });
      const summaryMsg = result && result.ok
        ? `刷新完成（Run #${result.run_id ?? '-'} · 新增 ${result.new_items_count ?? 0} · 变更 ${result.status_changes_count ?? 0}）`
        : '已完成刷新并载入最新监测数据';
      setRefreshFeedback(summaryMsg, 'is-success');
    } catch (err) {
      setRefreshFeedback(`刷新失败：${err?.message || '请检查本地终端日志'}`, 'is-error');
    } finally {
      state.refreshing = false;
      dom.refreshBtn.disabled = false;
      dom.refreshBtn.classList.remove('is-loading');
      dom.refreshBtnLabel.textContent = '立即刷新';
    }
  }

  function setRefreshFeedback(message, modifierClass) {
    if (!message) {
      dom.refreshFeedback.hidden = true;
      dom.refreshFeedback.textContent = '';
      dom.refreshFeedback.className = 'refresh-feedback';
      return;
    }
    dom.refreshFeedback.hidden = false;
    dom.refreshFeedback.textContent = message;
    dom.refreshFeedback.className = `refresh-feedback ${modifierClass || ''}`.trim();
  }

  /* ---- Dynamic Filter Dropdown Options ---- */

  function populateDynamicSelects() {
    // Levels: canonical order first, then any extra levels found in items
    const levelSet = new Set(CANONICAL_LEVELS);
    for (const item of state.items) {
      const lvl = item.level_canonical || item.level;
      if (lvl) levelSet.add(lvl);
    }
    rebuildSelect(dom.filterLevel, '全部层级', Array.from(levelSet), state.level);

    // Statuses: canonical lifecycle order first, then any extra statuses
    const statusSet = new Set(CANONICAL_STATUSES);
    for (const item of state.items) {
      if (item.status) statusSet.add(item.status);
    }
    rebuildSelect(dom.filterStatus, '全部阶段', Array.from(statusSet), state.status);

    populateSourceSelect();
  }

  function populateSourceSelect() {
    const activeTrack = state.activeTab;
    const sourceMap = new Map();

    for (const src of state.sources) {
      if (!src.id) continue;
      if (activeTrack !== 'all' && activeTrack !== 'sources' && src.track !== activeTrack) continue;
      sourceMap.set(src.id, { name: src.name || src.id, track: src.track || 'standard' });
    }
    for (const item of state.items) {
      if (!item.source_id || sourceMap.has(item.source_id)) continue;
      if (activeTrack !== 'all' && activeTrack !== 'sources' && item.track !== activeTrack) continue;
      sourceMap.set(item.source_id, { name: item.source_name || item.source_id, track: item.track || 'standard' });
    }

    dom.filterSource.textContent = '';
    const defaultOpt = el('option', '', '全部信源');
    defaultOpt.value = '';
    dom.filterSource.appendChild(defaultOpt);

    if (activeTrack === 'all' || activeTrack === 'sources') {
      const trackOrder = ['committee', 'standard', 'policy', 'tech'];
      for (const trk of trackOrder) {
        const entries = Array.from(sourceMap.entries())
          .filter(([, info]) => info.track === trk)
          .sort((a, b) => a[1].name.localeCompare(b[1].name, 'zh-CN'));
        if (entries.length === 0) continue;
        const group = document.createElement('optgroup');
        group.label = TRACK_META[trk].label;
        for (const [id, info] of entries) {
          const opt = el('option', '', info.name);
          opt.value = id;
          group.appendChild(opt);
        }
        dom.filterSource.appendChild(group);
      }
    } else {
      const entries = Array.from(sourceMap.entries()).sort((a, b) =>
        a[1].name.localeCompare(b[1].name, 'zh-CN'),
      );
      for (const [id, info] of entries) {
        const opt = el('option', '', info.name);
        opt.value = id;
        dom.filterSource.appendChild(opt);
      }
    }

    if (sourceMap.has(state.sourceId)) {
      dom.filterSource.value = state.sourceId;
    } else {
      state.sourceId = '';
      dom.filterSource.value = '';
    }
  }

  function rebuildSelect(selectEl, placeholder, options, currentVal) {
    selectEl.textContent = '';
    const first = el('option', '', placeholder);
    first.value = '';
    selectEl.appendChild(first);
    for (const value of options) {
      const opt = el('option', '', value);
      opt.value = value;
      selectEl.appendChild(opt);
    }
    selectEl.value = options.includes(currentVal) ? currentVal : '';
  }

  /* ---- Rendering ---- */

  function renderLoading() {
    dom.loadingState.hidden = !state.loading;
    if (state.loading) {
      dom.tableContainer.hidden = true;
      dom.cardsContainer.hidden = true;
      dom.emptyState.hidden = true;
      dom.paginationBar.hidden = true;
    }
  }

  function renderAll() {
    renderErrorBanner();
    renderMastheadAndKpis();
    renderNavTabs();
    renderChangesStrip();

    if (state.activeTab === 'sources') {
      dom.radarView.hidden = true;
      dom.sourcesView.hidden = false;
      renderSourcesView();
    } else {
      dom.sourcesView.hidden = true;
      dom.radarView.hidden = false;
      renderRadarView();
    }
  }

  function renderErrorBanner() {
    if (!state.loadError) {
      dom.errorBanner.hidden = true;
      dom.errorBanner.textContent = '';
      return;
    }

    dom.errorBanner.hidden = false;
    dom.errorBanner.textContent = '';

    const isFileProtocol = window.location.protocol === 'file:';
    const title = el(
      'p',
      'state-banner-title',
      isFileProtocol ? '无法通过 file:// 协议直接读取监测数据' : '监测数据文件加载失败或尚未生成',
    );
    const desc = el('p', 'state-banner-desc');
    if (isFileProtocol) {
      desc.append('浏览器安全策略限制了本地文件直接 fetch。请在项目根目录运行 ');
      desc.appendChild(el('code', 'code-inline', 'python3 tracker.py serve'));
      desc.append(' 后访问本地地址。');
    } else {
      desc.append(`详情：${state.loadError}。如为首次初始化，请先运行 `);
      desc.appendChild(el('code', 'code-inline', 'python3 tracker.py update'));
      desc.append(' 生成 site/data/*.json 快照。');
    }

    const actions = el('div', 'state-banner-actions');
    const retryBtn = el('button', 'btn btn-secondary', '重试加载');
    retryBtn.type = 'button';
    retryBtn.addEventListener('click', () => loadAllData({ noStore: true }));
    actions.appendChild(retryBtn);

    dom.errorBanner.append(title, desc, actions);
  }

  function renderMastheadAndKpis() {
    const generatedAt = state.meta?.generated_at || state.changes?.generated_at || '';
    dom.lastUpdated.textContent = generatedAt
      ? `更新于 ${formatDateTimeCST(generatedAt)}`
      : '等待首次数据快照';

    const health = computeSourceHealthSummary(state.sources, state.meta);
    dom.healthPill.className = `health-pill health-pill--${health.overallStatus}`;
    dom.healthPillText.textContent = health.pillLabel;

    dom.tabSourcesDot.className = `nav-tab-dot nav-tab-dot--${health.overallStatus}`;
    dom.badges.sources.textContent = `${health.ok}/${health.total}`;

    // KPI 1: Total tracked projects & merged evidence items
    const totalProjects = state.items.length || state.meta?.total_projects || 0;
    const totalItems = state.meta?.total_items ?? totalProjects;
    const coreCount = state.items.filter((it) => it.relevance === 'core').length;
    dom.kpiTotalValue.textContent = String(totalProjects);
    dom.kpiTotalSub.textContent = totalItems > totalProjects
      ? `归并自 ${totalItems} 条信源记录 · 核心相关 ${coreCount} 项`
      : `核心相关 ${coreCount} 项 · 关联动态 ${Math.max(0, totalProjects - coreCount)} 项`;

    // KPI 2: Newly discovered
    const newCount = state.meta?.new_items_count ??
      (state.changes.new_items.length || state.items.filter((it) => it.is_new).length);
    dom.kpiNewValue.textContent = String(newCount);
    dom.kpiNewSub.textContent = newCount > 0 ? '点击筛选最新发现条目' : '本轮抓取暂无新增';

    // KPI 3: Status changes
    const statusChangesCount = state.meta?.status_changes_count ?? state.changes.status_changes.length;
    dom.kpiChangesValue.textContent = String(statusChangesCount);
    dom.kpiChangesSub.textContent = statusChangesCount > 0
      ? '标准/项目生命周期状态推进'
      : '本轮追踪状态保持稳定';

    // KPI 4: Source health
    dom.kpiHealthValue.textContent = health.total > 0 ? `${health.ok}/${health.total}` : '—';
    if (health.total === 0) {
      dom.kpiHealthSub.textContent = '暂无信源运行记录';
    } else if (health.error === 0 && health.degraded === 0) {
      dom.kpiHealthSub.textContent = '所有监测信源运行正常';
    } else {
      const parts = [];
      if (health.degraded > 0) parts.push(`${health.degraded} 降级`);
      if (health.error > 0) parts.push(`${health.error} 异常`);
      dom.kpiHealthSub.textContent = `${parts.join(' · ')} · 点击排查`;
    }

    // Footer run id
    dom.footerRunId.textContent = state.meta?.run_id ? `RUN ${state.meta.run_id}` : '';
  }

  function renderNavTabs() {
    // Live counts per track scoped to current relevance mode so badges match what user sees
    const counts = computeTrackCounts(state.items, { relevance: state.relevance });
    dom.badges.all.textContent = String(counts.all);
    dom.badges.committee.textContent = String(counts.committee);
    dom.badges.standard.textContent = String(counts.standard);
    dom.badges.policy.textContent = String(counts.policy);
    dom.badges.tech.textContent = String(counts.tech);

    for (const tabBtn of dom.navTabs) {
      const active = tabBtn.dataset.tab === state.activeTab;
      tabBtn.classList.toggle('is-active', active);
      tabBtn.setAttribute('aria-selected', String(active));
    }
  }

  function renderChangesStrip() {
    const statusChanges = state.changes?.status_changes || [];
    const newItems = state.changes?.new_items || [];
    const totalChanges = statusChanges.length + newItems.length;

    if (totalChanges === 0 || state.activeTab === 'sources') {
      dom.changesStrip.hidden = true;
      return;
    }

    dom.changesStrip.hidden = false;
    dom.changesStrip.classList.toggle('is-collapsed', state.changesCollapsed);
    dom.changesToggleBtn.textContent = state.changesCollapsed ? '展开' : '收起';
    dom.changesToggleBtn.setAttribute('aria-expanded', String(!state.changesCollapsed));

    const isBaselineSnapshot =
      statusChanges.length === 0 &&
      newItems.length > 30 &&
      state.items.length > 0 &&
      newItems.length >= state.items.length;

    const summaryParts = [];
    if (statusChanges.length > 0) summaryParts.push(`${statusChanges.length} 项状态变更`);
    if (newItems.length > 0) {
      summaryParts.push(
        isBaselineSnapshot
          ? `${newItems.length} 条新发现（首次基线建库快照）`
          : `${newItems.length} 条新发现`,
      );
    }
    dom.changesSummary.textContent = summaryParts.join(' · ');

    dom.changesBody.hidden = state.changesCollapsed;
    if (state.changesCollapsed) return;

    dom.changesBody.textContent = '';

    // Prioritize status changes first, then diversify compact preview across tracks
    // (standard -> committee -> policy -> tech) with core items prioritized
    const sortedNew = newItems.slice().sort((a, b) => {
      const rA = a?.relevance === 'core' ? 0 : 1;
      const rB = b?.relevance === 'core' ? 0 : 1;
      if (rA !== rB) return rA - rB;
      return String(b?.published_at || '').localeCompare(String(a?.published_at || ''));
    });

    const buckets = { standard: [], committee: [], policy: [], tech: [], other: [] };
    for (const ni of sortedNew) {
      const key = ni?.track && buckets[ni.track] ? ni.track : 'other';
      buckets[key].push(ni);
    }
    const prioritizedNew = [];
    const roundOrder = ['standard', 'committee', 'policy', 'tech', 'other'];
    let added = true;
    while (added) {
      added = false;
      for (const k of roundOrder) {
        if (buckets[k].length > 0) {
          prioritizedNew.push(buckets[k].shift());
          added = true;
        }
      }
    }

    const combined = [
      ...statusChanges.map((sc) => ({ kind: 'status', data: sc })),
      ...prioritizedNew.map((ni) => ({ kind: 'new', data: ni })),
    ];

    const maxCompact = isBaselineSnapshot ? 4 : 6;
    const allowInlineExpand = combined.length <= 20;
    const displayEntries = allowInlineExpand && state.changesExpandedAll
      ? combined
      : combined.slice(0, maxCompact);

    for (const entry of displayEntries) {
      const btn = el('button', 'change-row');
      btn.type = 'button';

      const main = el('div', 'change-row-main');
      if (entry.kind === 'status') {
        const sc = entry.data;
        const trans = el('span', 'change-transition');
        trans.appendChild(createStatusPill(sc.old_status || '未知'));
        trans.appendChild(el('span', 'change-arrow', '→'));
        trans.appendChild(createStatusPill(sc.new_status || '更新'));
        main.appendChild(trans);
        main.appendChild(el('span', 'change-title', sc.title || sc.project_key || '标准状态变更'));
      } else {
        const ni = entry.data;
        main.appendChild(el('span', 'new-badge', 'NEW'));
        if (ni.track && TRACK_META[ni.track]) {
          main.appendChild(createTrackChip(ni.track));
        }
        main.appendChild(el('span', 'change-title', ni.title || '新增动态'));
      }

      const dateStr = formatDateShort(
        entry.data.changed_at || entry.data.published_at || entry.data.first_seen || '',
      );
      const dateEl = el('span', 'change-date', dateStr || '最新');

      btn.append(main, dateEl);
      btn.addEventListener('click', () => {
        const target = findItemForChange(state.items, entry.data);
        if (target) openDrawer(target, btn);
      });

      dom.changesBody.appendChild(btn);
    }

    if (combined.length > maxCompact) {
      const moreWrap = el('div', 'changes-more-wrap');
      if (allowInlineExpand) {
        const moreBtn = el(
          'button',
          'btn-link',
          state.changesExpandedAll
            ? '收起部分动态'
            : `展开全部 ${combined.length} 条最新变更`,
        );
        moreBtn.type = 'button';
        moreBtn.addEventListener('click', () => {
          state.changesExpandedAll = !state.changesExpandedAll;
          renderChangesStrip();
        });
        moreWrap.appendChild(moreBtn);
      } else {
        const filterNewBtn = el(
          'button',
          'btn-link',
          `在主列表中浏览全部 ${newItems.length} 条新增动态 →`,
        );
        filterNewBtn.type = 'button';
        filterNewBtn.addEventListener('click', () => {
          state.onlyNew = true;
          state.visibleCount = PAGE_SIZE;
          state.changesCollapsed = true;
          renderAll();
          dom.radarView.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
        moreWrap.appendChild(filterNewBtn);
      }
      dom.changesBody.appendChild(moreWrap);
    }
  }

  function renderRadarView() {
    dom.loadingState.hidden = !state.loading;
    if (state.loading) return;

    // Update relevance segmented control counts & active state
    const relCounts = computeRelevanceCounts(state.items, { track: state.activeTab });
    dom.countCore.textContent = String(relCounts.core);
    dom.countAll.textContent = String(relCounts.all);
    for (const segBtn of dom.segButtons) {
      const isActive = segBtn.dataset.relevance === state.relevance;
      segBtn.classList.toggle('is-active', isActive);
      segBtn.setAttribute('aria-pressed', String(isActive));
    }

    // View mode toggle buttons
    for (const vBtn of dom.viewButtons) {
      const isActive = vBtn.dataset.view === state.viewMode;
      vBtn.classList.toggle('is-active', isActive);
      vBtn.setAttribute('aria-pressed', String(isActive));
    }

    // Search clear button & only-new chip
    dom.searchClearBtn.hidden = !state.query;
    dom.filterOnlyNew.classList.toggle('is-active', state.onlyNew);
    dom.filterOnlyNew.setAttribute('aria-pressed', String(state.onlyNew));

    // Apply filters & sorting
    const filtered = filterItems(state.items, {
      track: state.activeTab,
      relevance: state.relevance,
      level: state.level,
      status: state.status,
      sourceId: state.sourceId,
      onlyNew: state.onlyNew,
      query: state.query,
    });
    const sorted = sortItems(filtered, state.sortBy);
    const page = paginateItems(sorted, state.visibleCount);

    // Filter metadata & reset button
    const scopeTotal = state.relevance === 'core' ? relCounts.core : relCounts.all;
    dom.filteredCount.textContent = `显示 ${page.total} / ${scopeTotal} 条`;

    const hasActiveFilters = Boolean(
      state.query || state.level || state.status || state.sourceId || state.onlyNew,
    );
    dom.resetFiltersBtn.hidden = !hasActiveFilters;

    // Empty state check
    if (page.total === 0) {
      dom.tableContainer.hidden = true;
      dom.cardsContainer.hidden = true;
      dom.paginationBar.hidden = true;
      renderEmptyState(relCounts);
      return;
    }

    dom.emptyState.hidden = true;
    renderTableRows(page.visibleItems);
    renderCards(page.visibleItems);

    if (state.viewMode === 'table') {
      dom.tableContainer.hidden = false;
      dom.cardsContainer.hidden = false;
      dom.cardsContainer.classList.remove('is-desktop-visible');
    } else {
      dom.tableContainer.hidden = true;
      dom.cardsContainer.hidden = false;
      dom.cardsContainer.classList.add('is-desktop-visible');
    }

    // Pagination bar
    if (page.hasMore || page.total > PAGE_SIZE) {
      dom.paginationBar.hidden = false;
      dom.paginationInfo.textContent = `已加载 ${page.shown} / ${page.total} 条`;
      dom.loadMoreBtn.hidden = !page.hasMore;
      dom.loadMoreBtn.textContent = `加载更多（剩余 ${page.remaining} 条）`;
    } else {
      dom.paginationBar.hidden = true;
    }
  }

  function renderEmptyState(relCounts) {
    dom.emptyState.hidden = false;
    dom.emptyState.textContent = '';

    const hasDataset = state.items.length > 0;
    const titleText = !hasDataset
      ? '暂无监测动态数据'
      : state.relevance === 'core' && relCounts.all > 0 && !state.query && !state.level && !state.status && !state.sourceId && !state.onlyNew
        ? '当前赛道暂无核心相关动态'
        : '未找到符合当前筛选条件的条目';

    const descText = !hasDataset
      ? '尚未加载到有效记录，请运行抓取任务或检查信源监控状态。'
      : state.relevance === 'core' && relCounts.all > relCounts.core
        ? `当前视角下共有 ${relCounts.all} 条全部相关动态，可切换至「全部相关」或放宽筛选条件查看。`
        : '尝试清空搜索关键词、调整阶段/层级筛选，或重置全部条件。';

    dom.emptyState.appendChild(el('p', 'empty-state-title', titleText));
    dom.emptyState.appendChild(el('p', 'empty-state-desc', descText));

    const actions = el('div', 'empty-state-actions');
    if (state.query || state.level || state.status || state.sourceId || state.onlyNew) {
      const resetBtn = el('button', 'btn btn-secondary', '重置筛选条件');
      resetBtn.type = 'button';
      resetBtn.addEventListener('click', resetFilters);
      actions.appendChild(resetBtn);
    }
    if (state.relevance === 'core' && relCounts.all > 0) {
      const switchBtn = el('button', 'btn btn-primary', `切换至全部相关 (${relCounts.all})`);
      switchBtn.type = 'button';
      switchBtn.addEventListener('click', () => {
        state.relevance = 'all';
        state.relevanceTouched = true;
        state.visibleCount = PAGE_SIZE;
        renderNavTabs();
        renderRadarView();
      });
      actions.appendChild(switchBtn);
    }
    if (actions.childNodes.length > 0) {
      dom.emptyState.appendChild(actions);
    }
  }

  function renderTableRows(items) {
    dom.radarTbody.textContent = '';
    const frag = document.createDocumentFragment();

    for (const item of items) {
      const tr = el('tr', 'is-clickable');
      tr.addEventListener('click', () => {
        if (window.getSelection?.().toString()) return;
        openDrawer(item, titleBtn);
      });

      // 1. Date
      const tdDate = el('td', 'cell-date');
      tdDate.textContent = item.effective_date || '—';
      if (!item.published_at && item.first_seen) {
        tdDate.appendChild(el('span', 'cell-date-sub', '首次发现'));
      }

      // 2. Category / Level
      const tdCat = el('td');
      const catStack = el('div', 'cell-category-stack');
      catStack.appendChild(createTrackChip(item.track));
      if (item.level) {
        catStack.appendChild(el('span', 'level-chip', item.level_canonical || item.level));
      }
      if (state.relevance === 'all' && item.relevance === 'core') {
        catStack.appendChild(el('span', 'relevance-chip relevance-chip--core', '核心'));
      }
      tdCat.appendChild(catStack);

      // 3. Codes + Title + Org/Summary subtitle
      const tdTitle = el('td');
      const titleBlock = el('div', 'cell-title-block');

      if (item.std_code || item.plan_code || item.is_new) {
        const codeRow = el('div', 'cell-code-row');
        if (item.is_new) {
          codeRow.appendChild(el('span', 'new-badge', 'NEW'));
        }
        if (item.std_code) {
          codeRow.appendChild(el('span', 'code-pill', item.std_code));
        }
        if (item.plan_code && item.plan_code !== item.std_code) {
          codeRow.appendChild(el('span', 'code-pill code-pill--plan', item.plan_code));
        }
        titleBlock.appendChild(codeRow);
      }

      const titleBtn = el('button', 'item-title-btn', item.title);
      titleBtn.type = 'button';
      titleBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openDrawer(item, titleBtn);
      });
      titleBlock.appendChild(titleBtn);

      const subtitleText = item.org || item.summary;
      if (subtitleText) {
        titleBlock.appendChild(el('div', 'cell-subtitle', subtitleText));
      }
      tdTitle.appendChild(titleBlock);

      // 4. Status
      const tdStatus = el('td');
      tdStatus.appendChild(createStatusPill(item.status));

      // 5. Source
      const tdSource = el('td', 'cell-source', item.source_name || item.source_id || '—');
      if (item.source_name) tdSource.title = item.source_name;

      // 6. Actions
      const tdActions = el('td');
      const actionsWrap = el('div', 'cell-actions');

      const detailBtn = el('button', 'action-link action-link--muted', '详情');
      detailBtn.type = 'button';
      detailBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openDrawer(item, detailBtn);
      });
      actionsWrap.appendChild(detailBtn);

      const extLink = createSafeLink(item.url, '原文 ↗', 'action-link');
      if (extLink) {
        extLink.addEventListener('click', (e) => e.stopPropagation());
        actionsWrap.appendChild(extLink);
      }
      tdActions.appendChild(actionsWrap);

      tr.append(tdDate, tdCat, tdTitle, tdStatus, tdSource, tdActions);
      frag.appendChild(tr);
    }

    dom.radarTbody.appendChild(frag);
  }

  function renderCards(items) {
    dom.cardsContainer.textContent = '';
    const frag = document.createDocumentFragment();

    for (const item of items) {
      const card = el('article', 'item-card');
      card.tabIndex = 0;
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', `查看详情：${item.title}`);

      card.addEventListener('click', () => {
        if (window.getSelection?.().toString()) return;
        openDrawer(item, card);
      });
      card.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openDrawer(item, card);
        }
      });

      const top = el('div', 'item-card-top');
      const badges = el('div', 'item-card-badges');
      if (item.is_new) badges.appendChild(el('span', 'new-badge', 'NEW'));
      badges.appendChild(createTrackChip(item.track));
      if (item.level) badges.appendChild(el('span', 'level-chip', item.level_canonical || item.level));
      badges.appendChild(createStatusPill(item.status));
      top.append(badges, el('span', 'item-card-date', item.effective_date || '—'));
      card.appendChild(top);

      if (item.std_code || item.plan_code) {
        const codeRow = el('div', 'cell-code-row');
        if (item.std_code) codeRow.appendChild(el('span', 'code-pill', item.std_code));
        if (item.plan_code && item.plan_code !== item.std_code) {
          codeRow.appendChild(el('span', 'code-pill code-pill--plan', item.plan_code));
        }
        card.appendChild(codeRow);
      }

      card.appendChild(el('h3', 'item-card-title', item.title));

      const subText = item.org || item.summary;
      if (subText) {
        card.appendChild(el('p', 'item-card-sub', subText));
      }

      const footer = el('div', 'item-card-footer');
      footer.appendChild(el('span', 'item-card-source', item.source_name || item.source_id || '官方信源'));

      const cardActions = el('div', 'item-card-actions');
      const detailLink = el('span', 'action-link action-link--muted', '详情');
      cardActions.appendChild(detailLink);

      const extLink = createSafeLink(item.url, '原文 ↗', 'action-link');
      if (extLink) {
        extLink.addEventListener('click', (e) => e.stopPropagation());
        cardActions.appendChild(extLink);
      }
      footer.appendChild(cardActions);
      card.appendChild(footer);

      frag.appendChild(card);
    }

    dom.cardsContainer.appendChild(frag);
  }

  /* ---- Source Health View ---- */

  function renderSourcesView() {
    const sorted = sortSources(state.sources);
    const summary = computeSourceHealthSummary(sorted, state.meta);

    dom.srcCountAll.textContent = String(summary.total);
    dom.srcCountOk.textContent = String(summary.ok);
    dom.srcCountDegraded.textContent = String(summary.degraded);
    dom.srcCountError.textContent = String(summary.error);

    for (const pill of dom.sourceFilterPills) {
      const active = pill.dataset.sourceStatus === state.sourceStatusFilter;
      pill.classList.toggle('is-active', active);
      pill.setAttribute('aria-pressed', String(active));
    }

    const visibleSources = state.sourceStatusFilter === 'all'
      ? sorted
      : sorted.filter((s) => s.status === state.sourceStatusFilter);

    dom.sourcesMetaNote.textContent = sorted.length > 0
      ? `按风险优先排序 · 共监测 ${sorted.length} 个官方与权威信源`
      : '暂无信源运行记录';

    if (visibleSources.length === 0) {
      dom.sourcesTableContainer.hidden = true;
      dom.sourcesCardsContainer.hidden = true;
      dom.sourcesEmptyState.hidden = false;
      dom.sourcesEmptyState.textContent = '';
      dom.sourcesEmptyState.appendChild(
        el(
          'p',
          'empty-state-title',
          sorted.length === 0 ? '暂无信源监控数据' : '当前状态分类下无信源',
        ),
      );
      dom.sourcesEmptyState.appendChild(
        el(
          'p',
          'empty-state-desc',
          sorted.length === 0
            ? '请先运行 python3 tracker.py update 以生成 site/data/sources.json。'
            : '当前无匹配该健康状态的信源。',
        ),
      );
      return;
    }

    dom.sourcesEmptyState.hidden = true;
    dom.sourcesTableContainer.hidden = false;
    dom.sourcesCardsContainer.hidden = false;

    // Desktop table
    dom.sourcesTbody.textContent = '';
    const tFrag = document.createDocumentFragment();
    for (const src of visibleSources) {
      const tr = el('tr');

      const tdStatus = el('td', 'nowrap-cell');
      tdStatus.appendChild(createHealthPillBadge(src.status));

      const tdName = el('td');
      tdName.appendChild(el('div', 'source-name-main', src.name));
      if (src.adapter) {
        tdName.appendChild(el('span', 'source-adapter-tag', src.adapter));
      }

      const tdTrack = el('td', 'nowrap-cell');
      tdTrack.appendChild(createTrackChip(src.track));

      const tdHttp = el('td', 'mono-text nowrap-cell', src.http_status != null ? String(src.http_status) : '—');
      const tdLatency = el('td', 'mono-text nowrap-cell', formatLatency(src.latency_ms));

      const tdCounts = el('td', 'mono-text nowrap-cell');
      tdCounts.textContent = `${src.kept_count} / ${src.fetched_count}`;
      if (src.new_count > 0) {
        tdCounts.appendChild(el('span', 'source-new-delta', `+${src.new_count}`));
      }

      const tdFail = el('td', 'nowrap-cell');
      tdFail.appendChild(
        el(
          'span',
          src.consecutive_failures > 0 ? 'failure-count failure-count--alert' : 'failure-count',
          String(src.consecutive_failures),
        ),
      );

      const tdSuccess = el('td', 'mono-text nowrap-cell', formatDateTimeCST(src.last_success));

      const tdDiag = el('td');
      const diagBox = el('div', 'source-diag-cell');
      if (src.error) {
        diagBox.appendChild(el('div', 'source-error-text', src.error));
      } else if (src.status === 'degraded') {
        diagBox.appendChild(el('div', 'source-error-text', '返回条目为 0 或数据降级，请复核'));
      } else {
        diagBox.appendChild(el('div', 'source-ok-text', '采集与解析正常'));
      }
      const homeLink = createSafeLink(src.homepage || src.url, '访问信源主页 ↗', 'action-link');
      if (homeLink) {
        diagBox.appendChild(homeLink);
      }
      tdDiag.appendChild(diagBox);

      tr.append(tdStatus, tdName, tdTrack, tdHttp, tdLatency, tdCounts, tdFail, tdSuccess, tdDiag);
      tFrag.appendChild(tr);
    }
    dom.sourcesTbody.appendChild(tFrag);

    // Mobile cards
    dom.sourcesCardsContainer.textContent = '';
    const cFrag = document.createDocumentFragment();
    for (const src of visibleSources) {
      const card = el('article', 'source-card');

      const header = el('div', 'source-card-header');
      const titleBox = el('div');
      titleBox.appendChild(el('div', 'source-name-main', src.name));
      const metaRow = el('div', 'cell-category-stack');
      metaRow.style.marginTop = '5px';
      metaRow.appendChild(createTrackChip(src.track));
      if (src.adapter) metaRow.appendChild(el('span', 'source-adapter-tag', src.adapter));
      titleBox.appendChild(metaRow);
      header.append(titleBox, createHealthPillBadge(src.status));
      card.appendChild(header);

      const grid = el('div', 'source-card-grid');
      const metrics = [
        ['HTTP 状态', src.http_status != null ? String(src.http_status) : '—'],
        ['请求耗时', formatLatency(src.latency_ms)],
        ['收录 / 抓取', `${src.kept_count} / ${src.fetched_count}${src.new_count > 0 ? ` (+${src.new_count})` : ''}`],
        ['连续失败', String(src.consecutive_failures)],
        ['最近成功', formatDateTimeCST(src.last_success)],
      ];
      for (const [label, val] of metrics) {
        const cell = el('div');
        cell.appendChild(el('div', 'source-metric-label', label));
        cell.appendChild(el('div', 'source-metric-val', val));
        grid.appendChild(cell);
      }
      card.appendChild(grid);

      if (src.error) {
        card.appendChild(el('div', 'source-error-text', src.error));
      }
      const homeLink = createSafeLink(src.homepage || src.url, '访问官方信源主页 ↗', 'action-link');
      if (homeLink) card.appendChild(homeLink);

      cFrag.appendChild(card);
    }
    dom.sourcesCardsContainer.appendChild(cFrag);
  }

  /* ---- Project Detail Slide-Over Drawer ---- */

  function openDrawer(item, triggerEl = null) {
    state.activeDrawerItem = item;
    state.lastFocusedElement = triggerEl || document.activeElement;

    // Header badges
    dom.drawerBadges.textContent = '';
    if (item.is_new) dom.drawerBadges.appendChild(el('span', 'new-badge', 'NEW'));
    dom.drawerBadges.appendChild(createTrackChip(item.track));
    if (item.level) dom.drawerBadges.appendChild(el('span', 'level-chip', item.level));
    dom.drawerBadges.appendChild(
      el(
        'span',
        `relevance-chip relevance-chip--${item.relevance}`,
        item.relevance === 'core' ? '核心相关' : '关联动态',
      ),
    );
    dom.drawerBadges.appendChild(createStatusPill(item.status));

    // Title
    dom.drawerTitle.textContent = item.title;

    // Codes (with click-to-copy)
    dom.drawerCodes.textContent = '';
    const codes = [];
    if (item.std_code) codes.push({ label: '标准号', value: item.std_code });
    if (item.plan_code && item.plan_code !== item.std_code) {
      codes.push({ label: '计划号', value: item.plan_code });
    }
    dom.drawerCodes.hidden = codes.length === 0;
    for (const c of codes) {
      const btn = el('button', 'copy-code-btn');
      btn.type = 'button';
      btn.title = `点击复制${c.label}`;
      btn.appendChild(el('span', '', `${c.label} ${c.value}`));
      const hint = el('span', 'copy-hint', '复制');
      btn.appendChild(hint);
      btn.addEventListener('click', async () => {
        try {
          if (navigator.clipboard?.writeText) {
            await navigator.clipboard.writeText(c.value);
            hint.textContent = '已复制';
            setTimeout(() => { hint.textContent = '复制'; }, 1500);
          }
        } catch {
          hint.textContent = '复制失败';
        }
      });
      dom.drawerCodes.appendChild(btn);
    }

    // Drawer Body
    dom.drawerBody.textContent = '';

    // 1. Metadata grid
    const metaSec = el('section');
    metaSec.appendChild(el('h3', 'drawer-section-title', '基本信息'));
    const grid = el('div', 'meta-grid');
    const metaFields = [
      { label: '发布日期', value: item.published_at || '—', mono: true },
      { label: '首次发现', value: formatDateTimeCST(item.first_seen), mono: true },
      { label: '最近核验', value: formatDateTimeCST(item.last_seen), mono: true },
      { label: '信息来源', value: item.source_name || item.source_id || '—', mono: false },
      { label: '归口 / 主责机构', value: item.org || '—', full: true },
    ];
    if (item.project_key) {
      metaFields.push({ label: '项目标识键', value: item.project_key, mono: true, full: true });
    }
    for (const f of metaFields) {
      const cell = el('div', f.full ? 'meta-cell meta-cell--full' : 'meta-cell');
      cell.appendChild(el('div', 'meta-cell-label', f.label));
      cell.appendChild(el('div', f.mono ? 'meta-cell-val mono-text' : 'meta-cell-val', f.value));
      grid.appendChild(cell);
    }
    metaSec.appendChild(grid);
    dom.drawerBody.appendChild(metaSec);

    // 2. Summary
    if (item.summary) {
      const sumSec = el('section');
      sumSec.appendChild(el('h3', 'drawer-section-title', '内容摘要'));
      sumSec.appendChild(el('p', 'drawer-summary', item.summary));
      dom.drawerBody.appendChild(sumSec);
    }

    // 3. Drafting orgs
    if (item.drafting_orgs && item.drafting_orgs.length > 0) {
      const orgSec = el('section');
      orgSec.appendChild(
        el('h3', 'drawer-section-title', `主要起草单位（${item.drafting_orgs.length}）`),
      );
      const list = el('div', 'chip-list');
      for (const orgName of item.drafting_orgs) {
        list.appendChild(el('span', 'org-chip', orgName));
      }
      orgSec.appendChild(list);
      dom.drawerBody.appendChild(orgSec);
    }

    // 4. Tags
    if (item.tags && item.tags.length > 0) {
      const tagSec = el('section');
      tagSec.appendChild(el('h3', 'drawer-section-title', '主题标签'));
      const list = el('div', 'chip-list');
      for (const tag of item.tags) {
        list.appendChild(el('span', 'tag-chip', `# ${tag}`));
      }
      tagSec.appendChild(list);
      dom.drawerBody.appendChild(tagSec);
    }

    // 5. Lifecycle timeline
    const timelineSec = el('section');
    timelineSec.appendChild(el('h3', 'drawer-section-title', '生命周期时间线'));
    const timelineEvents = item.events && item.events.length > 0
      ? item.events
      : [
          {
            date: item.effective_date || '—',
            type: item.status || '首次收录',
            source_name: item.source_name || '监测系统',
            url: item.url,
          },
        ];

    const ul = el('ul', 'timeline');
    for (const ev of timelineEvents) {
      const li = el('li', 'timeline-item');
      const statusMeta = normalizeStatusMeta(ev.type);
      li.appendChild(el('span', `timeline-dot timeline-dot--${statusMeta.tone}`));

      const row = el('div', 'timeline-row');
      row.appendChild(el('span', 'timeline-date', ev.date || '日期未知'));
      row.appendChild(createStatusPill(ev.type));
      li.appendChild(row);

      const srcRow = el('div', 'timeline-source');
      if (ev.source_name) srcRow.appendChild(el('span', '', ev.source_name));
      const evLink = createSafeLink(ev.url, '查看佐证 ↗', 'action-link');
      if (evLink) srcRow.appendChild(evLink);
      if (srcRow.childNodes.length > 0) li.appendChild(srcRow);

      ul.appendChild(li);
    }
    timelineSec.appendChild(ul);
    dom.drawerBody.appendChild(timelineSec);

    // 6. Official URL & Attachments
    const linksSec = el('section');
    linksSec.appendChild(el('h3', 'drawer-section-title', '官方原文与附件'));
    const linksStack = el('div', 'links-stack');

    const primarySafeUrl = safeExternalUrl(item.url);
    if (primarySafeUrl) {
      const primaryLink = el('a', 'btn btn-primary');
      primaryLink.href = primarySafeUrl;
      primaryLink.target = '_blank';
      primaryLink.rel = 'noopener noreferrer';
      primaryLink.textContent = '访问官方原文页面 ↗';
      linksStack.appendChild(primaryLink);
    } else if (item.url) {
      linksStack.appendChild(
        el('div', 'unsafe-link-note', '原文链接未通过安全协议校验，已阻止外部跳转。'),
      );
    }

    for (const att of item.attachments || []) {
      const safeAtt = safeExternalUrl(att.url);
      if (!safeAtt) continue;
      const a = el('a', 'attachment-link');
      a.href = safeAtt;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.appendChild(el('span', 'attachment-link-label', att.label || '官方附件'));
      a.appendChild(el('span', 'attachment-ext', '打开 ↗'));
      linksStack.appendChild(a);
    }

    if (linksStack.childNodes.length === 0) {
      linksStack.appendChild(el('div', 'unsafe-link-note', '暂无可访问的外部原文或附件链接。'));
    }

    linksSec.appendChild(linksStack);
    dom.drawerBody.appendChild(linksSec);

    // Animate open
    dom.drawerBackdrop.hidden = false;
    dom.detailDrawer.hidden = false;
    document.body.classList.add('drawer-open');
    requestAnimationFrame(() => {
      dom.drawerBackdrop.classList.add('is-open');
      dom.detailDrawer.classList.add('is-open');
      dom.drawerCloseBtn.focus();
    });
  }

  function closeDrawer() {
    if (!state.activeDrawerItem && dom.detailDrawer.hidden) return;
    state.activeDrawerItem = null;
    dom.drawerBackdrop.classList.remove('is-open');
    dom.detailDrawer.classList.remove('is-open');
    document.body.classList.remove('drawer-open');

    const finalize = () => {
      if (!state.activeDrawerItem) {
        dom.drawerBackdrop.hidden = true;
        dom.detailDrawer.hidden = true;
      }
    };
    setTimeout(finalize, 220);

    if (state.lastFocusedElement && typeof state.lastFocusedElement.focus === 'function') {
      state.lastFocusedElement.focus();
    }
    state.lastFocusedElement = null;
  }

  /* ---- Actions & Event Bindings ---- */

  function switchTab(tab) {
    if (state.activeTab === tab) return;
    state.activeTab = tab;
    state.visibleCount = PAGE_SIZE;
    populateSourceSelect();
    renderAll();
  }

  function resetFilters() {
    state.query = '';
    state.level = '';
    state.status = '';
    state.sourceId = '';
    state.onlyNew = false;
    state.visibleCount = PAGE_SIZE;

    dom.searchInput.value = '';
    dom.filterLevel.value = '';
    dom.filterStatus.value = '';
    dom.filterSource.value = '';
    renderRadarView();
  }

  // Masthead interactions
  dom.healthPill.addEventListener('click', () => switchTab('sources'));
  dom.kpiHealthCard.addEventListener('click', () => switchTab('sources'));

  dom.kpiNewCard.addEventListener('click', () => {
    state.activeTab = 'all';
    state.relevance = 'all';
    state.relevanceTouched = true;
    state.onlyNew = true;
    state.visibleCount = PAGE_SIZE;
    renderAll();
  });

  dom.kpiChangesCard.addEventListener('click', () => {
    if (state.activeTab === 'sources') {
      state.activeTab = 'all';
    }
    state.changesCollapsed = false;
    renderAll();
    if (!dom.changesStrip.hidden) {
      dom.changesStrip.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  });

  dom.refreshBtn.addEventListener('click', triggerLocalRefresh);

  // Nav tabs
  for (const tabBtn of dom.navTabs) {
    tabBtn.addEventListener('click', () => switchTab(tabBtn.dataset.tab));
  }

  // Changes strip collapse toggle
  dom.changesToggleBtn.addEventListener('click', () => {
    state.changesCollapsed = !state.changesCollapsed;
    renderChangesStrip();
  });

  // Search input
  dom.searchInput.addEventListener('input', () => {
    state.query = dom.searchInput.value;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.searchClearBtn.addEventListener('click', () => {
    state.query = '';
    dom.searchInput.value = '';
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
    dom.searchInput.focus();
  });

  // Relevance segmented toggle
  for (const segBtn of dom.segButtons) {
    segBtn.addEventListener('click', () => {
      const targetRel = segBtn.dataset.relevance;
      if (state.relevance === targetRel) return;
      state.relevance = targetRel;
      state.relevanceTouched = true;
      state.visibleCount = PAGE_SIZE;
      renderNavTabs();
      renderRadarView();
    });
  }

  // Desktop view switcher
  for (const vBtn of dom.viewButtons) {
    vBtn.addEventListener('click', () => {
      const mode = vBtn.dataset.view;
      if (state.viewMode === mode) return;
      state.viewMode = mode;
      renderRadarView();
    });
  }

  // Dropdown filters & sort
  dom.filterLevel.addEventListener('change', () => {
    state.level = dom.filterLevel.value;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.filterStatus.addEventListener('change', () => {
    state.status = dom.filterStatus.value;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.filterSource.addEventListener('change', () => {
    state.sourceId = dom.filterSource.value;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.filterSort.addEventListener('change', () => {
    state.sortBy = dom.filterSort.value;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.filterOnlyNew.addEventListener('click', () => {
    state.onlyNew = !state.onlyNew;
    state.visibleCount = PAGE_SIZE;
    renderRadarView();
  });

  dom.resetFiltersBtn.addEventListener('click', resetFilters);

  // Load more
  dom.loadMoreBtn.addEventListener('click', () => {
    state.visibleCount += PAGE_SIZE;
    renderRadarView();
  });

  // Source status filter pills
  for (const pill of dom.sourceFilterPills) {
    pill.addEventListener('click', () => {
      state.sourceStatusFilter = pill.dataset.sourceStatus;
      renderSourcesView();
    });
  }

  // Drawer dismissal
  dom.drawerCloseBtn.addEventListener('click', closeDrawer);
  dom.drawerBackdrop.addEventListener('click', closeDrawer);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !dom.detailDrawer.hidden) {
      e.preventDefault();
      closeDrawer();
      return;
    }
    if (
      e.key === '/' &&
      state.activeTab !== 'sources' &&
      dom.detailDrawer.hidden &&
      !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)
    ) {
      e.preventDefault();
      dom.searchInput.focus();
    }
  });

  // Boot
  loadAllData();
  probeLocalApi();
}

if (typeof document !== 'undefined' && typeof window !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
  } else {
    initApp();
  }
}
