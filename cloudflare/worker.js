/**
 * Embodied AI & Standard Radar — Edge SSR, PoP Cache, Pro REST API v1, Auth & Billing Worker
 */

const PUBLIC_FILES = new Set([
  "meta.json", "bootstrap.json", "videos.json", "radar.json", "changes.json",
  "digests.json", "wire.json", "theses.json", "taxonomy.json", "framework.json", "standards.json",
]);
const ROOT_ARTIFACT_CONTENT_TYPES = {
  "llms.txt": "text/plain; charset=utf-8",
  "llms-full.txt": "text/plain; charset=utf-8",
  "feed.xml": "application/atom+xml; charset=utf-8",
  "openapi.json": "application/json; charset=utf-8",
};
const SYNC_FILES = new Set([...PUBLIC_FILES, "pro-standards.json", "pro-digests.json", ...Object.keys(ROOT_ARTIFACT_CONTENT_TYPES)]);
const PRO_ROUTES = { "/api/pro/standards.json": "pro-standards.json", "/api/pro/digests.json": "pro-digests.json" };
const API_V1_PRO_ROUTES = { "/api/v1/pro/standards": "pro-standards.json", "/api/v1/pro/digests": "pro-digests.json" };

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
const RAM_SOFT_TTL_MS = 60 * 1000;
const RAM_HARD_TTL_MS = 1800 * 1000;
const _PROD_RAM_CACHE = new Map();
const _TEST_RAM_MAP = new WeakMap();

function getRamCache(env) {
  if (typeof process === "undefined") return _PROD_RAM_CACHE;
  const key = env?.RADAR_KV && typeof env.RADAR_KV === "object" ? env.RADAR_KV : env;
  if (!key || typeof key !== "object") return new Map();
  let m = _TEST_RAM_MAP.get(key);
  if (!m) {
    m = new Map();
    _TEST_RAM_MAP.set(key, m);
  }
  return m;
}

function edgeServerTiming(t0) {
  const dur = Math.max(0.05, performance.now() - t0);
  return `edge;dur=${dur.toFixed(2)}`;
}
const PRO_LICENSE_DAYS = 366;
const CLAIM_TTL_SECONDS = 86400;
const ORDER_INTENT_TTL_SECONDS = 604800;
const WEBHOOK_DONE_TTL_SECONDS = 90 * 86400;
const GUIDELINE_FALLBACK = "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》";
const COMMON_SECURITY_HEADERS = { "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin" };

const BILLING_TIERS = [
  {
    id: "free", name: "全站免费开放", price_cny: 0, price_usd: 0, billing_period: "forever",
    price_label: "¥0 / 永久", price_usd_label: "$0", seats: 1,
    features: [
      "首页精选与四大领域浏览（前沿技术、产业与资本、政策法规、标准体系）",
      "189 项国家与行业标准全库免费检索、起草单位反查、50 子门类与合规自检",
      "精选封面专题全文阅读",
    ],
  },
  {
    id: "pro_annual", name: "个人订阅", price_cny: 299, price_usd: 45, billing_period: "year",
    price_label: "¥299 / 年", price_usd_label: "$45 / yr", seats: 1,
    features: [
      "解锁全部深度研报全文（深度专题、周期周报、月度复盘完整归档）",
      "解锁全部数据接口访问（REST API v1 与 MCP 10 项工具直连）",
      "个人订阅码（rbt_live_*）支持跨设备激活（1 席位）",
    ],
  },
  {
    id: "team_enterprise", name: "团队订阅", price_cny: 2999, price_usd: 429, billing_period: "year",
    price_label: "¥2,999 / 年", price_usd_label: "$429 / yr", seats: 10,
    features: [
      "含全部深度研报完整全文与历史归档权限（10 席位共享）",
      "含全部 REST API v1、MCP 工具与结构化数据接口授权",
      "支持重点课题资料核对、企业对公转账与增值税发票开具",
    ],
  },
];

const DEFAULT_MORPHOLOGY_LABELS = {
  biped_humanoid: "双足通用人形整机", wheeled_dual_arm: "轮式升降双臂 / 异构肢体",
  dexterous_hand: "灵巧手与专用末端执行器", industrial_mobile: "工业移动操作与重载装备",
  service_interactive: "家庭 / 文旅 / 商业交互机器人",
};
const DEFAULT_MARKET_LABELS = {
  cn: "中国大陆准入（国标 / 行标 / 强标）", eu: "欧盟出海（EU AI Act / ISO / 机械法规）",
  global: "北美与国际通用（ISO / IEEE / NIST）",
};
const DEFAULT_SUBSYSTEM_LABELS = {
  safety_electrical: "物理熔断、电气与机械安全", battery_power: "高倍率动力电芯与运输合规",
  model_ota: "端侧模型、世界模型与算法迭代审计", data_training: "训练场构建与多模态数据采集",
  actuators_connectors: "关节模组、腱绳传动与盲插连接器",
};

const _ALL_M = ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand", "industrial_mobile", "service_interactive"];
const _WHOLE_M = ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"];
const _ARM_M = ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand"];
const FALLBACK_COMPLIANCE_RULES = [
  ["CN-F-ELEC-01", "整机物理急停回路与电气安全强制要求", "mandatory", _WHOLE_M, ["cn"], ["safety_electrical"], "F", "建立独立于软件策略层的硬件安全扭矩关断（STO）与物理熔断机制，完成绝缘耐压、漏电流与过温保护型式试验准备。", ["《人形机器人 电气安全要求》（强制性国标立项）", "工信部联科〔2026〕285号（FA/FB）"]],
  ["CN-B-MODEL-02", "具身智能分级评估与高频算法迭代审计", "high", _ALL_M, ["cn"], ["model_ota"], "B", "对照智能化分级指标建立模型版本签名、端侧控制周期 P99 响应监控及 OTA 灰度回滚审计日志。", ["GB/Z 312-2026", "工信部联科〔2026〕285号（BC/BD/FD）"]],
  ["CN-C-BATT-03", "高倍率动力电池组热失控防护与运输测试", "mandatory", _WHOLE_M, ["cn", "eu", "global"], ["battery_power"], "C", "核验脉冲放电温升曲线、BMS 过流切断阈值，并取得 UN 38.3 航空与陆路运输鉴定报告。", ["UN 38.3", "GB 38031 / 机器人用锂离子电池安全规范", "工信部联科〔2026〕285号（CH）"]],
  ["CN-B-DATA-04", "训练场构建与真机多模态数据采集合规", "recommended", _ARM_M, ["cn"], ["data_training"], "B", "对齐多模态关节力矩、触觉与视频同步时间戳元数据格式，排查采集现场人脸与环境敏感信息脱敏流程。", ["SJ/T 12353-2026", "2026-0576T-SJ《人形机器人数据采集技术要求》"]],
  ["CN-C-CONN-05", "关节执行器与仿生机器人连接器接口规范", "recommended", _ARM_M, ["cn", "global"], ["actuators_connectors"], "C", "核对高动态弯折线束寿命、连接器插拔耐久与异构肢体机械电气接口互换性指标。", ["《仿生机器人用连接器》第1–5部分", "工信部联科〔2026〕285号（CB/CE/CF）"]],
  ["EU-F-MACH-06", "欧盟机械法规高风险安全评估与 AI 法案合规", "mandatory", _ALL_M, ["eu", "global"], ["safety_electrical", "model_ota"], "F", "完成人机协作接触力与功率限值验证、技术文档留存及 EU AI Act 风险管理体系备案。", ["ISO 10218-1/-2:2025", "ISO/TS 15066", "Regulation (EU) 2023/1230 & EU AI Act"]],
].map(([rule_id, title, severity, morphologies, markets, subsystems, pillar_code, action, standard_refs]) => ({
  rule_id, title, severity, morphologies, markets, subsystems, pillar_code, action, standard_refs, matched_standards: [],
}));

const toHex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

function randomHex(byteLength = 16) {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return toHex(bytes);
}

async function sha256Hex(input) {
  const data = typeof input === "string" ? new TextEncoder().encode(input) : input;
  return toHex(await crypto.subtle.digest("SHA-256", data));
}

async function hmacSignHex(secret, message) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return toHex(await crypto.subtle.sign("HMAC", key, enc.encode(message)));
}

async function timingSafeStrEqual(a, b) {
  if (!a || !b) return false;
  const enc = new TextEncoder();
  const [ha, hb] = await Promise.all([crypto.subtle.digest("SHA-256", enc.encode(a)), crypto.subtle.digest("SHA-256", enc.encode(b))]);
  if (typeof crypto.subtle.timingSafeEqual === "function") return crypto.subtle.timingSafeEqual(ha, hb);
  const ua = new Uint8Array(ha), ub = new Uint8Array(hb);
  let diff = ua.byteLength ^ ub.byteLength;
  for (let i = 0; i < Math.min(ua.byteLength, ub.byteLength); i += 1) diff |= ua[i] ^ ub[i];
  return diff === 0;
}

async function verifyAdminBearer(authHeader, expectedSecret) {
  return Boolean(authHeader && expectedSecret && authHeader.startsWith("Bearer "))
    && timingSafeStrEqual(authHeader.slice(7).trim(), expectedSecret);
}

function getSessionSigningSecret(env) {
  return String(env.INGEST_TOKEN || env.SESSION_SECRET || env.STRIPE_WEBHOOK_SECRET || env.LEMONSQUEEZY_WEBHOOK_SECRET || "");
}

async function buildProSessionCookie(keyHash, secret, maxAgeSec = 30 * 86400) {
  const expSec = Math.floor(Date.now() / 1000) + maxAgeSec;
  const sig = await hmacSignHex(secret, `${keyHash}.${expSec}`);
  return `${SESSION_COOKIE}=${keyHash}.${expSec}.${sig}; Path=/; Max-Age=${maxAgeSec}; HttpOnly; Secure; SameSite=Lax`;
}

function parseCookies(cookieHeader) {
  const out = {};
  for (const part of String(cookieHeader || "").split(";")) {
    const idx = part.indexOf("=");
    if (idx > 0) {
      const k = part.slice(0, idx).trim();
      if (k) out[k] = part.slice(idx + 1).trim();
    }
  }
  return out;
}

function jsonResponse(payload, status = 200, extraHeaders = {}, method = "GET") {
  return new Response(method === "HEAD" ? null : JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...COMMON_SECURITY_HEADERS, ...extraHeaders },
  });
}

function publicApiJsonResponse(request, payload, status = 200, extraHeaders = {}) {
  return jsonResponse(payload, status, {
    "Cache-Control": status === 200 ? API_V1_CACHE_CONTROL : "no-store",
    "Access-Control-Allow-Origin": "*",
    ...extraHeaders,
  }, request.method);
}

function notFoundResponse() {
  return new Response(
    '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>',
    { status: 404, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...COMMON_SECURITY_HEADERS } }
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
  if (ctx && typeof ctx.waitUntil === "function") ctx.waitUntil(safe);
  return safe;
}

async function kvGetJson(env, key, cacheTtl = 60) {
  if (!env?.RADAR_KV) return null;
  try {
    const text = await env.RADAR_KV.get(key, cacheTtl > 0 ? { type: "text", cacheTtl } : { type: "text" });
    return !text ? null : (typeof text === "object" ? text : JSON.parse(text));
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
      if (resp?.ok) {
        const parsed = await resp.json();
        if (parsed && typeof parsed === "object") return parsed;
      }
    } catch { /* ignore */ }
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
  const parts = (parseCookies(request.headers.get("Cookie") || "")[SESSION_COOKIE] || "").split(".");
  if (parts.length !== 3) return null;
  const [keyHash, expSecStr, providedSig] = parts;
  const expSec = Number(expSecStr);
  if (!Number.isFinite(expSec) || Date.now() / 1000 > expSec) return null;
  if (!(await timingSafeStrEqual(providedSig, await hmacSignHex(secret, `${keyHash}.${expSecStr}`)))) return null;
  const record = await lookupActiveProKey(env, keyHash);
  return record ? { hash: keyHash, record, via: "cookie" } : null;
}

