import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  PAGE_SIZE,
  TRACK_META,
  TRACK_ORDER,
  CAPITAL_TAGS,
  DOWNVOTE_REASONS,
  PROTECTED_CORE_TERMS,
  isLocalHostname,
  isBackstageMode,
  safeExternalUrl,
  escapeHtml,
  formatDateShort,
  formatDateTimeCST,
  formatLatency,
  normalizeLevel,
  normalizeStatusMeta,
  normalizeDraftingOrgs,
  getCapitalTags,
  getFeedbackKey,
  normalizeItem,
  normalizeSource,
  normalizeFeedbackProfile,
  mergeFeedbackVotes,
  extractDownweightTokens,
  computeClientFeedbackProfile,
  applyFeedbackToItem,
  buildFeedbackExportPayload,
  buildGitHubFeedbackSyncUrl,
  resolveDefaultRelevance,
  computeTrackCounts,
  computeRelevanceCounts,
  computeSourceHealthSummary,
  matchesQuery,
  matchesStatusFilter,
  filterItems,
  compareStandardCodes,
  sortItems,
  sortSources,
  paginateItems,
  findItemForChange,
  normalizeDigestsPayload,
  parseInlineMarkdown,
  parseMarkdownToAst,
  renderMarkdownToFragment,
  prepareDigestDisplay,
  renderAstToFragment,
} from '../site/assets/app.js';

const MOCK_RAW_ITEMS = [
  {
    id: '1',
    project_key: 'GB/T 48316-2026',
    track: 'standard',
    relevance: 'core',
    level: '国家标准',
    std_code: 'GB/T 48316-2026',
    plan_code: '20263154-T-604',
    status: '即将实施',
    title: '人形机器人 通用安全技术要求',
    summary: '规定了人形机器人机械安全、电气安全与人机协作安全要求。',
    org: '全国机器人标准化技术委员会 (SAC/TC591)',
    drafting_orgs: ['北京人形机器人创新中心', '电子标准院', '宇树科技'],
    published_at: '2026-12-10',
    first_seen: '2026-12-11T02:00:00Z',
    last_seen: '2026-12-16T06:00:00Z',
    source_id: 'samr-gb-std',
    source_name: '全国标准信息公共服务平台',
    url: 'https://std.samr.gov.cn/gb/search/gbDetailed?id=12345',
    attachments: [
      { label: '征求意见稿 (PDF)', url: 'https://std.samr.gov.cn/files/draft.pdf' },
      { label: '恶意附件', url: 'javascript:alert(1)' },
    ],
    tags: ['人形机器人', '安全规范'],
    is_new: true,
    events: [
      { date: '2026-08-01', type: '征求意见', source_name: '全国标准信息公共服务平台', url: 'https://std.samr.gov.cn/1' },
      { date: '2026-12-10', type: '即将实施', source_name: '全国标准信息公共服务平台', url: 'https://std.samr.gov.cn/2' },
    ],
  },
  {
    id: '2',
    project_key: '20269000-T-339',
    track: 'standard',
    relevance: 'core',
    level: '国标',
    std_code: 'GB/T 9000-2025',
    plan_code: '20269000-T-339',
    status: '征求意见',
    title: '人工智能 具身智能 智能化分级',
    summary: '定义具身智能系统的感知、决策与执行分级指标体系。',
    org: '全国信标委 (SAC/TC28)',
    drafting_orgs: '中国电子技术标准化研究院、清华大学、华为技术有限公司',
    published_at: '2026-12-10',
    first_seen: '2026-12-10T01:00:00Z',
    last_seen: '2026-12-16T06:00:00Z',
    source_id: 'samr-gb-plan',
    source_name: '全国标准信息公共服务平台（计划）',
    url: 'https://std.samr.gov.cn/gb/search/gbDetailed?id=9000',
    attachments: [],
    tags: ['具身智能', '智能化分级'],
    is_new: false,
    events: [],
  },
  {
    id: '3',
    project_key: 'tc28-meeting-202612',
    track: 'committee',
    relevance: 'core',
    level: '标委会',
    std_code: '',
    plan_code: '',
    status: '动态',
    title: '工信部人形机器人与具身智能标委会年度工作会议召开',
    summary: '审议2027年具身智能标准体系建设路线图。',
    org: '工信部人形机器人与具身智能标委会',
    drafting_orgs: [],
    published_at: '',
    first_seen: '2026-12-15T10:00:00+08:00',
    last_seen: '2026-12-16T14:00:00+08:00',
    source_id: 'miit-tc8',
    source_name: '工信部科技司',
    url: 'https://www.miit.gov.cn/article/20261215.html',
    attachments: [],
    tags: ['标委会', '人形机器人'],
    is_new: true,
    events: [],
  },
  {
    id: '4',
    project_key: 'policy-samr-2026',
    track: 'policy',
    relevance: 'related',
    level: '行业标准',
    std_code: '',
    plan_code: '2026-0112T-SJ',
    status: '正在审批',
    title: '智能制造与工业机器人标准体系建设指南',
    summary: '推动工业机器人与智能装备关键标准制修订。',
    org: '国家市场监管总局标准技术管理司',
    drafting_orgs: [],
    published_at: '2026-12-10',
    first_seen: '2026-12-12T08:00:00+08:00',
    last_seen: '2026-12-16T14:00:00+08:00',
    source_id: 'samr-policy',
    source_name: '市场监管总局标准技术司',
    url: 'https://www.samr.gov.cn/bzjss/tzgg/art/2026/policy.html',
    attachments: [],
    tags: ['机器人', '标准体系'],
    is_new: false,
    events: [],
  },
  {
    id: '5',
    project_key: 'arxiv-2612.01234',
    track: 'tech',
    relevance: 'core',
    level: '论文',
    std_code: '',
    plan_code: '',
    status: '已发布',
    title: 'DexVLA: Vision-Language-Action Policy for Dexterous Humanoid Manipulation',
    summary: 'A unified VLA architecture for bimanual dexterous hands.',
    org: 'arXiv cs.RO',
    drafting_orgs: [],
    published_at: '2026-12-14',
    first_seen: '2026-12-15T01:00:00Z',
    last_seen: '2026-12-16T01:00:00Z',
    source_id: 'arxiv-ro',
    source_name: 'arXiv Robotics',
    url: 'https://arxiv.org/abs/2612.01234',
    attachments: [],
    tags: ['VLA', '灵巧手', 'humanoid'],
    is_new: false,
    events: [],
  },
  {
    id: '6',
    project_key: 'industry-unitree-series-c',
    track: 'industry',
    relevance: 'core',
    level: '产业',
    std_code: '',
    plan_code: '',
    status: '融资',
    title: '宇树科技完成新一轮战略融资，加速人形机器人量产交付',
    summary: '聚焦核心关节供应链与规模化商业部署。',
    org: '宇树科技',
    drafting_orgs: [],
    published_at: '2026-12-16',
    first_seen: '2026-12-16T09:00:00+08:00',
    last_seen: '2026-12-16T14:00:00+08:00',
    source_id: 'qbitai-rss',
    source_name: '量子位',
    url: 'https://www.qbitai.com/2026/12/unitree-funding.html',
    attachments: [],
    tags: ['人形机器人', '融资', '量产', '供应链'],
    is_new: true,
    events: [],
  },
];

