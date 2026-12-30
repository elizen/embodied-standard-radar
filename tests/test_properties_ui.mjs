import test from 'node:test';
import assert from 'node:assert/strict';
import nodeCrypto from 'node:crypto';

import {
  VALID_VIEWS,
  TRACKS,
  FEED_MODES,
  TECH_SUBVIEWS,
  INDUSTRY_SUBVIEWS,
  POLICY_SUBVIEWS,
  STD_SUBVIEWS,
  REPORT_TABS,
  THESIS_LENSES,
  FRAMEWORK_DIAGNOSES,
  safeExternalUrl,
  getYouTubeThumbFallbackChain,
  buildYouTubeEmbedUrl,
  buildVideoPosterSvg,
  formatDateShort,
  daysUntilDeadline,
  computeItemTracks,
  normalizeItem,
  parseRouteParams,
  buildRouteSearch,
  buildCitationCard,
  buildClientHourlyPulseFallback,
  buildDeadlineIcs,
  buildMarketShipmentsMarkdown,
  buildFrameworkMatrixMarkdown,
  buildComplianceMarkdown,
  evaluateClientCompliance,
  buildClientTaxonomyFallback,
  sanitizeEditorialLines,
  parseEditorialBlocks,
  appendInlineRichText,
  filterFeedItems,
} from '../site/assets/app.js';

import worker from '../cloudflare/worker.js';

if (globalThis.crypto?.subtle && typeof globalThis.crypto.subtle.timingSafeEqual !== 'function') {
  globalThis.crypto.subtle.timingSafeEqual = (a, b) => {
    const ba = Buffer.from(a instanceof ArrayBuffer ? a : a.buffer);
    const bb = Buffer.from(b instanceof ArrayBuffer ? b : b.buffer);
    if (ba.length !== bb.length) return false;
    return nodeCrypto.timingSafeEqual(ba, bb);
  };
}

function makePrng(seed = 20261229) {
  let state = seed >>> 0;
  return {
    nextU32() {
      state ^= state << 13;
      state ^= state >>> 17;
      state ^= state << 5;
      return state >>> 0;
    },
    int(min, maxInclusive) {
      return min + (this.nextU32() % (maxInclusive - min + 1));
    },
    pick(arr) {
      return arr[this.nextU32() % arr.length];
    },
    bool(p = 0.5) {
      return (this.nextU32() / 0xffffffff) < p;
    },
  };
}

function makeMockWorkerEnv(extra = {}) {
  const store = new Map();
  const kv = {
    async get(k) { return store.get(k)?.val ?? null; },
    async getWithMetadata(k) {
      const e = store.get(k);
      if (!e) return { value: null, metadata: null };
      const enc = new TextEncoder().encode(e.val);
      return { value: enc.buffer, metadata: e.meta };
    },
    async put(k, v, opts = {}) {
      const str = typeof v === 'string' ? v : new TextDecoder().decode(v);
      store.set(k, { val: str, meta: opts.metadata || null });
    },
    async delete(k) { store.delete(k); },
  };
  const popCache = new Map();
  globalThis.caches = {
    default: {
      async match(req) { const r = popCache.get(req.url || String(req)); return r ? r.clone() : undefined; },
      async put(req, resp) { popCache.set(req.url || String(req), resp.clone()); },
      async delete(req) { return popCache.delete(req.url || String(req)); },
    },
  };
  const env = {
    RADAR_KV: kv,
    INGEST_TOKEN: 'ingest_sec_2026',
    STRIPE_WEBHOOK_SECRET: 'whsec_test_2026',
    ...extra,
  };
  const send = (p, headers = {}, method = 'GET', body = undefined) =>
    worker.fetch(new Request(`https://robotics.elizen.me${p}`, { method, headers, body }), env, { waitUntil() {} });
  return { store, kv, popCache, env, send };
}

/* ==========================================================================
   Invariant I7 & ca7a91b: Exhaustive Finite-Domain Route Round-Trip & Citations
   ========================================================================== */