function validateSyncPayload(filename, bytes) {
  let idx = (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) ? 3 : 0;
  while (idx < bytes.length && bytes[idx] <= 32) idx += 1;
  if (idx >= bytes.length) return "Payload must not be empty";
  if (filename.endsWith(".json")) return bytes[idx] === 0x7b ? null : "Payload must be a JSON object";
  if (filename.endsWith(".xml")) return bytes[idx] === 0x3c ? null : "Payload must be valid XML";
  if (filename.endsWith(".txt")) {
    for (let i = idx; i < bytes.length; i += 1) {
      if (bytes[i] === 0x00) return "Payload must be UTF-8 plain text";
    }
    return null;
  }
  return "Unsupported payload format";
}

const escHtml = (val) => String(val ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");

const SSR_TRACKS = [
  { id: "all", label: "全部动态" }, { id: "tech", label: "前沿技术" },
  { id: "industry", label: "产业与资本" }, { id: "policy", label: "政策法规" }, { id: "standard", label: "标准体系" },
];
const SSR_TRACK_SHORT = { committee: "标准体系", standard: "标准体系", policy: "政策法规", industry: "产业与资本", tech: "前沿技术" };
const SSR_FLASH_RE = /早报|Daily|快讯|短讯|速递/i;

function ssrFormatDate(raw) {
  if (!raw) return "";
  const s = String(raw).trim();
  const iso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso && !s.includes("T")) return `${iso[1]}-${iso[2].padStart(2, "0")}-${iso[3].padStart(2, "0")}`;
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  const cst = new Date(d.getTime() + 8 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${cst.getUTCFullYear()}-${pad(cst.getUTCMonth() + 1)}-${pad(cst.getUTCDate())}`;
}

function ssrSliceLines(title, maxUnits = 34, maxLines = 3) {
  const raw = String(title || "访谈与真机演示纪要").trim();
  const lines = [];
  let cur = "", units = 0;
  for (const ch of raw) {
    const w = ch.charCodeAt(0) > 255 ? 2 : 1;
    if (units + w > maxUnits) {
      lines.push(cur.trim());
      cur = ch;
      units = w;
      if (lines.length >= maxLines) break;
    } else {
      cur += ch;
      units += w;
    }
  }
  if (cur.trim() && lines.length < maxLines) lines.push(cur.trim());
  else if (cur.trim() && lines.length === maxLines) lines[maxLines - 1] = `${lines[maxLines - 1].slice(0, -1)}…`;
  return lines;
}

function ssrVideoPosterSvg(fv) {
  const org = escHtml(fv?.org || fv?.source_name || "具身纪要");
  const status = escHtml(fv?.status || "精选访谈");
  const date = escHtml(ssrFormatDate(fv?.effective_date || fv?.published_at || ""));
  const eyebrow = [org, status, date].filter(Boolean).join(" · ");
  const lines = ssrSliceLines(fv?.title || "");
  const startY = lines.length === 1 ? 182 : (lines.length === 2 ? 162 : 144);
  const tspans = lines.map((ln, idx) => `<text x="44" y="${startY + idx * 40}" fill="#F4F3EF" font-size="25" font-weight="500" font-family="-apple-system,PingFang SC,Microsoft YaHei,sans-serif">${escHtml(ln)}</text>`).join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><rect width="640" height="360" fill="#121210"/><rect x="18" y="18" width="604" height="324" rx="8" fill="none" stroke="#FFFFFF" stroke-opacity="0.12"/><line x1="44" y1="82" x2="596" y2="82" stroke="#FFFFFF" stroke-opacity="0.08"/><line x1="44" y1="286" x2="596" y2="286" stroke="#FFFFFF" stroke-opacity="0.08"/><circle cx="50" cy="54" r="4.5" fill="#E28B5B"/><text x="64" y="59" fill="#A3A19A" font-size="13" font-family="ui-monospace,SF Mono,Menlo,monospace">${eyebrow}</text>${tspans}<text x="44" y="316" fill="#8E8C85" font-size="12.5" font-family="-apple-system,PingFang SC,Microsoft YaHei,sans-serif">图文摘要卡片 · 点击查阅中文核心要点</text></svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function buildSlimInlineBootJson(boot, fallbackRaw) {
  if (!boot || typeof boot !== "object" || !Array.isArray(boot.items)) return fallbackRaw;
  try {
    const slimItems = boot.items.slice(0, 36).map((it) => {
      if (!it || typeof it !== "object") return it;
      const copy = { ...it };
      delete copy.events;
      if (Array.isArray(copy.drafting_orgs) && copy.drafting_orgs.length > 4) {
        copy.drafting_orgs_count = copy.drafting_orgs_count || copy.drafting_orgs.length;
        copy.drafting_orgs_preview = copy.drafting_orgs.slice(0, 3);
        delete copy.drafting_orgs;
      }
      return copy;
    });
    const slim = {
      generated_at: boot.generated_at || "",
      counts: boot.counts || null,
      frontpage: boot.frontpage || null,
      has_weekly_digest: Boolean(boot.has_weekly_digest),
      standards_summary: boot.standards_summary || null,
      hourly_pulse: boot.hourly_pulse ? { synced_at: boot.hourly_pulse.synced_at || "", window_24h: boot.hourly_pulse.window_24h || null } : null,
      wire: Array.isArray(boot.wire) ? boot.wire.slice(0, 8) : [],
      items: slimItems,
    };
    return JSON.stringify(slim);
  } catch {
    return fallbackRaw;
  }
}

function ssrTagRow(tracks, extraLabel) {
  const seen = new Set(), chips = [];
  for (const t of tracks || []) {
    if (SSR_TRACK_SHORT[t] && !seen.has(t)) {
      seen.add(t);
      chips.push(`<span class="tag-chip">${escHtml(SSR_TRACK_SHORT[t])}</span>`);
    }
  }
  if (extraLabel) chips.push(`<span class="tag-chip">${escHtml(extraLabel)}</span>`);
  return `<div class="tag-row">${chips.join("")}</div>`;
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
        ...it, id: String(it.id || it.project_key || it.url || it.title || ""),
        title: String(it.title || "").trim(), summary: String(it.summary || "").trim(),
        tracks, effective_date: ssrFormatDate(it.published_at || it.first_seen || ""),
      };
    })
    .sort((a, b) => (b.effective_date || "").localeCompare(a.effective_date || ""));

  const coreDocs = items.filter((it) => it.relevance === "core");
  const bc = boot.counts || null;
  const tabBtns = SSR_TRACKS.map((t) => {
    const cnt = t.id === "all"
      ? (bc ? (bc.core_docs ?? coreDocs.length) : coreDocs.length)
      : t.id === "standard"
        ? Math.max(Number(bc?.core_tracks?.standard ?? 0), coreDocs.filter((x) => x.tracks.includes("standard") || x.tracks.includes("committee")).length)
        : (bc ? (bc.core_tracks?.[t.id] ?? 0) : coreDocs.filter((x) => x.tracks.includes(t.id)).length);
    return `<button type="button" class="track-tab${t.id === "all" ? " is-active" : ""}" data-ssr-track="${escHtml(t.id)}">${escHtml(t.label)}<span>${escHtml(cnt)}</span></button>`;
  }).join("");

  const flashFallbacks = items.filter((it) => SSR_FLASH_RE.test(`${it.source_name || ""} ${it.title || ""}`) && it.track !== "standard" && it.track !== "policy").slice(0, 5);
  const hasRealWire = Array.isArray(boot.wire) && boot.wire.length > 0;
  const wireCards = (hasRealWire ? boot.wire : flashFallbacks).slice(0, 8);
  const flashIds = hasRealWire ? new Set() : new Set(flashFallbacks.map((x) => x.id));
  const shownRows = coreDocs.filter((it) => !flashIds.has(it.id)).slice(0, 16);
  const fp = boot.frontpage && typeof boot.frontpage === "object" ? boot.frontpage : null;
  const edNotes = (fp && fp.editor_notes && typeof fp.editor_notes === "object") ? fp.editor_notes : {};

  let topHtml = "";
  if (fp && (fp.cover || fp.featured_video || (Array.isArray(fp.deadlines) && fp.deadlines.length))) {
    let coverHtml;
    if (fp.cover) {
      const c = fp.cover;
      const metaBits = [c.free_full ? "免费全文" : "订阅解锁", c.reading_time_min ? `约 ${c.reading_time_min} 分钟阅读` : "", c.date_range || ""].filter(Boolean).join(" · ");
      const anchorsHtml = Array.isArray(c.anchors) && c.anchors.length ? `<div class="fp-anchors">${c.anchors.map((a) => `<span class="fp-anchor-chip">${escHtml(a)}</span>`).join("")}</div>` : "";
      const deckHtml = c.deck ? `<p class="fp-deck">${escHtml(c.deck)}</p>` : "";
      coverHtml = `<article class="fp-cover"><div class="fp-kicker-row"><span class="fp-kicker">${escHtml(c.kicker || "深度专题")}</span><span class="fp-kicker-meta">${escHtml(metaBits)}</span></div><h1 class="fp-title" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">${escHtml(c.headline || "")}</h1>${deckHtml}${anchorsHtml}<div class="fp-actions"><button type="button" class="fp-cta-primary" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">阅读封面专题全文 →</button><button type="button" class="text-btn" data-ssr-view="industry">产业与资本 →</button><button type="button" class="text-btn is-muted" data-ssr-view="standards">标准体系 →</button></div></article>`;
    } else {
      coverHtml = `<article class="fp-cover"><div class="hero-eyebrow">具身纪要 · 前沿技术、产业与资本、政策法规与标准体系</div><h1 class="fp-title">具身纪要</h1><p class="fp-deck">持续追踪前沿技术、产业与资本、政策法规与标准体系进展。</p></article>`;
    }
    const dlHtml = Array.isArray(fp.deadlines) && fp.deadlines.length
      ? `<div class="fp-deadlines"><div class="fp-aside-head"><span class="fp-aside-title">正在公示 · 截止倒计时</span><button type="button" class="text-btn is-muted" data-ssr-view="standards">标准体系 →</button></div>${fp.deadlines.slice(0, 3).map((d) => {
          const sub = [d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ""].filter(Boolean).join(" · ");
          return `<button type="button" class="fp-dl-row" data-ssr-deadline-id="${escHtml(d.id || "")}" data-ssr-deadline-url="${escHtml(d.url || "")}"><span class="fp-dl-days${Number(d.days_left) <= 10 ? " is-urgent" : ""}">剩 ${escHtml(d.days_left ?? 0)} 天</span><div class="fp-dl-body"><div class="fp-dl-title">${escHtml(d.title || "")}</div><div class="fp-dl-meta">${escHtml(sub)}</div></div></button>`;
        }).join("")}</div>`
      : "";
    let vidHtml = "";
    if (fp.featured_video?.video_id) {
      const fv = fp.featured_video, vid = String(fv.video_id), takeaway = fv.takeaway || fv.summary || "";
      vidHtml = `<article class="fp-video" data-ssr-featured-video="${escHtml(vid)}"><div class="fp-video-thumb"><img src="${escHtml(ssrVideoPosterSvg(fv))}" alt="${escHtml(fv.title || "")}" decoding="async" /><div class="vf-play-veil"><span class="vf-corner-tag">${escHtml(`${fv.status || "精选访谈"} · ${fv.org || ""}`)}</span></div></div><div class="fp-video-title">${escHtml(fv.title || "")}</div>${takeaway ? `<p class="fp-video-takeaway">${escHtml(takeaway)}</p>` : ""}</article>`;
    }
    const lensesHtml = Array.isArray(fp.pillars) && fp.pillars.length
      ? `<section class="fp-lenses">${fp.pillars.slice(0, 4).map((p, idx) => {
          const code = p.code || String(p.order || (idx + 1)).padStart(2, "0");
          const rawMetric = String(p.headline_metric || p.metric || "查看详情").trim();
          const metricTxt = rawMetric.endsWith("→") ? rawMetric : `${rawMetric} →`;
          return `<button type="button" class="fp-lens-card" data-ssr-view="${escHtml(p.target_view || "industry")}" data-ssr-sub="${escHtml(p.target_sub || "matrix")}"><div class="fp-lens-top"><span class="fp-lens-code">${escHtml(code)}</span><span class="fp-lens-formula">${escHtml(p.support_formula || p.kicker || "")}</span></div><div class="fp-lens-name">${escHtml(p.name || p.title || "")}</div><p class="fp-lens-essence">${escHtml(p.essence || p.essence_rule || p.desc || "")}</p><span class="fp-lens-metric">${escHtml(metricTxt)}</span></button>`;
        }).join("")}</section>`
      : "";
    topHtml = `<section class="frontpage-grid">${coverHtml}<aside class="fp-aside">${dlHtml}${vidHtml}</aside></section>${lensesHtml}<div class="stream-head"><h2 class="stream-title">最新动态</h2><span class="stream-sub">按四大领域分类浏览</span></div>`;
  } else {
    topHtml = `<section class="hero"><div class="hero-eyebrow">具身纪要 · 前沿技术、产业与资本、政策法规与标准体系</div><h1 class="hero-h1">具身纪要</h1><p class="hero-lead">持续追踪前沿技术、产业与资本、政策法规与标准体系进展。深度研报（除封面专题外）与数据接口向订阅用户开放。</p></section>`;
  }

  const rowsHtml = shownRows.map((it) => {
    const isUrg = it.status === "拟立项" || it.status === "正在审批";
    const codeHtml = (it.std_code || it.plan_code) ? `<span class="row-code">${escHtml(it.std_code || it.plan_code)}</span>` : "";
    const noteTxt = edNotes[it.project_key] || edNotes[it.id] || "";
    const subHtml = noteTxt ? `<div class="row-ed-note">${escHtml(noteTxt)}</div>` : (it.summary ? `<div class="row-sub">${escHtml(it.summary)}</div>` : "");
    const statusHtml = it.status ? `<span class="row-end-status${isUrg ? " is-urgent" : ""}">${escHtml(it.status)}</span>` : "";
    const extraTag = (it.media_type === "wechat" || String(it.url || "").includes("mp.weixin.qq.com")) ? "公众号" : null;
    return `<div class="clean-row" data-ssr-item-id="${escHtml(it.id)}"><span class="row-date">${escHtml(it.effective_date || "—")}</span><div><div class="row-title">${codeHtml}${escHtml(it.title)}</div>${subHtml}${ssrTagRow(it.tracks, extraTag)}</div><div class="row-end">${statusHtml}${escHtml(it.org || it.source_name || "")}</div></div>`;
  }).join("");

  const totalHint = Number(bc?.core_docs ?? coreDocs.length);
  const moreHtml = totalHint > shownRows.length ? `<button type="button" class="text-btn is-muted" data-ssr-more="1">载入全部动态（共 ${escHtml(totalHint)} 条）</button>` : "";
  const railHtml = wireCards.length > 0
    ? `<aside class="dual-rail"><div><div class="rail-block-head"><span class="rail-block-title">${hasRealWire ? "一手快讯 · X / 微博" : "高频速递"}</span><span class="rail-block-sub">${hasRealWire ? "业内大脑实时发声" : "不冲刷左侧主线"}</span></div>${wireCards.map((w, idx) => {
        const authorName = String(w.author_name || w.source_name || w.org || "速递");
        const initials = /^[\u4e00-\u9fff]/.test(authorName) ? authorName.slice(0, 1) : authorName.slice(0, 2).toUpperCase();
        const handleHtml = w.author_handle ? `<span class="wire-handle">${escHtml(w.author_handle)}</span>` : "";
        return `<div class="wire-item" data-ssr-wire-idx="${idx}"><div class="wire-head"><div class="wire-author-wrap"><span class="wire-avatar">${escHtml(initials)}</span><span class="wire-name">${escHtml(authorName)}</span>${handleHtml}</div><span class="wire-time">${escHtml(ssrFormatDate(w.published_at || w.effective_date || "").slice(5))}</span></div><p class="wire-text">${escHtml(w.text || w.title || "")}</p>${ssrTagRow(w.tracks || [w.track || "industry"], null)}</div>`;
      }).join("")}</div></aside>`
    : "";

  return `${topHtml}<div class="track-strip"><div class="track-tabs">${tabBtns}</div><div class="feed-controls"><input type="search" class="inline-search" placeholder="筛选当前列表…" /><div class="rel-toggle"><button type="button" class="rel-opt is-active" data-ssr-rel="core">核心</button><button type="button" class="rel-opt" data-ssr-rel="all">全部</button></div></div></div><div class="dual-grid${wireCards.length === 0 ? " is-single" : ""}"><section class="dual-main"><div class="clean-list" id="home-feed-list">${rowsHtml}</div><div class="load-more-wrap" id="home-more-wrap">${moreHtml}</div></section>${railHtml}</div>`;
}

async function buildRootHtmlEntry(request, env, ctx, url, ram) {
  const now = Date.now();
  const tplEntry = ram.get("__tpl__");
  const tplPromise = (tplEntry && now < tplEntry.hardExp)
    ? Promise.resolve({ ok: true, html: tplEntry.body, baseHeaders: tplEntry.headersObj })
    : fetch(new Request(`${url.origin}/index.html`, { method: "GET" }), { cf: { cacheTtl: 300, cacheEverything: true } })
      .catch(() => fetch(request))
      .then(async (resp) => {
        if (!resp?.ok) return { ok: false, resp };
        const text = await resp.text();
        const hObj = {};
        resp.headers.forEach((v, k) => { hObj[k] = v; });
        ram.set("__tpl__", { body: text, headersObj: hObj, softExp: now + 120_000, hardExp: now + 600_000 });
        return { ok: true, html: text, baseHeaders: hObj };
      });

  const [tplRes, bootText] = await Promise.all([
    tplPromise,
    env.RADAR_KV.get("bootstrap.json", { type: "text", cacheTtl: 60 }).catch(() => null),
  ]);
  if (!tplRes?.ok) return { ok: false, resp: tplRes?.resp || fetch(request) };

  let html = tplRes.html;
  const headers = new Headers(tplRes.baseHeaders || {});
  for (const h of ["Content-Length", "Content-Encoding", "ETag", "Link"]) headers.delete(h);
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("Cache-Control", HTML_CACHE_CONTROL);
  Object.entries(COMMON_SECURITY_HEADERS).forEach(([k, v]) => headers.set(k, v));

  const jsMatch = html.match(/src="(\.\/assets\/app\.js\?v=[0-9a-f]+)"/);
  if (jsMatch) headers.append("Link", `<${jsMatch[1].slice(1)}>; rel=modulepreload; as=script`);

  let ssrRendered = false;
  let inlineJson = bootText;
  if (bootText && bootText.startsWith("{")) {
    try {
      const parsedBoot = JSON.parse(bootText);
      inlineJson = buildSlimInlineBootJson(parsedBoot, bootText);
      const ssrHtml = renderSsrHome(parsedBoot);
      const mainRe = /<main\s+class="container page-canvas"\s+id="page-canvas">\s*<div class="loading-state">[\s\S]*?<\/div>\s*<\/main>/;
      if (ssrHtml && mainRe.test(html)) {
        html = html.replace(mainRe, `<main class="container page-canvas" id="page-canvas" data-ssr="1">${ssrHtml}</main>`);
        ssrRendered = true;
      }
    } catch { ssrRendered = false; }
    if (html.includes("</body>")) {
      html = html.replace("</body>", `<script id="__RADAR_BOOT__" type="application/json">${String(inlineJson).replace(/<\//g, "<\\/")}</script>\n</body>`);
      headers.set("X-Radar-Boot", "injected");
    }
  } else {
    headers.set("X-Radar-Boot", "none");
  }
  headers.set("X-Radar-SSR", ssrRendered ? "rendered" : "none");

  const headersObj = {};
  headers.forEach((v, k) => { headersObj[k] = v; });
  const entry = { body: html, headersObj, softExp: now + RAM_SOFT_TTL_MS, hardExp: now + RAM_HARD_TTL_MS, refreshing: false };
  ram.set("/", entry);
  const cacheKey = new Request(`${url.origin}/`, { method: "GET" });
  const cacheHeaders = new Headers(headersObj);
  cacheHeaders.set("X-Radar-Cache", "HIT");
  scheduleBackground(ctx, caches.default.put(cacheKey, new Response(html, { status: 200, headers: cacheHeaders })));
  return { ok: true, entry };
}

async function handleRootHtml(request, env, ctx, url) {
  if (request.method !== "GET" && request.method !== "HEAD") return fetch(request);
  const t0 = performance.now();
  const ram = getRamCache(env);
  const now = Date.now();
  const mem = ram.get("/");
  if (mem && now < mem.hardExp) {
    if (now >= mem.softExp && !mem.refreshing) {
      mem.refreshing = true;
      scheduleBackground(ctx, buildRootHtmlEntry(request, env, ctx, url, ram).finally(() => { mem.refreshing = false; }));
    }
    const hitHeaders = new Headers(mem.headersObj);
    hitHeaders.set("X-Radar-Cache", "HIT");
    hitHeaders.set("X-Radar-Tier", "RAM");
    hitHeaders.set("Server-Timing", edgeServerTiming(t0));
    return new Response(request.method === "HEAD" ? null : mem.body, { status: 200, headers: hitHeaders });
  }

  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}/`, { method: "GET" });
  const cached = await cache.match(cacheKey);
  if (cached) {
    const bodyText = await cached.text();
    const headersObj = {};
    cached.headers.forEach((v, k) => { headersObj[k] = v; });
    ram.set("/", { body: bodyText, headersObj, softExp: now + RAM_SOFT_TTL_MS, hardExp: now + RAM_HARD_TTL_MS, refreshing: false });
    const hitHeaders = new Headers(headersObj);
    hitHeaders.set("X-Radar-Cache", "HIT");
    hitHeaders.set("X-Radar-Tier", "POP");
    hitHeaders.set("Server-Timing", edgeServerTiming(t0));
    return new Response(request.method === "HEAD" ? null : bodyText, { status: cached.status, headers: hitHeaders });
  }

  const built = await buildRootHtmlEntry(request, env, ctx, url, ram);
  if (!built.ok) return built.resp;
  const missHeaders = new Headers(built.entry.headersObj);
  missHeaders.set("X-Radar-Cache", "MISS");
  missHeaders.set("Server-Timing", edgeServerTiming(t0));
  return new Response(request.method === "HEAD" ? null : built.entry.body, { status: 200, headers: missHeaders });
}

async function serveKvCachedResource(request, env, ctx, url, { kvKey, cachePath, contentType, coldJson = null }) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" });
  }
  const t0 = performance.now();
  const ram = getRamCache(env);
  const now = Date.now();
  const cache = caches.default;
  const cacheKey = new Request(`${url.origin}${cachePath}`, { method: "GET" });
  const ifNoneMatch = request.headers.get("If-None-Match") || "";
  const notMod = (etag, cacheHit, source = "", tier = "") => new Response(null, {
    status: 304,
    headers: {
      ETag: etag, "Cache-Control": source === "pages-fallback" ? "public, max-age=60, s-maxage=120" : DATA_CACHE_CONTROL,
      "X-Radar-Cache": cacheHit, "Access-Control-Allow-Origin": "*",
      ...(tier ? { "X-Radar-Tier": tier } : {}),
      "Server-Timing": edgeServerTiming(t0),
      ...(source ? { "X-Radar-Data-Source": source } : {}), ...COMMON_SECURITY_HEADERS,
    },
  });

  const refreshFromKv = async () => {
    const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "arrayBuffer", cacheTtl: 60 });
    if (value === null) return null;
    const updatedAt = typeof metadata?.updatedAt === "string" ? metadata.updatedAt : "";
    const etag = `"kv-${kvKey}-${updatedAt || (await sha256Hex(value)).slice(0, 16)}"`;
    const headersObj = {
      "Content-Type": contentType, "Cache-Control": DATA_CACHE_CONTROL, "X-Radar-Data-Source": "cloudflare-kv",
      "Access-Control-Allow-Origin": "*", ETag: etag,
      ...(updatedAt ? { "X-Radar-Updated-At": updatedAt } : {}), ...COMMON_SECURITY_HEADERS,
    };
    const bytes = new Uint8Array(value);
    const entry = { bytes, etag, headersObj, softExp: Date.now() + RAM_SOFT_TTL_MS, hardExp: Date.now() + RAM_HARD_TTL_MS, refreshing: false };
    ram.set(cachePath, entry);
    scheduleBackground(ctx, cache.put(cacheKey, new Response(bytes, { status: 200, headers: { ...headersObj, "X-Radar-Cache": "HIT" } })));
    return entry;
  };

  const mem = ram.get(cachePath);
  if (mem && now < mem.hardExp) {
    if (now >= mem.softExp && !mem.refreshing) {
      mem.refreshing = true;
      scheduleBackground(ctx, refreshFromKv().finally(() => { mem.refreshing = false; }));
    }
    if (etagMatches(ifNoneMatch, mem.etag)) return notMod(mem.etag, "HIT", "cloudflare-kv", "RAM");
    const hitHeaders = new Headers(mem.headersObj);
    hitHeaders.set("X-Radar-Cache", "HIT");
    hitHeaders.set("X-Radar-Tier", "RAM");
    hitHeaders.set("Server-Timing", edgeServerTiming(t0));
    return new Response(request.method === "HEAD" ? null : mem.bytes, { status: 200, headers: hitHeaders });
  }

  const cached = await cache.match(cacheKey);
  if (cached) {
    const cEtag = cached.headers.get("ETag") || "";
    const bytes = new Uint8Array(await cached.arrayBuffer());
    const headersObj = {};
    cached.headers.forEach((v, k) => { headersObj[k] = v; });
    headersObj["Content-Type"] = contentType;
    headersObj["Access-Control-Allow-Origin"] = "*";
    ram.set(cachePath, { bytes, etag: cEtag, headersObj, softExp: now + RAM_SOFT_TTL_MS, hardExp: now + RAM_HARD_TTL_MS, refreshing: false });
    if (etagMatches(ifNoneMatch, cEtag)) return notMod(cEtag, "HIT", "", "POP");
    const hitHeaders = new Headers(headersObj);
    hitHeaders.set("X-Radar-Cache", "HIT");
    hitHeaders.set("X-Radar-Tier", "POP");
    hitHeaders.set("Server-Timing", edgeServerTiming(t0));
    return new Response(request.method === "HEAD" ? null : bytes, { status: cached.status, headers: hitHeaders });
  }

  const fresh = await refreshFromKv();
  if (fresh) {
    if (etagMatches(ifNoneMatch, fresh.etag)) return notMod(fresh.etag, "MISS", "cloudflare-kv");
    const missHeaders = new Headers(fresh.headersObj);
    missHeaders.set("X-Radar-Cache", "MISS");
    missHeaders.set("Server-Timing", edgeServerTiming(t0));
    return new Response(request.method === "HEAD" ? null : fresh.bytes, { status: 200, headers: missHeaders });
  }

  if (coldJson !== null) {
    const coldResp = jsonResponse(coldJson, 200, { "Cache-Control": "public, max-age=60, s-maxage=120", "X-Radar-Cache": "MISS", "Access-Control-Allow-Origin": "*", "Server-Timing": edgeServerTiming(t0) });
    scheduleBackground(ctx, cache.put(cacheKey, coldResp.clone()));
    return coldResp;
  }

  const originResp = await fetch(new Request(`${url.origin}${cachePath}`, { method: "GET" }));
  const originEtag = originResp.headers.get("ETag") || "";
  if (originResp.ok && originEtag && etagMatches(ifNoneMatch, originEtag)) return notMod(originEtag, "MISS", "pages-fallback");
  const fbHeaders = new Headers(originResp.headers);
  if (originResp.ok) fbHeaders.set("Content-Type", contentType);
  fbHeaders.set("X-Radar-Data-Source", "pages-fallback");
  fbHeaders.set("Cache-Control", "public, max-age=60, s-maxage=120");
  fbHeaders.set("Access-Control-Allow-Origin", "*");
  fbHeaders.set("Server-Timing", edgeServerTiming(t0));
  Object.entries(COMMON_SECURITY_HEADERS).forEach(([k, v]) => fbHeaders.set(k, v));
  return new Response(request.method === "HEAD" ? null : originResp.body, { status: originResp.status, headers: fbHeaders });
}

async function serveBinaryProxy(request, ctx, cacheUrl, upstreamUrls, defaultType, cacheControl, cfTtl, missMsg) {
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method Not Allowed", { status: 405 });
  const cache = caches.default, cacheKey = new Request(cacheUrl, { method: "GET" });
  const cached = await cache.match(cacheKey);
  if (cached) {
    const hitHeaders = new Headers(cached.headers);
    hitHeaders.set("X-Radar-Cache", "HIT");
    return new Response(request.method === "HEAD" ? null : cached.body, { status: cached.status, headers: hitHeaders });
  }
  let upstream = null;
  for (const target of upstreamUrls) {
    try {
      const sig = typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function" ? AbortSignal.timeout(2500) : undefined;
      const r = await fetch(target, { headers: { "User-Agent": "Mozilla/5.0" }, ...(sig ? { signal: sig } : {}), cf: { cacheTtl: cfTtl, cacheEverything: true } });
      if (r.ok && r.status === 200) { upstream = r; break; }
    } catch { /* try next */ }
  }
  if (!upstream) return new Response(missMsg, { status: 404, headers: { "Cache-Control": "public, max-age=300", ...COMMON_SECURITY_HEADERS } });
  const headers = {
    "Content-Type": defaultType || upstream.headers.get("Content-Type") || "application/octet-stream",
    "Cache-Control": cacheControl, "X-Radar-Cache": "MISS", "Access-Control-Allow-Origin": "*", ...COMMON_SECURITY_HEADERS,
  };
  const resp = new Response(await upstream.arrayBuffer(), { status: 200, headers });
  scheduleBackground(ctx, cache.put(cacheKey, resp.clone()));
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
}

function extractDeadlinesFromSnapshots(boot, radar) {
  const refIso = String(radar?.generated_at || boot?.generated_at || new Date().toISOString());
  const refDateStr = /^\d{4}-\d{2}-\d{2}/.test(refIso) ? refIso.slice(0, 10) : new Date().toISOString().slice(0, 10);
  const refMs = Date.parse(`${refDateStr}T00:00:00+08:00`);
  const byKey = new Map();

  const addEntry = (raw, allowExpired = false) => {
    if (!raw || typeof raw !== "object") return;
    const deadlineStr = String(raw.deadline || "").trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(deadlineStr)) return;
    let daysLeft = (typeof raw.days_left === "number" && Number.isFinite(raw.days_left)) ? Math.round(raw.days_left) : null;
    if (daysLeft === null) {
      const dlMs = Date.parse(`${deadlineStr}T00:00:00+08:00`);
      if (Number.isNaN(dlMs) || Number.isNaN(refMs)) return;
      daysLeft = Math.round((dlMs - refMs) / 86400000);
    }
    if (daysLeft < 0 && !allowExpired) return;
    const key = String(raw.id || raw.code || raw.title || deadlineStr);
    if (!key || byKey.has(key)) return;
    byKey.set(key, {
      id: String(raw.id || ""), title: String(raw.title || ""),
      code: String(raw.code || raw.plan_code || raw.std_code || raw.level || "标准"),
      status: String(raw.status || ""), org: String(raw.org || ""), deadline: deadlineStr,
      days_left: Math.max(0, daysLeft),
      drafting_orgs_count: Number(raw.drafting_orgs_count ?? (Array.isArray(raw.drafting_orgs) ? raw.drafting_orgs.length : 0)),
      url: String(raw.url || ""),
    });
  };

  for (const arr of [radar?.deadlines, radar?.standards_summary?.sample_deadlines, boot?.frontpage?.deadlines]) {
    if (Array.isArray(arr)) arr.forEach((d) => addEntry(d, true));
  }
  for (const it of (Array.isArray(radar?.items) ? radar.items : [])) {
    if (!it || typeof it !== "object" || it.track !== "standard") continue;
    const m = String(it.summary || "").match(DEADLINE_RE);
    const dl = String(it.deadline || (m ? m[1] : "")).trim();
    if (dl) addEntry({ ...it, id: it.id || it.project_key || "", code: it.plan_code || it.std_code || it.level || "标准", deadline: dl });
  }
  return [...byKey.values()].sort((a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline));
}

function buildLookupMap(arr, fallbackObj) {
  const out = { ...fallbackObj };
  for (const item of (Array.isArray(arr) ? arr : [])) {
    if (item?.id && item?.label) out[String(item.id)] = String(item.label);
  }
  return out;
}

function evaluateComplianceProfile(taxonomyDoc, url) {
  const profiles = taxonomyDoc?.compliance_profiles && typeof taxonomyDoc.compliance_profiles === "object" ? taxonomyDoc.compliance_profiles : {};
  const morphologyMap = buildLookupMap(profiles.morphologies, DEFAULT_MORPHOLOGY_LABELS);
  const marketMap = buildLookupMap(profiles.markets, DEFAULT_MARKET_LABELS);
  const subsystemMap = buildLookupMap(profiles.subsystems, DEFAULT_SUBSYSTEM_LABELS);

  let morphology = (url.searchParams.get("morphology") || "biped_humanoid").trim() || "biped_humanoid";
  if (morphology !== "all" && morphology !== "*" && !morphologyMap[morphology]) morphology = "biped_humanoid";
  let market = (url.searchParams.get("market") || "cn").trim().toLowerCase() || "cn";
  if (market !== "all" && market !== "*" && !marketMap[market]) market = "cn";

  const rawSubs = (url.searchParams.get("subsystems") || "").trim();
  const subsystems = [];
  if (rawSubs && rawSubs !== "all" && rawSubs !== "*") {
    for (const part of rawSubs.split(",")) {
      const c = part.trim();
      if (c && subsystemMap[c] && !subsystems.includes(c)) subsystems.push(c);
    }
  }

  const rulesSource = Array.isArray(profiles.rules) && profiles.rules.length > 0 ? profiles.rules : FALLBACK_COMPLIANCE_RULES;
  const listOk = (vals, target) => !Array.isArray(vals) || !vals.length || target === "all" || target === "*" || vals.includes("*") || vals.includes("all") || vals.includes(target);
  const subOk = (vals) => !subsystems.length || !Array.isArray(vals) || !vals.length || vals.includes("*") || vals.includes("all") || vals.some((s) => subsystems.includes(s));
  const sevRank = { mandatory: 0, high: 1, recommended: 2 };

  const matchedRules = rulesSource
    .filter((r) => r && typeof r === "object" && listOk(r.morphologies, morphology) && listOk(r.markets, market) && subOk(r.subsystems))
    .sort((a, b) => ((sevRank[a.severity] ?? 9) - (sevRank[b.severity] ?? 9)) || String(a.rule_id || a.pillar_code || "").localeCompare(String(b.rule_id || b.pillar_code || "")));
  const mandatoryCount = matchedRules.filter((r) => r.severity === "mandatory").length;

  const seenDl = new Set(), urgentDeadlines = [];
  for (const rule of matchedRules) {
    for (const std of (Array.isArray(rule.matched_standards) ? rule.matched_standards : [])) {
      if (!std?.deadline || (typeof std.days_left === "number" && std.days_left < 0)) continue;
      const dKey = String(std.id || std.code || std.title || std.deadline);
      if (seenDl.has(dKey)) continue;
      seenDl.add(dKey);
      urgentDeadlines.push({
        id: String(std.id || ""), code: String(std.code || "标准"), title: String(std.title || ""),
        status: String(std.status || ""), deadline: String(std.deadline),
        days_left: typeof std.days_left === "number" ? std.days_left : 0,
        url: String(std.url || ""), rule_id: String(rule.rule_id || ""),
      });
    }
  }
  urgentDeadlines.sort((a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline));

  const morphLabel = morphologyMap[morphology] || morphology;
  const marketLabel = marketMap[market] || market;
  const subsystemLabels = subsystems.length > 0 ? subsystems.map((s) => subsystemMap[s] || s).join(" / ") : "全部核心子系统（默认全检）";
  const escMd = (v) => String(v ?? "").replace(/\|/g, "｜").replace(/\r?\n/g, " ").trim();
  const sevLbl = { mandatory: "**强制红线**", high: "高优准入", recommended: "推荐对标" };

  const mdLines = [
    "# 具身智能产品合规与标准对标底稿", "",
    `- **基准依据**：${String(taxonomyDoc?.guideline_ref || GUIDELINE_FALLBACK)}`,
    `- **生成日期**：${String(taxonomyDoc?.generated_at || new Date().toISOString()).slice(0, 10)}`,
    `- **本体构型**：${morphLabel}（\`${morphology}\`）`,
    `- **目标市场**：${marketLabel}（\`${market}\`）`,
    `- **核查子系统**：${subsystemLabels}`,
    `- **核查结论**：命中 **${matchedRules.length}** 项合规条款（其中强制红线 **${mandatoryCount}** 项，近期公示窗口 **${urgentDeadlines.length}** 项）`, "",
  ];
  if (urgentDeadlines.length > 0) {
    mdLines.push("## 一、近期标准公示与报批窗口（需优先跟进）", "", "| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 |", "| :--- | :---: | :--- | :--- | :--- |");
    for (const d of urgentDeadlines) {
      mdLines.push(`| **${escMd(d.deadline)}** | 剩 ${d.days_left} 天 | \`${escMd(d.code || "标准")}\` | ${escMd(d.status || "公示中")} | ${d.url ? `[${escMd(d.title)}](${d.url})` : escMd(d.title)} |`);
    }
    mdLines.push("");
  }
  mdLines.push(urgentDeadlines.length > 0 ? "## 二、分项合规动作与标准对标清单" : "## 一、分项合规动作与标准对标清单", "", "| 规则编号 | 等级 | 体系板块 | 合规控制点 | 工程落地动作与依据标准 |", "| :--- | :--- | :---: | :--- | :--- |");
  if (matchedRules.length === 0) {
    mdLines.push("| — | — | — | 当前筛选条件下暂无特定规则 | 建议放宽子系统筛选核查全量基线要求 |");
  } else {
    for (const r of matchedRules) {
      const refs = Array.isArray(r.standard_refs) && r.standard_refs.length
        ? r.standard_refs.slice(0, 3).join("；")
        : (Array.isArray(r.matched_standards) ? r.matched_standards.map((s) => s.code || s.title).filter(Boolean).join("；") : "—");
      mdLines.push(`| \`${escMd(r.rule_id || "—")}\` | ${sevLbl[r.severity] || escMd(r.severity)} | \`${escMd(r.pillar_code || "—")}\` | **${escMd(r.title)}** | ${escMd(`${r.action || ""}${refs ? `（依据：${refs}）` : ""}`)} |`);
    }
  }
  mdLines.push("");
  return {
    ok: true,
    query: { morphology, morphology_label: morphLabel, market, market_label: marketLabel, subsystems },
    matched_rules: matchedRules, mandatory_count: mandatoryCount, urgent_deadlines: urgentDeadlines, markdown: mdLines.join("\n"),
  };
}

