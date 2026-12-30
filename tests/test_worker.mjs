import test from "node:test";
import assert from "node:assert/strict";
import nodeCrypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import worker from "../cloudflare/worker.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");

// Provide Cloudflare Workers SubtleCrypto timingSafeEqual extension if absent in Node Web Crypto
if (globalThis.crypto?.subtle && typeof globalThis.crypto.subtle.timingSafeEqual !== "function") {
  globalThis.crypto.subtle.timingSafeEqual = (a, b) => {
    const ba = Buffer.from(a instanceof ArrayBuffer ? a : a.buffer);
    const bb = Buffer.from(b instanceof ArrayBuffer ? b : b.buffer);
    if (ba.length !== bb.length) return false;
    return nodeCrypto.timingSafeEqual(ba, bb);
  };
}

class MockKV {
  constructor() {
    this.store = new Map();
  }

  async put(key, value, options = {}) {
    let bytes;
    if (typeof value === "string") {
      bytes = new TextEncoder().encode(value);
    } else if (value instanceof ArrayBuffer) {
      bytes = new Uint8Array(value.slice(0));
    } else if (ArrayBuffer.isView(value)) {
      bytes = new Uint8Array(value.buffer.slice(value.byteOffset, value.byteOffset + value.byteLength));
    } else {
      bytes = new TextEncoder().encode(String(value));
    }
    this.store.set(String(key), {
      bytes,
      metadata: options.metadata ? structuredClone(options.metadata) : null,
      expirationTtl: options.expirationTtl ?? null,
    });
  }

  _decode(entry, type = "text") {
    if (!entry) return null;
    if (type === "arrayBuffer") {
      return entry.bytes.buffer.slice(entry.bytes.byteOffset, entry.bytes.byteOffset + entry.bytes.byteLength);
    }
    if (type === "stream") {
      const copy = entry.bytes.slice();
      return new ReadableStream({
        start(controller) {
          controller.enqueue(copy);
          controller.close();
        },
      });
    }
    const text = new TextDecoder().decode(entry.bytes);
    if (type === "json") {
      return JSON.parse(text);
    }
    return text;
  }

  async get(key, options) {
    const type = typeof options === "string" ? options : (options?.type || "text");
    const entry = this.store.get(String(key));
    if (!entry) return null;
    return this._decode(entry, type);
  }

  async getWithMetadata(key, options) {
    const type = typeof options === "string" ? options : (options?.type || "text");
    const entry = this.store.get(String(key));
    if (!entry) return { value: null, metadata: null };
    return {
      value: this._decode(entry, type),
      metadata: entry.metadata ? structuredClone(entry.metadata) : null,
    };
  }

  async delete(key) {
    this.store.delete(String(key));
  }
}

class MockCache {
  constructor() {
    this.entries = new Map();
  }

  _key(reqOrUrl) {
    return typeof reqOrUrl === "string" ? reqOrUrl : reqOrUrl.url;
  }

  async match(reqOrUrl) {
    const rec = this.entries.get(this._key(reqOrUrl));
    if (!rec) return undefined;
    return new Response(rec.bodyBytes.slice(), {
      status: rec.status,
      headers: new Headers(rec.headers),
    });
  }

  async put(reqOrUrl, response) {
    const buf = await response.clone().arrayBuffer();
    this.entries.set(this._key(reqOrUrl), {
      status: response.status,
      headers: [...response.headers.entries()],
      bodyBytes: new Uint8Array(buf),
    });
  }

  async delete(reqOrUrl) {
    return this.entries.delete(this._key(reqOrUrl));
  }
}

function createExecCtx() {
  const tasks = [];
  return {
    waitUntil(promise) {
      tasks.push(Promise.resolve(promise));
    },
    async flush() {
      while (tasks.length > 0) {
        const batch = tasks.splice(0, tasks.length);
        await Promise.all(batch);
      }
    },
  };
}

function hmacHex(secret, message) {
  return nodeCrypto.createHmac("sha256", secret).update(message, "utf8").digest("hex");
}

function sha256HexNode(text) {
  return nodeCrypto.createHash("sha256").update(text, "utf8").digest("hex");
}

function createTestHarness(envOverrides = {}, originHandlers = {}) {
  const kv = new MockKV();
  const defaultCache = new MockCache();
  globalThis.caches = { default: defaultCache };

  const fetchCalls = [];
  globalThis.fetch = async (input, init) => {
    const req = input instanceof Request ? input : new Request(String(input), init);
    const u = new URL(req.url);
    fetchCalls.push({ url: req.url, method: req.method, req, init });

    if (originHandlers[req.url]) {
      return originHandlers[req.url](req, init);
    }
    if (originHandlers[u.pathname]) {
      return originHandlers[u.pathname](req, init);
    }

    if (u.origin === "https://robotics.elizen.me" && (u.pathname === "/index.html" || u.pathname === "/")) {
      return new Response(
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><script type="module" src="./assets/app.js?v=deadbeef01"></script></head><body><main class="container page-canvas" id="page-canvas"><div class="loading-state">加载中…</div></main></body></html>',
        { status: 200, headers: { "Content-Type": "text/html; charset=utf-8" } }
      );
    }

    return new Response("Origin 404", { status: 404 });
  };

  const env = {
    RADAR_KV: kv,
    INGEST_TOKEN: "test_ingest_secret_token_2027",
    ...envOverrides,
  };

  async function send(pathOrUrl, init = {}) {
    const fullUrl = pathOrUrl.startsWith("http")
      ? pathOrUrl
      : `https://robotics.elizen.me${pathOrUrl}`;
    const ctx = createExecCtx();
    const res = await worker.fetch(new Request(fullUrl, init), env, ctx);
    await ctx.flush();
    return res;
  }

  return { kv, defaultCache, env, fetchCalls, send };
}

const SAMPLE_BOOTSTRAP = {
  generated_at: "2026-12-28T14:30:00+08:00",
  counts: {
    core_docs: 42,
    all_docs: 80,
    core_tracks: { committee: 8, standard: 16, policy: 5, industry: 7, tech: 6 },
    videos: 6,
  },
  has_weekly_digest: true,
  hourly_pulse: {
    synced_at: "2026-12-29T14:30:00+08:00",
    total_sources: 97,
    healthy_sources: 95,
    total_projects: 978,
    last_run: { new_count: 4, status_changes_count: 1, started_at: "2026-12-29T14:15:00+08:00" },
    window_24h: {
      new_count: 18,
      status_changes_count: 3,
      by_tab: { agi_tech: 7, market: 5, policy_standard: 4, video: 2 },
      headline_summary: "最近 24 小时新收录 18 条动态（AI与技术 7 · 出货与融资 5 · 政策与标准 4 · 访谈视频 2），3 项标准进度更新。",
    },
    window_7d: {
      new_count: 86,
      by_tab: { agi_tech: 34, market: 22, policy_standard: 19, video: 11 },
      open_deadlines_count: 18,
    },
    recent_increments: [],
  },
  standards_summary: {
    total: 189,
    open_deadlines_count: 2,
    stage_counts: { 拟立项: 13, 立项: 20, 正在审批: 115, 现行: 41 },
  },
  frontpage: {
    cover: {
      period: "special",
      key: "2027-01-four-dimensional-essence",
      kicker: "方法与数据 · 四条主线核对",
      headline: "具身智能行业判断：大模型进展、量产指标、实际交付与标准规则",
      deck: "把大模型能力、工程成本、主机厂交付台账和标准规则放在一起交叉核对。",
      free_full: true,
      reading_time_min: 22,
    },
    pillars: [
      {
        id: "agi_to_ceiling",
        code: "01",
        support_formula: "通用模型能解决什么、还差在哪",
        name: "AI 与大模型",
        essence: "通用多模态模型正在覆盖高层任务规划，真实难点留在高频力触觉控制与现场纠错数据。",
        headline_metric: "9 项大模型能力进展",
        target_view: "market",
        target_sub: "agi",
      },
      {
        id: "tech_to_industry",
        code: "02",
        support_formula: "成功率、延迟功耗与寿命能不能进厂",
        name: "技术与量产",
        essence: "端侧 P99 延迟、空载功耗与线束寿命决定轮式升降双臂比双足更早进厂。",
        headline_metric: "9 个方向工程对比",
        target_view: "framework",
        target_sub: "matrix",
      },
      {
        id: "market_to_reality",
        code: "03",
        support_formula: "实际交付了多少、客户有没有复购",
        name: "出货与融资",
        essence: "区分意向签约与已验收交付，跟踪老客户复购和一二级资金流向。",
        headline_metric: "17 家主机厂出货台账",
        target_view: "market",
        target_sub: "shipments",
      },
      {
        id: "standard_to_policy",
        code: "04",
        support_formula: "谁在牵头定规则、强制门槛在哪",
        name: "政策与标准",
        essence: "从强制性安全国标与训练场统一规范看清准入门槛与政策支持方向。",
        headline_metric: "6 项政策方向解读",
        target_view: "standards",
        target_sub: "policy-lens",
      },
    ],
    dossiers: [
      {
        kind: "view",
        target_view: "framework",
        target_tab: "matrix",
        key: "",
        kicker: "行业判断 · 逐项核对",
        title: "9 个热门方向进展对比：哪些开始落地、哪些卡在工程关",
        desc: "并排核对大模型进展、端侧工程账、实际出货复购与政策标准要求。",
      },
      {
        kind: "view",
        target_view: "market",
        target_tab: "shipments",
        key: "",
        kicker: "出货与融资 · 核实台账",
        title: "公开订单口径 vs 已核实交付台账 · 一二级资金流向",
        desc: "区分意向协议与实际在岗数量，追踪全球与中国主机厂交付进度。",
      },
      {
        kind: "standards",
        target_tab: "compliance",
        key: "",
        kicker: "政策与标准 · 免费全库",
        title: "产品准入合规自检与九部门 50 子门类标准清单",
        desc: "按本体构型与目标市场生成强制性红线清单。",
      },
    ],
    deadlines: [
      {
        id: "std-wm-1",
        title: "工业智能模型与系统 世界模型 第1部分",
        code: "2026006743",
        status: "拟立项",
        org: "SAC/TC28",
        deadline: "2027-01-01",
        days_left: 4,
        drafting_orgs_count: 12,
        url: "https://std.samr.gov.cn/gb/1",
      },
      {
        id: "std-data-1",
        title: "人形机器人数据采集技术要求",
        code: "2026-0576T-SJ",
        status: "正在审批",
        org: "HEIS",
        deadline: "2027-01-21",
        days_left: 24,
        drafting_orgs_count: 66,
        url: "https://std.miit.gov.cn/hb/1",
      },
    ],
    featured_video: {
      video_id: "ZEheHVY89Iw",
      title: "Dwarkesh × Sergey Levine 深度访谈",
      org: "Physical Intelligence",
      status: "大佬访谈",
      takeaway: "部署机队持续回流数据将构成核心壁垒。",
    },
    editor_notes: {
      "std-data-1": "66 家起草单位联合报批，明确多模态同步采样要求。",
    },
  },
  items: [
    {
      id: "std-data-1",
      title: "人形机器人数据采集技术要求",
      plan_code: "2026-0576T-SJ",
      track: "standard",
      tracks: ["standard", "committee"],
      relevance: "core",
      status: "正在审批",
      org: "HEIS",
      published_at: "2026-12-23",
      summary: "报批公示中，截止 2027-01-21。",
      url: "https://std.miit.gov.cn/hb/1",
    },
  ],
  wire: [
    {
      author_name: "电子标准院",
      published_at: "2026-12-28",
      text: "九部门发布人形机器人产业标准体系建设指南（2026版）。",
      tracks: ["policy", "standard"],
    },
  ],
};

