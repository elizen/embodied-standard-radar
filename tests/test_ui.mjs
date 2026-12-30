import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  VALID_VIEWS,
  TRACKS,
  TRACK_SHORT,
  FEED_MODES,
  REPORT_TABS,
  THESIS_LENSES,
  FRONTPAGE_PILLARS_FALLBACK,
  STAGES,
  VIDEO_CATS,
  FRAMEWORK_SUBVIEWS,
  DIAGNOSIS_PLAIN_LABELS,
  FRAMEWORK_DIAGNOSES,
  AGI_IMPACT_ZONES,
  MARKET_SUBVIEWS,
  STD_SUBVIEWS,
  FRAMEWORK_FALLBACK,
  TAXONOMY_PILLARS_SPEC,
  COMPLIANCE_DEFAULTS,
  AI_PROTOCOL_ENDPOINTS,
  MCP_TOOLS_CATALOG,
  PLAYGROUND_ENDPOINTS,
  SUBSCRIPTION_TIERS,
  EDITORIAL_POSTER_FALLBACK_SVG,
  isLocalHostname,
  isValidLeadEmail,
  resolveRuntimeMode,
  safeExternalUrl,
  parseYouTubeId,
  getYouTubeThumbUrl,
  getYouTubeThumbFallbackChain,
  buildYouTubeEmbedUrl,
  buildVideoPosterSvg,
  formatDateShort,
  formatTimeHHMM,
  shortOrgName,
  computeItemTracks,
  extractItemDeadline,
  normalizeItem,
  normalizeStdSub,
  normalizeFrameworkSub,
  normalizeMarketSub,
  normalizeDiagnosisLabel,
  normalizeAgiZoneLabel,
  inferThesisLens,
  normalizeFrontpagePillars,
  buildClientHourlyPulseFallback,
  countUnreadIncrements,
  buildDailyBriefText,
  normalizeWatchlist,
  toggleWatchlistEntry,
  matchesWatchlist,
  buildDeadlineIcs,
  buildClientTabRollup,
  parseRouteParams,
  buildRouteSearch,
  buildDeepLinkUrl,
  buildCitationCard,
  filterFrameworkMatrix,
  buildFrameworkMatrixMarkdown,
  filterMarketShipments,
  buildMarketShipmentsMarkdown,
  buildMarketShipmentsCsv,
  filterTheses,
  buildClientTaxonomyFallback,
  evaluateClientCompliance,
  buildComplianceMarkdown,
  buildComplianceCsv,
  sanitizeEditorialLines,
  parseEditorialBlocks,
  appendInlineRichText,
  filterFeedItems,
  daysUntilDeadline,
} from '../site/assets/app.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SITE_DIR = path.resolve(__dirname, '../site');

// Encoded via Unicode escapes so raw file grep across tests/test_ui.mjs also yields 0 literal hits
const BANNED_AI_SMELL_WORDS = [
  '\u900f\u89c6', '\u5916\u6ea2', '\u5171\u632f', '\u541e\u566c', '\u7834\u58c1',
  '\u5e95\u724c', '\u5356\u94f2', '\u806a\u660e\u94b1', '\u9a6c\u592a\u6548\u5e94',
  '\u6781\u5316', '\u8584\u58f3', '\u53bb\u6c34', '\u7b2c\u4e00\u6027\u539f\u7406',
  '\u4e89\u9e23', '\u6743\u529b\u56fe\u8c31', '\u5f00\u53d1\u8005\u4e2d\u67a2',
  '\u534f\u8bae\u77e9\u9635', '\u60c5\u62a5\u6d41', '\u8d4b\u80fd', '\u6293\u624b',
  '\u5fc3\u667a', '\u95ed\u73af\u77e9\u9635', '\u53d9\u4e8b',
];

/* ==========================================================================
   1. Security, Email Validation & URL Hygiene Tests
   ========================================================================== */

test('isLocalHostname matches only localhost and 127.0.0.1', () => {
  assert.equal(isLocalHostname('localhost'), true);
  assert.equal(isLocalHostname('127.0.0.1'), true);
  assert.equal(isLocalHostname('LOCALHOST'), true);
  assert.equal(isLocalHostname('robotics.elizen.me'), false);
  assert.equal(isLocalHostname('elizen.github.io'), false);
  assert.equal(isLocalHostname(''), false);
  assert.equal(isLocalHostname(null), false);
});

test('isValidLeadEmail validates pragmatic email formats for free weekly summary hook', () => {
  assert.equal(isValidLeadEmail('engineer@robotics.cn'), true);
  assert.equal(isValidLeadEmail('  lead.user+radar@company.co.uk '), true);
  assert.equal(isValidLeadEmail('bad-email'), false);
  assert.equal(isValidLeadEmail('missing@tld'), false);
  assert.equal(isValidLeadEmail('a@b.c'), false);
  assert.equal(isValidLeadEmail(''), false);
  assert.equal(isValidLeadEmail(null), false);
});