async function serveProKvStream(request, env, kvKey, cors = false) {
  const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "stream" });
  if (value === null) {
    return jsonResponse(
      cors ? { ok: false, error: "Pro snapshot not yet synced" } : { error: "Pro snapshot not yet synced" },
      404, cors ? { "Access-Control-Allow-Origin": "*" } : {}, request.method
    );
  }
  const headers = {
    "Content-Type": "application/json; charset=utf-8", "Cache-Control": "private, no-store",
    "X-Radar-Data-Source": "cloudflare-kv-pro", ...(cors ? { "Access-Control-Allow-Origin": "*" } : {}),
    ...(metadata?.updatedAt ? { "X-Radar-Updated-At": String(metadata.updatedAt) } : {}), ...COMMON_SECURITY_HEADERS,
  };
  return new Response(request.method === "HEAD" ? null : value, { status: 200, headers });
}

const DIAG_ALIASES = {
  inflection: "inflection", "开始落地": "inflection", "真商业拐点": "inflection",
  engineering_gap: "engineering_gap", "卡在工程关": "engineering_gap",
  stack_shift: "stack_shift", "路线在变": "stack_shift", "底座重构预警": "stack_shift",
  hype_risk: "hype_risk", "宣传过热": "hype_risk", "伪风口预警": "hype_risk",
};
const CHAIN_ALIASES = {
  agi_to_ceiling: "agi_to_ceiling", agi: "agi_to_ceiling",
  tech_to_industry: "tech_to_industry", tech: "tech_to_industry",
  market_to_reality: "market_to_reality", market: "market_to_reality",
  standard_to_policy: "standard_to_policy", standard: "standard_to_policy", policy: "standard_to_policy",
};

