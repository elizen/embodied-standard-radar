/**
 * Embodied AI & Standard Radar — Edge Performance, REST API v1, Pro Auth & SaaS Billing Worker
 *
 * Routes on robotics.elizen.me:
 *  - GET  /                                            -> Edge HTML with injected __RADAR_BOOT__ + PoP Cache (Single RTT!)
 *  - GET  /{llms.txt,llms-full.txt,feed.xml,openapi.json} -> PoP-cached AI-native & Atom artifacts from RADAR_KV (+ origin fallback)
 *  - GET  /thumb/<11-char-yt-id>.jpg                   -> China-accessible cached YouTube thumbnail proxy (30d immutable)
 *  - GET  /fonts/s/<family>/v<ver>/<file>.woff2        -> China-accessible cached webfont slice proxy (1y immutable)
 *  - GET  /data/{meta,bootstrap,videos,radar,changes,digests,wire,theses,taxonomy,framework,standards}.json -> PoP-cached public layer (+ ETag 304)
 *  - GET  /data/{sources,feedback_profile,feedback,pro-*}.json -> Strict HTTP 404
 *  - PUT  /data/_sync/<file>                           -> Bearer INGEST_TOKEN -> write to RADAR_KV & purge PoP cache
 *  - GET  /api/v1/{pulse,standards,deadlines,theses,taxonomy,compliance,framework,market} -> Public CORS-enabled REST API v1 (+ /api/v1/ledgers thin alias)
 *  - GET  /api/v1/pro/{standards,digests}              -> Pro REST API v1 (Bearer rbt_live_* OR radar_pro_session cookie)
 *  - POST /api/leads/subscribe                         -> Free weekly summary email registration in RADAR_KV
 *  - GET  /api/billing/plans                           -> 3-tier commercial plan metadata & live checkout capability flags
 *  - POST /api/billing/checkout                        -> Self-serve Stripe / Payment Link / zero-crash Concierge checkout
 *  - POST /api/billing/claim                           -> One-time post-checkout Pro key reveal + HttpOnly session cookie
 *  - POST /api/webhooks/{stripe,lemonsqueezy}          -> HMAC-SHA256 verified idempotent Pro key issuance
 *  - PUT  /api/_admin/keys | DELETE /api/_admin/keys/<hash> -> Bearer INGEST_TOKEN -> Pro key management
 *  - POST /api/auth/{activate,logout} | GET /api/auth/session -> Subscriber session management
 *  - GET  /api/pro/{standards,digests}.json            -> Legacy authenticated Pro payloads from KV
 */

const PUBLIC_FILES = new Set([
  "meta.json",
  "bootstrap.json",
  "videos.json",
  "radar.json",
  "changes.json",
  "digests.json",
  "wire.json",
  "theses.json",
  "taxonomy.json",
  "framework.json",
  "standards.json",
]);

const ROOT_ARTIFACT_CONTENT_TYPES = {
  "llms.txt": "text/plain; charset=utf-8",
  "llms-full.txt": "text/plain; charset=utf-8",
  "feed.xml": "application/atom+xml; charset=utf-8",
  "openapi.json": "application/json; charset=utf-8",
};

const SYNC_FILES = new Set([
  ...PUBLIC_FILES,
  "pro-standards.json",
  "pro-digests.json",
  ...Object.keys(ROOT_ARTIFACT_CONTENT_TYPES),
]);

const PRO_ROUTES = {
  "/api/pro/standards.json": "pro-standards.json",
  "/api/pro/digests.json": "pro-digests.json",
};

const API_V1_PRO_ROUTES = {
  "/api/v1/pro/standards": "pro-standards.json",
  "/api/v1/pro/digests": "pro-digests.json",
};

const THUMB_RE = /^\/thumb\/([A-Za-z0-9_-]{11})\.jpg$/;
const FONT_RE = /^\/fonts\/s\/(notoserifsc|inter|newsreader|ibmplexmono)\/v[0-9]+\/[A-Za-z0-9._-]+\.woff2$/;
const DEADLINE_RE = /截止\s*(\d{4}-\d{2}-\d{2})/;
const MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
const SESSION_COOKIE = "radar_pro_session";
const PRO_UPGRADE_URL = "https://robotics.elizen.me/?subscribe=1";

const DATA_CACHE_CONTROL = "public, max-age=120, s-maxage=1800, stale-while-revalidate=3600";
const API_V1_CACHE_CONTROL = "public, max-age=60, s-maxage=300, stale-while-revalidate=600";
const HTML_CACHE_CONTROL = "public, max-age=30, s-maxage=1800, stale-while-revalidate=3600";
const THUMB_CACHE_CONTROL = "public, max-age=2592000, immutable";
const FONT_CACHE_CONTROL = "public, max-age=31536000, immutable";

const STRIPE_TOLERANCE_SECONDS = 300;
const PRO_LICENSE_DAYS = 366;
const CLAIM_TTL_SECONDS = 86400;
const ORDER_INTENT_TTL_SECONDS = 604800;
const WEBHOOK_DONE_TTL_SECONDS = 90 * 86400;

const COMMON_SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
};

const BILLING_TIERS = [
  {
    id: "free",
    name: "全站免费开放",
    price_cny: 0,
    price_usd: 0,
    billing_period: "forever",
    price_label: "¥0 / 永久",
    price_usd_label: "$0",
    seats: 1,
    features: [
      "五大赛道实时动态、每小时入库简报、我的盯防与 .ics 日历提醒",
      "行业判断四条主线、全球与中国主机厂出货及投融资台账（支持导出）",
      "政策与标准全库免费开放（完整起草单位、历次进度节点、50 子门类与合规自检）",
      "最新一期周报、免费专题全文与公开数据接口（llms.txt / RSS / REST API）",
    ],
  },
  {
    id: "pro_annual",
    name: "深度研报个人订阅",
    price_cny: 299,
    price_usd: 45,
    billing_period: "year",
    price_label: "¥299 / 年",
    price_usd_label: "$45 / yr",
    seats: 1,
    features: [
      "解锁全部深度研报专栏全文（月度深度复盘、实战手册与往期周报归档）",
      "研报配套对比数据表与重点调研结论完整阅读",
      "个人订阅码（rbt_live_*）支持跨设备激活（1 席位）",
      "说明：除深度研报专栏归档外，全站动态、台账与标准全库均免费开放",
    ],
  },
  {
    id: "team_enterprise",
    name: "机构研报与团队版",
    price_cny: 2999,
    price_usd: 429,
    billing_period: "year",
    price_label: "¥2,999 / 年",
    price_usd_label: "$429 / yr",
    seats: 10,
    features: [
      "含深度研报专栏全部正文与历史归档阅读权限（10 席位共享）",
      "本地 MCP 工具与 /api/v1/pro/digests 接口直连授权",
      "支持重点赛道资料核对、企业对公转账与增值税发票开具",
    ],
  },
];

const DEFAULT_MORPHOLOGY_LABELS = {
  biped_humanoid: "双足通用人形整机",
  wheeled_dual_arm: "轮式升降双臂 / 异构肢体",
  dexterous_hand: "灵巧手与专用末端执行器",
  industrial_mobile: "工业移动操作与重载装备",
  service_interactive: "家庭 / 文旅 / 商业交互机器人",
};

const DEFAULT_MARKET_LABELS = {
  cn: "中国大陆准入（国标 / 行标 / 强标）",
  eu: "欧盟出海（EU AI Act / ISO / 机械法规）",
  global: "北美与国际通用（ISO / IEEE / NIST）",
};

const DEFAULT_SUBSYSTEM_LABELS = {
  safety_electrical: "物理熔断、电气与机械安全",
  battery_power: "高倍率动力电芯与运输合规",
  model_ota: "端侧模型、世界模型与算法迭代审计",
  data_training: "训练场构建与多模态数据采集",
  actuators_connectors: "关节模组、腱绳传动与盲插连接器",
};

const FALLBACK_COMPLIANCE_RULES = [
  {
    rule_id: "CN-F-ELEC-01",
    title: "整机物理急停回路与电气安全强制要求",
    severity: "mandatory",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
    markets: ["cn"],
    subsystems: ["safety_electrical"],
    pillar_code: "F",
    action: "建立独立于软件策略层的硬件安全扭矩关断（STO）与物理熔断机制，完成绝缘耐压、漏电流与过温保护型式试验准备。",
    standard_refs: ["《人形机器人 电气安全要求》（强制性国标立项）", "工信部联科〔2026〕285号（FA/FB）"],
    matched_standards: [],
  },
  {
    rule_id: "CN-B-MODEL-02",
    title: "具身智能分级评估与高频算法迭代审计",
    severity: "high",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
    markets: ["cn"],
    subsystems: ["model_ota"],
    pillar_code: "B",
    action: "对照智能化分级指标建立模型版本签名、端侧控制周期 P99 响应监控及 OTA 灰度回滚审计日志。",
    standard_refs: ["GB/Z 312-2026", "工信部联科〔2026〕285号（BC/BD/FD）"],
    matched_standards: [],
  },
  {
    rule_id: "CN-C-BATT-03",
    title: "高倍率动力电池组热失控防护与运输测试",
    severity: "mandatory",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"],
    markets: ["cn", "eu", "global"],
    subsystems: ["battery_power"],
    pillar_code: "C",
    action: "核验脉冲放电温升曲线、BMS 过流切断阈值，并取得 UN 38.3 航空与陆路运输鉴定报告。",
    standard_refs: ["UN 38.3", "GB 38031 / 机器人用锂离子电池安全规范", "工信部联科〔2026〕285号（CH）"],
    matched_standards: [],
  },
  {
    rule_id: "CN-B-DATA-04",
    title: "训练场构建与真机多模态数据采集合规",
    severity: "recommended",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand"],
    markets: ["cn"],
    subsystems: ["data_training"],
    pillar_code: "B",
    action: "对齐多模态关节力矩、触觉与视频同步时间戳元数据格式，排查采集现场人脸与环境敏感信息脱敏流程。",
    standard_refs: ["SJ/T 12353-2026", "2026-0576T-SJ《人形机器人数据采集技术要求》"],
    matched_standards: [],
  },
  {
    rule_id: "CN-C-CONN-05",
    title: "关节执行器与仿生机器人连接器接口规范",
    severity: "recommended",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand"],
    markets: ["cn", "global"],
    subsystems: ["actuators_connectors"],
    pillar_code: "C",
    action: "核对高动态弯折线束寿命、连接器插拔耐久与异构肢体机械电气接口互换性指标。",
    standard_refs: ["《仿生机器人用连接器》第1–5部分", "工信部联科〔2026〕285号（CB/CE/CF）"],
    matched_standards: [],
  },
  {
    rule_id: "EU-F-MACH-06",
    title: "欧盟机械法规高风险安全评估与 AI 法案合规",
    severity: "mandatory",
    morphologies: ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"],
    markets: ["eu", "global"],
    subsystems: ["safety_electrical", "model_ota"],
    pillar_code: "F",
    action: "完成人机协作接触力与功率限值验证、技术文档留存及 EU AI Act 风险管理体系备案。",
    standard_refs: ["ISO 10218-1/-2:2025", "ISO/TS 15066", "Regulation (EU) 2023/1230 & EU AI Act"],
    matched_standards: [],
  },
];

function randomHex(byteLength = 16) {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function sha256Hex(input) {
  const data = typeof input === "string" ? new TextEncoder().encode(input) : input;
  const buf = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hmacSignHex(secret, message) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function timingSafeStrEqual(a, b) {
  if (!a || !b) return false;
  const enc = new TextEncoder();
  const [ha, hb] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(a)),
    crypto.subtle.digest("SHA-256", enc.encode(b)),
  ]);
  if (typeof crypto.subtle.timingSafeEqual === "function") {
    return crypto.subtle.timingSafeEqual(ha, hb);
  }
  const ua = new Uint8Array(ha);
  const ub = new Uint8Array(hb);
  if (ua.byteLength !== ub.byteLength) return false;
  let diff = 0;
  for (let i = 0; i < ua.byteLength; i += 1) {
    diff |= ua[i] ^ ub[i];
  }
  return diff === 0;
}

async function verifyAdminBearer(authHeader, expectedSecret) {
  if (!authHeader || !expectedSecret || !authHeader.startsWith("Bearer ")) return false;
  return timingSafeStrEqual(authHeader.slice(7).trim(), expectedSecret);
}

function getSessionSigningSecret(env) {
  return String(
    env.INGEST_TOKEN ||
    env.SESSION_SECRET ||
    env.STRIPE_WEBHOOK_SECRET ||
    env.LEMONSQUEEZY_WEBHOOK_SECRET ||
    ""
  );
}

async function buildProSessionCookie(keyHash, secret, maxAgeSec = 30 * 86400) {
  const expSec = Math.floor(Date.now() / 1000) + maxAgeSec;
  const sig = await hmacSignHex(secret, `${keyHash}.${expSec}`);
  return `${SESSION_COOKIE}=${keyHash}.${expSec}.${sig}; Path=/; Max-Age=${maxAgeSec}; HttpOnly; Secure; SameSite=Lax`;
}

function parseCookies(cookieHeader) {
  const out = {};
  if (!cookieHeader) return out;
  for (const part of cookieHeader.split(";")) {
    const idx = part.indexOf("=");
    if (idx <= 0) continue;
    const k = part.slice(0, idx).trim();
    const v = part.slice(idx + 1).trim();
    if (k) out[k] = v;
  }
  return out;
}

function jsonResponse(payload, status = 200, extraHeaders = {}, method = "GET") {
  const body = method === "HEAD" ? null : JSON.stringify(payload);
  return new Response(body, {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...COMMON_SECURITY_HEADERS,
      ...extraHeaders,
    },
  });
}

function publicApiJsonResponse(request, payload, status = 200, extraHeaders = {}) {
  return jsonResponse(
    payload,
    status,
    {
      "Cache-Control": status === 200 ? API_V1_CACHE_CONTROL : "no-store",
      "Access-Control-Allow-Origin": "*",
      ...extraHeaders,
    },
    request.method
  );
}