const SAMPLE_META = {
  generated_at: "2026-12-28T14:30:00+08:00",
  total_items: 1030,
  total_projects: 976,
  tracks: { committee: 123, standard: 270, policy: 31, industry: 226, tech: 326 },
  digests_count: { weekly: 1, monthly: 1, special: 2 },
};

const SAMPLE_THESES = {
  version: 1,
  updated_at: "2026-12-28",
  theses: [
    {
      id: "video-supervision-world-models",
      slug: "video-supervision-world-models",
      lens: "agi",
      category: "世界模型",
      title: "训练期预测未来帧的视频监督是否是关键变量？",
      core_question: "WAM 超越 VLA 的核心机制是什么？",
      verdict: "训练期视频监督显著提升抗干扰与数据扩展性。",
      confidence: "高",
      pro_evidence: [{ claim: "移除未来帧监督后成功率下降 16 个百分点", source: "arXiv:2612.41454v1" }],
      counter_evidence: [{ claim: "推理期显式生成视频延迟达 399 ms", source: "arXiv:2612.41454v1" }],
      related_standards: ["2026006743"],
      watch_metrics: ["Fast-WAM 量产复现率"],
    },
    {
      id: "on-device-compute-energy-bottleneck",
      slug: "on-device-compute-energy-bottleneck",
      lens: "tech_industry",
      category: "端侧算力",
      title: "端侧芯片选型卡点在峰值算力还是共享干扰？",
      core_question: "50Hz 运控与大模型共享 GPU 会发生什么？",
      verdict: "EmbodiedPerf 实测显示无协调共享 GPU 会导致 P99 响应超限。",
      confidence: "高",
      pro_evidence: [{ claim: "Jetson Thor P99 控制延迟升至 21.9 ms", source: "EmbodiedPerf" }],
      counter_evidence: [],
      related_standards: ["《人形机器人 电气安全要求》"],
      watch_metrics: ["P99 控制响应时间"],
    },
  ],
};

const SAMPLE_TAXONOMY = {
  version: 1,
  generated_at: "2026-12-28T14:30:00+08:00",
  guideline_ref: "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》",
  summary: {
    total_pillars: 6,
    total_subcategories: 50,
    covered_subcategories: 34,
    whitespace_subcategories: 16,
    mapped_standards_count: 189,
    mandatory_count: 9,
    open_deadlines_count: 2,
  },
  pillars: [
    {
      code: "B",
      name: "类脑与智算",
      desc: "数据、基础模型、世界模型与端云算力协同",
      standards_count: 38,
      mandatory_count: 0,
      subcategories: [
        { code: "BB", name: "数据", pillar: "B", count: 9, mandatory_count: 0, is_whitespace: false, sample_standards: [] },
        { code: "BD", name: "世界模型", pillar: "B", count: 3, mandatory_count: 0, is_whitespace: false, sample_standards: [] },
      ],
    },
    {
      code: "F",
      name: "安全伦理",
      desc: "整机机械电气安全、物理熔断、网络安全与算法迭代审计",
      standards_count: 27,
      mandatory_count: 9,
      subcategories: [
        { code: "FB", name: "物理熔断安全", pillar: "F", count: 4, mandatory_count: 4, is_whitespace: false, sample_standards: [] },
        { code: "FD", name: "算法迭代审计", pillar: "F", count: 2, mandatory_count: 1, is_whitespace: false, sample_standards: [] },
      ],
    },
  ],
  compliance_profiles: {
    morphologies: [
      { id: "biped_humanoid", label: "双足通用人形整机" },
      { id: "dexterous_hand", label: "灵巧手与专用末端执行器" },
    ],
    markets: [
      { id: "cn", label: "中国大陆准入（国标 / 行标 / 强标）" },
      { id: "eu", label: "欧盟出海（EU AI Act / ISO / 机械法规）" },
    ],
    subsystems: [
      { id: "safety_electrical", label: "物理熔断、电气与机械安全" },
      { id: "battery_power", label: "高倍率动力电芯与运输合规" },
      { id: "model_ota", label: "端侧模型、世界模型与算法迭代审计" },
    ],
    rules: [
      {
        rule_id: "R-CN-ELEC",
        title: "人形整机电气安全与物理熔断回路强制核验",
        severity: "mandatory",
        morphologies: ["biped_humanoid"],
        markets: ["cn"],
        subsystems: ["safety_electrical"],
        pillar_code: "F",
        action: "配置独立硬件 STO 安全扭矩关断回路并完成绝缘耐压测试。",
        standard_refs: ["《人形机器人 电气安全要求》"],
        matched_standards: [
          {
            id: "gb-elec-1",
            code: "强标立项-01",
            title: "人形机器人 电气安全要求",
            status: "拟立项",
            deadline: "2027-01-12",
            days_left: 15,
            url: "https://std.miit.gov.cn/gb/elec",
          },
        ],
      },
      {
        rule_id: "R-CN-OTA",
        title: "端侧世界模型分级与高频 OTA 迭代审计",
        severity: "high",
        morphologies: ["biped_humanoid", "dexterous_hand"],
        markets: ["cn"],
        subsystems: ["model_ota"],
        pillar_code: "B",
        action: "留存每次策略权重下发签名、回滚阈值及异常接管记录。",
        standard_refs: ["GB/Z 312-2026", "2026006743"],
        matched_standards: [
          {
            id: "std-wm-1",
            code: "2026006743",
            title: "工业智能模型与系统 世界模型 第1部分",
            status: "拟立项",
            deadline: "2027-01-01",
            days_left: 4,
            url: "https://std.samr.gov.cn/gb/1",
          },
        ],
      },
      {
        rule_id: "R-CN-BATT",
        title: "高倍率动力锂电组热失控与运输鉴定",
        severity: "mandatory",
        morphologies: ["biped_humanoid"],
        markets: ["cn"],
        subsystems: ["battery_power"],
        pillar_code: "C",
        action: "完成脉冲温升与 UN 38.3 运输报告。",
        standard_refs: ["UN 38.3"],
        matched_standards: [],
      },
    ],
  },
};