const NORMALIZED_ITEMS = MOCK_RAW_ITEMS.map(normalizeItem);

/* ==========================================================================
   Helper: Minimal Fake DOM for Testing Strictly XSS-Safe Markdown Rendering
   ========================================================================== */

function createFakeDoc() {
  class FakeNode {
    constructor(nodeType, tagName = null, text = '') {
      this.nodeType = nodeType;
      this.tagName = tagName ? tagName.toLowerCase() : null;
      this.childNodes = [];
      this.style = {};
      this.className = '';
      this.href = '';
      this.target = '';
      this.rel = '';
      this._text = text;
    }

    appendChild(child) {
      if (child.nodeType === 11) {
        for (const c of child.childNodes) this.childNodes.push(c);
        child.childNodes = [];
      } else {
        this.childNodes.push(child);
      }
      return child;
    }

    set textContent(val) {
      this.childNodes = [];
      this._text = String(val ?? '');
    }

    get textContent() {
      if (this.nodeType === 3) return this._text;
      if (this.childNodes.length === 0) return this._text;
      return this.childNodes.map((c) => c.textContent).join('');
    }
  }

  return {
    createDocumentFragment: () => new FakeNode(11),
    createElement: (tag) => new FakeNode(1, tag),
    createTextNode: (text) => new FakeNode(3, null, String(text ?? '')),
  };
}

function collectNodes(root, predicate, acc = []) {
  if (!root) return acc;
  if (predicate(root)) acc.push(root);
  for (const ch of root.childNodes || []) {
    collectNodes(ch, predicate, acc);
  }
  return acc;
}

/* ==========================================================================
   1. URL Safety, Hostname Check & XSS Escaping Tests
   ========================================================================== */

test('isLocalHostname matches only localhost and 127.0.0.1 to prevent remote API 404 probes', () => {
  assert.equal(isLocalHostname('localhost'), true);
  assert.equal(isLocalHostname('127.0.0.1'), true);
  assert.equal(isLocalHostname('robotics.elizen.me'), false);
  assert.equal(isBackstageMode('127.0.0.1'), true);
  assert.equal(isBackstageMode('localhost'), true);
  assert.equal(isBackstageMode('robotics.elizen.me'), false);
  assert.equal(isBackstageMode('elizen.github.io'), false);
  assert.equal(isLocalHostname('LOCALHOST'), true);
  assert.equal(isLocalHostname('elizen.github.io'), false);
  assert.equal(isLocalHostname('radar.example.com'), false);
  assert.equal(isLocalHostname(''), false);
  assert.equal(isLocalHostname(null), false);
});

test('safeExternalUrl accepts valid http and https URLs', () => {
  assert.equal(
    safeExternalUrl('https://std.samr.gov.cn/gb/search/gbDetailed?id=123#top'),
    'https://std.samr.gov.cn/gb/search/gbDetailed?id=123#top',
  );
  assert.equal(
    safeExternalUrl('  http://nits.org.cn:8080/tc28/news.shtml  '),
    'http://nits.org.cn:8080/tc28/news.shtml',
  );
  assert.equal(
    safeExternalUrl('https://www.iso.org/committee/5915511.html?q=robotics'),
    'https://www.iso.org/committee/5915511.html?q=robotics',
  );
});

test('safeExternalUrl rejects dangerous protocols, userinfo @, backslashes, and control chars', () => {
  const malicious = [
    'javascript:alert(1)',
    'JAVASCRIPT:void(0)',
    '  javascript:alert(document.cookie)',
    'data:text/html,<script>alert(1)</script>',
    'vbscript:msgbox(1)',
    'file:///etc/passwd',
    'ftp://files.example.com/std.pdf',
    'blob:https://example.com/uuid',
    'https://user:pass@std.samr.gov.cn/page',
    'https://attacker@std.samr.gov.cn/page',
    'https://@std.samr.gov.cn/page',
    'https://std.samr.gov.cn\\@evil.com/page',
    'https://std.samr.gov.cn/\r\nSet-Cookie:evil=1',
    'https://std.samr.gov.cn/\x00test',
    'https://std.samr.gov.cn/\tbad',
    '//evil.com/protocol-relative',
    '/relative/path',
    '',
    '   ',
    null,
    undefined,
    12345,
  ];
  for (const input of malicious) {
    assert.equal(safeExternalUrl(input), null, `Expected rejection for: ${String(input)}`);
  }
});

test('escapeHtml escapes all critical HTML characters safely', () => {
  assert.equal(
    escapeHtml(`<script>alert("x&y'z")</script>`),
    '&lt;script&gt;alert(&quot;x&amp;y&#39;z&quot;)&lt;/script&gt;',
  );
  assert.equal(escapeHtml(null), '');
  assert.equal(escapeHtml(undefined), '');
});