function notFoundResponse() {
  return new Response(
    '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>',
    {
      status: 404,
      headers: {
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "no-store",
        ...COMMON_SECURITY_HEADERS,
      },
    }
  );
}

function etagMatches(ifNoneMatch, currentEtag) {
  if (!ifNoneMatch || !currentEtag) return false;
  const norm = (s) => s.trim().replace(/^W\//, "");
  const target = norm(currentEtag);
  return ifNoneMatch.split(",").some((part) => part.trim() === "*" || norm(part) === target);
}

function scheduleBackground(ctx, promise) {
  const safe = Promise.resolve(promise).catch(() => {});
  if (ctx && typeof ctx.waitUntil === "function") {
    ctx.waitUntil(safe);
  }
  return safe;
}

async function kvGetJson(env, key, cacheTtl = 60) {
  if (!env || !env.RADAR_KV) return null;
  try {
    const opts = cacheTtl > 0 ? { type: "text", cacheTtl } : { type: "text" };
    const text = await env.RADAR_KV.get(key, opts);
    if (!text) return null;
    if (typeof text === "object") return text;
    return JSON.parse(text);
  } catch {
    return null;
  }
}

async function readSnapshotJson(env, url, filename, cacheTtl = 60) {
  const fromKv = await kvGetJson(env, filename, cacheTtl);
  if (fromKv && typeof fromKv === "object") return fromKv;
  if (url && PUBLIC_FILES.has(filename)) {
    try {
      const resp = await fetch(new Request(`${url.origin}/data/${filename}`, { method: "GET" }));
      if (resp && resp.ok) {
        const parsed = await resp.json();
        if (parsed && typeof parsed === "object") return parsed;
      }
    } catch {
      // fall through
    }
  }
  return null;
}

async function lookupActiveProKey(env, keyHash) {
  if (!keyHash || !/^[0-9a-f]{64}$/.test(keyHash)) return null;
  const raw = await kvGetJson(env, `pro_key:${keyHash}`, 0);
  if (!raw || raw.active !== true) return null;
  if (raw.expires_at) {
    const expMs = Date.parse(raw.expires_at);
    if (!Number.isNaN(expMs) && Date.now() > expMs) return null;
  }
  return raw;
}

async function authenticateProRequest(request, env) {
  const auth = request.headers.get("Authorization") || "";
  if (auth.startsWith("Bearer ")) {
    const provided = auth.slice(7).trim();
    if (provided) {
      const hash = await sha256Hex(provided);
      const record = await lookupActiveProKey(env, hash);
      if (record) return { hash, record, via: "bearer" };
    }
  }

  const secret = getSessionSigningSecret(env);
  if (!secret) return null;

  const cookies = parseCookies(request.headers.get("Cookie") || "");
  const token = cookies[SESSION_COOKIE] || "";
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  const [keyHash, expSecStr, providedSig] = parts;
  const expSec = Number(expSecStr);
  if (!Number.isFinite(expSec) || Date.now() / 1000 > expSec) return null;

  const expectedSig = await hmacSignHex(secret, `${keyHash}.${expSecStr}`);
  const sigOk = await timingSafeStrEqual(providedSig, expectedSig);
  if (!sigOk) return null;

  const record = await lookupActiveProKey(env, keyHash);
  if (!record) return null;
  return { hash: keyHash, record, via: "cookie" };
}

function validateSyncPayload(filename, bytes) {
  let idx = 0;
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    idx = 3;
  }
  while (idx < bytes.length && bytes[idx] <= 32) idx += 1;
  if (idx >= bytes.length) {
    return "Payload must not be empty";
  }
  if (filename.endsWith(".json")) {
    if (bytes[idx] !== 0x7b) return "Payload must be a JSON object";
    return null;
  }
  if (filename.endsWith(".xml")) {
    if (bytes[idx] !== 0x3c) return "Payload must be valid XML";
    return null;
  }
  if (filename.endsWith(".txt")) {
    for (let i = idx; i < bytes.length; i += 1) {
      if (bytes[i] === 0x00) return "Payload must be UTF-8 plain text";
    }
    return null;
  }
  return "Unsupported payload format";
}

function escHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const SSR_TRACKS = [
  { id: "all", label: "全部动态" },
  { id: "committee", label: "标委会" },
  { id: "standard", label: "标准追踪" },
  { id: "policy", label: "政策法规" },
  { id: "industry", label: "产业与资本" },
  { id: "tech", label: "前沿技术" },
];

const SSR_TRACK_SHORT = {
  committee: "标委会",
  standard: "标准",
  policy: "政策",
  industry: "产业",
  tech: "前沿",
};

const SSR_FLASH_RE = /早报|Daily|快讯|短讯|速递/i;

function ssrFormatDate(raw) {
  if (!raw) return "";
  const s = String(raw).trim();
  const iso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso && !s.includes("T")) {
    return `${iso[1]}-${iso[2].padStart(2, "0")}-${iso[3].padStart(2, "0")}`;
  }
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${cst.getUTCFullYear()}-${pad(cst.getUTCMonth() + 1)}-${pad(cst.getUTCDate())}`;
}

function ssrTagRow(tracks, extraLabel) {
  const seen = new Set();
  const chips = [];
  for (const t of tracks || []) {
    if (SSR_TRACK_SHORT[t] && !seen.has(t)) {
      seen.add(t);
      chips.push(`<span class="tag-chip">${escHtml(SSR_TRACK_SHORT[t])}</span>`);
    }
  }
  if (extraLabel) chips.push(`<span class="tag-chip">${escHtml(extraLabel)}</span>`);
  return `<div class="tag-row">${chips.join("")}</div>`;
}

function ssrFormatTimeHm(raw) {
  if (!raw) return "";
  const s = String(raw).trim();
  const hmMatch = s.match(/T(\d{2}:\d{2})/);
  if (hmMatch && (s.endsWith("+08:00") || s.endsWith("+0800"))) {
    return hmMatch[1];
  }
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return hmMatch ? hmMatch[1] : "";
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(cst.getUTCHours())}:${pad(cst.getUTCMinutes())}`;
}

function renderSsrHourlyPulse(boot) {
  const hp = boot?.hourly_pulse;
  if (!hp || typeof hp !== "object") return "";
  const syncHm = ssrFormatTimeHm(hp.synced_at || boot.generated_at || "");
  const syncLabel = `每小时自动更新${syncHm ? ` · 最近同步 ${syncHm}` : ""}`;

  const w24 = hp.window_24h && typeof hp.window_24h === "object" ? hp.window_24h : {};
  const w7 = hp.window_7d && typeof hp.window_7d === "object" ? hp.window_7d : {};
  const use24 = Number(w24.new_count || 0) > 0;
  const activeWin = use24 ? w24 : w7;
  const byTab = activeWin.by_tab && typeof activeWin.by_tab === "object" ? activeWin.by_tab : {};
  const windowPrefix = use24 ? "24h" : "7d";

  const summaryText = String(
    w24.headline_summary ||
      (use24
        ? `最近 24 小时新收录 ${Number(w24.new_count || 0)} 条动态。`
        : `最近 7 天收录 ${Number(w7.new_count || 0)} 条动态，持续跟踪 ${Number(hp.healthy_sources || hp.total_sources || 0)} 个公开信源。`)
  );

  const tabBuckets = [
    { label: "AI 与技术", count: Number(byTab.agi_tech || 0), view: "framework" },
    { label: "出货与融资", count: Number(byTab.market || 0), view: "market" },
    { label: "政策与标准", count: Number(byTab.policy_standard || 0), view: "standards" },
    { label: "访谈视频", count: Number(byTab.video || 0), view: "videos" },
  ];
  const pillsHtml = tabBuckets
    .map(
      (b) =>
        `<button type="button" class="hp-tab-pill" data-ssr-view="${escHtml(b.view)}"><span class="hp-pill-label">${escHtml(b.label)}</span><span class="hp-pill-count">${escHtml(windowPrefix)} +${escHtml(b.count)}</span></button>`
    )
    .join("");

  return `<section class="hourly-pulse"><div class="hp-head"><div class="hp-status"><span class="hp-dot"></span><span class="hp-sync-time">${escHtml(syncLabel)}</span></div><div class="hp-actions"><button type="button" class="text-btn hp-copy-btn" data-ssr-copy-brief="1">复制今日简报</button></div></div><p class="hp-summary">${escHtml(summaryText)}</p><div class="hp-pills">${pillsHtml}</div></section>`;
}