test('safeExternalUrl accepts valid http/https URLs and blocks XSS/userinfo/control payloads', () => {
  assert.equal(
    safeExternalUrl('https://std.samr.gov.cn/gb/search/gbDetailed?id=123#top'),
    'https://std.samr.gov.cn/gb/search/gbDetailed?id=123#top',
  );
  assert.equal(
    safeExternalUrl('  http://nits.org.cn:8080/tc28/news.shtml  '),
    'http://nits.org.cn:8080/tc28/news.shtml',
  );

  const malicious = [
    'javascript:alert(1)',
    'JAVASCRIPT:void(0)',
    'data:text/html,<script>alert(1)</script>',
    'vbscript:msgbox(1)',
    'file:///etc/passwd',
    'ftp://files.example.com/std.pdf',
    'https://user:pass@std.samr.gov.cn/page',
    'https://attacker@std.samr.gov.cn/page',
    'https://std.samr.gov.cn\\@evil.com/page',
    'https://std.samr.gov.cn/\r\nSet-Cookie:evil=1',
    'https://std.samr.gov.cn/\x00test',
    '//evil.com/protocol-relative',
    '/relative/path',
    '',
    null,
    undefined,
  ];
  for (const bad of malicious) {
    assert.equal(safeExternalUrl(bad), null, `Expected rejection for: ${String(bad)}`);
  }
});

test('parseYouTubeId extracts 11-char IDs from watch and youtu.be URLs only', () => {
  assert.equal(parseYouTubeId('https://www.youtube.com/watch?v=sGZ0QzPAPuw'), 'sGZ0QzPAPuw');
  assert.equal(parseYouTubeId('https://youtu.be/dQw4w9WgXcQ?t=42'), 'dQw4w9WgXcQ');
  assert.equal(parseYouTubeId('https://www.youtube.com/shorts/abcdefghijk'), '');
  assert.equal(parseYouTubeId('https://std.samr.gov.cn/gb/123'), '');
  assert.equal(parseYouTubeId(null), '');
});

test('getYouTubeThumbUrl and getYouTubeThumbFallbackChain route via /thumb/, edge fallback, and crafted editorial SVG poster', () => {
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: false, highRes: false }), '/thumb/sGZ0QzPAPuw.jpg');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: false, highRes: true }), '/thumb/sGZ0QzPAPuw.jpg?q=max');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: true, highRes: false }), '/thumb/sGZ0QzPAPuw.jpg');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: true, highRes: true }), '/thumb/sGZ0QzPAPuw.jpg?q=max');
  assert.equal(getYouTubeThumbUrl('../../etc/passwd', { isLocal: false }), '');

  const chainLow = getYouTubeThumbFallbackChain('sGZ0QzPAPuw', { highRes: false });
  assert.deepEqual(chainLow, [
    '/thumb/sGZ0QzPAPuw.jpg',
    'https://robotics.elizen.me/thumb/sGZ0QzPAPuw.jpg',
    EDITORIAL_POSTER_FALLBACK_SVG,
  ]);

  const chainMax = getYouTubeThumbFallbackChain('sGZ0QzPAPuw', { highRes: true });
  assert.deepEqual(chainMax, [
    '/thumb/sGZ0QzPAPuw.jpg?q=max',
    'https://robotics.elizen.me/thumb/sGZ0QzPAPuw.jpg?q=max',
    EDITORIAL_POSTER_FALLBACK_SVG,
  ]);

  const chainOverseas = getYouTubeThumbFallbackChain('sGZ0QzPAPuw', { highRes: true, allowDirect: true });
  assert.deepEqual(chainOverseas, [
    '/thumb/sGZ0QzPAPuw.jpg?q=max',
    'https://robotics.elizen.me/thumb/sGZ0QzPAPuw.jpg?q=max',
    'https://i.ytimg.com/vi/sGZ0QzPAPuw/hqdefault.jpg',
    EDITORIAL_POSTER_FALLBACK_SVG,
  ]);

  assert.equal(buildYouTubeEmbedUrl('ZEheHVY89Iw'), 'https://www.youtube-nocookie.com/embed/ZEheHVY89Iw?autoplay=1&rel=0');
  assert.equal(buildYouTubeEmbedUrl('ZEheHVY89Iw', { autoplay: false }), 'https://www.youtube-nocookie.com/embed/ZEheHVY89Iw?rel=0');
  assert.equal(buildYouTubeEmbedUrl('bad-id" onload="alert(1)'), '');

  const posterDecoded = decodeURIComponent(
    buildVideoPosterSvg({ title: 'Are the big labs about to eat robotics? — Sergey Levine', org: 'Dwarkesh Podcast', status: '大佬访谈' })
      .slice('data:image/svg+xml;charset=utf-8,'.length),
  );
  assert.ok(posterDecoded.includes('robotics?'), 'Fallback SVG poster must keep English words intact across line breaks');
  assert.equal(posterDecoded.includes('robo</text>'), false, 'Fallback SVG poster must never split robotics mid-word');

  assert.ok(EDITORIAL_POSTER_FALLBACK_SVG.startsWith('data:image/svg+xml,'));
  assert.ok(EDITORIAL_POSTER_FALLBACK_SVG.includes('VIDEO INTERVIEW'));
  assert.deepEqual(getYouTubeThumbFallbackChain('bad-id'), [EDITORIAL_POSTER_FALLBACK_SVG]);
});

