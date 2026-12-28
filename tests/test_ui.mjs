import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  TRACKS,
  TRACK_SHORT,
  REPORT_TABS,
  STAGES,
  VIDEO_CATS,
  STD_SUBVIEWS,
  isLocalHostname,
  safeExternalUrl,
  parseYouTubeId,
  getYouTubeThumbUrl,
  formatDateShort,
  shortOrgName,
  computeItemTracks,
  normalizeItem,
  sanitizeEditorialLines,
  parseEditorialBlocks,
  filterFeedItems,
  daysUntilDeadline,
} from '../site/assets/app.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SITE_DIR = path.resolve(__dirname, '../site');

/* ==========================================================================
   1. Security & URL Hygiene Tests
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

test('getYouTubeThumbUrl routes public thumbnails through same-origin /thumb/ proxy', () => {
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: false, highRes: false }), '/thumb/sGZ0QzPAPuw.jpg');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: false, highRes: true }), '/thumb/sGZ0QzPAPuw.jpg?q=max');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: true, highRes: false }), 'https://i.ytimg.com/vi/sGZ0QzPAPuw/mqdefault.jpg');
  assert.equal(getYouTubeThumbUrl('sGZ0QzPAPuw', { isLocal: true, highRes: true }), 'https://i.ytimg.com/vi/sGZ0QzPAPuw/maxresdefault.jpg');
  assert.equal(getYouTubeThumbUrl('../../etc/passwd', { isLocal: false }), '');
});

/* ==========================================================================
   2. Formatting, Org Shortening & Multi-Track Classification
   ========================================================================== */

test('formatDateShort normalizes plain dates and converts ISO timestamps to CST', () => {
  assert.equal(formatDateShort('2026-12-10'), '2026-12-10');
  assert.equal(formatDateShort('2026/1/5'), '2026-01-05');
  assert.equal(formatDateShort('2026-12-16T18:30:00Z'), '2026-12-17');
  assert.equal(formatDateShort('2026-12-16T14:12:22+08:00'), '2026-12-16');
  assert.equal(formatDateShort(''), '');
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

  // Regression: English words like "episode" or "piece" must NEVER falsely trigger standard track
  const episodeTracks = computeItemTracks({
    track: 'tech',
    title: 'A Conversation with Jensen Huang',
    summary: 'In this special episode of No Priors, we discuss a key piece of AI infrastructure.',
  });
  assert.equal(episodeTracks.includes('standard'), false);
});

test('normalizeItem classifies YouTube videos vs formal docs and retains preview metadata', () => {
  const video = normalizeItem({
    id: 'vid-1',
    title: 'Sergey Levine on Physical Intelligence and General-Purpose Robots',
    url: 'https://www.youtube.com/watch?v=abcdefghijk',
    track: 'tech',
    relevance: 'core',
    level: '视频',
    status: '大佬访谈',
    published_at: '2026-12-25',
  });
  assert.equal(video.media_type, 'video');
  assert.equal(video.video_id, 'abcdefghijk');
  assert.equal(video.video_category, 'interview');

  const std = normalizeItem({
    id: 'std-1',
    title: '人形机器人 安全规范',
    url: 'https://std.samr.gov.cn/gb/1',
    track: 'standard',
    relevance: 'core',
    status: '正在审批',
    drafting_orgs_count: 14,
    drafting_orgs_preview: ['电子标准院', '宇树科技', '优必选'],
    drafting_orgs: [],
  });
  assert.equal(std.media_type, 'doc');
  assert.equal(std.drafting_orgs_count, 14);
  assert.deepEqual(std.drafting_orgs_preview, ['电子标准院', '宇树科技', '优必选']);
});

/* ==========================================================================
   3. Backstage-Free Editorial Cleaning, Feed Filtering & Deadlines
   ========================================================================== */