function renderSsrHome(boot) {
  if (!boot || !Array.isArray(boot.items)) return "";
  const items = boot.items
    .filter((it) => it && typeof it === "object" && it.media_type !== "video")
    .map((it) => {
      const tracks = Array.isArray(it.tracks) && it.tracks.length
        ? it.tracks.filter((t) => Boolean(SSR_TRACK_SHORT[t])).slice(0, 3)
        : (SSR_TRACK_SHORT[it.track] ? [it.track] : ["standard"]);
      return {
        ...it,
        id: String(it.id || it.project_key || it.url || it.title || ""),
        title: String(it.title || "").trim(),
        summary: String(it.summary || "").trim(),
        tracks,
        effective_date: ssrFormatDate(it.published_at || it.first_seen || ""),
      };
    })
    .sort((a, b) => (b.effective_date || "").localeCompare(a.effective_date || ""));

  const coreDocs = items.filter((it) => it.relevance === "core");
  const bc = boot.counts || null;
  const tabBtns = SSR_TRACKS.map((t) => {
    const cnt = bc
      ? (t.id === "all" ? (bc.core_docs ?? coreDocs.length) : (bc.core_tracks?.[t.id] ?? 0))
      : (t.id === "all" ? coreDocs.length : coreDocs.filter((x) => x.tracks.includes(t.id)).length);
    return `<button type="button" class="track-tab${t.id === "all" ? " is-active" : ""}" data-ssr-track="${escHtml(t.id)}">${escHtml(t.label)}<span>${escHtml(cnt)}</span></button>`;
  }).join("");

  const flashFallbacks = items
    .filter((it) => SSR_FLASH_RE.test(`${it.source_name || ""} ${it.title || ""}`) && it.track !== "standard" && it.track !== "policy")
    .slice(0, 5);
  const hasRealWire = Array.isArray(boot.wire) && boot.wire.length > 0;
  const wireCards = (hasRealWire ? boot.wire : flashFallbacks).slice(0, 8);
  const flashIds = hasRealWire ? new Set() : new Set(flashFallbacks.map((x) => x.id));
  const shownRows = coreDocs.filter((it) => !flashIds.has(it.id)).slice(0, 16);

  const fp = boot.frontpage && typeof boot.frontpage === "object" ? boot.frontpage : null;
  const edNotes = (fp && fp.editor_notes && typeof fp.editor_notes === "object") ? fp.editor_notes : {};
  const pulseBarHtml = renderSsrHourlyPulse(boot);

  let topHtml = "";
  if (fp && (fp.cover || fp.featured_video || (Array.isArray(fp.deadlines) && fp.deadlines.length))) {
    let coverHtml = "";
    if (fp.cover) {
      const c = fp.cover;
      const metaBits = [
        c.free_full ? "免费全文" : "深度研报订阅",
        c.reading_time_min ? `约 ${c.reading_time_min} 分钟阅读` : "",
        c.date_range || "",
      ].filter(Boolean).join(" · ");
      const anchorsHtml = Array.isArray(c.anchors) && c.anchors.length
        ? `<div class="fp-anchors">${c.anchors.map((a) => `<span class="fp-anchor-chip">${escHtml(a)}</span>`).join("")}</div>`
        : "";
      const deckHtml = c.deck ? `<p class="fp-deck">${escHtml(c.deck)}</p>` : "";
      coverHtml = `<article class="fp-cover"><div class="fp-kicker-row"><span class="fp-kicker">${escHtml(c.kicker || "深度专题")}</span><span class="fp-kicker-meta">${escHtml(metaBits)}</span></div><h1 class="fp-title" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">${escHtml(c.headline || "")}</h1>${deckHtml}${anchorsHtml}<div class="fp-actions"><button type="button" class="fp-cta-primary" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">阅读封面专题全文 →</button><button type="button" class="text-btn" data-ssr-view="framework">行业判断 →</button><button type="button" class="text-btn is-muted" data-ssr-view="market">出货与融资 →</button></div></article>`;
    } else {
      coverHtml = `<article class="fp-cover"><div class="hero-eyebrow">EMBODIED AI &amp; ROBOTICS · 公开动态与标准全库免费</div><h1 class="fp-title">具身智能与机器人动态</h1><p class="fp-deck">持续追踪大模型进展、工程量产指标、主机厂实际出货与投融资、国家及行业标准。</p></article>`;
    }

    let dlHtml = "";
    if (Array.isArray(fp.deadlines) && fp.deadlines.length) {
      const dlRows = fp.deadlines.slice(0, 3).map((d) => {
        const sub = [d.code, d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ""].filter(Boolean).join(" · ");
        return `<button type="button" class="fp-dl-row" data-ssr-deadline-id="${escHtml(d.id || "")}" data-ssr-deadline-url="${escHtml(d.url || "")}"><span class="fp-dl-days${Number(d.days_left) <= 10 ? " is-urgent" : ""}">剩 ${escHtml(d.days_left ?? 0)} 天</span><div class="fp-dl-body"><div class="fp-dl-title">${escHtml(d.title || "")}</div><div class="fp-dl-meta">${escHtml(sub)}</div></div></button>`;
      }).join("");
      dlHtml = `<div class="fp-deadlines"><div class="fp-aside-head"><span class="fp-aside-title">正在公示 · 截止倒计时</span><button type="button" class="text-btn is-muted" data-ssr-view="standards">政策与标准 →</button></div>${dlRows}</div>`;
    }

    let vidHtml = "";
    if (fp.featured_video && fp.featured_video.video_id) {
      const fv = fp.featured_video;
      const vid = String(fv.video_id);
      const takeaway = fv.takeaway || fv.summary || "";
      const takeHtml = takeaway ? `<p class="fp-video-takeaway">${escHtml(takeaway)}</p>` : "";
      vidHtml = `<article class="fp-video" data-ssr-featured-video="${escHtml(vid)}"><div class="fp-video-thumb"><img src="/thumb/${escHtml(vid)}.jpg?q=max" alt="${escHtml(fv.title || "")}" decoding="async" /><div class="vf-play-veil"><div class="fp-play-btn"><span class="vg-mini-tri"></span></div><span class="vf-corner-tag">${escHtml(`${fv.status || "精选访谈"} · ${fv.org || ""}`)}</span></div></div><div class="fp-video-title">${escHtml(fv.title || "")}</div>${takeHtml}</article>`;
    }

    let lensesHtml = "";
    if (Array.isArray(fp.pillars) && fp.pillars.length) {
      const lensCards = fp.pillars.slice(0, 4).map((p, idx) => {
        const code = p.code || String(p.order || (idx + 1)).padStart(2, "0");
        const formula = p.support_formula || p.kicker || "";
        const name = p.name || p.title || "";
        const essence = p.essence || p.essence_rule || p.desc || "";
        const rawMetric = String(p.headline_metric || p.metric || "查看详情").trim();
        const metricTxt = rawMetric.endsWith("→") ? rawMetric : `${rawMetric} →`;
        const targetView = p.target_view || "framework";
        const targetSub = p.target_sub || "matrix";
        return `<button type="button" class="fp-lens-card" data-ssr-view="${escHtml(targetView)}" data-ssr-sub="${escHtml(targetSub)}"><div class="fp-lens-top"><span class="fp-lens-code">${escHtml(code)}</span><span class="fp-lens-formula">${escHtml(formula)}</span></div><div class="fp-lens-name">${escHtml(name)}</div><p class="fp-lens-essence">${escHtml(essence)}</p><span class="fp-lens-metric">${escHtml(metricTxt)}</span></button>`;
      }).join("");
      lensesHtml = `<section class="fp-lenses">${lensCards}</section>`;
    }

    let dossiersHtml = "";
    if (Array.isArray(fp.dossiers) && fp.dossiers.length) {
      const cards = fp.dossiers.slice(0, 3).map((card) => {
        let attr;
        if (card.kind === "framework") {
          attr = `data-ssr-view="framework" data-ssr-sub="${escHtml(card.target_tab || "matrix")}"`;
        } else if (card.kind === "market") {
          attr = `data-ssr-view="market" data-ssr-sub="${escHtml(card.target_tab || "shipments")}"`;
        } else if (card.kind === "view") {
          attr = `data-ssr-view="${escHtml(card.target_view || "framework")}" data-ssr-sub="${escHtml(card.target_tab || "")}"`;
        } else if (card.kind === "standards") {
          attr = `data-ssr-std-sub="${escHtml(card.target_tab || "policy-lens")}"`;
        } else {
          attr = `data-ssr-report-tab="${escHtml(card.target_tab || "weekly")}" data-ssr-report-key="${escHtml(card.key || "")}"`;
        }
        const desc = card.desc ? `<p class="fp-d-desc">${escHtml(card.desc)}</p>` : "";
        return `<button type="button" class="fp-dossier-card" ${attr}><div class="fp-d-kicker">${escHtml(card.kicker || "专题入口")}</div><div class="fp-d-title">${escHtml(card.title || "")}</div>${desc}<span class="fp-d-arrow">进入查看 →</span></button>`;
      }).join("");
      dossiersHtml = `<section class="fp-dossiers">${cards}</section>`;
    }

    topHtml = `${pulseBarHtml}<section class="frontpage-grid">${coverHtml}<aside class="fp-aside">${dlHtml}${vidHtml}</aside></section>${lensesHtml}${dossiersHtml}<div class="stream-head"><h2 class="stream-title">实时动态流</h2><span class="stream-sub">公开信息持续收录 · 点击标签交叉筛选</span></div>`;
  } else {
    topHtml = `${pulseBarHtml}<section class="hero"><div class="hero-eyebrow">EMBODIED AI &amp; ROBOTICS · 公开动态与标准全库免费</div><h1 class="hero-h1">具身智能与机器人动态</h1><p class="hero-lead">持续追踪标委会、国家与行业标准、部委政策、头部主机厂出货融资与前沿技术研究。全站动态、台账与标准库均免费开放；深度研报专栏向订阅用户开放。</p></section>`;
  }

  const rowsHtml = shownRows.map((it) => {
    const isUrg = it.status === "拟立项" || it.status === "正在审批";
    const codeHtml = (it.std_code || it.plan_code)
      ? `<span class="row-code">${escHtml(it.std_code || it.plan_code)}</span>`
      : "";
    const noteTxt = edNotes[it.project_key] || edNotes[it.id] || "";
    const subHtml = noteTxt
      ? `<div class="row-ed-note">${escHtml(noteTxt)}</div>`
      : (it.summary ? `<div class="row-sub">${escHtml(it.summary)}</div>` : "");
    const statusHtml = it.status
      ? `<span class="row-end-status${isUrg ? " is-urgent" : ""}">${escHtml(it.status)}</span>`
      : "";
    const orgTxt = escHtml(it.org || it.source_name || "");
    const extraTag = it.media_type === "wechat" || String(it.url || "").includes("mp.weixin.qq.com") ? "公众号" : null;
    return `<div class="clean-row" data-ssr-item-id="${escHtml(it.id)}"><span class="row-date">${escHtml(it.effective_date || "—")}</span><div><div class="row-title">${codeHtml}${escHtml(it.title)}</div>${subHtml}${ssrTagRow(it.tracks, extraTag)}</div><div class="row-end">${statusHtml}${orgTxt}</div></div>`;
  }).join("");

  const totalHint = Number(bc?.core_docs ?? coreDocs.length);
  const moreHtml = totalHint > shownRows.length
    ? `<button type="button" class="text-btn is-muted" data-ssr-more="1">载入全部动态（共 ${escHtml(totalHint)} 条）</button>`
    : "";

  let railHtml = "";
  if (wireCards.length > 0) {
    const cardsHtml = wireCards.map((w, idx) => {
      const authorName = String(w.author_name || w.source_name || w.org || "速递");
      const initials = /^[\u4e00-\u9fff]/.test(authorName)
        ? authorName.slice(0, 1)
        : authorName.slice(0, 2).toUpperCase();
      const handleHtml = w.author_handle ? `<span class="wire-handle">${escHtml(w.author_handle)}</span>` : "";
      const timeTxt = ssrFormatDate(w.published_at || w.effective_date || "").slice(5);
      return `<div class="wire-item" data-ssr-wire-idx="${idx}"><div class="wire-head"><div class="wire-author-wrap"><span class="wire-avatar">${escHtml(initials)}</span><span class="wire-name">${escHtml(authorName)}</span>${handleHtml}</div><span class="wire-time">${escHtml(timeTxt)}</span></div><p class="wire-text">${escHtml(w.text || w.title || "")}</p>${ssrTagRow(w.tracks || [w.track || "industry"], null)}</div>`;
    }).join("");
    railHtml = `<aside class="dual-rail"><div><div class="rail-block-head"><span class="rail-block-title">${hasRealWire ? "一手快讯 · X / 微博" : "高频速递"}</span><span class="rail-block-sub">${hasRealWire ? "业内大脑实时发声" : "不冲刷左侧主线"}</span></div>${cardsHtml}</div></aside>`;
  }

  return `${topHtml}<div class="track-strip"><div class="track-tabs">${tabBtns}</div><div class="feed-controls"><input type="search" class="inline-search" placeholder="筛选当前列表…" /><div class="rel-toggle"><button type="button" class="rel-opt is-active" data-ssr-rel="core">核心</button><button type="button" class="rel-opt" data-ssr-rel="all">全部</button></div></div></div><div class="dual-grid${wireCards.length === 0 ? " is-single" : ""}"><section class="dual-main"><div class="clean-list" id="home-feed-list">${rowsHtml}</div><div class="load-more-wrap" id="home-more-wrap">${moreHtml}</div></section>${railHtml}</div>`;
}

async function handleRootHtml(request, env, ctx, url) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return fetch(request);
  }
  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}/`, { method: "GET" });

  const cached = await cache.match(cacheKey);
  if (cached) {
    const hitHeaders = new Headers(cached.headers);
    hitHeaders.set("X-Radar-Cache", "HIT");
    return new Response(request.method === "HEAD" ? null : cached.body, {
      status: cached.status,
      headers: hitHeaders,
    });
  }

  // Parallel origin HTML + edge KV bootstrap read
  const [originResp, bootText] = await Promise.all([
    fetch(new Request(`${url.origin}/index.html`, { method: "GET" }), {
      cf: { cacheTtl: 120, cacheEverything: true },
    }).catch(() => fetch(request)),
    env.RADAR_KV.get("bootstrap.json", { type: "text", cacheTtl: 120 }).catch(() => null),
  ]);

  if (!originResp || !originResp.ok) {
    return originResp || fetch(request);
  }

  let html = await originResp.text();
  const headers = new Headers(originResp.headers);
  headers.delete("Content-Length");
  headers.delete("Content-Encoding");
  headers.delete("ETag");
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("Cache-Control", HTML_CACHE_CONTROL);
  headers.set("X-Radar-Cache", "MISS");
  Object.entries(COMMON_SECURITY_HEADERS).forEach(([k, v]) => headers.set(k, v));

  // Extract hashed modulepreload link + inline homepage core font preloads for HTTP/2 103 Early Hints
  const jsMatch = html.match(/src="(\.\/assets\/app\.js\?v=[0-9a-f]+)"/);
  if (jsMatch) {
    const absJs = jsMatch[1].slice(1); // /assets/app.js?v=...
    headers.append("Link", `<${absJs}>; rel=modulepreload; as=script`);
  }
  headers.append("Link", "</assets/fonts/inter-latin-var.woff2>; rel=preload; as=font; type=font/woff2; crossorigin");
  headers.append("Link", "</assets/fonts/noto-serif-sc-ui.woff2>; rel=preload; as=font; type=font/woff2; crossorigin");

  let ssrRendered = false;
  if (bootText && bootText.startsWith("{")) {
    try {
      const bootObj = JSON.parse(bootText);
      const ssrHtml = renderSsrHome(bootObj);
      if (ssrHtml) {
        const mainRe = /<main\s+class="container page-canvas"\s+id="page-canvas">\s*<div class="loading-state">[\s\S]*?<\/div>\s*<\/main>/;
        if (mainRe.test(html)) {
          html = html.replace(mainRe, `<main class="container page-canvas" id="page-canvas" data-ssr="1">${ssrHtml}</main>`);
          ssrRendered = true;
        }
      }
    } catch {
      ssrRendered = false;
    }
    const safeJson = bootText.replace(/<\//g, "<\\/");
    const injectTag = `<script id="__RADAR_BOOT__" type="application/json">${safeJson}</script>\n</body>`;
    if (html.includes("</body>")) {
      html = html.replace("</body>", injectTag);
      headers.set("X-Radar-Boot", "injected");
    }
  } else {
    headers.set("X-Radar-Boot", "none");
  }
  headers.set("X-Radar-SSR", ssrRendered ? "rendered" : "none");

  const response = new Response(html, { status: 200, headers });
  scheduleBackground(ctx, cache.put(cacheKey, response.clone()));
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : response;
}

async function handleRootArtifact(request, env, ctx, url, filename) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return jsonResponse(
      { error: "Method not allowed" },
      405,
      { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" }
    );
  }

  const contentType = ROOT_ARTIFACT_CONTENT_TYPES[filename];
  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}/${filename}`, { method: "GET" });
  const ifNoneMatch = request.headers.get("If-None-Match") || "";

  const cached = await cache.match(cacheKey);
  if (cached) {
    const cEtag = cached.headers.get("ETag") || "";
    if (etagMatches(ifNoneMatch, cEtag)) {
      return new Response(null, {
        status: 304,
        headers: {
          ETag: cEtag,
          "Cache-Control": DATA_CACHE_CONTROL,
          "X-Radar-Cache": "HIT",
          "Access-Control-Allow-Origin": "*",
          ...COMMON_SECURITY_HEADERS,
        },
      });
    }
    const hitHeaders = new Headers(cached.headers);
    hitHeaders.set("Content-Type", contentType);
    hitHeaders.set("X-Radar-Cache", "HIT");
    hitHeaders.set("Access-Control-Allow-Origin", "*");
    return new Response(request.method === "HEAD" ? null : cached.body, {
      status: cached.status,
      headers: hitHeaders,
    });
  }

  const { value, metadata } = await env.RADAR_KV.getWithMetadata(filename, {
    type: "arrayBuffer",
    cacheTtl: 120,
  });
  if (value !== null) {
    const updatedAt = metadata && typeof metadata.updatedAt === "string" ? metadata.updatedAt : "";
    const digestTag = updatedAt || (await sha256Hex(value)).slice(0, 16);
    const etag = `"kv-${filename}-${digestTag}"`;
    if (etagMatches(ifNoneMatch, etag)) {
      return new Response(null, {
        status: 304,
        headers: {
          ETag: etag,
          "Cache-Control": DATA_CACHE_CONTROL,
          "X-Radar-Cache": "MISS",
          "Access-Control-Allow-Origin": "*",
          ...COMMON_SECURITY_HEADERS,
        },
      });
    }
    const headers = {
      "Content-Type": contentType,
      "Cache-Control": DATA_CACHE_CONTROL,
      "X-Radar-Data-Source": "cloudflare-kv",
      "X-Radar-Cache": "MISS",
      "Access-Control-Allow-Origin": "*",
      ETag: etag,
      ...COMMON_SECURITY_HEADERS,
    };
    if (updatedAt) headers["X-Radar-Updated-At"] = updatedAt;
    const resp = new Response(value, { status: 200, headers });
    scheduleBackground(ctx, cache.put(cacheKey, resp.clone()));
    return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
  }

  const originResp = await fetch(new Request(`${url.origin}/${filename}`, { method: "GET" }));
  const originEtag = originResp.headers.get("ETag") || "";
  if (originResp.ok && originEtag && etagMatches(ifNoneMatch, originEtag)) {
    return new Response(null, {
      status: 304,
      headers: {
        ETag: originEtag,
        "Cache-Control": "public, max-age=60, s-maxage=120",
        "X-Radar-Data-Source": "pages-fallback",
        "Access-Control-Allow-Origin": "*",
        ...COMMON_SECURITY_HEADERS,
      },
    });
  }
  const fallbackHeaders = new Headers(originResp.headers);
  if (originResp.ok) {
    fallbackHeaders.set("Content-Type", contentType);
  }
  fallbackHeaders.set("X-Radar-Data-Source", "pages-fallback");
  fallbackHeaders.set("Cache-Control", "public, max-age=60, s-maxage=120");
  fallbackHeaders.set("Access-Control-Allow-Origin", "*");
  Object.entries(COMMON_SECURITY_HEADERS).forEach(([k, v]) => fallbackHeaders.set(k, v));
  return new Response(request.method === "HEAD" ? null : originResp.body, {
    status: originResp.status,
    headers: fallbackHeaders,
  });
}