function makeTokenMatcher(rawQ) {
  const tokens = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : [];
  return (obj) => {
    if (!obj || typeof obj !== "object") return false;
    if (!tokens.length) return true;
    const hay = JSON.stringify(obj).toLowerCase();
    return tokens.every((t) => hay.includes(t));
  };
}

async function handleApiV1(request, env, url, pathname) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" });
  }
  if (!(await authenticateProRequest(request, env))) {
    return jsonResponse({ ok: false, error: "Pro authentication required", upgrade_url: PRO_UPGRADE_URL }, 401, { "Access-Control-Allow-Origin": "*" }, request.method);
  }
  if (API_V1_PRO_ROUTES[pathname]) return serveProKvStream(request, env, API_V1_PRO_ROUTES[pathname], true);

  if (pathname === "/api/v1/pulse") {
    const [boot, meta] = await Promise.all([readSnapshotJson(env, url, "bootstrap.json", 60), readSnapshotJson(env, url, "meta.json", 60)]);
    const counts = {
      ...(boot?.counts || {}),
      ...(meta?.total_projects !== undefined ? { total_projects: meta.total_projects } : {}),
      ...(meta?.total_items !== undefined ? { total_items: meta.total_items } : {}),
      ...(meta?.tracks ? { tracks: meta.tracks } : {}),
      ...(meta?.digests_count ? { digests_count: meta.digests_count } : {}),
    };
    const topSignals = (Array.isArray(boot?.items) ? boot.items : [])
      .filter((it) => it && typeof it === "object" && it.media_type !== "video")
      .slice(0, 10)
      .map((it) => ({
        id: String(it.id || it.project_key || ""), title: String(it.title || ""), code: String(it.std_code || it.plan_code || ""),
        track: String(it.track || ""), tracks: Array.isArray(it.tracks) ? it.tracks : [], status: String(it.status || ""),
        org: String(it.org || it.source_name || ""), published_at: String(it.published_at || it.first_seen || ""),
        summary: String(it.summary || ""), url: String(it.url || ""),
      }));
    return publicApiJsonResponse(request, {
      ok: true, generated_at: String(boot?.generated_at || meta?.generated_at || ""),
      hourly_pulse: boot?.hourly_pulse || meta?.hourly_pulse || null, tab_rollups: boot?.tab_rollups || null,
      counts, standards_summary: boot?.standards_summary || { total: 0, open_deadlines_count: 0, stage_counts: {} },
      cover: boot?.frontpage?.cover || null,
      open_deadlines: Array.isArray(boot?.frontpage?.deadlines) ? boot.frontpage.deadlines : [],
      top_signals: topSignals,
    });
  }

  if (pathname === "/api/v1/standards") {
    let doc = await readSnapshotJson(env, url, "standards.json", 60);
    if (!doc) {
      const radar = await readSnapshotJson(env, url, "radar.json", 60);
      const fb = Array.isArray(radar?.items) ? radar.items.filter((it) => it && typeof it === "object" && it.track === "standard") : [];
      doc = {
        generated_at: String(radar?.generated_at || ""), total: fb.length,
        stage_counts: radar?.standards_summary?.stage_counts || {}, level_breakdown: radar?.standards_summary?.level_breakdown || [],
        deadlines: radar?.standards_summary?.sample_deadlines || [], top_orgs: radar?.standards_summary?.top_orgs_preview || [],
        top_committees: radar?.standards_summary?.top_committees_preview || [], items: fb,
      };
    }
    const rawItems = Array.isArray(doc?.items) ? doc.items : (Array.isArray(doc?.standards) ? doc.standards : []);
    const rawStage = (url.searchParams.get("stage") || "").trim();
    const rawOrg = (url.searchParams.get("org") || "").trim();
    const rawQ = (url.searchParams.get("q") || "").trim();
    let items = rawItems;
    if (rawStage && rawStage.toLowerCase() !== "all" && rawStage !== "全部") {
      const sl = rawStage.toLowerCase();
      items = items.filter((it) => String(it?.status || "").trim().toLowerCase() === sl);
    }
    if (rawOrg && rawOrg.toLowerCase() !== "all" && rawOrg !== "全部") {
      const ol = rawOrg.toLowerCase();
      items = items.filter((it) => {
        if (String(it?.org || "").toLowerCase().includes(ol)) return true;
        const dOrgs = Array.isArray(it?.drafting_orgs) && it.drafting_orgs.length ? it.drafting_orgs : (it?.drafting_orgs_preview || []);
        return dOrgs.some((o) => String(o || "").toLowerCase().includes(ol));
      });
    }
    if (rawQ) {
      const tokens = rawQ.toLowerCase().split(/\s+/).filter(Boolean);
      items = items.filter((it) => {
        const hay = [it?.title, it?.std_code, it?.plan_code, it?.status, it?.level, it?.org, it?.summary, ...(Array.isArray(it?.drafting_orgs) ? it.drafting_orgs : [])].join(" ").toLowerCase();
        return tokens.every((tok) => hay.includes(tok));
      });
    }
    return publicApiJsonResponse(request, {
      ok: true, generated_at: String(doc?.generated_at || ""), query: { stage: rawStage, org: rawOrg, q: rawQ },
      total: Number(doc?.total ?? rawItems.length), count: items.length,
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
      if (!Number.isFinite(maxDays) || maxDays < 0) return publicApiJsonResponse(request, { ok: false, error: "max_days must be a non-negative number" }, 400);
    }
    const [boot, radar] = await Promise.all([readSnapshotJson(env, url, "bootstrap.json", 60), readSnapshotJson(env, url, "radar.json", 60)]);
    let deadlines = extractDeadlinesFromSnapshots(boot, radar);
    if (maxDays !== null) deadlines = deadlines.filter((d) => d.days_left <= maxDays);
    return publicApiJsonResponse(request, { ok: true, generated_at: String(radar?.generated_at || boot?.generated_at || ""), count: deadlines.length, deadlines });
  }

  if (pathname === "/api/v1/theses") {
    const doc = (await readSnapshotJson(env, url, "theses.json", 60)) || (await readSnapshotJson(env, url, "digests.json", 60));
    let theses = Array.isArray(doc?.theses) ? doc.theses : [];
    const lens = (url.searchParams.get("lens") || "").trim().toLowerCase();
    if (lens && lens !== "all" && lens !== "全部") {
      theses = theses.filter((t) => [t?.lens, t?.chain_id].some((v) => String(v || "").trim().toLowerCase() === lens) || String(t?.lens_label || "").toLowerCase().includes(lens));
    }
    const cat = (url.searchParams.get("category") || "").trim();
    if (cat && cat.toLowerCase() !== "all" && cat !== "全部") {
      const cl = cat.toLowerCase();
      theses = theses.filter((t) => String(t?.category || "").trim().toLowerCase() === cl);
    }
    const q = (url.searchParams.get("q") || "").trim().toLowerCase();
    if (q) theses = theses.filter((t) => t && typeof t === "object" && JSON.stringify(t).toLowerCase().includes(q));
    return publicApiJsonResponse(request, { ok: true, updated_at: String(doc?.updated_at || doc?.generated_at || ""), count: theses.length, theses });
  }

  if (pathname === "/api/v1/taxonomy") {
    const pillarParam = (url.searchParams.get("pillar") || "").trim().toUpperCase();
    let wanted = null;
    if (pillarParam && pillarParam !== "ALL") {
      if (!/^[A-F](?:,[A-F])*$/.test(pillarParam)) return publicApiJsonResponse(request, { ok: false, error: "Invalid pillar parameter (expected A..F)" }, 400);
      wanted = new Set(pillarParam.split(","));
    }
    const tax = await readSnapshotJson(env, url, "taxonomy.json", 60);
    let pillars = Array.isArray(tax?.pillars) ? tax.pillars : [];
    if (wanted) pillars = pillars.filter((p) => wanted.has(String(p?.code || "").toUpperCase()));
    return publicApiJsonResponse(request, {
      ok: true, generated_at: String(tax?.generated_at || ""),
      guideline_ref: String(tax?.guideline_ref || GUIDELINE_FALLBACK),
      summary: tax?.summary && typeof tax.summary === "object" ? tax.summary : {}, pillars,
    });
  }

  if (pathname === "/api/v1/compliance") {
    return publicApiJsonResponse(request, evaluateComplianceProfile(await readSnapshotJson(env, url, "taxonomy.json", 60), url));
  }

  if (pathname === "/api/v1/framework") {
    const rawDiag = (url.searchParams.get("diagnosis") || "").trim();
    let wantedDiag = null;
    if (rawDiag && rawDiag.toLowerCase() !== "all" && rawDiag !== "全部") {
      wantedDiag = DIAG_ALIASES[rawDiag] || DIAG_ALIASES[rawDiag.toLowerCase()] || null;
      if (!wantedDiag) return publicApiJsonResponse(request, { ok: false, error: "Invalid diagnosis parameter (expected inflection, engineering_gap, stack_shift, or hype_risk)" }, 400);
    }
    const rawChain = (url.searchParams.get("chain") || "").trim();
    let wantedChain = null;
    if (rawChain && rawChain.toLowerCase() !== "all" && rawChain !== "全部") {
      wantedChain = CHAIN_ALIASES[rawChain.toLowerCase()] || null;
      if (!wantedChain) return publicApiJsonResponse(request, { ok: false, error: "Invalid chain parameter (expected agi_to_ceiling, tech_to_industry, market_to_reality, or standard_to_policy)" }, 400);
    }
    const rawQ = (url.searchParams.get("q") || "").trim();
    const matches = makeTokenMatcher(rawQ);
    const fw = await readSnapshotJson(env, url, "framework.json", 60);
    const allMatrix = Array.isArray(fw?.cross_matrix) ? fw.cross_matrix : [];
    const diagnosisBreakdown = { inflection: 0, engineering_gap: 0, stack_shift: 0, hype_risk: 0 };
    for (const row of allMatrix) {
      const code = DIAG_ALIASES[row?.diagnosis_code] || DIAG_ALIASES[row?.diagnosis];
      if (code && code in diagnosisBreakdown) diagnosisBreakdown[code] += 1;
    }
    let chains = Array.isArray(fw?.chains) ? fw.chains : [];
    let crossMatrix = allMatrix;
    let caseDecodings = Array.isArray(fw?.case_decodings) ? fw.case_decodings : [];
    let policyViaStandards = Array.isArray(fw?.policy_via_standards) ? fw.policy_via_standards : [];
    if (wantedDiag) crossMatrix = crossMatrix.filter((r) => (DIAG_ALIASES[r?.diagnosis_code] || DIAG_ALIASES[r?.diagnosis] || "") === wantedDiag);
    if (wantedChain) {
      chains = chains.filter((c) => String(c?.id || "") === wantedChain);
      caseDecodings = caseDecodings.filter((c) => String(c?.primary_chain || "") === wantedChain);
      if (wantedChain !== "standard_to_policy") policyViaStandards = [];
    }
    if (rawQ) {
      crossMatrix = crossMatrix.filter(matches);
      caseDecodings = caseDecodings.filter(matches);
      policyViaStandards = policyViaStandards.filter(matches);
    }
    return publicApiJsonResponse(request, {
      ok: true, version: Number(fw?.version || 1),
      generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""),
      thesis_statement: String(fw?.thesis_statement || "不能只看单一标准或展厅演示，需要把 AI 大模型进展、工程量产指标、实际交付与融资流向、政策与标准规则放在一起交叉核对。"),
      query: { diagnosis: wantedDiag || rawDiag, chain: wantedChain || rawChain, q: rawQ },
      summary: fw?.summary && typeof fw.summary === "object" ? fw.summary : {},
      count: crossMatrix.length,
      counts: { chains: chains.length, cross_matrix: crossMatrix.length, case_decodings: caseDecodings.length, policy_via_standards: policyViaStandards.length },
      diagnosis_breakdown: diagnosisBreakdown, chains, cross_matrix: crossMatrix, case_decodings: caseDecodings, policy_via_standards: policyViaStandards,
    });
  }

  if (pathname === "/api/v1/market" || pathname === "/api/v1/ledgers") {
    const isLedgers = pathname === "/api/v1/ledgers";
    const sectionMap = isLedgers
      ? { "": "all", all: "all", pillars: "pillars", chains: "pillars", cross_verification: "cross_matrix", cross: "cross_matrix", cross_matrix: "cross_matrix", agi_spillover: "agi_spillover", agi: "agi_spillover", shipments_ledger: "shipments", shipments: "shipments", funding_ledger: "funding", funding: "funding", policy_signals: "policy_via_standards", policy: "policy_via_standards", policy_via_standards: "policy_via_standards" }
      : { "": "all", all: "all", shipments: "shipments", shipment: "shipments", funding: "funding", agi: "agi", agi_spillover: "agi" };
    const rawSec = (url.searchParams.get("section") || "").trim().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(sectionMap, rawSec)) {
      return publicApiJsonResponse(request, { ok: false, error: isLedgers ? "Invalid section parameter (expected all, pillars, cross_matrix, agi_spillover, shipments, funding, or policy_via_standards)" : "Invalid section parameter (expected shipments, funding, agi, or all)" }, 400);
    }
    const normSec = sectionMap[rawSec];
    const rawQ = (url.searchParams.get("q") || "").trim();
    const matches = makeTokenMatcher(rawQ);
    const fw = await readSnapshotJson(env, url, "framework.json", 60);
    const ledgers = fw?.market_ledgers && typeof fw.market_ledgers === "object" ? fw.market_ledgers : {};
    const rf = ledgers.funding && typeof ledgers.funding === "object" ? ledgers.funding : {};
    const pick = (arr, secName) => (normSec === "all" || normSec === secName) ? (Array.isArray(arr) ? arr : []).filter(matches) : [];

    const shipments = pick(ledgers.shipments, "shipments");
    const rotationSummary = pick(rf.rotation_summary, "funding");
    const deals = pick(rf.deals, "funding");
    if (!isLedgers) {
      const liveFundingSignals = pick(rf.live_funding_signals, "funding");
      const agiSpillover = pick(ledgers.agi_spillover, "agi");
      const liveTechSignals = pick(ledgers.live_tech_signals, "agi");
      return publicApiJsonResponse(request, {
        ok: true, generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""),
        section: normSec, query: { section: normSec, q: rawQ },
        counts: { shipments: shipments.length, funding_layers: rotationSummary.length, funding_deals: deals.length, agi_spillover: agiSpillover.length },
        shipments, funding: { rotation_summary: rotationSummary, deals, live_funding_signals: liveFundingSignals },
        agi_spillover: agiSpillover, live_tech_signals: liveTechSignals,
      });
    }
    const chains = pick(fw?.chains, "pillars");
    const crossMatrix = pick(fw?.cross_matrix, "cross_matrix");
    const agiSpillover = pick(ledgers.agi_spillover, "agi_spillover");
    const policyViaStandards = pick(fw?.policy_via_standards, "policy_via_standards");
    return publicApiJsonResponse(request, {
      ok: true, canonical_source: "framework.json", version: Number(fw?.version || 1),
      generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""),
      thesis_statement: String(fw?.thesis_statement || ""), section: normSec, query: { section: normSec, q: rawQ },
      counts: { chains: chains.length, cross_matrix: crossMatrix.length, shipments: shipments.length, funding_deals: deals.length, agi_spillover: agiSpillover.length, policy_via_standards: policyViaStandards.length },
      chains, cross_matrix: crossMatrix, shipments, funding: { rotation_summary: rotationSummary, deals },
      agi_spillover: agiSpillover, policy_via_standards: policyViaStandards,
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
    const k = part.slice(0, eq).trim(), v = part.slice(eq + 1).trim();
    if (k === "t" && /^\d+$/.test(v)) timestampRaw = v;
    else if (k === "v1" && /^[0-9a-f]{64}$/i.test(v)) v1Sigs.push(v.toLowerCase());
  }
  return (timestampRaw && v1Sigs.length > 0) ? { timestamp: Number(timestampRaw), timestampRaw, v1Sigs } : null;
}