/* ==========================================================================
   2. Formatting & Normalization Tests (Including 5th Track `industry`)
   ========================================================================== */

test('formatDateShort preserves plain dates and converts ISO timestamps to CST', () => {
  assert.equal(formatDateShort('2026-12-10'), '2026-12-10');
  assert.equal(formatDateShort('2026/1/5'), '2026-01-05');
  assert.equal(formatDateShort('2026-12-16T18:30:00Z'), '2026-12-17');
  assert.equal(formatDateShort('2026-12-16T14:12:22+08:00'), '2026-12-16');
  assert.equal(formatDateShort(''), '');
});

test('formatDateTimeCST formats timestamps in UTC+8 cleanly', () => {
  assert.equal(formatDateTimeCST('2026-12-16T06:30:00Z'), '2026-12-16 14:30 CST');
  assert.equal(formatDateTimeCST('2026-12-16T14:12:22+08:00'), '2026-12-16 14:12 CST');
  assert.equal(formatDateTimeCST('2026-12-16 09:05:00'), '2026-12-16 09:05 CST');
  assert.equal(formatDateTimeCST('2026-12-16'), '2026-12-16');
  assert.equal(formatDateTimeCST(''), '—');
});

test('formatLatency renders ms and seconds cleanly', () => {
  assert.equal(formatLatency(342), '342 ms');
  assert.equal(formatLatency(1245), '1.25 s');
  assert.equal(formatLatency(0), '0 ms');
  assert.equal(formatLatency(null), '—');
  assert.equal(formatLatency(-10), '—');
});

test('normalizeLevel maps aliases to canonical Chinese standard levels', () => {
  assert.equal(normalizeLevel('国家标准'), '国标');
  assert.equal(normalizeLevel('GB/T'), '国标');
  assert.equal(normalizeLevel('行业标准'), '行标');
  assert.equal(normalizeLevel('YD/T'), '行标');
  assert.equal(normalizeLevel('团体标准'), '团标');
  assert.equal(normalizeLevel('ISO/IEC'), '国际');
  assert.equal(normalizeLevel('论文'), '论文');
});

test('normalizeStatusMeta maps standard & industry lifecycle stages to semantic tones', () => {
  assert.equal(normalizeStatusMeta('现行').tone, 'active');
  assert.equal(normalizeStatusMeta('政策发布').tone, 'active');
  assert.equal(normalizeStatusMeta('版本发布').tone, 'active');
  assert.equal(normalizeStatusMeta('新品发布').tone, 'active');
  assert.equal(normalizeStatusMeta('即将实施').tone, 'upcoming');
  assert.equal(normalizeStatusMeta('征求意见').tone, 'review');
  assert.equal(normalizeStatusMeta('正在审批').tone, 'review');
  assert.equal(normalizeStatusMeta('融资').tone, 'review');
  assert.equal(normalizeStatusMeta('拟立项').tone, 'draft');
  assert.equal(normalizeStatusMeta('废止').tone, 'deprecated');
  assert.equal(normalizeStatusMeta('预印本').tone, 'neutral');
  assert.equal(normalizeStatusMeta('').tone, 'neutral');
});

test('normalizeDraftingOrgs parses both arrays and delimited strings without duplicates', () => {
  assert.deepEqual(
    normalizeDraftingOrgs('电子标准院、清华大学，华为、清华大学'),
    ['电子标准院', '清华大学', '华为'],
  );
  assert.deepEqual(
    normalizeDraftingOrgs([' 单位A ', '', '单位B', '单位A']),
    ['单位A', '单位B'],
  );
  assert.deepEqual(normalizeDraftingOrgs(null), []);
});

test('5th track industry and capital sub-tags are normalized cleanly', () => {
  assert.deepEqual(TRACK_ORDER, ['committee', 'standard', 'policy', 'industry', 'tech']);
  assert.equal(TRACK_META.industry.label, '产业与资本');
  assert.equal(TRACK_META.industry.short, '产业');
  assert.deepEqual(CAPITAL_TAGS, ['融资', '并购', 'IPO', '量产', '商业化', '供应链', '新品发布']);

  const industryItem = NORMALIZED_ITEMS[5];
  assert.equal(industryItem.track, 'industry');
  assert.deepEqual(industryItem.capital_tags, ['融资', '量产', '供应链']);
  assert.deepEqual(getCapitalTags({ tags: ['ipo', '新品发布', '其他'] }), ['IPO', '新品发布']);
});

test('normalizeItem normalizes events descending and derives effective_date', () => {
  const item1 = NORMALIZED_ITEMS[0];
  assert.equal(item1.level_canonical, '国标');
  assert.equal(item1.effective_date, '2026-12-10');
  assert.equal(item1.events[0].date, '2026-12-10');
  assert.equal(item1.events[1].date, '2026-08-01');

  const item3 = NORMALIZED_ITEMS[2];
  assert.equal(item3.effective_date, '2026-12-15');
});

/* ==========================================================================
   3. 5-Track Counting & Source Health Summary Tests
   ========================================================================== */

test('computeTrackCounts and computeRelevanceCounts return exact per-track numbers across all 5 tracks', () => {
  const allCounts = computeTrackCounts(NORMALIZED_ITEMS, { relevance: 'all' });
  assert.deepEqual(allCounts, {
    all: 6,
    committee: 1,
    standard: 2,
    policy: 1,
    industry: 1,
    tech: 1,
  });

  const coreCounts = computeTrackCounts(NORMALIZED_ITEMS, { relevance: 'core' });
  assert.deepEqual(coreCounts, {
    all: 5,
    committee: 1,
    standard: 2,
    policy: 0,
    industry: 1,
    tech: 1,
  });

  assert.deepEqual(computeRelevanceCounts(NORMALIZED_ITEMS, { track: 'all' }), {
    core: 5,
    all: 6,
  });
  assert.deepEqual(computeRelevanceCounts(NORMALIZED_ITEMS, { track: 'industry' }), {
    core: 1,
    all: 1,
  });
});