async function handleThumbProxy(request, ctx, url, vid) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Method Not Allowed", { status: 405 });
  }
  const wantMax = url.searchParams.get("q") === "max";
  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}/thumb/${vid}.jpg${wantMax ? "?q=max" : ""}`, { method: "GET" });

  const cached = await cache.match(cacheKey);
  if (cached) {
    const hitHeaders = new Headers(cached.headers);
    hitHeaders.set("X-Radar-Cache", "HIT");
    return new Response(request.method === "HEAD" ? null : cached.body, {
      status: cached.status,
      headers: hitHeaders,
    });
  }

  const candidates = wantMax
    ? [`https://i.ytimg.com/vi/${vid}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`]
    : [`https://i.ytimg.com/vi/${vid}/mqdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`];

  let upstream = null;
  for (const target of candidates) {
    try {
      const r = await fetch(target, {
        headers: { "User-Agent": "Mozilla/5.0" },
        cf: { cacheTtl: 2592000, cacheEverything: true },
      });
      if (r.ok && r.status === 200) {
        upstream = r;
        break;
      }
    } catch {
      // try fallback
    }
  }
  if (!upstream) {
    return new Response("Thumbnail unavailable", {
      status: 404,
      headers: { "Cache-Control": "public, max-age=300", ...COMMON_SECURITY_HEADERS },
    });
  }

  const bodyBuf = await upstream.arrayBuffer();
  const headers = {
    "Content-Type": upstream.headers.get("Content-Type") || "image/jpeg",
    "Cache-Control": THUMB_CACHE_CONTROL,
    "X-Radar-Cache": "MISS",
    "Access-Control-Allow-Origin": "*",
    ...COMMON_SECURITY_HEADERS,
  };
  const resp = new Response(bodyBuf, { status: 200, headers });
  scheduleBackground(ctx, cache.put(cacheKey, resp.clone()));
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
}

async function handleFontProxy(request, ctx, url, pathname) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Method Not Allowed", { status: 405 });
  }
  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}${pathname}`, { method: "GET" });

  const cached = await cache.match(cacheKey);
  if (cached) {
    const hitHeaders = new Headers(cached.headers);
    hitHeaders.set("X-Radar-Cache", "HIT");
    return new Response(request.method === "HEAD" ? null : cached.body, {
      status: cached.status,
      headers: hitHeaders,
    });
  }

  const upstreamUrl = `https://fonts.gstatic.com${pathname.slice("/fonts".length)}`;
  let upstream = null;
  try {
    const r = await fetch(upstreamUrl, {
      headers: { "User-Agent": "Mozilla/5.0" },
      cf: { cacheTtl: 31536000, cacheEverything: true },
    });
    if (r.ok && r.status === 200) upstream = r;
  } catch {
    upstream = null;
  }
  if (!upstream) {
    return new Response("Font unavailable", {
      status: 404,
      headers: { "Cache-Control": "public, max-age=300", ...COMMON_SECURITY_HEADERS },
    });
  }

  const bodyBuf = await upstream.arrayBuffer();
  const headers = {
    "Content-Type": "font/woff2",
    "Cache-Control": FONT_CACHE_CONTROL,
    "X-Radar-Cache": "MISS",
    "Access-Control-Allow-Origin": "*",
    ...COMMON_SECURITY_HEADERS,
  };
  const resp = new Response(bodyBuf, { status: 200, headers });
  scheduleBackground(ctx, cache.put(cacheKey, resp.clone()));
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
}

function extractDeadlinesFromSnapshots(boot, radar) {
  const refIso = String(radar?.generated_at || boot?.generated_at || new Date().toISOString());
  const refDateStr = /^\d{4}-\d{2}-\d{2}/.test(refIso)
    ? refIso.slice(0, 10)
    : new Date().toISOString().slice(0, 10);
  const refMs = Date.parse(`${refDateStr}T00:00:00+08:00`);

  const byKey = new Map();
  const addEntry = (raw, allowExpiredPrecomputed = false) => {
    if (!raw || typeof raw !== "object") return;
    const deadlineStr = String(raw.deadline || "").trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(deadlineStr)) return;
    let daysLeft;
    if (typeof raw.days_left === "number" && Number.isFinite(raw.days_left)) {
      daysLeft = Math.round(raw.days_left);
    } else {
      const dlMs = Date.parse(`${deadlineStr}T00:00:00+08:00`);
      if (Number.isNaN(dlMs) || Number.isNaN(refMs)) return;
      daysLeft = Math.round((dlMs - refMs) / 86400000);
    }
    if (daysLeft < 0 && !allowExpiredPrecomputed) return;
    const key = String(raw.id || raw.code || raw.title || deadlineStr);
    if (!key || byKey.has(key)) return;
    byKey.set(key, {
      id: String(raw.id || ""),
      title: String(raw.title || ""),
      code: String(raw.code || raw.plan_code || raw.std_code || raw.level || "标准"),
      status: String(raw.status || ""),
      org: String(raw.org || ""),
      deadline: deadlineStr,
      days_left: Math.max(0, daysLeft),
      drafting_orgs_count: Number(
        raw.drafting_orgs_count ?? (Array.isArray(raw.drafting_orgs) ? raw.drafting_orgs.length : 0)
      ),
      url: String(raw.url || ""),
    });
  };

  if (Array.isArray(radar?.deadlines)) {
    radar.deadlines.forEach((d) => addEntry(d, true));
  }
  if (Array.isArray(radar?.standards_summary?.sample_deadlines)) {
    radar.standards_summary.sample_deadlines.forEach((d) => addEntry(d, true));
  }
  if (Array.isArray(boot?.frontpage?.deadlines)) {
    boot.frontpage.deadlines.forEach((d) => addEntry(d, true));
  }
  if (Array.isArray(radar?.items)) {
    for (const it of radar.items) {
      if (!it || typeof it !== "object" || it.track !== "standard") continue;
      const m = String(it.summary || "").match(DEADLINE_RE);
      const dl = String(it.deadline || (m ? m[1] : "")).trim();
      if (!dl) continue;
      addEntry({
        id: it.id || it.project_key || "",
        title: it.title || "",
        code: it.plan_code || it.std_code || it.level || "标准",
        status: it.status || "",
        org: it.org || "",
        deadline: dl,
        drafting_orgs_count: it.drafting_orgs_count ?? (Array.isArray(it.drafting_orgs) ? it.drafting_orgs.length : 0),
        url: it.url || "",
      });
    }
  }

  return [...byKey.values()].sort(
    (a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline)
  );
}

function buildLookupMap(arr, fallbackObj) {
  const out = { ...fallbackObj };
  if (Array.isArray(arr)) {
    for (const item of arr) {
      if (item && typeof item === "object" && item.id && item.label) {
        out[String(item.id)] = String(item.label);
      }
    }
  }
  return out;
}

function evaluateComplianceProfile(taxonomyDoc, url) {
  const profiles = taxonomyDoc?.compliance_profiles && typeof taxonomyDoc.compliance_profiles === "object"
    ? taxonomyDoc.compliance_profiles
    : {};
  const morphologyMap = buildLookupMap(profiles.morphologies, DEFAULT_MORPHOLOGY_LABELS);
  const marketMap = buildLookupMap(profiles.markets, DEFAULT_MARKET_LABELS);
  const subsystemMap = buildLookupMap(profiles.subsystems, DEFAULT_SUBSYSTEM_LABELS);

  let morphology = (url.searchParams.get("morphology") || "biped_humanoid").trim() || "biped_humanoid";
  if (morphology !== "all" && morphology !== "*" && !morphologyMap[morphology]) {
    morphology = "biped_humanoid";
  }
  let market = (url.searchParams.get("market") || "cn").trim().toLowerCase() || "cn";
  if (market !== "all" && market !== "*" && !marketMap[market]) {
    market = "cn";
  }
  const rawSubsystems = (url.searchParams.get("subsystems") || "").trim();
  const subsystems = [];
  if (rawSubsystems && rawSubsystems !== "all" && rawSubsystems !== "*") {
    for (const part of rawSubsystems.split(",")) {
      const clean = part.trim();
      if (clean && subsystemMap[clean] && !subsystems.includes(clean)) {
        subsystems.push(clean);
      }
    }
  }

  const rulesSource = Array.isArray(profiles.rules) && profiles.rules.length > 0
    ? profiles.rules
    : FALLBACK_COMPLIANCE_RULES;

  const listMatches = (ruleValues, target) => {
    if (!Array.isArray(ruleValues) || ruleValues.length === 0) return true;
    if (target === "all" || target === "*") return true;
    return ruleValues.includes("*") || ruleValues.includes("all") || ruleValues.includes(target);
  };

  const subsystemMatches = (ruleSubsystems) => {
    if (subsystems.length === 0) return true;
    if (!Array.isArray(ruleSubsystems) || ruleSubsystems.length === 0) return true;
    if (ruleSubsystems.includes("*") || ruleSubsystems.includes("all")) return true;
    return ruleSubsystems.some((s) => subsystems.includes(s));
  };

  const sevRank = { mandatory: 0, high: 1, recommended: 2 };
  const matchedRules = rulesSource
    .filter((r) => r && typeof r === "object")
    .filter((r) => listMatches(r.morphologies, morphology) && listMatches(r.markets, market) && subsystemMatches(r.subsystems))
    .slice()
    .sort((a, b) => {
      const ra = sevRank[a.severity] ?? 9;
      const rb = sevRank[b.severity] ?? 9;
      if (ra !== rb) return ra - rb;
      return String(a.rule_id || a.pillar_code || "").localeCompare(String(b.rule_id || b.pillar_code || ""));
    });

  const mandatoryCount = matchedRules.filter((r) => r.severity === "mandatory").length;

  const seenDeadlines = new Set();
  const urgentDeadlines = [];
  for (const rule of matchedRules) {
    const stds = Array.isArray(rule.matched_standards) ? rule.matched_standards : [];
    for (const std of stds) {
      if (!std || !std.deadline) continue;
      if (typeof std.days_left === "number" && std.days_left < 0) continue;
      const dKey = String(std.id || std.code || std.title || std.deadline);
      if (seenDeadlines.has(dKey)) continue;
      seenDeadlines.add(dKey);
      urgentDeadlines.push({
        id: String(std.id || ""),
        code: String(std.code || "标准"),
        title: String(std.title || ""),
        status: String(std.status || ""),
        deadline: String(std.deadline),
        days_left: typeof std.days_left === "number" ? std.days_left : 0,
        url: String(std.url || ""),
        rule_id: String(rule.rule_id || ""),
      });
    }
  }
  urgentDeadlines.sort((a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline));

  const morphLabel = morphologyMap[morphology] || morphology;
  const marketLabel = marketMap[market] || market;
  const subsystemLabels = subsystems.length > 0
    ? subsystems.map((s) => subsystemMap[s] || s).join(" / ")
    : "全部核心子系统（默认全检）";
  const guidelineRef = String(
    taxonomyDoc?.guideline_ref || "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》"
  );
  const genDate = String(taxonomyDoc?.generated_at || new Date().toISOString()).slice(0, 10);

  const sevLabelMap = {
    mandatory: "**强制红线**",
    high: "高优准入",
    recommended: "推荐对标",
  };
  const escMdCell = (v) => String(v ?? "").replace(/\|/g, "｜").replace(/\r?\n/g, " ").trim();

  const mdLines = [
    "# 具身智能产品合规与标准对标底稿",
    "",
    `- **基准依据**：${guidelineRef}`,
    `- **生成日期**：${genDate}`,
    `- **本体构型**：${morphLabel}（\`${morphology}\`）`,
    `- **目标市场**：${marketLabel}（\`${market}\`）`,
    `- **核查子系统**：${subsystemLabels}`,
    `- **核查结论**：命中 **${matchedRules.length}** 项合规条款（其中强制红线 **${mandatoryCount}** 项，近期公示窗口 **${urgentDeadlines.length}** 项）`,
    "",
  ];

  if (urgentDeadlines.length > 0) {
    mdLines.push(
      "## 一、近期标准公示与报批窗口（需优先跟进）",
      "",
      "| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 |",
      "| :--- | :---: | :--- | :--- | :--- |"
    );
    for (const d of urgentDeadlines) {
      const titleCell = d.url ? `[${escMdCell(d.title)}](${d.url})` : escMdCell(d.title);
      mdLines.push(
        `| **${escMdCell(d.deadline)}** | 剩 ${d.days_left} 天 | \`${escMdCell(d.code || "标准")}\` | ${escMdCell(d.status || "公示中")} | ${titleCell} |`
      );
    }
    mdLines.push("");
  }

  const secTitle = urgentDeadlines.length > 0
    ? "## 二、分项合规动作与标准对标清单"
    : "## 一、分项合规动作与标准对标清单";
  mdLines.push(
    secTitle,
    "",
    "| 规则编号 | 等级 | 体系板块 | 合规控制点 | 工程落地动作与依据标准 |",
    "| :--- | :--- | :---: | :--- | :--- |"
  );

  if (matchedRules.length === 0) {
    mdLines.push("| — | — | — | 当前筛选条件下暂无特定规则 | 建议放宽子系统筛选核查全量基线要求 |");
  } else {
    for (const r of matchedRules) {
      const refs = Array.isArray(r.standard_refs) && r.standard_refs.length
        ? r.standard_refs.slice(0, 3).join("；")
        : (Array.isArray(r.matched_standards) ? r.matched_standards.map((s) => s.code || s.title).filter(Boolean).join("；") : "—");
      const actionCell = `${r.action || ""}${refs ? `（依据：${refs}）` : ""}`;
      mdLines.push(
        `| \`${escMdCell(r.rule_id || "—")}\` | ${sevLabelMap[r.severity] || escMdCell(r.severity)} | \`${escMdCell(r.pillar_code || "—")}\` | **${escMdCell(r.title)}** | ${escMdCell(actionCell)} |`
      );
    }
  }
  mdLines.push("");

  const query = {
    morphology,
    morphology_label: morphLabel,
    market,
    market_label: marketLabel,
    subsystems,
  };

  return {
    ok: true,
    query,
    matched_rules: matchedRules,
    mandatory_count: mandatoryCount,
    urgent_deadlines: urgentDeadlines,
    markdown: mdLines.join("\n"),
  };
}

