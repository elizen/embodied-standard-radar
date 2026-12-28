/* ==========================================================================
   Embodied AI & Robotics Radar — Production Frontend (ES Module)
   Gallery Pure / Obsidian Quiet · Dual-Cadence Home · Screening Room · Real Pro Auth
   Zero innerHTML · Zero backstage telemetry on public domain
   ========================================================================== */

export const TRACKS = [
  { id: 'all', label: '全部动态' },
  { id: 'committee', label: '标委会' },
  { id: 'standard', label: '标准追踪' },
  { id: 'policy', label: '政策法规' },
  { id: 'industry', label: '产业与资本' },
  { id: 'tech', label: '前沿技术' },
];

export const TRACK_SHORT = {
  committee: '标委会',
  standard: '标准',
  policy: '政策',
  industry: '产业',
  tech: '前沿',
};

export const STAGES = [
  { key: '拟立项', label: '拟立项', urgent: true },
  { key: '立项', label: '立项在研', urgent: false },
  { key: '正在审批', label: '报批审批', urgent: true },
  { key: '已发布', label: '已发布', urgent: false },
  { key: '即将实施', label: '即将实施', urgent: false },
  { key: '现行', label: '现行有效', urgent: false },
];

export const VIDEO_CATS = [
  { id: 'all', label: '全部精选' },
  { id: 'interview', label: '大佬访谈' },
  { id: 'demo', label: '真机与系统' },
  { id: 'talk', label: '前沿圆桌' },
];

export const REPORT_TABS = [
  { id: 'special', label: '深度专题' },
  { id: 'weekly', label: '周期周报' },
  { id: 'monthly', label: '月度复盘' },
  { id: 'theses', label: '路线分歧台账' },
];

export const STD_SUBVIEWS = [
  { id: 'lifecycle', label: '全生命周期' },
  { id: 'deadlines', label: '公示倒计时' },
  { id: 'coalitions', label: '起草单位图谱' },
  { id: 'committees', label: '归口与层级分布' },
];

/* --------------------------------------------------------------------------
   Pure Exported Helpers (Unit-tested in tests/test_ui.mjs)
   -------------------------------------------------------------------------- */

export function isLocalHostname(hostname) {
  if (!hostname || typeof hostname !== 'string') return false;
  const h = hostname.trim().toLowerCase();
  return h === 'localhost' || h === '127.0.0.1';
}

export function safeExternalUrl(raw) {
  if (typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  if (!trimmed || /[\u0000-\u001f\u007f\\]/.test(trimmed)) return null;
  try {
    const u = new URL(trimmed);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return null;
    if (u.username || u.password || u.href.includes('@') && u.origin.includes('@')) return null;
    if (/@/.test(trimmed.split('://')[1]?.split('/')[0] || '')) return null;
    return u.href;
  } catch {
    return null;
  }
}

export function parseYouTubeId(rawUrl) {
  if (typeof rawUrl !== 'string') return '';
  const m = rawUrl.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : '';
}

export function getYouTubeThumbUrl(vid, { isLocal = false, highRes = false } = {}) {
  const clean = String(vid || '').trim();
  if (!/^[A-Za-z0-9_-]{11}$/.test(clean)) return '';
  if (isLocal) {
    return `https://i.ytimg.com/vi/${clean}/${highRes ? 'maxresdefault' : 'mqdefault'}.jpg`;
  }
  return `/thumb/${clean}.jpg${highRes ? '?q=max' : ''}`;
}

export function formatDateShort(raw) {
  if (!raw) return '';
  const s = String(raw).trim();
  const iso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso && !s.includes('T')) {
    return `${iso[1]}-${iso[2].padStart(2, '0')}-${iso[3].padStart(2, '0')}`;
  }
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${cst.getUTCFullYear()}-${pad(cst.getUTCMonth() + 1)}-${pad(cst.getUTCDate())}`;
}

export function shortOrgName(name) {
  return String(name || '')
    .replace(/科技股份有限公司$/, '')
    .replace(/股份有限公司$/, '')
    .replace(/技术有限公司$/, '')
    .replace(/有限公司$/, '')
    .replace(/深圳市/, '')
    .replace(/^北京小米机器人/, '小米机器人')
    .replace(/北京机械工业自动化研究所/, '北自所')
    .replace(/中国电子技术标准化研究院/, '电子标准院')
    .replace(/人形机器人（上海）/, '上海人形中心')
    .replace(/北京人形机器人创新中心/, '北京人形中心')
    .replace(/上海人工智能研究院/, '上海AI研究院')
    .replace(/中国信息通信研究院/, '中国信通院')
    .replace(/中移（杭州）信息技术/, '中移杭州信息')
    .replace(/蚂蚁科技集团/, '蚂蚁集团');
}

export function computeItemTracks(it) {
  if (Array.isArray(it?.tracks) && it.tracks.length > 0) {
    return it.tracks.filter((t) => Boolean(TRACK_SHORT[t])).slice(0, 3);
  }
  const out = [];
  const add = (t) => {
    if (TRACK_SHORT[t] && !out.includes(t)) out.push(t);
  };
  add(it?.track);
  const hay = `${it?.title || ''} ${it?.summary || ''} ${it?.org || ''} ${(it?.tags || []).join(' ')}`;
  if (/标准体系|国标|行标|立项|报批|征求意见|GB\/|YD\/|SJ\/|\b(?:ISO|IEC)\b/.test(hay)) add('standard');
  if (/标委会|\bTC\d+\b|\bWG\d+\b|工作组|IEEE\s+RAS/.test(hay)) add('committee');
  if (/部委|工信部|市场监管|市监|发改委|行动方案|指导意见|政策|九部门|办公厅|通知/i.test(hay)) add('policy');
  if (/量产|融资|出货|产线|整机|本体|优必选|宇树|智元|Figure|1X|Tesla|Agility|Boston\s+Dynamics|企业|产业|商业化/i.test(hay)) add('industry');
  if (/世界模型|VLA|灵巧手|触觉|强化学习|论文|arXiv|Hugging\s+Face|World\s+Model|Manipulation|Humanoid|Physical\s+Intelligence|Dwarkesh/i.test(hay)) add('tech');
  return out.length ? out.slice(0, 3) : ['standard'];
}

export function normalizeItem(raw) {
  const it = raw && typeof raw === 'object' ? raw : {};
  const url = safeExternalUrl(it.url) || '';
  const vid = it.video_id || parseYouTubeId(url);
  const isVideo = it.media_type === 'video' || Boolean(vid) || it.level === '视频';
  const tracks = computeItemTracks(it);
  const effectiveDate = formatDateShort(it.published_at || it.first_seen || '');
  const status = String(it.status || '').trim();
  const videoCategory = it.video_category || (
    status === '真机与系统' ? 'demo' : (status === '前沿圆桌' ? 'talk' : 'interview')
  );
  return {
    ...it,
    id: String(it.id || it.project_key || url || it.title || ''),
    project_key: String(it.project_key || it.id || ''),
    title: String(it.title || '').trim(),
    summary: String(it.summary || '').trim(),
    url,
    track: String(it.track || tracks[0] || 'standard'),
    tracks,
    relevance: it.relevance === 'core' ? 'core' : 'related',
    status,
    effective_date: effectiveDate,
    media_type: isVideo ? 'video' : (it.media_type || (url.includes('mp.weixin.qq.com') ? 'wechat' : 'doc')),
    video_id: vid,
    video_category: videoCategory,
    drafting_orgs: Array.isArray(it.drafting_orgs) ? it.drafting_orgs : [],
    drafting_orgs_preview: Array.isArray(it.drafting_orgs_preview)
      ? it.drafting_orgs_preview
      : (Array.isArray(it.drafting_orgs) ? it.drafting_orgs.slice(0, 3) : []),
    drafting_orgs_count: Number.isFinite(Number(it.drafting_orgs_count))
      ? Number(it.drafting_orgs_count)
      : (Array.isArray(it.drafting_orgs) ? it.drafting_orgs.length : 0),
    events: Array.isArray(it.events) ? it.events : [],
  };
}

export function sanitizeEditorialLines(rawMd) {
  const lines = String(rawMd || '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const out = [];
  for (const line of lines) {
    if (/^#\s+/.test(line) || /^---+$/.test(line)) continue;
    if (/^(?:-\s*)?(?:\*\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|数据口径|覆盖信源)(?:\*\*)?\s*[:：]/.test(line)) continue;
    const clean = line
      .replace(/^>\s*/, '')
      .replace(/^#+\s*/, '')
      .replace(/^-\s+/, '')
      .replace(/\*\*([^*]+)\*\*/g, '$1')
      .replace(/\*([^*]+)\*/g, '$1')
      .replace(/`([^`]+)`/g, '$1')
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/（深度逐篇解读）|（含同期追溯补录[^）]*）/g, '')
      .replace(/\s*[|｜]\s*归档文件[:：][^|｜]+/g, '')
      .replace(/\s*[|｜]\s*查看原文\s*$/g, '')
      .trim();
    if (!clean || /^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(clean)) continue;
    const kind = line.startsWith('>') ? 'quote' : (/^#{2,3}\s+/.test(line) ? 'heading' : 'paragraph');
    out.push({ kind, text: clean });
  }
  return out;
}

function cleanInlineMd(raw) {
  return String(raw || '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/（深度逐篇解读）|（含同期追溯补录[^）]*）/g, '')
    .replace(/\s*[|｜]\s*归档文件[:：][^|｜]+/g, '')
    .replace(/\s*[|｜]\s*查看原文\s*$/g, '')
    .trim();
}

function isKitchenLine(line) {
  return /^(?:-\s*)?(?:\*\*)?(?:统计周期|全文归档|赛道分布|元数据|归档文件|数据口径|覆盖信源)(?:\*\*)?\s*[:：]/.test(line);
}

function truncateWithEllipsis(text, maxLen = 84) {
  const s = String(text || '').trim();
  if (s.length <= maxLen) return s;
  return `${s.slice(0, maxLen - 1).trimEnd()}…`;
}

function makeDossierDesc(entry) {
  return truncateWithEllipsis(entry.deck || entry.summary || '', 84);
}

function splitTableRow(line) {
  const inner = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return inner.split('|').map((c) => cleanInlineMd(c));
}

export function parseEditorialBlocks(rawMd) {
  const lines = String(rawMd || '').split(/\r?\n/);
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const trimmed = lines[i].trim();
    i += 1;
    if (!trimmed || /^#\s+/.test(trimmed) || /^---+$/.test(trimmed) || isKitchenLine(trimmed)) continue;

    // Markdown table block
    if (trimmed.startsWith('|') && trimmed.endsWith('|') && i < lines.length) {
      const sepLine = lines[i].trim();
      if (/^\|[\s:|-]+\|$/.test(sepLine)) {
        const headers = splitTableRow(trimmed);
        i += 1; // skip separator
        const rows = [];
        while (i < lines.length) {
          const rLine = lines[i].trim();
          if (!rLine.startsWith('|') || !rLine.endsWith('|')) break;
          rows.push(splitTableRow(rLine));
          i += 1;
        }
        if (headers.length > 0 && rows.length > 0) {
          blocks.push({ kind: 'table', headers, rows });
        }
        continue;
      }
    }

    // Headings (h2, h3, h4)
    const hm = trimmed.match(/^(#{2,4})\s+(.+)$/);
    if (hm) {
      const txt = cleanInlineMd(hm[2]);
      if (txt) blocks.push({ kind: 'heading', level: hm[1].length, text: txt });
      continue;
    }

    // Blockquote (group consecutive > lines)
    if (trimmed.startsWith('>')) {
      const qParts = [cleanInlineMd(trimmed.replace(/^>\s*/, ''))];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        qParts.push(cleanInlineMd(lines[i].trim().replace(/^>\s*/, '')));
        i += 1;
      }
      const qText = qParts.filter(Boolean).join(' ');
      if (qText) blocks.push({ kind: 'quote', text: qText });
      continue;
    }

    // Unordered or ordered list block
    if (/^(?:[-*+]|\d+[.)、])\s+/.test(trimmed)) {
      const ordered = /^\d+[.)、]\s+/.test(trimmed);
      const items = [];
      const firstClean = cleanInlineMd(trimmed.replace(/^(?:[-*+]|\d+[.)、])\s+/, ''));
      if (firstClean && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(firstClean)) {
        items.push(firstClean);
      }
      while (i < lines.length) {
        const nl = lines[i].trim();
        if (!nl || !/^(?:[-*+]|\d+[.)、])\s+/.test(nl)) break;
        if (isKitchenLine(nl)) { i += 1; continue; }
        const c = cleanInlineMd(nl.replace(/^(?:[-*+]|\d+[.)、])\s+/, ''));
        if (c && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(c)) items.push(c);
        i += 1;
      }
      if (items.length > 0) blocks.push({ kind: 'list', ordered, items });
      continue;
    }

    // Paragraph
    const pText = cleanInlineMd(trimmed);
    if (pText && !/^(?:核心事实|深度解读与洞[见察])[:：]?$/.test(pText)) {
      blocks.push({ kind: 'paragraph', text: pText });
    }
  }
  return blocks;
}