test('Formal Proof I7 & ca7a91b: parseRouteParams(buildRouteSearch(s)) round-trips exhaustively across all 7 views x subviews x filters', () => {
  assert.equal(buildRouteSearch({ view: 'feed', track: 'all', feedMode: 'incremental', query: '' }), '');
  const queries = ['', 'VLA 世界模型', '2026-0576T-SJ'];

  for (const tr of TRACKS.map((t) => t.id)) {
    for (const fm of FEED_MODES.map((m) => m.id)) {
      for (const q of queries) {
        const s = { view: 'feed', track: tr, feedMode: fm, query: q };
        const p = parseRouteParams(buildRouteSearch(s));
        assert.equal(p.view, 'feed');
        assert.equal(p.track, tr);
        assert.equal(p.feedMode, fm);
        assert.equal(p.query, q);
      }
    }
  }

  for (const sub of TECH_SUBVIEWS.map((x) => x.id)) {
    for (const q of queries) {
      const lenses = sub === 'theses' ? THESIS_LENSES.map((l) => l.id) : ['all'];
      for (const lens of lenses) {
        for (const th of sub === 'theses' ? ['', 'video-supervision-world-models'] : ['']) {
          const s = { view: 'tech', techSub: sub, thesisLens: lens, thesis: th, query: q };
          const p = parseRouteParams(buildRouteSearch(s));
          assert.equal(p.view, 'tech');
          assert.equal(p.techSub, sub);
          assert.equal(p.query, q);
          if (sub === 'theses') {
            assert.equal(p.thesisLens, lens);
            assert.equal(p.thesis, th);
          }
        }
      }
    }
  }

  for (const sub of INDUSTRY_SUBVIEWS.map((x) => x.id)) {
    for (const diag of FRAMEWORK_DIAGNOSES.map((d) => d.id)) {
      for (const chain of ['', 'agi_to_ceiling', 'tech_to_industry']) {
        for (const q of queries) {
          const s = { view: 'industry', industrySub: sub, frameworkDiag: diag, focusChain: chain, query: q };
          const p = parseRouteParams(buildRouteSearch(s));
          assert.equal(p.view, 'industry');
          assert.equal(p.industrySub, sub);
          assert.equal(p.frameworkDiag, diag);
          assert.equal(p.focusChain, chain);
          assert.equal(p.query, q);
        }
      }
    }
  }

  for (const sub of POLICY_SUBVIEWS.map((x) => x.id)) {
    for (const q of queries) {
      const s = { view: 'policy', policySub: sub, query: q };
      const p = parseRouteParams(buildRouteSearch(s));
      assert.equal(p.view, 'policy');
      assert.equal(p.policySub, sub);
      assert.equal(p.query, q);
    }
  }

  for (const sub of STD_SUBVIEWS.map((x) => x.id)) {
    for (const q of queries) {
      const s = {
        view: 'standards',
        stdSub: sub,
        morphology: sub === 'compliance' ? 'wheeled_dual_arm' : 'biped_humanoid',
        market: sub === 'compliance' ? 'eu' : 'cn',
        subcat: sub === 'matrix' ? 'FB' : '',
        query: q,
      };
      const p = parseRouteParams(buildRouteSearch(s));
      assert.equal(p.view, 'standards');
      assert.equal(p.stdSub, sub);
      assert.equal(p.query, q);
      if (sub === 'compliance') {
        assert.equal(p.morphology, 'wheeled_dual_arm');
        assert.equal(p.market, 'eu');
      } else if (sub === 'matrix') {
        assert.equal(p.subcat, 'FB');
      }
    }
  }

  for (const tab of REPORT_TABS.map((t) => t.id)) {
    for (const key of ['', '2027-01-four-dimensional-essence', '2026-W52']) {
      const s = { view: 'reports', reportTab: tab, reportKey: key };
      const p = parseRouteParams(buildRouteSearch(s));
      assert.equal(p.view, 'reports');
      assert.equal(p.reportTab, tab);
      assert.equal(p.reportKey, key);
    }
  }
  assert.equal(parseRouteParams(buildRouteSearch({ view: 'agent' })).view, 'agent');

  const citationCases = [
    ['framework', { _sub: 'matrix', diagnosis_code: 'inflection', track_name: '轮式双臂' }, (p) => p.view === 'industry' && p.industrySub === 'matrix' && p.frameworkDiag === 'inflection'],
    ['framework', { _sub: 'cases', title: '异构肢体' }, (p) => p.view === 'industry' && p.industrySub === 'cases'],
    ['market', { _sub: 'shipments', company: 'Unitree' }, (p) => p.view === 'industry' && p.industrySub === 'shipments'],
    ['market', { _sub: 'funding', entity: 'Skild' }, (p) => p.view === 'industry' && p.industrySub === 'funding'],
    ['market', { _sub: 'agi', milestone: 'WAM' }, (p) => p.view === 'tech' && p.techSub === 'agi'],
    ['policy-lens', { policy_intent_title: '九部门指南' }, (p) => p.view === 'policy' && p.policySub === 'lens'],
    ['report', { period: 'weekly', key: '2026-W52', headline: '周报' }, (p) => p.view === 'reports' && p.reportTab === 'weekly' && p.reportKey === '2026-W52'],
    ['thesis', { slug: 'video-supervision', title: '视频监督' }, (p) => p.view === 'tech' && p.techSub === 'theses' && p.thesis === 'video-supervision'],
    ['video', { id: 'vid-123', title: 'Levine 访谈' }, (p) => p.view === 'tech' && p.techSub === 'videos' && p.item === 'vid-123'],
    ['item', { id: 'std-99', track: 'standard', title: '安全要求' }, (p) => p.view === 'standards' && p.item === 'std-99'],
  ];

  for (const [kind, payload, check] of citationCases) {
    const card = buildCitationCard(kind, payload, 'https://robotics.elizen.me');
    const m = card.match(/https:\/\/robotics\.elizen\.me\/(\?[^\s]*)?/);
    assert.ok(m, `Citation card (${kind}) must include valid URL: ${card}`);
    const parsed = parseRouteParams(m[1] || '');
    assert.equal(check(parsed), true, `Citation card (${kind}) deep link failed round-trip: url=${m[0]} parsed=${JSON.stringify(parsed)}`);
  }
});

/* ==========================================================================
   Invariant I8 & I12: 4-Domain MECE Feed Partition & Query Monotonicity
   ========================================================================== */