/* ==========================================================================
   1. Edge SSR, __RADAR_BOOT__ Injection & PoP Cache Purge
   ========================================================================== */

test("Edge SSR injects __RADAR_BOOT__, renders frontpage DOM, caches at PoP, and purges on _sync", async () => {
  const { kv, send } = createTestHarness();
  await kv.put("bootstrap.json", JSON.stringify(SAMPLE_BOOTSTRAP), {
    metadata: { updatedAt: "2026-12-28T06:30:00Z" },
  });

  const res1 = await send("/");
  assert.equal(res1.status, 200);
  assert.equal(res1.headers.get("X-Radar-Cache"), "MISS");
  assert.equal(res1.headers.get("X-Radar-Boot"), "injected");
  assert.equal(res1.headers.get("X-Radar-SSR"), "rendered");
  const html1 = await res1.text();
  assert.match(html1, /data-ssr="1"/);
  assert.equal(/<section class="hourly-pulse">/.test(html1), false, "SSR front page must NOT render hourly-pulse bar");
  assert.equal(html1.includes("复制今日简报"), false, "SSR front page must NOT render copy daily brief button");
  assert.match(html1, /具身智能行业判断：大模型进展、量产指标、实际交付与标准规则/);
  assert.match(html1, /<button type="button" class="text-btn" data-ssr-view="industry">产业与资本 →<\/button>/);
  assert.match(html1, /<button type="button" class="text-btn is-muted" data-ssr-view="standards">标准体系 →<\/button>/);
  assert.match(html1, /<section class="fp-lenses">/);
  assert.match(html1, /<span class="fp-lens-code">01<\/span><span class="fp-lens-formula">通用模型能解决什么、还差在哪<\/span>/);
  assert.match(html1, /<div class="fp-lens-name">AI 与大模型<\/div>/);
  assert.match(html1, /<span class="fp-lens-metric">9 项大模型能力进展 →<\/span>/);
  assert.match(html1, /data-ssr-view="standards">标准体系 →<\/button>/);
  assert.equal(/fp-dossiers/.test(html1), false, "SSR front page must NOT render redundant fp-dossiers strip");
  assert.match(html1, /<script id="__RADAR_BOOT__" type="application\/json">/);
  assert.match(html1, /\/thumb\/[A-Za-z0-9_-]{11}\.jpg\?q=max/, "SSR front page must render real video cover via same-origin edge-cached /thumb/");
  assert.match(html1, /<div class="fp-play-btn"><span class="vg-mini-tri"><\/span><\/div>/);
  assert.equal(/<(?:img|iframe)\b[^>]+(?:ytimg\.com|youtube\.com|youtube-nocookie\.com)/i.test(html1), false, "SSR front page DOM must never block on external YouTube/ytimg hosts");
  assert.equal((res1.headers.get("Link") || "").includes("as=font"), false, "Root HTML must not push heavy font preloads");
  assert.match(res1.headers.get("Server-Timing") || "", /edge;dur=/);

  // Second request hits isolate RAM / PoP cache in < 1ms
  const res2 = await send("/");
  assert.equal(res2.status, 200);
  assert.equal(res2.headers.get("X-Radar-Cache"), "HIT");
  assert.equal(res2.headers.get("X-Radar-Tier"), "RAM");

  // HEAD / returns empty body with headers
  const headRes = await send("/", { method: "HEAD" });
  assert.equal(headRes.status, 200);
  assert.equal(await headRes.text(), "");

  // Syncing bootstrap.json purges root PoP cache
  const syncRes = await send("/data/_sync/bootstrap.json", {
    method: "PUT",
    headers: {
      Authorization: "Bearer test_ingest_secret_token_2027",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(SAMPLE_BOOTSTRAP),
  });
  assert.equal(syncRes.status, 200);

  const resAfterSync = await send("/");
  assert.equal(resAfterSync.headers.get("X-Radar-Cache"), "MISS");
});

/* ==========================================================================
   2. Strict 404 Redlines, Public Data Layer & ETag 304
   ========================================================================== */

test("Public /data/* serves theses.json & taxonomy.json with ETag 304 while strictly 404-blocking private/Pro files", async () => {
  const { kv, send } = createTestHarness();

  // Seed forbidden keys into KV to prove Worker STILL blocks them with HTTP 404
  const forbidden = [
    "sources.json",
    "feedback_profile.json",
    "feedback.json",
    "pro-standards.json",
    "pro-digests.json",
  ];
  for (const name of forbidden) {
    await kv.put(name, JSON.stringify({ secret: "must-never-leak" }));
    const blocked = await send(`/data/${name}`);
    assert.equal(blocked.status, 404, `Expected strict 404 for /data/${name}`);
    const blockedBody = await blocked.text();
    assert.equal(blockedBody.includes("must-never-leak"), false);
  }

  // Sync theses.json and taxonomy.json via /data/_sync/
  for (const [file, payload] of [
    ["theses.json", SAMPLE_THESES],
    ["taxonomy.json", SAMPLE_TAXONOMY],
  ]) {
    const putRes = await send(`/data/_sync/${file}`, {
      method: "PUT",
      headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
      body: JSON.stringify(payload),
    });
    assert.equal(putRes.status, 200);
  }

  // Reject unauthorized or forbidden sync target
  const badAuth = await send("/data/_sync/theses.json", {
    method: "PUT",
    headers: { Authorization: "Bearer wrong_token" },
    body: "{}",
  });
  assert.equal(badAuth.status, 401);

  const badFile = await send("/data/_sync/sources.json", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: "{}",
  });
  assert.equal(badFile.status, 400);

  // Read /data/theses.json -> MISS -> ETag -> 304 on PoP HIT
  const r1 = await send("/data/theses.json");
  assert.equal(r1.status, 200);
  assert.equal(r1.headers.get("Access-Control-Allow-Origin"), "*");
  assert.equal(r1.headers.get("X-Radar-Cache"), "MISS");
  const etag = r1.headers.get("ETag");
  assert.ok(etag && etag.startsWith('"kv-theses.json-'));
  const parsedTheses = await r1.json();
  assert.equal(parsedTheses.theses.length, 2);

  const r304 = await send("/data/theses.json", {
    headers: { "If-None-Match": `W/${etag}` },
  });
  assert.equal(r304.status, 304);
  assert.equal(r304.headers.get("X-Radar-Cache"), "HIT");
  assert.equal(await r304.text(), "");
});

/* ==========================================================================
   3. AI-Native & Syndication Root Artifacts (/llms.txt, /llms-full.txt, /feed.xml, /openapi.json)
   ========================================================================== */

test("Root AI-native artifacts sync to KV, enforce exact Content-Types, support ETag 304, and fall back to origin", async () => {
  const { send } = createTestHarness({}, {
    "/llms-full.txt": () =>
      new Response("# Origin Fallback Knowledge Base\n", {
        status: 200,
        headers: { ETag: '"origin-llms-full-v1"' },
      }),
  });

  // 1. Origin fallback when not in KV yet
  const fallbackRes = await send("/llms-full.txt");
  assert.equal(fallbackRes.status, 200);
  assert.equal(fallbackRes.headers.get("X-Radar-Data-Source"), "pages-fallback");
  assert.equal(fallbackRes.headers.get("Content-Type"), "text/plain; charset=utf-8");
  assert.equal(fallbackRes.headers.get("Access-Control-Allow-Origin"), "*");
  assert.match(await fallbackRes.text(), /Origin Fallback Knowledge Base/);

  // 2. Validate payload format checks on /data/_sync/<root-artifact>
  const invalidXml = await send("/data/_sync/feed.xml", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: "not-xml-content",
  });
  assert.equal(invalidXml.status, 400);

  const invalidJson = await send("/data/_sync/openapi.json", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: "[]",
  });
  assert.equal(invalidJson.status, 400);

  // 3. Sync valid llms.txt, feed.xml, openapi.json
  const artifacts = [
    ["llms.txt", "# 具身智能与标准动态雷达\n> 国家级与国际机器人标准实时追踪\n", "text/plain; charset=utf-8"],
    ["feed.xml", '<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Radar</title></feed>', "application/atom+xml; charset=utf-8"],
    ["openapi.json", JSON.stringify({ openapi: "3.1.0", info: { title: "Radar API", version: "1.0.0" } }), "application/json; charset=utf-8"],
  ];

  for (const [name, content, expectedType] of artifacts) {
    const putRes = await send(`/data/_sync/${name}`, {
      method: "PUT",
      headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
      body: content,
    });
    assert.equal(putRes.status, 200, `Sync failed for ${name}`);

    const getRes = await send(`/${name}`);
    assert.equal(getRes.status, 200);
    assert.equal(getRes.headers.get("Content-Type"), expectedType);
    assert.equal(getRes.headers.get("Access-Control-Allow-Origin"), "*");
    assert.equal(getRes.headers.get("X-Radar-Data-Source"), "cloudflare-kv");
    assert.equal(await getRes.text(), content);

    const etag = getRes.headers.get("ETag");
    assert.ok(etag);
    const notMod = await send(`/${name}`, { headers: { "If-None-Match": etag } });
    assert.equal(notMod.status, 304);
  }
});

