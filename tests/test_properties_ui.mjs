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
  computeItemTracks,
  normalizeItem,
  parseRouteParams,
  buildRouteSearch,
  buildCitationCard,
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

// Deterministic xorshift32 PRNG for reproducible generative property testing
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

/* ==========================================================================
   Invariant I7: Exhaustive Finite-Domain Route Round-Trip & Citation Proof
   ========================================================================== */

test('Formal Proof I7: parseRouteParams(buildRouteSearch(s)) round-trips exhaustively across all 7 views x subviews x filters', () => {
  // 1. Canonical root identity
  assert.equal(buildRouteSearch({ view: 'feed', track: 'all', feedMode: 'incremental', query: '' }), '');

  const queries = ['', 'VLA 世界模型', '2026-0576T-SJ'];

  // 2. Exhaustive feed states: 5 tracks x 3 modes x 3 queries = 45 states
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

  // 3. Exhaustive tech states: 3 subviews x lenses x theses x queries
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

  // 4. Exhaustive industry states: 4 subviews x 5 diagnoses x chains x queries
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

  // 5. Exhaustive policy states: 2 subviews x 3 queries
  for (const sub of POLICY_SUBVIEWS.map((x) => x.id)) {
    for (const q of queries) {
      const s = { view: 'policy', policySub: sub, query: q };
      const p = parseRouteParams(buildRouteSearch(s));
      assert.equal(p.view, 'policy');
      assert.equal(p.policySub, sub);
      assert.equal(p.query, q);
    }
  }

  // 6. Exhaustive standards states: 6 subviews x compliance/matrix params x queries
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

  // 7. Exhaustive reports & agent states (including ca7a91b reportTab preservation)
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

  // 8. Citation Card Deep-Link Integrity across EVERY citation kind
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
   Invariant I8 & I10: 4-Domain MECE Feed Partition & Taxonomy Conservation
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
    assert.equal(allDocs.some((it) => it.media_type === 'video'), false, 'Videos must never appear in document feed');

    const unionIds = new Set();
    for (const dom of ['tech', 'industry', 'policy', 'standard']) {
      for (const it of filterFeedItems(items, { track: dom, relevance: rel })) {
        unionIds.add(it.id);
      }
    }
    for (const it of allDocs) {
      assert.equal(unionIds.has(it.id), true, `Orphaned feed item invisible in all 4 domains: ${JSON.stringify(it)}`);
    }
  }

  // Query monotonicity: filter(q1 + " " + q2) is always a subset of filter(q1)
  const q1Set = new Set(filterFeedItems(items, { track: 'all', relevance: 'all', query: '人形机器人' }).map((x) => x.id));
  const q12 = filterFeedItems(items, { track: 'all', relevance: 'all', query: '人形机器人 世界模型' });
  for (const it of q12) {
    assert.equal(q1Set.has(it.id), true);
  }

  // Word boundary regressions (871537b + 1X)
  assert.equal(computeItemTracks({ track: 'policy', title: 'thermal isolation piece with 11x gain' }).includes('standard'), false);
  assert.equal(computeItemTracks({ track: 'policy', title: 'thermal isolation piece with 11x gain' }).includes('industry'), false);
});

test('Property Proof I10: buildClientTaxonomyFallback conserves 50 subcategories and 0 <= mandatory <= mapped', () => {
  const rng = makePrng(991122);
  const titles = ['人形机器人 电气安全要求', '数据采集技术要求', '灵巧手接口', '世界模型评测', '仿生连接器'];
  for (let trial = 0; trial < 40; trial++) {
    const n = trial === 0 ? 0 : rng.int(1, 35);
    const pool = [];
    for (let i = 0; i < n; i++) {
      pool.push(
        normalizeItem({
          id: `t-${trial}-${i}`,
          track: 'standard',
          std_code: rng.bool(0.3) ? `GB ${1000 + i}-2026` : `GB/T ${2000 + i}-2026`,
          title: rng.pick(titles),
          url: `https://std.samr.gov.cn/gb/${i}`,
        })
      );
    }
    const tax = buildClientTaxonomyFallback(pool, '2026-12-29');
    assert.equal(tax.summary.covered_subcategories + tax.summary.whitespace_subcategories, 50);
    assert.ok(tax.summary.mandatory_count >= 0);
    assert.ok(tax.summary.mandatory_count <= tax.summary.mapped_standards_count);
  }
});