/* ==========================================================================
   2. Formatting, Time HH:MM, Org Shortening & Multi-Track Classification
   ========================================================================== */

test('formatDateShort and formatTimeHHMM convert ISO timestamps to CST (+08:00)', () => {
  assert.equal(formatDateShort('2026-12-10'), '2026-12-10');
  assert.equal(formatDateShort('2026/1/5'), '2026-01-05');
  assert.equal(formatDateShort('2026-12-16T18:30:00Z'), '2026-12-17');
  assert.equal(formatDateShort('2026-12-16T14:12:22+08:00'), '2026-12-16');
  assert.equal(formatDateShort(''), '');

  assert.equal(formatTimeHHMM('2026-12-29T07:35:00Z'), '15:35');
  assert.equal(formatTimeHHMM('2026-12-29T15:08:22+08:00'), '15:08');
  assert.equal(formatTimeHHMM('9:05'), '09:05');
  assert.equal(formatTimeHHMM(''), '--:--');
});

test('shortOrgName strips legal suffixes and applies concise canonical abbreviations', () => {
  assert.equal(shortOrgName('中国电子技术标准化研究院'), '电子标准院');
  assert.equal(shortOrgName('北京人形机器人创新中心有限公司'), '北京人形中心');
  assert.equal(shortOrgName('深圳市优必选科技股份有限公司'), '优必选');
  assert.equal(shortOrgName('中国信息通信研究院'), '中国信通院');
});

test('computeItemTracks preserves backend tracks or infers up to 3 cross-domain tracks', () => {
  assert.deepEqual(
    computeItemTracks({ tracks: ['policy', 'industry', 'standard', 'tech'] }),
    ['policy', 'industry', 'standard'],
  );

  const crossDomain = computeItemTracks({
    track: 'policy',
    title: '工信部等九部门印发人形机器人标准体系与产业商业化行动方案',
    summary: '围绕标委会工作组与整机量产部署推进',
  });
  assert.equal(crossDomain[0], 'policy');
  assert.ok(crossDomain.includes('standard'));
  assert.ok(crossDomain.length <= 3);
});

test('normalizeItem classifies YouTube videos vs formal docs and extracts deadline', () => {
  const video = normalizeItem({
    id: 'vid-1',
    title: 'Sergey Levine on Physical Intelligence and General-Purpose Robots',
    url: 'https://www.youtube.com/watch?v=abcdefghijk',
    track: 'tech',
    relevance: 'core',
    level: '视频',
    status: '人物访谈',
    published_at: '2026-12-25',
  });
  assert.equal(video.media_type, 'video');
  assert.equal(video.video_id, 'abcdefghijk');
  assert.equal(video.video_category, 'interview');

  const std = normalizeItem({
    id: 'std-1',
    title: '人形机器人 数据采集技术要求',
    url: 'https://std.samr.gov.cn/gb/1',
    track: 'standard',
    relevance: 'core',
    status: '正在审批',
    summary: '公开征求意见（截止 2027-01-21）',
    drafting_orgs_count: 66,
    drafting_orgs: ['电子标准院', '宇树科技', '优必选'],
  });
  assert.equal(std.media_type, 'doc');
  assert.equal(std.deadline, '2027-01-21');
  assert.equal(extractItemDeadline(std), '2027-01-21');
  assert.equal(std.drafting_orgs_count, 66);
});

/* ==========================================================================
   3. 7-View Deep-Link URL Routing, Feed Modes & Plain-Chinese Citations
   ========================================================================== */