/* ==========================================================================
   4. Live REST API v1 (/api/v1/*) + Pro Bearer & Cookie Auth
   ========================================================================== */

test("REST API v1 serves pulse, deadlines, theses, taxonomy, compliance, and CORS OPTIONS preflight", async () => {
  const { kv, send } = createTestHarness();
  await kv.put("bootstrap.json", JSON.stringify(SAMPLE_BOOTSTRAP));
  await kv.put("meta.json", JSON.stringify(SAMPLE_META));
  await kv.put(
    "radar.json",
    JSON.stringify({
      generated_at: "2026-12-28T14:30:00+08:00",
      items: [
        ...SAMPLE_BOOTSTRAP.items,
        {
          id: "std-conn-1",
          title: "仿生机器人用连接器 第1部分",
          plan_code: "2026-CONN-01",
          track: "standard",
          status: "征求意见",
          org: "SAC",
          summary: "公开征求意见，截止 2027-01-16。",
          url: "https://std.samr.gov.cn/conn/1",
        },
      ],
    })
  );
  await kv.put("theses.json", JSON.stringify(SAMPLE_THESES));
  await kv.put("taxonomy.json", JSON.stringify(SAMPLE_TAXONOMY));

  // CORS preflight
  const optRes = await send("/api/v1/pulse", { method: "OPTIONS" });
  assert.equal(optRes.status, 204);
  assert.equal(optRes.headers.get("Access-Control-Allow-Origin"), "*");

  // Unauthenticated /api/v1/* must return 401 subscription gate
  assert.equal((await send("/api/v1/pulse")).status, 401);
  assert.equal((await send("/api/v1/deadlines")).status, 401);
  const apiKey = "rbt_live_11112222333344445555666677778888";
  await kv.put(`pro_key:${sha256HexNode(apiKey)}`, JSON.stringify({
    active: true,
    plan: "pro_annual",
    expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
  }));
  const authSend = (path, init = {}) => send(path, {
    ...init,
    headers: { ...(init.headers || {}), Authorization: `Bearer ${apiKey}` },
  });

  // /api/v1/pulse (authenticated)
  const pulseRes = await authSend("/api/v1/pulse");
  assert.equal(pulseRes.status, 200);
  assert.equal(pulseRes.headers.get("Access-Control-Allow-Origin"), "*");
  const pulse = await pulseRes.json();
  assert.equal(pulse.ok, true);
  assert.equal(pulse.counts.total_projects, 976);
  assert.equal(pulse.standards_summary.total, 189);
  assert.equal(pulse.cover.key, "2027-01-four-dimensional-essence");
  assert.equal(pulse.open_deadlines.length, 2);
  assert.equal(pulse.top_signals.length, 1);

  // /api/v1/deadlines sorted ascending + ?max_days= filter
  const dlAllRes = await authSend("/api/v1/deadlines");
  const dlAll = await dlAllRes.json();
  assert.equal(dlAll.ok, true);
  assert.equal(dlAll.count, 3);
  assert.deepEqual(
    dlAll.deadlines.map((d) => d.days_left),
    [4, 19, 24]
  );

  const dlUrgentRes = await authSend("/api/v1/deadlines?max_days=20");
  const dlUrgent = await dlUrgentRes.json();
  assert.equal(dlUrgent.count, 2);
  assert.ok(dlUrgent.deadlines.every((d) => d.days_left <= 20));

  const dlBadRes = await authSend("/api/v1/deadlines?max_days=-5");
  assert.equal(dlBadRes.status, 400);

  // /api/v1/theses (?category= & ?q=)
  const thCatRes = await authSend(`/api/v1/theses?category=${encodeURIComponent("世界模型")}`);
  const thCat = await thCatRes.json();
  assert.equal(thCat.ok, true);
  assert.equal(thCat.count, 1);
  assert.equal(thCat.theses[0].id, "video-supervision-world-models");

  const thQueryRes = await authSend("/api/v1/theses?q=EmbodiedPerf");
  const thQuery = await thQueryRes.json();
  assert.equal(thQuery.count, 1);
  assert.equal(thQuery.theses[0].id, "on-device-compute-energy-bottleneck");

  // /api/v1/taxonomy (?pillar=F)
  const taxRes = await authSend("/api/v1/taxonomy?pillar=F");
  const tax = await taxRes.json();
  assert.equal(tax.ok, true);
  assert.equal(tax.summary.total_subcategories, 50);
  assert.equal(tax.pillars.length, 1);
  assert.equal(tax.pillars[0].code, "F");

  const taxBad = await authSend("/api/v1/taxonomy?pillar=Z");
  assert.equal(taxBad.status, 400);

  // /api/v1/compliance (?morphology=biped_humanoid&market=cn&subsystems=safety_electrical,model_ota)
  const compRes = await authSend(
    "/api/v1/compliance?morphology=biped_humanoid&market=cn&subsystems=safety_electrical,model_ota"
  );
  assert.equal(compRes.status, 200);
  const comp = await compRes.json();
  assert.equal(comp.ok, true);
  assert.equal(comp.query.morphology, "biped_humanoid");
  assert.equal(comp.query.market, "cn");
  assert.deepEqual(comp.query.subsystems, ["safety_electrical", "model_ota"]);
  // R-CN-ELEC (mandatory) + R-CN-OTA (high) match; R-CN-BATT (battery_power) excluded!
  assert.equal(comp.matched_rules.length, 2);
  assert.equal(comp.mandatory_count, 1);
  assert.equal(comp.matched_rules[0].rule_id, "R-CN-ELEC");
  assert.equal(comp.urgent_deadlines.length, 2);
  assert.equal(comp.urgent_deadlines[0].days_left, 4);
  assert.match(comp.markdown, /^# 具身智能产品合规与标准对标底稿/);
  assert.match(comp.markdown, /\*\*强制红线\*\*/);
});

test("/api/v1/pro/{standards,digests} enforce Bearer or Cookie Pro auth and return upgrade_url on 401", async () => {
  const { kv, send } = createTestHarness();
  await kv.put("pro-standards.json", JSON.stringify({ generated_at: "2026-12-28", total: 189, items: [{ id: "s1", drafting_orgs: ["电子标准院", "优必选"] }] }));
  await kv.put("pro-digests.json", JSON.stringify({ generated_at: "2026-12-28", monthly: [{ key: "2026-12", markdown: "# Full Pro Monthly" }] }));

  // Unauthenticated -> 401 with upgrade_url
  const unauthRes = await send("/api/v1/pro/standards");
  assert.equal(unauthRes.status, 401);
  const unauthBody = await unauthRes.json();
  assert.deepEqual(unauthBody, {
    ok: false,
    error: "Pro authentication required",
    upgrade_url: "https://robotics.elizen.me/?subscribe=1",
  });

  // Register a valid Pro key
  const rawKey = "rbt_live_0123456789abcdef0123456789abcdef";
  const keyHash = sha256HexNode(rawKey);
  await kv.put(
    `pro_key:${keyHash}`,
    JSON.stringify({
      active: true,
      plan: "team_enterprise",
      seats: 10,
      expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
    })
  );

  // Authenticate via Authorization: Bearer rbt_live_...
  const bearerRes = await send("/api/v1/pro/standards", {
    headers: { Authorization: `Bearer ${rawKey}` },
  });
  assert.equal(bearerRes.status, 200);
  assert.equal(bearerRes.headers.get("Cache-Control"), "private, no-store");
  const proStd = await bearerRes.json();
  assert.equal(proStd.items[0].drafting_orgs.length, 2);

  // Authenticate via radar_pro_session cookie from /api/auth/activate
  const actRes = await send("/api/auth/activate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key: rawKey }),
  });
  assert.equal(actRes.status, 200);
  const setCookie = actRes.headers.get("Set-Cookie") || "";
  assert.match(setCookie, /radar_pro_session=/);
  assert.match(setCookie, /HttpOnly/);
  const cookiePair = setCookie.split(";")[0];

  const cookieRes = await send("/api/v1/pro/digests", {
    headers: { Cookie: cookiePair },
  });
  assert.equal(cookieRes.status, 200);
  const proDig = await cookieRes.json();
  assert.equal(proDig.monthly[0].markdown, "# Full Pro Monthly");
});