/* ==========================================================================
   Invariant I13 & I6 (JS): Pure-DOM Rich Text XSS Zero-Capability & Kitchen Strip
   ========================================================================== */

test('Property Proof I13 & c8f3b80: appendInlineRichText never emits unsafe elements/URLs and preserves visible text', () => {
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

  for (let i = 0; i < 200; i++) {
    const l1 = rng.pick(labels);
    const u1 = rng.pick(urls);
    const l2 = rng.pick(labels);
    const u2 = rng.pick(urls);
    const input = `前缀<script>bad()</script>[${l1}](${u1})中间[${l2}](${u2})后缀`;

    const nodes = [];
    const mockDoc = {
      createTextNode: (t) => ({ nodeType: 3, textContent: String(t) }),
      createElement: (tag) => ({ tagName: String(tag).toUpperCase(), className: '', href: '', target: '', rel: '', textContent: '' }),
    };
    appendInlineRichText({ ownerDocument: mockDoc, appendChild: (n) => nodes.push(n) }, input);

    for (const n of nodes) {
      if (n.nodeType === 3) continue;
      assert.equal(n.tagName, 'A', 'Only <a> elements may be created');
      assert.equal(n.className, 'ed-inline-link');
      assert.equal(n.target, '_blank');
      assert.equal(n.rel, 'noopener noreferrer');
      assert.ok(n.href.startsWith('https://') || n.href.startsWith('http://'));
      assert.equal(n.href, safeExternalUrl(n.href));
    }
    const renderedText = nodes.map((n) => n.textContent).join('');
    assert.ok(renderedText.includes('前缀<script>bad()</script>'));
    assert.ok(renderedText.includes('后缀'));
  }

  // Kitchen metadata stripping across all Markdown bullet/quote prefixes (c106976)
  const kitchenMd = [
    '* **统计周期**：2026-12-22',
    '+ **全文归档**：18 条',
    '1. **归档文件**：sources/a.md',
    '> **元数据**：internal',
    '保留真实结论（`metadata_fallback`），归档：sources/b.md。',
  ].join('\n');
  const lines = sanitizeEditorialLines(kitchenMd);
  const blocks = parseEditorialBlocks(kitchenMd);
  assert.equal(lines.length, 1);
  assert.equal(lines[0].text.includes('统计周期'), false);
  assert.equal(lines[0].text.includes('sources/'), false);
  assert.equal(lines[0].text.includes('metadata_fallback'), false);
  assert.equal(blocks.length, 1);
});

/* ==========================================================================
   Invariant I14: Worker Auth Matrix, Private 404 Boundary & Webhook Idempotence
   ========================================================================== */