async function handleApiV1(request, env, url, pathname) {
  if (API_V1_PRO_ROUTES[pathname]) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return jsonResponse(
        { ok: false, error: "Method not allowed" },
        405,
        { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" }
      );
    }
    const auth = await authenticateProRequest(request, env);
    if (!auth) {
      return jsonResponse(
        {
          ok: false,
          error: "Pro authentication required",
          upgrade_url: PRO_UPGRADE_URL,
        },
        401,
        { "Access-Control-Allow-Origin": "*" },
        request.method
      );
    }
    const kvKey = API_V1_PRO_ROUTES[pathname];
    const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "stream" });
    if (value === null) {
      return jsonResponse(
        { ok: false, error: "Pro snapshot not yet synced" },
        404,
        { "Access-Control-Allow-Origin": "*" },
        request.method
      );
    }
    const headers = {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "private, no-store",
      "X-Radar-Data-Source": "cloudflare-kv-pro",
      "Access-Control-Allow-Origin": "*",
      ...COMMON_SECURITY_HEADERS,
    };
    if (metadata?.updatedAt) headers["X-Radar-Updated-At"] = String(metadata.updatedAt);
    return new Response(request.method === "HEAD" ? null : value, { status: 200, headers });
  }

  if (request.method !== "GET" && request.method !== "HEAD") {
    return jsonResponse(
      { ok: false, error: "Method not allowed" },
      405,
      { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" }
    );
  }

  if (pathname === "/api/v1/pulse") {
    const [boot, meta] = await Promise.all([
      readSnapshotJson(env, url, "bootstrap.json", 60),
      readSnapshotJson(env, url, "meta.json", 60),
    ]);
    const generatedAt = String(boot?.generated_at || meta?.generated_at || "");
    const counts = {
      ...(boot?.counts || {}),
      ...(meta?.total_projects !== undefined ? { total_projects: meta.total_projects } : {}),
      ...(meta?.total_items !== undefined ? { total_items: meta.total_items } : {}),
      ...(meta?.tracks ? { tracks: meta.tracks } : {}),
      ...(meta?.digests_count ? { digests_count: meta.digests_count } : {}),
    };
    const standardsSummary = boot?.standards_summary || {
      total: 0,
      open_deadlines_count: 0,
      stage_counts: {},
    };
    const cover = boot?.frontpage?.cover || null;
    const openDeadlines = Array.isArray(boot?.frontpage?.deadlines) ? boot.frontpage.deadlines : [];
    const rawItems = Array.isArray(boot?.items) ? boot.items : [];
    const topSignals = rawItems
      .filter((it) => it && typeof it === "object" && it.media_type !== "video")
      .slice(0, 10)
      .map((it) => ({
        id: String(it.id || it.project_key || ""),
        title: String(it.title || ""),
        code: String(it.std_code || it.plan_code || ""),
        track: String(it.track || ""),
        tracks: Array.isArray(it.tracks) ? it.tracks : [],
        status: String(it.status || ""),
        org: String(it.org || it.source_name || ""),
        published_at: String(it.published_at || it.first_seen || ""),
        summary: String(it.summary || ""),
        url: String(it.url || ""),
      }));

    return publicApiJsonResponse(request, {
      ok: true,
      generated_at: generatedAt,
      hourly_pulse: boot?.hourly_pulse || meta?.hourly_pulse || null,
      tab_rollups: boot?.tab_rollups || null,
      counts,
      standards_summary: standardsSummary,
      cover,
      open_deadlines: openDeadlines,
      top_signals: topSignals,
    });
  }

  if (pathname === "/api/v1/standards") {
    let doc = await readSnapshotJson(env, url, "standards.json", 60);
    if (!doc) {
      const radar = await readSnapshotJson(env, url, "radar.json", 60);
      const fallbackItems = Array.isArray(radar?.items)
        ? radar.items.filter((it) => it && typeof it === "object" && it.track === "standard")
        : [];
      doc = {
        generated_at: String(radar?.generated_at || ""),
        total: fallbackItems.length,
        stage_counts: radar?.standards_summary?.stage_counts || {},
        level_breakdown: radar?.standards_summary?.level_breakdown || [],
        deadlines: radar?.standards_summary?.sample_deadlines || [],
        top_orgs: radar?.standards_summary?.top_orgs_preview || [],
        top_committees: radar?.standards_summary?.top_committees_preview || [],
        items: fallbackItems,
      };
    }

    const rawItems = Array.isArray(doc?.items)
      ? doc.items
      : (Array.isArray(doc?.standards) ? doc.standards : []);
    const rawStage = (url.searchParams.get("stage") || "").trim();
    const rawOrg = (url.searchParams.get("org") || "").trim();
    const rawQ = (url.searchParams.get("q") || "").trim();

    let items = rawItems;
    if (rawStage && rawStage.toLowerCase() !== "all" && rawStage !== "全部") {
      const stageLow = rawStage.toLowerCase();
      items = items.filter((it) => String(it?.status || "").trim().toLowerCase() === stageLow);
    }
    if (rawOrg && rawOrg.toLowerCase() !== "all" && rawOrg !== "全部") {
      const orgLow = rawOrg.toLowerCase();
      items = items.filter((it) => {
        if (String(it?.org || "").toLowerCase().includes(orgLow)) return true;
        const dOrgs = Array.isArray(it?.drafting_orgs) && it.drafting_orgs.length
          ? it.drafting_orgs
          : (Array.isArray(it?.drafting_orgs_preview) ? it.drafting_orgs_preview : []);
        return dOrgs.some((o) => String(o || "").toLowerCase().includes(orgLow));
      });
    }
    if (rawQ) {
      const tokens = rawQ.toLowerCase().split(/\s+/).filter(Boolean);
      items = items.filter((it) => {
        const dOrgs = Array.isArray(it?.drafting_orgs) ? it.drafting_orgs.join(" ") : "";
        const hay = [
          it?.title,
          it?.std_code,
          it?.plan_code,
          it?.status,
          it?.level,
          it?.org,
          it?.summary,
          dOrgs,
        ]
          .join(" ")
          .toLowerCase();
        return tokens.every((tok) => hay.includes(tok));
      });
    }

    return publicApiJsonResponse(request, {
      ok: true,
      generated_at: String(doc?.generated_at || ""),
      query: {
        stage: rawStage,
        org: rawOrg,
        q: rawQ,
      },
      total: Number(doc?.total ?? rawItems.length),
      count: items.length,
      stage_counts: doc?.stage_counts && typeof doc.stage_counts === "object" ? doc.stage_counts : {},
      level_breakdown: Array.isArray(doc?.level_breakdown) ? doc.level_breakdown : [],
      deadlines: Array.isArray(doc?.deadlines) ? doc.deadlines : [],
      top_orgs: Array.isArray(doc?.top_orgs) ? doc.top_orgs : [],
      top_committees: Array.isArray(doc?.top_committees) ? doc.top_committees : [],
      items,
    });
  }

  if (pathname === "/api/v1/deadlines") {
    const rawMax = url.searchParams.get("max_days");
    let maxDays = null;
    if (rawMax !== null && rawMax.trim() !== "") {
      maxDays = Number(rawMax);
      if (!Number.isFinite(maxDays) || maxDays < 0) {
        return publicApiJsonResponse(
          request,
          { ok: false, error: "max_days must be a non-negative number" },
          400
        );
      }
    }
    const [boot, radar] = await Promise.all([
      readSnapshotJson(env, url, "bootstrap.json", 60),
      readSnapshotJson(env, url, "radar.json", 60),
    ]);
    let deadlines = extractDeadlinesFromSnapshots(boot, radar);
    if (maxDays !== null) {
      deadlines = deadlines.filter((d) => d.days_left <= maxDays);
    }
    return publicApiJsonResponse(request, {
      ok: true,
      generated_at: String(radar?.generated_at || boot?.generated_at || ""),
      count: deadlines.length,
      deadlines,
    });
  }

  if (pathname === "/api/v1/theses") {
    let doc = await readSnapshotJson(env, url, "theses.json", 60);
    if (!doc) {
      doc = await readSnapshotJson(env, url, "digests.json", 60);
    }
    let theses = Array.isArray(doc?.theses) ? doc.theses : [];
    const lens = (url.searchParams.get("lens") || "").trim().toLowerCase();
    if (lens && lens !== "all" && lens !== "全部") {
      theses = theses.filter((t) => {
        const tl = String(t?.lens || "").trim().toLowerCase();
        const tc = String(t?.chain_id || "").trim().toLowerCase();
        const tlbl = String(t?.lens_label || "").trim().toLowerCase();
        return tl === lens || tc === lens || (tlbl && tlbl.includes(lens));
      });
    }
    const category = (url.searchParams.get("category") || "").trim();
    if (category && category !== "all" && category !== "全部") {
      const catLower = category.toLowerCase();
      theses = theses.filter((t) => String(t?.category || "").trim().toLowerCase() === catLower);
    }
    const q = (url.searchParams.get("q") || "").trim().toLowerCase();
    if (q) {
      theses = theses.filter((t) => {
        if (!t || typeof t !== "object") return false;
        const proText = Array.isArray(t.pro_evidence)
          ? t.pro_evidence.map((e) => `${e?.claim || ""} ${e?.source || ""}`).join(" ")
          : "";
        const counterText = Array.isArray(t.counter_evidence)
          ? t.counter_evidence.map((e) => `${e?.claim || ""} ${e?.source || ""}`).join(" ")
          : "";
        const hay = [
          t.id,
          t.slug,
          t.category,
          t.title,
          t.core_question,
          t.verdict,
          Array.isArray(t.related_standards) ? t.related_standards.join(" ") : "",
          Array.isArray(t.watch_metrics) ? t.watch_metrics.join(" ") : "",
          proText,
          counterText,
        ]
          .join(" ")
          .toLowerCase();
        return hay.includes(q);
      });
    }
    return publicApiJsonResponse(request, {
      ok: true,
      updated_at: String(doc?.updated_at || doc?.generated_at || ""),
      count: theses.length,
      theses,
    });
  }

  if (pathname === "/api/v1/taxonomy") {
    const pillarParam = (url.searchParams.get("pillar") || "").trim().toUpperCase();
    let wantedPillars = null;
    if (pillarParam && pillarParam !== "ALL") {
      if (!/^[A-F](?:,[A-F])*$/.test(pillarParam)) {
        return publicApiJsonResponse(
          request,
          { ok: false, error: "Invalid pillar parameter (expected A..F)" },
          400
        );
      }
      wantedPillars = new Set(pillarParam.split(","));
    }
    const tax = await readSnapshotJson(env, url, "taxonomy.json", 60);
    let pillars = Array.isArray(tax?.pillars) ? tax.pillars : [];
    if (wantedPillars) {
      pillars = pillars.filter((p) => wantedPillars.has(String(p?.code || "").toUpperCase()));
    }
    return publicApiJsonResponse(request, {
      ok: true,
      generated_at: String(tax?.generated_at || ""),
      guideline_ref: String(
        tax?.guideline_ref || "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》"
      ),
      summary: tax?.summary && typeof tax.summary === "object" ? tax.summary : {},
      pillars,
    });
  }

  if (pathname === "/api/v1/compliance") {
    const tax = await readSnapshotJson(env, url, "taxonomy.json", 60);
    const result = evaluateComplianceProfile(tax, url);
    return publicApiJsonResponse(request, result);
  }

  if (pathname === "/api/v1/framework") {
    const diagAliases = {
      inflection: "inflection",
      "开始落地": "inflection",
      "真商业拐点": "inflection",
      engineering_gap: "engineering_gap",
      "卡在工程关": "engineering_gap",
      stack_shift: "stack_shift",
      "路线在变": "stack_shift",
      "底座重构预警": "stack_shift",
      hype_risk: "hype_risk",
      "宣传过热": "hype_risk",
      "伪风口预警": "hype_risk",
    };
    const chainAliases = {
      agi_to_ceiling: "agi_to_ceiling",
      agi: "agi_to_ceiling",
      tech_to_industry: "tech_to_industry",
      tech: "tech_to_industry",
      market_to_reality: "market_to_reality",
      market: "market_to_reality",
      standard_to_policy: "standard_to_policy",
      standard: "standard_to_policy",
      policy: "standard_to_policy",
    };

    const rawDiagnosis = (url.searchParams.get("diagnosis") || "").trim();
    let wantedDiag = null;
    if (rawDiagnosis && rawDiagnosis.toLowerCase() !== "all" && rawDiagnosis !== "全部") {
      wantedDiag = diagAliases[rawDiagnosis] || diagAliases[rawDiagnosis.toLowerCase()] || null;
      if (!wantedDiag) {
        return publicApiJsonResponse(
          request,
          {
            ok: false,
            error: "Invalid diagnosis parameter (expected inflection, engineering_gap, stack_shift, or hype_risk)",
          },
          400
        );
      }
    }

    const rawChain = (url.searchParams.get("chain") || "").trim();
    let wantedChain = null;
    if (rawChain && rawChain.toLowerCase() !== "all" && rawChain !== "全部") {
      wantedChain = chainAliases[rawChain.toLowerCase()] || null;
      if (!wantedChain) {
        return publicApiJsonResponse(
          request,
          {
            ok: false,
            error: "Invalid chain parameter (expected agi_to_ceiling, tech_to_industry, market_to_reality, or standard_to_policy)",
          },
          400
        );
      }
    }

    const rawQ = (url.searchParams.get("q") || "").trim();
    const tokens = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : [];
    const matchesEntry = (obj) => {
      if (tokens.length === 0) return true;
      const hay = JSON.stringify(obj).toLowerCase();
      return tokens.every((tok) => hay.includes(tok));
    };

    const fw = await readSnapshotJson(env, url, "framework.json", 60);
    const allMatrix = Array.isArray(fw?.cross_matrix) ? fw.cross_matrix : [];
    const diagnosisBreakdown = {
      inflection: 0,
      engineering_gap: 0,
      stack_shift: 0,
      hype_risk: 0,
    };
    for (const row of allMatrix) {
      const code = diagAliases[row?.diagnosis_code] || diagAliases[row?.diagnosis];
      if (code && Object.prototype.hasOwnProperty.call(diagnosisBreakdown, code)) {
        diagnosisBreakdown[code] += 1;
      }
    }

    let chains = Array.isArray(fw?.chains) ? fw.chains : [];
    let crossMatrix = allMatrix;
    let caseDecodings = Array.isArray(fw?.case_decodings) ? fw.case_decodings : [];
    let policyViaStandards = Array.isArray(fw?.policy_via_standards) ? fw.policy_via_standards : [];

    if (wantedDiag) {
      crossMatrix = crossMatrix.filter((row) => {
        const code = diagAliases[row?.diagnosis_code] || diagAliases[row?.diagnosis] || "";
        return code === wantedDiag;
      });
    }
    if (wantedChain) {
      chains = chains.filter((c) => String(c?.id || "") === wantedChain);
      caseDecodings = caseDecodings.filter((c) => String(c?.primary_chain || "") === wantedChain);
      if (wantedChain !== "standard_to_policy") {
        policyViaStandards = [];
      }
    }
    if (tokens.length > 0) {
      crossMatrix = crossMatrix.filter(matchesEntry);
      caseDecodings = caseDecodings.filter(matchesEntry);
      policyViaStandards = policyViaStandards.filter(matchesEntry);
    }

    return publicApiJsonResponse(request, {
      ok: true,
      version: Number(fw?.version || 1),
      generated_at: String(fw?.generated_at || ""),
      updated_at: String(fw?.updated_at || fw?.generated_at || ""),
      thesis_statement: String(
        fw?.thesis_statement ||
          "不能只看单一标准或展厅演示，需要把 AI 大模型进展、工程量产指标、实际交付与融资流向、政策与标准规则放在一起交叉核对。"
      ),
      query: {
        diagnosis: wantedDiag || rawDiagnosis,
        chain: wantedChain || rawChain,
        q: rawQ,
      },
      summary: fw?.summary && typeof fw.summary === "object" ? fw.summary : {},
      count: crossMatrix.length,
      counts: {
        chains: chains.length,
        cross_matrix: crossMatrix.length,
        case_decodings: caseDecodings.length,
        policy_via_standards: policyViaStandards.length,
      },
      diagnosis_breakdown: diagnosisBreakdown,
      chains,
      cross_matrix: crossMatrix,
      case_decodings: caseDecodings,
      policy_via_standards: policyViaStandards,
    });
  }

  if (pathname === "/api/v1/market") {
    const sectionAliases = {
      "": "all",
      all: "all",
      shipments: "shipments",
      shipment: "shipments",
      funding: "funding",
      agi: "agi",
      agi_spillover: "agi",
    };
    const rawSection = (url.searchParams.get("section") || "").trim().toLowerCase();
    const normSection = Object.prototype.hasOwnProperty.call(sectionAliases, rawSection)
      ? sectionAliases[rawSection]
      : null;
    if (!normSection) {
      return publicApiJsonResponse(
        request,
        { ok: false, error: "Invalid section parameter (expected shipments, funding, agi, or all)" },
        400
      );
    }

    const rawQ = (url.searchParams.get("q") || "").trim();
    const tokens = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : [];
    const matchesEntry = (entry) => {
      if (!entry || typeof entry !== "object") return false;
      if (tokens.length === 0) return true;
      const hay = JSON.stringify(entry).toLowerCase();
      return tokens.every((tok) => hay.includes(tok));
    };

    const fw = await readSnapshotJson(env, url, "framework.json", 60);
    const ledgers = fw?.market_ledgers && typeof fw.market_ledgers === "object" ? fw.market_ledgers : {};
    const rawShipments = Array.isArray(ledgers.shipments) ? ledgers.shipments : [];
    const rawFunding = ledgers.funding && typeof ledgers.funding === "object" ? ledgers.funding : {};
    const rawRotation = Array.isArray(rawFunding.rotation_summary) ? rawFunding.rotation_summary : [];
    const rawDeals = Array.isArray(rawFunding.deals) ? rawFunding.deals : [];
    const rawLiveFunding = Array.isArray(rawFunding.live_funding_signals) ? rawFunding.live_funding_signals : [];
    const rawAgi = Array.isArray(ledgers.agi_spillover) ? ledgers.agi_spillover : [];
    const rawLiveTech = Array.isArray(ledgers.live_tech_signals) ? ledgers.live_tech_signals : [];

    const shipments = (normSection === "all" || normSection === "shipments")
      ? rawShipments.filter(matchesEntry)
      : [];
    const rotationSummary = (normSection === "all" || normSection === "funding")
      ? rawRotation.filter(matchesEntry)
      : [];
    const deals = (normSection === "all" || normSection === "funding")
      ? rawDeals.filter(matchesEntry)
      : [];
    const liveFundingSignals = (normSection === "all" || normSection === "funding")
      ? rawLiveFunding.filter(matchesEntry)
      : [];
    const agiSpillover = (normSection === "all" || normSection === "agi")
      ? rawAgi.filter(matchesEntry)
      : [];
    const liveTechSignals = (normSection === "all" || normSection === "agi")
      ? rawLiveTech.filter(matchesEntry)
      : [];

    return publicApiJsonResponse(request, {
      ok: true,
      generated_at: String(fw?.generated_at || ""),
      updated_at: String(fw?.updated_at || fw?.generated_at || ""),
      section: normSection,
      query: {
        section: normSection,
        q: rawQ,
      },
      counts: {
        shipments: shipments.length,
        funding_layers: rotationSummary.length,
        funding_deals: deals.length,
        agi_spillover: agiSpillover.length,
      },
      shipments,
      funding: {
        rotation_summary: rotationSummary,
        deals,
        live_funding_signals: liveFundingSignals,
      },
      agi_spillover: agiSpillover,
      live_tech_signals: liveTechSignals,
    });
  }

  if (pathname === "/api/v1/ledgers") {
    // Thin canonical alias backed strictly by single source of truth `framework.json`
    const aliasSectionMap = {
      "": "all",
      all: "all",
      pillars: "pillars",
      chains: "pillars",
      cross_verification: "cross_matrix",
      cross: "cross_matrix",
      cross_matrix: "cross_matrix",
      agi_spillover: "agi_spillover",
      agi: "agi_spillover",
      shipments_ledger: "shipments",
      shipments: "shipments",
      funding_ledger: "funding",
      funding: "funding",
      policy_signals: "policy_via_standards",
      policy: "policy_via_standards",
      policy_via_standards: "policy_via_standards",
    };
    const rawSection = (url.searchParams.get("section") || "").trim().toLowerCase();
    const normSection = Object.prototype.hasOwnProperty.call(aliasSectionMap, rawSection)
      ? aliasSectionMap[rawSection]
      : null;
    if (!normSection) {
      return publicApiJsonResponse(
        request,
        {
          ok: false,
          error: "Invalid section parameter (expected all, pillars, cross_matrix, agi_spillover, shipments, funding, or policy_via_standards)",
        },
        400
      );
    }

    const rawQ = (url.searchParams.get("q") || "").trim();
    const tokens = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : [];
    const matchesEntry = (entry) => {
      if (!entry || typeof entry !== "object") return false;
      if (tokens.length === 0) return true;
      const hay = JSON.stringify(entry).toLowerCase();
      return tokens.every((tok) => hay.includes(tok));
    };

    const fw = await readSnapshotJson(env, url, "framework.json", 60);
    const ledgers = fw?.market_ledgers && typeof fw.market_ledgers === "object" ? fw.market_ledgers : {};
    const rawFunding = ledgers.funding && typeof ledgers.funding === "object" ? ledgers.funding : {};
    const includeSec = (sec) => normSection === "all" || normSection === sec;

    const chains = includeSec("pillars") ? (Array.isArray(fw?.chains) ? fw.chains : []).filter(matchesEntry) : [];
    const crossMatrix = includeSec("cross_matrix") ? (Array.isArray(fw?.cross_matrix) ? fw.cross_matrix : []).filter(matchesEntry) : [];
    const shipments = includeSec("shipments") ? (Array.isArray(ledgers.shipments) ? ledgers.shipments : []).filter(matchesEntry) : [];
    const rotationSummary = includeSec("funding") ? (Array.isArray(rawFunding.rotation_summary) ? rawFunding.rotation_summary : []).filter(matchesEntry) : [];
    const deals = includeSec("funding") ? (Array.isArray(rawFunding.deals) ? rawFunding.deals : []).filter(matchesEntry) : [];
    const agiSpillover = includeSec("agi_spillover") ? (Array.isArray(ledgers.agi_spillover) ? ledgers.agi_spillover : []).filter(matchesEntry) : [];
    const policyViaStandards = includeSec("policy_via_standards")
      ? (Array.isArray(fw?.policy_via_standards) ? fw.policy_via_standards : []).filter(matchesEntry)
      : [];

    return publicApiJsonResponse(request, {
      ok: true,
      canonical_source: "framework.json",
      version: Number(fw?.version || 1),
      generated_at: String(fw?.generated_at || ""),
      updated_at: String(fw?.updated_at || fw?.generated_at || ""),
      thesis_statement: String(fw?.thesis_statement || ""),
      section: normSection,
      query: { section: normSection, q: rawQ },
      counts: {
        chains: chains.length,
        cross_matrix: crossMatrix.length,
        shipments: shipments.length,
        funding_deals: deals.length,
        agi_spillover: agiSpillover.length,
        policy_via_standards: policyViaStandards.length,
      },
      chains,
      cross_matrix: crossMatrix,
      shipments,
      funding: { rotation_summary: rotationSummary, deals },
      agi_spillover: agiSpillover,
      policy_via_standards: policyViaStandards,
    });
  }

  return publicApiJsonResponse(request, { ok: false, error: "Unknown API v1 endpoint" }, 404);
}