/* ==========================================================================
   5. Self-Serve Commercial Billing, Webhooks & One-Time Claim
   ========================================================================== */

test("Billing plans & checkout handle concierge, payment_link, and stripe modes cleanly", async () => {
  // 1. Concierge mode (zero external payment secrets)
  const hConcierge = createTestHarness();
  const plans1 = await (await hConcierge.send("/api/billing/plans")).json();
  assert.equal(plans1.ok, true);
  assert.equal(plans1.checkout_mode, "concierge");
  assert.equal(plans1.tiers.length, 3);
  assert.equal(plans1.tiers[1].id, "pro_annual");
  assert.equal(plans1.tiers[1].price_cny, 299);
  assert.equal(plans1.tiers[2].id, "team_enterprise");
  assert.equal(plans1.tiers[2].price_cny, 2999);
  assert.equal(plans1.tiers[2].seats, 10);

  const coConciergeRes = await hConcierge.send("/api/billing/checkout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ plan: "team_enterprise", email: "lead@robotics.cn" }),
  });
  assert.equal(coConciergeRes.status, 200);
  const coConcierge = await coConciergeRes.json();
  assert.equal(coConcierge.ok, true);
  assert.equal(coConcierge.mode, "concierge");
  assert.match(coConcierge.order_ref, /^ord_\d+_[0-9a-f]{8}$/);
  const storedIntent = hConcierge.kv.store.get(`order_intent:${coConcierge.order_ref}`);
  assert.ok(storedIntent);
  assert.equal(storedIntent.expirationTtl, 604800);

  // 2. Payment link mode
  const hLink = createTestHarness({
    PAYMENT_LINK_PRO: "https://buy.stripe.com/test_pro_link",
  });
  const plans2 = await (await hLink.send("/api/billing/plans")).json();
  assert.equal(plans2.checkout_mode, "payment_link");
  const coLink = await (
    await hLink.send("/api/billing/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plan: "pro_annual", email: "user@example.com" }),
    })
  ).json();
  assert.equal(coLink.mode, "redirect");
  assert.equal(coLink.checkout_url, "https://buy.stripe.com/test_pro_link?prefilled_email=user%40example.com");

  // 3. Stripe API checkout mode
  let capturedStripeForm = "";
  const hStripe = createTestHarness(
    { STRIPE_SECRET_KEY: "sk_test_mock_123" },
    {
      "https://api.stripe.com/v1/checkout/sessions": async (req) => {
        capturedStripeForm = await req.text();
        return new Response(
          JSON.stringify({
            id: "cs_test_session_999",
            url: "https://checkout.stripe.com/c/pay/cs_test_session_999",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      },
    }
  );
  const plans3 = await (await hStripe.send("/api/billing/plans")).json();
  assert.equal(plans3.checkout_mode, "stripe");
  const coStripe = await (
    await hStripe.send("/api/billing/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plan: "pro_annual", email: "pro@example.com" }),
    })
  ).json();
  assert.equal(coStripe.ok, true);
  assert.equal(coStripe.mode, "redirect");
  assert.equal(coStripe.checkout_url, "https://checkout.stripe.com/c/pay/cs_test_session_999");
  const parsedForm = new URLSearchParams(capturedStripeForm);
  assert.equal(parsedForm.get("metadata[plan]"), "pro_annual");
  assert.equal(parsedForm.get("success_url"), "https://robotics.elizen.me/?claim_session={CHECKOUT_SESSION_ID}");
  assert.equal(parsedForm.get("cancel_url"), "https://robotics.elizen.me/?subscribe=1");
});

test("Stripe webhook enforces HMAC-SHA256 + 300s timestamp tolerance, idempotency, and one-time /api/billing/claim", async () => {
  const stripeSecret = "whsec_test_stripe_secret_key_2027";
  const { kv, send } = createTestHarness({
    STRIPE_WEBHOOK_SECRET: stripeSecret,
  });
  await kv.put("pro-standards.json", JSON.stringify({ ok: true, items: [{ id: "pro-1" }] }));

  const eventPayload = JSON.stringify({
    id: "evt_1",
    type: "checkout.session.completed",
    data: {
      object: {
        id: "cs_live_a1b2c3d4e5",
        payment_status: "paid",
        metadata: { plan: "pro_annual" },
        customer_details: { email: "buyer@robotics.cn" },
      },
    },
  });

  const nowSec = Math.floor(Date.now() / 1000);

  // 1. Invalid signature -> 401
  const badSigRes = await send("/api/webhooks/stripe", {
    method: "POST",
    headers: {
      "Stripe-Signature": `t=${nowSec},v1=${"0".repeat(64)}`,
      "Content-Type": "application/json",
    },
    body: eventPayload,
  });
  assert.equal(badSigRes.status, 401);

  // 2. Stale timestamp (> 300s old) -> 401 even with valid HMAC for that old timestamp
  const staleTs = nowSec - 600;
  const staleSig = hmacHex(stripeSecret, `${staleTs}.${eventPayload}`);
  const staleRes = await send("/api/webhooks/stripe", {
    method: "POST",
    headers: {
      "Stripe-Signature": `t=${staleTs},v1=${staleSig}`,
      "Content-Type": "application/json",
    },
    body: eventPayload,
  });
  assert.equal(staleRes.status, 401);

  // 3. Valid signature -> mints rbt_live_<32hex> + stores pro_key & billing_claim
  const validSig = hmacHex(stripeSecret, `${nowSec}.${eventPayload}`);
  const okRes = await send("/api/webhooks/stripe", {
    method: "POST",
    headers: {
      "Stripe-Signature": `t=${nowSec},v1=${validSig}`,
      "Content-Type": "application/json",
    },
    body: eventPayload,
  });
  assert.equal(okRes.status, 200);
  const mintedBody = await okRes.json();
  assert.equal(mintedBody.ok, true);
  assert.equal(mintedBody.minted, true);
  assert.equal(mintedBody.plan, "pro_annual");
  assert.equal(mintedBody.seats, 1);
  assert.equal("raw_key" in mintedBody, false);
  assert.equal("key" in mintedBody, false);

  // 4. Idempotent webhook retry -> does NOT re-mint a new key hash
  const retryRes = await send("/api/webhooks/stripe", {
    method: "POST",
    headers: {
      "Stripe-Signature": `t=${nowSec},v1=${validSig}`,
      "Content-Type": "application/json",
    },
    body: eventPayload,
  });
  assert.equal(retryRes.status, 200);
  const retryBody = await retryRes.json();
  assert.equal(retryBody.idempotent, true);
  assert.equal(retryBody.key_hash, mintedBody.key_hash);

  // 5. One-time /api/billing/claim reveals key once, removes raw_key from KV, and sets valid Pro cookie
  const claimRes1 = await send("/api/billing/claim", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: "cs_live_a1b2c3d4e5" }),
  });
  assert.equal(claimRes1.status, 200);
  const claimCookie = claimRes1.headers.get("Set-Cookie") || "";
  assert.match(claimCookie, /radar_pro_session=/);
  assert.match(claimCookie, /HttpOnly; Secure; SameSite=Lax/);

  const claim1 = await claimRes1.json();
  assert.equal(claim1.ok, true);
  assert.match(claim1.key, /^rbt_live_[0-9a-f]{32}$/);
  assert.equal(sha256HexNode(claim1.key), mintedBody.key_hash);

  // Verify raw_key was deleted from KV billing_claim record immediately
  const storedClaimAfter = await kv.get("billing_claim:cs_live_a1b2c3d4e5", "json");
  assert.equal(storedClaimAfter.claimed, true);
  assert.equal("raw_key" in storedClaimAfter, false);

  // Second claim attempt is rejected (409) and never leaks raw_key
  const claimRes2 = await send("/api/billing/claim", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: "cs_live_a1b2c3d4e5" }),
  });
  assert.equal(claimRes2.status, 409);
  const claim2Text = await claimRes2.text();
  assert.equal(claim2Text.includes(claim1.key), false);

  // Both claimed key (Bearer) and Set-Cookie authenticate Pro endpoints immediately
  const proViaBearer = await send("/api/v1/pro/standards", {
    headers: { Authorization: `Bearer ${claim1.key}` },
  });
  assert.equal(proViaBearer.status, 200);

  const sessionCheck = await send("/api/auth/session", {
    headers: { Cookie: claimCookie.split(";")[0] },
  });
  const sessionJson = await sessionCheck.json();
  assert.equal(sessionJson.pro, true);
});