test('resolveDefaultRelevance defaults to core when core items exist, else all', () => {
  assert.equal(resolveDefaultRelevance(NORMALIZED_ITEMS), 'core');
  assert.equal(
    resolveDefaultRelevance([normalizeItem({ title: 'only related', relevance: 'related' })]),
    'all',
  );
  assert.equal(resolveDefaultRelevance([]), 'all');
});

test('computeSourceHealthSummary calculates healthy, degraded, error states cleanly', () => {
  const healthySources = [
    normalizeSource({ id: 's1', name: 'S1', status: 'ok' }),
    normalizeSource({ id: 's2', name: 'S2', status: 'ok' }),
  ];
  const sOk = computeSourceHealthSummary(healthySources);
  assert.equal(sOk.overallStatus, 'ok');
  assert.equal(sOk.pillLabel, '2/2 信源正常');

  const mixedSources = [
    normalizeSource({ id: 's1', name: 'S1', status: 'ok' }),
    normalizeSource({ id: 's2', name: 'S2', status: 'degraded' }),
    normalizeSource({ id: 's3', name: 'S3', status: 'error', consecutive_failures: 3 }),
  ];
  const sErr = computeSourceHealthSummary(mixedSources);
  assert.equal(sErr.overallStatus, 'error');
  assert.equal(sErr.ok, 1);
  assert.equal(sErr.degraded, 1);
  assert.equal(sErr.error, 1);
  assert.equal(sErr.pillLabel, '1/3 正常 · 1 降级 · 1 异常');

  const fromMeta = computeSourceHealthSummary([], {
    healthy_sources: 10,
    degraded_sources: 2,
    error_sources: 0,
  });
  assert.equal(fromMeta.overallStatus, 'degraded');
  assert.equal(fromMeta.pillLabel, '10/12 正常 · 2 降级');
});

/* ==========================================================================
   4. Filtering, Sorting & Pagination Tests
   ========================================================================== */

test('matchesQuery performs multi-token case-insensitive search across all fields', () => {
  assert.equal(matchesQuery(NORMALIZED_ITEMS[0], '48316 宇树'), true);
  assert.equal(matchesQuery(NORMALIZED_ITEMS[0], '20263154-t-604'), true);
  assert.equal(matchesQuery(NORMALIZED_ITEMS[4], 'vla 灵巧手'), true);
  assert.equal(matchesQuery(NORMALIZED_ITEMS[5], '融资 供应链'), true);
  assert.equal(matchesQuery(NORMALIZED_ITEMS[0], '48316 不存在关键词'), false);
});

test('filterItems combines 5-track industry filter, relevance, level, status, source, onlyNew, hideDownvoted, and query', () => {
  assert.equal(filterItems(NORMALIZED_ITEMS, { track: 'industry', relevance: 'core' }).length, 1);
  assert.equal(filterItems(NORMALIZED_ITEMS, { track: 'standard', level: '国标' }).length, 2);
  assert.equal(filterItems(NORMALIZED_ITEMS, { relevance: 'core', onlyNew: true }).length, 3);
  assert.equal(
    filterItems(NORMALIZED_ITEMS, { track: 'all', status: '正在审批', relevance: 'all' }).length,
    1,
  );
  assert.equal(
    filterItems(NORMALIZED_ITEMS, { sourceId: 'arxiv-ro', query: 'dexterous' }).length,
    1,
  );
  assert.equal(matchesStatusFilter('征求意见中', '征求意见'), true);
  assert.equal(matchesStatusFilter('报批公示', '正在审批'), true);
});

test('compareStandardCodes sorts naturally and ranks coded items before uncoded items', () => {
  assert.ok(compareStandardCodes('GB/T 9000-2025', 'GB/T 48316-2026') < 0);
  assert.ok(compareStandardCodes('GB/T 48316-2026', '') < 0);
  assert.ok(compareStandardCodes('', '2026-0112T-SJ') > 0);
  assert.equal(compareStandardCodes('', ''), 0);
});

test('sortItems supports published_at, recommended, first_seen, and std_code without mutating input', () => {
  const snapshotIds = NORMALIZED_ITEMS.map((i) => i.id);

  // published_at: 2026-12-16 (6) -> 2026-12-15 (3) -> 2026-12-14 (5) -> 2026-12-10 ties (core 1, 2 ahead of related 4)
  const byPub = sortItems(NORMALIZED_ITEMS, 'published_at');
  assert.deepEqual(
    byPub.map((i) => i.id),
    ['6', '3', '5', '1', '2', '4'],
  );

  const byCode = sortItems(NORMALIZED_ITEMS, 'std_code');
  assert.deepEqual(
    byCode.slice(0, 3).map((i) => i.id),
    ['4', '2', '1'],
  );

  // recommended sort orders by effective_score DESC
  const scored = [
    { ...NORMALIZED_ITEMS[0], effective_score: 55 },
    { ...NORMALIZED_ITEMS[5], effective_score: 92 },
    { ...NORMALIZED_ITEMS[4], effective_score: 30 },
  ];
  assert.deepEqual(
    sortItems(scored, 'recommended').map((i) => i.id),
    ['6', '1', '5'],
  );

  assert.deepEqual(NORMALIZED_ITEMS.map((i) => i.id), snapshotIds);
});

test('sortSources ranks error -> degraded -> ok and higher consecutive_failures first', () => {
  const sources = [
    normalizeSource({ id: 'a', name: 'OK Source', status: 'ok', consecutive_failures: 0 }),
    normalizeSource({ id: 'b', name: 'Err 1', status: 'error', consecutive_failures: 1 }),
    normalizeSource({ id: 'c', name: 'Degraded', status: 'degraded', consecutive_failures: 0 }),
    normalizeSource({ id: 'd', name: 'Err 5', status: 'error', consecutive_failures: 5 }),
  ];
  assert.deepEqual(
    sortSources(sources).map((s) => s.id),
    ['d', 'b', 'c', 'a'],
  );
});