test('parseRouteParams and buildRouteSearch round-trip all 7 views and feed modes while keeping root / clean', () => {
  assert.deepEqual(VALID_VIEWS, ['feed', 'tech', 'industry', 'policy', 'standards', 'reports', 'agent']);
  assert.deepEqual(FEED_MODES.map((m) => m.id), ['incremental', 'published', 'watchlist']);

  // Default feed view (incremental mode) produces empty query string (clean root /)
  assert.equal(buildRouteSearch({ view: 'feed', track: 'all', feedMode: 'incremental', query: '' }), '');
  assert.equal(buildDeepLinkUrl({ view: 'feed', track: 'all' }, 'https://robotics.elizen.me'), 'https://robotics.elizen.me/');

  // Feed mode deep links (published / watchlist)
  assert.equal(buildRouteSearch({ view: 'feed', feedMode: 'watchlist' }), '?mode=watchlist');
  assert.equal(parseRouteParams('?mode=watchlist').feedMode, 'watchlist');
  assert.equal(parseRouteParams('?mode=published').feedMode, 'published');

  // Legacy routes map seamlessly to new 4-domain IA
  assert.equal(parseRouteParams('?view=framework&diag=hype_risk').view, 'industry');
  assert.equal(parseRouteParams('?view=framework&diag=hype_risk').frameworkDiag, 'hype_risk');
  assert.equal(parseRouteParams('?view=market&sub=funding').view, 'industry');
  assert.equal(parseRouteParams('?view=market&sub=agi').view, 'tech');
  assert.equal(parseRouteParams('?view=videos').view, 'tech');
  assert.equal(parseRouteParams('?view=videos').techSub, 'videos');
  assert.equal(normalizeStdSub(''), 'all');
  assert.equal(buildRouteSearch({ view: 'standards', stdSub: 'all' }), '?view=standards');

  const compSearch = buildRouteSearch({
    view: 'standards',
    stdSub: 'compliance',
    morphology: 'wheeled_dual_arm',
    market: 'eu',
  });
  assert.equal(compSearch, '?view=standards&sub=compliance&morphology=wheeled_dual_arm&market=eu');

  // Localhost ?guest=1 forceGuest mode
  assert.deepEqual(resolveRuntimeMode('127.0.0.1', '?guest=1'), {
    isLocalOrigin: true,
    forceGuest: true,
    isLocal: false,
    isPro: false,
  });
  assert.equal(parseRouteParams('?claim_session=cs_live_12345&subscribe=1').claimSession, 'cs_live_12345');
});

test('buildCitationCard formats plain-Chinese citation cards with zero banned AI jargon', () => {
  const fwCard = buildCitationCard('framework', {
    _sub: 'matrix',
    diagnosis_code: 'inflection',
    diagnosis: '开始落地',
    track_name: '轮式升降双臂 + 工厂固定或半结构化工位',
    essence_verdict: '工程稳定性、整机成本与政策目录三项条件均已跑通。',
  }, 'https://robotics.elizen.me');
  assert.ok(fwCard.includes('【具身纪要 · 产业与资本引用】'));
  assert.ok(fwCard.includes('开始落地'));
  assert.ok(fwCard.includes('view=industry&diag=inflection'));

  const mktCard = buildCitationCard('market', {
    _sub: 'shipments',
    company: 'Agility Robotics',
    flagship_product: 'Digit',
    verified_delivery: 'GXO 履约仓多年期 RaaS 在岗运行',
    essence_note: '工厂规划产能不等于实际出货量',
  }, 'https://robotics.elizen.me');
  assert.ok(mktCard.includes('【具身纪要 · 厂商与资本引用】'));
  assert.ok(mktCard.includes('Agility Robotics'));

  const polCard = buildCitationCard('policy-lens', {
    policy_intent_title: '单列 CB 异构肢体打开政企采购目录',
    underlying_policy_goal: '引导技改资金投向实用机型',
  }, 'https://robotics.elizen.me');
  assert.ok(polCard.includes('【具身纪要 · 政策法规解读】'));

  for (const cardText of [fwCard, mktCard, polCard]) {
    for (const w of BANNED_AI_SMELL_WORDS) {
      assert.equal(cardText.includes(w), false, `Citation card must not contain banned word: ${w}`);
    }
  }
});

/* ==========================================================================
   4. Round 4 Hooks: Hourly Pulse, Daily Brief, Watchlist & .ics Calendar
   ========================================================================== */