test("LemonSqueezy webhook verifies X-Signature HMAC-SHA256, mints idempotently on order_created, and supports ls_ claim", async () => {
  const lsSecret = "ls_whsec_test_2027";
  const { send } = createTestHarness({
    LEMONSQUEEZY_WEBHOOK_SECRET: lsSecret,
  });

  const lsPayload = JSON.stringify({
    meta: {
      event_name: "order_created",
      custom_data: { plan: "team_enterprise" },
    },
    data: {
      id: "88421",
      attributes: {
        user_email: "corp@unitree-partner.cn",
        first_order_item: { variant_name: "Team Enterprise Annual" },
      },
    },
  });

  // Invalid signature -> 401
  const badLs = await send("/api/webhooks/lemonsqueezy", {
    method: "POST",
    headers: { "X-Signature": "f".repeat(64), "Content-Type": "application/json" },
    body: lsPayload,
  });
  assert.equal(badLs.status, 401);

  // Valid signature -> mints team_enterprise (10 seats) + billing_claim:ls_88421
  const validLsSig = hmacHex(lsSecret, lsPayload);
  const okLs = await send("/api/webhooks/lemonsqueezy", {
    method: "POST",
    headers: { "X-Signature": validLsSig, "Content-Type": "application/json" },
    body: lsPayload,
  });
  assert.equal(okLs.status, 200);
  const lsBody = await okLs.json();
  assert.equal(lsBody.ok, true);
  assert.equal(lsBody.minted, true);
  assert.equal(lsBody.plan, "team_enterprise");
  assert.equal(lsBody.seats, 10);
  assert.equal(lsBody.claim_session_id, "ls_88421");

  // Idempotent retry -> same key_hash
  const retryLs = await (
    await send("/api/webhooks/lemonsqueezy", {
      method: "POST",
      headers: { "X-Signature": validLsSig, "Content-Type": "application/json" },
      body: lsPayload,
    })
  ).json();
  assert.equal(retryLs.idempotent, true);
  assert.equal(retryLs.key_hash, lsBody.key_hash);

  // Claim via ls_88421
  const claimLs = await (
    await send("/api/billing/claim", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: "ls_88421" }),
    })
  ).json();
  assert.equal(claimLs.ok, true);
  assert.equal(claimLs.plan, "team_enterprise");
  assert.equal(claimLs.seats, 10);
  assert.match(claimLs.key, /^rbt_live_[0-9a-f]{32}$/);
});

/* ==========================================================================
   6. Regression Guards: Proxies, Admin Keys, Legacy Pro Routes & Cold Fallbacks
   ========================================================================== */

test("No regression on /thumb/*, /fonts/*, wire.json cold fallback, compliance fallback, and admin key revocation", async () => {
  const jpegBytes = new Uint8Array([0xff, 0xd8, 0xff, 0xd9]);
  const woffBytes = new Uint8Array([0x77, 0x4f, 0x46, 0x32]);
  const { kv, send } = createTestHarness(
    {},
    {
      "https://i.ytimg.com/vi/ZEheHVY89Iw/maxresdefault.jpg": () =>
        new Response(jpegBytes, { status: 200, headers: { "Content-Type": "image/jpeg" } }),
      "https://fonts.gstatic.com/s/inter/v18/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuLyfAZ9hiA.woff2": () =>
        new Response(woffBytes, { status: 200, headers: { "Content-Type": "font/woff2" } }),
    }
  );

  // 1. YouTube thumbnail proxy + PoP HIT
  const th1 = await send("/thumb/ZEheHVY89Iw.jpg?q=max");
  assert.equal(th1.status, 200);
  assert.equal(th1.headers.get("X-Radar-Cache"), "MISS");
  assert.equal((await th1.arrayBuffer()).byteLength, 4);

  const th2 = await send("/thumb/ZEheHVY89Iw.jpg?q=max");
  assert.equal(th2.headers.get("X-Radar-Cache"), "HIT");

  // 2. Webfont proxy whitelist vs non-whitelisted family 404
  const fnOk = await send("/fonts/s/inter/v18/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuLyfAZ9hiA.woff2");
  assert.equal(fnOk.status, 200);
  assert.equal(fnOk.headers.get("Content-Type"), "font/woff2");

  const fnBlocked = await send("/fonts/s/evilfont/v1/payload.woff2");
  assert.equal(fnBlocked.status, 404);

  // 3. Cold-start /data/wire.json empty fallback & /api/v1/compliance auth gate + built-in fallback
  const wireCold = await (await send("/data/wire.json")).json();
  assert.deepEqual(wireCold, { generated_at: "", items: [] });

  assert.equal((await send("/api/v1/compliance?morphology=biped_humanoid&market=eu")).status, 401);
  const compKey = "rbt_live_aaaa1111bbbb2222cccc3333dddd4444";
  await kv.put(`pro_key:${sha256HexNode(compKey)}`, JSON.stringify({
    active: true,
    plan: "pro_annual",
    expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
  }));
  const compFallback = await (await send("/api/v1/compliance?morphology=biped_humanoid&market=eu", {
    headers: { Authorization: `Bearer ${compKey}` },
  })).json();
  assert.equal(compFallback.ok, true);
  assert.ok(compFallback.matched_rules.length >= 1);
  assert.ok(compFallback.mandatory_count >= 1);
  assert.match(compFallback.markdown, /EU AI Act/);

  // 4. Admin key register -> legacy /api/pro/standards.json -> logout & key revoke
  const adminKey = "rbt_live_fedcba9876543210fedcba9876543210";
  const adminHash = sha256HexNode(adminKey);
  await kv.put("pro-standards.json", JSON.stringify({ total: 10, items: [] }));

  const regRes = await send("/api/_admin/keys", {
    method: "PUT",
    headers: {
      Authorization: "Bearer test_ingest_secret_token_2027",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      hash: adminHash,
      active: true,
      expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
    }),
  });
  assert.equal(regRes.status, 200);

  const legacyProOk = await send("/api/pro/standards.json", {
    headers: { Authorization: `Bearer ${adminKey}` },
  });
  assert.equal(legacyProOk.status, 200);

  // Revoke key via DELETE /api/_admin/keys/<hash>
  const delRes = await send(`/api/_admin/keys/${adminHash}`, {
    method: "DELETE",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
  });
  assert.equal(delRes.status, 200);

  const legacyProRevoked = await send("/api/pro/standards.json", {
    headers: { Authorization: `Bearer ${adminKey}` },
  });
  assert.equal(legacyProRevoked.status, 401);

  const logoutRes = await send("/api/auth/logout", { method: "POST" });
  assert.equal(logoutRes.status, 200);
  assert.match(logoutRes.headers.get("Set-Cookie") || "", /Max-Age=0/);
});

/* ==========================================================================
   7. Phase 2: 4D Essence Framework & Market Ledgers (/data/framework.json, /api/v1/framework, /api/v1/market)
   ========================================================================== */