async function mintProSubscriptionKey(env, { plan, source, sessionId, claimId, doneKey, email = "", extraRecord = {} }) {
  const normalizedPlan = plan === "team_enterprise" ? "team_enterprise" : "pro_annual";
  const seats = normalizedPlan === "team_enterprise" ? 10 : 1;
  const rawKey = `rbt_live_${randomHex(16)}`;
  const keyHash = await sha256Hex(rawKey);
  const now = new Date(), createdAt = now.toISOString();
  const expiresAt = new Date(now.getTime() + PRO_LICENSE_DAYS * 86400 * 1000).toISOString();

  await Promise.all([
    env.RADAR_KV.put(`pro_key:${keyHash}`, JSON.stringify({ active: true, plan: normalizedPlan, seats, created_at: createdAt, expires_at: expiresAt, source, session_id: sessionId, email: String(email || "").slice(0, 160), ...extraRecord })),
    env.RADAR_KV.put(`billing_claim:${claimId}`, JSON.stringify({ raw_key: rawKey, key_hash: keyHash, plan: normalizedPlan, seats, expires_at: expiresAt, claimed: false, created_at: createdAt }), { expirationTtl: CLAIM_TTL_SECONDS }),
    env.RADAR_KV.put(doneKey, JSON.stringify({ key_hash: keyHash, claim_id: claimId, plan: normalizedPlan, seats, expires_at: expiresAt, processed_at: createdAt }), { expirationTtl: WEBHOOK_DONE_TTL_SECONDS }),
  ]);
  console.log(JSON.stringify({ event: "pro_key_minted", source, plan: normalizedPlan, seats, hashPrefix: keyHash.slice(0, 8), claim_id: claimId, expires_at: expiresAt }));
  return { keyHash, plan: normalizedPlan, seats, expiresAt };
}