test('paginateItems slices cleanly and reports remaining count', () => {
  const many = Array.from({ length: 120 }, (_, idx) => ({ id: String(idx + 1) }));
  const page1 = paginateItems(many, PAGE_SIZE);
  assert.equal(page1.shown, 50);
  assert.equal(page1.remaining, 70);
  assert.equal(page1.hasMore, true);

  const page3 = paginateItems(many, 150);
  assert.equal(page3.shown, 120);
  assert.equal(page3.remaining, 0);
  assert.equal(page3.hasMore, false);
});

test('findItemForChange resolves existing radar items and builds safe fallback when absent', () => {
  const matched = findItemForChange(NORMALIZED_ITEMS, {
    project_key: 'GB/T 48316-2026',
    title: 'ignored title',
  });
  assert.equal(matched.id, '1');

  const synthetic = findItemForChange(NORMALIZED_ITEMS, {
    project_key: 'NEW-KEY-999',
    title: '新立项人形机器人灵巧手标准',
    old_status: '拟立项',
    new_status: '征求意见',
    changed_at: '2026-12-16T08:00:00+08:00',
    url: 'https://std.samr.gov.cn/example',
  });
  assert.equal(synthetic.project_key, 'NEW-KEY-999');
  assert.equal(synthetic.status, '征求意见');
  assert.equal(synthetic.events.length, 1);
  assert.equal(synthetic.events[0].type, '拟立项 → 征求意见');
});

/* ==========================================================================
   5. Feedback Merging, Client-Side Downweighting & Export Schema Tests
   ========================================================================== */

test('mergeFeedbackVotes merges item feedback, server votes, and localStorage overrides/clears', () => {
  const itemsWithEmbedded = [
    normalizeItem({
      project_key: 'k-server-down',
      title: 'Server Downvoted Item',
      source_id: 'src-a',
      track: 'industry',
      feedback: { vote: 'down', reason: '不相关' },
    }),
    normalizeItem({
      project_key: 'k-cleared',
      title: 'Item User Cleared Locally',
      source_id: 'src-b',
      track: 'tech',
      feedback: { vote: 'down', reason: '级别太低' },
    }),
  ];

  const serverVotes = {
    'k-server-up': {
      vote: 'up',
      reason: '',
      title: 'Important GB Standard',
      source_id: 'samr-gb-std',
      track: 'standard',
      tags: ['国家标准'],
      voted_at: '2026-12-20T08:00:00Z',
    },
  };

  const localStore = {
    version: 1,
    updated_at: '2026-12-24T10:00:00Z',
    votes: {
      'k-local-down': {
        vote: 'down',
        reason: '偏花边水文',
        title: '人形机器人春晚热舞花絮大合集',
        source_id: 'fluff-blog',
        track: 'industry',
        tags: ['人形机器人', '八卦'],
        voted_at: '2026-12-24T10:00:00Z',
      },
    },
    cleared: {
      'k-cleared': '2026-12-24T10:01:00Z',
    },
  };

  const merged = mergeFeedbackVotes(serverVotes, itemsWithEmbedded, localStore);
  assert.equal(merged['k-server-down'].vote, 'down');
  assert.equal(merged['k-server-up'].vote, 'up');
  assert.equal(merged['k-local-down'].vote, 'down');
  assert.equal(merged['k-local-down'].reason, '偏花边水文');
  assert.equal(merged['k-cleared'], undefined);
});

test('computeClientFeedbackProfile & applyFeedbackToItem downweight noisy sources/patterns while protecting core terms', () => {
  assert.deepEqual(DOWNVOTE_REASONS, ['不相关', '偏花边水文', '重复转载', '级别太低', '非关注领域']);

  const votes = {
    'fluff-1': {
      vote: 'down',
      reason: '偏花边水文',
      title: '人形机器人跨年晚会热舞花絮引热议',
      source_id: 'tabloid-feed',
      track: 'industry',
      tags: ['人形机器人', '花絮'],
      voted_at: '2026-12-24T01:00:00Z',
    },
    'fluff-2': {
      vote: 'down',
      reason: '偏花边水文',
      title: '某明星带货机器人热舞花絮刷屏',
      source_id: 'tabloid-feed',
      track: 'industry',
      tags: ['花絮'],
      voted_at: '2026-12-24T02:00:00Z',
    },
    'good-1': {
      vote: 'up',
      reason: '',
      title: 'GB/T 人形机器人安全国标正式发布',
      source_id: 'samr-gb-std',
      track: 'standard',
      tags: ['国家标准', '人形机器人'],
      voted_at: '2026-12-24T03:00:00Z',
    },
    'good-2': {
      vote: 'up',
      reason: '',
      title: '具身智能分级评价国家标准征求意见',
      source_id: 'samr-gb-std',
      track: 'standard',
      tags: ['国家标准', '具身智能'],
      voted_at: '2026-12-24T04:00:00Z',
    },
  };

  const profile = computeClientFeedbackProfile(votes);
  assert.equal(profile.stats.up_count, 2);
  assert.equal(profile.stats.down_count, 2);

  // Source downweighting & boosting
  assert.equal(profile.source_weights['tabloid-feed'].status, 'downweighted');
  assert.ok(profile.source_weights['tabloid-feed'].weight_delta <= -15);
  assert.equal(profile.source_weights['samr-gb-std'].status, 'boosted');
  assert.equal(profile.source_weights['samr-gb-std'].weight_delta, 8);

  // Core terms must NEVER appear in tag_weights or downweighted_patterns
  for (const term of PROTECTED_CORE_TERMS) {
    assert.equal(profile.tag_weights[term], undefined, `Protected tag penalized: ${term}`);
    assert.equal(
      profile.downweighted_patterns.some((p) => p.pattern.toLowerCase() === term.toLowerCase()),
      false,
      `Protected pattern penalized: ${term}`,
    );
  }
  assert.ok(profile.downweighted_patterns.some((p) => p.pattern.includes('热舞') || p.pattern.includes('花絮')));

  // Unvoted item from the same noisy source/pattern gets automatically downweighted live!
  const unvotedNoisy = normalizeItem({
    project_key: 'fluff-3',
    title: '另一条机器人热舞花絮短视频',
    source_id: 'tabloid-feed',
    source_name: '某娱乐号',
    track: 'industry',
    relevance: 'core',
    tags: ['花絮'],
  });
  const enrichedNoisy = applyFeedbackToItem(unvotedNoisy, votes, profile);
  assert.equal(enrichedNoisy.is_downvoted, false);
  assert.equal(enrichedNoisy.is_auto_downweighted, true);
  assert.ok(enrichedNoisy.effective_weight_delta < 0);
  assert.ok(enrichedNoisy.effective_downweight_reasons.length >= 2);

  // Explicitly downvoted item can be hidden with hideDownvoted filter
  const explicitlyDown = applyFeedbackToItem(
    normalizeItem({ project_key: 'fluff-1', title: 'fluff 1', source_id: 'tabloid-feed', track: 'industry', relevance: 'core' }),
    votes,
    profile,
  );
  assert.equal(explicitlyDown.is_downvoted, true);
  assert.equal(filterItems([explicitlyDown, enrichedNoisy], { hideDownvoted: true }).length, 1);

  // Protected tokens check on extractor
  const toks = extractDownweightTokens('人形机器人 国家标准 强标 娱乐八卦');
  assert.equal(toks.includes('人形机器人'), false);
  assert.equal(toks.includes('国家标准'), false);
  assert.equal(toks.includes('强标'), false);
});