test('buildClientHourlyPulseFallback, countUnreadIncrements, buildDailyBriefText, and buildClientTabRollup work accurately', () => {
  const sampleItems = [
    normalizeItem({
      id: 'std-0576',
      project_key: 'p-0576',
      plan_code: '2026-0576T-SJ',
      title: '人形机器人 数据采集技术要求',
      track: 'standard',
      relevance: 'core',
      status: '正在审批',
      org: '工业和信息化部',
      published_at: '2026-12-29',
      ingested_at: '2026-12-29T07:20:00Z',
      summary: '报批公示（截止 2027-01-21）',
      events: [{ date: '2026-10-01', type: '立项' }, { date: '2026-12-29', type: '正在审批' }],
    }),
    normalizeItem({
      id: 'ind-1',
      title: '银河通用智慧药房夜间轮式双臂常态化运营',
      track: 'industry',
      relevance: 'core',
      published_at: '2026-12-28',
      ingested_at: '2026-12-28T22:00:00Z',
    }),
    normalizeItem({
      id: 'tech-1',
      title: 'W-WAM 未来帧视频监督动作模型对比实测',
      track: 'tech',
      relevance: 'core',
      published_at: '2026-12-27',
      ingested_at: '2026-12-27T10:00:00Z',
    }),
  ];

  const pulse = buildClientHourlyPulseFallback(sampleItems, '2026-12-29T07:35:00Z', '2026-12-29');
  assert.equal(pulse.recent_increments.length, 3);
  assert.equal(pulse.recent_increments[0].delta_kind, 'status_change');
  assert.ok(pulse.recent_increments[0].delta_label.includes('状态更新'));
  assert.ok(pulse.window_24h.new_count >= 2);
  assert.equal(pulse.window_7d.open_deadlines_count, 1);

  // Unread counter before vs after lastSeenIso
  assert.ok(countUnreadIncrements(pulse, sampleItems, '') >= 2);
  assert.equal(countUnreadIncrements(pulse, sampleItems, '2026-12-29T00:00:00Z'), 1);
  assert.equal(countUnreadIncrements(pulse, sampleItems, '2026-12-29T08:00:00Z'), 0);

  // Daily brief plain-text generator (Hook A / Hook 3)
  const brief = buildDailyBriefText({
    hourlyPulse: pulse,
    frontpage: { cover: { headline: '具身智能四条主线工程实测报告' } },
    deadlines: [{ code: '2026-0576T-SJ', title: '人形机器人 数据采集技术要求', deadline: '2027-01-21', days_left: 23 }],
    items: sampleItems,
    refDate: '2026-12-29',
    origin: 'https://robotics.elizen.me',
  });
  assert.ok(brief.includes('【具身智能雷达 · 每日重点简报】2026-12-29（最近同步 15:35）'));
  assert.ok(brief.includes('人形机器人 数据采集技术要求'));
  assert.ok(brief.includes('剩 23 天'));
  assert.ok(brief.includes('https://robotics.elizen.me/'));
  for (const w of BANNED_AI_SMELL_WORDS) {
    assert.equal(brief.includes(w), false, `Daily brief must not contain banned word: ${w}`);
  }

  // Per-tab rollups across all 4 tabs
  for (const tabKey of ['framework', 'market', 'standards', 'videos']) {
    const rollup = buildClientTabRollup(tabKey, {
      hourlyPulse: pulse,
      items: sampleItems,
      standardsPool: sampleItems,
      generatedAt: '2026-12-29T07:35:00Z',
      refDate: '2026-12-29',
    });
    assert.ok(rollup.summary.length > 0);
    assert.ok(Array.isArray(rollup.latest_items));
  }
});

test('Watchlist helpers (toggleWatchlistEntry, matchesWatchlist) and RFC 5545 buildDeadlineIcs work deterministically', () => {
  let wl = [];
  wl = toggleWatchlistEntry(wl, { key: 'oem:宇树科技 (Unitree)', kind: 'oem', id: '宇树科技 (Unitree)', label: '宇树科技 (Unitree)' });
  wl = toggleWatchlistEntry(wl, { key: 'standard:std-0576', kind: 'standard', id: 'std-0576', label: '人形机器人 数据采集技术要求', deadline: '2027-01-21' });
  assert.equal(wl.length, 2);

  // Matches watched OEM by company token
  const unitreeNews = normalizeItem({
    id: 'news-u1',
    title: '宇树 G1-D 轮式双臂进入汽配产线多工位实测',
    track: 'industry',
    relevance: 'core',
  });
  assert.equal(matchesWatchlist(unitreeNews, wl), true);

  // Matches watched standard by ID
  const stdItem = normalizeItem({ id: 'std-0576', title: '人形机器人 数据采集技术要求', track: 'standard', relevance: 'core' });
  assert.equal(matchesWatchlist(stdItem, wl), true);

  // Toggling again removes entry
  wl = toggleWatchlistEntry(wl, { key: 'standard:std-0576' });
  assert.equal(wl.length, 1);
  assert.equal(matchesWatchlist(stdItem, wl), false);

  // Filter shipments by watched OEM
  const watchedShips = filterMarketShipments(FRAMEWORK_FALLBACK.market_ledgers.shipments, { filter: 'watched', watchlist: wl });
  assert.equal(watchedShips.length, 1);
  assert.ok(watchedShips[0].company.includes('宇树'));

  // RFC 5545 .ics calendar file generation with 3-day advance alarm
  const ics = buildDeadlineIcs({
    id: 'std-0576',
    code: '2026-0576T-SJ',
    title: '人形机器人 数据采集技术要求',
    status: '正在审批',
    org: '工业和信息化部',
    deadline: '2027-01-21',
  }, 'https://robotics.elizen.me');
  assert.ok(ics.startsWith('BEGIN:VCALENDAR\r\n'));
  assert.ok(ics.includes('DTSTART;VALUE=DATE:20270121\r\n'));
  assert.ok(ics.includes('DTEND;VALUE=DATE:20270122\r\n'));
  assert.ok(ics.includes('SUMMARY:【征求意见截止】[2026-0576T-SJ] 人形机器人 数据采集技术要求\r\n'));
  assert.ok(ics.includes('TRIGGER:-P3D\r\n'));
  assert.ok(ics.endsWith('END:VCALENDAR\r\n'));
  assert.equal(buildDeadlineIcs({ title: '无截止日期条目' }), '');
});

/* ==========================================================================
   5. Plain-Chinese Industry Judgment, Shipments/Funding, Taxonomy & Theses
   ========================================================================== */

