/**
 * 具身智能与标准动态雷达 — Core Business Logic & Interactive UI (v2)
 * Pure modular vanilla ES module (zero runtime dependencies, works in browser & Node tests)
 */

export const PAGE_SIZE = 50;

export const TRACK_META = Object.freeze({
  committee: { label: '标委会', short: '标委会' },
  standard: { label: '标准追踪', short: '标准' },
  policy: { label: '政策法规', short: '政策' },
  industry: { label: '产业与资本', short: '产业' },
  tech: { label: '前沿技术', short: '技术' },
});

export const TRACK_ORDER = Object.freeze([
  'committee',
  'standard',
  'policy',
  'industry',
  'tech',
]);

export const CANONICAL_LEVELS = Object.freeze(['国标', '行标', '团标', '国际']);

export const CANONICAL_STATUSES = Object.freeze([
  '拟立项',
  '征求意见',
  '正在审批',
  '即将实施',
  '现行',
  '废止',
]);

export const CAPITAL_TAGS = Object.freeze([
  '融资',
  '并购',
  'IPO',
  '量产',
  '商业化',
  '供应链',
  '新品发布',
]);

const CAPITAL_FINANCE_SET = new Set(['融资', '并购', 'IPO']);

export const DOWNVOTE_REASONS = Object.freeze([
  '不相关',
  '偏花边水文',
  '重复转载',
  '级别太低',
  '非关注领域',
]);

export const FEEDBACK_STORAGE_KEY = 'eai_radar_feedback_v1';
const GITHUB_FEEDBACK_REPO = 'elizen/embodied-standard-radar';

export const PROTECTED_CORE_TERMS = new Set([
  '人形机器人',
  '具身智能',
  '具身智能体',
  '国家标准',
  '行业标准',
  '强标',
  '国标',
  '标准',
  '灵巧手',
  '机器人',
  '人工智能',
  'humanoid',
  'humanoids',
  'embodied',
  'robotics',
  'robot',
  'robots',
  'standard',
  'standards',
]);

const STOPWORDS_EN = new Set([
  'the', 'and', 'for', 'with', 'from', 'that', 'this', 'into', 'over', 'about',
  'new', 'how', 'why', 'what', 'when', 'more', 'most', 'your', 'their', 'our',
  'are', 'was', 'were', 'has', 'have', 'had', 'will', 'can', 'not', 'but', 'all',
  'out', 'off', 'one', 'two', 'first', 'next', 'after', 'before', 'via', 'now',
  'using', 'based', 'towards', 'toward', 'paper', 'news', 'update', 'release',
]);

const STOPWORDS_ZH = new Set([
  '关于', '发布', '通知', '公告', '工作', '推进', '加强', '开展', '印发', '组织',
  '召开', '举行', '正式', '最新', '今日', '今年', '中国', '国家', '全国', '行业',
  '发展', '建设', '技术', '应用', '系统', '平台', '中心', '公司', '科技', '智能',
  '相关', '领域', '产品', '服务', '消息', '报道', '我们', '如何', '为什么', '什么',
]);

/* ==========================================================================
   1. Security, Environment & Formatting Utilities (Pure, Exported)
   ========================================================================== */

/**
 * Check whether the current hostname is a local development server.
 * Used to avoid probing /api/health on public static hosts (zero DevTools 404s).
 */
export function isLocalHostname(hostname) {
  if (typeof hostname !== 'string') return false;
  const h = hostname.trim().toLowerCase();
  return h === 'localhost' || h === '127.0.0.1' || h === '::1' || h === '[::1]' || h.endsWith('.localhost');
}

/**
 * Backstage workbench (KPI strip, source health, 👍/👎 curation, local archive badges)
 * is strictly enabled on local workbench hosts and hidden on public sites.
 */