test('buildFeedbackExportPayload produces valid config/feedback.json v1 schema and safe GitHub sync URL', () => {
  const votes = {
    'GB/T 48316-2026': {
      vote: 'up',
      reason: '',
      title: '人形机器人 通用安全技术要求',
      source_id: 'samr-gb-std',
      track: 'standard',
      tags: ['人形机器人'],
      voted_at: '2026-12-24T08:00:00Z',
    },
    'noise-1': {
      vote: 'down',
      reason: '偏花边水文',
      title: '某娱乐花边视频',
      source_id: 'noise-src',
      track: 'industry',
      tags: [],
      voted_at: '2026-12-24T08:05:00Z',
    },
    'invalid-entry': {
      vote: 'maybe',
      title: 'should be stripped',
    },
  };

  const payload = buildFeedbackExportPayload(votes);
  assert.equal(payload.version, 1);
  assert.ok(typeof payload.updated_at === 'string' && payload.updated_at.length > 10);
  assert.deepEqual(Object.keys(payload.votes).sort(), ['GB/T 48316-2026', 'noise-1']);
  assert.equal(payload.votes['noise-1'].reason, '偏花边水文');
  assert.equal(payload.votes['invalid-entry'], undefined);

  const profile = computeClientFeedbackProfile(payload.votes);
  const ghUrl = buildGitHubFeedbackSyncUrl(payload.votes, profile);
  assert.ok(safeExternalUrl(ghUrl), 'GitHub sync URL must pass safeExternalUrl');
  assert.ok(ghUrl.startsWith('https://github.com/elizen/embodied-standard-radar/issues/new?'));
  assert.ok(ghUrl.includes('feedback-sync'));
});

test('normalizeFeedbackProfile handles both array and object forms for patterns/tags', () => {
  const norm = normalizeFeedbackProfile({
    stats: { up_count: 3, down_count: 4 },
    source_weights: { s1: { up: 0, down: 3, down_rate: 1, weight_delta: -20, status: 'downweighted' } },
    tag_weights: { 花边: -10, 标准: { up: 2, down: 0, weight_delta: 5 } },
    downweighted_patterns: { 娱乐: -15, 搞笑: { count: 2, weight_delta: -12, reason: '偏花边水文' } },
    summary_lines: ['已降权 1 个信源'],
  });
  assert.equal(norm.stats.up_count, 3);
  assert.equal(norm.tag_weights['花边'].weight_delta, -10);
  assert.equal(norm.tag_weights['标准'].weight_delta, 5);
  assert.equal(norm.downweighted_patterns.length, 2);
});

/* ==========================================================================
   6. Digests Normalization & Strictly XSS-Safe Markdown Renderer Tests
   ========================================================================== */

test('normalizeDigestsPayload handles weekly/monthly items, section tags, Jina & PDF badges', () => {
  const parsed = normalizeDigestsPayload({
    generated_at: '2026-12-24T12:00:00Z',
    weekly: [
      {
        key: '2026-W52',
        period: 'weekly',
        title: '具身智能与标准动态周报 (2026-W52)',
        date_range: '2026-12-18 ~ 2026-12-24',
        item_count: 2,
        archived_count: 2,
        summary: '本周聚焦人形机器人安全国标与头部企业量产融资。',
        markdown: '# 周报\n\n正文段落。',
        items: [
          {
            rank: 1,
            project_key: 'GB/T 48316-2026',
            title: '人形机器人安全国标征求意见',
            track: 'standard',
            section: 'core',
            fetched_via: 'jina',
            local_attachments: ['sources/01_draft.pdf'],
            url: 'https://std.samr.gov.cn/gb/1',
          },
          {
            rank: 2,
            project_key: 'iso-tc299-1',
            title: 'ISO/TC 299 隐秘工作组动态',
            track: 'committee',
            section: 'under_the_radar',
            fetched_via: 'defuddle',
            local_attachments: [],
            url: 'https://www.iso.org/committee/5915511.html',
          },
        ],
      },
    ],
    monthly: [],
  });

  assert.equal(parsed.weekly.length, 1);
  assert.equal(parsed.monthly.length, 0);
  assert.equal(parsed.weekly[0].items[0].section, 'must_read');
  assert.equal(parsed.weekly[0].items[0].archive_badge, '已归档 · Jina');
  assert.equal(parsed.weekly[0].items[0].has_pdf, true);
  assert.equal(parsed.weekly[0].items[1].section, 'under_the_radar');
  assert.equal(parsed.weekly[0].items[1].archive_badge, '已归档 · Defuddle');
  assert.equal(parsed.weekly[0].items[1].has_pdf, false);

  // Graceful null handling
  const empty = normalizeDigestsPayload(null);
  assert.deepEqual(empty, { generated_at: '', weekly: [], monthly: [] });
});