function parseStripeSignature(sigHeader) {
  if (!sigHeader) return null;
  let timestampRaw = "";
  const v1Sigs = [];
  for (const part of sigHeader.split(",")) {
    const eq = part.indexOf("=");
    if (eq <= 0) continue;
    const k = part.slice(0, eq).trim();
    const v = part.slice(eq + 1).trim();
    if (k === "t" && /^\d+$/.test(v)) {
      timestampRaw = v;
    } else if (k === "v1" && /^[0-9a-f]{64}$/i.test(v)) {
      v1Sigs.push(v.toLowerCase());
    }
  }
  if (!timestampRaw || v1Sigs.length === 0) return null;
  return { timestamp: Number(timestampRaw), timestampRaw, v1Sigs };
}

async function mintProSubscriptionKey(env, { plan, source, sessionId, claimId, doneKey, email = "", extraRecord = {} }) {
  const normalizedPlan = plan === "team_enterprise" ? "team_enterprise" : "pro_annual";
  const seats = normalizedPlan === "team_enterprise" ? 10 : 1;
  const rawKey = `rbt_live_${randomHex(16)}`;
  const keyHash = await sha256Hex(rawKey);
  const now = new Date();
  const createdAt = now.toISOString();
  const expiresAt = new Date(now.getTime() + PRO_LICENSE_DAYS * 86400 * 1000).toISOString();

  await env.RADAR_KV.put(
    `pro_key:${keyHash}`,
    JSON.stringify({
      active: true,
      plan: normalizedPlan,
      seats,
      created_at: createdAt,
      expires_at: expiresAt,
      source,
      session_id: sessionId,
      email: String(email || "").slice(0, 160),
      ...extraRecord,
    })
  );

  await env.RADAR_KV.put(
    `billing_claim:${claimId}`,
    JSON.stringify({
      raw_key: rawKey,
      key_hash: keyHash,
      plan: normalizedPlan,
      seats,
      expires_at: expiresAt,
      claimed: false,
      created_at: createdAt,
    }),
    { expirationTtl: CLAIM_TTL_SECONDS }
  );

  await env.RADAR_KV.put(
    doneKey,
    JSON.stringify({
      key_hash: keyHash,
      claim_id: claimId,
      plan: normalizedPlan,
      seats,
      expires_at: expiresAt,
      processed_at: createdAt,
    }),
    { expirationTtl: WEBHOOK_DONE_TTL_SECONDS }
  );

  console.log(
    JSON.stringify({
      event: "pro_key_minted",
      source,
      plan: normalizedPlan,
      seats,
      hashPrefix: keyHash.slice(0, 8),
      claim_id: claimId,
      expires_at: expiresAt,
    })
  );

  return { keyHash, plan: normalizedPlan, seats, expiresAt };
}