async function handleBilling(request, env, url, pathname) {
  if (pathname === "/api/billing/plans") {
    if (request.method !== "GET" && request.method !== "HEAD") return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
    const checkoutMode = env.STRIPE_SECRET_KEY ? "stripe" : ((env.PAYMENT_LINK_PRO || env.PAYMENT_LINK_TEAM) ? "payment_link" : "concierge");
    return jsonResponse({
      ok: true, checkout_mode: checkoutMode,
      capabilities: {
        stripe_checkout: Boolean(env.STRIPE_SECRET_KEY), payment_link_pro: Boolean(env.PAYMENT_LINK_PRO),
        payment_link_team: Boolean(env.PAYMENT_LINK_TEAM), stripe_webhook: Boolean(env.STRIPE_WEBHOOK_SECRET),
        lemonsqueezy_webhook: Boolean(env.LEMONSQUEEZY_WEBHOOK_SECRET), instant_key_activation: true,
      },
      tiers: BILLING_TIERS,
    }, 200, { "Access-Control-Allow-Origin": "*" }, request.method);
  }

  if (pathname === "/api/billing/checkout") {
    if (request.method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    const body = await request.json().catch(() => null);
    const plan = String(body?.plan || "").trim();
    if (plan !== "pro_annual" && plan !== "team_enterprise") return jsonResponse({ ok: false, error: "Invalid plan (expected pro_annual or team_enterprise)" }, 400, { "Access-Control-Allow-Origin": "*" });
    const email = String(body?.email || "").trim().slice(0, 160);
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return jsonResponse({ ok: false, error: "Invalid email format" }, 400, { "Access-Control-Allow-Origin": "*" });

    if (env.STRIPE_SECRET_KEY) {
      const configuredPrice = plan === "team_enterprise" ? env.STRIPE_PRICE_TEAM : env.STRIPE_PRICE_PRO;
      const useUsd = String(body?.currency || "").trim().toLowerCase() === "usd";
      const form = new URLSearchParams({
        mode: env.STRIPE_CHECKOUT_MODE || "payment",
        success_url: `${url.origin}/?claim_session={CHECKOUT_SESSION_ID}`,
        cancel_url: `${url.origin}/?subscribe=1`,
        "metadata[plan]": plan,
        "metadata[seats]": plan === "team_enterprise" ? "10" : "1",
        client_reference_id: plan,
        "line_items[0][quantity]": "1",
      });
      if (email) form.set("customer_email", email);
      if (configuredPrice) {
        form.set("line_items[0][price]", String(configuredPrice));
      } else {
        form.set("line_items[0][price_data][currency]", useUsd ? "usd" : "cny");
        form.set("line_items[0][price_data][unit_amount]", String(plan === "team_enterprise" ? (useUsd ? 42900 : 299900) : (useUsd ? 4500 : 29900)));
        form.set("line_items[0][price_data][product_data][name]", plan === "team_enterprise" ? "具身智能与机器人动态 · 机构研报与团队版（年付 10 席位）" : "具身智能与机器人动态 · 深度研报个人订阅（年付 1 席位）");
      }
      const stripeResp = await fetch("https://api.stripe.com/v1/checkout/sessions", {
        method: "POST", headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, "Content-Type": "application/x-www-form-urlencoded" }, body: form.toString(),
      });
      const stripeData = await stripeResp.json().catch(() => null);
      if (!stripeResp.ok || !stripeData?.url) return jsonResponse({ ok: false, error: stripeData?.error?.message || "Stripe checkout session creation failed" }, 502, { "Access-Control-Allow-Origin": "*" });
      return jsonResponse({ ok: true, mode: "redirect", plan, session_id: String(stripeData.id || ""), checkout_url: String(stripeData.url) }, 200, { "Access-Control-Allow-Origin": "*" });
    }

    const paymentLink = plan === "team_enterprise" ? env.PAYMENT_LINK_TEAM : env.PAYMENT_LINK_PRO;
    if (paymentLink) {
      let checkoutUrl = String(paymentLink).trim();
      if (email) {
        try {
          const linkUrl = new URL(checkoutUrl);
          if (!linkUrl.searchParams.has("prefilled_email")) linkUrl.searchParams.set("prefilled_email", email);
          checkoutUrl = linkUrl.toString();
        } catch { /* preserve raw link */ }
      }
      return jsonResponse({ ok: true, mode: "redirect", plan, checkout_url: checkoutUrl }, 200, { "Access-Control-Allow-Origin": "*" });
    }

    const orderRef = `ord_${Date.now()}_${randomHex(4)}`;
    const seats = plan === "team_enterprise" ? 10 : 1, amountCny = plan === "team_enterprise" ? 2999 : 299;
    await env.RADAR_KV.put(`order_intent:${orderRef}`, JSON.stringify({ order_ref: orderRef, plan, seats, amount_cny: amountCny, email, created_at: new Date().toISOString(), status: "pending_concierge" }), { expirationTtl: ORDER_INTENT_TTL_SECONDS });
    return jsonResponse({ ok: true, mode: "concierge", order_ref: orderRef, plan, seats, amount_cny: amountCny, message: "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。" }, 200, { "Access-Control-Allow-Origin": "*" });
  }

  if (pathname === "/api/billing/claim") {
    if (request.method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    const body = await request.json().catch(() => null);
    const sessionId = String(body?.session_id || "").trim();
    if (!/^(?:cs|ls)_[A-Za-z0-9_-]{3,128}$/.test(sessionId)) return jsonResponse({ ok: false, error: "订单凭证编号格式无效" }, 400);
    const claimKey = `billing_claim:${sessionId}`;
    const claim = await kvGetJson(env, claimKey, 0);
    if (!claim) return jsonResponse({ ok: false, error: "未找到待认领的订单凭证，若刚完成支付请稍候重试。" }, 404);
    if (claim.claimed === true || !claim.raw_key) return jsonResponse({ ok: false, error: "该订单订阅码已认领展示过一次，明文订阅码仅支持单次提取。" }, 409);

    const rawKey = String(claim.raw_key), keyHash = String(claim.key_hash || (await sha256Hex(rawKey)));
    const plan = String(claim.plan || "pro_annual"), seats = Number(claim.seats || (plan === "team_enterprise" ? 10 : 1)), expiresAt = String(claim.expires_at || "");
    await env.RADAR_KV.put(claimKey, JSON.stringify({ key_hash: keyHash, plan, seats, expires_at: expiresAt, claimed: true, claimed_at: new Date().toISOString() }), { expirationTtl: CLAIM_TTL_SECONDS });
    const signingSecret = getSessionSigningSecret(env);
    const extraHeaders = (signingSecret && /^[0-9a-f]{64}$/.test(keyHash)) ? { "Set-Cookie": await buildProSessionCookie(keyHash, signingSecret) } : {};
    return jsonResponse({ ok: true, pro: true, key: rawKey, plan, seats, expires_at: expiresAt }, 200, extraHeaders);
  }

  return jsonResponse({ ok: false, error: "Unknown billing endpoint" }, 404);
}

async function handleWebhooks(request, env, pathname) {
  if (request.method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });

  if (pathname === "/api/webhooks/stripe") {
    const secret = env.STRIPE_WEBHOOK_SECRET || "";
    if (!secret) return jsonResponse({ ok: false, error: "Stripe webhook secret not configured" }, 503);
    const rawBody = await request.text();
    const parsedSig = parseStripeSignature(request.headers.get("Stripe-Signature") || "");
    if (!parsedSig) return jsonResponse({ ok: false, error: "Malformed Stripe-Signature header" }, 401);
    if (Math.abs(Math.floor(Date.now() / 1000) - parsedSig.timestamp) > STRIPE_TOLERANCE_SECONDS) return jsonResponse({ ok: false, error: "Stripe signature timestamp out of tolerance" }, 401);

    const expectedSig = await hmacSignHex(secret, `${parsedSig.timestampRaw}.${rawBody}`);
    let sigValid = false;
    for (const cand of parsedSig.v1Sigs) {
      if (await timingSafeStrEqual(cand, expectedSig)) { sigValid = true; break; }
    }
    if (!sigValid) return jsonResponse({ ok: false, error: "Invalid Stripe signature" }, 401);

    let event;
    try { event = JSON.parse(rawBody); } catch { return jsonResponse({ ok: false, error: "Invalid JSON payload" }, 400); }
    if (event?.type !== "checkout.session.completed") return jsonResponse({ ok: true, ignored: true, type: String(event?.type || "") }, 200);

    const session = event?.data?.object, sessionId = String(session?.id || "").trim();
    if (!/^cs_[A-Za-z0-9_-]{3,128}$/.test(sessionId)) return jsonResponse({ ok: false, error: "Invalid Stripe checkout session id" }, 400);
    if (session?.payment_status === "unpaid") return jsonResponse({ ok: true, pending_payment: true, session_id: sessionId }, 200);

    const doneKey = `webhook_done:stripe:${sessionId}`;
    const existing = await kvGetJson(env, doneKey, 0);
    if (existing) return jsonResponse({ ok: true, idempotent: true, session_id: sessionId, key_hash: existing.key_hash, plan: existing.plan, expires_at: existing.expires_at }, 200);

    const minted = await mintProSubscriptionKey(env, {
      plan: String(session?.metadata?.plan || session?.client_reference_id || "pro_annual").trim(),
      source: "stripe", sessionId, claimId: sessionId, doneKey,
      email: String(session?.customer_details?.email || session?.customer_email || ""),
    });
    return jsonResponse({ ok: true, minted: true, session_id: sessionId, key_hash: minted.keyHash, plan: minted.plan, seats: minted.seats, expires_at: minted.expiresAt }, 200);
  }

  if (pathname === "/api/webhooks/lemonsqueezy") {
    const secret = env.LEMONSQUEEZY_WEBHOOK_SECRET || "";
    if (!secret) return jsonResponse({ ok: false, error: "LemonSqueezy webhook secret not configured" }, 503);
    const rawBody = await request.text();
    const providedSig = (request.headers.get("X-Signature") || "").trim().toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(providedSig)) return jsonResponse({ ok: false, error: "Malformed X-Signature header" }, 401);
    if (!(await timingSafeStrEqual(providedSig, await hmacSignHex(secret, rawBody)))) return jsonResponse({ ok: false, error: "Invalid LemonSqueezy signature" }, 401);

    let payload;
    try { payload = JSON.parse(rawBody); } catch { return jsonResponse({ ok: false, error: "Invalid JSON payload" }, 400); }
    const eventName = String(payload?.meta?.event_name || request.headers.get("X-Event-Name") || "").trim();
    if (eventName !== "order_created") return jsonResponse({ ok: true, ignored: true, event_name: eventName }, 200);

    const rawOrderId = String(payload?.data?.id || "").trim();
    if (!/^[A-Za-z0-9_-]{1,120}$/.test(rawOrderId)) return jsonResponse({ ok: false, error: "Invalid LemonSqueezy order id" }, 400);
    const claimId = rawOrderId.startsWith("ls_") ? rawOrderId : `ls_${rawOrderId}`;
    const doneKey = `webhook_done:lemonsqueezy:${rawOrderId}`;
    const existing = await kvGetJson(env, doneKey, 0);
    if (existing) return jsonResponse({ ok: true, idempotent: true, order_id: rawOrderId, claim_session_id: claimId, key_hash: existing.key_hash, plan: existing.plan, expires_at: existing.expires_at }, 200);

    const customPlan = String(payload?.meta?.custom_data?.plan || "").trim();
    const variantName = String(payload?.data?.attributes?.first_order_item?.variant_name || "").toLowerCase();
    const plan = customPlan === "team_enterprise" || /team|enterprise|机构/.test(variantName) ? "team_enterprise" : "pro_annual";
    const minted = await mintProSubscriptionKey(env, {
      plan, source: "lemonsqueezy", sessionId: claimId, claimId, doneKey,
      email: String(payload?.data?.attributes?.user_email || ""), extraRecord: { order_id: rawOrderId },
    });
    return jsonResponse({ ok: true, minted: true, order_id: rawOrderId, claim_session_id: claimId, key_hash: minted.keyHash, plan: minted.plan, seats: minted.seats, expires_at: minted.expiresAt }, 200);
  }

  return jsonResponse({ ok: false, error: "Unknown webhook endpoint" }, 404);
}