test('Property Proof I8 & I12: filterFeedItems 4-domain union covers 100% of all-feed docs, excludes videos, and obeys query monotonicity + word boundaries', () => {
  const rng = makePrng(20261229);
  const rawTracks = ['committee', 'standard', 'policy', 'industry', 'tech', 'unknown', ''];
  const vocab = ['人形机器人', '世界模型', '量产交付', '工信部通知', '强制性标准', 'isolation', 'piece', '11x'];

  const items = [];
  for (let i = 0; i < 300; i++) {
    const isVid = rng.bool(0.15);
    items.push(
      normalizeItem({
        id: `gen-${i}`,
        title: `${rng.pick(vocab)} ${rng.pick(vocab)} #${i}`,
        summary: rng.pick(vocab),
        track: rng.pick(rawTracks),
        relevance: rng.bool(0.7) ? 'core' : 'related',
        url: isVid ? 'https://www.youtube.com/watch?v=sGZ0QzPAPuw' : `https://example.com/doc/${i}`,
        published_at: `2026-12-${String(rng.int(1, 28)).padStart(2, '0')}`,
      })
    );
  }

  for (const rel of ['core', 'all']) {
    const allDocs = filterFeedItems(items, { track: 'all', relevance: rel });
    assert.equal(allDocs.some((it) => it.media_type === 'video'), false);
    const unionIds = new Set();
    for (const dom of ['tech', 'industry', 'policy', 'standard']) {
      for (const it of filterFeedItems(items, { track: dom, relevance: rel })) unionIds.add(it.id);
    }
    for (const it of allDocs) assert.equal(unionIds.has(it.id), true);
  }

  const q1Set = new Set(filterFeedItems(items, { track: 'all', relevance: 'all', query: '人形机器人' }).map((x) => x.id));
  for (const it of filterFeedItems(items, { track: 'all', relevance: 'all', query: '人形机器人 世界模型' })) {
    assert.equal(q1Set.has(it.id), true);
  }

  assert.equal(computeItemTracks({ track: 'policy', title: 'thermal isolation piece with 11x gain' }).includes('standard'), false);
  assert.equal(computeItemTracks({ track: 'policy', title: 'thermal isolation piece with 11x gain' }).includes('industry'), false);
});

/* ==========================================================================
   Invariant I10 & I15 (Counterexample #1): Set-Partition & Mandatory Conservation
   ========================================================================== */

test('Formal & Property Proof I10 & I15: buildClientTaxonomyFallback strictly partitions standards across 50 subcategories and conserves mandatory_count', () => {
  // Explicit regression for Counterexample I15 discovered in 1b2e3ae:
  // 1) Recommended GB/T safety test method matching FA/FB must NOT inflate pillar.mandatory_count above summary.mandatory_count.
  // 2) Mandatory GB item matching multiple subcategories (FA + FB + FC) must be counted once in total pillar standards_count & mandatory_count.
  const counterexamplePool = [
    normalizeItem({ id: 'cx-gbt-safety', track: 'standard', std_code: 'GB/T 99999-2026', title: '人形机器人 电气安全测试方法' }),
    normalizeItem({ id: 'cx-gb-multi', track: 'standard', std_code: 'GB 88888-2026', title: '人形机器人 电气安全要求与安全规范 网络安全与数据安全强制性要求' }),
  ];
  const cxTax = buildClientTaxonomyFallback(counterexamplePool, '2026-12-29');
  assert.equal(cxTax.summary.mapped_standards_count, 2);
  assert.equal(cxTax.summary.mandatory_count, 1);
  assert.equal(cxTax.pillars.reduce((acc, p) => acc + p.standards_count, 0), 2);
  assert.equal(cxTax.pillars.reduce((acc, p) => acc + p.mandatory_count, 0), 1);

  const rng = makePrng(991122);
  const titles = [
    '人形机器人 电气安全要求与安全规范',
    '人形机器人 网络安全与数据安全测试方法',
    '数据采集技术要求与训练场构建',
    '灵巧手与连接器接口测试方法',
    '世界模型与基础模型分级评价指标',
    '未知新兴机器人通用导则',
  ];
  const codes = ['GB 11291-2026', 'GB/T 36008-2026', 'SJ/T 12353-2026', '20261234-Q-339', 'GQTAQZQ0435-2026', 'T/CESA 1324-2026', ''];

  for (let trial = 0; trial < 120; trial++) {
    const n = trial === 0 ? 0 : rng.int(1, 50);
    const pool = [];
    for (let i = 0; i < n; i++) {
      pool.push(
        normalizeItem({
          id: `t-${trial}-${i}`,
          track: 'standard',
          std_code: rng.pick(codes),
          title: rng.pick(titles),
          summary: rng.bool(0.25) ? '强制性国家标准征求意见（截止 2027-02-10）' : '推荐性技术规范（截止 2024-01-01）',
          url: `https://std.samr.gov.cn/gb/${i}`,
        })
      );
    }
    const tax = buildClientTaxonomyFallback(pool, '2026-12-29');
    assert.equal(tax.summary.covered_subcategories + tax.summary.whitespace_subcategories, 50);
    let sumPillarCount = 0;
    let sumPillarMand = 0;
    let sumSubCount = 0;
    let sumSubMand = 0;
    for (const p of tax.pillars) {
      assert.ok(p.mandatory_count >= 0 && p.mandatory_count <= p.standards_count, `Pillar ${p.code} mandatory ${p.mandatory_count} > count ${p.standards_count}`);
      sumPillarCount += p.standards_count;
      sumPillarMand += p.mandatory_count;
      let pSubCnt = 0;
      let pSubMand = 0;
      for (const s of p.subcategories) {
        assert.ok(s.mandatory_count >= 0 && s.mandatory_count <= s.count, `Subcat ${s.code} mandatory ${s.mandatory_count} > count ${s.count}`);
        assert.equal(s.is_whitespace, s.count === 0);
        pSubCnt += s.count;
        pSubMand += s.mandatory_count;
      }
      assert.equal(pSubCnt, p.standards_count);
      assert.equal(pSubMand, p.mandatory_count);
      sumSubCount += pSubCnt;
      sumSubMand += pSubMand;
    }
    assert.equal(sumPillarCount, tax.summary.mapped_standards_count);
    assert.equal(sumSubCount, tax.summary.mapped_standards_count);
    assert.equal(sumPillarMand, tax.summary.mandatory_count);
    assert.equal(sumSubMand, tax.summary.mandatory_count);
  }
});