export function isBackstageMode(hostname) {
  return isLocalHostname(hostname);
}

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
    label.includes('新品发布') ||
    label.includes('商业化') ||
    label.includes('量产') ||
    label === '发布'
  ) {
    return { label, tone: 'active' };
  }
  if (
    label.includes('征求意见') ||
    label.includes('正在审批') ||
    label.includes('报批') ||
    label.includes('公示') ||
    label.includes('审查') ||
    label.includes('融资') ||
    label.includes('并购') ||
    label.includes('IPO')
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

export function getCapitalTags(item) {
  if (!item || !Array.isArray(item.tags)) return [];
  const tagSet = new Set(item.tags.map((t) => String(t || '').trim().toUpperCase()));
  const matched = [];
  for (const cap of CAPITAL_TAGS) {
    if (tagSet.has(cap.toUpperCase())) {
      matched.push(cap);
    }
  }
  return matched;
}

export function getFeedbackKey(item) {
  if (!item || typeof item !== 'object') return '';
  return String(item.project_key || item.id || item.url || '').trim();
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

  const scoreNum = raw.score != null && raw.score !== '' && Number.isFinite(Number(raw.score))
    ? Number(raw.score)
    : null;
  const weightDeltaNum = raw.weight_delta != null && raw.weight_delta !== '' && Number.isFinite(Number(raw.weight_delta))
    ? Number(raw.weight_delta)
    : 0;
  const downweightReasons = Array.isArray(raw.downweight_reasons)
    ? raw.downweight_reasons.map((r) => String(r || '').trim()).filter(Boolean)
    : [];

  let feedback = null;
  if (raw.feedback && typeof raw.feedback === 'object') {
    const v = String(raw.feedback.vote || '').trim().toLowerCase();
    if (v === 'up' || v === 'down') {
      feedback = {
        vote: v,
        reason: typeof raw.feedback.reason === 'string' ? raw.feedback.reason.trim() : '',
      };
    }
  }

  const normalized = {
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
    capital_tags: getCapitalTags({ tags }),
    is_new: Boolean(raw.is_new),
    events,
    score: scoreNum,
    weight_delta: weightDeltaNum,
    downweight_reasons: downweightReasons,
    feedback,
  };
  return normalized;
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
   3. Feedback Engine & Client-Side Adaptive Downweighting (Pure, Exported)
   ========================================================================== */

export function normalizeFeedbackVoteRecord(raw = {}) {
  if (!raw || typeof raw !== 'object') return null;
  const vote = String(raw.vote || '').trim().toLowerCase();
  if (vote !== 'up' && vote !== 'down') return null;
  return {
    vote,
    reason: typeof raw.reason === 'string' ? raw.reason.trim() : '',
    title: typeof raw.title === 'string' ? raw.title.trim() : '',
    source_id: typeof raw.source_id === 'string' ? raw.source_id.trim() : '',
    track: typeof raw.track === 'string' ? raw.track.trim() : '',
    tags: Array.isArray(raw.tags)
      ? raw.tags.map((t) => String(t || '').trim()).filter(Boolean)
      : [],
    voted_at: typeof raw.voted_at === 'string' ? raw.voted_at.trim() : '',
  };
}

export function normalizeFeedbackProfile(raw = null) {
  const empty = {
    updated_at: '',
    stats: { up_count: 0, down_count: 0 },
    source_weights: {},
    tag_weights: {},
    downweighted_patterns: [],
    summary_lines: [],
  };
  if (!raw || typeof raw !== 'object') return empty;

  const sourceWeights = {};
  if (raw.source_weights && typeof raw.source_weights === 'object') {
    for (const [sid, info] of Object.entries(raw.source_weights)) {
      if (!sid || !info || typeof info !== 'object') continue;
      const delta = Number(info.weight_delta) || 0;
      const status = typeof info.status === 'string'
        ? info.status
        : delta < 0 ? 'downweighted' : delta > 0 ? 'boosted' : 'normal';
      sourceWeights[sid] = {
        up: Number(info.up) || 0,
        down: Number(info.down) || 0,
        down_rate: Number(info.down_rate) || 0,
        weight_delta: delta,
        status,
      };
    }
  }

  const tagWeights = {};
  if (raw.tag_weights && typeof raw.tag_weights === 'object') {
    for (const [tag, info] of Object.entries(raw.tag_weights)) {
      if (!tag) continue;
      if (typeof info === 'number') {
        tagWeights[tag] = { up: 0, down: 0, weight_delta: info };
      } else if (info && typeof info === 'object') {
        tagWeights[tag] = {
          up: Number(info.up) || 0,
          down: Number(info.down) || 0,
          weight_delta: Number(info.weight_delta) || 0,
        };
      }
    }
  }

  const patterns = [];
  if (Array.isArray(raw.downweighted_patterns)) {
    for (const p of raw.downweighted_patterns) {
      if (!p) continue;
      if (typeof p === 'string') {
        patterns.push({ pattern: p.trim(), down_count: 1, up_count: 0, weight_delta: -12, reason: '' });
      } else if (typeof p === 'object') {
        const pat = String(p.pattern || p.token || p.keyword || '').trim();
        if (!pat) continue;
        patterns.push({
          pattern: pat,
          down_count: Number(p.down_count ?? p.count) || 1,
          up_count: Number(p.up_count) || 0,
          weight_delta: Number(p.weight_delta) || -12,
          reason: typeof p.reason === 'string' ? p.reason.trim() : '',
        });
      }
    }
  } else if (raw.downweighted_patterns && typeof raw.downweighted_patterns === 'object') {
    for (const [pat, info] of Object.entries(raw.downweighted_patterns)) {
      if (!pat) continue;
      if (typeof info === 'number') {
        patterns.push({ pattern: pat, down_count: 1, up_count: 0, weight_delta: info, reason: '' });
      } else if (info && typeof info === 'object') {
        patterns.push({
          pattern: pat,
          down_count: Number(info.down_count ?? info.count) || 1,
          up_count: Number(info.up_count) || 0,
          weight_delta: Number(info.weight_delta) || -12,
          reason: typeof info.reason === 'string' ? info.reason.trim() : '',
        });
      }
    }
  }

  return {
    updated_at: typeof raw.updated_at === 'string' ? raw.updated_at.trim() : '',
    stats: {
      up_count: Number(raw.stats?.up_count) || 0,
      down_count: Number(raw.stats?.down_count) || 0,
    },
    source_weights: sourceWeights,
    tag_weights: tagWeights,
    downweighted_patterns: patterns,
    summary_lines: Array.isArray(raw.summary_lines)
      ? raw.summary_lines.map((s) => String(s || '').trim()).filter(Boolean)
      : [],
  };
}

/**
 * Merge server-side votes, item-embedded .feedback, and browser localStorage overrides.
 * localStore shape: { version: 1, updated_at, votes: {...}, cleared: { [key]: iso } }
 */
export function mergeFeedbackVotes(serverVotes = null, items = [], localStore = null) {
  const merged = {};

  // 1. Item-embedded votes from radar.json
  if (Array.isArray(items)) {
    for (const item of items) {
      if (!item || !item.feedback) continue;
      const key = getFeedbackKey(item);
      if (!key) continue;
      const rec = normalizeFeedbackVoteRecord({
        vote: item.feedback.vote,
        reason: item.feedback.reason || '',
        title: item.title,
        source_id: item.source_id,
        track: item.track,
        tags: item.tags,
        voted_at: item.feedback.voted_at || '',
      });
      if (rec) merged[key] = rec;
    }
  }

  // 2. Explicit server votes map (e.g. GET /api/feedback or profile.votes)
  if (serverVotes && typeof serverVotes === 'object') {
    for (const [key, rawRec] of Object.entries(serverVotes)) {
      const rec = normalizeFeedbackVoteRecord(rawRec);
      if (key && rec) merged[key] = rec;
    }
  }

  // 3. Browser localStorage overrides & clears (for static hosting)
  if (localStore && typeof localStore === 'object') {
    const localVotes = localStore.votes && typeof localStore.votes === 'object' ? localStore.votes : {};
    const localCleared = localStore.cleared && typeof localStore.cleared === 'object' ? localStore.cleared : {};

    for (const [key, clearedAt] of Object.entries(localCleared)) {
      if (!key || !merged[key]) continue;
      const serverTime = parseTimestampMs(merged[key].voted_at || '');
      const clearTime = parseTimestampMs(String(clearedAt || ''));
      if (!Number.isFinite(serverTime) || !Number.isFinite(clearTime) || clearTime >= serverTime) {
        delete merged[key];
      }
    }

    for (const [key, rawRec] of Object.entries(localVotes)) {
      const rec = normalizeFeedbackVoteRecord(rawRec);
      if (!key || !rec) continue;
      const existing = merged[key];
      if (!existing) {
        merged[key] = rec;
      } else {
        const localTime = parseTimestampMs(rec.voted_at || '');
        const serverTime = parseTimestampMs(existing.voted_at || '');
        if (!Number.isFinite(serverTime) || !Number.isFinite(localTime) || localTime >= serverTime) {
          merged[key] = { ...existing, ...rec };
        }
      }
    }
  }

  return merged;
}

/**
 * Extract meaningful CJK 2-4 char tokens & English words from a title for pattern downweighting.
 * Never returns stopwords or PROTECTED_CORE_TERMS.
 */
export function extractDownweightTokens(title) {
  if (typeof title !== 'string' || !title.trim()) return [];
  const tokens = new Set();

  // English words (3+ chars)
  const enMatches = title.toLowerCase().match(/[a-z][a-z0-9-]{2,}/g) || [];
  for (const w of enMatches) {
    if (STOPWORDS_EN.has(w) || PROTECTED_CORE_TERMS.has(w)) continue;
    tokens.add(w);
  }

  // CJK segments split by punctuation/spaces/numbers
  const cjkSegments = title.match(/[\u4e00-\u9fff]{2,}/g) || [];
  for (const seg of cjkSegments) {
    if (seg.length <= 4) {
      if (!STOPWORDS_ZH.has(seg) && !PROTECTED_CORE_TERMS.has(seg)) {
        tokens.add(seg);
      }
    } else {
      // Extract non-overlapping / sliding 2-4 char distinctive chunks while skipping protected core substrings
      let cleaned = seg;
      for (const core of PROTECTED_CORE_TERMS) {
        if (/[\u4e00-\u9fff]/.test(core)) {
          cleaned = cleaned.replaceAll(core, '|');
        }
      }
      const parts = cleaned.split('|').filter((p) => p.length >= 2);
      for (const p of parts) {
        if (p.length <= 4) {
          if (!STOPWORDS_ZH.has(p) && !PROTECTED_CORE_TERMS.has(p)) {
            tokens.add(p);
          }
        } else {
          // Take leading & trailing 2-3 char phrases and bigrams
          for (let n = 2; n <= 3; n += 1) {
            for (let i = 0; i <= p.length - n; i += 1) {
              const sub = p.slice(i, i + n);
              if (!STOPWORDS_ZH.has(sub) && !PROTECTED_CORE_TERMS.has(sub)) {
                tokens.add(sub);
              }
            }
          }
        }
      }
    }
  }

  return Array.from(tokens);
}

/**
 * Compute live feedback profile (stats, source_weights, tag_weights, downweighted_patterns, summary_lines)
 * from merged votes and optional backend base profile.
 */
export function computeClientFeedbackProfile(votes = {}, baseProfileRaw = null) {
  const base = normalizeFeedbackProfile(baseProfileRaw);
  const voteEntries = Object.entries(votes || {}).filter(([, v]) => v && (v.vote === 'up' || v.vote === 'down'));

  let upCount = 0;
  let downCount = 0;
  const sourceStats = new Map();
  const tagStats = new Map();
  const tokenStats = new Map();

  for (const [, rec] of voteEntries) {
    const isUp = rec.vote === 'up';
    if (isUp) upCount += 1;
    else downCount += 1;

    if (rec.source_id) {
      const s = sourceStats.get(rec.source_id) || { up: 0, down: 0 };
      if (isUp) s.up += 1;
      else s.down += 1;
      sourceStats.set(rec.source_id, s);
    }

    if (Array.isArray(rec.tags)) {
      for (const rawTag of rec.tags) {
        const tag = String(rawTag || '').trim();
        if (!tag || PROTECTED_CORE_TERMS.has(tag) || PROTECTED_CORE_TERMS.has(tag.toLowerCase())) continue;
        const t = tagStats.get(tag) || { up: 0, down: 0 };
        if (isUp) t.up += 1;
        else t.down += 1;
        tagStats.set(tag, t);
      }
    }

    if (rec.title) {
      const toks = extractDownweightTokens(rec.title);
      const isStrongNegativeReason = rec.reason === '偏花边水文' || rec.reason === '非关注领域';
      for (const tok of toks) {
        const st = tokenStats.get(tok) || { up: 0, down: 0, strongNeg: false, reason: '' };
        if (isUp) {
          st.up += 1;
        } else {
          st.down += 1;
          if (isStrongNegativeReason) {
            st.strongNeg = true;
            st.reason = rec.reason;
          } else if (rec.reason && !st.reason) {
            st.reason = rec.reason;
          }
        }
        tokenStats.set(tok, st);
      }
    }
  }

  // Merge source weights (preserve base profile sources not overridden by live votes)
  const sourceWeights = { ...base.source_weights };
  for (const [sid, s] of sourceStats.entries()) {
    const total = s.up + s.down;
    const downRate = total > 0 ? Number((s.down / total).toFixed(3)) : 0;
    let delta = 0;
    let status = 'normal';
    if (s.down >= 2 && downRate >= 0.4) {
      delta = -Math.min(30, 15 + (s.down - 2) * 5);
      status = 'downweighted';
    } else if (s.up >= 2 && s.down === 0) {
      delta = 8;
      status = 'boosted';
    }
    sourceWeights[sid] = {
      up: s.up,
      down: s.down,
      down_rate: downRate,
      weight_delta: delta,
      status,
    };
  }

  // Merge tag weights
  const tagWeights = { ...base.tag_weights };
  for (const [tag, t] of tagStats.entries()) {
    let delta = 0;
    if (t.down >= 2 && t.up === 0) delta = -10;
    else if (t.up >= 2 && t.down === 0) delta = 5;
    if (delta !== 0) {
      tagWeights[tag] = { up: t.up, down: t.down, weight_delta: delta };
    }
  }

  // Merge downweighted patterns
  const patternMap = new Map();
  for (const bp of base.downweighted_patterns) {
    if (bp.pattern) patternMap.set(bp.pattern, { ...bp });
  }
  for (const [tok, st] of tokenStats.entries()) {
    const qualifiesRepeated = st.down >= 2 && (st.up === 0 || st.down >= st.up * 2);
    const qualifiesStrongReason = st.down >= 1 && st.strongNeg && st.up === 0;
    if (qualifiesRepeated || qualifiesStrongReason) {
      const delta = -Math.min(20, 10 + st.down * 3);
      const prev = patternMap.get(tok);
      if (!prev || delta < prev.weight_delta) {
        patternMap.set(tok, {
          pattern: tok,
          down_count: st.down,
          up_count: st.up,
          weight_delta: delta,
          reason: st.reason || '高频差评特征',
        });
      }
    }
  }

  // Deduplicate redundant substrings when a longer pattern with equal count exists, and keep top 20
  const allPatterns = Array.from(patternMap.values())
    .filter((p) => !PROTECTED_CORE_TERMS.has(p.pattern) && !PROTECTED_CORE_TERMS.has(p.pattern.toLowerCase()))
    .sort((a, b) => (a.weight_delta - b.weight_delta) || (b.down_count - a.down_count) || (b.pattern.length - a.pattern.length));

  const prunedPatterns = [];
  for (const cand of allPatterns) {
    const coveredByLonger = prunedPatterns.some(
      (kept) => kept.pattern.length > cand.pattern.length && kept.pattern.includes(cand.pattern) && kept.down_count >= cand.down_count,
    );
    if (!coveredByLonger) {
      prunedPatterns.push(cand);
    }
    if (prunedPatterns.length >= 20) break;
  }

  const downweightedSourceIds = Object.entries(sourceWeights)
    .filter(([, w]) => w.weight_delta < 0)
    .map(([sid]) => sid);
  const boostedSourceIds = Object.entries(sourceWeights)
    .filter(([, w]) => w.weight_delta > 0)
    .map(([sid]) => sid);

  const summaryLines = [];
  if (upCount > 0 || downCount > 0) {
    summaryLines.push(`累计已标注 ${upCount + downCount} 条动态（👍 ${upCount} · 👎 ${downCount}）`);
  }
  if (downweightedSourceIds.length > 0) {
    summaryLines.push(`已自动降权 ${downweightedSourceIds.length} 个高差评信源`);
  }
  if (boostedSourceIds.length > 0) {
    summaryLines.push(`已优先加权 ${boostedSourceIds.length} 个高关注信源`);
  }
  if (prunedPatterns.length > 0) {
    const sample = prunedPatterns.slice(0, 4).map((p) => `「${p.pattern}」`).join('、');
    summaryLines.push(`已总结 ${prunedPatterns.length} 项负向特征词（如 ${sample}）`);
  }
  if (summaryLines.length === 0 && base.summary_lines.length > 0) {
    summaryLines.push(...base.summary_lines);
  }

  return {
    updated_at: new Date().toISOString(),
    stats: {
      up_count: voteEntries.length > 0 ? upCount : base.stats.up_count,
      down_count: voteEntries.length > 0 ? downCount : base.stats.down_count,
    },
    source_weights: sourceWeights,
    tag_weights: tagWeights,
    downweighted_patterns: prunedPatterns,
    summary_lines: summaryLines,
  };
}

function estimateBaseScore(item) {
  if (item.score != null && Number.isFinite(item.score)) {
    return item.score - (Number(item.weight_delta) || 0);
  }
  let base = item.relevance === 'core' ? 75 : 50;
  if (item.is_new) base += 6;
  if (item.track === 'standard' || item.track === 'committee') base += 4;
  return base;
}

/**
 * Apply merged feedback votes + profile to an item to compute live effective score,
 * weight delta, downweight reasons, and user vote state.
 */
export function applyFeedbackToItem(item, votes = {}, profile = null) {
  const key = getFeedbackKey(item);
  const voteRec = key && votes && votes[key] ? votes[key] : null;
  const feedback = voteRec
    ? { vote: voteRec.vote, reason: voteRec.reason || '' }
    : null;

  const baseScore = estimateBaseScore(item);
  let delta = 0;
  const reasons = [];

  if (feedback?.vote === 'down') {
    delta -= 40;
    reasons.push(feedback.reason ? `已标记差评（${feedback.reason}）` : '已标记差评');
  } else if (feedback?.vote === 'up') {
    delta += 15;
  }

  if (profile && typeof profile === 'object') {
    const srcWeight = item.source_id ? profile.source_weights?.[item.source_id] : null;
    if (srcWeight && Number(srcWeight.weight_delta)) {
      delta += Number(srcWeight.weight_delta);
      if (srcWeight.weight_delta < 0) {
        reasons.push(`信源降权: ${item.source_name || item.source_id} (${srcWeight.weight_delta})`);
      }
    }

    if (profile.tag_weights && Array.isArray(item.tags)) {
      for (const tag of item.tags) {
        const tw = profile.tag_weights[tag];
        const td = tw && typeof tw === 'object' ? Number(tw.weight_delta) : Number(tw);
        if (Number.isFinite(td) && td !== 0) {
          delta += td;
          if (td < 0) reasons.push(`标签降权: ${tag} (${td})`);
        }
      }
    }

    if (Array.isArray(profile.downweighted_patterns) && profile.downweighted_patterns.length > 0) {
      const text = `${item.title || ''} ${item.summary || ''}`.toLowerCase();
      let patternPenaltyTotal = 0;
      for (const pat of profile.downweighted_patterns) {
        const kw = String(pat.pattern || '').trim();
        if (!kw) continue;
        if (text.includes(kw.toLowerCase())) {
          const pd = Number(pat.weight_delta) || -12;
          patternPenaltyTotal += pd;
          reasons.push(`特征降权: 「${kw}」 (${pd})`);
          if (patternPenaltyTotal <= -25) break;
        }
      }
      delta += Math.max(-25, patternPenaltyTotal);
    }
  }

  // Fallback to backend-computed downweight reasons if client had none for this item
  if (reasons.length === 0 && feedback?.vote !== 'up' && item.weight_delta < 0) {
    delta = item.weight_delta;
    if (Array.isArray(item.downweight_reasons) && item.downweight_reasons.length > 0) {
      reasons.push(...item.downweight_reasons);
    } else {
      reasons.push(`规则降权 (${item.weight_delta})`);
    }
  }

  const effectiveScore = Math.max(0, Math.min(100, Math.round(baseScore + delta)));
  const isDownvoted = feedback?.vote === 'down';
  const isAutoDownweighted = !isDownvoted && delta < 0;

  return {
    ...item,
    feedback,
    effective_score: effectiveScore,
    effective_weight_delta: delta,
    effective_downweight_reasons: reasons,
    is_downvoted: isDownvoted,
    is_auto_downweighted: isAutoDownweighted,
  };
}

/**
 * Build strict `config/feedback.json` (version 1) export payload compatible with
 * `python3 tracker.py feedback import feedback.json`.
 */
export function buildFeedbackExportPayload(votes = {}) {
  const cleanVotes = {};
  for (const [key, rawRec] of Object.entries(votes || {})) {
    const rec = normalizeFeedbackVoteRecord(rawRec);
    if (!key || !rec) continue;
    cleanVotes[key] = {
      vote: rec.vote,
      reason: rec.reason || '',
      title: rec.title || '',
      source_id: rec.source_id || '',
      track: rec.track || '',
      tags: Array.isArray(rec.tags) ? rec.tags : [],
      voted_at: rec.voted_at || new Date().toISOString(),
    };
  }
  return {
    version: 1,
    updated_at: new Date().toISOString(),
    votes: cleanVotes,
  };
}

/**
 * Build a pre-filled GitHub Issue URL for one-click feedback sync on static Pages.
 */
export function buildGitHubFeedbackSyncUrl(votes = {}, profile = null, repo = GITHUB_FEEDBACK_REPO) {
  const payload = buildFeedbackExportPayload(votes);
  const voteEntries = Object.values(payload.votes);
  const up = voteEntries.filter((v) => v.vote === 'up').length;
  const down = voteEntries.filter((v) => v.vote === 'down').length;

  const title = `[Feedback Sync] 偏好与降权同步 (👍${up} / 👎${down})`;
  const summaryLines = Array.isArray(profile?.summary_lines) && profile.summary_lines.length > 0
    ? profile.summary_lines.map((l) => `- ${l}`).join('\n')
    : `- 👍 关注: ${up} 条\n- 👎 差评: ${down} 条`;

  let jsonText = JSON.stringify(payload, null, 2);
  let truncatedNote = '';
  if (jsonText.length > 4200) {
    // Keep URL safely within browser & GitHub query limits
    const trimmedVotes = {};
    const recentKeys = Object.entries(payload.votes)
      .sort((a, b) => String(b[1].voted_at || '').localeCompare(String(a[1].voted_at || '')))
      .slice(0, 12);
    for (const [k, v] of recentKeys) trimmedVotes[k] = v;
    jsonText = JSON.stringify({ ...payload, votes: trimmedVotes }, null, 2);
    truncatedNote = '\n> 注：因记录较多，此处仅附最近 12 条摘要；完整配置请使用「导出 feedback.json」后执行 `python3 tracker.py feedback import feedback.json`。\n';
  }

  const body = [
    '### 具身智能与标准动态雷达 — 偏好反馈同步',
    '',
    summaryLines,
    truncatedNote,
    '```json',
    jsonText,
    '```',
  ].join('\n');

  const params = new URLSearchParams({
    title,
    body,
    labels: 'feedback-sync',
  });
  return `https://github.com/${repo}/issues/new?${params.toString()}`;
}

/* ==========================================================================
   4. Filtering, Sorting, Counting & Pagination (Pure, Exported)
   ========================================================================== */

export function resolveDefaultRelevance(items) {
  if (!Array.isArray(items) || items.length === 0) return 'all';
  return items.some((it) => it && it.relevance === 'core') ? 'core' : 'all';
}

export function computeTrackCounts(items, { relevance = 'all', hideDownvoted = false } = {}) {
  const counts = { all: 0, committee: 0, standard: 0, policy: 0, industry: 0, tech: 0 };
  if (!Array.isArray(items)) return counts;

  for (const item of items) {
    if (!item) continue;
    if (relevance === 'core' && item.relevance !== 'core') continue;
    if (hideDownvoted && (item.is_downvoted || item.feedback?.vote === 'down')) continue;
    counts.all += 1;
    if (Object.prototype.hasOwnProperty.call(counts, item.track)) {
      counts[item.track] += 1;
    }
  }
  return counts;
}

export function computeRelevanceCounts(items, { track = 'all', hideDownvoted = false } = {}) {
  let core = 0;
  let all = 0;
  if (!Array.isArray(items)) return { core, all };

  for (const item of items) {
    if (!item) continue;
    if (track && track !== 'all' && track !== 'sources' && track !== 'digests' && item.track !== track) {
      continue;
    }
    if (hideDownvoted && (item.is_downvoted || item.feedback?.vote === 'down')) continue;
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
    hideDownvoted = false,
    query = '',
  } = filters;

  const normalizedFilterLevel = level ? normalizeLevel(level) : '';

  return items.filter((item) => {
    if (!item) return false;
    if (track && track !== 'all' && track !== 'sources' && track !== 'digests' && item.track !== track) {
      return false;
    }
    if (relevance === 'core' && item.relevance !== 'core') return false;
    if (hideDownvoted && (item.is_downvoted || item.feedback?.vote === 'down')) return false;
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
  const recScore = (it) => {
    if (Number.isFinite(it.effective_score)) return it.effective_score;
    if (Number.isFinite(it.score)) return it.score;
    return estimateBaseScore(it) + (Number(it.weight_delta) || 0);
  };

  copy.sort((a, b) => {
    if (sortBy === 'recommended') {
      const sDiff = recScore(b) - recScore(a);
      if (sDiff !== 0) return sDiff;
      const dCmp = dateKey(b).localeCompare(dateKey(a));
      if (dCmp !== 0) return dCmp;
      const rCmp = relRank(a) - relRank(b);
      if (rCmp !== 0) return rCmp;
      return (a.title || '').localeCompare(b.title || '', 'zh-CN');
    }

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
   5. Digests Normalization & Strictly XSS-Safe Vanilla Markdown Engine
   ========================================================================== */

export function normalizeDigestItem(raw = {}) {
  const track = typeof raw.track === 'string' && TRACK_META[raw.track] ? raw.track : 'standard';
  const rawSection = String(raw.section || raw.category || '').trim().toLowerCase();
  const isUnderRadar = rawSection === 'under_the_radar' || rawSection === 'blindspot' || raw.is_under_the_radar === true;
  const section = isUnderRadar ? 'under_the_radar' : 'must_read';

  const viaRaw = String(raw.fetched_via || raw.archived_via || raw.archive_method || '').trim().toLowerCase();
  let archiveBadge = '';
  if (viaRaw.includes('jina')) archiveBadge = '已归档 · Jina';
  else if (viaRaw.includes('defuddle')) archiveBadge = '已归档 · Defuddle';
  else if (viaRaw.includes('samr')) archiveBadge = '已归档 · SAMR';
  else if (viaRaw.includes('direct') || viaRaw.includes('html')) archiveBadge = '已归档 · 原文';
  else if (viaRaw) archiveBadge = `已归档 · ${raw.fetched_via || viaRaw}`;
  else if (raw.archived_file || raw.source_file || raw.archived === true) archiveBadge = '已归档';

  const localAttachments = Array.isArray(raw.local_attachments)
    ? raw.local_attachments.map((x) => (typeof x === 'string' ? x : String(x?.path || x?.file || ''))).filter(Boolean)
    : [];
  const pdfUrl = typeof raw.pdf_url === 'string' ? raw.pdf_url.trim() : '';
  const hasPdf = Boolean(
    raw.has_pdf ||
    pdfUrl ||
    localAttachments.some((f) => f.toLowerCase().endsWith('.pdf')) ||
    (Array.isArray(raw.attachments) && raw.attachments.some((a) => String(a?.url || '').toLowerCase().includes('.pdf'))),
  );

  return {
    rank: Number.isFinite(Number(raw.rank)) ? Number(raw.rank) : 0,
    project_key: typeof raw.project_key === 'string' ? raw.project_key.trim() : '',
    title: typeof raw.title === 'string' ? raw.title.trim() : '(未命名条目)',
    track,
    section,
    status: typeof raw.status === 'string' ? raw.status.trim() : '',
    source_name: typeof raw.source_name === 'string' ? raw.source_name.trim() : '',
    published_at: formatDateShort(raw.published_at || ''),
    url: typeof raw.url === 'string' ? raw.url.trim() : '',
    pdf_url: pdfUrl,
    fetched_via: viaRaw,
    archive_badge: archiveBadge,
    archived_file: typeof raw.archived_file === 'string' ? raw.archived_file.trim() : '',
    local_attachments: localAttachments,
    has_pdf: hasPdf,
  };
}

export function normalizeDigest(raw = {}, fallbackPeriod = 'weekly') {
  const period = raw.period === 'monthly' ? 'monthly' : (raw.period === 'weekly' ? 'weekly' : fallbackPeriod);
  const items = Array.isArray(raw.items) ? raw.items.map(normalizeDigestItem) : [];
  const archivedCount = Number.isFinite(Number(raw.archived_count))
    ? Number(raw.archived_count)
    : items.filter((i) => Boolean(i.archive_badge)).length;

  return {
    key: typeof raw.key === 'string' ? raw.key.trim() : '',
    period,
    title: typeof raw.title === 'string' && raw.title.trim()
      ? raw.title.trim()
      : `${raw.key || ''} ${period === 'monthly' ? '月度深度研报' : '每周深度简报'}`.trim(),
    date_range: typeof raw.date_range === 'string' ? raw.date_range.trim() : '',
    item_count: Number.isFinite(Number(raw.item_count)) ? Number(raw.item_count) : items.length,
    archived_count: archivedCount,
    summary: typeof raw.summary === 'string' ? raw.summary.trim() : '',
    markdown: typeof raw.markdown === 'string' ? raw.markdown : '',
    items,
  };
}

export function normalizeDigestsPayload(raw = null) {
  if (!raw || typeof raw !== 'object') {
    return { generated_at: '', weekly: [], monthly: [] };
  }
  const weekly = Array.isArray(raw.weekly)
    ? raw.weekly.filter(Boolean).map((d) => normalizeDigest(d, 'weekly'))
    : [];
  const monthly = Array.isArray(raw.monthly)
    ? raw.monthly.filter(Boolean).map((d) => normalizeDigest(d, 'monthly'))
    : [];
  return {
    generated_at: typeof raw.generated_at === 'string' ? raw.generated_at.trim() : '',
    weekly,
    monthly,
  };
}

/**
 * Pure inline Markdown tokenizer (strictly XSS-safe: produces AST tokens only,
 * validates every link URL via safeExternalUrl).
 * Supports: `code`, [label](url), **bold**, __bold__, *italic*, _italic_.
 */
export function parseInlineMarkdown(text) {
  if (typeof text !== 'string' || !text) return [];
  const tokens = [];
  let i = 0;
  const len = text.length;

  const pushText = (chunk) => {
    if (!chunk) return;
    const prev = tokens[tokens.length - 1];
    if (prev && prev.type === 'text') {
      prev.value += chunk;
    } else {
      tokens.push({ type: 'text', value: chunk });
    }
  };

  while (i < len) {
    // 1. Inline code `...`
    if (text[i] === '`') {
      const end = text.indexOf('`', i + 1);
      if (end > i + 1) {
        tokens.push({ type: 'code', value: text.slice(i + 1, end) });
        i = end + 1;
        continue;
      }
    }

    // 2. Links [label](url) & Images ![alt](url) (rendered strictly as safe external link or plain text, never untrusted <img>)
    const isImageSyntax = text[i] === '!' && text[i + 1] === '[';
    if (text[i] === '[' || isImageSyntax) {
      const bracketStart = isImageSyntax ? i + 1 : i;
      const closeBracket = text.indexOf(']', bracketStart + 1);
      if (closeBracket > bracketStart && text[closeBracket + 1] === '(') {
        let depth = 1;
        let j = closeBracket + 2;
        while (j < len && depth > 0) {
          if (text[j] === '(') depth += 1;
          else if (text[j] === ')') depth -= 1;
          if (depth > 0) j += 1;
        }
        if (depth === 0) {
          const label = text.slice(bracketStart + 1, closeBracket);
          const rawUrl = text.slice(closeBracket + 2, j).trim().split(/\s+/)[0] || '';
          const safeHref = safeExternalUrl(rawUrl);
          if (safeHref) {
            tokens.push({
              type: 'link',
              href: safeHref,
              children: parseInlineMarkdown(label || (isImageSyntax ? '图片链接' : safeHref)),
            });
          } else {
            const fallbackChildren = parseInlineMarkdown(label);
            for (const ch of fallbackChildren) {
              if (ch.type === 'text') pushText(ch.value);
              else tokens.push(ch);
            }
          }
          i = j + 1;
          continue;
        }
      }
    }

    // 3. Bold **...** or __...__
    if ((text[i] === '*' && text[i + 1] === '*') || (text[i] === '_' && text[i + 1] === '_')) {
      const delim = text.slice(i, i + 2);
      const end = text.indexOf(delim, i + 2);
      if (end > i + 2) {
        tokens.push({
          type: 'strong',
          children: parseInlineMarkdown(text.slice(i + 2, end)),
        });
        i = end + 2;
        continue;
      }
    }

    // 4. Italic *...* or _..._ (avoid breaking snake_case words)
    if (text[i] === '*' || (text[i] === '_' && (i === 0 || !/[a-zA-Z0-9]/.test(text[i - 1])))) {
      const delim = text[i];
      if (text[i + 1] !== ' ' && text[i + 1] !== delim) {
        const end = text.indexOf(delim, i + 1);
        if (end > i + 1 && text[end - 1] !== ' ') {
          tokens.push({
            type: 'em',
            children: parseInlineMarkdown(text.slice(i + 1, end)),
          });
          i = end + 1;
          continue;
        }
      }
    }

    pushText(text[i]);
    i += 1;
  }

  return tokens;
}

function splitTableRow(line) {
  let trimmed = line.trim();
  if (trimmed.startsWith('|')) trimmed = trimmed.slice(1);
  if (trimmed.endsWith('|')) trimmed = trimmed.slice(0, -1);
  return trimmed.split('|').map((cell) => cell.trim());
}

function parseTableAlignments(sepLine) {
  if (!sepLine || !sepLine.includes('-')) return null;
  const cells = splitTableRow(sepLine);
  if (cells.length === 0) return null;
  const aligns = [];
  for (const c of cells) {
    if (!/^:?-{2,}:?$/.test(c)) return null;
    if (c.startsWith(':') && c.endsWith(':')) aligns.push('center');
    else if (c.endsWith(':')) aligns.push('right');
    else aligns.push('left');
  }
  return aligns;
}

function isHorizontalRule(line) {
  return /^(\s*)([-*_])(\s*\2){2,}\s*$/.test(line);
}

/**
 * Pure block-level Markdown AST parser (no raw HTML injection!).
 * Supports h1-h4, paragraphs, bold/italic/inline code, links, blockquotes,
 * ul/ol lists, hairline tables, horizontal rules, and fenced code blocks.
 */
export function parseMarkdownToAst(markdown) {
  if (typeof markdown !== 'string' || !markdown.trim()) return [];
  const lines = markdown.replace(/\r\n?/g, '\n').split('\n');
  const blocks = [];
  let idx = 0;

  while (idx < lines.length) {
    const line = lines[idx];
    const trimmed = line.trim();

    // Blank line
    if (!trimmed) {
      idx += 1;
      continue;
    }

    // Fenced code block ```
    if (/^```/.test(trimmed)) {
      const lang = trimmed.slice(3).trim();
      const codeLines = [];
      idx += 1;
      while (idx < lines.length && !/^```\s*$/.test(lines[idx].trim())) {
        codeLines.push(lines[idx]);
        idx += 1;
      }
      if (idx < lines.length) idx += 1;
      blocks.push({ type: 'code_block', lang, value: codeLines.join('\n') });
      continue;
    }

    // Headings # .. #### (clamp h5/h6 to h4)
    const headingMatch = trimmed.match(/^(#{1,6})\s+(.+?)\s*#*$/);
    if (headingMatch) {
      const level = Math.min(4, headingMatch[1].length);
      blocks.push({
        type: 'heading',
        level,
        children: parseInlineMarkdown(headingMatch[2]),
      });
      idx += 1;
      continue;
    }

    // Horizontal rule
    if (isHorizontalRule(trimmed)) {
      blocks.push({ type: 'hr' });
      idx += 1;
      continue;
    }

    // Markdown Table (header + separator row)
    if (trimmed.includes('|') && idx + 1 < lines.length) {
      const aligns = parseTableAlignments(lines[idx + 1].trim());
      if (aligns) {
        const headerCells = splitTableRow(trimmed).map((c) => parseInlineMarkdown(c));
        const rows = [];
        idx += 2;
        while (idx < lines.length && lines[idx].trim() && lines[idx].includes('|')) {
          rows.push(splitTableRow(lines[idx]).map((c) => parseInlineMarkdown(c)));
          idx += 1;
        }
        blocks.push({
          type: 'table',
          aligns,
          headers: headerCells,
          rows,
        });
        continue;
      }
    }

    // Blockquote > ...
    if (/^>\s?/.test(trimmed)) {
      const quoteLines = [];
      while (idx < lines.length && /^>\s?/.test(lines[idx].trim())) {
        quoteLines.push(lines[idx].trim().replace(/^>\s?/, ''));
        idx += 1;
      }
      blocks.push({
        type: 'blockquote',
        blocks: parseMarkdownToAst(quoteLines.join('\n')),
      });
      continue;
    }

    // Unordered list - / * / + (supports indented nested sub-bullets)
    if (/^[-*+]\s+/.test(trimmed)) {
      const items = [];
      const baseIndent = line.match(/^\s*/)[0].length;
      while (idx < lines.length && /^\s*[-*+]\s+/.test(lines[idx])) {
        const curIndent = lines[idx].match(/^\s*/)[0].length;
        const content = lines[idx].replace(/^\s*[-*+]\s+/, '').trim();
        const tokens = parseInlineMarkdown(content);
        if (curIndent >= baseIndent + 2 && items.length > 0) {
          items[items.length - 1].subItems.push(tokens);
        } else {
          items.push({ tokens, subItems: [] });
        }
        idx += 1;
      }
      blocks.push({ type: 'list', ordered: false, items });
      continue;
    }

    // Ordered list 1. / 2. (supports indented nested sub-bullets)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      const baseIndent = line.match(/^\s*/)[0].length;
      while (idx < lines.length && (/^\s*\d+\.\s+/.test(lines[idx]) || /^\s{2,}[-*+]\s+/.test(lines[idx]))) {
        const curIndent = lines[idx].match(/^\s*/)[0].length;
        if (curIndent >= baseIndent + 2 && /^\s*[-*+]\s+/.test(lines[idx]) && items.length > 0) {
          const content = lines[idx].replace(/^\s*[-*+]\s+/, '').trim();
          items[items.length - 1].subItems.push(parseInlineMarkdown(content));
        } else {
          const content = lines[idx].replace(/^\s*\d+\.\s+/, '').trim();
          items.push({ tokens: parseInlineMarkdown(content), subItems: [] });
        }
        idx += 1;
      }
      blocks.push({ type: 'list', ordered: true, items });
      continue;
    }

    // Paragraph (absorb consecutive plain lines)
    const paraLines = [trimmed];
    idx += 1;
    while (idx < lines.length) {
      const nextTrimmed = lines[idx].trim();
      if (
        !nextTrimmed ||
        /^```/.test(nextTrimmed) ||
        /^#{1,6}\s+/.test(nextTrimmed) ||
        isHorizontalRule(nextTrimmed) ||
        /^>\s?/.test(nextTrimmed) ||
        /^[-*+]\s+/.test(nextTrimmed) ||
        /^\d+\.\s+/.test(nextTrimmed) ||
        (nextTrimmed.includes('|') && idx + 1 < lines.length && parseTableAlignments(lines[idx + 1].trim()))
      ) {
        break;
      }
      paraLines.push(nextTrimmed);
      idx += 1;
    }
    blocks.push({
      type: 'paragraph',
      children: parseInlineMarkdown(paraLines.join(' ')),
    });
  }

  return blocks;
}

function renderInlineTokensToDom(tokens, doc, parent) {
  for (const tok of tokens) {
    if (tok.type === 'text') {
      parent.appendChild(doc.createTextNode(tok.value));
    } else if (tok.type === 'code') {
      const code = doc.createElement('code');
      code.textContent = tok.value;
      parent.appendChild(code);
    } else if (tok.type === 'strong') {
      const strong = doc.createElement('strong');
      renderInlineTokensToDom(tok.children || [], doc, strong);
      parent.appendChild(strong);
    } else if (tok.type === 'em') {
      const em = doc.createElement('em');
      renderInlineTokensToDom(tok.children || [], doc, em);
      parent.appendChild(em);
    } else if (tok.type === 'link') {
      const safeHref = safeExternalUrl(tok.href);
      if (safeHref) {
        const a = doc.createElement('a');
        a.href = safeHref;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        renderInlineTokensToDom(tok.children || [], doc, a);
        parent.appendChild(a);
      } else {
        renderInlineTokensToDom(tok.children || [], doc, parent);
      }
    }
  }
}

function renderBlocksToDom(blocks, doc, container) {
  for (const block of blocks) {
    if (block.type === 'heading') {
      const tag = `h${Math.max(1, Math.min(4, block.level || 2))}`;
      const h = doc.createElement(tag);
      renderInlineTokensToDom(block.children || [], doc, h);
      container.appendChild(h);
    } else if (block.type === 'paragraph') {
      const p = doc.createElement('p');
      renderInlineTokensToDom(block.children || [], doc, p);
      container.appendChild(p);
    } else if (block.type === 'hr') {
      container.appendChild(doc.createElement('hr'));
    } else if (block.type === 'code_block') {
      const pre = doc.createElement('pre');
      const code = doc.createElement('code');
      code.textContent = block.value || '';
      pre.appendChild(code);
      container.appendChild(pre);
    } else if (block.type === 'blockquote') {
      const bq = doc.createElement('blockquote');
      renderBlocksToDom(block.blocks || [], doc, bq);
      container.appendChild(bq);
    } else if (block.type === 'list') {
      const list = doc.createElement(block.ordered ? 'ol' : 'ul');
      for (const entry of block.items || []) {
        const li = doc.createElement('li');
        const tokens = Array.isArray(entry) ? entry : (entry?.tokens || []);
        renderInlineTokensToDom(tokens, doc, li);
        const subItems = !Array.isArray(entry) && Array.isArray(entry?.subItems) ? entry.subItems : [];
        if (subItems.length > 0) {
          const subUl = doc.createElement('ul');
          subUl.className = 'md-sublist';
          for (const subToks of subItems) {
            const subLi = doc.createElement('li');
            renderInlineTokensToDom(subToks, doc, subLi);
            subUl.appendChild(subLi);
          }
          li.appendChild(subUl);
        }
        list.appendChild(li);
      }
      container.appendChild(list);
    } else if (block.type === 'table') {
      const wrap = doc.createElement('div');
      wrap.className = 'md-table-wrap';
      const table = doc.createElement('table');
      table.className = 'md-table';

      const thead = doc.createElement('thead');
      const hTr = doc.createElement('tr');
      const colCount = Math.max(block.headers.length, block.aligns.length);
      for (let c = 0; c < colCount; c += 1) {
        const th = doc.createElement('th');
        const align = block.aligns[c];
        if (align && align !== 'left') th.style.textAlign = align;
        renderInlineTokensToDom(block.headers[c] || [], doc, th);
        hTr.appendChild(th);
      }
      thead.appendChild(hTr);
      table.appendChild(thead);

      const tbody = doc.createElement('tbody');
      for (const row of block.rows || []) {
        const tr = doc.createElement('tr');
        for (let c = 0; c < colCount; c += 1) {
          const td = doc.createElement('td');
          const align = block.aligns[c];
          if (align && align !== 'left') td.style.textAlign = align;
          renderInlineTokensToDom(row[c] || [], doc, td);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }
      table.appendChild(tbody);
      wrap.appendChild(table);
      container.appendChild(wrap);
    }
  }
}

/**
 * Render Markdown strictly to safe DOM nodes (ZERO innerHTML).
 * Accepts an optional document-like object for Node unit testing.
 */
export function renderMarkdownToFragment(markdown, doc = typeof document !== 'undefined' ? document : null) {
  if (!doc) return null;
  const frag = doc.createDocumentFragment();
  const ast = parseMarkdownToAst(markdown);
  renderBlocksToDom(ast, doc, frag);
  return frag;
}

function extractInlinePlainText(tokens) {
  let out = '';
  for (const tok of tokens || []) {
    if (tok.type === 'text' || tok.type === 'code') out += tok.value || '';
    else if (Array.isArray(tok.children)) out += extractInlinePlainText(tok.children);
  }
  return out;
}

function extractBlockPlainText(block) {
  if (!block) return '';
  if (Array.isArray(block.children)) return extractInlinePlainText(block.children);
  if (Array.isArray(block.blocks)) return block.blocks.map(extractBlockPlainText).join(' ');
  return block.value || '';
}

function normalizeCompareText(str) {
  return String(str || '')
    .replace(/[`*_>#]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Deduplicate a digest's header metadata against its Markdown body:
 * - Strips a leading H1 if it duplicates `digest.title`.
 * - Suppresses `showHeaderSummary` when the body's opening blockquote already
 *   contains the exact `digest.summary` (so `主编寄语` / `月度主编总评` renders once).
 */
export function prepareDigestDisplay(digest) {
  const title = String(digest?.title || '').trim();
  const summary = String(digest?.summary || '').trim();
  const markdown = String(digest?.markdown || '');
  const blocks = parseMarkdownToAst(markdown);

  if (blocks.length > 0 && blocks[0].type === 'heading' && blocks[0].level === 1) {
    const h1Text = normalizeCompareText(extractBlockPlainText(blocks[0]));
    const titleText = normalizeCompareText(title);
    if (!titleText || h1Text === titleText) {
      blocks.shift();
    }
  }

  let showHeaderSummary = Boolean(summary);
  if (showHeaderSummary && blocks.length > 0 && blocks[0].type === 'blockquote') {
    const quoteText = normalizeCompareText(extractBlockPlainText(blocks[0]));
    const summaryText = normalizeCompareText(extractInlinePlainText(parseInlineMarkdown(summary)));
    if (quoteText && summaryText && (quoteText === summaryText || quoteText.startsWith(summaryText) || summaryText.startsWith(quoteText))) {
      showHeaderSummary = false;
    }
  }

  return { blocks, showHeaderSummary };
}

export function renderAstToFragment(blocks, doc = typeof document !== 'undefined' ? document : null) {
  if (!doc) return null;
  const frag = doc.createDocumentFragment();
  renderBlocksToDom(Array.isArray(blocks) ? blocks : [], doc, frag);
  return frag;
}

/* ==========================================================================
   6. Safe DOM Builders & Interactive Application Controller (Browser Only)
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

function createCapitalTagChip(tag) {
  const isFinance = CAPITAL_FINANCE_SET.has(tag);
  return el('span', `capital-tag ${isFinance ? 'capital-tag--finance' : 'capital-tag--biz'}`, tag);
}

function createHealthPillBadge(status) {
  const labels = { ok: '健康', degraded: '降级', error: '异常' };
  const pill = el('span', `pill pill--health-${status}`);
  pill.appendChild(el('span', `dot dot--${status}`));
  pill.appendChild(document.createTextNode(labels[status] || status));
  return pill;
}

function readLocalFeedbackStore() {
  try {
    const raw = window.localStorage.getItem(FEEDBACK_STORAGE_KEY);
    if (!raw) return { version: 1, updated_at: '', votes: {}, cleared: {} };
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') {
      return { version: 1, updated_at: '', votes: {}, cleared: {} };
    }
    return {
      version: 1,
      updated_at: typeof parsed.updated_at === 'string' ? parsed.updated_at : '',
      votes: parsed.votes && typeof parsed.votes === 'object' ? parsed.votes : {},
      cleared: parsed.cleared && typeof parsed.cleared === 'object' ? parsed.cleared : {},
    };
  } catch {
    return { version: 1, updated_at: '', votes: {}, cleared: {} };
  }
}

function writeLocalFeedbackStore(store) {
  try {
    window.localStorage.setItem(FEEDBACK_STORAGE_KEY, JSON.stringify(store));
  } catch {
    // Ignore storage quota/private-mode errors gracefully
  }
}

function initApp() {
  const dom = {
    lastUpdated: document.getElementById('last-updated'),
    prefsPill: document.getElementById('prefs-pill'),
    prefsPillText: document.getElementById('prefs-pill-text'),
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
      industry: document.getElementById('badge-industry'),
      tech: document.getElementById('badge-tech'),
      digests: document.getElementById('badge-digests'),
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
    segButtons: Array.from(document.querySelectorAll('.seg-btn[data-relevance]')),
    countCore: document.getElementById('count-core'),
    countAll: document.getElementById('count-all'),
    viewButtons: Array.from(document.querySelectorAll('.view-btn')),

    filterLevel: document.getElementById('filter-level'),
    filterStatus: document.getElementById('filter-status'),
    filterSource: document.getElementById('filter-source'),
    filterSort: document.getElementById('filter-sort'),
    filterOnlyNew: document.getElementById('filter-only-new'),
    filterHideDownvoted: document.getElementById('filter-hide-downvoted'),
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

    digestsView: document.getElementById('digests-view'),
    digestPeriodButtons: Array.from(document.querySelectorAll('.digest-period-btn')),
    digestCountWeekly: document.getElementById('digest-count-weekly'),
    digestCountMonthly: document.getElementById('digest-count-monthly'),
    digestIssueList: document.getElementById('digest-issue-list'),
    digestsEmptyState: document.getElementById('digests-empty-state'),
    digestReaderLayout: document.getElementById('digest-reader-layout'),
    digestArticleHeader: document.getElementById('digest-article-header'),
    digestMarkdownBody: document.getElementById('digest-markdown-body'),
    digestSourcesCount: document.getElementById('digest-sources-count'),
    digestSrcTabs: Array.from(document.querySelectorAll('.digest-src-tab')),
    digestSourcesList: document.getElementById('digest-sources-list'),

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

    prefsDrawer: document.getElementById('prefs-drawer'),
    prefsModeBadge: document.getElementById('prefs-mode-badge'),
    prefsCloseBtn: document.getElementById('prefs-close-btn'),
    prefsDrawerBody: document.getElementById('prefs-drawer-body'),
  };

  const state = {
    meta: null,
    rawItems: [],
    items: [],
    sources: [],
    changes: { new_items: [], status_changes: [] },
    digests: { generated_at: '', weekly: [], monthly: [] },

    // Runtime mode & feedback persistence state
    isBackstage: isBackstageMode(window.location.hostname),
    isLocalServer: false,
    localVotesLoaded: false,
    serverVotes: {},
    serverProfile: null,
    localStore: isBackstageMode(window.location.hostname) ? readLocalFeedbackStore() : { votes: {}, cleared: {} },
    feedbackVotes: {},
    feedbackProfile: normalizeFeedbackProfile(null),
    openReasonKey: null,

    activeTab: 'all', // all | committee | standard | policy | industry | tech | digests | sources
    relevance: 'core', // core | all
    relevanceTouched: false,
    viewMode: 'table', // table | cards
    query: '',
    level: '',
    status: '',
    sourceId: '',
    onlyNew: false,
    hideDownvoted: false,
    sortBy: 'published_at',
    visibleCount: PAGE_SIZE,

    // Digest reader state
    digestPeriod: 'weekly', // weekly | monthly
    selectedDigestKeys: { weekly: '', monthly: '' },
    digestSectionFilter: 'all', // all | must_read | under_the_radar

    changesCollapsed: false,
    changesExpandedAll: false,
    sourceStatusFilter: 'all', // all | ok | degraded | error

    loading: true,
    refreshing: false,
    loadError: null,
    activeDrawerKey: null, // project_key / id of item open in detail drawer
    activeDrawerItem: null,
    prefsDrawerOpen: false,
    lastFocusedElement: null,
  };

  /* ---- Feedback Recomputation & Persistence ---- */

  function recomputeFeedbackState({ optimistic = false } = {}) {
    if (!state.isBackstage) {
      state.feedbackVotes = {};
      state.feedbackProfile = normalizeFeedbackProfile(null);
      state.items = state.rawItems.map((rawItem) => ({
        ...rawItem,
        is_new: false,
        feedback: null,
        is_upvoted: false,
        is_downvoted: false,
        is_auto_downweighted: false,
        effective_weight_delta: 0,
        effective_downweight_reasons: [],
      }));
      if (state.activeDrawerItem) {
        const key = getFeedbackKey(state.activeDrawerItem);
        const updated = state.items.find((it) => getFeedbackKey(it) === key);
        if (updated) state.activeDrawerItem = updated;
      }
      return;
    }

    if (state.isLocalServer && state.localVotesLoaded) {
      state.feedbackVotes = mergeFeedbackVotes(state.serverVotes, [], null);
      state.feedbackProfile = !optimistic && state.serverProfile
        ? normalizeFeedbackProfile(state.serverProfile)
        : computeClientFeedbackProfile(state.feedbackVotes, null);
    } else {
      state.feedbackVotes = mergeFeedbackVotes(state.serverVotes, state.rawItems, state.localStore);
      const hasLocalOverrides =
        Object.keys(state.localStore?.votes || {}).length > 0 ||
        Object.keys(state.localStore?.cleared || {}).length > 0;
      state.feedbackProfile = computeClientFeedbackProfile(
        state.feedbackVotes,
        hasLocalOverrides ? null : state.serverProfile,
      );
    }

    state.items = state.rawItems.map((rawItem) =>
      applyFeedbackToItem(rawItem, state.feedbackVotes, state.feedbackProfile),
    );

    if (state.activeDrawerItem) {
      const key = getFeedbackKey(state.activeDrawerItem);
      const updated = state.items.find((it) => getFeedbackKey(it) === key);
      state.activeDrawerItem = updated || applyFeedbackToItem(state.activeDrawerItem, state.feedbackVotes, state.feedbackProfile);
    }
  }

  async function submitFeedbackVote(item, vote, reason = '') {
    const key = getFeedbackKey(item);
    if (!key) return;

    const nowIso = new Date().toISOString();
    const record = {
      vote,
      reason: vote === 'down' ? reason : '',
      title: item.title || '',
      source_id: item.source_id || '',
      track: item.track || '',
      tags: Array.isArray(item.tags) ? item.tags : [],
      voted_at: nowIso,
    };

    if (state.isLocalServer) {
      // Optimistic local update first for crisp UX
      state.localVotesLoaded = true;
      if (vote === 'clear') {
        delete state.serverVotes[key];
      } else {
        state.serverVotes[key] = record;
      }
      recomputeFeedbackState({ optimistic: true });
      renderFeedbackDependentViews();

      try {
        const res = await fetch('./api/feedback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_key: key,
            vote,
            reason: record.reason,
            title: record.title,
            source_id: record.source_id,
            track: record.track,
            tags: record.tags,
          }),
        });
        if (res.ok) {
          const payload = await res.json();
          if (payload && payload.ok) {
            if (payload.votes && typeof payload.votes === 'object') {
              state.serverVotes = payload.votes;
            }
            if (payload.profile && typeof payload.profile === 'object') {
              state.serverProfile = normalizeFeedbackProfile(payload.profile);
            }
            recomputeFeedbackState();
            renderFeedbackDependentViews();
          }
        }
      } catch {
        // Keep optimistic UI state; local server log will capture any issue
      }
    } else {
      // Static hosting: persist immediately to localStorage
      if (vote === 'clear') {
        delete state.localStore.votes[key];
        state.localStore.cleared[key] = nowIso;
      } else {
        delete state.localStore.cleared[key];
        state.localStore.votes[key] = record;
      }
      state.localStore.updated_at = nowIso;
      writeLocalFeedbackStore(state.localStore);
      recomputeFeedbackState();
      renderFeedbackDependentViews();
    }
  }

  function renderFeedbackDependentViews() {
    renderPrefsPill();
    renderNavTabs();
    if (state.activeTab !== 'sources' && state.activeTab !== 'digests') {
      renderRadarView();
    }
    if (state.activeDrawerItem && !dom.detailDrawer.hidden) {
      renderDetailDrawerContent(state.activeDrawerItem);
    }
    if (state.prefsDrawerOpen && !dom.prefsDrawer.hidden) {
      renderPrefsDrawerContent();
    }
  }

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

    const fetchTasks = [
      fetchJson('./data/meta.json', { noStore }),
      fetchJson('./data/radar.json', { noStore }),
      state.isBackstage ? fetchJson('./data/sources.json', { noStore }) : Promise.resolve(null),
      fetchJson('./data/changes.json', { noStore }),
      state.isBackstage ? fetchJson('./data/feedback_profile.json', { noStore }) : Promise.resolve(null),
      fetchJson('./data/digests.json', { noStore }),
    ];
    const results = await Promise.allSettled(fetchTasks);

    const [metaRes, radarRes, sourcesRes, changesRes, fbProfileRes, digestsRes] = results;

    state.meta = metaRes.status === 'fulfilled' && metaRes.value && typeof metaRes.value === 'object'
      ? metaRes.value
      : null;

    if (radarRes.status === 'fulfilled' && radarRes.value && Array.isArray(radarRes.value.items)) {
      state.rawItems = radarRes.value.items.map(normalizeItem);
    } else {
      state.rawItems = [];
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
        new_items: state.rawItems.filter((it) => it.is_new),
        status_changes: [],
      };
    }

    if (fbProfileRes.status === 'fulfilled' && fbProfileRes.value && typeof fbProfileRes.value === 'object') {
      state.serverProfile = normalizeFeedbackProfile(fbProfileRes.value);
      if (fbProfileRes.value.votes && typeof fbProfileRes.value.votes === 'object' && !state.isLocalServer) {
        state.serverVotes = fbProfileRes.value.votes;
      }
    }

    if (digestsRes.status === 'fulfilled' && digestsRes.value && typeof digestsRes.value === 'object') {
      state.digests = normalizeDigestsPayload(digestsRes.value);
      syncSelectedDigestDefaults();
    } else {
      state.digests = { generated_at: '', weekly: [], monthly: [] };
    }

    const coreResults = state.isBackstage
      ? [metaRes, radarRes, sourcesRes, changesRes]
      : [metaRes, radarRes, changesRes];
    const allFailed = coreResults.every((r) => r.status === 'rejected');
    const radarFailed = radarRes.status === 'rejected';

    if (allFailed || radarFailed) {
      const reasons = coreResults
        .filter((r) => r.status === 'rejected')
        .map((r) => r.reason?.message || '读取失败');
      state.loadError = reasons.join('；');
    }

    recomputeFeedbackState();

    if (!state.relevanceTouched) {
      state.relevance = resolveDefaultRelevance(state.items);
    }

    state.loading = false;
    populateDynamicSelects();
    renderAll();
  }

  function syncSelectedDigestDefaults() {
    if (state.digests.weekly.length > 0 && !state.selectedDigestKeys.weekly) {
      state.selectedDigestKeys.weekly = state.digests.weekly[0].key;
    }
    if (state.digests.monthly.length > 0 && !state.selectedDigestKeys.monthly) {
      state.selectedDigestKeys.monthly = state.digests.monthly[0].key;
    }
    if (state.digestPeriod === 'weekly' && state.digests.weekly.length === 0 && state.digests.monthly.length > 0) {
      state.digestPeriod = 'monthly';
    }
  }

  async function probeLocalApi() {
    // DevTools 404 polish: NEVER probe ./api/health on non-localhost origins (e.g. GitHub Pages)
    if (!isLocalHostname(window.location.hostname)) return;

    try {
      const res = await fetch('./api/health', { cache: 'no-store' });
      if (!res.ok) return;
      const contentType = res.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) return;
      const data = await res.json();
      if (data && typeof data === 'object' && data.ok === true) {
        state.isLocalServer = true;
        dom.refreshBtn.hidden = false;
        await loadLocalFeedback();
      }
    } catch {
      // Local static server without API: keep refresh button hidden
    }
  }

  async function loadLocalFeedback() {
    try {
      const res = await fetch('./api/feedback', { cache: 'no-store' });
      if (!res.ok) return;
      const data = await res.json();
      if (data && data.ok) {
        state.localVotesLoaded = true;
        state.serverVotes = data.votes && typeof data.votes === 'object' ? data.votes : {};
        if (data.profile && typeof data.profile === 'object') {
          state.serverProfile = normalizeFeedbackProfile(data.profile);
        }
        recomputeFeedbackState();
        renderFeedbackDependentViews();
      }
    } catch {
      // Ignore gracefully if local server doesn't expose /api/feedback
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
    const levelSet = new Set(CANONICAL_LEVELS);
    for (const item of state.items) {
      const lvl = item.level_canonical || item.level;
      if (lvl) levelSet.add(lvl);
    }
    rebuildSelect(dom.filterLevel, '全部层级', Array.from(levelSet), state.level);

    const statusSet = new Set(CANONICAL_STATUSES);
    for (const item of state.items) {
      if (item.status) statusSet.add(item.status);
    }
    rebuildSelect(dom.filterStatus, '全部阶段', Array.from(statusSet), state.status);

    populateSourceSelect();
  }

  function populateSourceSelect() {
    const activeTrack = state.activeTab;
    const isAllScope = activeTrack === 'all' || activeTrack === 'sources' || activeTrack === 'digests';
    const sourceMap = new Map();

    for (const src of state.sources) {
      if (!src.id) continue;
      if (!isAllScope && src.track !== activeTrack) continue;
      sourceMap.set(src.id, { name: src.name || src.id, track: src.track || 'standard' });
    }
    for (const item of state.items) {
      if (!item.source_id || sourceMap.has(item.source_id)) continue;
      if (!isAllScope && item.track !== activeTrack) continue;
      sourceMap.set(item.source_id, { name: item.source_name || item.source_id, track: item.track || 'standard' });
    }

    dom.filterSource.textContent = '';
    const defaultOpt = el('option', '', '全部信源');
    defaultOpt.value = '';
    dom.filterSource.appendChild(defaultOpt);

    if (isAllScope) {
      for (const trk of TRACK_ORDER) {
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
    if (!state.isBackstage && state.activeTab === 'sources') {
      state.activeTab = 'all';
    }
    renderErrorBanner();
    renderMastheadAndKpis();
    if (state.isBackstage) {
      renderPrefsPill();
    }
    renderNavTabs();
    renderChangesStrip();

    if (state.isBackstage && state.activeTab === 'sources') {
      dom.radarView.hidden = true;
      dom.digestsView.hidden = true;
      dom.sourcesView.hidden = false;
      renderSourcesView();
    } else if (state.activeTab === 'digests') {
      dom.radarView.hidden = true;
      dom.sourcesView.hidden = true;
      dom.digestsView.hidden = false;
      renderDigestsView();
    } else {
      dom.sourcesView.hidden = true;
      dom.digestsView.hidden = true;
      dom.radarView.hidden = false;
      renderRadarView();
    }
  }

  function renderPrefsPill() {
    const up = state.feedbackProfile?.stats?.up_count || 0;
    const down = state.feedbackProfile?.stats?.down_count || 0;
    const total = up + down;
    dom.prefsPill.classList.toggle('prefs-pill--has-votes', total > 0);
    dom.prefsPillText.textContent = total > 0
      ? `偏好规则 · 👍${up} 👎${down}`
      : '偏好规则';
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

    const totalDigests = state.digests.weekly.length + state.digests.monthly.length;
    dom.badges.digests.textContent = String(totalDigests);

    if (!state.isBackstage) {
      dom.healthPill.hidden = true;
      dom.prefsPill.hidden = true;
      dom.footerRunId.textContent = '';
      return;
    }

    const health = computeSourceHealthSummary(state.sources, state.meta);
    dom.healthPill.hidden = false;
    dom.healthPill.className = `health-pill health-pill--${health.overallStatus} backstage-only`;
    dom.healthPillText.textContent = health.pillLabel;

    dom.tabSourcesDot.className = `nav-tab-dot nav-tab-dot--${health.overallStatus}`;
    dom.badges.sources.textContent = `${health.ok}/${health.total}`;

    const totalProjects = state.items.length || state.meta?.total_projects || 0;
    const totalItems = state.meta?.total_items ?? totalProjects;
    const coreCount = state.items.filter((it) => it.relevance === 'core').length;
    dom.kpiTotalValue.textContent = String(totalProjects);
    dom.kpiTotalSub.textContent = totalItems > totalProjects
      ? `归并自 ${totalItems} 条信源记录 · 核心相关 ${coreCount} 项`
      : `核心相关 ${coreCount} 项 · 关联动态 ${Math.max(0, totalProjects - coreCount)} 项`;

    const newCount = state.meta?.new_items_count ??
      (state.changes.new_items.length || state.items.filter((it) => it.is_new).length);
    dom.kpiNewValue.textContent = String(newCount);
    dom.kpiNewSub.textContent = newCount > 0 ? '点击筛选最新发现条目' : '本轮抓取暂无新增';

    const statusChangesCount = state.meta?.status_changes_count ?? state.changes.status_changes.length;
    dom.kpiChangesValue.textContent = String(statusChangesCount);
    dom.kpiChangesSub.textContent = statusChangesCount > 0
      ? '标准/项目生命周期状态推进'
      : '本轮追踪状态保持稳定';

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

    dom.footerRunId.textContent = state.meta?.run_id ? `RUN ${state.meta.run_id}` : '';
  }

  function renderNavTabs() {
    const counts = computeTrackCounts(state.items, {
      relevance: state.relevance,
      hideDownvoted: state.hideDownvoted,
    });
    dom.badges.all.textContent = String(counts.all);
    dom.badges.committee.textContent = String(counts.committee);
    dom.badges.standard.textContent = String(counts.standard);
    dom.badges.policy.textContent = String(counts.policy);
    dom.badges.industry.textContent = String(counts.industry);
    dom.badges.tech.textContent = String(counts.tech);

    const totalDigests = state.digests.weekly.length + state.digests.monthly.length;
    dom.badges.digests.textContent = String(totalDigests);

    for (const tabBtn of dom.navTabs) {
      const active = tabBtn.dataset.tab === state.activeTab;
      tabBtn.classList.toggle('is-active', active);
      tabBtn.setAttribute('aria-selected', String(active));
    }
  }

  function renderChangesStrip() {
    const statusChanges = state.changes?.status_changes || [];
    const newItems = state.isBackstage ? (state.changes?.new_items || []) : [];
    const totalChanges = statusChanges.length + newItems.length;

    if (totalChanges === 0 || state.activeTab === 'sources' || state.activeTab === 'digests') {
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

    const sortedNew = newItems.slice().sort((a, b) => {
      const rA = a?.relevance === 'core' ? 0 : 1;
      const rB = b?.relevance === 'core' ? 0 : 1;
      if (rA !== rB) return rA - rB;
      return String(b?.published_at || '').localeCompare(String(a?.published_at || ''));
    });

    const buckets = { standard: [], committee: [], policy: [], industry: [], tech: [], other: [] };
    for (const ni of sortedNew) {
      const key = ni?.track && buckets[ni.track] ? ni.track : 'other';
      buckets[key].push(ni);
    }
    const prioritizedNew = [];
    const roundOrder = ['standard', 'committee', 'policy', 'industry', 'tech', 'other'];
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

  /* ---- Reusable Feedback Widget Builders ---- */

  function createVoteButtons(item, { labeled = false } = {}) {
    const key = getFeedbackKey(item);
    const currentVote = item.feedback?.vote || '';
    const group = el('div', 'vote-group');

    const upBtn = el(
      'button',
      `vote-btn vote-btn--up${labeled ? ' vote-btn--labeled' : ''}${currentVote === 'up' ? ' is-active' : ''}`,
      labeled ? '👍 关注' : '👍',
    );
    upBtn.type = 'button';
    upBtn.title = currentVote === 'up' ? '取消关注标注' : '关注 / 有价值';
    upBtn.setAttribute('aria-label', currentVote === 'up' ? '取消关注标注' : '点赞关注');
    upBtn.setAttribute('aria-pressed', String(currentVote === 'up'));
    upBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      state.openReasonKey = null;
      submitFeedbackVote(item, currentVote === 'up' ? 'clear' : 'up', '');
    });

    const downBtn = el(
      'button',
      `vote-btn vote-btn--down${labeled ? ' vote-btn--labeled' : ''}${currentVote === 'down' ? ' is-active' : ''}`,
      labeled ? '👎 不相关/降权' : '👎',
    );
    downBtn.type = 'button';
    downBtn.title = currentVote === 'down' ? '修改差评原因或取消差评' : '不相关 / 自动降权';
    downBtn.setAttribute('aria-label', currentVote === 'down' ? '修改差评原因或取消差评' : '差评降权');
    downBtn.setAttribute('aria-pressed', String(currentVote === 'down'));
    downBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (currentVote !== 'down') {
        state.openReasonKey = key;
        submitFeedbackVote(item, 'down', '');
      } else if (!labeled) {
        // Toggle inline reason selector in table/card view
        state.openReasonKey = state.openReasonKey === key ? null : key;
        renderRadarView();
      } else {
        // In drawer, clicking active 👎 clears the downvote
        submitFeedbackVote(item, 'clear', '');
      }
    });

    group.append(upBtn, downBtn);
    return group;
  }

  function createReasonSelectorBar(item, { compactClass = '', onClose = null } = {}) {
    const bar = el('div', `reason-bar ${compactClass}`.trim());
    bar.addEventListener('click', (e) => e.stopPropagation());

    const selectedReason = item.feedback?.reason || '';
    bar.appendChild(el('span', 'reason-bar-label', '差评原因（可选，用于降权学习）：'));

    for (const reason of DOWNVOTE_REASONS) {
      const chip = el(
        'button',
        `reason-chip${selectedReason === reason ? ' is-selected' : ''}`,
        reason,
      );
      chip.type = 'button';
      chip.addEventListener('click', (e) => {
        e.stopPropagation();
        if (onClose) onClose();
        submitFeedbackVote(item, 'down', reason);
      });
      bar.appendChild(chip);
    }

    const cancelBtn = el('button', 'reason-cancel-btn', '取消差评');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (onClose) onClose();
      submitFeedbackVote(item, 'clear', '');
    });
    bar.appendChild(cancelBtn);

    return bar;
  }

  function createDownweightBadgeIfNeeded(item) {
    if (item.is_downvoted) {
      const label = item.feedback?.reason ? `已差评 · ${item.feedback.reason}` : '已差评';
      return el('span', 'pill pill--downvoted-tag', label);
    }
    if (item.is_auto_downweighted) {
      const badge = el('span', 'pill pill--downweighted', '已降权');
      const tooltip = item.effective_downweight_reasons?.length > 0
        ? item.effective_downweight_reasons.join('；')
        : `权重调整 ${item.effective_weight_delta}`;
      badge.title = tooltip;
      return badge;
    }
    return null;
  }

  /* ---- Radar List View ---- */

  function renderRadarView() {
    dom.loadingState.hidden = !state.loading;
    if (state.loading) return;

    const relCounts = computeRelevanceCounts(state.items, {
      track: state.activeTab,
      hideDownvoted: state.hideDownvoted,
    });
    dom.countCore.textContent = String(relCounts.core);
    dom.countAll.textContent = String(relCounts.all);
    for (const segBtn of dom.segButtons) {
      const isActive = segBtn.dataset.relevance === state.relevance;
      segBtn.classList.toggle('is-active', isActive);
      segBtn.setAttribute('aria-pressed', String(isActive));
    }

    for (const vBtn of dom.viewButtons) {
      const isActive = vBtn.dataset.view === state.viewMode;
      vBtn.classList.toggle('is-active', isActive);
      vBtn.setAttribute('aria-pressed', String(isActive));
    }

    dom.searchClearBtn.hidden = !state.query;
    dom.filterOnlyNew.classList.toggle('is-active', state.onlyNew);
    dom.filterOnlyNew.setAttribute('aria-pressed', String(state.onlyNew));
    dom.filterHideDownvoted.classList.toggle('is-active', state.hideDownvoted);
    dom.filterHideDownvoted.setAttribute('aria-pressed', String(state.hideDownvoted));

    const filtered = filterItems(state.items, {
      track: state.activeTab,
      relevance: state.relevance,
      level: state.level,
      status: state.status,
      sourceId: state.sourceId,
      onlyNew: state.onlyNew,
      hideDownvoted: state.hideDownvoted,
      query: state.query,
    });
    const sorted = sortItems(filtered, state.sortBy);
    const page = paginateItems(sorted, state.visibleCount);

    const scopeTotal = state.relevance === 'core' ? relCounts.core : relCounts.all;
    dom.filteredCount.textContent = `显示 ${page.total} / ${scopeTotal} 条`;

    const hasActiveFilters = Boolean(
      state.query || state.level || state.status || state.sourceId || state.onlyNew || state.hideDownvoted,
    );
    dom.resetFiltersBtn.hidden = !hasActiveFilters;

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
    const noOtherFilter = !state.query && !state.level && !state.status && !state.sourceId && !state.onlyNew && !state.hideDownvoted;
    const titleText = !hasDataset
      ? '暂无监测动态数据'
      : state.relevance === 'core' && relCounts.all > 0 && noOtherFilter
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
    if (!noOtherFilter) {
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
      const key = getFeedbackKey(item);
      const rowClasses = ['is-clickable'];
      if (item.is_downvoted) rowClasses.push('is-downvoted');
      else if (item.is_auto_downweighted) rowClasses.push('is-auto-downweighted');

      const tr = el('tr', rowClasses.join(' '));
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

      // 2. Category / Level / Capital Tags
      const tdCat = el('td');
      const catStack = el('div', 'cell-category-stack');
      catStack.appendChild(createTrackChip(item.track));
      if (item.level) {
        catStack.appendChild(el('span', 'level-chip', item.level_canonical || item.level));
      }
      if (state.relevance === 'all' && item.relevance === 'core') {
        catStack.appendChild(el('span', 'relevance-chip relevance-chip--core', '核心'));
      }
      if (item.track === 'industry') {
        for (const capTag of (item.capital_tags || []).slice(0, 2)) {
          catStack.appendChild(createCapitalTagChip(capTag));
        }
      }
      tdCat.appendChild(catStack);

      // 3. Codes + Downweight Badge + Title + Org/Summary subtitle
      const tdTitle = el('td');
      const titleBlock = el('div', 'cell-title-block');

      const dwBadge = state.isBackstage ? createDownweightBadgeIfNeeded(item) : null;
      const showNewBadge = state.isBackstage && item.is_new;
      if (item.std_code || item.plan_code || showNewBadge || dwBadge) {
        const codeRow = el('div', 'cell-code-row');
        if (showNewBadge) {
          codeRow.appendChild(el('span', 'new-badge', 'NEW'));
        }
        if (item.std_code) {
          codeRow.appendChild(el('span', 'code-pill', item.std_code));
        }
        if (item.plan_code && item.plan_code !== item.std_code) {
          codeRow.appendChild(el('span', 'code-pill code-pill--plan', item.plan_code));
        }
        if (dwBadge) {
          codeRow.appendChild(dwBadge);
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

      // 6. Actions (+ 👍/👎 in local backstage mode)
      const tdActions = el('td');
      const actionsWrap = el('div', 'cell-actions');
      if (state.isBackstage) {
        actionsWrap.appendChild(createVoteButtons(item));
      }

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

      // Inline reason selector row when user clicked 👎 on this item
      if (state.openReasonKey && state.openReasonKey === key && item.is_downvoted) {
        const reasonTr = el('tr', 'reason-popover-row');
        const reasonTd = document.createElement('td');
        reasonTd.colSpan = 6;
        reasonTd.appendChild(
          createReasonSelectorBar(item, {
            onClose: () => {
              state.openReasonKey = null;
            },
          }),
        );
        reasonTr.appendChild(reasonTd);
        frag.appendChild(reasonTr);
      }
    }

    dom.radarTbody.appendChild(frag);
  }

  function renderCards(items) {
    dom.cardsContainer.textContent = '';
    const frag = document.createDocumentFragment();

    for (const item of items) {
      const key = getFeedbackKey(item);
      const cardClasses = ['item-card'];
      if (item.is_downvoted) cardClasses.push('is-downvoted');
      else if (item.is_auto_downweighted) cardClasses.push('is-auto-downweighted');

      const card = el('article', cardClasses.join(' '));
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
      if (state.isBackstage && item.is_new) badges.appendChild(el('span', 'new-badge', 'NEW'));
      badges.appendChild(createTrackChip(item.track));
      if (item.level) badges.appendChild(el('span', 'level-chip', item.level_canonical || item.level));
      if (item.track === 'industry') {
        for (const capTag of (item.capital_tags || []).slice(0, 2)) {
          badges.appendChild(createCapitalTagChip(capTag));
        }
      }
      badges.appendChild(createStatusPill(item.status));
      const dwBadge = state.isBackstage ? createDownweightBadgeIfNeeded(item) : null;
      if (dwBadge) badges.appendChild(dwBadge);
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
      if (state.isBackstage) {
        cardActions.appendChild(createVoteButtons(item));
      }
      const detailLink = el('span', 'action-link action-link--muted', '详情');
      cardActions.appendChild(detailLink);

      const extLink = createSafeLink(item.url, '原文 ↗', 'action-link');
      if (extLink) {
        extLink.addEventListener('click', (e) => e.stopPropagation());
        cardActions.appendChild(extLink);
      }
      footer.appendChild(cardActions);
      card.appendChild(footer);

      if (state.openReasonKey && state.openReasonKey === key && item.is_downvoted) {
        card.appendChild(
          createReasonSelectorBar(item, {
            compactClass: 'reason-bar--card',
            onClose: () => {
              state.openReasonKey = null;
            },
          }),
        );
      }

      frag.appendChild(card);
    }

    dom.cardsContainer.appendChild(frag);
  }

  /* ---- Weekly & Monthly Deep Digest Reader View ---- */

  function renderDigestsView() {
    const weeklyList = state.digests.weekly || [];
    const monthlyList = state.digests.monthly || [];

    dom.digestCountWeekly.textContent = String(weeklyList.length);
    dom.digestCountMonthly.textContent = String(monthlyList.length);

    for (const btn of dom.digestPeriodButtons) {
      const isActive = btn.dataset.period === state.digestPeriod;
      btn.classList.toggle('is-active', isActive);
      btn.setAttribute('aria-pressed', String(isActive));
    }

    const activeList = state.digestPeriod === 'monthly' ? monthlyList : weeklyList;

    // Issue selector strip
    dom.digestIssueList.textContent = '';
    if (activeList.length === 0) {
      dom.digestReaderLayout.hidden = true;
      dom.digestsEmptyState.hidden = false;
      dom.digestsEmptyState.textContent = '';

      const periodLabel = state.digestPeriod === 'monthly' ? '月度深度研报' : '每周深度简报';
      dom.digestsEmptyState.appendChild(el('p', 'empty-state-title', `暂无${periodLabel}`));
      const desc = el('p', 'empty-state-desc');
      desc.append('尚未生成本期研报快照。可在本地运行 ');
      desc.appendChild(
        el(
          'code',
          'code-inline',
          `python3 tracker.py digest build --period ${state.digestPeriod} --archive`,
        ),
      );
      desc.append(' 归档全文并导出 digests.json。');
      dom.digestsEmptyState.appendChild(desc);

      const otherPeriod = state.digestPeriod === 'monthly' ? 'weekly' : 'monthly';
      const otherList = otherPeriod === 'monthly' ? monthlyList : weeklyList;
      if (otherList.length > 0) {
        const actions = el('div', 'empty-state-actions');
        const switchBtn = el(
          'button',
          'btn btn-primary',
          `切换查看${otherPeriod === 'monthly' ? '月报' : '周报'} (${otherList.length})`,
        );
        switchBtn.type = 'button';
        switchBtn.addEventListener('click', () => {
          state.digestPeriod = otherPeriod;
          renderDigestsView();
        });
        actions.appendChild(switchBtn);
        dom.digestsEmptyState.appendChild(actions);
      }
      return;
    }

    dom.digestsEmptyState.hidden = true;
    dom.digestReaderLayout.hidden = false;

    let selectedKey = state.selectedDigestKeys[state.digestPeriod];
    let selectedDigest = activeList.find((d) => d.key === selectedKey) || activeList[0];
    state.selectedDigestKeys[state.digestPeriod] = selectedDigest.key;

    for (const issue of activeList) {
      const btn = el(
        'button',
        `digest-issue-btn${issue.key === selectedDigest.key ? ' is-active' : ''}`,
      );
      btn.type = 'button';
      btn.setAttribute('role', 'option');
      btn.setAttribute('aria-selected', String(issue.key === selectedDigest.key));

      btn.appendChild(el('span', 'digest-issue-key', issue.key || issue.title));
      const subLabel = issue.date_range || (issue.period === 'monthly' ? '月度深度研报' : '每周简报');
      btn.appendChild(el('span', 'digest-issue-range', subLabel));

      btn.addEventListener('click', () => {
        state.selectedDigestKeys[state.digestPeriod] = issue.key;
        state.digestSectionFilter = 'all';
        renderDigestsView();
      });
      dom.digestIssueList.appendChild(btn);
    }

    // Article Header
    dom.digestArticleHeader.textContent = '';
    const metaRow = el('div', 'digest-meta-row');
    metaRow.appendChild(
      el(
        'span',
        'track-chip track-chip--committee',
        selectedDigest.period === 'monthly' ? '月度深度研报' : '每周深度简报',
      ),
    );
    if (selectedDigest.key) {
      metaRow.appendChild(el('span', 'code-pill', selectedDigest.key));
    }
    if (selectedDigest.date_range) {
      metaRow.appendChild(el('span', 'level-chip mono-text', selectedDigest.date_range));
    }
    metaRow.appendChild(
      el(
        'span',
        'level-chip',
        state.isBackstage && selectedDigest.archived_count > 0
          ? `精选 ${selectedDigest.item_count} 条 · 全文归档 ${selectedDigest.archived_count} 篇`
          : `精选 ${selectedDigest.item_count} 条`,
      ),
    );
    // Prepare deduplicated Markdown AST & header summary visibility
    const prepared = prepareDigestDisplay(selectedDigest);

    dom.digestArticleHeader.appendChild(metaRow);
    dom.digestArticleHeader.appendChild(el('h2', 'digest-article-title', selectedDigest.title));
    if (prepared.showHeaderSummary && selectedDigest.summary) {
      const sumP = el('p', 'digest-article-summary');
      renderInlineTokensToDom(parseInlineMarkdown(selectedDigest.summary), document, sumP);
      dom.digestArticleHeader.appendChild(sumP);
    }

    // Strictly XSS-safe Markdown body
    dom.digestMarkdownBody.textContent = '';
    if (prepared.blocks.length > 0) {
      const renderedFrag = renderAstToFragment(prepared.blocks, document);
      if (renderedFrag) dom.digestMarkdownBody.appendChild(renderedFrag);
    } else {
      dom.digestMarkdownBody.appendChild(
        el('p', 'prefs-empty-note', '本期报告正文尚未写入 REPORT.md，可在右侧查看已归档的收录原文清单。'),
      );
    }

    // Companion Archived Sources Panel
    renderDigestSourcesPanel(selectedDigest);
  }

  function renderDigestSourcesPanel(digest) {
    const allItems = digest.items || [];
    dom.digestSourcesCount.textContent = `${allItems.length} 篇`;

    for (const tab of dom.digestSrcTabs) {
      const isActive = tab.dataset.digestSection === state.digestSectionFilter;
      tab.classList.toggle('is-active', isActive);
      tab.setAttribute('aria-pressed', String(isActive));
    }

    const visibleItems = state.digestSectionFilter === 'all'
      ? allItems
      : allItems.filter((it) => it.section === state.digestSectionFilter);

    dom.digestSourcesList.textContent = '';
    if (visibleItems.length === 0) {
      dom.digestSourcesList.appendChild(
        el('p', 'prefs-empty-note', '当前分类下暂无收录原文。'),
      );
      return;
    }

    const frag = document.createDocumentFragment();
    for (const dItem of visibleItems) {
      const card = el('div', 'digest-source-card');

      const badges = el('div', 'digest-source-badges');
      badges.appendChild(createTrackChip(dItem.track));
      badges.appendChild(
        el(
          'span',
          `section-tag ${dItem.section === 'under_the_radar' ? 'section-tag--blindspot' : 'section-tag--must'}`,
          dItem.section === 'under_the_radar' ? '防遗漏盲区' : '核心必读',
        ),
      );
      if (state.isBackstage && dItem.archive_badge) {
        badges.appendChild(el('span', 'archive-badge', dItem.archive_badge));
      }
      if (dItem.has_pdf) {
        badges.appendChild(el('span', 'archive-badge archive-badge--pdf', '含 PDF'));
      }
      card.appendChild(badges);

      const titleBtn = el('button', 'digest-source-title-btn', dItem.title);
      titleBtn.type = 'button';
      titleBtn.addEventListener('click', () => {
        const matched = findItemForChange(state.items, dItem);
        if (matched) openDrawer(applyFeedbackToItem(matched, state.feedbackVotes, state.feedbackProfile), titleBtn);
      });
      card.appendChild(titleBtn);

      const foot = el('div', 'digest-source-foot');
      const srcMeta = [dItem.source_name, dItem.published_at].filter(Boolean).join(' · ');
      foot.appendChild(el('span', '', srcMeta || '官方信源'));

      const linksBox = el('div', 'digest-source-links');
      const pdfLink = createSafeLink(dItem.pdf_url, 'PDF ↗', 'action-link');
      if (pdfLink) linksBox.appendChild(pdfLink);
      const extLink = createSafeLink(dItem.url, '原文 ↗', 'action-link');
      if (extLink) linksBox.appendChild(extLink);
      if (linksBox.childNodes.length > 0) foot.appendChild(linksBox);
      card.appendChild(foot);

      frag.appendChild(card);
    }
    dom.digestSourcesList.appendChild(frag);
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

  function renderDetailDrawerContent(item) {
    dom.drawerBadges.textContent = '';
    if (state.isBackstage && item.is_new) dom.drawerBadges.appendChild(el('span', 'new-badge', 'NEW'));
    dom.drawerBadges.appendChild(createTrackChip(item.track));
    if (item.level) dom.drawerBadges.appendChild(el('span', 'level-chip', item.level));
    if (item.track === 'industry') {
      for (const capTag of item.capital_tags || []) {
        dom.drawerBadges.appendChild(createCapitalTagChip(capTag));
      }
    }
    dom.drawerBadges.appendChild(
      el(
        'span',
        `relevance-chip relevance-chip--${item.relevance}`,
        item.relevance === 'core' ? '核心相关' : '关联动态',
      ),
    );
    dom.drawerBadges.appendChild(createStatusPill(item.status));
    const dwBadge = state.isBackstage ? createDownweightBadgeIfNeeded(item) : null;
    if (dwBadge) dom.drawerBadges.appendChild(dwBadge);

    dom.drawerTitle.textContent = item.title;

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

    dom.drawerBody.textContent = '';

    // 0. Interactive Feedback Panel inside Drawer (local backstage only)
    if (state.isBackstage) {
      const fbPanel = el('section', 'drawer-feedback-panel');
      const fbTop = el('div', 'drawer-feedback-top');
      fbTop.appendChild(el('span', 'drawer-feedback-label', '相关性反馈与降权校准'));
      fbTop.appendChild(createVoteButtons(item, { labeled: true }));
      fbPanel.appendChild(fbTop);

      if (item.is_downvoted) {
        fbPanel.appendChild(createReasonSelectorBar(item));
      }

      if (item.effective_downweight_reasons?.length > 0 || item.effective_weight_delta !== 0) {
        const scoreText = Number.isFinite(item.effective_score) ? `当前推荐分 ${item.effective_score}` : '';
        const deltaText = item.effective_weight_delta !== 0
          ? `（权重调整 ${item.effective_weight_delta > 0 ? '+' : ''}${item.effective_weight_delta}）`
          : '';
        const reasonText = item.effective_downweight_reasons?.length > 0
          ? ` · ${item.effective_downweight_reasons.join('；')}`
          : '';
        fbPanel.appendChild(el('div', 'drawer-weight-note', `${scoreText}${deltaText}${reasonText}`));
      }
      dom.drawerBody.appendChild(fbPanel);
    }

    // 1. Metadata grid
    const metaSec = el('section');
    metaSec.appendChild(el('h3', 'drawer-section-title', '基本信息'));
    const grid = el('div', 'meta-grid');
    const metaFields = state.isBackstage
      ? [
          { label: '发布日期', value: item.published_at || '—', mono: true },
          { label: '首次发现', value: formatDateTimeCST(item.first_seen), mono: true },
          { label: '最近核验', value: formatDateTimeCST(item.last_seen), mono: true },
          { label: '信息来源', value: item.source_name || item.source_id || '—', mono: false },
          { label: '归口 / 主责机构', value: item.org || '—', full: true },
        ]
      : [
          { label: '发布日期', value: item.published_at || '—', mono: true },
          { label: '信息来源', value: item.source_name || item.source_id || '—', mono: false },
          { label: '归口 / 主责机构', value: item.org || '—', full: true },
        ];
    if (state.isBackstage && item.project_key) {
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
  }

  function openDrawer(item, triggerEl = null) {
    if (state.prefsDrawerOpen) {
      state.prefsDrawerOpen = false;
      dom.prefsDrawer.classList.remove('is-open');
      dom.prefsDrawer.hidden = true;
    }

    state.activeDrawerItem = item;
    state.lastFocusedElement = triggerEl || document.activeElement;
    renderDetailDrawerContent(item);

    dom.drawerBackdrop.hidden = false;
    dom.detailDrawer.hidden = false;
    document.body.classList.add('drawer-open');
    requestAnimationFrame(() => {
      dom.drawerBackdrop.classList.add('is-open');
      dom.detailDrawer.classList.add('is-open');
      dom.drawerCloseBtn.focus();
    });
  }

  /* ---- Preferences & Downweighting Drawer ---- */

  function renderPrefsDrawerContent() {
    const profile = state.feedbackProfile;
    const votes = state.feedbackVotes || {};
    const voteEntries = Object.entries(votes).sort((a, b) =>
      String(b[1]?.voted_at || '').localeCompare(String(a[1]?.voted_at || '')),
    );

    dom.prefsModeBadge.textContent = state.isLocalServer
      ? '本地服务端 · config/feedback.json 实时持久化'
      : '静态托管 · localStorage 实时生效';

    dom.prefsDrawerBody.textContent = '';

    // 1. KPI summary boxes
    const downweightedSources = Object.entries(profile.source_weights || {}).filter(
      ([, w]) => w.weight_delta < 0,
    );
    const boostedSources = Object.entries(profile.source_weights || {}).filter(
      ([, w]) => w.weight_delta > 0,
    );
    const patterns = profile.downweighted_patterns || [];

    const kpiGrid = el('div', 'prefs-kpi-grid');
    const kpiBoxes = [
      { num: profile.stats.up_count, lbl: '👍 关注', cls: 'prefs-kpi-num--up' },
      { num: profile.stats.down_count, lbl: '👎 差评', cls: 'prefs-kpi-num--down' },
      { num: downweightedSources.length, lbl: '降权信源', cls: '' },
      { num: patterns.length, lbl: '负向规则', cls: '' },
    ];
    for (const box of kpiBoxes) {
      const card = el('div', 'prefs-kpi-box');
      card.appendChild(el('div', `prefs-kpi-num ${box.cls}`.trim(), String(box.num)));
      card.appendChild(el('div', 'prefs-kpi-lbl', box.lbl));
      kpiGrid.appendChild(card);
    }
    dom.prefsDrawerBody.appendChild(kpiGrid);

    // 2. Engine summary lines
    if (profile.summary_lines?.length > 0) {
      const sumSec = el('section');
      sumSec.appendChild(el('h3', 'drawer-section-title', '自适应规则摘要'));
      const ul = el('ul', 'prefs-summary-list');
      for (const line of profile.summary_lines) {
        ul.appendChild(el('li', '', line));
      }
      sumSec.appendChild(ul);
      dom.prefsDrawerBody.appendChild(sumSec);
    }

    // 3. Source weight adjustments
    const srcSec = el('section');
    srcSec.appendChild(el('h3', 'drawer-section-title', '信源权重调整'));
    const adjustedSources = [...downweightedSources, ...boostedSources].sort(
      (a, b) => a[1].weight_delta - b[1].weight_delta,
    );
    if (adjustedSources.length === 0) {
      srcSec.appendChild(
        el('p', 'prefs-empty-note', '暂无触发自动加/降权的信源（同一信源差评 ≥ 2 条且差评率 ≥ 40% 将自动降权）。'),
      );
    } else {
      const list = el('div', 'prefs-rule-list');
      for (const [sid, w] of adjustedSources) {
        const srcMeta = state.sources.find((s) => s.id === sid);
        const row = el('div', 'prefs-rule-row');
        row.appendChild(el('span', 'prefs-rule-name', srcMeta ? `${srcMeta.name} (${sid})` : sid));
        const deltaStr = `${w.weight_delta > 0 ? '+' : ''}${w.weight_delta} 分 · 👍${w.up} 👎${w.down}`;
        row.appendChild(
          el(
            'span',
            `prefs-rule-delta ${w.weight_delta < 0 ? 'prefs-rule-delta--neg' : 'prefs-rule-delta--pos'}`,
            deltaStr,
          ),
        );
        list.appendChild(row);
      }
      srcSec.appendChild(list);
    }
    dom.prefsDrawerBody.appendChild(srcSec);

    // 4. Downweighted keyword patterns & tag weights
    const patSec = el('section');
    patSec.appendChild(el('h3', 'drawer-section-title', '负向关键词特征与标签权重'));
    const tagEntries = Object.entries(profile.tag_weights || {}).filter(
      ([, tw]) => (tw?.weight_delta || 0) !== 0,
    );
    if (patterns.length === 0 && tagEntries.length === 0) {
      patSec.appendChild(
        el('p', 'prefs-empty-note', '暂无总结出的负向特征词（标为「偏花边水文/非关注领域」或多次差评相似标题后自动归纳，且永不误伤「人形机器人」「具身智能」「国标」等核心词）。'),
      );
    } else {
      const chips = el('div', 'chip-list');
      for (const p of patterns) {
        const chip = el('span', 'pattern-chip');
        chip.title = p.reason ? `触发原因：${p.reason}（差评 ${p.down_count} 次）` : `差评 ${p.down_count} 次`;
        chip.appendChild(el('span', '', p.pattern));
        chip.appendChild(el('span', 'pattern-chip-delta', `${p.weight_delta}`));
        chips.appendChild(chip);
      }
      for (const [tag, tw] of tagEntries) {
        const chip = el('span', `pattern-chip${tw.weight_delta > 0 ? ' pattern-chip--pos' : ''}`);
        chip.appendChild(el('span', '', `#${tag}`));
        chip.appendChild(
          el('span', 'pattern-chip-delta', `${tw.weight_delta > 0 ? '+' : ''}${tw.weight_delta}`),
        );
        chips.appendChild(chip);
      }
      patSec.appendChild(chips);
    }
    dom.prefsDrawerBody.appendChild(patSec);

    // 5. Sync & Export Tools (Static GitHub Pages <-> Local CLI)
    const syncSec = el('section');
    syncSec.appendChild(el('h3', 'drawer-section-title', '跨端偏好同步与导出'));
    const syncCard = el('div', 'prefs-sync-card');
    const syncDesc = el('p', 'prefs-sync-desc');
    syncDesc.append('在公开静态页点赞/差评会立即保存在本机浏览器并实时生效。可导出 ');
    syncDesc.appendChild(el('code', 'code-inline', 'feedback.json'));
    syncDesc.append(' 后在本地运行 ');
    syncDesc.appendChild(el('code', 'code-inline', 'python3 tracker.py feedback import feedback.json'));
    syncDesc.append('，或一键提交 GitHub Issue 同步到云端配置。');
    syncCard.appendChild(syncDesc);

    const syncActions = el('div', 'prefs-sync-actions');
    const feedbackNote = el('div', 'prefs-sync-feedback');
    feedbackNote.hidden = true;

    const exportBtn = el('button', 'btn btn-primary', '导出 feedback.json');
    exportBtn.type = 'button';
    exportBtn.addEventListener('click', () => {
      const payload = buildFeedbackExportPayload(state.feedbackVotes);
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' });
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = 'feedback.json';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      feedbackNote.hidden = false;
      feedbackNote.textContent = `已导出 feedback.json（含 ${Object.keys(payload.votes).length} 条反馈记录）`;
    });

    const ghUrl = safeExternalUrl(buildGitHubFeedbackSyncUrl(state.feedbackVotes, profile));
    if (ghUrl) {
      const ghLink = el('a', 'btn btn-secondary', '一键提交 GitHub 偏好同步 ↗');
      ghLink.href = ghUrl;
      ghLink.target = '_blank';
      ghLink.rel = 'noopener noreferrer';
      syncActions.appendChild(exportBtn);
      syncActions.appendChild(ghLink);
    } else {
      syncActions.appendChild(exportBtn);
    }

    const copyBtn = el('button', 'btn btn-secondary', '复制 JSON');
    copyBtn.type = 'button';
    copyBtn.addEventListener('click', async () => {
      try {
        const payload = buildFeedbackExportPayload(state.feedbackVotes);
        if (navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
          feedbackNote.hidden = false;
          feedbackNote.textContent = '已将 feedback.json 复制到剪贴板';
        }
      } catch {
        feedbackNote.hidden = false;
        feedbackNote.textContent = '剪贴板复制失败，请直接使用「导出 feedback.json」';
      }
    });
    syncActions.appendChild(copyBtn);

    syncCard.append(syncActions, feedbackNote);
    syncSec.appendChild(syncCard);
    dom.prefsDrawerBody.appendChild(syncSec);

    // 6. Recent voted items with quick undo
    const histSec = el('section');
    histSec.appendChild(el('h3', 'drawer-section-title', `近期标注记录（${voteEntries.length}）`));
    if (voteEntries.length === 0) {
      histSec.appendChild(
        el('p', 'prefs-empty-note', '尚未对任何条目点赞或差评。点击列表或详情页中的 👍 / 👎 即可开始训练偏好。'),
      );
    } else {
      const list = el('div', 'prefs-vote-list');
      for (const [key, rec] of voteEntries.slice(0, 30)) {
        const row = el('div', 'prefs-vote-row');
        const main = el('div', 'prefs-vote-main');
        main.appendChild(el('div', 'prefs-vote-title', `${rec.vote === 'up' ? '👍' : '👎'} ${rec.title || key}`));

        const meta = el('div', 'prefs-vote-meta');
        if (rec.track && TRACK_META[rec.track]) {
          meta.appendChild(createTrackChip(rec.track));
        }
        if (rec.reason) {
          meta.appendChild(el('span', 'pill pill--downvoted-tag', rec.reason));
        }
        if (rec.source_id) {
          meta.appendChild(el('span', 'mono-text', rec.source_id));
        }
        if (rec.voted_at) {
          meta.appendChild(el('span', 'mono-text', formatDateShort(rec.voted_at)));
        }
        main.appendChild(meta);

        const undoBtn = el('button', 'btn-link', '撤销');
        undoBtn.type = 'button';
        undoBtn.addEventListener('click', () => {
          submitFeedbackVote({ project_key: key, ...rec }, 'clear', '');
        });

        row.append(main, undoBtn);
        list.appendChild(row);
      }
      histSec.appendChild(list);
    }
    dom.prefsDrawerBody.appendChild(histSec);
  }

  function openPrefsDrawer(triggerEl = null) {
    if (state.activeDrawerItem) {
      state.activeDrawerItem = null;
      dom.detailDrawer.classList.remove('is-open');
      dom.detailDrawer.hidden = true;
    }

    state.prefsDrawerOpen = true;
    state.lastFocusedElement = triggerEl || document.activeElement;
    renderPrefsDrawerContent();

    dom.drawerBackdrop.hidden = false;
    dom.prefsDrawer.hidden = false;
    document.body.classList.add('drawer-open');
    requestAnimationFrame(() => {
      dom.drawerBackdrop.classList.add('is-open');
      dom.prefsDrawer.classList.add('is-open');
      dom.prefsCloseBtn.focus();
    });
  }

  function closeAllDrawers() {
    const anyOpen = Boolean(state.activeDrawerItem || state.prefsDrawerOpen || !dom.detailDrawer.hidden || !dom.prefsDrawer.hidden);
    if (!anyOpen) return;

    state.activeDrawerItem = null;
    state.prefsDrawerOpen = false;
    dom.drawerBackdrop.classList.remove('is-open');
    dom.detailDrawer.classList.remove('is-open');
    dom.prefsDrawer.classList.remove('is-open');
    document.body.classList.remove('drawer-open');

    setTimeout(() => {
      if (!state.activeDrawerItem && !state.prefsDrawerOpen) {
        dom.drawerBackdrop.hidden = true;
        dom.detailDrawer.hidden = true;
        dom.prefsDrawer.hidden = true;
      }
    }, 220);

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
    state.openReasonKey = null;
    populateSourceSelect();
    renderAll();
  }

  function resetFilters() {
    state.query = '';
    state.level = '';
    state.status = '';
    state.sourceId = '';
    state.onlyNew = false;
    state.hideDownvoted = false;
    state.visibleCount = PAGE_SIZE;

    dom.searchInput.value = '';
    dom.filterLevel.value = '';
    dom.filterStatus.value = '';
    dom.filterSource.value = '';
    renderNavTabs();
    renderRadarView();
  }

  // Masthead interactions
  dom.prefsPill.addEventListener('click', () => openPrefsDrawer(dom.prefsPill));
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
    if (state.activeTab === 'sources' || state.activeTab === 'digests') {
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

  dom.filterHideDownvoted.addEventListener('click', () => {
    state.hideDownvoted = !state.hideDownvoted;
    state.visibleCount = PAGE_SIZE;
    renderNavTabs();
    renderRadarView();
  });

  dom.resetFiltersBtn.addEventListener('click', resetFilters);

  // Load more
  dom.loadMoreBtn.addEventListener('click', () => {
    state.visibleCount += PAGE_SIZE;
    renderRadarView();
  });

  // Digest period & source-section toggles
  for (const pBtn of dom.digestPeriodButtons) {
    pBtn.addEventListener('click', () => {
      const target = pBtn.dataset.period;
      if (state.digestPeriod === target) return;
      state.digestPeriod = target;
      state.digestSectionFilter = 'all';
      renderDigestsView();
    });
  }

  for (const sTab of dom.digestSrcTabs) {
    sTab.addEventListener('click', () => {
      const target = sTab.dataset.digestSection;
      if (state.digestSectionFilter === target) return;
      state.digestSectionFilter = target;
      renderDigestsView();
    });
  }

  // Source status filter pills
  for (const pill of dom.sourceFilterPills) {
    pill.addEventListener('click', () => {
      state.sourceStatusFilter = pill.dataset.sourceStatus;
      renderSourcesView();
    });
  }

  // Drawer dismissal
  dom.drawerCloseBtn.addEventListener('click', closeAllDrawers);
  dom.prefsCloseBtn.addEventListener('click', closeAllDrawers);
  dom.drawerBackdrop.addEventListener('click', closeAllDrawers);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && (!dom.detailDrawer.hidden || !dom.prefsDrawer.hidden)) {
      e.preventDefault();
      closeAllDrawers();
      return;
    }
    if (
      e.key === '/' &&
      state.activeTab !== 'sources' &&
      state.activeTab !== 'digests' &&
      dom.detailDrawer.hidden &&
      dom.prefsDrawer.hidden &&
      !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)
    ) {
      e.preventDefault();
      dom.searchInput.focus();
    }
  });

  // Boot
  document.documentElement.dataset.mode = state.isBackstage ? 'local' : 'public';
  if (!state.isBackstage && dom.filterSort) {
    for (const val of ['recommended', 'first_seen']) {
      const opt = dom.filterSort.querySelector(`option[value="${val}"]`);
      if (opt) opt.remove();
    }
  }
  loadAllData();
  if (state.isBackstage) {
    probeLocalApi();
  }
}

if (typeof document !== 'undefined' && typeof window !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
  } else {
    initApp();
  }
}