test('parseMarkdownToAst and renderMarkdownToFragment render rich editorial Markdown safely', () => {
  const md = [
    '# 主标题',
    '',
    '## 二级标题',
    '',
    '这是包含 **粗体**、*斜体*、`行内代码` 以及 [官方标准链接](https://std.samr.gov.cn/gb/1) 的段落。',
    '',
    '> 关键判断：**国标安全红线** 已进入实质征求意见阶段。',
    '',
    '- 要点一',
    '  - 嵌套子说明',
    '- 要点二',
    '',
    '1. 第一步',
    '2. 第二步',
    '',
    '| 赛道 | 数量 | 趋势 |',
    '| --- | ---: | :---: |',
    '| 标准 | 12 | 上升 |',
    '| 产业 | 8 | 活跃 |',
    '',
    '---',
    '',
    '```json',
    '{"ok": true}',
    '```',
  ].join('\n');

  const ast = parseMarkdownToAst(md);
  assert.deepEqual(
    ast.map((b) => b.type),
    ['heading', 'heading', 'paragraph', 'blockquote', 'list', 'list', 'table', 'hr', 'code_block'],
  );

  const fakeDoc = createFakeDoc();
  const frag = renderMarkdownToFragment(md, fakeDoc);

  const headings = collectNodes(frag, (n) => /^h[1-4]$/.test(n.tagName || ''));
  assert.deepEqual(headings.map((h) => h.tagName), ['h1', 'h2']);
  assert.equal(headings[0].textContent, '主标题');

  const links = collectNodes(frag, (n) => n.tagName === 'a');
  assert.equal(links.length, 1);
  assert.equal(links[0].href, 'https://std.samr.gov.cn/gb/1');
  assert.equal(links[0].target, '_blank');
  assert.equal(links[0].rel, 'noopener noreferrer');

  const tables = collectNodes(frag, (n) => n.tagName === 'table');
  assert.equal(tables.length, 1);
  const ths = collectNodes(tables[0], (n) => n.tagName === 'th');
  assert.equal(ths.length, 3);
  assert.equal(ths[1].style.textAlign, 'right');
  assert.equal(ths[2].style.textAlign, 'center');

  const hrs = collectNodes(frag, (n) => n.tagName === 'hr');
  assert.equal(hrs.length, 1);

  const sublists = collectNodes(frag, (n) => n.tagName === 'ul' && n.className === 'md-sublist');
  assert.equal(sublists.length, 1);
  assert.equal(sublists[0].textContent, '嵌套子说明');
});

test('prepareDigestDisplay strips duplicate leading H1 and hides redundant header summary', () => {
  const dupDigest = {
    title: '具身智能与标准动态周报 · 2026年第52周',
    summary: '**主编寄语**：本周呈现三重结构性共振。',
    markdown: '# 具身智能与标准动态周报 · 2026年第52周\n\n> **主编寄语**：本周呈现三重结构性共振。\n\n## 一、核心必读\n\n正文。',
  };
  const prepared = prepareDigestDisplay(dupDigest);
  assert.equal(prepared.showHeaderSummary, false);
  assert.equal(prepared.blocks[0].type, 'blockquote');
  assert.equal(prepared.blocks.some((b) => b.type === 'heading' && b.level === 1), false);

  const frag = renderAstToFragment(prepared.blocks, createFakeDoc());
  assert.equal(collectNodes(frag, (n) => n.tagName === 'h1').length, 0);
  assert.equal(collectNodes(frag, (n) => n.tagName === 'blockquote').length, 1);

  // When markdown is absent or summary differs from opening block, keep header summary visible
  const noMdPrepared = prepareDigestDisplay({
    title: '月报',
    summary: '独立摘要内容',
    markdown: '',
  });
  assert.equal(noMdPrepared.showHeaderSummary, true);
  assert.equal(noMdPrepared.blocks.length, 0);
});

test('Markdown renderer strictly neutralizes XSS payloads (<script>, <img>, javascript:, data:, vbscript:)', () => {
  const xssMd = [
    '# <script>alert("xss-heading")</script> 报告',
    '',
    '<img src=x onerror=alert(1)> 正常文字 [点我触发](javascript:alert(1)) 和 **[数据协议](data:text/html,<script>alert(2)</script>)**',
    '',
    '> [VBScript](vbscript:msgbox(1)) 以及 ![恶意图](javascript:void(0))',
    '',
    '| 列 | 载荷 |',
    '| --- | --- |',
    '| XSS | <iframe src="javascript:alert(3)"></iframe> [坏链](javascript:alert(4)) |',
  ].join('\n');

  const fakeDoc = createFakeDoc();
  const frag = renderMarkdownToFragment(xssMd, fakeDoc);

  // ZERO executable tags or untrusted links may be created
  const forbiddenTags = collectNodes(frag, (n) =>
    ['script', 'img', 'iframe', 'svg', 'object', 'embed', 'style'].includes(n.tagName || ''),
  );
  assert.equal(forbiddenTags.length, 0, 'Must never create raw HTML tags from Markdown');

  const links = collectNodes(frag, (n) => n.tagName === 'a');
  assert.equal(links.length, 0, 'All javascript:/data:/vbscript: links must be neutralized');

  // Inline tokenizer also drops unsafe link nodes
  const inlineToks = parseInlineMarkdown('[evil](javascript:alert(1)) [ok](https://example.com)');
  assert.equal(inlineToks.filter((t) => t.type === 'link').length, 1);
  assert.equal(inlineToks.find((t) => t.type === 'link').href, 'https://example.com/');

  // Raw HTML stays harmless plain text
  assert.ok(frag.textContent.includes('<script>alert("xss-heading")</script>'));
  assert.ok(frag.textContent.includes('点我触发'));
});

