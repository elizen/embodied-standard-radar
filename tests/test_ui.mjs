import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  PAGE_SIZE,
  safeExternalUrl,
  escapeHtml,
  formatDateShort,
  formatDateTimeCST,
  formatLatency,
  normalizeLevel,
  normalizeStatusMeta,
  normalizeDraftingOrgs,
  normalizeItem,
  normalizeSource,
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
];

const NORMALIZED_ITEMS = MOCK_RAW_ITEMS.map(normalizeItem);

/* ==========================================================================
   1. URL Safety & XSS Escaping Tests
   ========================================================================== */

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
   2. Formatting & Normalization Tests
   ========================================================================== */

test('formatDateShort preserves plain dates and converts ISO timestamps to CST', () => {
  assert.equal(formatDateShort('2026-12-10'), '2026-12-10');
  assert.equal(formatDateShort('2026/1/5'), '2026-01-05');
  // 18:30 UTC is 02:30 next day in CST (+08:00)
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

test('normalizeStatusMeta maps standard lifecycle stages to semantic tones', () => {
  assert.equal(normalizeStatusMeta('现行').tone, 'active');
  assert.equal(normalizeStatusMeta('政策发布').tone, 'active');
  assert.equal(normalizeStatusMeta('版本发布').tone, 'active');
  assert.equal(normalizeStatusMeta('即将实施').tone, 'upcoming');
  assert.equal(normalizeStatusMeta('征求意见').tone, 'review');
  assert.equal(normalizeStatusMeta('正在审批').tone, 'review');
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

test('normalizeItem normalizes events descending and derives effective_date', () => {
  const item1 = NORMALIZED_ITEMS[0];
  assert.equal(item1.level_canonical, '国标');
  assert.equal(item1.effective_date, '2026-12-10');
  assert.equal(item1.events[0].date, '2026-12-10');
  assert.equal(item1.events[1].date, '2026-08-01');

  // Item 3 has empty published_at, falls back to first_seen date
  const item3 = NORMALIZED_ITEMS[2];
  assert.equal(item3.effective_date, '2026-12-15');
});

/* ==========================================================================
   3. Track Counting & Source Health Summary Tests
   ========================================================================== */

test('computeTrackCounts and computeRelevanceCounts return exact per-track numbers', () => {
  const allCounts = computeTrackCounts(NORMALIZED_ITEMS, { relevance: 'all' });
  assert.deepEqual(allCounts, {
    all: 5,
    committee: 1,
    standard: 2,
    policy: 1,
    tech: 1,
  });

  const coreCounts = computeTrackCounts(NORMALIZED_ITEMS, { relevance: 'core' });
  assert.deepEqual(coreCounts, {
    all: 4,
    committee: 1,
    standard: 2,
    policy: 0,
    tech: 1,
  });

  assert.deepEqual(computeRelevanceCounts(NORMALIZED_ITEMS, { track: 'all' }), {
    core: 4,
    all: 5,
  });
  assert.deepEqual(computeRelevanceCounts(NORMALIZED_ITEMS, { track: 'policy' }), {
    core: 0,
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

  // Fallback to meta when sources array is empty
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
  assert.equal(matchesQuery(NORMALIZED_ITEMS[0], '48316 不存在关键词'), false);
});

test('filterItems combines track, relevance, level, status, source, onlyNew, and query', () => {
  assert.equal(filterItems(NORMALIZED_ITEMS, { track: 'standard', level: '国标' }).length, 2);
  assert.equal(filterItems(NORMALIZED_ITEMS, { relevance: 'core', onlyNew: true }).length, 2);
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

test('sortItems supports published_at (core tie-breaker), first_seen, and std_code without mutating input', () => {
  const snapshotIds = NORMALIZED_ITEMS.map((i) => i.id);

  // published_at: 2026-12-15 (id 3) -> 2026-12-14 (id 5) -> 2026-12-10 ties (core id 1, id 2 ahead of related id 4)
  const byPub = sortItems(NORMALIZED_ITEMS, 'published_at');
  assert.deepEqual(
    byPub.map((i) => i.id),
    ['3', '5', '1', '2', '4'],
  );

  // std_code: plan/std codes sorted naturally ahead of empty codes
  const byCode = sortItems(NORMALIZED_ITEMS, 'std_code');
  assert.deepEqual(
    byCode.slice(0, 3).map((i) => i.id),
    ['4', '2', '1'],
  );

  // Input array must remain untouched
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

test('live site/data JSON snapshot (when present) satisfies UI contract and URL safety', () => {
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
  }

  const health = computeSourceHealthSummary(normSources, meta);
  assert.equal(health.total, normSources.length);

  for (const item of items) {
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
});