test('Property Proof I14: Worker enforces Pro auth across all /api/v1/* & /api/pro/* routes, 404s private /data/*, and guarantees webhook + claim idempotence', async () => {
  const store = new Map();
  const kv = {
    async get(k) { return store.get(k)?.val ?? null; },
    async getWithMetadata(k) {
      const e = store.get(k);
      if (!e) return { value: null, metadata: null };
      return { value: e.val, metadata: e.meta };
    },
    async put(k, v, opts = {}) { store.set(k, { val: typeof v === 'string' ? v : new TextDecoder().decode(v), meta: opts.metadata || null }); },
    async delete(k) { store.delete(k); },
  };
  globalThis.caches = {
    default: {
      async match() { return undefined; },
      async put() {},
      async delete() { return false; },
    },
  };
  globalThis.fetch = async () => new Response('Not Found', { status: 404 });

  const env = {
    RADAR_KV: kv,
    INGEST_TOKEN: 'ingest_sec_2026',
    STRIPE_WEBHOOK_SECRET: 'whsec_test_2026',
  };

  const validKey = 'rbt_live_0123456789abcdef0123456789abcdef';
  const validHash = nodeCrypto.createHash('sha256').update(validKey).digest('hex');
  const expiredKey = 'rbt_live_expired_key_000000000000000000';
  const expiredHash = nodeCrypto.createHash('sha256').update(expiredKey).digest('hex');

  await kv.put(`pro_key:${validHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2099-01-01T00:00:00Z' }));
  await kv.put(`pro_key:${expiredHash}`, JSON.stringify({ active: true, plan: 'pro_annual', expires_at: '2020-01-01T00:00:00Z' }));
  await kv.put('bootstrap.json', JSON.stringify({ generated_at: '2026-12-29T12:00:00+08:00', items: [] }));
  await kv.put('pro-standards.json', JSON.stringify({ total: 189, items: [] }));

  const send = (p, headers = {}, method = 'GET', body = undefined) =>
    worker.fetch(new Request(`https://robotics.elizen.me${p}`, { method, headers, body }), env, { waitUntil() {} });

  // 1. Exhaustive private /data/* 404 boundary
  for (const priv of ['sources.json', 'feedback_profile.json', 'feedback.json', 'pro-standards.json', 'pro-digests.json', '../wrangler.toml']) {
    const res = await send(`/data/${priv}`);
    assert.equal(res.status, 404, `/data/${priv} must strictly return 404`);
  }

  // 2. Exhaustive auth matrix across protected API endpoints
  const protectedRoutes = [
    '/api/v1/pulse',
    '/api/v1/standards',
    '/api/v1/deadlines',
    '/api/v1/theses',
    '/api/v1/taxonomy',
    '/api/v1/compliance',
    '/api/v1/framework',
    '/api/v1/market',
    '/api/v1/pro/standards',
    '/api/pro/standards.json',
  ];
  const futureExp = Math.floor(Date.now() / 1000) + 3600;
  const goodSig = nodeCrypto.createHmac('sha256', env.INGEST_TOKEN).update(`${validHash}.${futureExp}`).digest('hex');
  const tamperedCookie = `radar_pro_session=${validHash}.${futureExp}.${'0'.repeat(64)}`;
  const validCookie = `radar_pro_session=${validHash}.${futureExp}.${goodSig}`;

  for (const route of protectedRoutes) {
    assert.equal((await send(route)).status, 401, `${route} unauthenticated must be 401`);
    assert.equal((await send(route, { Authorization: `Bearer ${expiredKey}` })).status, 401, `${route} expired key must be 401`);
    assert.equal((await send(route, { Cookie: tamperedCookie })).status, 401, `${route} tampered HMAC cookie must be 401`);
    assert.equal((await send(route, { Authorization: `Bearer ${validKey}` })).status, 200, `${route} valid Bearer must be 200`);
    assert.equal((await send(route, { Cookie: validCookie })).status, 200, `${route} valid signed cookie must be 200`);
  }

  // 3. Stripe webhook replay idempotence + single-reveal claim burn invariant
  const nowSec = Math.floor(Date.now() / 1000);
  const webhookPayload = JSON.stringify({
    type: 'checkout.session.completed',
    data: { object: { id: 'cs_live_prop_test_1', payment_status: 'paid', metadata: { plan: 'pro_annual' } } },
  });
  const whSig = nodeCrypto.createHmac('sha256', env.STRIPE_WEBHOOK_SECRET).update(`${nowSec}.${webhookPayload}`).digest('hex');

  const mintedHashes = new Set();
  for (let replay = 0; replay < 5; replay++) {
    const res = await send(
      '/api/webhooks/stripe',
      { 'Stripe-Signature': `t=${nowSec},v1=${whSig}`, 'Content-Type': 'application/json' },
      'POST',
      webhookPayload
    );
    assert.equal(res.status, 200);
    const data = await res.json();
    mintedHashes.add(data.key_hash);
    if (replay === 0) assert.equal(data.minted, true);
    else assert.equal(data.idempotent, true);
  }
  assert.equal(mintedHashes.size, 1, 'Webhook replays must mint strictly 1 Pro key');

  // First claim succeeds; all subsequent claims return 409 and KV no longer holds raw_key
  const claim1 = await send('/api/billing/claim', { 'Content-Type': 'application/json' }, 'POST', JSON.stringify({ session_id: 'cs_live_prop_test_1' }));
  assert.equal(claim1.status, 200);
  const c1Json = await claim1.json();
  assert.ok(c1Json.key.startsWith('rbt_live_'));

  for (let retry = 0; retry < 3; retry++) {
    const claimAgain = await send('/api/billing/claim', { 'Content-Type': 'application/json' }, 'POST', JSON.stringify({ session_id: 'cs_live_prop_test_1' }));
    assert.equal(claimAgain.status, 409);
  }
  const storedClaim = JSON.parse(await kv.get('billing_claim:cs_live_prop_test_1'));
  assert.equal('raw_key' in storedClaim, false, 'Plaintext key must be burned from KV after single claim');
});