export default {
  async scheduled(controller, env, ctx) {
    let dispatched = false, dispatchStatus = 0;
    if (env.GH_DISPATCH_TOKEN) {
      try {
        const res = await fetch("https://api.github.com/repos/elizen/embodied-standard-radar/actions/workflows/sync-data.yml/dispatches", {
          method: "POST",
          headers: { Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, Accept: "application/vnd.github+json", "Content-Type": "application/json", "User-Agent": "robotics-radar-worker" },
          body: JSON.stringify({ ref: "main", inputs: { enrich_details: "false" } }),
        });
        dispatchStatus = res.status;
        dispatched = res.ok;
      } catch (err) { console.error(JSON.stringify({ event: "cron_dispatch_error", error: String(err) })); }
    }
    try {
      const warmUrl = new URL("https://robotics.elizen.me/");
      await handleRootHtml(new Request(warmUrl.toString(), { method: "GET" }), env, ctx, warmUrl);
    } catch (err) { console.error(JSON.stringify({ event: "cron_warm_error", error: String(err) })); }
    console.log(JSON.stringify({ event: "cron_tick", cron: controller?.cron || "", dispatched, dispatch_status: dispatchStatus }));
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url), pathname = url.pathname;
    try {
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: {
            ...COMMON_SECURITY_HEADERS, "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Authorization, Content-Type, If-None-Match, Stripe-Signature, X-Signature",
            "Access-Control-Max-Age": "86400",
          },
        });
      }

      if (pathname === "/") return handleRootHtml(request, env, ctx, url);

      const rootName = pathname.startsWith("/") ? pathname.slice(1) : "";
      if (Object.prototype.hasOwnProperty.call(ROOT_ARTIFACT_CONTENT_TYPES, rootName)) {
        return serveKvCachedResource(request, env, ctx, url, { kvKey: rootName, cachePath: `/${rootName}`, contentType: ROOT_ARTIFACT_CONTENT_TYPES[rootName] });
      }

      const thumbMatch = pathname.match(THUMB_RE);
      if (thumbMatch) {
        const vid = thumbMatch[1], wantMax = url.searchParams.get("q") === "max";
        const cands = wantMax
          ? [`https://i.ytimg.com/vi/${vid}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`]
          : [`https://i.ytimg.com/vi/${vid}/mqdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`];
        return serveBinaryProxy(request, ctx, `${url.origin}/thumb/${vid}.jpg${wantMax ? "?q=max" : ""}`, cands, "", THUMB_CACHE_CONTROL, 2592000, "Thumbnail unavailable");
      }

      if (pathname.startsWith("/fonts/")) {
        if (!FONT_RE.test(pathname)) return notFoundResponse();
        return serveBinaryProxy(request, ctx, `${url.origin}${pathname}`, [`https://fonts.gstatic.com${pathname.slice("/fonts".length)}`], "font/woff2", FONT_CACHE_CONTROL, 31536000, "Font unavailable");
      }

      if (pathname.startsWith("/data/_sync/")) {
        if (request.method !== "PUT") return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "PUT, OPTIONS" });
        if (!(await verifyAdminBearer(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) return jsonResponse({ error: "Unauthorized" }, 401);
        const filename = pathname.slice("/data/_sync/".length);
        if (!SYNC_FILES.has(filename)) return jsonResponse({ error: "Unsupported snapshot file" }, 400);
        const contentLen = request.headers.get("Content-Length");
        if (contentLen && Number(contentLen) > MAX_PAYLOAD_BYTES) return jsonResponse({ error: "Payload too large" }, 413);
        const buf = await request.arrayBuffer();
        if (buf.byteLength === 0 || buf.byteLength > MAX_PAYLOAD_BYTES) return jsonResponse({ error: "Invalid payload size" }, 400);
        const payloadErr = validateSyncPayload(filename, new Uint8Array(buf));
        if (payloadErr) return jsonResponse({ error: payloadErr }, 400);

        const updatedAt = new Date().toISOString();
        await env.RADAR_KV.put(filename, buf, { metadata: { updatedAt, bytes: buf.byteLength } });
        const cache = caches.default;
        const ram = getRamCache(env);
        if (Object.prototype.hasOwnProperty.call(ROOT_ARTIFACT_CONTENT_TYPES, filename)) {
          ram.delete(`/${filename}`);
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/${filename}`, { method: "GET" })));
        }
        if (PUBLIC_FILES.has(filename)) {
          ram.delete(`/data/${filename}`);
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/data/${filename}`, { method: "GET" })));
        }
        if (filename === "bootstrap.json" || filename === "meta.json") {
          ram.delete("/");
          scheduleBackground(ctx, cache.delete(new Request(`${url.origin}/`, { method: "GET" })));
        }
        console.log(JSON.stringify({ event: "sync_updated", file: filename, bytes: buf.byteLength, updatedAt }));
        return jsonResponse({ ok: true, file: filename, bytes: buf.byteLength, updated_at: updatedAt });
      }

      if (pathname === "/api/_admin/keys" || pathname.startsWith("/api/_admin/keys/")) {
        if (!(await verifyAdminBearer(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) return jsonResponse({ error: "Unauthorized" }, 401);
        if (request.method === "PUT" && pathname === "/api/_admin/keys") {
          const body = await request.json().catch(() => null);
          if (!body || !/^[0-9a-f]{64}$/.test(String(body.hash || ""))) return jsonResponse({ error: "Invalid key hash" }, 400);
          const rec = {
            active: body.active !== false, plan: String(body.plan || "pro_annual"), seats: Number(body.seats || 1),
            note: String(body.note || "").slice(0, 120), created_at: String(body.created_at || new Date().toISOString()), expires_at: String(body.expires_at || ""),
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

      if (pathname === "/api/auth/activate") {
        if (request.method !== "POST") return jsonResponse({ error: "Method not allowed" }, 405);
        const body = await request.json().catch(() => null);
        const plainKey = String(body?.key || "").trim();
        if (!plainKey || plainKey.length < 12 || plainKey.length > 128) return jsonResponse({ ok: false, error: "订阅码格式无效" }, 400);
        const keyHash = await sha256Hex(plainKey);
        const record = await lookupActiveProKey(env, keyHash);
        if (!record) return jsonResponse({ ok: false, error: "订阅码无效或已过期" }, 401);
        const signingSecret = getSessionSigningSecret(env);
        return jsonResponse(
          { ok: true, pro: true, plan: record.plan || "pro_annual", seats: record.seats || 1, expires_at: record.expires_at || "" },
          200, signingSecret ? { "Set-Cookie": await buildProSessionCookie(keyHash, signingSecret) } : {}
        );
      }

      if (pathname === "/api/auth/session") {
        if (request.method !== "GET") return jsonResponse({ error: "Method not allowed" }, 405);
        const auth = await authenticateProRequest(request, env);
        return auth
          ? jsonResponse({ pro: true, plan: auth.record.plan || "pro_annual", seats: auth.record.seats || 1, expires_at: auth.record.expires_at || "" }, 200)
          : jsonResponse({ pro: false }, 200);
      }

      if (pathname === "/api/auth/logout") {
        if (request.method !== "POST") return jsonResponse({ error: "Method not allowed" }, 405);
        return jsonResponse({ ok: true, pro: false }, 200, { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` });
      }

      if (PRO_ROUTES[pathname]) {
        if (request.method !== "GET" && request.method !== "HEAD") return jsonResponse({ error: "Method not allowed" }, 405);
        if (!(await authenticateProRequest(request, env))) return jsonResponse({ error: "Pro subscription required" }, 401);
        return serveProKvStream(request, env, PRO_ROUTES[pathname], false);
      }

      if (pathname === "/api/leads/subscribe") {
        if (request.method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS", "Access-Control-Allow-Origin": "*" });
        const body = await request.json().catch(() => null);
        const email = String(body?.email || "").trim().toLowerCase();
        if (!email || email.length > 160 || !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(email)) return jsonResponse({ ok: false, error: "请输入有效的邮箱地址" }, 400, { "Access-Control-Allow-Origin": "*" });
        const emailHash = await sha256Hex(email), leadKey = `lead:${emailHash}`;
        const existing = await kvGetJson(env, leadKey, 0), nowIso = new Date().toISOString();
        await env.RADAR_KV.put(leadKey, JSON.stringify({
          email, email_hash: emailHash, source: String(body?.source || "weekly_summary").trim().slice(0, 64),
          created_at: existing?.created_at || nowIso, updated_at: nowIso, active: true,
        }));
        return jsonResponse({ ok: true, already_subscribed: Boolean(existing), message: "已登记邮箱，每周日免费发送一期重点汇总。" }, 200, { "Access-Control-Allow-Origin": "*" });
      }

      if (pathname.startsWith("/api/v1/")) return handleApiV1(request, env, url, pathname);
      if (pathname.startsWith("/api/billing/")) return handleBilling(request, env, url, pathname);
      if (pathname.startsWith("/api/webhooks/")) return handleWebhooks(request, env, pathname);

      if (pathname.startsWith("/data/")) {
        const filename = pathname.slice("/data/".length);
        if (!PUBLIC_FILES.has(filename) && (request.method === "GET" || request.method === "HEAD")) return notFoundResponse();
        return serveKvCachedResource(request, env, ctx, url, {
          kvKey: filename, cachePath: `/data/${filename}`, contentType: "application/json; charset=utf-8",
          coldJson: filename === "wire.json" ? { generated_at: "", items: [] } : null,
        });
      }

      return fetch(request);
    } catch (error) {
      console.error(JSON.stringify({ event: "worker_error", path: pathname, method: request.method, error: error instanceof Error ? error.message : String(error) }));
      return jsonResponse({ error: "Internal server error" }, 500);
    }
  },
};