test('sanitizeEditorialLines strips all backstage kitchen metadata lines cleanly', () => {
  const md = [
    '# 具身智能与标准周报（2026-W52）',
    '**统计周期**：2026-12-18 ~ 2026-12-24 | **全文归档**：12 条 | **赛道分布**：标准 5',
    '- **元数据**：2026-12-24 | 工信部 | 归档文件：`sources/01_miit.md`',
    '> 核心判断：强标立项窗口已进入实质公示阶段。',
    '## 一、本周核心研判（深度逐篇解读）',
    '- **深度解读与洞见**：',
    '工信部公示首批人形机器人行业标准立项计划。 | 归档文件：sources/01.md | 查看原文',
  ].join('\n');

  const blocks = sanitizeEditorialLines(md);
  const fullText = blocks.map((b) => b.text).join('\n');
  assert.equal(fullText.includes('统计周期'), false);
  assert.equal(fullText.includes('全文归档'), false);
  assert.equal(fullText.includes('赛道分布'), false);
  assert.equal(fullText.includes('元数据'), false);
  assert.equal(fullText.includes('sources/01'), false);
  assert.equal(fullText.includes('深度逐篇解读'), false);
  assert.equal(blocks[0].kind, 'quote');
  assert.equal(blocks[1].kind, 'heading');
  assert.equal(blocks[1].text, '一、本周核心研判');
  assert.equal(blocks[2].kind, 'paragraph');
  assert.ok(blocks[2].text.includes('工信部公示首批人形机器人行业标准立项计划'));
});

test('filterFeedItems excludes videos from document stream and supports multi-track click filtering', () => {
  const items = [
    normalizeItem({
      id: 'doc-1',
      title: '九部门人形机器人产业标准政策',
      track: 'policy',
      tracks: ['policy', 'industry', 'standard'],
      relevance: 'core',
      url: 'https://www.miit.gov.cn/1',
    }),
    normalizeItem({
      id: 'doc-2',
      title: '工业机械臂常规更新',
      track: 'industry',
      tracks: ['industry'],
      relevance: 'related',
      url: 'https://example.com/2',
    }),
    normalizeItem({
      id: 'vid-1',
      title: 'Dwarkesh Podcast: Robotics Frontier',
      track: 'tech',
      tracks: ['tech', 'industry'],
      relevance: 'core',
      level: '视频',
      url: 'https://www.youtube.com/watch?v=1234567890a',
    }),
  ];

  // Videos never leak into Home document feed
  const allCore = filterFeedItems(items, { track: 'all', relevance: 'core' });
  assert.deepEqual(allCore.map((i) => i.id), ['doc-1']);

  // Clicking "产业与资本" matches doc-1 via its secondary track!
  const industryCore = filterFeedItems(items, { track: 'industry', relevance: 'core' });
  assert.deepEqual(industryCore.map((i) => i.id), ['doc-1']);

  const industryAll = filterFeedItems(items, { track: 'industry', relevance: 'all' });
  assert.deepEqual(industryAll.map((i) => i.id), ['doc-1', 'doc-2']);

  // Multi-token query match
  const qMatch = filterFeedItems(items, { track: 'all', relevance: 'core', query: '九部门 政策' });
  assert.deepEqual(qMatch.map((i) => i.id), ['doc-1']);
});

test('daysUntilDeadline calculates non-negative remaining days in CST', () => {
  assert.equal(daysUntilDeadline('2027-01-10', '2026-12-26'), 15);
  assert.equal(daysUntilDeadline('2026-12-26', '2026-12-26'), 0);
  assert.equal(daysUntilDeadline('2026-12-01', '2026-12-26'), 0);
});