async function handleBilling(request, env, url, pathname) {
  if (pathname === "/api/billing/plans") {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
    }
    const checkoutMode = env.STRIPE_SECRET_KEY
      ? "stripe"
      : ((env.PAYMENT_LINK_PRO || env.PAYMENT_LINK_TEAM) ? "payment_link" : "concierge");
    return jsonResponse(
      {
        ok: true,
        checkout_mode: checkoutMode,
        capabilities: {
          stripe_checkout: Boolean(env.STRIPE_SECRET_KEY),
          payment_link_pro: Boolean(env.PAYMENT_LINK_PRO),
          payment_link_team: Boolean(env.PAYMENT_LINK_TEAM),
          stripe_webhook: Boolean(env.STRIPE_WEBHOOK_SECRET),
          lemonsqueezy_webhook: Boolean(env.LEMONSQUEEZY_WEBHOOK_SECRET),
          instant_key_activation: true,
        },
        tiers: BILLING_TIERS,
      },
      200,
      { "Access-Control-Allow-Origin": "*" },
      request.method
    );
  }

  if (pathname === "/api/billing/checkout") {
    if (request.method !== "POST") {
      return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    }
    const body = await request.json().catch(() => null);
    const plan = String(body?.plan || "").trim();
    if (plan !== "pro_annual" && plan !== "team_enterprise") {
      return jsonResponse(
        { ok: false, error: "Invalid plan (expected pro_annual or team_enterprise)" },
        400,
        { "Access-Control-Allow-Origin": "*" }
      );
    }
    const email = String(body?.email || "").trim().slice(0, 160);
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      return jsonResponse(
        { ok: false, error: "Invalid email format" },
        400,
        { "Access-Control-Allow-Origin": "*" }
      );
    }

    // 1. Direct Stripe Checkout Session creation
    if (env.STRIPE_SECRET_KEY) {
      const configuredPrice = plan === "team_enterprise" ? env.STRIPE_PRICE_TEAM : env.STRIPE_PRICE_PRO;
      const useUsd = String(body?.currency || "").trim().toLowerCase() === "usd";
      const form = new URLSearchParams();
      form.set("mode", env.STRIPE_CHECKOUT_MODE || "payment");
      form.set("success_url", `${url.origin}/?claim_session={CHECKOUT_SESSION_ID}`);
      form.set("cancel_url", `${url.origin}/?subscribe=1`);
      form.set("metadata[plan]", plan);
      form.set("metadata[seats]", plan === "team_enterprise" ? "10" : "1");
      form.set("client_reference_id", plan);
      if (email) form.set("customer_email", email);

      if (configuredPrice) {
        form.set("line_items[0][price]", String(configuredPrice));
        form.set("line_items[0][quantity]", "1");
      } else {
        const unitAmount = plan === "team_enterprise"
          ? (useUsd ? 42900 : 299900)
          : (useUsd ? 4500 : 29900);
        const productName = plan === "team_enterprise"
          ? "具身智能与机器人动态 · 机构研报与团队版（年付 10 席位）"
          : "具身智能与机器人动态 · 深度研报个人订阅（年付 1 席位）";
        form.set("line_items[0][price_data][currency]", useUsd ? "usd" : "cny");
        form.set("line_items[0][price_data][unit_amount]", String(unitAmount));
        form.set("line_items[0][price_data][product_data][name]", productName);
        form.set("line_items[0][quantity]", "1");
      }

      const stripeResp = await fetch("https://api.stripe.com/v1/checkout/sessions", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`,
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: form.toString(),
      });
      const stripeData = await stripeResp.json().catch(() => null);
      if (!stripeResp.ok || !stripeData?.url) {
        return jsonResponse(
          { ok: false, error: stripeData?.error?.message || "Stripe checkout session creation failed" },
          502,
          { "Access-Control-Allow-Origin": "*" }
        );
      }
      return jsonResponse(
        {
          ok: true,
          mode: "redirect",
          plan,
          session_id: String(stripeData.id || ""),
          checkout_url: String(stripeData.url),
        },
        200,
        { "Access-Control-Allow-Origin": "*" }
      );
    }

    // 2. Hosted Payment Link redirect
    const paymentLink = plan === "team_enterprise" ? env.PAYMENT_LINK_TEAM : env.PAYMENT_LINK_PRO;
    if (paymentLink) {
      let checkoutUrl = String(paymentLink).trim();
      if (email) {
        try {
          const linkUrl = new URL(checkoutUrl);
          if (!linkUrl.searchParams.has("prefilled_email")) {
            linkUrl.searchParams.set("prefilled_email", email);
          }
          checkoutUrl = linkUrl.toString();
        } catch {
          // preserve raw link if non-URL
        }
      }
      return jsonResponse(
        { ok: true, mode: "redirect", plan, checkout_url: checkoutUrl },
        200,
        { "Access-Control-Allow-Origin": "*" }
      );
    }

    // 3. Zero-crash concierge / bounded order intent mode
    const orderRef = `ord_${Date.now()}_${randomHex(4)}`;
    const seats = plan === "team_enterprise" ? 10 : 1;
    const amountCny = plan === "team_enterprise" ? 2999 : 299;
    const intentRecord = {
      order_ref: orderRef,
      plan,
      seats,
      amount_cny: amountCny,
      email,
      created_at: new Date().toISOString(),
      status: "pending_concierge",
    };
    await env.RADAR_KV.put(`order_intent:${orderRef}`, JSON.stringify(intentRecord), {
      expirationTtl: ORDER_INTENT_TTL_SECONDS,
    });
    return jsonResponse(
      {
        ok: true,
        mode: "concierge",
        order_ref: orderRef,
        plan,
        seats,
        amount_cny: amountCny,
        message: "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。",
      },
      200,
      { "Access-Control-Allow-Origin": "*" }
    );
  }

  if (pathname === "/api/billing/claim") {
    if (request.method !== "POST") {
      return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    }
    const body = await request.json().catch(() => null);
    const sessionId = String(body?.session_id || "").trim();
    if (!/^(?:cs|ls)_[A-Za-z0-9_-]{3,128}$/.test(sessionId)) {
      return jsonResponse({ ok: false, error: "订单凭证编号格式无效" }, 400);
    }

    const claimKey = `billing_claim:${sessionId}`;
    const claim = await kvGetJson(env, claimKey, 0);
    if (!claim) {
      return jsonResponse(
        { ok: false, error: "未找到待认领的订单凭证，若刚完成支付请稍候重试。" },
        404
      );
    }
    if (claim.claimed === true || !claim.raw_key) {
      return jsonResponse(
        { ok: false, error: "该订单订阅码已认领展示过一次，明文订阅码仅支持单次提取。" },
        409
      );
    }

    const rawKey = String(claim.raw_key);
    const keyHash = String(claim.key_hash || (await sha256Hex(rawKey)));
    const plan = String(claim.plan || "pro_annual");
    const seats = Number(claim.seats || (plan === "team_enterprise" ? 10 : 1));
    const expiresAt = String(claim.expires_at || "");

    // Delete plaintext raw_key immediately so it can NEVER be revealed a second time
    await env.RADAR_KV.put(
      claimKey,
      JSON.stringify({
        key_hash: keyHash,
        plan,
        seats,
        expires_at: expiresAt,
        claimed: true,
        claimed_at: new Date().toISOString(),
      }),
      { expirationTtl: CLAIM_TTL_SECONDS }
    );

    const extraHeaders = {};
    const signingSecret = getSessionSigningSecret(env);
    if (signingSecret && /^[0-9a-f]{64}$/.test(keyHash)) {
      extraHeaders["Set-Cookie"] = await buildProSessionCookie(keyHash, signingSecret);
    }

    return jsonResponse(
      {
        ok: true,
        pro: true,
        key: rawKey,
        plan,
        seats,
        expires_at: expiresAt,
      },
      200,
      extraHeaders
    );
  }

  return jsonResponse({ ok: false, error: "Unknown billing endpoint" }, 404);
}

async function handleWebhooks(request, env, pathname) {
  if (request.method !== "POST") {
    return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
  }

  if (pathname === "/api/webhooks/stripe") {
    const webhookSecret = env.STRIPE_WEBHOOK_SECRET || "";
    if (!webhookSecret) {
      return jsonResponse({ ok: false, error: "Stripe webhook secret not configured" }, 503);
    }
    const rawBody = await request.text();
    const parsedSig = parseStripeSignature(request.headers.get("Stripe-Signature") || "");
    if (!parsedSig) {
      return jsonResponse({ ok: false, error: "Malformed Stripe-Signature header" }, 401);
    }
    const nowSec = Math.floor(Date.now() / 1000);
    if (Math.abs(nowSec - parsedSig.timestamp) > STRIPE_TOLERANCE_SECONDS) {
      return jsonResponse({ ok: false, error: "Stripe signature timestamp out of tolerance" }, 401);
    }

    const expectedSig = await hmacSignHex(webhookSecret, `${parsedSig.timestampRaw}.${rawBody}`);
    let sigValid = false;
    for (const candidate of parsedSig.v1Sigs) {
      if (await timingSafeStrEqual(candidate, expectedSig)) {
        sigValid = true;
        break;
      }
    }
    if (!sigValid) {
      return jsonResponse({ ok: false, error: "Invalid Stripe signature" }, 401);
    }

    let event = null;
    try {
      event = JSON.parse(rawBody);
    } catch {
      return jsonResponse({ ok: false, error: "Invalid JSON payload" }, 400);
    }

    if (event?.type !== "checkout.session.completed") {
      return jsonResponse({ ok: true, ignored: true, type: String(event?.type || "") }, 200);
    }

    const session = event?.data?.object;
    const sessionId = String(session?.id || "").trim();
    if (!/^cs_[A-Za-z0-9_-]{3,128}$/.test(sessionId)) {
      return jsonResponse({ ok: false, error: "Invalid Stripe checkout session id" }, 400);
    }
    if (session?.payment_status === "unpaid") {
      return jsonResponse({ ok: true, pending_payment: true, session_id: sessionId }, 200);
    }

    const doneKey = `webhook_done:stripe:${sessionId}`;
    const existing = await kvGetJson(env, doneKey, 0);
    if (existing) {
      return jsonResponse(
        {
          ok: true,
          idempotent: true,
          session_id: sessionId,
          key_hash: existing.key_hash,
          plan: existing.plan,
          expires_at: existing.expires_at,
        },
        200
      );
    }

    const rawPlan = String(session?.metadata?.plan || session?.client_reference_id || "pro_annual").trim();
    const email = String(session?.customer_details?.email || session?.customer_email || "");
    const minted = await mintProSubscriptionKey(env, {
      plan: rawPlan,
      source: "stripe",
      sessionId,
      claimId: sessionId,
      doneKey,
      email,
    });

    return jsonResponse(
      {
        ok: true,
        minted: true,
        session_id: sessionId,
        key_hash: minted.keyHash,
        plan: minted.plan,
        seats: minted.seats,
        expires_at: minted.expiresAt,
      },
      200
    );
  }

  if (pathname === "/api/webhooks/lemonsqueezy") {
    const lsSecret = env.LEMONSQUEEZY_WEBHOOK_SECRET || "";
    if (!lsSecret) {
      return jsonResponse({ ok: false, error: "LemonSqueezy webhook secret not configured" }, 503);
    }
    const rawBody = await request.text();
    const providedSig = (request.headers.get("X-Signature") || "").trim().toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(providedSig)) {
      return jsonResponse({ ok: false, error: "Malformed X-Signature header" }, 401);
    }
    const expectedSig = await hmacSignHex(lsSecret, rawBody);
    if (!(await timingSafeStrEqual(providedSig, expectedSig))) {
      return jsonResponse({ ok: false, error: "Invalid LemonSqueezy signature" }, 401);
    }

    let payload = null;
    try {
      payload = JSON.parse(rawBody);
    } catch {
      return jsonResponse({ ok: false, error: "Invalid JSON payload" }, 400);
    }

    const eventName = String(payload?.meta?.event_name || request.headers.get("X-Event-Name") || "").trim();
    if (eventName !== "order_created") {
      return jsonResponse({ ok: true, ignored: true, event_name: eventName }, 200);
    }

    const rawOrderId = String(payload?.data?.id || "").trim();
    if (!/^[A-Za-z0-9_-]{1,120}$/.test(rawOrderId)) {
      return jsonResponse({ ok: false, error: "Invalid LemonSqueezy order id" }, 400);
    }
    const claimId = rawOrderId.startsWith("ls_") ? rawOrderId : `ls_${rawOrderId}`;
    const doneKey = `webhook_done:lemonsqueezy:${rawOrderId}`;
    const existing = await kvGetJson(env, doneKey, 0);
    if (existing) {
      return jsonResponse(
        {
          ok: true,
          idempotent: true,
          order_id: rawOrderId,
          claim_session_id: claimId,
          key_hash: existing.key_hash,
          plan: existing.plan,
          expires_at: existing.expires_at,
        },
        200
      );
    }

    const customPlan = String(payload?.meta?.custom_data?.plan || "").trim();
    const variantName = String(payload?.data?.attributes?.first_order_item?.variant_name || "").toLowerCase();
    const plan = customPlan === "team_enterprise" || /team|enterprise|机构/.test(variantName)
      ? "team_enterprise"
      : "pro_annual";
    const email = String(payload?.data?.attributes?.user_email || "");

    const minted = await mintProSubscriptionKey(env, {
      plan,
      source: "lemonsqueezy",
      sessionId: claimId,
      claimId,
      doneKey,
      email,
      extraRecord: { order_id: rawOrderId },
    });

    return jsonResponse(
      {
        ok: true,
        minted: true,
        order_id: rawOrderId,
        claim_session_id: claimId,
        key_hash: minted.keyHash,
        plan: minted.plan,
        seats: minted.seats,
        expires_at: minted.expiresAt,
      },
      200
    );
  }

  return jsonResponse({ ok: false, error: "Unknown webhook endpoint" }, 404);
}

export default {
  async scheduled(controller, env, ctx) {
    let dispatched = false;
    let dispatchStatus = 0;

    if (env.GH_DISPATCH_TOKEN) {
      try {
        const res = await fetch(
          "https://api.github.com/repos/elizen/embodied-standard-radar/actions/workflows/sync-data.yml/dispatches",
          {
            method: "POST",
            headers: {
              Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`,
              Accept: "application/vnd.github+json",
              "Content-Type": "application/json",
              "User-Agent": "robotics-radar-worker",
            },
            body: JSON.stringify({
              ref: "main",
              inputs: { enrich_details: "false" },
            }),
          }
        );
        dispatchStatus = res.status;
        dispatched = res.ok;
      } catch (err) {
        console.error(JSON.stringify({ event: "cron_dispatch_error", error: String(err) }));
      }
    }

    try {
      const warmUrl = new URL("https://robotics.elizen.me/");
      await handleRootHtml(new Request(warmUrl.toString(), { method: "GET" }), env, ctx, warmUrl);
    } catch (err) {
      console.error(JSON.stringify({ event: "cron_warm_error", error: String(err) }));
    }

    console.log(
      JSON.stringify({
        event: "cron_tick",
        cron: controller?.cron || "",
        dispatched,
        dispatch_status: dispatchStatus,
      })
    );
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const pathname = url.pathname;

    try {
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: {
            ...COMMON_SECURITY_HEADERS,
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Authorization, Content-Type, If-None-Match, Stripe-Signature, X-Signature",
            "Access-Control-Max-Age": "86400",
          },
        });
      }

      // 0a. Edge HTML shell with zero-RTT __RADAR_BOOT__ injection
      if (pathname === "/") {
        return handleRootHtml(request, env, ctx, url);
      }

      // 0b. AI-native & syndication root artifacts (/llms.txt, /llms-full.txt, /feed.xml, /openapi.json)
      const rootName = pathname.startsWith("/") ? pathname.slice(1) : "";
      if (Object.prototype.hasOwnProperty.call(ROOT_ARTIFACT_CONTENT_TYPES, rootName)) {
        return handleRootArtifact(request, env, ctx, url, rootName);
      }

      // 0c. China-accessible YouTube thumbnail proxy (strict 11-char ID whitelist, zero SSRF)
      const thumbMatch = pathname.match(THUMB_RE);
      if (thumbMatch) {
        return handleThumbProxy(request, ctx, url, thumbMatch[1]);
      }

      // 0d. China-accessible webfont slice proxy (strict family/version/filename whitelist, zero SSRF)
      if (pathname.startsWith("/fonts/")) {
        if (FONT_RE.test(pathname)) {
          return handleFontProxy(request, ctx, url, pathname);
        }
        return notFoundResponse();
      }

      // 1. Authenticated hourly data ingest: PUT /data/_sync/<file>
      if (pathname.startsWith("/data/_sync/")) {
        if (request.method !== "PUT") {
          return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "PUT, OPTIONS" });
        }
        if (!(await verifyAdminBearer(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) {
          return jsonResponse({ error: "Unauthorized" }, 401);
        }

        const filename = pathname.slice("/data/_sync/".length);
        if (!SYNC_FILES.has(filename)) {
          return jsonResponse({ error: "Unsupported snapshot file" }, 400);
        }

        const contentLenHeader = request.headers.get("Content-Length");
        if (contentLenHeader && Number(contentLenHeader) > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Payload too large" }, 413);
        }

        const buf = await request.arrayBuffer();
        if (buf.byteLength === 0 || buf.byteLength > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Invalid payload size" }, 400);
        }
        const payloadErr = validateSyncPayload(filename, new Uint8Array(buf));
        if (payloadErr) {
          return jsonResponse({ error: payloadErr }, 400);
        }

        const updatedAt = new Date().toISOString();
        await env.RADAR_KV.put(filename, buf, {
          metadata: { updatedAt, bytes: buf.byteLength },
        });

        // Best-effort purge of local PoP edge cache for instant freshness after sync
        const cache = caches.default;
        if (Object.prototype.hasOwnProperty.call(ROOT_ARTIFACT_CONTENT_TYPES, filename)) {
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/${filename}`, { method: "GET" })));
        }
        if (PUBLIC_FILES.has(filename)) {
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/data/${filename}`, { method: "GET" })));
        }
        if (filename === "bootstrap.json" || filename === "meta.json") {
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/`, { method: "GET" })));
        }

        console.log(JSON.stringify({ event: "sync_updated", file: filename, bytes: buf.byteLength, updatedAt }));
        return jsonResponse({ ok: true, file: filename, bytes: buf.byteLength, updated_at: updatedAt });
      }

      // 2. Admin Pro key management: PUT /api/_admin/keys | DELETE /api/_admin/keys/<hash>
      if (pathname === "/api/_admin/keys" || pathname.startsWith("/api/_admin/keys/")) {
        if (!(await verifyAdminBearer(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) {
          return jsonResponse({ error: "Unauthorized" }, 401);
        }
        if (request.method === "PUT" && pathname === "/api/_admin/keys") {
          const body = await request.json().catch(() => null);
          if (!body || !/^[0-9a-f]{64}$/.test(String(body.hash || ""))) {
            return jsonResponse({ error: "Invalid key hash" }, 400);
          }
          const rec = {
            active: body.active !== false,
            plan: String(body.plan || "pro_annual"),
            seats: Number(body.seats || 1),
            note: String(body.note || "").slice(0, 120),
            created_at: String(body.created_at || new Date().toISOString()),
            expires_at: String(body.expires_at || ""),
          };
          await env.RADAR_KV.put(`pro_key:${body.hash}`, JSON.stringify(rec));
          console.log(JSON.stringify({ event: "pro_key_registered", hashPrefix: body.hash.slice(0, 8), expires_at: rec.expires_at }));
          return jsonResponse({ ok: true, hash: body.hash, expires_at: rec.expires_at });
        }
        if (request.method === "DELETE" && pathname.startsWith("/api/_admin/keys/")) {
          const hash = pathname.slice("/api/_admin/keys/".length).trim();
          if (!/^[0-9a-f]{64}$/.test(hash)) return jsonResponse({ error: "Invalid hash" }, 400);
          await env.RADAR_KV.delete(`pro_key:${hash}`);
          return jsonResponse({ ok: true, revoked: hash });
        }
        return jsonResponse({ error: "Method not allowed" }, 405);
      }

      // 3. Subscriber Auth Endpoints (NEVER cached): /api/auth/{activate,session,logout}
      if (pathname === "/api/auth/activate") {
        if (request.method !== "POST") return jsonResponse({ error: "Method not allowed" }, 405);
        const body = await request.json().catch(() => null);
        const plainKey = String(body?.key || "").trim();
        if (!plainKey || plainKey.length < 12 || plainKey.length > 128) {
          return jsonResponse({ ok: false, error: "订阅码格式无效" }, 400);
        }
        const keyHash = await sha256Hex(plainKey);
        const record = await lookupActiveProKey(env, keyHash);
        if (!record) {
          return jsonResponse({ ok: false, error: "订阅码无效或已过期" }, 401);
        }
        const signingSecret = getSessionSigningSecret(env);
        const extraHeaders = signingSecret
          ? { "Set-Cookie": await buildProSessionCookie(keyHash, signingSecret) }
          : {};
        return jsonResponse(
          {
            ok: true,
            pro: true,
            plan: record.plan || "pro_annual",
            seats: record.seats || 1,
            expires_at: record.expires_at || "",
          },
          200,
          extraHeaders
        );
      }

      if (pathname === "/api/auth/session") {
        if (request.method !== "GET") return jsonResponse({ error: "Method not allowed" }, 405);
        const auth = await authenticateProRequest(request, env);
        if (!auth) return jsonResponse({ pro: false }, 200);
        return jsonResponse(
          {
            pro: true,
            plan: auth.record.plan || "pro_annual",
            seats: auth.record.seats || 1,
            expires_at: auth.record.expires_at || "",
          },
          200
        );
      }

      if (pathname === "/api/auth/logout") {
        if (request.method !== "POST") return jsonResponse({ error: "Method not allowed" }, 405);
        return jsonResponse(
          { ok: true, pro: false },
          200,
          { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` }
        );
      }

      // 4. Strictly Authenticated Legacy Pro Data Endpoints (NEVER cached): /api/pro/{standards,digests}.json
      if (PRO_ROUTES[pathname]) {
        if (request.method !== "GET" && request.method !== "HEAD") {
          return jsonResponse({ error: "Method not allowed" }, 405);
        }
        const auth = await authenticateProRequest(request, env);
        if (!auth) {
          return jsonResponse({ error: "Pro subscription required" }, 401);
        }
        const kvKey = PRO_ROUTES[pathname];
        const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "stream" });
        if (value === null) {
          return jsonResponse({ error: "Pro snapshot not yet synced" }, 404);
        }
        const headers = {
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": "private, no-store",
          "X-Radar-Data-Source": "cloudflare-kv-pro",
          ...COMMON_SECURITY_HEADERS,
        };
        if (metadata?.updatedAt) headers["X-Radar-Updated-At"] = String(metadata.updatedAt);
        return new Response(request.method === "HEAD" ? null : value, { status: 200, headers });
      }

      // 5. Free weekly summary email registration (/api/leads/subscribe)
      if (pathname === "/api/leads/subscribe") {
        if (request.method !== "POST") {
          return jsonResponse(
            { ok: false, error: "Method not allowed" },
            405,
            { Allow: "POST, OPTIONS", "Access-Control-Allow-Origin": "*" }
          );
        }
        const body = await request.json().catch(() => null);
        const email = String(body?.email || "").trim().toLowerCase();
        if (!email || email.length > 160 || !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(email)) {
          return jsonResponse(
            { ok: false, error: "请输入有效的邮箱地址" },
            400,
            { "Access-Control-Allow-Origin": "*" }
          );
        }
        const emailHash = await sha256Hex(email);
        const leadKey = `lead:${emailHash}`;
        const existing = await kvGetJson(env, leadKey, 0);
        const nowIso = new Date().toISOString();
        const leadRecord = {
          email,
          email_hash: emailHash,
          source: String(body?.source || "weekly_summary").trim().slice(0, 64),
          created_at: existing?.created_at || nowIso,
          updated_at: nowIso,
          active: true,
        };
        await env.RADAR_KV.put(leadKey, JSON.stringify(leadRecord));
        return jsonResponse(
          {
            ok: true,
            already_subscribed: Boolean(existing),
            message: "已登记邮箱，每周日免费发送一期重点汇总。",
          },
          200,
          { "Access-Control-Allow-Origin": "*" }
        );
      }

      // 6. REST API v1 (/api/v1/*)
      if (pathname.startsWith("/api/v1/")) {
        return handleApiV1(request, env, url, pathname);
      }

      // 6. Self-serve SaaS Billing (/api/billing/*)
      if (pathname.startsWith("/api/billing/")) {
        return handleBilling(request, env, url, pathname);
      }

      // 7. Cryptographic Payment Webhooks (/api/webhooks/*)
      if (pathname.startsWith("/api/webhooks/")) {
        return handleWebhooks(request, env, pathname);
      }

      // 8. Public free data reads with PoP Cache + ETag 304: GET/HEAD /data/<file>
      if (pathname.startsWith("/data/")) {
        if (request.method !== "GET" && request.method !== "HEAD") {
          return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
        }
        const filename = pathname.slice("/data/".length);
        if (!PUBLIC_FILES.has(filename)) {
          return notFoundResponse();
        }

        const cache = caches.default;
        const cacheKey = new Request(`${url.origin}/data/${filename}`, { method: "GET" });
        const ifNoneMatch = request.headers.get("If-None-Match") || "";

        const cached = await cache.match(cacheKey);
        if (cached) {
          const cEtag = cached.headers.get("ETag") || "";
          if (etagMatches(ifNoneMatch, cEtag)) {
            return new Response(null, {
              status: 304,
              headers: {
                ETag: cEtag,
                "Cache-Control": DATA_CACHE_CONTROL,
                "X-Radar-Cache": "HIT",
                "Access-Control-Allow-Origin": "*",
                ...COMMON_SECURITY_HEADERS,
              },
            });
          }
          const hitHeaders = new Headers(cached.headers);
          hitHeaders.set("X-Radar-Cache", "HIT");
          return new Response(request.method === "HEAD" ? null : cached.body, {
            status: cached.status,
            headers: hitHeaders,
          });
        }

        const { value, metadata } = await env.RADAR_KV.getWithMetadata(filename, {
          type: "arrayBuffer",
          cacheTtl: 120,
        });
        if (value !== null) {
          const updatedAt = metadata && typeof metadata.updatedAt === "string" ? metadata.updatedAt : "";
          const digestTag = updatedAt || (await sha256Hex(value)).slice(0, 16);
          const etag = `"kv-${filename}-${digestTag}"`;
          if (etagMatches(ifNoneMatch, etag)) {
            return new Response(null, {
              status: 304,
              headers: {
                ETag: etag,
                "Cache-Control": DATA_CACHE_CONTROL,
                "X-Radar-Cache": "MISS",
                "Access-Control-Allow-Origin": "*",
                ...COMMON_SECURITY_HEADERS,
              },
            });
          }
          const headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": DATA_CACHE_CONTROL,
            "X-Radar-Data-Source": "cloudflare-kv",
            "X-Radar-Cache": "MISS",
            "Access-Control-Allow-Origin": "*",
            ETag: etag,
            ...COMMON_SECURITY_HEADERS,
          };
          if (updatedAt) headers["X-Radar-Updated-At"] = updatedAt;
          const resp = new Response(value, { status: 200, headers });
          scheduleBackground(ctx, cache.put(cacheKey, resp.clone()));
          return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
        }

        // Cold-start fallback for wire.json (cached 60s to prevent repeated slow misses)
        if (filename === "wire.json") {
          const wireResp = jsonResponse({ generated_at: "", items: [] }, 200, {
            "Cache-Control": "public, max-age=60, s-maxage=120",
            "X-Radar-Cache": "MISS",
            "Access-Control-Allow-Origin": "*",
          });
          scheduleBackground(ctx, cache.put(cacheKey, wireResp.clone()));
          return wireResp;
        }

        const originResp = await fetch(request);
        const fallbackHeaders = new Headers(originResp.headers);
        fallbackHeaders.set("X-Radar-Data-Source", "pages-fallback");
        fallbackHeaders.set("Cache-Control", "public, max-age=60, s-maxage=120");
        fallbackHeaders.set("Access-Control-Allow-Origin", "*");
        return new Response(request.method === "HEAD" ? null : originResp.body, {
          status: originResp.status,
          headers: fallbackHeaders,
        });
      }

      return fetch(request);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      console.error(JSON.stringify({ event: "worker_error", path: pathname, method: request.method, error: message }));
      return jsonResponse({ error: "Internal server error" }, 500);
    }
  },
};