test('site/assets/app.js never calls innerHTML, outerHTML, insertAdjacentHTML, or document.write', () => {
  const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const appJsSource = fs.readFileSync(path.join(rootDir, 'site', 'assets', 'app.js'), 'utf8');
  const stripped = appJsSource
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\/\/.*$/gm, '');
  assert.equal(/\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/.test(stripped), false);
});

test('every document.getElementById in site/assets/app.js exists in site/index.html', () => {
  const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const appJsSource = fs.readFileSync(path.join(rootDir, 'site', 'assets', 'app.js'), 'utf8');
  const htmlSource = fs.readFileSync(path.join(rootDir, 'site', 'index.html'), 'utf8');

  const idsInJs = new Set();
  for (const m of appJsSource.matchAll(/getElementById\(['"]([^'"]+)['"]\)/g)) {
    idsInJs.add(m[1]);
  }
  assert.ok(idsInJs.size > 30, 'Expected substantial DOM bindings in app.js');

  for (const id of idsInJs) {
    assert.ok(
      htmlSource.includes(`id="${id}"`),
      `DOM id="${id}" referenced in app.js is missing from site/index.html`,
    );
  }
});

/* ==========================================================================
   7. Live Snapshot Contract Verification (v1 & v2 Compatible)
   ========================================================================== */

test('live site/data JSON snapshot (when present) satisfies v2 UI contract and URL safety', () => {
  const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const dataDir = path.join(rootDir, 'site', 'data');
  const radarPath = path.join(dataDir, 'radar.json');
  if (!fs.existsSync(radarPath)) return;

  const meta = JSON.parse(fs.readFileSync(path.join(dataDir, 'meta.json'), 'utf8'));
  const radar = JSON.parse(fs.readFileSync(radarPath, 'utf8'));
  const sources = JSON.parse(fs.readFileSync(path.join(dataDir, 'sources.json'), 'utf8'));
  const changes = JSON.parse(fs.readFileSync(path.join(dataDir, 'changes.json'), 'utf8'));

  assert.ok(Array.isArray(radar.items), 'radar.json must contain items array');
  assert.ok(Array.isArray(sources.sources), 'sources.json must contain sources array');
  assert.ok(Array.isArray(changes.new_items), 'changes.json must contain new_items array');
  assert.ok(Array.isArray(changes.status_changes), 'changes.json must contain status_changes array');

  const items = radar.items.map(normalizeItem);
  const normSources = sources.sources.map(normalizeSource);
  const counts = computeTrackCounts(items, { relevance: 'all' });

  assert.equal(counts.all, items.length);
  if (meta.tracks) {
    assert.equal(counts.committee, meta.tracks.committee);
    assert.equal(counts.standard, meta.tracks.standard);
    assert.equal(counts.policy, meta.tracks.policy);
    assert.equal(counts.tech, meta.tracks.tech);
    if (typeof meta.tracks.industry === 'number') {
      assert.equal(counts.industry, meta.tracks.industry);
    }
  }

  const health = computeSourceHealthSummary(normSources, meta);
  assert.equal(health.total, normSources.length);

  for (const item of items) {
    assert.ok(getFeedbackKey(item), 'Every item must have a feedback key');
    if (item.url) {
      assert.ok(safeExternalUrl(item.url), `Invalid item URL: ${item.url}`);
    }
    for (const att of item.attachments) {
      assert.ok(safeExternalUrl(att.url), `Invalid attachment URL: ${att.url}`);
    }
  }
  for (const src of normSources) {
    if (src.homepage) {
      assert.ok(safeExternalUrl(src.homepage), `Invalid source homepage: ${src.homepage}`);
    }
  }

  // Optional v2 feedback_profile.json contract check
  const fbProfilePath = path.join(dataDir, 'feedback_profile.json');
  if (fs.existsSync(fbProfilePath)) {
    const rawProfile = JSON.parse(fs.readFileSync(fbProfilePath, 'utf8'));
    const normProfile = normalizeFeedbackProfile(rawProfile);
    assert.ok(typeof normProfile.stats.up_count === 'number');
    assert.ok(typeof normProfile.stats.down_count === 'number');
  }

  // Optional v2 digests.json contract check
  const digestsPath = path.join(dataDir, 'digests.json');
  if (fs.existsSync(digestsPath)) {
    const rawDigests = JSON.parse(fs.readFileSync(digestsPath, 'utf8'));
    const normDigests = normalizeDigestsPayload(rawDigests);
    const fakeDoc = createFakeDoc();
    for (const d of [...normDigests.weekly, ...normDigests.monthly]) {
      assert.ok(d.key, 'Every digest must have a key');
      assert.ok(Array.isArray(d.items), 'Every digest must have an items array');
      if (d.markdown) {
        const prepared = prepareDigestDisplay(d);
        assert.equal(
          prepared.blocks[0]?.type === 'heading' && prepared.blocks[0]?.level === 1,
          false,
          `Digest ${d.key} should deduplicate matching leading H1`,
        );
        const frag = renderAstToFragment(prepared.blocks, fakeDoc);
        assert.ok(frag.childNodes.length > 0, `Digest ${d.key} markdown must render blocks`);
        const forbidden = collectNodes(frag, (n) => ['script', 'img', 'iframe'].includes(n.tagName || ''));
        assert.equal(forbidden.length, 0, `Digest ${d.key} must contain zero unsafe tags`);
      }
      for (const di of d.items) {
        if (di.url) {
          assert.ok(safeExternalUrl(di.url), `Invalid digest item URL: ${di.url}`);
        }
        if (di.pdf_url) {
          assert.ok(safeExternalUrl(di.pdf_url), `Invalid digest PDF URL: ${di.pdf_url}`);
        }
      }
    }
  }
});