test('Plain-Chinese diagnosis labels, AGI impact zones, FRAMEWORK_FALLBACK, and CSV/MD exports match Round 4 contract', () => {
  assert.deepEqual(DIAGNOSIS_PLAIN_LABELS, {
    inflection: '开始落地',
    engineering_gap: '卡在工程关',
    stack_shift: '路线在变',
    hype_risk: '宣传过热',
  });
  assert.deepEqual(AGI_IMPACT_ZONES, ['通用模型就能做', '需要软硬结合改造', '真机与物理硬门槛']);
  assert.equal(normalizeDiagnosisLabel('inflection', '旧标签'), '开始落地');
  assert.equal(normalizeDiagnosisLabel('engineering_gap'), '卡在工程关');
  assert.equal(normalizeAgiZoneLabel('真机与物理硬门槛'), '真机与物理硬门槛');

  const pillars = normalizeFrontpagePillars(null, FRAMEWORK_FALLBACK);
  assert.deepEqual(pillars.map((p) => p.name), ['前沿技术', '产业与资本', '政策法规', '标准体系']);

  const inflections = filterFrameworkMatrix(FRAMEWORK_FALLBACK.cross_matrix, { diagnosis: 'inflection' });
  assert.ok(inflections.length >= 2);
  assert.ok(inflections.every((r) => r.diagnosis === '开始落地'));

  const cnShips = filterMarketShipments(FRAMEWORK_FALLBACK.market_ledgers.shipments, { filter: 'cn' });
  assert.ok(cnShips.length >= 4);
  const csv = buildMarketShipmentsCsv(cnShips);
  assert.ok(csv.startsWith('\uFEFF厂商,地区,主力机型'));
  const md = buildMarketShipmentsMarkdown(cnShips, '2026-12-29');
  assert.ok(md.includes('# 具身智能与人形机器人厂商实际出货与商业交付核实台账'));

  const fwMd = buildFrameworkMatrixMarkdown(FRAMEWORK_FALLBACK.cross_matrix, '2026-12-29');
  assert.ok(fwMd.includes('# 具身智能细分赛道逐项判断底稿'));
});

test('TAXONOMY_PILLARS_SPEC (50 subcategories), evaluateClientCompliance, filterTheses, and monetization tiers (0 / 299 / 2999) pass', () => {
  assert.equal(TAXONOMY_PILLARS_SPEC.length, 6);
  const totalSubs = TAXONOMY_PILLARS_SPEC.reduce((acc, p) => acc + p.subcategories.length, 0);
  assert.equal(totalSubs, 50);

  const tax = buildClientTaxonomyFallback([], '2026-12-29');
  assert.equal(tax.summary.total_subcategories, 50);

  const cnBiped = evaluateClientCompliance(tax, {
    morphology: 'biped_humanoid',
    market: 'cn',
    subsystems: ['safety_electrical', 'battery_power', 'model_ota'],
  }, [], '2026-12-29');
  assert.equal(cnBiped.ok, true);
  assert.ok(cnBiped.mandatory_count >= 3);
  assert.ok(buildComplianceMarkdown(cnBiped).includes('双足通用人形整机'));
  assert.ok(buildComplianceCsv(cnBiped).startsWith('\uFEFF规则编号'));

  const theses = [
    {
      id: 't1',
      slug: 'llm-vs-dedicated-vla',
      lens: 'agi',
      category: '模型路线',
      title: '通用大模型是否会替代专用 VLA？',
      verdict: '分层协作',
      pro_evidence: [{ claim: 'ProDigi 在 57 关节灵巧手取得 94.2%', source: 'arXiv:2612.41434v1' }],
      counter_evidence: [],
      watch_metrics: ['实时真机中位等待时长'],
      related_standards: ['2026006743'],
    },
  ];
  assert.equal(filterTheses(theses, { lens: 'agi', query: 'ProDigi' }).length, 1);

  const md = [
    '# 专题标题',
    '**统计周期**：2026-12-18 ~ 2026-12-24 | **全文归档**：12 条',
    '> 核心判断。',
    '| 维度 | 结论 |',
    '| :--- | :--- |',
    '| 模型 | 视频监督胜出 |',
  ].join('\n');
  assert.equal(sanitizeEditorialLines(md).some((l) => l.text.includes('统计周期')), false);
  assert.equal(parseEditorialBlocks(md).some((b) => b.kind === 'table'), true);

  // Safe inline Markdown link preservation & pure-DOM XSS rejection
  const linkMd = '参考[《数据采集技术要求》](https://std.miit.gov.cn/#/ShowMoreView/3?code=2026-0576T-SJ)与[恶意链接](javascript:alert(1))。';
  const linkBlocks = parseEditorialBlocks(linkMd);
  assert.equal(linkBlocks.length, 1);
  assert.equal(linkBlocks[0].text.includes('](https://std.miit.gov.cn/'), true);

  const mockChildren = [];
  const mockDoc = {
    createTextNode: (t) => ({ nodeType: 3, textContent: t }),
    createElement: (tag) => ({ tagName: tag.toUpperCase(), className: '', href: '', target: '', rel: '', textContent: '' }),
  };
  const mockParent = {
    ownerDocument: mockDoc,
    appendChild: (node) => mockChildren.push(node),
  };
  appendInlineRichText(mockParent, linkBlocks[0].text);
  const anchor = mockChildren.find((n) => n.tagName === 'A');
  assert.ok(anchor, 'valid https Markdown link must render as <a> element');
  assert.equal(anchor.className, 'ed-inline-link');
  assert.equal(anchor.target, '_blank');
  assert.equal(anchor.rel, 'noopener noreferrer');
  assert.equal(anchor.href, 'https://std.miit.gov.cn/#/ShowMoreView/3?code=2026-0576T-SJ');
  assert.equal(anchor.textContent, '《数据采集技术要求》');
  assert.equal(mockChildren.filter((n) => n.tagName === 'A').length, 1, 'javascript: link must be downgraded to plain text');
  assert.equal(mockChildren.some((n) => n.nodeType === 3 && n.textContent === '恶意链接'), true);

  assert.equal(AI_PROTOCOL_ENDPOINTS.some((e) => e.path === '/data/standards.json'), true);
  assert.equal(AI_PROTOCOL_ENDPOINTS.some((e) => e.path === '/data/framework.json'), true);
  assert.equal(PLAYGROUND_ENDPOINTS.some((e) => e.path === '/api/v1/standards'), true);
  assert.equal(MCP_TOOLS_CATALOG.length, 10);

  // Round 4 Monetization Pivot: ¥0 Free Everything else · ¥299/yr Personal Deep Reports · ¥2,999/yr Team
  assert.equal(SUBSCRIPTION_TIERS.length, 3);
  assert.deepEqual(SUBSCRIPTION_TIERS.map((t) => t.price_cny), [0, 299, 2999]);
  assert.equal(daysUntilDeadline('2027-01-10', '2026-12-26'), 15);
});