const SAMPLE_FRAMEWORK = {
  version: 1,
  updated_at: "2026-12-29",
  thesis_statement: "把大模型能力进展、工程量产成本、主机厂实际交付与投融资、标准背后的政策规则放在一起交叉核对。",
  chains: [
    {
      id: "agi_to_ceiling",
      order: 1,
      kicker: "01 · AI 与大模型",
      title: "通用大模型能解决什么、还差在哪",
      phenomenon: "多模态推理与视频世界模型快速迭代",
      support_variables: ["推理延迟", "未来帧视频监督"],
      essence_rule: "纯高层语义封装会被通用大模型直接覆盖，高频力触觉闭环与现场纠错数据才是真门槛。",
      falsification_questions: ["单步延迟能否降至 100ms 内？", "无力觉能否完成毫米插拔？", "端侧驻留功耗占比多少？"],
      related_tracks: ["tech"],
    },
    {
      id: "market_to_reality",
      order: 3,
      kicker: "03 · 出货与融资",
      title: "实际交付了多少、客户有没有复购、钱投向哪",
      phenomenon: "行业频现万台级意向签约宣传",
      support_variables: ["核实在岗台数", "同客户二期复购", "RaaS 回本周期"],
      essence_rule: "无同客户复购与节拍达标的意向订单不代表真实商业落地。",
      falsification_questions: ["是否披露已交付开票台数？", "客户是否续签二期？", "两班倒含换电 TCO 能否 24 个月回本？"],
      related_tracks: ["industry"],
    },
  ],
  cross_matrix: [
    {
      id: "wheeled-dual-arm-logistics",
      track_name: "轮式升降双臂（工业料箱与汽配分拣）",
      diagnosis: "开始落地",
      diagnosis_code: "inflection",
      agi_signal: { level: "强", detail: "WAM 视频监督提升抗背景干扰成功率" },
      tech_industry_signal: { level: "强", detail: "规避双足动态平衡功耗，BOM 与 P99 可控" },
      market_signal: { level: "强", detail: "汽配与物流仓出现百台级在岗复购" },
      policy_standard_signal: { level: "强", detail: "九部门指南 CB 异构肢体正式列入" },
      essence_verdict: "四项条件均已具备，2027 年率先进入批量交付。",
      action_implication: "优先锁定头部客户产线复购与连接器接口标准。",
    },
    {
      id: "pure-vlm-wrapper",
      track_name: "纯语义 VLM 套壳任务规划中间层",
      diagnosis: "路线在变",
      diagnosis_code: "stack_shift",
      agi_signal: { level: "高危", detail: "旗舰多模态基模代际升级直接覆盖高层任务拆解" },
      tech_industry_signal: { level: "弱", detail: "缺乏 50Hz 底层控制协同与接触恢复能力" },
      market_signal: { level: "弱", detail: "客户不愿为纯规划软件单独付费" },
      policy_standard_signal: { level: "中", detail: "纳入通用模型评测范畴" },
      essence_verdict: "很容易被上游通用大模型直接替代。",
      action_implication: "避免投入纯高层语义封装方向。",
    },
  ],
  case_decodings: [
    {
      id: "case-pr-orders",
      title: "“万台战略框架协议”与真实产线在岗率落差",
      surface_phenomenon: "多家主机厂官宣数千至上万台意向订单",
      primary_chain: "market_to_reality",
      structural_breakdown: "框架协议多无排他履约罚则，真实产线受限于节拍效率与换电停机。",
      cross_check: "对照供应链减速器、六维力与电芯实际出货量即可交叉核实。",
      essence_takeaway: "重点跟踪同厂区从 5 台样机扩至 50 台以上的二期复购。",
      date: "2026-12-29",
    },
  ],
  market_ledgers: {
    shipments: [
      {
        company: "宇树科技 (Unitree)",
        region: "中国",
        flagship_product: "G1 / G1-D",
        morphology: "双足人形 / 轮式升降双臂",
        claimed_narrative: "全球科研与工业巡检/汽配试点放量",
        verified_delivery: "G1 系列累计交付逾千台（科研教育与开发端为主，G1-D 进入汽配试点）",
        customer_type: "高校实验室、AI 实验室、汽配产线试点",
        commercial_stage: "科研规模化变现 + 工业小批试点",
        unit_economics: "9.9 万元起，BOM 约 4.15–4.20 万元",
        evidence_tier: "已核实批量交付",
        essence_note: "凭借较低硬件成本率先在科研开发者市场跑通现金流。",
        as_of: "2026-12",
        source_url: "https://www.unitree.com/cn/news/55",
      },
      {
        company: "Agility Robotics",
        region: "美国",
        flagship_product: "Digit",
        morphology: "双足物流搬运人形",
        claimed_narrative: "RoboFab 万台年产能规划",
        verified_delivery: "GXO 等物流仓数十至百台级 RaaS 商业在岗运行",
        customer_type: "第三方物流运营商 (GXO, Schaeffler)",
        commercial_stage: "RaaS 商业付费运营",
        unit_economics: "RaaS 约 $8,500/月 + 现场部署费，约 2 年回本",
        evidence_tier: "已核实 RaaS 商业合同",
        essence_note: "产能规划不等于在岗规模，核心看单仓人机比与跨仓复制速度。",
        as_of: "2026-12",
        source_url: "https://agilityrobotics.com",
      },
    ],
    funding: {
      rotation_summary: [
        {
          layer: "具身基模与世界模型",
          trend: "资金集中",
          share_hint: "头部单轮 $300M–$1B+",
          essence: "产业资金向具备跨本体真机预训练能力的模型团队集中。",
        },
      ],
      deals: [
        {
          entity: "Physical Intelligence (π)",
          region: "美国",
          layer: "具身基模",
          round_and_amount: "Series A/B 累计超 $470M+",
          valuation_or_scale: "$2.4B+",
          key_backers: "Jeff Bezos, Thrive, Lux, OpenAI",
          date: "2025-2026",
          essence_note: "投入跨构型通用动作模型。",
          source_url: "https://www.physicalintelligence.company",
        },
      ],
    },
    agi_spillover: [
      {
        milestone: "GPT-6.3 Astra / ProDigi 自编程双臂推理",
        org: "OpenAI / 学术联合",
        date: "2026-12",
        capability_leap: "120 项双臂任务零样本自编程达 94.2%",
        absorbed_stack: "手工任务状态机与浅层 VLM 任务拆解层",
        remaining_moat: "中位等待 4 分 30 秒，无法替代 50Hz 实时接触控制与力觉恢复",
        impact_level: "高",
        source_url: "https://arxiv.org/abs/2612.41434v1",
      },
    ],
  },
  policy_via_standards: [
    {
      id: "pol-training-ground",
      policy_intent_title: "避免地方低水平重复建场，统一国家级数据采集格式",
      surface_standard_signal: "SJ/T 12353-2026 与 2026-0576T-SJ（66 家共研）密集出台",
      underlying_policy_goal: "以统一元数据与质量分级作为财政补贴和国资采购前置条件。",
      beneficiaries_and_barriers: "参编头部创新中心与主机厂获得数据互通主导地位。",
      linked_standard_codes: ["SJ/T 12353-2026", "2026-0576T-SJ"],
    },
  ],
};

test("/data/framework.json, /api/v1/framework, and /api/v1/market support cold fallbacks, KV sync, and multi-dimensional filters", async () => {
  const { kv, send } = createTestHarness();
  const fwKey = "rbt_live_99998888777766665555444433332222";
  await kv.put(`pro_key:${sha256HexNode(fwKey)}`, JSON.stringify({
    active: true,
    plan: "pro_annual",
    expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
  }));
  const authed = (p, init = {}) => send(p, {
    ...init,
    headers: { ...(init.headers || {}), Authorization: `Bearer ${fwKey}` },
  });

  // 0. Unauthenticated /api/v1/framework & /api/v1/market return 401
  assert.equal((await send("/api/v1/framework")).status, 401);
  assert.equal((await send("/api/v1/market")).status, 401);

  // 1. Graceful cold-start empty-safe structure before framework.json is synced
  const coldFw = await (await authed("/api/v1/framework")).json();
  assert.equal(coldFw.ok, true);
  assert.deepEqual(coldFw.chains, []);
  assert.deepEqual(coldFw.cross_matrix, []);
  assert.ok(coldFw.thesis_statement.length > 0);

  const coldMkt = await (await authed("/api/v1/market")).json();
  assert.equal(coldMkt.ok, true);
  assert.equal(coldMkt.section, "all");
  assert.deepEqual(coldMkt.shipments, []);
  assert.deepEqual(coldMkt.funding.deals, []);
  assert.deepEqual(coldMkt.agi_spillover, []);

  // 2. Sync framework.json via PUT /data/_sync/framework.json and read /data/framework.json with ETag 304
  const syncRes = await send("/data/_sync/framework.json", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: JSON.stringify(SAMPLE_FRAMEWORK),
  });
  assert.equal(syncRes.status, 200);

  const rawDataRes = await send("/data/framework.json");
  assert.equal(rawDataRes.status, 200);
  assert.equal(rawDataRes.headers.get("Access-Control-Allow-Origin"), "*");
  const fwEtag = rawDataRes.headers.get("ETag");
  assert.ok(fwEtag);
  const raw304 = await send("/data/framework.json", { headers: { "If-None-Match": fwEtag } });
  assert.equal(raw304.status, 304);

  // 3. GET /api/v1/framework filters by ?diagnosis= (code or Chinese label) and ?chain=
  const fwAll = await (await authed("/api/v1/framework")).json();
  assert.equal(fwAll.ok, true);
  assert.equal(fwAll.counts.chains, 2);
  assert.equal(fwAll.counts.cross_matrix, 2);
  assert.equal(fwAll.diagnosis_breakdown.inflection, 1);
  assert.equal(fwAll.diagnosis_breakdown.stack_shift, 1);

  const fwInflect = await (await authed("/api/v1/framework?diagnosis=inflection")).json();
  assert.equal(fwInflect.cross_matrix.length, 1);
  assert.equal(fwInflect.cross_matrix[0].id, "wheeled-dual-arm-logistics");

  const fwCnDiag = await (await authed(`/api/v1/framework?diagnosis=${encodeURIComponent("路线在变")}`)).json();
  assert.equal(fwCnDiag.cross_matrix.length, 1);
  assert.equal(fwCnDiag.cross_matrix[0].id, "pure-vlm-wrapper");

  const fwChain = await (await authed("/api/v1/framework?chain=market_to_reality")).json();
  assert.equal(fwChain.chains.length, 1);
  assert.equal(fwChain.chains[0].id, "market_to_reality");
  assert.equal(fwChain.case_decodings.length, 1);
  assert.equal(fwChain.policy_via_standards.length, 0);

  const fwBadDiag = await authed("/api/v1/framework?diagnosis=unknown_diag");
  assert.equal(fwBadDiag.status, 400);

  const fwBadChain = await authed("/api/v1/framework?chain=unknown_chain");
  assert.equal(fwBadChain.status, 400);

  // 4. GET /api/v1/market filters by ?section=shipments|funding|agi and ?q= (matching src/radar/framework.py schema 1-to-1)
  const mktShip = await (await authed("/api/v1/market?section=shipments&q=Unitree")).json();
  assert.equal(mktShip.ok, true);
  assert.equal(mktShip.section, "shipments");
  assert.equal(mktShip.shipments.length, 1);
  assert.equal(mktShip.shipments[0].company, "宇树科技 (Unitree)");
  assert.deepEqual(mktShip.funding.deals, []);
  assert.deepEqual(mktShip.agi_spillover, []);

  const mktFund = await (await authed("/api/v1/market?section=funding")).json();
  assert.equal(mktFund.ok, true);
  assert.equal(mktFund.funding.deals.length, 1);
  assert.equal(mktFund.funding.rotation_summary.length, 1);
  assert.deepEqual(mktFund.shipments, []);

  const mktAgi = await (await authed("/api/v1/market?section=agi&q=ProDigi")).json();
  assert.equal(mktAgi.ok, true);
  assert.equal(mktAgi.agi_spillover.length, 1);
  assert.deepEqual(mktAgi.shipments, []);

  const mktBadSec = await authed("/api/v1/market?section=invalid_sec");
  assert.equal(mktBadSec.status, 400);

  // 5. Consolidated canonical check: duplicate /data/ledgers.json is 404, while /api/v1/ledgers thinly aliases framework.json
  const dupDataRes = await send("/data/ledgers.json");
  assert.equal(dupDataRes.status, 404);

  const aliasLedgers = await (await authed("/api/v1/ledgers?section=shipments&q=Agility")).json();
  assert.equal(aliasLedgers.ok, true);
  assert.equal(aliasLedgers.canonical_source, "framework.json");
  assert.equal(aliasLedgers.shipments.length, 1);
  assert.equal(aliasLedgers.shipments[0].company, "Agility Robotics");

  // 6. Theses ?lens= filter
  await send("/data/_sync/theses.json", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: JSON.stringify(SAMPLE_THESES),
  });
  const lensTheses = await (await authed("/api/v1/theses?lens=agi")).json();
  assert.equal(lensTheses.ok, true);
  assert.equal(lensTheses.count, 1);
  assert.equal(lensTheses.theses[0].id, "video-supervision-world-models");
});