/* ==========================================================================
   Invariant I16 & I16b (Counterexamples #2 & #9): Deadline Temporal Non-Negativity
   ========================================================================== */

test('Property Proof I16: Expired deadlines (deadline < refDate) are strictly excluded and never clamped to days_left=0 across app.js and worker.js', async () => {
  // 1. Client daysUntilDeadline signed delta & exclusion of expired deadlines
  assert.ok(daysUntilDeadline('2024-01-01', '2026-12-29') < 0);
  assert.equal(daysUntilDeadline('2026-12-29', '2026-12-29'), 0);
  assert.equal(daysUntilDeadline('2026-12-30', '2026-12-29'), 1);

  const mixedItems = [
    normalizeItem({ id: 'exp-1', track: 'standard', relevance: 'core', title: '人形机器人 已过期旧公示', summary: '截止 2025-05-01', published_at: '2025-04-01' }),
    normalizeItem({ id: 'today-1', track: 'standard', relevance: 'core', title: '人形机器人 今日截止公示', summary: '截止 2026-12-29', published_at: '2026-12-01' }),
    normalizeItem({ id: 'open-1', track: 'standard', relevance: 'core', title: '人形机器人 未来公示', summary: '截止 2027-01-15', published_at: '2026-12-20' }),
  ];
  const tax = buildClientTaxonomyFallback(mixedItems, '2026-12-29');
  assert.equal(tax.summary.open_deadlines_count, 2, 'Expired 2025 deadline must not be counted as open');
  const pulse = buildClientHourlyPulseFallback(mixedItems, '2026-12-29T12:00:00+08:00', '2026-12-29');
  assert.equal(pulse.window_7d.open_deadlines_count, 2);
  const comp = evaluateClientCompliance(tax, { morphology: 'biped_humanoid', market: 'cn', subsystems: ['safety_electrical'] }, mixedItems, '2026-12-29');
  assert.equal(comp.urgent_deadlines.some((d) => d.deadline < '2026-12-29'), false);

  // 2. Worker /api/v1/deadlines strict exclusion of expired deadlines even when pre-populated in sample_deadlines / frontpage.deadlines
  const { kv, send } = makeMockWorkerEnv();
  const validKey = 'rbt_live_dl_prop_test_0123456789abcdef';
  const validHash = nodeCrypto.createHash('sha256').update(validKey).digest('hex');
  await kv.put(`pro_key:${validHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2099-01-01T00:00:00Z' }));
  await kv.put('bootstrap.json', JSON.stringify({
    generated_at: '2026-12-29T12:00:00+08:00',
    frontpage: {
      deadlines: [
        { id: 'stale-fp', title: '过期首页公示', deadline: '2026-11-30', days_left: 5 },
        { id: 'valid-fp', title: '有效首页公示', deadline: '2027-01-10', days_left: 12 },
      ],
    },
    items: [],
  }));
  await kv.put('radar.json', JSON.stringify({
    generated_at: '2026-12-29T12:00:00+08:00',
    deadlines: [{ id: 'stale-radar', title: '过期雷达公示', deadline: '2026-12-01', days_left: -28 }],
    items: [
      { id: 'item-today', track: 'standard', title: '今日截止标准', summary: '征求意见截止 2026-12-29' },
      { id: 'item-past', track: 'standard', title: '昨日过期标准', summary: '征求意见截止 2026-12-28' },
      { id: 'item-future', track: 'standard', title: '未来截止标准', summary: '征求意见截止 2027-01-05' },
    ],
  }));

  const res = await send('/api/v1/deadlines', { Authorization: `Bearer ${validKey}` });
  assert.equal(res.status, 200);
  const body = await res.json();
  assert.equal(body.deadlines.length, 3);
  for (let i = 0; i < body.deadlines.length; i++) {
    const d = body.deadlines[i];
    assert.ok(d.deadline >= '2026-12-29', `Expired deadline leaked into /api/v1/deadlines: ${JSON.stringify(d)}`);
    assert.ok(d.days_left >= 0);
    if (i > 0) assert.ok(body.deadlines[i - 1].days_left <= d.days_left, 'Deadlines must be sorted monotonically');
  }
});

/* ==========================================================================
   Invariant I17 (Counterexample #3): GFM Table Arity & Link Escaping Proof
   ========================================================================== */

function assertGfmTableColumnArity(md) {
  const lines = md.split(/\r?\n/);
  let expectedCols = null;
  let tableCount = 0;
  for (const line of lines) {
    const t = line.trim();
    if (t.startsWith('|') && t.endsWith('|')) {
      const cols = t.slice(1, -1).split('|').length;
      if (expectedCols === null) {
        expectedCols = cols;
        tableCount += 1;
      } else {
        assert.equal(cols, expectedCols, `GFM table column arity broken (${cols} != ${expectedCols}) on line: ${t}`);
      }
    } else {
      expectedCols = null;
    }
  }
  assert.ok(tableCount >= 1, 'Expected at least 1 GFM table in Markdown export');
}

test('Property Proof I17: Markdown table exports preserve exact GFM column arity under arbitrary |, CR/LF, and bracket payloads', async () => {
  const rng = makePrng(774411);
  const nastyTokens = ['A | B | C', '第一行\n第二行\r\n第三行', '[注入](javascript:alert(1))', '正常文本)|[测试]'];

  for (let trial = 0; trial < 40; trial++) {
    const shipMd = buildMarketShipmentsMarkdown([{
      company: `宇树 | ${rng.pick(nastyTokens)}`,
      region: rng.pick(nastyTokens),
      flagship_product: rng.pick(nastyTokens),
      morphology: rng.pick(nastyTokens),
      claimed_orders: rng.pick(nastyTokens),
      verified_delivery: rng.pick(nastyTokens),
      customer_type: rng.pick(nastyTokens),
      unit_economics: rng.pick(nastyTokens),
      evidence_tier: rng.pick(nastyTokens),
      essence_note: rng.pick(nastyTokens),
    }], '2026-12-29');
    assertGfmTableColumnArity(shipMd);

    const fwMd = buildFrameworkMatrixMarkdown([{
      track_name: rng.pick(nastyTokens),
      diagnosis_code: 'inflection',
      agi_signal: { level: rng.pick(nastyTokens), detail: rng.pick(nastyTokens) },
      tech_industry_signal: rng.pick(nastyTokens),
      market_signal: rng.pick(nastyTokens),
      policy_standard_signal: rng.pick(nastyTokens),
      essence_verdict: rng.pick(nastyTokens),
      action_implication: rng.pick(nastyTokens),
    }], '2026-12-29');
    assertGfmTableColumnArity(fwMd);

    const compMd = buildComplianceMarkdown({
      generated_at: '2026-12-29',
      query: { morphology: 'biped_humanoid', market: 'cn' },
      mandatory_count: 1,
      matched_rules: [{
        severity: 'mandatory',
        pillar_code: 'F|A',
        title: rng.pick(nastyTokens),
        action: rng.pick(nastyTokens),
        matched_standards: [{ code: 'GB | 1', title: rng.pick(nastyTokens) }],
      }],
      urgent_deadlines: [{ days_left: 3, deadline: '2027-01-01', code: 'GB|2', title: rng.pick(nastyTokens) }],
    });
    assertGfmTableColumnArity(compMd);
  }

  // Worker /api/v1/compliance Markdown table arity & unsafe URL stripping
  const { kv, send } = makeMockWorkerEnv();
  const validKey = 'rbt_live_md_prop_test_0123456789abcdef';
  const validHash = nodeCrypto.createHash('sha256').update(validKey).digest('hex');
  await kv.put(`pro_key:${validHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2099-01-01T00:00:00Z' }));
  await kv.put('taxonomy.json', JSON.stringify({
    generated_at: '2026-12-29',
    compliance_profiles: {
      rules: [{
        rule_id: 'R|1',
        title: '安全 | [测试]\n换行',
        severity: 'mandatory',
        morphologies: ['all'],
        markets: ['all'],
        subsystems: ['all'],
        pillar_code: 'F|B',
        action: '整改 | 动作\r\n说明',
        matched_standards: [
          { id: 's1', code: 'GB|99', title: '标题 | [A](B)', status: '公示|中', deadline: '2027-01-10', days_left: 12, url: 'javascript:alert(1)' },
          { id: 's2', code: 'GB|100', title: '括号链接 | 测试', status: '立项', deadline: '2027-01-12', days_left: 14, url: 'https://std.samr.gov.cn/a(b)c' },
        ],
      }],
    },
  }));
  const res = await send('/api/v1/compliance', { Authorization: `Bearer ${validKey}` });
  assert.equal(res.status, 200);
  const data = await res.json();
  assertGfmTableColumnArity(data.markdown);
  assert.equal(data.markdown.includes('javascript:'), false);
  assert.equal(data.markdown.includes('a(b%29c'), true);
});

/* ==========================================================================
   Invariant I18 (Counterexample #4): RFC 5545 Calendar & CRLF Proof
   ========================================================================== */

test('Formal & Property Proof I18: buildDeadlineIcs rejects all impossible calendar dates, handles leap years, and blocks CRLF header injection', () => {
  const invalidDates = [
    '', '2026-02-29', '2026-02-30', '2026-02-31', '2026-04-31', '2026-06-31',
    '2026-09-31', '2026-11-31', '2026-00-10', '2026-13-01', '2026-12-00',
    '2026-12-32', '2026-99-99', '2100-02-29', '2026/12/29', '2026-1-5',
  ];
  for (const bad of invalidDates) {
    assert.equal(buildDeadlineIcs({ id: 'x', title: '测试', deadline: bad }), '', `Invalid calendar date ${bad} must be rejected`);
  }

  // Leap year 2028-02-29 -> DTEND 20280301, non-leap 2027-02-28 -> DTEND 20270301, year boundary 2026-12-31 -> DTEND 20270101
  const leapIcs = buildDeadlineIcs({ id: 'leap', title: '闰年截止', deadline: '2028-02-29' });
  assert.ok(leapIcs.includes('DTSTART;VALUE=DATE:20280229\r\nDTEND;VALUE=DATE:20280301'));
  const febIcs = buildDeadlineIcs({ id: 'feb', title: '平年二月', deadline: '2027-02-28' });
  assert.ok(febIcs.includes('DTSTART;VALUE=DATE:20270228\r\nDTEND;VALUE=DATE:20270301'));
  const eoyIcs = buildDeadlineIcs({ id: 'eoy', title: '跨年截止', deadline: '2026-12-31' });
  assert.ok(eoyIcs.includes('DTSTART;VALUE=DATE:20261231\r\nDTEND;VALUE=DATE:20270101'));

  // Exhaustive 366-day leap-year walk: DTEND - DTSTART == exactly 86,400,000 ms for every day of 2028
  const pad = (n) => String(n).padStart(2, '0');
  let cursor = Date.UTC(2028, 0, 1);
  for (let day = 0; day < 366; day++) {
    const d = new Date(cursor + day * 86400000);
    const ymd = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
    const ics = buildDeadlineIcs(
      { id: `d-${day}`, title: '安全标准;测试,换行\r\nATTENDEE:evil', deadline: ymd },
      'https://robotics.elizen.me\r\nX-INJECT:bad'
    );
    assert.equal(ics.includes('\r\nX-INJECT:'), false);
    assert.equal(ics.includes('\r\nATTENDEE:'), false);
    const mStart = ics.match(/DTSTART;VALUE=DATE:(\d{4})(\d{2})(\d{2})/);
    const mEnd = ics.match(/DTEND;VALUE=DATE:(\d{4})(\d{2})(\d{2})/);
    assert.ok(mStart && mEnd);
    const ms0 = Date.UTC(Number(mStart[1]), Number(mStart[2]) - 1, Number(mStart[3]));
    const ms1 = Date.UTC(Number(mEnd[1]), Number(mEnd[2]) - 1, Number(mEnd[3]));
    assert.equal(ms1 - ms0, 86400000);
  }
});

/* ==========================================================================
   Invariant I13, c8f3b80, 1b2e3ae: Pure-DOM XSS Immunity & Static SVG Posters
   ========================================================================== */

test('Property Proof I13, c8f3b80 & 1b2e3ae: appendInlineRichText XSS immunity, kitchen strip, and Mainland zero-YouTube XML-safe SVG posters', () => {
  const rng = makePrng(887766);
  const urls = [
    'https://std.samr.gov.cn/gb/1?email=a@b.cn',
    'http://std.miit.gov.cn/hb/2',
    'javascript:alert(1)',
    'JAVASCRIPT:fetch(1)',
    'data:text/html,<script>alert(1)</script>',
    'vbscript:msgbox(1)',
    'https://attacker@std.samr.gov.cn/x',
    'https://good.com\\@evil.com/x',
    '//evil.com/x',
  ];
  const labels = ['《数据采集技术要求》', '<img src=x onerror=alert(1)>', '标准公告', '测试[嵌套]标签'];

  for (let i = 0; i < 160; i++) {
    const input = `前缀<script>bad()</script>[${rng.pick(labels)}](${rng.pick(urls)})中间[${rng.pick(labels)}](${rng.pick(urls)})后缀`;
    const nodes = [];
    const mockDoc = {
      createTextNode: (t) => ({ nodeType: 3, textContent: String(t) }),
      createElement: (tag) => ({ tagName: String(tag).toUpperCase(), className: '', href: '', target: '', rel: '', textContent: '' }),
    };
    appendInlineRichText({ ownerDocument: mockDoc, appendChild: (n) => nodes.push(n) }, input);
    for (const n of nodes) {
      if (n.nodeType === 3) continue;
      assert.equal(n.tagName, 'A');
      assert.equal(n.className, 'ed-inline-link');
      assert.equal(n.target, '_blank');
      assert.equal(n.rel, 'noopener noreferrer');
      assert.ok(n.href.startsWith('https://') || n.href.startsWith('http://'));
      assert.equal(n.href, safeExternalUrl(n.href));
    }
  }

  // Mainland China zero-YouTube default chain + overseas direct fallback + XML-well-formed word-safe SVG poster
  const chain = getYouTubeThumbFallbackChain('sGZ0QzPAPuw', { highRes: true });
  assert.equal(chain.some((u) => u.includes('ytimg.com') || u.includes('youtube.com')), false);
  const overseasChain = getYouTubeThumbFallbackChain('sGZ0QzPAPuw', { highRes: true, allowDirect: true });
  assert.equal(overseasChain.includes('https://i.ytimg.com/vi/sGZ0QzPAPuw/hqdefault.jpg'), true);
  assert.equal(buildYouTubeEmbedUrl('sGZ0QzPAPuw'), 'https://www.youtube-nocookie.com/embed/sGZ0QzPAPuw?autoplay=1&rel=0');
  assert.equal(buildYouTubeEmbedUrl('<script>alert(1)</script>'), '');

  const svgPayloads = [
    { title: '<script>alert("xss")</script> & "人形机器人" \'真机测试\'', org: 'A&B <Lab>', status: '精选"访谈"', effective_date: '2026-12-29' },
    { title: 'Are the big labs about to eat robotics? — Sergey Levine', org: 'Dwarkesh Podcast', status: '大佬访谈', effective_date: '2026-12-22' },
    { title: '超长标题'.repeat(30), org: '', status: '', effective_date: '' },
    {},
  ];
  for (const p of svgPayloads) {
    const uri = buildVideoPosterSvg(p);
    assert.ok(uri.startsWith('data:image/svg+xml;charset=utf-8,'));
    const decoded = decodeURIComponent(uri.slice('data:image/svg+xml;charset=utf-8,'.length));
    assert.ok(decoded.startsWith('<svg ') && decoded.endsWith('</svg>'));
    assert.equal(decoded.includes('<script'), false);
    // Strip legitimate SVG tags and XML entities; zero raw '<' or unescaped '&' may remain
    const stripped = decoded
      .replace(/<\/?(?:svg|rect|line|circle|text)\b[^>]*>/g, '')
      .replace(/&(?:amp|lt|gt|quot|#39);/g, '');
    assert.equal(stripped.includes('<'), false);
    assert.equal(stripped.includes('&'), false);
  }
  const wordPool = ['robotics', 'embodied', 'intelligence', 'humanoid', 'manipulation', 'foundation', 'teleoperation', 'locomotion'];
  for (let t = 0; t < 40; t++) {
    const words = Array.from({ length: 8 }, () => rng.pick(wordPool));
    const decoded = decodeURIComponent(buildVideoPosterSvg({ title: words.join(' ') }).slice('data:image/svg+xml;charset=utf-8,'.length));
    const textLines = [...decoded.matchAll(/<text\b[^>]*>([^<]*)<\/text>/g)].slice(1).map((m) => m[1].replace(/…$/, ''));
    for (const ln of textLines) {
      for (const tok of ln.split(/\s+/).filter(Boolean)) {
        assert.equal(wordPool.some((w) => w === tok || w.startsWith(tok)), true, `Word split mid-token in SVG poster: "${tok}" in lines ${JSON.stringify(textLines)}`);
      }
    }
  }

  // CST epoch date consistency (I19 JS side)
  assert.equal(formatDateShort('2026-12-28T16:00:00Z'), '2026-12-29');

  // Kitchen metadata stripping (c106976 / ed2bd34)
  const kitchenMd = [
    '* **统计周期**：2026-12-22',
    '+ **全文归档**：18 条',
    '1. **归档文件**：sources/a.md',
    '> **元数据**：internal',
    '- **数据口径**：internal',
    '保留真实结论（`metadata_fallback`），归档：sources/b.md。',
  ].join('\n');
  assert.equal(sanitizeEditorialLines(kitchenMd).length, 1);
  assert.equal(parseEditorialBlocks(kitchenMd).length, 1);
});

/* ==========================================================================
   Invariant I14 & I21 (Counterexample #7): Auth Matrix, Webhook & Cache Coherence
   ========================================================================== */

test('Property Proof I14 & I21: Worker enforces Pro auth, purges __tpl__ & snap:* on _sync, and immediately revokes cached Bearer/Cookie auth on DELETE', async () => {
  const { kv, env, send } = makeMockWorkerEnv();
  let currentAssetHash = 'aaaa1111';
  globalThis.fetch = async (req) => {
    const u = new URL(req.url || String(req));
    if (u.pathname === '/index.html') {
      return new Response(
        `<!doctype html><html><head><script type="module" src="./assets/app.js?v=${currentAssetHash}"></script></head><body><main class="container page-canvas" id="page-canvas"><div class="loading-state">载入中…</div></main></body></html>`,
        { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
      );
    }
    return new Response('Not Found', { status: 404 });
  };

  const validKey = 'rbt_live_0123456789abcdef0123456789abcdef';
  const validHash = nodeCrypto.createHash('sha256').update(validKey).digest('hex');
  const expiredKey = 'rbt_live_expired_key_000000000000000000';
  const expiredHash = nodeCrypto.createHash('sha256').update(expiredKey).digest('hex');

  await kv.put(`pro_key:${validHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2099-01-01T00:00:00Z' }));
  await kv.put(`pro_key:${expiredHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2020-01-01T00:00:00Z' }));
  await kv.put('bootstrap.json', JSON.stringify({ generated_at: '2026-12-29T12:00:00+08:00', items: [] }));
  await kv.put('pro-standards.json', JSON.stringify({ total: 189, items: [] }));

  for (const priv of ['sources.json', 'feedback_profile.json', 'feedback.json', 'pro-standards.json', 'pro-digests.json', '../wrangler.toml']) {
    assert.equal((await send(`/data/${priv}`)).status, 404);
  }

  const protectedRoutes = [
    '/api/v1/pulse', '/api/v1/standards', '/api/v1/deadlines', '/api/v1/theses',
    '/api/v1/taxonomy', '/api/v1/compliance', '/api/v1/framework', '/api/v1/market',
    '/api/v1/pro/standards', '/api/pro/standards.json',
  ];
  const futureExp = Math.floor(Date.now() / 1000) + 3600;
  const goodSig = nodeCrypto.createHmac('sha256', env.INGEST_TOKEN).update(`${validHash}.${futureExp}`).digest('hex');
  const tamperedCookie = `radar_pro_session=${validHash}.${futureExp}.${'0'.repeat(64)}`;
  const validCookie = `radar_pro_session=${validHash}.${futureExp}.${goodSig}`;

  for (const route of protectedRoutes) {
    assert.equal((await send(route)).status, 401);
    assert.equal((await send(route, { Authorization: `Bearer ${expiredKey}` })).status, 401);
    assert.equal((await send(route, { Cookie: tamperedCookie })).status, 401);
    assert.equal((await send(route, { Authorization: `Bearer ${validKey}` })).status, 200);
    assert.equal((await send(route, { Cookie: validCookie })).status, 200);
  }

  // Counterexample I21a: Updating index.html asset hash + PUT /data/_sync/bootstrap.json MUST purge __tpl__ & snap:bootstrap.json immediately
  const root1 = await send('/');
  assert.equal(root1.status, 200);
  assert.ok((root1.headers.get('Link') || '').includes('aaaa1111'));
  const root1Ram = await send('/');
  assert.equal(root1Ram.headers.get('X-Radar-Tier'), 'RAM');

  currentAssetHash = 'bbbb2222';
  const newBoot = JSON.stringify({ generated_at: '2026-12-30T01:00:00+08:00', items: [{ id: 'fresh-1', title: '新同步条目', track: 'tech', relevance: 'core' }] });
  const syncRes = await send('/data/_sync/bootstrap.json', { Authorization: `Bearer ${env.INGEST_TOKEN}`, 'Content-Type': 'application/json' }, 'PUT', newBoot);
  assert.equal(syncRes.status, 200);

  const root2 = await send('/');
  assert.ok((root2.headers.get('Link') || '').includes('bbbb2222'), '__tpl__ must be purged on _sync so new asset hash is served immediately');
  assert.ok((await root2.text()).includes('新同步条目'));
  const pulseAfterSync = await (await send('/api/v1/pulse', { Authorization: `Bearer ${validKey}` })).json();
  assert.equal(pulseAfterSync.generated_at, '2026-12-30T01:00:00+08:00', 'snap:bootstrap.json must be purged on _sync');

  // Counterexample I21b: Admin key revocation MUST immediately invalidate RAM-cached Bearer & Cookie sessions
  const delRes = await send(`/api/_admin/keys/${validHash}`, { Authorization: `Bearer ${env.INGEST_TOKEN}` }, 'DELETE');
  assert.equal(delRes.status, 200);
  assert.equal((await send('/api/v1/pulse', { Authorization: `Bearer ${validKey}` })).status, 401, 'Revoked Bearer key must immediately 401 without waiting for RAM TTL');
  assert.equal((await send('/api/v1/pulse', { Cookie: validCookie })).status, 401, 'Revoked Cookie session must immediately 401 without waiting for RAM TTL');

  // Webhook replay idempotence + single-reveal claim burn invariant
  const nowSec = Math.floor(Date.now() / 1000);
  const webhookPayload = JSON.stringify({
    type: 'checkout.session.completed',
    data: { object: { id: 'cs_live_prop_test_1', payment_status: 'paid', metadata: { plan: 'pro_annual' } } },
  });
  const whSig = nodeCrypto.createHmac('sha256', env.STRIPE_WEBHOOK_SECRET).update(`${nowSec}.${webhookPayload}`).digest('hex');

  const mintedHashes = new Set();
  for (let replay = 0; replay < 5; replay++) {
    const res = await send('/api/webhooks/stripe', { 'Stripe-Signature': `t=${nowSec},v1=${whSig}`, 'Content-Type': 'application/json' }, 'POST', webhookPayload);
    assert.equal(res.status, 200);
    const data = await res.json();
    mintedHashes.add(data.key_hash);
    assert.equal(replay === 0 ? data.minted : data.idempotent, true);
  }
  assert.equal(mintedHashes.size, 1);

  const claim1 = await send('/api/billing/claim', { 'Content-Type': 'application/json' }, 'POST', JSON.stringify({ session_id: 'cs_live_prop_test_1' }));
  assert.equal(claim1.status, 200);
  assert.ok((await claim1.json()).key.startsWith('rbt_live_'));
  for (let retry = 0; retry < 3; retry++) {
    assert.equal((await send('/api/billing/claim', { 'Content-Type': 'application/json' }, 'POST', JSON.stringify({ session_id: 'cs_live_prop_test_1' }))).status, 409);
  }
  assert.equal('raw_key' in JSON.parse(await kv.get('billing_claim:cs_live_prop_test_1')), false);
});