/* ==========================================================================
   6. Static Security, Emil Kowalski Motion Polish & ZERO-AI-JARGON Audit
   ========================================================================== */

test('production frontend has ZERO forbidden DOM APIs, ZERO 23 banned AI-jargon words, unlocked standards, and Emil Kowalski motion rules', () => {
  const jsSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/app.js'), 'utf-8');
  const htmlSrc = fs.readFileSync(path.join(SITE_DIR, 'index.html'), 'utf-8');
  const cssSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/app.css'), 'utf-8');
  const fontsCssSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/fonts.css'), 'utf-8');
  const swSrc = fs.readFileSync(path.join(SITE_DIR, 'sw.js'), 'utf-8');

  // 1. Strict zero-occurrence check for banned DOM APIs in app.js (even inside comments)
  for (const banned of ['inner' + 'HTML', 'outer' + 'HTML', 'insertAdjacent' + 'HTML', 'document.' + 'write']) {
    assert.equal(jsSrc.includes(banned), false, `app.js must contain zero occurrences of ${banned}`);
  }
  assert.equal(htmlSrc.includes('document.write'), false, 'index.html must never call document.write');

  // 2. Strict ZERO hits for ALL 23 banned AI-smell words across index.html, app.js, app.css, sw.js, and test_ui.mjs itself
  const testUiSrc = fs.readFileSync(fileURLToPath(import.meta.url), 'utf-8');
  assert.equal(BANNED_AI_SMELL_WORDS.length, 23);
  for (const word of BANNED_AI_SMELL_WORDS) {
    assert.equal(htmlSrc.includes(word), false, `site/index.html must contain ZERO hits for banned AI word: ${word}`);
    assert.equal(jsSrc.includes(word), false, `site/assets/app.js must contain ZERO hits for banned AI word: ${word}`);
    assert.equal(cssSrc.includes(word), false, `site/assets/app.css must contain ZERO hits for banned AI word: ${word}`);
    assert.equal(swSrc.includes(word), false, `site/sw.js must contain ZERO hits for banned AI word: ${word}`);
    assert.equal(testUiSrc.includes(word), false, `tests/test_ui.mjs must contain ZERO literal hits for banned AI word: ${word}`);
  }

  // 3. Plain-Chinese 7-view 具身纪要 navigation shell & .pro-dot on 深度研报 AND 数据接口 (NOT on 标准体系)
  assert.equal(htmlSrc.includes('具身纪要'), true);
  for (const navLabel of ['首页', '前沿技术', '产业与资本', '政策法规', '标准体系', '深度研报', '数据接口']) {
    assert.equal(htmlSrc.includes(navLabel), true, `index.html must include nav item: ${navLabel}`);
  }
  assert.equal(/data-view="standards">[^<]*<span class="pro-dot"/.test(htmlSrc), false, 'standards tab must NOT have .pro-dot');
  assert.equal(/data-view="reports">深度研报\s*<span class="pro-dot"/.test(htmlSrc), true, 'reports tab MUST have .pro-dot');
  assert.equal(/data-view="agent">数据接口\s*<span class="pro-dot"/.test(htmlSrc), true, 'agent API tab MUST have .pro-dot');
  assert.equal(htmlSrc.includes('id="btn-watchlist"'), true, 'index.html must include topbar #btn-watchlist button');
  assert.equal(htmlSrc.includes('¥299'), true, 'index.html must show ¥299/年 personal plan');
  assert.equal(htmlSrc.includes('¥2,999'), true, 'index.html must show ¥2,999/年 team plan');
  // Confirm home feed no longer renders hourly pulse bar, daily brief copy, or email subscribe bar
  const renderFeedBody = jsSrc.match(/function renderFeed\(canvas\)[\s\S]*?function renderFramework\(/);
  assert.ok(renderFeedBody);
  assert.equal(renderFeedBody[0].includes('makeHourlyPulseSection('), false, 'renderFeed must NOT render hourly pulse bar');
  assert.equal(renderFeedBody[0].includes('makeLeadSubscribeBar('), false, 'renderFeed must NOT render email subscribe bar');
  assert.equal(renderFeedBody[0].includes('fp-dossiers'), false, 'renderFeed must NOT render duplicate 3-card dossiers bar');

  // 4. Verify renderStandards and openItemSheet have ZERO paywall gates
  const stdSectionMatch = jsSrc.match(/function renderStandards\(canvas[^)]*\)[\s\S]*?function renderReports\(canvas/);
  assert.ok(stdSectionMatch, 'renderStandards section should exist');
  assert.equal(stdSectionMatch[0].includes('buildReportSubscribeGate'), false, 'renderStandards must have ZERO paywall gates');
  assert.equal(stdSectionMatch[0].includes('openSubModal'), false, 'renderStandards must never trigger openSubModal');

  const itemSheetMatch = jsSrc.match(/function openItemSheet\(rawIt\)[\s\S]*?function openWatchlistSheet\(\)/);
  assert.ok(itemSheetMatch, 'openItemSheet section should exist');
  assert.equal(itemSheetMatch[0].includes('openSubModal'), false, 'openItemSheet must unlock full drafting orgs & timeline for all visitors');

  // 5. Self-hosted fonts & Emil Kowalski Design Engineering checks on app.css
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(htmlSrc), false);
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(cssSrc), false);
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(fontsCssSrc), false);
  assert.equal(cssSrc.includes('/assets/fonts/'), false, 'app.css must use zero-network native system font stacks for instant Mainland load');
  assert.equal(/youtube\.com|youtube-nocookie\.com|ytimg\.com/.test(htmlSrc), false, 'index.html must have zero external YouTube blocking subresources on initial load');
  assert.equal(jsSrc.includes('youtube.com/embed'), false, 'app.js must only use privacy-enhanced youtube-nocookie.com gated by probeYouTubeAccess');
  assert.equal(jsSrc.includes('probeYouTubeAccess'), true, 'app.js must gate overseas YouTube embeds behind reachability probe');
  assert.equal(fs.existsSync(path.join(SITE_DIR, 'assets/fonts/noto-serif-sc-ui.woff2')), true);

  assert.equal(cssSrc.includes('--ease-out: cubic-bezier(0.23, 1, 0.32, 1)'), true);
  assert.equal(cssSrc.includes('--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)'), true);
  assert.equal(/transition\s*:[^;]*\ball\b/i.test(cssSrc), false, 'app.css must have zero transition: all');
  assert.equal(/(?:transition|animation)[^;]*\bease-in\b(?!-out)/i.test(cssSrc), false, 'app.css must have zero ease-in');
  assert.equal(cssSrc.includes('scale(0.97)'), true);
  assert.equal(cssSrc.includes('@media (hover: hover) and (pointer: fine)'), true);
  assert.equal(cssSrc.includes('@media (prefers-reduced-motion: reduce)'), true);
  assert.equal(/#cmd-dialog[\s\S]*?transition:\s*none/m.test(cssSrc), true);

  // 6. Service Worker & backstage wording checks
  assert.equal(swSrc.includes("'/api/'"), true);
  assert.equal(swSrc.includes("'/data/'"), true);
  for (const forbidden of ['信源健康度', '同步于', '个信源', '数据口径', '本轮新发现']) {
    assert.equal(htmlSrc.includes(forbidden), false, `index.html must not contain backstage phrase: ${forbidden}`);
  }
  for (const kitchen of ['本雷达库', '雷达库', '每小时增量', '实时快照', '防遗漏盲区', '仅保留 1 篇', '唯一免费样板', '并入标准体系', '分离呈现', '免费体验 1 篇']) {
    assert.equal(htmlSrc.includes(kitchen), false, `index.html must not leak kitchen/meta phrase: ${kitchen}`);
    assert.equal(jsSrc.includes(kitchen), false, `app.js must not leak kitchen/meta phrase: ${kitchen}`);
  }
});