export function filterFeedItems(items, { track = 'all', relevance = 'core', query = '' } = {}) {
  const toks = String(query || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter((it) => {
    if (it.media_type === 'video') return false; // Videos live in dedicated Screening Room
    if (relevance === 'core' && it.relevance !== 'core') return false;
    if (track !== 'all' && !(it.tracks || [it.track]).includes(track)) return false;
    if (toks.length > 0) {
      const hay = [it.title, it.std_code, it.plan_code, it.org, it.source_name, it.summary]
        .join(' ')
        .toLowerCase();
      if (!toks.every((tk) => hay.includes(tk))) return false;
    }
    return true;
  });
}

export function daysUntilDeadline(deadlineStr, refDateStr) {
  const target = new Date(`${deadlineStr}T00:00:00+08:00`).getTime();
  const ref = new Date(`${refDateStr}T00:00:00+08:00`).getTime();
  if (Number.isNaN(target) || Number.isNaN(ref)) return 0;
  return Math.max(0, Math.round((target - ref) / 86400000));
}

function isFlashNewsItem(it) {
  const src = `${it.source_name || ''} ${it.title || ''}`;
  return /早报|Daily|快讯|短讯|速递/i.test(src) && it.track !== 'standard' && it.track !== 'policy';
}

/* --------------------------------------------------------------------------
   Browser App Runtime (Skipped cleanly under Node unit tests)
   -------------------------------------------------------------------------- */

function bootApp() {
  const isLocal = isLocalHostname(window.location.hostname);

  const state = {
    view: 'feed',
    theme: 'light',
    isLocal,
    isPro: isLocal,
    proExpiresAt: '',
    track: 'all',
    relevance: 'core',
    query: '',
    limit: 24,
    videoCat: 'all',
    videoLimit: 13,
    reportTab: 'special',
    reportKey: '',
    stdSub: 'lifecycle',
    stdStage: '',
    stdQuery: '',
    selectedOrg: '',
    selectedCommittee: '',
    items: [],
    videos: [],
    wireItems: [],
    bootCounts: null,
    frontpage: null,
    localEditorial: {},
    hasWeeklyDigest: false,
    fullArchiveLoaded: false,
    videosLoaded: false,
    digestsLoaded: false,
    sessionChecked: false,
    standardsSummary: null,
    publicDigests: { weekly: [], monthly: [], special: [], theses: [] },
    proStandards: null,
    proDigests: null,
    generatedAt: '',
  };

  let _fullArchivePromise = null;
  let _videosPromise = null;
  let _digestsPromise = null;
  let _sessionPromise = null;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  let toastTimer = null;
  function showToast(msg) {
    const node = document.getElementById('toast');
    if (!node) return;
    node.textContent = msg;
    node.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 2400);
  }

  function buildLocalStandardsPayload(items, refDate) {
    const stds = items.filter((it) => it.track === 'standard' && it.relevance === 'core');
    const stageCounts = {};
    for (const s of STAGES) stageCounts[s.key] = 0;
    const orgMap = new Map();
    const commMap = new Map();
    const lvMap = new Map();
    const deadlines = [];

    for (const it of stds) {
      if (stageCounts[it.status] !== undefined) stageCounts[it.status] += 1;
      if (it.level) lvMap.set(it.level, (lvMap.get(it.level) || 0) + 1);
      if (it.org) commMap.set(it.org, (commMap.get(it.org) || 0) + 1);
      for (const o of it.drafting_orgs) orgMap.set(o, (orgMap.get(o) || 0) + 1);
      const dm = String(it.summary || '').match(/截止\s*(\d{4}-\d{2}-\d{2})/);
      if (dm) {
        deadlines.push({
          id: it.id,
          title: it.title,
          code: it.plan_code || it.std_code || it.level || '标准',
          status: it.status,
          org: it.org || '',
          deadline: dm[1],
          days_left: daysUntilDeadline(dm[1], refDate),
          drafting_orgs_count: it.drafting_orgs_count,
          url: it.url,
          _item: it,
        });
      }
    }
    deadlines.sort((a, b) => a.days_left - b.days_left || a.deadline.localeCompare(b.deadline));
    return {
      total: stds.length,
      stage_counts: stageCounts,
      level_breakdown: [...lvMap.entries()].sort((a, b) => b[1] - a[1]).map(([level, count]) => ({ level, count })),
      deadlines,
      top_orgs: [...orgMap.entries()].sort((a, b) => b[1] - a[1]).slice(0, 20).map(([name, count]) => ({ name, count })),
      top_committees: [...commMap.entries()].sort((a, b) => b[1] - a[1]).slice(0, 15).map(([name, count]) => ({ name, count })),
      items: stds,
    };
  }

  function renderProseDOM(rawMd, maxBlocks) {
    const box = el('div', 'ed-prose');
    const blocks = parseEditorialBlocks(rawMd);
    const slice = maxBlocks ? blocks.slice(0, maxBlocks) : blocks;
    for (const b of slice) {
      if (b.kind === 'quote') {
        box.appendChild(el('blockquote', 'report-lead-quote', b.text));
      } else if (b.kind === 'heading') {
        const cls = b.level === 2 ? 'report-h2' : (b.level === 4 ? 'report-h4' : 'report-h3');
        const hEl = el(b.level === 2 ? 'h2' : (b.level === 4 ? 'h4' : 'h3'), cls, b.text);
        box.appendChild(hEl);
      } else if (b.kind === 'list') {
        const listEl = el(b.ordered ? 'ol' : 'ul', `ed-list${b.ordered ? ' is-ordered' : ''}`);
        for (const liText of b.items) listEl.appendChild(el('li', '', liText));
        box.appendChild(listEl);
      } else if (b.kind === 'table') {
        const wrap = el('div', 'ed-table-wrap');
        const tbl = el('table', 'ed-table');
        const thead = el('thead');
        const htr = el('tr');
        for (const h of b.headers) htr.appendChild(el('th', '', h));
        thead.appendChild(htr);
        tbl.appendChild(thead);
        const tbody = el('tbody');
        for (const row of b.rows) {
          const tr = el('tr');
          for (let ci = 0; ci < b.headers.length; ci += 1) {
            tr.appendChild(el('td', '', row[ci] ?? ''));
          }
          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        box.appendChild(wrap);
      } else {
        box.appendChild(el('p', 'report-preview-body', b.text));
      }
    }
    return box;
  }

  function buildLocalFrontpage() {
    const dig = state.publicDigests || { weekly: [], monthly: [], special: [], theses: [] };
    const specials = dig.special || [];
    const weekly = dig.weekly || [];
    const monthly = dig.monthly || [];
    const theses = dig.theses || [];
    const ed = state.localEditorial || {};
    const coverKey = String(ed.cover_key || '').trim();

    let coverEntry = null;
    let coverPeriod = 'special';
    if (coverKey) {
      for (const [pool, pName] of [[specials, 'special'], [weekly, 'weekly'], [monthly, 'monthly']]) {
        const found = pool.find((x) => x.key === coverKey);
        if (found) { coverEntry = found; coverPeriod = pName; break; }
      }
    }
    if (!coverEntry) {
      coverEntry = specials.find((x) => x.featured) || specials[0] || null;
      coverPeriod = 'special';
      if (!coverEntry && weekly[0]) { coverEntry = weekly[0]; coverPeriod = 'weekly'; }
    }

    const cover = coverEntry ? {
      period: coverPeriod,
      key: coverEntry.key || '',
      kicker: coverEntry.kicker || (coverPeriod === 'special' ? '深度专题 · 免费全文' : '周期周报 · 本期免费试读'),
      headline: coverEntry.headline || coverEntry.title || '',
      deck: coverEntry.deck || coverEntry.summary || '',
      date_range: coverEntry.date_range || '',
      reading_time_min: coverEntry.reading_time_min || 8,
      anchors: (coverEntry.anchors || []).slice(0, 5),
      free_full: !coverEntry.locked,
    } : null;

    const dossiers = [];
    if (weekly[0] && !(coverPeriod === 'weekly' && coverEntry?.key === weekly[0].key)) {
      dossiers.push({
        kind: 'report', target_tab: 'weekly', key: weekly[0].key || '',
        kicker: '周期周报 · 免费全文试读',
        title: weekly[0].headline || weekly[0].title || '',
        desc: makeDossierDesc(weekly[0]),
      });
    }
    if (monthly[0]) {
      dossiers.push({
        kind: 'report', target_tab: 'monthly', key: monthly[0].key || '',
        kicker: '月度深度复盘',
        title: monthly[0].headline || monthly[0].title || '',
        desc: makeDossierDesc(monthly[0]),
      });
    }
    if (theses.length > 0) {
      dossiers.push({
        kind: 'report', target_tab: 'theses', key: '',
        kicker: `长期路线分歧台账 · ${theses.length} 项核心命题`,
        title: '正反证据对照：跨期追踪具身行业真问题',
        desc: theses.slice(0, 3).map((t) => t.category || t.title).join(' / '),
      });
    } else if (state.standardsSummary?.total) {
      dossiers.push({
        kind: 'standards', target_tab: 'coalitions', key: '',
        kicker: `标准图谱 · ${state.standardsSummary.total} 项核心标准`,
        title: '起草单位与归口标委会全景分布',
        desc: '追踪国标、行标与国际标准六阶段生命周期及公示倒计时。',
      });
    }

    const wantedVid = String(ed.featured_video_id || '').trim();
    let fvRaw = wantedVid ? state.videos.find((v) => v.video_id === wantedVid) : null;
    if (!fvRaw) fvRaw = state.videos.find((v) => v.video_category === 'interview') || state.videos[0] || null;
    const featured_video = fvRaw ? {
      id: fvRaw.id || fvRaw.video_id,
      video_id: fvRaw.video_id,
      title: fvRaw.title,
      org: fvRaw.org || fvRaw.source_name || '',
      status: fvRaw.status || '大佬访谈',
      effective_date: fvRaw.effective_date || '',
      summary: fvRaw.summary || '',
      takeaway: String(ed.featured_video_takeaway || ''),
      url: fvRaw.url || '',
      tracks: fvRaw.tracks || ['tech'],
    } : null;

    const deadlines = (state.proStandards?.deadlines || state.standardsSummary?.sample_deadlines || []).slice(0, 3);
    const editor_notes = ed.editor_notes && typeof ed.editor_notes === 'object' ? ed.editor_notes : {};
    return { cover, dossiers: dossiers.slice(0, 3), deadlines, featured_video, editor_notes };
  }

  function jumpToReport(tab, key = '') {
    state.reportTab = tab || 'special';
    state.reportKey = key || '';
    switchView('reports');
  }

  function makeTagRow(tracks, mediaBadge, onAfterJump) {
    const row = el('div', 'tag-row');
    if (mediaBadge) row.appendChild(el('span', 'tag-chip is-media', mediaBadge));
    for (const tr of tracks) {
      const chip = el('button', 'tag-chip', TRACK_SHORT[tr] || tr);
      chip.type = 'button';
      chip.title = `进入「${TRACKS.find((x) => x.id === tr)?.label || tr}」`;
      chip.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if (onAfterJump) onAfterJump();
        state.track = tr;
        state.limit = 24;
        switchView('feed');
      });
      row.appendChild(chip);
    }
    return row;
  }

  function buildSoftGate(kicker, title, desc, blurredNodes) {
    const zone = el('div', 'gated-zone');
    const blur = el('div', 'gated-preview-blur');
    blur.setAttribute('aria-hidden', 'true');
    for (const n of blurredNodes) blur.appendChild(n);
    zone.appendChild(blur);

    const wrap = el('div', 'gate-overlay-wrap');
    const card = el('div', 'gate-card');
    card.appendChild(el('div', 'gate-kicker', kicker));
    card.appendChild(el('h3', 'gate-title', title));
    card.appendChild(el('p', 'gate-desc', desc));

    const acts = el('div', 'gate-actions');
    const pBtn = el('button', 'gate-primary', '输入订阅码解锁 Pro');
    pBtn.type = 'button';
    pBtn.addEventListener('click', openSubModal);
    const sBtn = el('button', 'gate-secondary', '查看订阅权益');
    sBtn.type = 'button';
    sBtn.addEventListener('click', openSubModal);
    acts.appendChild(pBtn);
    acts.appendChild(sBtn);
    card.appendChild(acts);

    wrap.appendChild(card);
    zone.appendChild(wrap);
    return zone;
  }

  function makeYouTubeThumbImg(vid, altText, lazy) {
    const img = document.createElement('img');
    img.src = getYouTubeThumbUrl(vid, { isLocal: state.isLocal, highRes: !lazy });
    img.alt = altText;
    img.decoding = 'async';
    if (lazy) img.loading = 'lazy';
    img.addEventListener('error', () => {
      if (!img.dataset.fb) {
        img.dataset.fb = '1';
        img.src = state.isLocal
          ? `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`
          : `/thumb/${vid}.jpg`;
        if (state.isLocal) img.style.transform = 'scale(1.18)';
      }
    });
    return img;
  }

  /* ------------------------------------------------------------------------
     VIEW 1: HOME MAGAZINE FRONT PAGE + DUAL-CADENCE LIVE STREAM
     ------------------------------------------------------------------------ */
  function renderFeed(canvas) {
    const fp = state.frontpage || (state.fullArchiveLoaded ? buildLocalFrontpage() : null);
    const edNotes = fp?.editor_notes || {};

    if (fp && (fp.cover || fp.featured_video || (fp.deadlines && fp.deadlines.length))) {
      // BAND 1: Editorial Front Page Grid (Cover Story + Deadlines + Featured Video)
      const fpGrid = el('section', 'frontpage-grid');

      const coverCol = el('article', 'fp-cover');
      if (fp.cover) {
        const metaRow = el('div', 'fp-kicker-row');
        metaRow.appendChild(el('span', 'fp-kicker', fp.cover.kicker || '深度专题'));
        const metaBits = [
          fp.cover.free_full ? '免费全文' : 'Pro 会员',
          fp.cover.reading_time_min ? `约 ${fp.cover.reading_time_min} 分钟阅读` : '',
          fp.cover.date_range || '',
        ].filter(Boolean);
        metaRow.appendChild(el('span', 'fp-kicker-meta', metaBits.join(' · ')));
        coverCol.appendChild(metaRow);

        const h1 = el('h1', 'fp-title', fp.cover.headline);
        h1.addEventListener('click', () => jumpToReport(fp.cover.period || 'special', fp.cover.key));
        coverCol.appendChild(h1);

        if (fp.cover.deck) {
          coverCol.appendChild(el('p', 'fp-deck', fp.cover.deck));
        }
        if (Array.isArray(fp.cover.anchors) && fp.cover.anchors.length > 0) {
          const aRow = el('div', 'fp-anchors');
          for (const a of fp.cover.anchors) aRow.appendChild(el('span', 'fp-anchor-chip', a));
          coverCol.appendChild(aRow);
        }
        const acts = el('div', 'fp-actions');
        const mainCta = el('button', 'fp-cta-primary', '阅读封面专题全文 →');
        mainCta.type = 'button';
        mainCta.addEventListener('click', () => jumpToReport(fp.cover.period || 'special', fp.cover.key));
        acts.appendChild(mainCta);

        const secCta = el('button', 'text-btn is-muted', '本周周报试读 →');
        secCta.type = 'button';
        secCta.addEventListener('click', () => jumpToReport('weekly'));
        acts.appendChild(secCta);
        coverCol.appendChild(acts);
      } else {
        coverCol.appendChild(el('div', 'hero-eyebrow', 'EMBODIED AI & STANDARDS · 公开动态免费开放'));
        coverCol.appendChild(el('h1', 'fp-title', '具身智能与标准动态'));
        coverCol.appendChild(el('p', 'fp-deck', '持续追踪标委会、国家与行业标准、部委政策、头部本体企业与前沿研究。'));
      }
      fpGrid.appendChild(coverCol);

      const aside = el('aside', 'fp-aside');
      if (Array.isArray(fp.deadlines) && fp.deadlines.length > 0) {
        const dlBox = el('div', 'fp-deadlines');
        const dlHead = el('div', 'fp-aside-head');
        dlHead.appendChild(el('span', 'fp-aside-title', '正在公示 · 截止倒计时'));
        const dlAll = el('button', 'text-btn is-muted', '全部 →');
        dlAll.type = 'button';
        dlAll.addEventListener('click', () => { state.stdSub = 'deadlines'; switchView('standards'); });
        dlHead.appendChild(dlAll);
        dlBox.appendChild(dlHead);

        for (const d of fp.deadlines.slice(0, 3)) {
          const row = el('button', 'fp-dl-row');
          row.type = 'button';
          row.appendChild(el('span', `fp-dl-days${d.days_left <= 10 ? ' is-urgent' : ''}`, `剩 ${d.days_left} 天`));
          const body = el('div', 'fp-dl-body');
          body.appendChild(el('div', 'fp-dl-title', d.title));
          const sub = [d.code, d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ''].filter(Boolean).join(' · ');
          body.appendChild(el('div', 'fp-dl-meta', sub));
          row.appendChild(body);
          row.addEventListener('click', () => {
            const found = (state.proStandards?.items || state.items).find((x) => x.id === d.id);
            if (found) openItemSheet(found);
            else if (safeExternalUrl(d.url)) window.open(d.url, '_blank', 'noopener,noreferrer');
          });
          dlBox.appendChild(row);
        }
        aside.appendChild(dlBox);
      }

      if (fp.featured_video && fp.featured_video.video_id) {
        const fv = fp.featured_video;
        const vBox = el('article', 'fp-video');
        const thumb = el('div', 'fp-video-thumb');
        thumb.appendChild(makeYouTubeThumbImg(fv.video_id, fv.title, false));
        const veil = el('div', 'vf-play-veil');
        const pb = el('div', 'fp-play-btn');
        pb.appendChild(el('span', 'vg-mini-tri'));
        veil.appendChild(pb);
        veil.appendChild(el('span', 'vf-corner-tag', `${fv.status || '精选访谈'} · ${fv.org || ''}`));
        thumb.appendChild(veil);
        vBox.appendChild(thumb);
        vBox.appendChild(el('div', 'fp-video-title', fv.title));
        if (fv.takeaway) {
          vBox.appendChild(el('p', 'fp-video-takeaway', fv.takeaway));
        } else if (fv.summary) {
          vBox.appendChild(el('p', 'fp-video-takeaway', fv.summary));
        }
        vBox.addEventListener('click', () => {
          const full = state.videos.find((x) => x.video_id === fv.video_id) || normalizeItem(fv);
          openVideoSheet(full);
        });
        aside.appendChild(vBox);
      }
      fpGrid.appendChild(aside);
      canvas.appendChild(fpGrid);

      // BAND 2: 3-Column Editorial Dossier Strip
      if (Array.isArray(fp.dossiers) && fp.dossiers.length > 0) {
        const dStrip = el('section', 'fp-dossiers');
        for (const card of fp.dossiers.slice(0, 3)) {
          const btn = el('button', 'fp-dossier-card');
          btn.type = 'button';
          btn.appendChild(el('div', 'fp-d-kicker', card.kicker || '深度栏目'));
          btn.appendChild(el('div', 'fp-d-title', card.title || ''));
          if (card.desc) btn.appendChild(el('p', 'fp-d-desc', card.desc));
          btn.appendChild(el('span', 'fp-d-arrow', '进入阅读 →'));
          btn.addEventListener('click', () => {
            if (card.kind === 'standards') {
              state.stdSub = card.target_tab || 'coalitions';
              switchView('standards');
            } else {
              jumpToReport(card.target_tab || 'weekly', card.key || '');
            }
          });
          dStrip.appendChild(btn);
        }
        canvas.appendChild(dStrip);
      }
    } else {
      const hero = el('section', 'hero');
      hero.appendChild(el('div', 'hero-eyebrow', 'EMBODIED AI & STANDARDS · 公开动态免费开放'));
      hero.appendChild(el('h1', 'hero-h1', '具身智能与标准动态'));
      hero.appendChild(el('p', 'hero-lead', '持续追踪标委会、国家与行业标准、部委政策、头部本体企业与前沿研究。所有公开动态均可免费浏览与检索；完整标准库图谱与往期深度研报向订阅会员开放。'));
      canvas.appendChild(hero);
    }

    // BAND 3: Live Intelligence Stream
    const streamHead = el('div', 'stream-head');
    streamHead.appendChild(el('h2', 'stream-title', '实时动态流'));
    streamHead.appendChild(el('span', 'stream-sub', '公开信息持续收录 · 点击标签交叉筛选'));
    canvas.appendChild(streamHead);

    const docPool = state.items.filter((it) => it.media_type !== 'video' && (state.relevance === 'core' ? it.relevance === 'core' : true));
    const bc = !state.fullArchiveLoaded ? state.bootCounts : null;
    const strip = el('div', 'track-strip');
    const tabs = el('div', 'track-tabs');
    for (const t of TRACKS) {
      const cnt = bc
        ? (t.id === 'all'
          ? (state.relevance === 'core' ? bc.core_docs : bc.all_docs)
          : ((state.relevance === 'core' ? bc.core_tracks : bc.all_tracks)?.[t.id] ?? 0))
        : (t.id === 'all' ? docPool.length : docPool.filter((x) => x.tracks.includes(t.id)).length);
      const btn = el('button', `track-tab${state.track === t.id ? ' is-active' : ''}`);
      btn.type = 'button';
      btn.appendChild(document.createTextNode(t.label));
      btn.appendChild(el('span', '', String(cnt)));
      btn.addEventListener('click', () => {
        state.track = t.id;
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
      tabs.appendChild(btn);
    }
    strip.appendChild(tabs);

    const ctrls = el('div', 'feed-controls');
    const inp = el('input', 'inline-search');
    inp.type = 'search';
    inp.placeholder = '筛选当前列表…';
    inp.value = state.query;
    inp.addEventListener('input', (e) => {
      state.query = e.target.value;
      state.limit = 24;
      paintMainRows();
      if (!state.fullArchiveLoaded && state.query.trim()) {
        ensureFullArchive().then(() => { if (state.view === 'feed') paintMainRows(); });
      }
    });
    ctrls.appendChild(inp);

    const rel = el('div', 'rel-toggle');
    [['core', '核心'], ['all', '全部']].forEach(([val, lbl]) => {
      const b = el('button', `rel-opt${state.relevance === val ? ' is-active' : ''}`, lbl);
      b.type = 'button';
      b.addEventListener('click', () => {
        state.relevance = val;
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded && val === 'all') {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
      rel.appendChild(b);
    });
    ctrls.appendChild(rel);
    strip.appendChild(ctrls);
    canvas.appendChild(strip);

    // Prepare Right Rail Wire: real X/Weibo dispatches (if synced) + high-frequency daily flashes
    const flashFallbacks = state.items
      .filter((it) => it.media_type !== 'video' && isFlashNewsItem(it))
      .slice(0, 6);
    const hasRealWire = state.wireItems.length > 0;
    const wireCardsData = hasRealWire ? state.wireItems : flashFallbacks;

    const dual = el('div', `dual-grid${wireCardsData.length === 0 ? ' is-single' : ''}`);
    const mainCol = el('section', 'dual-main');
    const listBox = el('div', 'clean-list');
    listBox.id = 'home-feed-list';
    mainCol.appendChild(listBox);
    const moreWrap = el('div', 'load-more-wrap');
    moreWrap.id = 'home-more-wrap';
    mainCol.appendChild(moreWrap);
    dual.appendChild(mainCol);

    if (wireCardsData.length > 0) {
      const rail = el('aside', 'dual-rail');
      const block = el('div');
      const head = el('div', 'rail-block-head');
      head.appendChild(el('span', 'rail-block-title', hasRealWire ? '一手快讯 · X / 微博' : '高频速递'));
      head.appendChild(el('span', 'rail-block-sub', hasRealWire ? '业内大脑实时发声' : '不冲刷左侧主线'));
      block.appendChild(head);

      const filteredWire = state.track === 'all'
        ? wireCardsData
        : wireCardsData.filter((w) => (w.tracks || [w.track]).includes(state.track));
      const shownWire = (filteredWire.length ? filteredWire : wireCardsData).slice(0, 8);

      for (const w of shownWire) {
        const card = el('div', 'wire-item');
        const hd = el('div', 'wire-head');
        const aw = el('div', 'wire-author-wrap');
        const authorName = w.author_name || w.source_name || w.org || '速递';
        const initials = /^[\u4e00-\u9fff]/.test(authorName)
          ? authorName.slice(0, 1)
          : authorName.slice(0, 2).toUpperCase();
        aw.appendChild(el('span', 'wire-avatar', initials));
        aw.appendChild(el('span', 'wire-name', authorName));
        if (w.author_handle) aw.appendChild(el('span', 'wire-handle', w.author_handle));
        hd.appendChild(aw);
        hd.appendChild(el('span', 'wire-time', formatDateShort(w.published_at || w.effective_date || '').slice(5)));
        card.appendChild(hd);
        card.appendChild(el('p', 'wire-text', w.text || w.title || ''));
        card.appendChild(makeTagRow(w.tracks || [w.track || 'industry']));
        card.addEventListener('click', () => {
          if (w.id && w.title) openItemSheet(w);
          else openWireSheet(w);
        });
        block.appendChild(card);
      }
      rail.appendChild(block);
      dual.appendChild(rail);
    }

    canvas.appendChild(dual);

    function paintMainRows() {
      const box = document.getElementById('home-feed-list');
      const mw = document.getElementById('home-more-wrap');
      if (!box) return;
      box.replaceChildren();
      mw.replaceChildren();

      const flashIds = hasRealWire ? new Set() : new Set(flashFallbacks.map((x) => x.id));
      const filtered = filterFeedItems(state.items, {
        track: state.track,
        relevance: state.relevance,
        query: state.query,
      }).filter((it) => state.track !== 'all' || !flashIds.has(it.id));

      for (const it of filtered.slice(0, state.limit)) {
        const row = el('div', 'clean-row');
        row.appendChild(el('span', 'row-date', it.effective_date || '—'));

        const main = el('div');
        const t = el('div', 'row-title');
        if (it.std_code || it.plan_code) t.appendChild(el('span', 'row-code', it.std_code || it.plan_code));
        t.appendChild(document.createTextNode(it.title));
        main.appendChild(t);
        const noteText = edNotes[it.project_key] || edNotes[it.id] || '';
        if (noteText) {
          main.appendChild(el('div', 'row-ed-note', noteText));
        } else if (it.summary) {
          main.appendChild(el('div', 'row-sub', it.summary));
        }
        main.appendChild(makeTagRow(it.tracks, it.media_type === 'wechat' ? '公众号' : null));
        row.appendChild(main);

        const end = el('div', 'row-end');
        const isUrg = it.status === '拟立项' || it.status === '正在审批';
        if (it.status) end.appendChild(el('span', `row-end-status${isUrg ? ' is-urgent' : ''}`, it.status));
        end.appendChild(document.createTextNode(it.org || it.source_name || ''));
        row.appendChild(end);

        row.addEventListener('click', () => openItemSheet(it));
        box.appendChild(row);
      }

      if (filtered.length > state.limit) {
        const btn = el('button', 'text-btn is-muted', `载入更多（剩余 ${filtered.length - state.limit} 条）`);
        btn.type = 'button';
        btn.addEventListener('click', () => { state.limit += 30; paintMainRows(); });
        mw.appendChild(btn);
      } else if (!state.fullArchiveLoaded) {
        const totalHint = state.bootCounts
          ? ((state.relevance === 'core' ? state.bootCounts.core_tracks?.[state.track] : state.bootCounts.all_tracks?.[state.track])
            ?? (state.relevance === 'core' ? state.bootCounts.core_docs : state.bootCounts.all_docs))
          : 0;
        if (totalHint > filtered.length) {
          const btn = el('button', 'text-btn is-muted', `载入全部动态（共 ${totalHint} 条）`);
          btn.type = 'button';
          btn.addEventListener('click', () => {
            btn.textContent = '载入中…';
            ensureFullArchive().then(() => { state.limit += 30; if (state.view === 'feed') paintMainRows(); });
          });
          mw.appendChild(btn);
        }
      }
    }
    paintMainRows();
  }

  /* ------------------------------------------------------------------------
     VIEW 2: DEDICATED INTERVIEWS & VIDEOS SCREENING ROOM
     ------------------------------------------------------------------------ */
  function renderVideos(canvas) {
    const hero = el('section', 'hero');
    hero.style.marginBottom = '28px';
    hero.appendChild(el('div', 'hero-eyebrow', 'CONVERSATIONS & SCREENINGS · 聚焦 AI 与机器人领军人物访谈'));
    hero.appendChild(el('h1', 'hero-h1', '访谈与视频'));
    hero.appendChild(el('p', 'hero-lead', '持续收录全球人工智能、具身智能与机器人核心创始人、科学家的长程深度访谈及里程碑真机演示。点击封面即可站内直接播放。'));
    canvas.appendChild(hero);

    const strip = el('div', 'track-strip');
    const tabs = el('div', 'track-tabs');
    for (const c of VIDEO_CATS) {
      const cnt = c.id === 'all' ? state.videos.length : state.videos.filter((v) => v.video_category === c.id).length;
      const b = el('button', `track-tab${state.videoCat === c.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.appendChild(document.createTextNode(c.label));
      b.appendChild(el('span', '', String(cnt)));
      b.addEventListener('click', () => {
        state.videoCat = c.id;
        state.videoLimit = 13;
        renderView();
      });
      tabs.appendChild(b);
    }
    strip.appendChild(tabs);
    canvas.appendChild(strip);

    const pool = state.videoCat === 'all'
      ? state.videos
      : state.videos.filter((v) => v.video_category === state.videoCat);

    if (pool.length === 0) {
      canvas.appendChild(el('div', 'loading-state', '暂无该分类视频记录。'));
      return;
    }

    // Prioritize top interview as featured lead when on 'all'
    const lead = state.videoCat === 'all'
      ? (pool.find((v) => v.video_category === 'interview') || pool[0])
      : pool[0];
    const rest = pool.filter((v) => v.id !== lead.id);

    const feat = el('section', 'video-featured');
    const playerBox = el('div', 'vf-player-box');
    playerBox.appendChild(makeYouTubeThumbImg(lead.video_id, lead.title, false));
    const veil = el('div', 'vf-play-veil');
    const pbtn = el('div', 'vf-play-btn');
    pbtn.appendChild(el('span', 'vf-play-tri'));
    veil.appendChild(pbtn);
    veil.appendChild(el('span', 'vf-corner-tag', `${lead.status || '精选视频'} · ${lead.org || lead.source_name}`));
    playerBox.appendChild(veil);
    playerBox.addEventListener('click', () => {
      playerBox.replaceChildren();
      const iframe = document.createElement('iframe');
      iframe.src = `https://www.youtube-nocookie.com/embed/${lead.video_id}?autoplay=1&rel=0`;
      iframe.title = lead.title;
      iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
      iframe.allowFullscreen = true;
      playerBox.appendChild(iframe);
    });
    feat.appendChild(playerBox);

    const info = el('div');
    info.appendChild(el('div', 'vf-kicker', `FEATURED · ${lead.org || lead.source_name} · ${lead.effective_date}`));
    info.appendChild(el('h2', 'vf-title', lead.title));
    if (lead.summary) info.appendChild(el('p', 'vf-summary', lead.summary));
    info.appendChild(makeTagRow(lead.tracks));

    const acts = el('div', 'vf-actions');
    const bPlay = el('button', 'text-btn', '展开放映室详情 →');
    bPlay.type = 'button';
    bPlay.addEventListener('click', () => openVideoSheet(lead));
    acts.appendChild(bPlay);
    if (lead.url) {
      const aYt = el('a', 'text-btn is-muted', 'YouTube 原片 ↗');
      aYt.href = lead.url;
      aYt.target = '_blank';
      aYt.rel = 'noopener noreferrer';
      aYt.style.textDecoration = 'none';
      acts.appendChild(aYt);
    }
    info.appendChild(acts);
    feat.appendChild(info);
    canvas.appendChild(feat);

    const grid = el('section', 'video-grid');
    for (const v of rest.slice(0, state.videoLimit - 1)) {
      const card = el('article', 'vg-card');
      const thumb = el('div', 'vg-thumb');
      thumb.appendChild(makeYouTubeThumbImg(v.video_id, v.title, true));
      const tv = el('div', 'vg-thumb-veil');
      const mp = el('span', 'vg-mini-play');
      mp.appendChild(el('span', 'vg-mini-tri'));
      tv.appendChild(mp);
      tv.appendChild(el('span', 'vg-cat-pill', v.status || '视频'));
      thumb.appendChild(tv);
      card.appendChild(thumb);

      card.appendChild(el('div', 'vg-meta', `${v.org || v.source_name} · ${v.effective_date}`));
      card.appendChild(el('h3', 'vg-title', v.title));
      if (v.summary) card.appendChild(el('p', 'vg-desc', v.summary));
      card.appendChild(makeTagRow(v.tracks));
      card.addEventListener('click', () => openVideoSheet(v));
      grid.appendChild(card);
    }
    canvas.appendChild(grid);

    if (rest.length > state.videoLimit - 1) {
      const mw = el('div', 'load-more-wrap');
      const btn = el('button', 'text-btn is-muted', `载入更多视频（剩余 ${rest.length - (state.videoLimit - 1)} 条）`);
      btn.type = 'button';
      btn.addEventListener('click', () => { state.videoLimit += 12; renderView(); });
      mw.appendChild(btn);
      canvas.appendChild(mw);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 3: DEEP REPORTS (Special Dossiers + Weekly + Monthly + Thesis Bank)
     ------------------------------------------------------------------------ */
  function renderReports(canvas) {
    const digSrc = (state.isPro && state.proDigests) ? state.proDigests : state.publicDigests;
    const specials = digSrc.special || state.publicDigests.special || [];
    const weekly = digSrc.weekly || [];
    const monthly = digSrc.monthly || [];
    const theses = digSrc.theses || state.publicDigests.theses || [];

    // Do NOT overwrite requested reportTab while digests.json is still loading!
    if (!state.digestsLoaded && specials.length === 0 && weekly.length === 0 && monthly.length === 0) {
      canvas.appendChild(el('div', 'loading-state', '深度研报载入中…'));
      return;
    }

    // Default cleanly to weekly only after data loaded and requested tab is genuinely empty
    let activeTab = state.reportTab;
    if (activeTab === 'special' && specials.length === 0) activeTab = 'weekly';
    if (activeTab === 'theses' && theses.length === 0) activeTab = 'weekly';
    if (state.digestsLoaded) state.reportTab = activeTab;

    const hero = el('section', 'hero');
    hero.style.marginBottom = '26px';
    hero.appendChild(el('div', 'hero-eyebrow', state.isPro ? 'PRO · 全部专题、周报、月报与路线分歧台账' : 'EDITORIAL DESK · 封面专题与最新周报完整免费开放'));
    hero.appendChild(el('h1', 'hero-h1', '深度研报与专题'));
    hero.appendChild(el('p', 'hero-lead', '把一手访谈逐字稿、论文消融实验、标准正文条款与产业工程约束交叉缝合，沉淀为可复核的深度判断与长期分歧台账。'));
    canvas.appendChild(hero);

    const subNav = el('div', 'sub-nav');
    const tabCounts = {
      special: specials.length,
      weekly: weekly.length,
      monthly: monthly.length,
      theses: theses.length,
    };
    for (const rt of REPORT_TABS) {
      if (tabCounts[rt.id] === 0 && rt.id !== 'weekly') continue;
      const b = el('button', `sub-tab${activeTab === rt.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.appendChild(document.createTextNode(rt.label));
      if (tabCounts[rt.id] > 0) b.appendChild(el('span', '', String(tabCounts[rt.id])));
      b.addEventListener('click', () => {
        state.reportTab = rt.id;
        state.reportKey = '';
        const u = new URL(window.location.href);
        u.searchParams.set('view', 'reports');
        u.searchParams.set('tab', rt.id);
        u.searchParams.delete('key');
        window.history.replaceState(null, '', u.toString());
        renderView();
      });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);

    const renderSingleReport = (rep, badgeText, forceFull) => {
      const sec = el('article', 'ed-report-article');
      const head = el('header', 'ed-report-header');
      if (badgeText) head.appendChild(el('div', 'trial-badge', badgeText));
      const meta = [rep.kicker || (rep.period === 'special' ? '深度专题' : rep.period), rep.date_range, rep.reading_time_min ? `约 ${rep.reading_time_min} 分钟阅读` : ''].filter(Boolean).join(' · ');
      head.appendChild(el('div', 'ed-num', meta));
      head.appendChild(el('h2', 'ed-report-h1', rep.headline || rep.title || '深度研报'));
      if (rep.deck && rep.deck !== rep.summary) head.appendChild(el('p', 'ed-report-deck', rep.deck));
      if (Array.isArray(rep.anchors) && rep.anchors.length > 0) {
        const aRow = el('div', 'fp-anchors');
        for (const a of rep.anchors) aRow.appendChild(el('span', 'fp-anchor-chip', a));
        head.appendChild(aRow);
      }
      sec.appendChild(head);

      const isLocked = !forceFull && !state.isPro && Boolean(rep.locked);
      if (isLocked) {
        const prevText = rep.preview_markdown || rep.summary || '';
        sec.appendChild(renderProseDOM(prevText, 4));
        const blurBox = el('div');
        blurBox.appendChild(el('p', 'report-preview-body', '本月核心政策与标准体系推进脉络分析、重点起草单位阵营对照、以及跨国际标委会演进节奏评估……'));
        blurBox.appendChild(el('p', 'report-preview-body', '完整版包含逐项标准落地时间窗推演、头部本体企业产线合规门槛对照表以及下月重点监测清单。'));
        sec.appendChild(buildSoftGate(
          'PRO ARCHIVE · 月度研报与往期周报',
          '订阅解锁全部月度深度复盘与往期归档',
          '订阅 Pro 即可阅读全部月度深度复盘、往期周报归档，以及完整标准全生命周期库与起草图谱。',
          [blurBox],
        ));
      } else {
        sec.appendChild(renderProseDOM(rep.markdown || rep.summary || ''));
      }
      return sec;
    };

    if (activeTab === 'special') {
      const target = (state.reportKey && specials.find((s) => s.key === state.reportKey)) || specials[0];
      if (!target) {
        canvas.appendChild(el('div', 'loading-state', '深度专题载入中…'));
        return;
      }
      canvas.appendChild(renderSingleReport(target, target.locked && !state.isPro ? '' : '免费全文 · 创刊专题', !target.locked));
      if (specials.length > 1) {
        const more = el('section', 'ed-section');
        const r = el('div');
        r.appendChild(el('div', 'ed-num', '更多专题'));
        r.appendChild(el('h2', 'ed-title', '专题档案'));
        more.appendChild(r);
        const list = el('div', 'clean-list');
        for (const sp of specials.filter((x) => x.key !== target.key)) {
          const row = el('div', 'clean-row');
          row.appendChild(el('span', 'row-date', sp.date_range || '—'));
          const m = el('div');
          m.appendChild(el('div', 'row-title', sp.headline || sp.title));
          if (sp.deck) m.appendChild(el('div', 'row-sub', sp.deck));
          row.appendChild(m);
          row.appendChild(el('span', 'row-end', sp.locked && !state.isPro ? 'Pro' : '免费'));
          row.addEventListener('click', () => jumpToReport('special', sp.key));
          list.appendChild(row);
        }
        more.appendChild(list);
        canvas.appendChild(more);
      }
      return;
    }

    if (activeTab === 'weekly') {
      const target = (state.reportKey && weekly.find((w) => w.key === state.reportKey)) || weekly[0];
      if (!target) {
        canvas.appendChild(el('div', 'loading-state', '暂无周报记录。'));
        return;
      }
      const isLatest = weekly[0]?.key === target.key;
      canvas.appendChild(renderSingleReport(target, isLatest ? '本期免费试读 · 完整全文' : '', isLatest));
      if (weekly.length > 1) {
        const more = el('section', 'ed-section');
        const r = el('div');
        r.appendChild(el('div', 'ed-num', '往期周报'));
        r.appendChild(el('h2', 'ed-title', '周报归档'));
        more.appendChild(r);
        const list = el('div', 'clean-list');
        for (const w of weekly) {
          if (w.key === target.key) continue;
          const row = el('div', 'clean-row');
          row.appendChild(el('span', 'row-date', w.key));
          const m = el('div');
          m.appendChild(el('div', 'row-title', w.headline || w.title));
          if (w.deck) m.appendChild(el('div', 'row-sub', w.deck));
          row.appendChild(m);
          row.appendChild(el('span', 'row-end', w.locked && !state.isPro ? 'Pro' : '试读'));
          row.addEventListener('click', () => jumpToReport('weekly', w.key));
          list.appendChild(row);
        }
        more.appendChild(list);
        canvas.appendChild(more);
      }
      return;
    }

    if (activeTab === 'monthly') {
      if (monthly.length === 0) {
        canvas.appendChild(el('div', 'loading-state', '暂无月度复盘记录。'));
        return;
      }
      const target = (state.reportKey && monthly.find((m) => m.key === state.reportKey)) || monthly[0];
      canvas.appendChild(renderSingleReport(target, state.isPro ? 'PRO · 月度全文' : '', state.isPro));
      return;
    }

    // Theses & Debates Bank (cross-period evidence ledger)
    const grid = el('div', 'thesis-grid');
    for (const th of theses) {
      const card = el('article', 'thesis-card');
      const top = el('div', 'thesis-top');
      top.appendChild(el('span', 'thesis-cat', th.category || '行业命题'));
      top.appendChild(el('span', 'thesis-conf', `置信度：${th.confidence || '中等'}`));
      card.appendChild(top);
      card.appendChild(el('h2', 'thesis-title', th.title));
      if (th.core_question) card.appendChild(el('p', 'thesis-q', th.core_question));
      if (th.verdict) {
        const vb = el('div', 'thesis-verdict');
        vb.appendChild(el('span', 'thesis-v-label', '当前判断'));
        vb.appendChild(el('p', 'thesis-v-text', th.verdict));
        card.appendChild(vb);
      }

      const cols = el('div', 'thesis-cols');
      const proCol = el('div', 'thesis-ev-col');
      proCol.appendChild(el('div', 'thesis-ev-head is-pro', '支持依据'));
      for (const ev of th.pro_evidence || []) {
        const item = el('div', 'thesis-ev-item');
        item.appendChild(el('div', 'thesis-ev-claim', ev.claim));
        const metaTxt = [ev.source, ev.date].filter(Boolean).join(' · ');
        const href = safeExternalUrl(ev.url);
        if (href && metaTxt) {
          const a = el('a', 'thesis-ev-src', `${metaTxt} ↗`);
          a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
          item.appendChild(a);
        } else if (metaTxt) {
          item.appendChild(el('div', 'thesis-ev-src', metaTxt));
        }
        proCol.appendChild(item);
      }
      cols.appendChild(proCol);

      const conCol = el('div', 'thesis-ev-col');
      conCol.appendChild(el('div', 'thesis-ev-head is-con', '反方证据与制约'));
      for (const ev of th.counter_evidence || []) {
        const item = el('div', 'thesis-ev-item');
        item.appendChild(el('div', 'thesis-ev-claim', ev.claim));
        const metaTxt = [ev.source, ev.date].filter(Boolean).join(' · ');
        const href = safeExternalUrl(ev.url);
        if (href && metaTxt) {
          const a = el('a', 'thesis-ev-src', `${metaTxt} ↗`);
          a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer';
          item.appendChild(a);
        } else if (metaTxt) {
          item.appendChild(el('div', 'thesis-ev-src', metaTxt));
        }
        conCol.appendChild(item);
      }
      cols.appendChild(conCol);
      card.appendChild(cols);

      if ((th.open_questions || []).length > 0 || (th.watch_metrics || []).length > 0) {
        const foot = el('div', 'thesis-foot');
        if ((th.watch_metrics || []).length > 0) {
          const wm = el('div');
          wm.appendChild(el('span', 'thesis-foot-k', '观察指标：'));
          wm.appendChild(document.createTextNode(th.watch_metrics.join('；')));
          foot.appendChild(wm);
        }
        if ((th.related_standards || []).length > 0) {
          const rs = el('div', 'fp-anchors');
          for (const st of th.related_standards) rs.appendChild(el('span', 'fp-anchor-chip', st));
          foot.appendChild(rs);
        }
        card.appendChild(foot);
      }
      grid.appendChild(card);
    }
    canvas.appendChild(grid);
  }

  /* ------------------------------------------------------------------------
     VIEW 4: CONSOLIDATED STANDARDS LIBRARY & ATLASES (Pro Gated on Public)
     ------------------------------------------------------------------------ */
  function renderStandards(canvas) {
    const pro = state.isPro ? state.proStandards : null;
    const pubSum = state.standardsSummary;
    const totalCount = pro?.total ?? pubSum?.total ?? 0;
    const dlCount = pro?.deadlines?.length ?? pubSum?.open_deadlines_count ?? 0;
    const stageCounts = pro?.stage_counts ?? pubSum?.stage_counts ?? {};
    const levelBreakdown = pro?.level_breakdown ?? pubSum?.level_breakdown ?? [];

    const hero = el('section', 'hero');
    hero.style.marginBottom = '30px';
    hero.appendChild(el('div', 'hero-eyebrow', state.isPro ? `PRO · 已收录 ${totalCount} 项核心标准` : `PRO MODULE · 标准全生命周期追踪与多维图谱`));
    hero.appendChild(el('h1', 'hero-h1', '标准库与标准图谱'));
    hero.appendChild(el('p', 'hero-lead', '整合六阶段立法管线、正在倒计时的公示窗口、核心起草单位权力图谱与归口标委会分布，为标准起草与合规决策提供结构化视图。'));
    canvas.appendChild(hero);

    const subNav = el('div', 'sub-nav');
    const counts = {
      lifecycle: totalCount,
      deadlines: dlCount,
      coalitions: pro ? pro.top_orgs.length : '',
      committees: pro ? pro.top_committees.length : '',
    };
    for (const st of STD_SUBVIEWS) {
      const b = el('button', `sub-tab${state.stdSub === st.id ? ' is-active' : ''}`);
      b.type = 'button';
      b.appendChild(document.createTextNode(st.label));
      if (counts[st.id] !== '') b.appendChild(el('span', '', String(counts[st.id])));
      b.addEventListener('click', () => { state.stdSub = st.id; renderView(); });
      subNav.appendChild(b);
    }
    canvas.appendChild(subNav);

    const makeStdRow = (it) => {
      const row = el('div', 'clean-row');
      const isUrg = it.status === '拟立项' || it.status === '正在审批';
      row.appendChild(el('span', `row-lead-col${isUrg ? ' is-urgent' : ''}`, it.status || '标准'));
      const main = el('div');
      const t = el('div', 'row-title');
      if (it.std_code || it.plan_code) t.appendChild(el('span', 'row-code', it.std_code || it.plan_code));
      t.appendChild(document.createTextNode(it.title));
      main.appendChild(t);
      const subParts = [it.org, it.drafting_orgs_count ? `${it.drafting_orgs_count} 家起草单位` : null, it.summary].filter(Boolean);
      main.appendChild(el('div', 'row-sub', subParts.join(' · ')));
      row.appendChild(main);
      row.appendChild(el('span', 'row-end', formatDateShort(it.published_at || it.effective_date || '')));
      row.addEventListener('click', () => {
        const full = state.items.find((x) => x.id === it.id) || normalizeItem(it);
        openItemSheet(pro ? (pro.items.find((x) => x.id === it.id) || full) : full);
      });
      return row;
    };

    const makeLockedDummyRows = (count, kind) => {
      const wrap = el('div', 'clean-list');
      for (let i = 0; i < count; i += 1) {
        if (kind === 'bar') {
          const r = el('div', 'coalition-row');
          r.appendChild(el('span', 'c-idx', String(i + 4).padStart(2, '0')));
          r.appendChild(el('span', 'c-name', '核心标准参编机构示例名称'));
          const tr = el('span', 'c-track');
          const fl = el('div', 'c-fill');
          fl.style.width = `${68 - i * 8}%`;
          tr.appendChild(fl);
          r.appendChild(tr);
          r.appendChild(el('span', 'c-cnt', `${48 - i * 5} 项`));
          wrap.appendChild(r);
        } else {
          const r = el('div', 'clean-row');
          r.appendChild(el('span', 'row-lead-col', '正在审批'));
          const m = el('div');
          m.appendChild(el('div', 'row-title', '具身智能与人形机器人关键技术规范（订阅解锁完整标准条目）'));
          m.appendChild(el('div', 'row-sub', '归口全国机器人标准化技术委员会 · 完整起草单位与历次节点记录'));
          r.appendChild(m);
          r.appendChild(el('span', 'row-end', '2026-12'));
          wrap.appendChild(r);
        }
      }
      return [wrap];
    };

    if (state.stdSub === 'lifecycle') {
      const ruler = el('section', 'pipe-ruler');
      const track = el('div', 'pipe-track');
      const tot = Math.max(totalCount, 1);
      for (const s of STAGES) {
        const cnt = stageCounts[s.key] || 0;
        const seg = el('div', `pipe-seg${s.key === '拟立项' ? ' is-urgent' : (s.key === '正在审批' ? ' is-focus' : '')}`);
        seg.style.width = `${Math.max(3, (cnt / tot) * 100)}%`;
        track.appendChild(seg);
      }
      ruler.appendChild(track);
      const leg = el('div', 'pipe-legend');
      for (const s of STAGES) {
        const cnt = stageCounts[s.key] || 0;
        const node = el('button', `pipe-node${s.key === '拟立项' ? ' is-urgent' : ''}${state.stdStage === s.key ? ' is-active' : ''}`);
        node.type = 'button';
        node.appendChild(el('div', 'pipe-n', String(cnt)));
        node.appendChild(el('div', 'pipe-l', s.label));
        node.addEventListener('click', () => {
          if (!pro) { openSubModal(); return; }
          state.stdStage = state.stdStage === s.key ? '' : s.key;
          renderView();
        });
        leg.appendChild(node);
      }
      ruler.appendChild(leg);
      canvas.appendChild(ruler);

      if (pro) {
        const bar = el('div', 'track-strip');
        const inp = el('input', 'inline-search');
        inp.style.width = '340px';
        inp.type = 'search';
        inp.placeholder = '按标准号、计划号、起草单位或关键词深度检索…';
        inp.value = state.stdQuery;
        inp.addEventListener('input', (e) => { state.stdQuery = e.target.value; paintProStds(); });
        bar.appendChild(inp);
        if (state.stdStage) {
          const clr = el('button', 'text-btn is-muted', `已筛选：${state.stdStage}（点击清除）`);
          clr.type = 'button';
          clr.addEventListener('click', () => { state.stdStage = ''; renderView(); });
          bar.appendChild(clr);
        }
        canvas.appendChild(bar);
        const list = el('div', 'clean-list');
        list.id = 'pro-std-list';
        canvas.appendChild(list);

        function paintProStds() {
          const box = document.getElementById('pro-std-list');
          if (!box) return;
          box.replaceChildren();
          const toks = state.stdQuery.trim().toLowerCase().split(/\s+/).filter(Boolean);
          const filtered = pro.items.filter((it) => {
            if (state.stdStage && it.status !== state.stdStage) return false;
            if (toks.length > 0) {
              const hay = [it.title, it.std_code, it.plan_code, it.org, it.summary, ...(it.drafting_orgs || [])].join(' ').toLowerCase();
              if (!toks.every((tk) => hay.includes(tk))) return false;
            }
            return true;
          });
          for (const it of filtered.slice(0, 60)) box.appendChild(makeStdRow(it));
        }
        paintProStds();
      } else {
        const samples = pubSum?.sample_standards || [];
        const openList = el('div', 'clean-list');
        for (const it of samples) openList.appendChild(makeStdRow(it));
        canvas.appendChild(openList);
        canvas.appendChild(buildSoftGate(
          `PRO STANDARDS LIBRARY · 其余 ${Math.max(0, totalCount - samples.length)} 项`,
          '订阅 Pro，解锁全量标准库与多维图谱',
          '解锁六阶段深度筛选、全部公示截止倒计时、起草单位权力图谱与归口标委会反查。',
          makeLockedDummyRows(4, 'row'),
        ));
      }
      return;
    }

    if (state.stdSub === 'deadlines') {
      const dlRows = pro ? pro.deadlines : (pubSum?.sample_deadlines || []);
      const list = el('div', 'clean-list');
      for (const d of dlRows) {
        const row = el('div', 'clean-row');
        row.appendChild(el('span', `row-lead-col${d.days_left <= 10 ? ' is-urgent' : ''}`, `剩 ${d.days_left} 天`));
        const main = el('div');
        main.appendChild(el('div', 'row-title', d.title));
        main.appendChild(el('div', 'row-sub', `${d.status} · ${d.org}${d.drafting_orgs_count ? ` · ${d.drafting_orgs_count} 家起草单位` : ''}`));
        row.appendChild(main);
        row.appendChild(el('span', 'row-end', `${d.code} · 止 ${d.deadline}`));
        row.addEventListener('click', () => {
          const found = (pro?.items || state.items).find((x) => x.id === d.id);
          if (found) openItemSheet(found);
        });
        list.appendChild(row);
      }
      canvas.appendChild(list);
      if (!pro && dlCount > dlRows.length) {
        canvas.appendChild(buildSoftGate(
          `OPEN PUBLICITY · 其余 ${dlCount - dlRows.length} 项公示倒计时`,
          '订阅 Pro，第一时间掌握全部公示截止窗口',
          '汇总国标委拟立项与工信部报批公示，按最近截止日倒序排列，附全部起草单位与原文入口。',
          makeLockedDummyRows(4, 'row'),
        ));
      }
      return;
    }

    if (state.stdSub === 'coalitions') {
      const orgs = pro ? pro.top_orgs : (pubSum?.top_orgs_preview || []);
      const maxC = orgs[0]?.count || 1;
      const sec = el('section', 'ed-section');
      sec.style.borderTop = '0';
      sec.style.paddingTop = '8px';
      const r = el('div');
      r.appendChild(el('div', 'ed-num', pro ? `TOP ${orgs.length} · 点击反查` : 'TOP 3 试看'));
      r.appendChild(el('h2', 'ed-title', '核心起草单位图谱'));
      r.appendChild(el('p', 'ed-desc', '基于核心标准官方起草名单实时统计，反映研究机构、整机厂与供应链的实际参编活跃度。'));
      sec.appendChild(r);

      const col = el('div');
      const list = el('div', 'clean-list');
      orgs.forEach((o, i) => {
        const row = el('button', `coalition-row${state.selectedOrg === o.name ? ' is-active' : ''}`);
        row.type = 'button';
        row.title = o.name;
        row.appendChild(el('span', 'c-idx', String(i + 1).padStart(2, '0')));
        row.appendChild(el('span', 'c-name', shortOrgName(o.name)));
        const tr = el('span', 'c-track');
        const fl = el('div', 'c-fill');
        fl.style.width = `${Math.round((o.count / maxC) * 100)}%`;
        tr.appendChild(fl);
        row.appendChild(tr);
        row.appendChild(el('span', 'c-cnt', `${o.count} 项`));
        row.addEventListener('click', () => {
          if (!pro) { openSubModal(); return; }
          state.selectedOrg = state.selectedOrg === o.name ? '' : o.name;
          renderView();
        });
        list.appendChild(row);
      });
      col.appendChild(list);
      if (!pro) {
        col.appendChild(buildSoftGate(
          'PRO ATLAS · 完整起草图谱',
          '解锁完整起草单位图谱与参编标准反查',
          '查看完整机构排行，点击任意企业或院所即刻拉出其参编的全部国标、行标及当前状态。',
          makeLockedDummyRows(4, 'bar'),
        ));
      }
      sec.appendChild(col);
      canvas.appendChild(sec);

      if (pro && state.selectedOrg) {
        const matches = pro.items.filter((it) => (it.drafting_orgs || []).includes(state.selectedOrg));
        const secM = el('section', 'ed-section');
        const rM = el('div');
        rM.appendChild(el('div', 'ed-num', `${matches.length} 项参编标准`));
        rM.appendChild(el('h2', 'ed-title', shortOrgName(state.selectedOrg)));
        rM.appendChild(el('p', 'ed-desc', state.selectedOrg));
        secM.appendChild(rM);
        const lM = el('div', 'clean-list');
        for (const it of matches.slice(0, 40)) lM.appendChild(makeStdRow(it));
        secM.appendChild(lM);
        canvas.appendChild(secM);
      }
      return;
    }

    // Committees & Level Breakdown
    const totLv = Math.max(totalCount, 1);
    if (levelBreakdown.length > 0) {
      const splitBar = el('div', 'level-split-bar');
      const splitMeta = el('div', 'level-split-meta');
      levelBreakdown.forEach((lv, i) => {
        const seg = el('div', `level-split-seg${i === 1 ? ' is-mid' : (i >= 2 ? ' is-low' : '')}`);
        seg.style.width = `${Math.max(2, (lv.count / totLv) * 100)}%`;
        splitBar.appendChild(seg);
        splitMeta.appendChild(el('span', '', `${lv.level} ${lv.count} 项 (${Math.round((lv.count / totLv) * 100)}%)`));
      });
      canvas.appendChild(splitBar);
      canvas.appendChild(splitMeta);
    }

    const comms = pro ? pro.top_committees : (pubSum?.top_committees_preview || []);
    const maxK = comms[0]?.count || 1;
    const sec = el('section', 'ed-section');
    const r = el('div');
    r.appendChild(el('div', 'ed-num', pro ? `TOP ${comms.length} · 归口分布` : 'TOP 3 试看'));
    r.appendChild(el('h2', 'ed-title', '归口标委会与主管机构'));
    r.appendChild(el('p', 'ed-desc', '按标准归口标委会与发布主管单位聚合，直观呈现国标委、机械联、工信部人形机器人标委会等归口格局。'));
    sec.appendChild(r);

    const col = el('div');
    const list = el('div', 'clean-list');
    comms.forEach((c, i) => {
      const row = el('button', `coalition-row${state.selectedCommittee === c.name ? ' is-active' : ''}`);
      row.type = 'button';
      row.title = c.name;
      row.appendChild(el('span', 'c-idx', String(i + 1).padStart(2, '0')));
      row.appendChild(el('span', 'c-name', c.name));
      const tr = el('span', 'c-track');
      const fl = el('div', 'c-fill');
      fl.style.width = `${Math.round((c.count / maxK) * 100)}%`;
      tr.appendChild(fl);
      row.appendChild(tr);
      row.appendChild(el('span', 'c-cnt', `${c.count} 项`));
      row.addEventListener('click', () => {
        if (!pro) { openSubModal(); return; }
        state.selectedCommittee = state.selectedCommittee === c.name ? '' : c.name;
        renderView();
      });
      list.appendChild(row);
    });
    col.appendChild(list);
    if (!pro) {
      col.appendChild(buildSoftGate(
        'PRO ATLAS · 归口标委会分布',
        '解锁完整归口图谱与标委会标准清单',
        '查看各标委会管辖标准数量与在研分布，点击即可展开对应归口标准明细。',
        makeLockedDummyRows(4, 'bar'),
      ));
    }
    sec.appendChild(col);
    canvas.appendChild(sec);

    if (pro && state.selectedCommittee) {
      const matches = pro.items.filter((it) => it.org === state.selectedCommittee);
      const secM = el('section', 'ed-section');
      const rM = el('div');
      rM.appendChild(el('div', 'ed-num', `${matches.length} 项归口标准`));
      rM.appendChild(el('h2', 'ed-title', state.selectedCommittee));
      secM.appendChild(rM);
      const lM = el('div', 'clean-list');
      for (const it of matches.slice(0, 40)) lM.appendChild(makeStdRow(it));
      secM.appendChild(lM);
      canvas.appendChild(secM);
    }
  }

  /* ------------------------------------------------------------------------
     VIEW 5: AI INTERFACE (Roadmap / TBD)
     ------------------------------------------------------------------------ */
  function renderAgent(canvas) {
    const hero = el('section', 'hero');
    hero.appendChild(el('div', 'hero-eyebrow', 'ROADMAP · AI-NATIVE DATA INTERFACE'));
    hero.appendChild(el('h1', 'hero-h1', 'AI 接口'));
    hero.appendChild(el('p', 'hero-lead', '面向 Claude、Gemini、Cursor 与外部研究 Agent 的结构化标准知识协议正在持续打磨中。'));
    canvas.appendChild(hero);

    const card = el('section', 'tbd-surface');
    card.appendChild(el('div', 'tbd-pill', 'STATUS · 筹备中 · 开放方式待定'));
    card.appendChild(el('h2', 'tbd-title', '正在打磨更高信噪比的机器可读协议'));
    card.appendChild(el('p', 'tbd-copy', '我们希望未来外部 AI 读取本站时，拿到的不只是原始新闻列表，而是带明确语义、生命周期关联与引用出处的标准事实层。目前数据结构、更新粒度与授权方案仍在持续优化，暂未对外开放。'));

    const rm = el('div', 'tbd-roadmap');
    [
      { k: '01 / SCHEMA', t: '标准知识图谱结构化', d: '完善国标、行标、国际标与起草单位之间的实体关联与变更记录。' },
      { k: '02 / PROTOCOL', t: 'llms.txt 与 Markdown 规范', d: '探索适合 Deep Research 与本地知识库的低噪音直读格式。' },
      { k: '03 / ACCESS', t: '开放策略待定', d: '待数据质量与调用形态验证成熟后，公布正式接入方式。' },
    ].forEach((s) => {
      const box = el('div');
      box.appendChild(el('div', 'tbd-step-k', s.k));
      box.appendChild(el('div', 'tbd-step-t', s.t));
      box.appendChild(el('div', 'tbd-step-d', s.d));
      rm.appendChild(box);
    });
    card.appendChild(rm);
    canvas.appendChild(card);
  }

  /* ------------------------------------------------------------------------
     DRAWERS, COMMAND PALETTE & REAL PRO AUTH MODAL
     ------------------------------------------------------------------------ */
  function openItemSheet(rawIt) {
    const it = state.isPro && state.proStandards
      ? (state.proStandards.items.find((x) => x.id === rawIt.id) || rawIt)
      : rawIt;

    document.getElementById('sheet-meta').textContent = `${TRACK_SHORT[it.track] || it.track} · ${it.effective_date || '—'}`;
    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();
    body.appendChild(el('h2', 'sh-title', it.title));
    body.appendChild(makeTagRow(it.tracks || [it.track], null, closeSheet));

    const meta = el('div', 'sh-meta-grid');
    if (it.std_code) meta.appendChild(el('span', '', `标准号 ${it.std_code}`));
    if (it.plan_code) meta.appendChild(el('span', '', `计划号 ${it.plan_code}`));
    if (it.status) meta.appendChild(el('span', '', it.status));
    if (it.org) meta.appendChild(el('span', '', it.org));
    body.appendChild(meta);

    if (it.summary) {
      const b = el('div', 'sh-block');
      b.appendChild(el('div', 'sh-block-k', '公开摘要'));
      b.appendChild(el('p', 'sh-copy', it.summary));
      body.appendChild(b);
    }

    const hasDepth = it.drafting_orgs_count > 0 || (it.events_count || it.events.length) > 1;
    if (hasDepth) {
      if (state.isPro) {
        if (it.events.length > 0) {
          const b = el('div', 'sh-block');
          b.appendChild(el('div', 'sh-block-k', `生命周期时间轴 (${it.events.length})`));
          b.appendChild(el('p', 'sh-copy', it.events.map((e) => `${e.date || '—'}   ${e.type || '节点'} · ${e.source_name || ''}`).join('\n')));
          body.appendChild(b);
        }
        if (it.drafting_orgs.length > 0) {
          const b = el('div', 'sh-block');
          b.appendChild(el('div', 'sh-block-k', `主要起草单位 (${it.drafting_orgs.length} 家)`));
          const wrap = el('div', 'sh-orgs');
          for (const o of it.drafting_orgs.slice(0, 36)) wrap.appendChild(el('span', '', o));
          if (it.drafting_orgs.length > 36) wrap.appendChild(el('span', '', `等共 ${it.drafting_orgs.length} 家`));
          b.appendChild(wrap);
          body.appendChild(b);
        }
      } else {
        const b = el('div', 'sh-block');
        b.appendChild(el('div', 'sh-block-k', '标准深度档案 · PRO'));
        if (it.drafting_orgs_preview.length > 0) {
          b.appendChild(el('p', 'sh-copy', `牵头/参与起草：${it.drafting_orgs_preview.join('、')} 等共 ${it.drafting_orgs_count} 家单位。`));
        }
        const note = el('div', 'sh-locked-note');
        note.appendChild(el('span', '', '订阅 Pro 解锁完整起草单位名单与历次生命周期节点'));
        const uBtn = el('button', 'text-btn', '解锁 →');
        uBtn.type = 'button';
        uBtn.addEventListener('click', () => { closeSheet(); openSubModal(); });
        note.appendChild(uBtn);
        b.appendChild(note);
        body.appendChild(b);
      }
    }

    if (it.url) {
      const a = el('a', 'sh-ext', '前往官方原文 ↗');
      a.href = it.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      body.appendChild(a);
    }

    // Localhost-only private editorial feedback buttons (never rendered on public domain)
    if (state.isLocal && it.project_key) {
      const fbBar = el('div', 'local-fb-bar');
      fbBar.appendChild(el('span', '', '本机偏好校准：'));
      const curVote = it.feedback?.vote || '';
      const upBtn = el('button', `fb-btn${curVote === 'up' ? ' is-active' : ''}`, '👍 重点关注');
      upBtn.type = 'button';
      const dnBtn = el('button', `fb-btn${curVote === 'down' ? ' is-active' : ''}`, '👎 降权/不看');
      dnBtn.type = 'button';
      const sendVote = async (vote) => {
        const nextVote = curVote === vote ? 'clear' : vote;
        try {
          const resp = await fetch('/api/feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ project_key: it.project_key, vote: nextVote, reason: nextVote === 'down' ? '非关注领域' : '' }),
          });
          if (resp.ok) {
            showToast(nextVote === 'clear' ? '已清除偏好标记' : (nextVote === 'up' ? '已标记为重点关注' : '已记录降权反馈'));
            closeSheet();
          }
        } catch {
          showToast('本机反馈接口暂不可用');
        }
      };
      upBtn.addEventListener('click', () => sendVote('up'));
      dnBtn.addEventListener('click', () => sendVote('down'));
      fbBar.appendChild(upBtn);
      fbBar.appendChild(dnBtn);
      body.appendChild(fbBar);
    }

    showSheet();
  }

  function openVideoSheet(v) {
    document.getElementById('sheet-meta').textContent = `${v.org || v.source_name} · ${v.effective_date}`;
    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();

    if (v.video_id) {
      const embedWrap = el('div', 'theater-embed');
      const iframe = document.createElement('iframe');
      iframe.src = `https://www.youtube-nocookie.com/embed/${v.video_id}?autoplay=1&rel=0`;
      iframe.title = v.title;
      iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
      iframe.allowFullscreen = true;
      embedWrap.appendChild(iframe);
      body.appendChild(embedWrap);
    }

    body.appendChild(el('h2', 'sh-title', v.title));
    body.appendChild(makeTagRow(v.tracks, v.status || '视频', closeSheet));
    if (v.summary) {
      const b = el('div', 'sh-block');
      b.appendChild(el('div', 'sh-block-k', '内容简介'));
      b.appendChild(el('p', 'sh-copy', v.summary));
      body.appendChild(b);
    }
    if (v.url) {
      const ext = el('a', 'sh-ext', '前往 YouTube 原视频 ↗');
      ext.href = v.url;
      ext.target = '_blank';
      ext.rel = 'noopener noreferrer';
      body.appendChild(ext);
    }
    showSheet();
  }

  function openWireSheet(w) {
    document.getElementById('sheet-meta').textContent = `${w.author_handle || '快讯'} · ${formatDateShort(w.published_at || '')}`;
    const body = document.getElementById('sheet-scroll');
    body.replaceChildren();
    body.appendChild(el('h2', 'sh-title', w.author_name || '一手快讯'));
    body.appendChild(makeTagRow(w.tracks || ['tech'], null, closeSheet));
    const b = el('div', 'sh-block');
    b.appendChild(el('p', 'sh-copy', w.text || ''));
    body.appendChild(b);
    const href = safeExternalUrl(w.url);
    if (href) {
      const ext = el('a', 'sh-ext', '查看原帖 ↗');
      ext.href = href;
      ext.target = '_blank';
      ext.rel = 'noopener noreferrer';
      body.appendChild(ext);
    }
    showSheet();
  }

  function showSheet() {
    document.getElementById('sheet-overlay').hidden = false;
    const sh = document.getElementById('reading-sheet');
    sh.setAttribute('aria-hidden', 'false');
    requestAnimationFrame(() => sh.classList.add('is-open'));
  }

  function closeSheet() {
    const sh = document.getElementById('reading-sheet');
    sh.classList.remove('is-open');
    sh.setAttribute('aria-hidden', 'true');
    setTimeout(() => {
      document.getElementById('sheet-overlay').hidden = true;
      document.getElementById('sheet-scroll').replaceChildren(); // stops video embeds
    }, 240);
  }

  function openCmd() {
    document.getElementById('cmd-overlay').hidden = false;
    document.getElementById('cmd-dialog').hidden = false;
    const inp = document.getElementById('cmd-input');
    inp.value = '';
    paintCmd('');
    inp.focus();
    if (!state.fullArchiveLoaded) {
      ensureFullArchive().then(() => {
        if (!document.getElementById('cmd-dialog').hidden) paintCmd(inp.value);
      });
    }
  }
  function closeCmd() {
    document.getElementById('cmd-overlay').hidden = true;
    document.getElementById('cmd-dialog').hidden = true;
  }
  function paintCmd(q) {
    const box = document.getElementById('cmd-list');
    box.replaceChildren();
    const toks = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const matches = state.items.filter((it) => {
      if (toks.length === 0) return it.relevance === 'core';
      const hay = [it.title, it.std_code, it.plan_code, it.org, it.source_name, it.summary].join(' ').toLowerCase();
      return toks.every((t) => hay.includes(t));
    }).slice(0, 12);
    for (const it of matches) {
      const btn = el('button', 'cmd-item');
      btn.type = 'button';
      btn.appendChild(el('span', 'cmd-t', it.title));
      btn.appendChild(el('span', 'cmd-m', `${it.media_type === 'video' ? '视频' : (TRACK_SHORT[it.track] || it.track)} · ${it.effective_date}`));
      btn.addEventListener('click', () => {
        closeCmd();
        if (it.media_type === 'video') openVideoSheet(it);
        else openItemSheet(it);
      });
      box.appendChild(btn);
    }
  }

  function syncSubUI() {
    document.documentElement.dataset.member = state.isPro ? 'pro' : 'guest';
    const subBtn = document.getElementById('btn-subscribe');
    subBtn.textContent = state.isLocal ? '本机全权' : (state.isPro ? 'Pro 已激活' : '订阅 Pro');
    subBtn.classList.toggle('is-member', state.isPro);

    const keyBox = document.getElementById('sub-key-box');
    const memBox = document.getElementById('sub-member-box');
    if (keyBox && memBox) {
      keyBox.hidden = state.isPro;
      memBox.hidden = !state.isPro;
      const stEl = document.getElementById('sub-member-status');
      if (stEl) {
        stEl.textContent = state.isLocal
          ? '本机工作台模式：默认开放全部标准库、图谱与研报权限。'
          : `已激活 Pro 会员${state.proExpiresAt ? `（有效期至 ${formatDateShort(state.proExpiresAt)}）` : ''}。`;
      }
      const logoutBtn = document.getElementById('btn-logout-pro');
      if (logoutBtn) logoutBtn.hidden = state.isLocal;
    }
  }

  function openSubModal() {
    syncSubUI();
    document.getElementById('sub-key-msg').textContent = '';
    document.getElementById('sub-overlay').hidden = false;
    document.getElementById('sub-modal').hidden = false;
  }
  function closeSubModal() {
    document.getElementById('sub-overlay').hidden = true;
    document.getElementById('sub-modal').hidden = true;
  }

  async function loadProPayloads() {
    if (state.isLocal) {
      const refDate = formatDateShort(state.generatedAt) || '2026-12-26';
      state.proStandards = buildLocalStandardsPayload(state.items, refDate);
      state.proDigests = state.publicDigests;
      return;
    }
    try {
      const [sResp, dResp] = await Promise.all([
        fetch('/api/pro/standards.json', { credentials: 'same-origin' }),
        fetch('/api/pro/digests.json', { credentials: 'same-origin' }),
      ]);
      if (sResp.ok) {
        const sData = await sResp.json();
        sData.items = (sData.items || []).map(normalizeItem);
        state.proStandards = sData;
      }
      if (dResp.ok) {
        state.proDigests = await dResp.json();
      }
    } catch {
      // keep soft-gate fallback gracefully
    }
  }

  function applyTheme(t, persist = true) {
    state.theme = t === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = state.theme;
    document.getElementById('theme-label').textContent = state.theme === 'dark' ? '白昼' : '暗夜';
    if (persist) {
      try { localStorage.setItem('radar_theme', state.theme); } catch { /* ignore */ }
    }
  }

  let _extFontsLoaded = false;
  function ensureExtendedFonts() {
    if (_extFontsLoaded) return;
    const href = document.querySelector('meta[name="radar-ext-fonts"]')?.getAttribute('content');
    if (!href) return;
    _extFontsLoaded = true;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = href;
    document.head.appendChild(link);
  }

  function switchView(v) {
    const valid = ['feed', 'videos', 'reports', 'standards', 'agent'];
    state.view = valid.includes(v) ? v : 'feed';
    if (state.view !== 'feed') ensureExtendedFonts();
    document.querySelectorAll('#primary-nav .nav-link, #mobile-nav .mnav-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.view === state.view);
    });
    const u = new URL(window.location.href);
    if (state.view === 'feed') {
      u.searchParams.delete('view');
      u.searchParams.delete('tab');
      u.searchParams.delete('key');
    } else {
      u.searchParams.set('view', state.view);
      if (state.view === 'reports') {
        u.searchParams.set('tab', state.reportTab || 'special');
        if (state.reportKey) u.searchParams.set('key', state.reportKey);
        else u.searchParams.delete('key');
      } else {
        u.searchParams.delete('tab');
        u.searchParams.delete('key');
      }
    }
    window.history.replaceState(null, '', u.toString());
    window.scrollTo({ top: 0, behavior: 'instant' });
    renderView();
    if (state.view === 'videos' && !state.videosLoaded) {
      ensureVideos().then(() => { if (state.view === 'videos') renderView(); });
    } else if (state.view === 'reports' && !state.digestsLoaded) {
      ensureDigests().then(() => { if (state.view === 'reports') renderView(); });
    } else if (state.view === 'standards') {
      if (!state.fullArchiveLoaded) {
        ensureFullArchive().then(() => { if (state.view === 'standards') renderView(); });
      }
      ensureSessionChecked();
    }
  }

  function applyItemsArray(rawList) {
    return (rawList || [])
      .filter((it) => !(it.feedback && it.feedback.vote === 'down'))
      .map(normalizeItem)
      .sort((a, b) => (b.effective_date || '').localeCompare(a.effective_date || ''));
  }

  function applyBootstrapPayload(boot) {
    if (!boot || !Array.isArray(boot.items)) return false;
    state.generatedAt = boot.generated_at || state.generatedAt;
    state.items = applyItemsArray(boot.items);
    if (Array.isArray(boot.wire)) state.wireItems = boot.wire;
    if (boot.counts) state.bootCounts = boot.counts;
    if (boot.frontpage && typeof boot.frontpage === 'object') state.frontpage = boot.frontpage;
    if (boot.has_weekly_digest !== undefined) state.hasWeeklyDigest = Boolean(boot.has_weekly_digest);
    if (boot.standards_summary) state.standardsSummary = boot.standards_summary;
    return true;
  }

  function saveBootCache(boot) {
    try {
      localStorage.setItem('radar_boot_cache_v1', JSON.stringify(boot));
    } catch { /* ignore quota */ }
  }

  function loadBootCache() {
    try {
      const raw = localStorage.getItem('radar_boot_cache_v1');
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return parsed && Array.isArray(parsed.items) ? parsed : null;
    } catch {
      return null;
    }
  }

  async function ensureFullArchive() {
    if (state.fullArchiveLoaded) return;
    if (_fullArchivePromise) return _fullArchivePromise;
    _fullArchivePromise = (async () => {
      try {
        const resp = await fetch('./data/radar.json');
        if (!resp.ok) return;
        const radar = await resp.json();
        state.generatedAt = radar.generated_at || state.generatedAt;
        state.items = applyItemsArray(radar.items || []);
        const vids = state.items.filter((it) => it.media_type === 'video' && it.video_id);
        if (vids.length > 0 || !state.videosLoaded) {
          state.videos = vids;
          state.videosLoaded = true;
        }
        if (radar.standards_summary) state.standardsSummary = radar.standards_summary;
        state.fullArchiveLoaded = true;
        if (state.isLocal && !state.proStandards) {
          state.proStandards = buildLocalStandardsPayload(state.items, formatDateShort(state.generatedAt) || '2026-12-26');
        }
        if (!state.standardsSummary) {
          const built = buildLocalStandardsPayload(state.items, formatDateShort(state.generatedAt) || '2026-12-26');
          state.standardsSummary = {
            total: built.total,
            stage_counts: built.stage_counts,
            open_deadlines_count: built.deadlines.length,
            level_breakdown: built.level_breakdown,
            top_orgs_preview: built.top_orgs.slice(0, 3),
            top_committees_preview: built.top_committees.slice(0, 3),
            sample_deadlines: built.deadlines.slice(0, 3),
            sample_standards: built.items.slice(0, 3),
          };
        }
      } catch {
        // non-fatal; keep bootstrap view usable
      } finally {
        _fullArchivePromise = null;
      }
    })();
    return _fullArchivePromise;
  }

  async function ensureVideos() {
    if (state.videosLoaded) return;
    if (_videosPromise) return _videosPromise;
    _videosPromise = (async () => {
      try {
        const resp = await fetch('./data/videos.json');
        if (resp.ok) {
          const data = await resp.json();
          state.videos = applyItemsArray(data.items || []).filter((it) => it.media_type === 'video' && it.video_id);
          state.videosLoaded = true;
          return;
        }
      } catch { /* fallback below */ }
      await ensureFullArchive();
    })().finally(() => { _videosPromise = null; });
    return _videosPromise;
  }

  async function ensureDigests() {
    if (state.digestsLoaded) return;
    if (_digestsPromise) return _digestsPromise;
    _digestsPromise = (async () => {
      try {
        const resp = await fetch('./data/digests.json');
        if (resp.ok) {
          state.publicDigests = await resp.json();
          state.hasWeeklyDigest = Boolean(state.publicDigests.weekly?.[0]);
          if (state.isLocal) state.proDigests = state.publicDigests;
          state.digestsLoaded = true;
        }
      } catch { /* ignore */ }
    })().finally(() => { _digestsPromise = null; });
    return _digestsPromise;
  }

  async function ensureSessionChecked(force = false) {
    if (state.isLocal) return { pro: true };
    if (state.sessionChecked && !force) return { pro: state.isPro };
    if (_sessionPromise) return _sessionPromise;
    _sessionPromise = fetch('/api/auth/session', { credentials: 'same-origin' })
      .then((r) => (r.ok ? r.json() : { pro: false }))
      .catch(() => ({ pro: false }))
      .then(async (sess) => {
        state.sessionChecked = true;
        if (sess && sess.pro) {
          state.isPro = true;
          state.proExpiresAt = sess.expires_at || '';
          try { localStorage.setItem('radar_pro_hint', '1'); } catch { /* ignore */ }
          await loadProPayloads();
          syncSubUI();
          if (state.view === 'standards' || state.view === 'reports') renderView();
        } else {
          try { localStorage.removeItem('radar_pro_hint'); } catch { /* ignore */ }
        }
        return sess;
      })
      .finally(() => { _sessionPromise = null; });
    return _sessionPromise;
  }

  function scheduleIdlePrefetch() {
    const start = () => {
      setTimeout(() => {
        const run = () => {
          ensureExtendedFonts();
          ensureFullArchive().then(() => {
            const isDefaultSsrFeed =
              state.view === 'feed' &&
              state.track === 'all' &&
              state.relevance === 'core' &&
              !state.query &&
              state.limit <= 24;
            if (state.view === 'feed' && !isDefaultSsrFeed) {
              const prevY = window.scrollY;
              renderView();
              if (prevY > 0) window.scrollTo({ top: prevY, behavior: 'instant' });
            }
          });
        };
        if (typeof window.requestIdleCallback === 'function') {
          window.requestIdleCallback(run, { timeout: 4000 });
        } else {
          run();
        }
      }, 2500);
    };
    if (document.readyState === 'complete') start();
    else window.addEventListener('load', start, { once: true });
  }

  function hydrateSsrFeed(canvas) {
    if (!canvas || canvas.dataset.ssr !== '1') return false;
    delete canvas.dataset.ssr;

    canvas.querySelectorAll('[data-ssr-track]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.track = btn.dataset.ssrTrack || 'all';
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-rel]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const val = btn.dataset.ssrRel === 'all' ? 'all' : 'core';
        state.relevance = val;
        state.limit = 24;
        renderView();
        if (!state.fullArchiveLoaded && val === 'all') {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-jump]').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.ssrJump));
    });

    canvas.querySelectorAll('[data-ssr-report-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        jumpToReport(btn.dataset.ssrReportTab || 'special', btn.dataset.ssrReportKey || '');
      });
    });

    canvas.querySelectorAll('[data-ssr-std-sub]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.stdSub = btn.dataset.ssrStdSub || 'deadlines';
        switchView('standards');
      });
    });

    canvas.querySelectorAll('[data-ssr-deadline-id]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.dataset.ssrDeadlineId || '';
        const found = (state.proStandards?.items || state.items).find((x) => x.id === id);
        if (found) openItemSheet(found);
        else {
          const dUrl = safeExternalUrl(btn.dataset.ssrDeadlineUrl || '');
          if (dUrl) window.open(dUrl, '_blank', 'noopener,noreferrer');
        }
      });
    });

    canvas.querySelectorAll('[data-ssr-featured-video]').forEach((box) => {
      box.addEventListener('click', () => {
        const vid = box.dataset.ssrFeaturedVideo || '';
        const fv = state.frontpage?.featured_video;
        const full = state.videos.find((x) => x.video_id === vid) || (fv ? normalizeItem(fv) : null);
        if (full) openVideoSheet(full);
      });
    });

    const inp = canvas.querySelector('.inline-search');
    if (inp) {
      inp.addEventListener('input', (e) => {
        state.query = e.target.value;
        state.limit = 24;
        const pos = e.target.selectionStart ?? state.query.length;
        renderView();
        const nextInp = canvas.querySelector('.inline-search');
        if (nextInp) {
          nextInp.focus();
          try { nextInp.setSelectionRange(pos, pos); } catch { /* ignore */ }
        }
        if (!state.fullArchiveLoaded && state.query.trim()) {
          ensureFullArchive().then(() => { if (state.view === 'feed') renderView(); });
        }
      });
    }

    const byId = new Map(state.items.map((it) => [it.id, it]));
    canvas.querySelectorAll('[data-ssr-item-id]').forEach((row) => {
      row.addEventListener('click', () => {
        const it = byId.get(row.dataset.ssrItemId || '');
        if (it) openItemSheet(it);
      });
    });

    const flashFallbacks = state.items
      .filter((it) => it.media_type !== 'video' && isFlashNewsItem(it))
      .slice(0, 6);
    const hasRealWire = state.wireItems.length > 0;
    const wireCardsData = (hasRealWire ? state.wireItems : flashFallbacks).slice(0, 8);
    canvas.querySelectorAll('[data-ssr-wire-idx]').forEach((card) => {
      card.addEventListener('click', () => {
        const idx = Number(card.dataset.ssrWireIdx);
        const w = wireCardsData[idx];
        if (!w) return;
        if (w.id && w.title) openItemSheet(w);
        else openWireSheet(w);
      });
    });

    const moreBtn = canvas.querySelector('[data-ssr-more]');
    if (moreBtn) {
      moreBtn.addEventListener('click', () => {
        moreBtn.textContent = '载入中…';
        ensureFullArchive().then(() => {
          state.limit += 30;
          if (state.view === 'feed') renderView();
        });
      });
    }

    return true;
  }

  function renderView() {
    const canvas = document.getElementById('page-canvas');
    if (!canvas) return;
    canvas.replaceChildren();
    if (state.view === 'feed') renderFeed(canvas);
    else if (state.view === 'videos') renderVideos(canvas);
    else if (state.view === 'reports') renderReports(canvas);
    else if (state.view === 'standards') renderStandards(canvas);
    else renderAgent(canvas);
  }

  async function init() {
    const qs = new URLSearchParams(window.location.search);
    let savedTheme = 'light';
    try { savedTheme = localStorage.getItem('radar_theme') || 'light'; } catch { /* ignore */ }
    applyTheme(qs.get('theme') || savedTheme, false);

    if (['feed', 'videos', 'reports', 'standards', 'agent'].includes(qs.get('view'))) {
      state.view = qs.get('view');
    }
    if (['special', 'weekly', 'monthly', 'theses'].includes(qs.get('tab'))) {
      state.reportTab = qs.get('tab');
    }
    if (qs.get('key')) {
      state.reportKey = qs.get('key');
    }
    if (['lifecycle', 'deadlines', 'coalitions', 'committees'].includes(qs.get('sub'))) {
      state.stdSub = qs.get('sub');
    }
    document.querySelectorAll('#primary-nav .nav-link, #mobile-nav .mnav-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.view === state.view);
      btn.addEventListener('click', () => switchView(btn.dataset.view));
      btn.addEventListener('pointerenter', () => {
        const dv = btn.dataset.view;
        if (dv === 'videos') ensureVideos();
        else if (dv === 'reports') ensureDigests();
        else if (dv === 'standards') { ensureFullArchive(); ensureSessionChecked(); }
      }, { once: true });
    });
    document.getElementById('brand-home').addEventListener('click', () => switchView('feed'));
    document.querySelectorAll('[data-jump]').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.jump));
    });
    document.getElementById('btn-theme').addEventListener('click', () => applyTheme(state.theme === 'light' ? 'dark' : 'light'));
    document.getElementById('btn-search').addEventListener('click', openCmd);
    document.getElementById('btn-subscribe').addEventListener('click', () => {
      openSubModal();
      ensureSessionChecked();
    });
    document.getElementById('sub-close').addEventListener('click', closeSubModal);
    document.getElementById('sub-overlay').addEventListener('click', closeSubModal);
    document.getElementById('cmd-overlay').addEventListener('click', closeCmd);
    document.getElementById('cmd-input').addEventListener('input', (e) => paintCmd(e.target.value));
    document.getElementById('sheet-close').addEventListener('click', closeSheet);
    document.getElementById('sheet-overlay').addEventListener('click', closeSheet);

    document.getElementById('btn-activate-key').addEventListener('click', async () => {
      const input = document.getElementById('sub-key-input');
      const msg = document.getElementById('sub-key-msg');
      const key = input.value.trim();
      if (!key) { msg.textContent = '请输入订阅码。'; return; }
      msg.textContent = '验证中…';
      try {
        const resp = await fetch('/api/auth/activate', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ key }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.ok) {
          msg.textContent = data.error || '订阅码无效或已过期。';
          return;
        }
        state.isPro = true;
        state.proExpiresAt = data.expires_at || '';
        try { localStorage.setItem('radar_pro_hint', '1'); } catch { /* ignore */ }
        input.value = '';
        await loadProPayloads();
        syncSubUI();
        closeSubModal();
        renderView();
        showToast('Pro 会员已激活');
      } catch {
        msg.textContent = '验证服务暂不可用，请稍后重试。';
      }
    });

    document.getElementById('btn-logout-pro').addEventListener('click', async () => {
      try {
        await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
      } catch { /* ignore */ }
      state.isPro = false;
      state.proStandards = null;
      state.proDigests = null;
      try { localStorage.removeItem('radar_pro_hint'); } catch { /* ignore */ }
      syncSubUI();
      closeSubModal();
      renderView();
      showToast('已退出 Pro 会员态');
    });

    document.addEventListener('keydown', (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openCmd(); }
      else if (e.key === '/' && document.activeElement?.tagName !== 'INPUT') { e.preventDefault(); openCmd(); }
      else if (e.key === 'Escape') { closeCmd(); closeSheet(); closeSubModal(); }
    });

    // Register lightweight Service Worker immediately so Run2 hits 100% local cache
    if (!state.isLocal && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }

    // L0: Instant zero-network paint from edge-injected bootstrap payload (single RTT!)
    let bootLoaded = false;
    const bootTag = document.getElementById('__RADAR_BOOT__');
    if (bootTag && bootTag.textContent) {
      try {
        const inlineBoot = JSON.parse(bootTag.textContent);
        if (applyBootstrapPayload(inlineBoot)) {
          bootLoaded = true;
          saveBootCache(inlineBoot);
        }
      } catch { /* ignore malformed inline payload */ }
    }

    // L1: Instant localStorage cache hydration while fetching fresh bootstrap.json (remote only; local dev serves full radar.json)
    if (!bootLoaded && !state.isLocal) {
      const cached = loadBootCache();
      if (cached && applyBootstrapPayload(cached)) {
        bootLoaded = true;
        syncSubUI();
        renderView();
      }
      try {
        const bResp = await fetch('./data/bootstrap.json');
        if (bResp.ok) {
          const boot = await bResp.json();
          if (applyBootstrapPayload(boot)) {
            bootLoaded = true;
            saveBootCache(boot);
          }
        }
      } catch { /* fallback below */ }
    }

    // Local dev or cold fallback: load full radar.json directly
    if (!bootLoaded) {
      const [rResp, dResp, wResp, edResp] = await Promise.all([
        fetch('./data/radar.json'),
        fetch('./data/digests.json').catch(() => null),
        state.isLocal ? Promise.resolve(null) : fetch('./data/wire.json').catch(() => null),
        state.isLocal ? fetch('./data/editorial.json').catch(() => null) : Promise.resolve(null),
      ]);
      const radar = await rResp.json();
      const digests = dResp && dResp.ok ? await dResp.json() : { weekly: [], monthly: [], special: [], theses: [] };
      const wire = wResp && wResp.ok ? await wResp.json() : { items: [] };
      const edCfg = edResp && edResp.ok ? await edResp.json() : {};
      state.generatedAt = radar.generated_at || '';
      state.items = applyItemsArray(radar.items || []);
      state.videos = state.items.filter((it) => it.media_type === 'video' && it.video_id);
      state.wireItems = Array.isArray(wire.items) ? wire.items : [];
      state.standardsSummary = radar.standards_summary || null;
      state.publicDigests = digests;
      state.localEditorial = edCfg && typeof edCfg === 'object' ? edCfg : {};
      state.fullArchiveLoaded = true;
      state.videosLoaded = true;
      state.digestsLoaded = true;
      if (state.isLocal) {
        await loadProPayloads();
      }
      state.frontpage = buildLocalFrontpage();
    }

    syncSubUI();
    const canvas = document.getElementById('page-canvas');
    const hydrated =
      state.view === 'feed' &&
      !state.query &&
      state.track === 'all' &&
      state.relevance === 'core' &&
      hydrateSsrFeed(canvas);
    if (!hydrated) {
      renderView();
    }

    // L2: Load view-specific payloads on demand without ever blocking first paint
    if (state.view !== 'feed') ensureExtendedFonts();
    if (state.view === 'videos' && !state.videosLoaded) {
      ensureVideos().then(() => { if (state.view === 'videos') renderView(); });
    } else if (state.view === 'reports' && !state.digestsLoaded) {
      ensureDigests().then(() => { if (state.view === 'reports') renderView(); });
    } else if (state.view === 'standards' && !state.fullArchiveLoaded) {
      ensureFullArchive().then(() => { if (state.view === 'standards') renderView(); });
    } else if (!state.fullArchiveLoaded) {
      scheduleIdlePrefetch();
    }

    // Non-blocking background Pro session check ONLY when hinted or viewing gated pages
    let proHint = false;
    try { proHint = localStorage.getItem('radar_pro_hint') === '1'; } catch { /* ignore */ }
    if (!state.isLocal && (proHint || state.view === 'standards' || state.view === 'reports')) {
      ensureSessionChecked();
    }
  }

  init().catch((err) => {
    console.error(err);
    const canvas = document.getElementById('page-canvas');
    if (canvas) {
      canvas.replaceChildren();
      canvas.appendChild(el('div', 'loading-state', '数据加载失败，请稍后刷新重试。'));
    }
  });
}

if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootApp);
  } else {
    bootApp();
  }
}