test('parseEditorialBlocks parses headings, quotes, lists, and Markdown tables while stripping kitchen lines', () => {
  const md = [
    '# 专题大标题',
    '**统计周期**：2026-12-21 ~ 2026-12-28 | **全文归档**：12 条',
    '> 一句核心判断。',
    '## 一、核心对照表',
    '| 维度 | 结论 | 依据 |',
    '| :--- | :--- | :--- |',
    '| 模型 | 视频监督胜出 | **+10.65 pp** |',
    '| 算力 | 隔离调度关键 | `P99` 降 5.8× |',
    '- 条目一',
    '- 条目二',
    '正文段落。',
  ].join('\n');
  const blocks = parseEditorialBlocks(md);
  assert.equal(blocks.map((b) => b.kind).join(','), 'quote,heading,table,list,paragraph');
  assert.deepEqual(blocks[2].headers, ['维度', '结论', '依据']);
  assert.equal(blocks[2].rows.length, 2);
  assert.equal(blocks[2].rows[0][2], '+10.65 pp');
  assert.deepEqual(blocks[3].items, ['条目一', '条目二']);
  assert.equal(JSON.stringify(blocks).includes('统计周期'), false);
});

test('5-pillar navigation constants remain intact', () => {
  assert.equal(TRACKS.length, 6);
  assert.equal(Object.keys(TRACK_SHORT).length, 5);
  assert.equal(REPORT_TABS.length, 4);
  assert.equal(STAGES.length, 6);
  assert.equal(VIDEO_CATS.length, 4);
  assert.equal(STD_SUBVIEWS.length, 4);
});

/* ==========================================================================
   4. Static Security & Backstage Hygiene Audit on Production Frontend Files
   ========================================================================== */

test('production frontend uses zero innerHTML/insertAdjacentHTML, zero Google Fonts, self-hosts original typography, and leaks zero backstage telemetry', () => {
  const jsSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/app.js'), 'utf-8');
  const htmlSrc = fs.readFileSync(path.join(SITE_DIR, 'index.html'), 'utf-8');
  const cssSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/app.css'), 'utf-8');
  const fontsCssSrc = fs.readFileSync(path.join(SITE_DIR, 'assets/fonts.css'), 'utf-8');
  const swSrc = fs.readFileSync(path.join(SITE_DIR, 'sw.js'), 'utf-8');

  assert.equal(/\.innerHTML\s*=/.test(jsSrc), false, 'app.js must never assign innerHTML');
  assert.equal(/insertAdjacentHTML/.test(jsSrc), false, 'app.js must never call insertAdjacentHTML');
  assert.equal(/document\.write/.test(jsSrc), false, 'app.js must never call document.write');
  assert.equal(/document\.write/.test(htmlSrc), false, 'index.html must never call document.write');
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(htmlSrc), false, 'index.html must not load blocked Google Fonts');
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(cssSrc), false, 'app.css must not load blocked Google Fonts');
  assert.equal(fs.existsSync(path.join(SITE_DIR, 'assets/fonts/noto-serif-sc-ui.woff2')), true, 'noto-serif-sc-ui.woff2 subset must exist');
  assert.equal(/fonts\.googleapis\.com|fonts\.gstatic\.com/.test(fontsCssSrc), false, 'fonts.css must not reference Google Fonts hosts');
  const allFontCss = `${cssSrc}\n${fontsCssSrc}`;
  for (const fam of ['Inter', 'Newsreader', 'IBM Plex Mono', 'Noto Serif SC']) {
    assert.equal(allFontCss.includes(fam), true, `combined CSS must declare ${fam}`);
    assert.equal(cssSrc.includes(fam), true, `app.css must reference ${fam}`);
  }
  assert.equal(swSrc.includes("'/api/'"), true, 'sw.js must bypass authenticated /api/ routes');
  assert.equal(swSrc.includes("'/fonts/'"), true, 'sw.js must cache /fonts/ routes');

  // Ensure public HTML shell contains zero backstage wording
  for (const forbidden of ['信源健康度', '同步于', '个信源', '数据口径', '本轮新发现']) {
    assert.equal(htmlSrc.includes(forbidden), false, `index.html must not contain backstage phrase: ${forbidden}`);
  }
});