/* ==========================================================================
   8. Round 4: Public Unlocked Standards Library, Weekly Email Leads & Zero AI-Jargon Audit
   ========================================================================== */

test("Public /data/standards.json, GET /api/v1/standards (?stage=&org=&q=), and POST /api/leads/subscribe work cleanly", async () => {
  const { kv, send } = createTestHarness();

  const samplePublicStandards = {
    generated_at: "2026-12-29T14:30:00+08:00",
    total: 2,
    stage_counts: { 正在审批: 1, 现行: 1 },
    level_breakdown: [{ level: "行标", count: 1 }, { level: "国标", count: 1 }],
    deadlines: [{ id: "std-data-1", title: "人形机器人数据采集技术要求", days_left: 23, deadline: "2027-01-21" }],
    top_orgs: [{ name: "优必选", count: 67 }, { name: "电子标准院", count: 65 }],
    top_committees: [{ name: "HEIS", count: 18 }, { name: "SAC/TC28", count: 42 }],
    items: [
      {
        id: "std-data-1",
        title: "人形机器人数据采集技术要求",
        plan_code: "2026-0576T-SJ",
        status: "正在审批",
        level: "行标",
        org: "HEIS",
        drafting_orgs: ["中国电子技术标准化研究院", "深圳市优必选科技股份有限公司"],
        events: [{ date: "2026-12-23", status: "正在审批" }],
        summary: "报批公示中，截止 2027-01-21。",
      },
      {
        id: "std-gbz-312",
        title: "人工智能 具身智能智能化分级",
        std_code: "GB/Z 312-2026",
        status: "现行",
        level: "国标",
        org: "SAC/TC28",
        drafting_orgs: ["中国电子技术标准化研究院"],
        events: [{ date: "2026-11-30", status: "现行" }],
        summary: "国家标准化指导性技术文件。",
      },
    ],
  };

  // Sync public standards.json via /data/_sync/standards.json
  const putStd = await send("/data/_sync/standards.json", {
    method: "PUT",
    headers: { Authorization: "Bearer test_ingest_secret_token_2027" },
    body: JSON.stringify(samplePublicStandards),
  });
  assert.equal(putStd.status, 200);

  // Public GET /data/standards.json returns 200 without auth, while /data/pro-digests.json stays 404
  const pubStdFile = await send("/data/standards.json");
  assert.equal(pubStdFile.status, 200);
  assert.equal((await pubStdFile.json()).items.length, 2);

  await kv.put("pro-digests.json", JSON.stringify({ monthly: [{ key: "2026-12", markdown: "secret" }] }));
  assert.equal((await send("/data/pro-digests.json")).status, 404);
  assert.equal((await send("/api/v1/pro/digests")).status, 401);
  assert.equal((await send("/api/pro/digests.json")).status, 401);

  // /api/v1/standards requires Pro auth (returns 401 when unauthenticated)
  assert.equal((await send("/api/v1/standards")).status, 401);
  const stdKey = "rbt_live_00001111222233334444555566667777";
  await kv.put(`pro_key:${sha256HexNode(stdKey)}`, JSON.stringify({
    active: true,
    plan: "pro_annual",
    expires_at: new Date(Date.now() + 86400 * 1000).toISOString(),
  }));
  const stdAuth = (p) => send(p, { headers: { Authorization: `Bearer ${stdKey}` } });

  // Authenticated GET /api/v1/standards with ?stage=, ?org=, ?q=
  const allStds = await (await stdAuth("/api/v1/standards")).json();
  assert.equal(allStds.ok, true);
  assert.equal(allStds.total, 2);
  assert.equal(allStds.count, 2);
  assert.equal(allStds.top_orgs.length, 2);

  const byOrg = await (await stdAuth(`/api/v1/standards?org=${encodeURIComponent("优必选")}`)).json();
  assert.equal(byOrg.count, 1);
  assert.equal(byOrg.items[0].id, "std-data-1");

  const byStage = await (await stdAuth(`/api/v1/standards?stage=${encodeURIComponent("现行")}`)).json();
  assert.equal(byStage.count, 1);
  assert.equal(byStage.items[0].std_code, "GB/Z 312-2026");

  const byQuery = await (await stdAuth(`/api/v1/standards?q=${encodeURIComponent("数据采集 0576T")}`)).json();
  assert.equal(byQuery.count, 1);
  assert.equal(byQuery.items[0].id, "std-data-1");

  // POST /api/leads/subscribe validation + idempotent KV storage
  const badLead = await send("/api/leads/subscribe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "not-an-email" }),
  });
  assert.equal(badLead.status, 400);

  const okLead1 = await send("/api/leads/subscribe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "Reader@Example.com", source: "homepage_bar" }),
  });
  assert.equal(okLead1.status, 200);
  const leadJson1 = await okLead1.json();
  assert.equal(leadJson1.ok, true);
  assert.equal(leadJson1.already_subscribed, false);

  const expectedHash = sha256HexNode("reader@example.com");
  const storedLead = await kv.get(`lead:${expectedHash}`, "json");
  assert.equal(storedLead.email, "reader@example.com");
  assert.equal(storedLead.source, "homepage_bar");

  const okLead2 = await (
    await send("/api/leads/subscribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "reader@example.com" }),
    })
  ).json();
  assert.equal(okLead2.ok, true);
  assert.equal(okLead2.already_subscribed, true);
});

test("Zero banned AI-jargon words exist anywhere in cloudflare/worker.js or docs/DEPLOYMENT.md", () => {
  // Build banned words without writing literal banned tokens if we also scan test files
  const bannedWords = [
    "透" + "视",
    "外" + "溢",
    "共" + "振",
    "吞" + "噬",
    "破" + "壁",
    "底" + "牌",
    "卖" + "铲",
    "聪" + "明钱",
    "马" + "太效应",
    "极" + "化",
    "薄" + "壳",
    "去" + "水",
    "第一" + "性原理",
    "争" + "鸣",
    "权力" + "图谱",
    "开发者" + "中枢",
    "协议" + "矩阵",
    "情" + "报流",
    "赋" + "能",
    "抓" + "手",
    "心" + "智",
    "闭环" + "矩阵",
    "叙" + "事",
  ];

  for (const relPath of ["cloudflare/worker.js", "docs/DEPLOYMENT.md", "tests/test_worker.mjs"]) {
    const content = fs.readFileSync(path.join(REPO_ROOT, relPath), "utf8");
    for (const word of bannedWords) {
      assert.equal(
        content.includes(word),
        false,
        `Found banned AI-jargon word "${word}" in ${relPath}`
      );
    }
  }
});

