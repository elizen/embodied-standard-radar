/**
 * Embodied AI & Standard Radar — Edge SSR, Isolate RAM Cache, Pro REST API v1, Auth & Billing Worker
 */
const PUBLIC_FILES = new Set(["meta.json", "bootstrap.json", "videos.json", "radar.json", "changes.json", "digests.json", "wire.json", "theses.json", "taxonomy.json", "framework.json", "standards.json"]);
const ROOT_TYPES = { "llms.txt": "text/plain; charset=utf-8", "llms-full.txt": "text/plain; charset=utf-8", "feed.xml": "application/atom+xml; charset=utf-8", "openapi.json": "application/json; charset=utf-8" };
const SYNC_FILES = new Set([...PUBLIC_FILES, "pro-standards.json", "pro-digests.json", ...Object.keys(ROOT_TYPES)]);
const PRO_ROUTES = { "/api/pro/standards.json": "pro-standards.json", "/api/pro/digests.json": "pro-digests.json" };
const API_V1_PRO = { "/api/v1/pro/standards": "pro-standards.json", "/api/v1/pro/digests": "pro-digests.json" }; const THUMB_RE = /^\/thumb\/([A-Za-z0-9_-]{11})\.jpg$/;
const FONT_RE = /^\/fonts\/s\/(notoserifsc|inter|newsreader|ibmplexmono)\/v[0-9]+\/[A-Za-z0-9._-]+\.woff2$/; const DEADLINE_RE = /截止\s*(\d{4}-\d{2}-\d{2})/;
const MAX_BYTES = 16 * 1024 * 1024, SESSION_COOKIE = "radar_pro_session", PRO_UPGRADE_URL = "https://robotics.elizen.me/?subscribe=1";
const DATA_CC = "public, max-age=120, s-maxage=1800, stale-while-revalidate=3600"; const API1_CC = "public, max-age=60, s-maxage=300, stale-while-revalidate=600";
const HTML_CC = "public, max-age=30, s-maxage=120, stale-while-revalidate=300", SSR_CACHE_PATH = "/__ssr_v4";
const rootCacheReq = (origin) => new Request(`${origin}${SSR_CACHE_PATH}`, { method: "GET" });
const STRIPE_TOL = 300, LICENSE_DAYS = 366, CLAIM_TTL = 86400, ORDER_TTL = 604800, WH_DONE_TTL = 90 * 86400; const SOFT_TTL = 60_000, HARD_TTL = 1_800_000, AUTH_TTL = 30_000;
const GUIDELINE_FB = "工信部联科〔2026〕285号《国家人形机器人产业标准体系建设指南（2026版）》"; const SEC_HDRS = { "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin" };
const API1_HDRS = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": API1_CC, "Access-Control-Allow-Origin": "*", ...SEC_HDRS };
const API1_HEADERS_OBJ = new Headers(API1_HDRS); const ENC = new TextEncoder();
const _PROD_RAM = new Map(), _TEST_RAM = new WeakMap();
const _HAY_MAP = new WeakMap(), _STD_IDX = new WeakMap(), _DL_MAP = new WeakMap(), _COMP_MAP = new WeakMap(), _HMAC_KEYS = new Map();
function getRam(env) {
  if (typeof process === "undefined") return _PROD_RAM; const k = env?.RADAR_KV && typeof env.RADAR_KV === "object" ? env.RADAR_KV : env;
  if (!k || typeof k !== "object") return new Map();
  let m = _TEST_RAM.get(k); if (!m) { m = new Map(); _TEST_RAM.set(k, m); }
  return m;
}
const edgeTiming = (t0) => `edge;dur=${Math.max(0.05, performance.now() - t0).toFixed(2)}`;
const BILLING_TIERS = [["free", "全站免费开放", 0, 0, "forever", "¥0 / 永久", "$0", 1, ["首页精选与四大领域浏览（前沿技术、产业与资本、政策法规、标准体系）", "189 项国家与行业标准全库免费检索、起草单位反查、50 子门类与合规自检", "精选封面专题全文阅读"]],
  ["pro_annual", "个人订阅", 299, 45, "year", "¥299 / 年", "$45 / yr", 1, ["解锁全部深度研报全文（深度专题、周期周报、月度复盘完整归档）", "解锁全部数据接口访问（REST API v1 与 MCP 10 项工具直连）", "个人订阅码（rbt_live_*）支持跨设备激活（1 席位）"]],
  ["team_enterprise", "团队订阅", 2999, 429, "year", "¥2,999 / 年", "$429 / yr", 10, ["含全部深度研报完整全文与历史归档权限（10 席位共享）", "含全部 REST API v1、MCP 工具与结构化数据接口授权", "支持重点课题资料核对、企业对公转账与增值税发票开具"]],
].map(([id, name, price_cny, price_usd, billing_period, price_label, price_usd_label, seats, features]) => ({ id, name, price_cny, price_usd, billing_period, price_label, price_usd_label, seats, features }));
const DEF_MORPH = { biped_humanoid: "双足通用人形整机", wheeled_dual_arm: "轮式升降双臂 / 异构肢体", dexterous_hand: "灵巧手与专用末端执行器", industrial_mobile: "工业移动操作与重载装备", service_interactive: "家庭 / 文旅 / 商业交互机器人" };
const DEF_MKT = { cn: "中国大陆准入（国标 / 行标 / 强标）", eu: "欧盟出海（EU AI Act / ISO / 机械法规）", global: "北美与国际通用（ISO / IEEE / NIST）" };
const DEF_SUB = { safety_electrical: "物理熔断、电气与机械安全", battery_power: "高倍率动力电芯与运输合规", model_ota: "端侧模型、世界模型与算法迭代审计", data_training: "训练场构建与多模态数据采集", actuators_connectors: "关节模组、腱绳传动与盲插连接器" };
const _AM = Object.keys(DEF_MORPH), _WM = ["biped_humanoid", "wheeled_dual_arm", "industrial_mobile", "service_interactive"], _RM = ["biped_humanoid", "wheeled_dual_arm", "dexterous_hand"];
const FB_RULES = [
  ["CN-F-ELEC-01", "整机物理急停回路与电气安全强制要求", "mandatory", _WM, ["cn"], ["safety_electrical"], "F", "建立独立于软件策略层的硬件安全扭矩关断（STO）与物理熔断机制，完成绝缘耐压、漏电流与过温保护型式试验准备。", ["《人形机器人 电气安全要求》（强制性国标立项）", "工信部联科〔2026〕285号（FA/FB）"]],
  ["CN-B-MODEL-02", "具身智能分级评估与高频算法迭代审计", "high", _AM, ["cn"], ["model_ota"], "B", "对照智能化分级指标建立模型版本签名、端侧控制周期 P99 响应监控及 OTA 灰度回滚审计日志。", ["GB/Z 312-2026", "工信部联科〔2026〕285号（BC/BD/FD）"]],
  ["CN-C-BATT-03", "高倍率动力电池组热失控防护与运输测试", "mandatory", _WM, ["cn", "eu", "global"], ["battery_power"], "C", "核验脉冲放电温升曲线、BMS 过流切断阈值，并取得 UN 38.3 航空与陆路运输鉴定报告。", ["UN 38.3", "GB 38031 / 机器人用锂离子电池安全规范", "工信部联科〔2026〕285号（CH）"]],
  ["CN-B-DATA-04", "训练场构建与真机多模态数据采集合规", "recommended", _RM, ["cn"], ["data_training"], "B", "对齐多模态关节力矩、触觉与视频同步时间戳元数据格式，排查采集现场人脸与环境敏感信息脱敏流程。", ["SJ/T 12353-2026", "2026-0576T-SJ《人形机器人数据采集技术要求》"]],
  ["CN-C-CONN-05", "关节执行器与仿生机器人连接器接口规范", "recommended", _RM, ["cn", "global"], ["actuators_connectors"], "C", "核对高动态弯折线束寿命、连接器插拔耐久与异构肢体机械电气接口互换性指标。", ["《仿生机器人用连接器》第1–5部分", "工信部联科〔2026〕285号（CB/CE/CF）"]],
  ["EU-F-MACH-06", "欧盟机械法规高风险安全评估与 AI 法案合规", "mandatory", _AM, ["eu", "global"], ["safety_electrical", "model_ota"], "F", "完成人机协作接触力与功率限值验证、技术文档留存及 EU AI Act 风险管理体系备案。", ["ISO 10218-1/-2:2025", "ISO/TS 15066", "Regulation (EU) 2023/1230 & EU AI Act"]],
].map(([rule_id, title, severity, morphologies, markets, subsystems, pillar_code, action, standard_refs]) => ({ rule_id, title, severity, morphologies, markets, subsystems, pillar_code, action, standard_refs, matched_standards: [] }));
const toHex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const randomHex = (n = 16) => { const b = new Uint8Array(n); crypto.getRandomValues(b); return toHex(b); };
const sha256Hex = async (x) => toHex(await crypto.subtle.digest("SHA-256", typeof x === "string" ? ENC.encode(x) : x));
async function hmacSignHex(secret, message) {
  let key = _HMAC_KEYS.get(secret);
  if (!key) {
    key = await crypto.subtle.importKey("raw", ENC.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); if (_HMAC_KEYS.size < 16) _HMAC_KEYS.set(secret, key);
  }
  return toHex(await crypto.subtle.sign("HMAC", key, ENC.encode(message)));
}
async function timingSafeStrEqual(a, b) {
  if (!a || !b) return false; const [ha, hb] = await Promise.all([crypto.subtle.digest("SHA-256", ENC.encode(a)), crypto.subtle.digest("SHA-256", ENC.encode(b))]);
  if (typeof crypto.subtle.timingSafeEqual === "function") return crypto.subtle.timingSafeEqual(ha, hb); const ua = new Uint8Array(ha), ub = new Uint8Array(hb);
  let d = ua.byteLength ^ ub.byteLength; for (let i = 0; i < Math.min(ua.byteLength, ub.byteLength); i += 1) d |= ua[i] ^ ub[i];
  return d === 0;
}
const verifyAdmin = async (h, sec) => Boolean(h && sec && h.startsWith("Bearer ")) && timingSafeStrEqual(h.slice(7).trim(), sec);
const getSignSec = (env) => String(env.INGEST_TOKEN || env.SESSION_SECRET || env.STRIPE_WEBHOOK_SECRET || env.LEMONSQUEEZY_WEBHOOK_SECRET || "");
const buildSessionCookie = async (keyHash, sec, maxAge = 30 * 86400) => {
  const exp = Math.floor(Date.now() / 1000) + maxAge;
  return `${SESSION_COOKIE}=${keyHash}.${exp}.${await hmacSignHex(sec, `${keyHash}.${exp}`)}; Path=/; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=Lax`;
};
function parseCookies(hdr) {
  const out = {};
  for (const p of String(hdr || "").split(";")) {
    const i = p.indexOf("=");
    if (i > 0) { const k = p.slice(0, i).trim(), v = p.slice(i + 1).trim().replace(/^"(.*)"$/, "$1"); if (k) out[k] = v; }
  }
  return out;
}
const jsonResp = (payload, status = 200, extra = {}, method = "GET") => new Response(method === "HEAD" ? null : JSON.stringify(payload), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...SEC_HDRS, ...extra }, });
const notFound = () => new Response('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>404 Not Found</title></head><body><h1>404 Not Found</h1><p><a href="/">返回首页</a></p></body></html>', { status: 404, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...SEC_HDRS } });
const etagMatches = (inm, cur) => {
  if (!inm || !cur) return false;
  const n = (s) => s.trim().replace(/^W\//, ""), t = n(cur);
  return inm.split(",").some((p) => p.trim() === "*" || n(p) === t);
}; const bg = (ctx, p) => { const s = Promise.resolve(p).catch(() => {}); if (ctx && typeof ctx.waitUntil === "function") ctx.waitUntil(s); return s; };
async function kvGetJson(env, key, cacheTtl = 60) {
  if (!env?.RADAR_KV) return null;
  try {
    const t = await env.RADAR_KV.get(key, cacheTtl > 0 ? { type: "text", cacheTtl } : { type: "text" });
    return !t ? null : (typeof t === "object" ? t : JSON.parse(t));
  } catch { return null; }
}
async function readSnap(env, url, filename, cacheTtl = 60) {
  const ram = getRam(env), now = Date.now(), sk = `snap:${filename}`, hit = ram.get(sk); if (hit && now < hit.exp) return hit.doc;
  const fromKv = await kvGetJson(env, filename, cacheTtl);
  if (fromKv && typeof fromKv === "object") { ram.set(sk, { doc: fromKv, exp: now + SOFT_TTL }); return fromKv; }
  if (url && PUBLIC_FILES.has(filename)) {
    try {
      const r = await fetch(new Request(`${url.origin}/data/${filename}`, { method: "GET" }));
      if (r?.ok) { const d = await r.json(); if (d && typeof d === "object") { ram.set(sk, { doc: d, exp: now + SOFT_TTL }); return d; } }
    } catch { /* ignore */ }
  }
  return null;
}
function purgeAuthRam(ram, keyHash) {
  ram.delete(`key:${keyHash}`); for (const k of [...ram.keys()]) if (k.startsWith("bearer:") || k.startsWith("sess:")) ram.delete(k);
}
function purgeApiRam(ram) {
  for (const k of [...ram.keys()]) if (k.startsWith("api1:")) ram.delete(k);
}
async function lookupProKey(env, keyHash) {
  if (!keyHash || !/^[0-9a-f]{64}$/.test(keyHash)) return null; const ram = getRam(env), now = Date.now(), ck = `key:${keyHash}`, hit = ram.get(ck);
  if (hit && now < hit.exp) return (!hit.rec || (hit.rec.expires_at && now > Date.parse(hit.rec.expires_at))) ? null : hit.rec;
  const raw = await kvGetJson(env, `pro_key:${keyHash}`, 0);
  if (!raw || raw.active !== true) { ram.set(ck, { rec: null, exp: now + 5_000 }); return null; }
  if (raw.expires_at) { const ms = Date.parse(raw.expires_at); if (!Number.isNaN(ms) && now > ms) return null; }
  ram.set(ck, { rec: raw, exp: now + AUTH_TTL });
  return raw;
}
async function authPro(request, env) {
  const ram = getRam(env), now = Date.now(), auth = request.headers.get("Authorization") || "";
  if (auth.startsWith("Bearer ")) {
    const tok = auth.slice(7).trim();
    if (tok) {
      const bk = `bearer:${tok}`, bHit = ram.get(bk);
      if (bHit && now < bHit.exp) return (!bHit.val || (bHit.val.record.expires_at && now > Date.parse(bHit.val.record.expires_at))) ? null : bHit.val;
      const hash = await sha256Hex(tok), record = await lookupProKey(env, hash);
      if (record) { const val = { hash, record, via: "bearer" }; ram.set(bk, { val, exp: now + AUTH_TTL }); return val; }
    }
  }
  const sec = getSignSec(env); if (!sec) return null; const rawCookie = parseCookies(request.headers.get("Cookie") || "")[SESSION_COOKIE] || ""; if (!rawCookie) return null;
  const sk = `sess:${rawCookie}`, sHit = ram.get(sk); if (sHit && now < sHit.exp) return sHit.val; const parts = rawCookie.split("."); if (parts.length !== 3) return null;
  const [keyHash, expStr, sig] = parts, expSec = Number(expStr); if (!Number.isFinite(expSec) || now / 1000 > expSec) return null;
  if (!(await timingSafeStrEqual(sig, await hmacSignHex(sec, `${keyHash}.${expStr}`)))) return null; const record = await lookupProKey(env, keyHash); if (!record) return null;
  const val = { hash: keyHash, record, via: "cookie" }; ram.set(sk, { val, exp: Math.min(now + AUTH_TTL, expSec * 1000) });
  return val;
}
function validateSyncPayload(fn, bytes) {
  let i = (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) ? 3 : 0; while (i < bytes.length && bytes[i] <= 32) i += 1;
  if (i >= bytes.length) return "Payload must not be empty"; if (fn.endsWith(".json")) return bytes[i] === 0x7b ? null : "Payload must be a JSON object";
  if (fn.endsWith(".xml")) return bytes[i] === 0x3c ? null : "Payload must be valid XML";
  return fn.endsWith(".txt") ? (bytes.subarray(i).includes(0x00) ? "Payload must be UTF-8 plain text" : null) : "Unsupported payload format";
}
const escHtml = (v) => String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
const safeHttpUrl = (raw) => {
  if (!raw || typeof raw !== "string" || /[\x00-\x20\x7f-\xa0\u200b-\u200d\ufeff\\<>"`]/.test(raw.trim())) return "";
  try { const u = new URL(raw.trim()); return ((u.protocol === "http:" || u.protocol === "https:") && !u.username && !u.password) ? u.toString() : ""; } catch { return ""; }
}; const SSR_TRACKS = [["all", "全部动态"], ["tech", "前沿技术"], ["industry", "产业与资本"], ["policy", "政策法规"], ["standard", "标准体系"]];
const SSR_SHORT = { committee: "标准体系", standard: "标准体系", policy: "政策法规", industry: "产业与资本", tech: "前沿技术" };
function ssrDate(raw) {
  if (!raw) return ""; const s = String(raw).trim(), iso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso && !s.includes("T")) return `${iso[1]}-${iso[2].padStart(2, "0")}-${iso[3].padStart(2, "0")}`; const d = new Date(s); if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  const c = new Date(d.getTime() + 8 * 3600 * 1000), pad = (n) => String(n).padStart(2, "0");
  return `${c.getUTCFullYear()}-${pad(c.getUTCMonth() + 1)}-${pad(c.getUTCDate())}`;
}
function ssrVideoPosterSvg(fv) {
  const raw = String(fv?.title || "访谈与真机演示纪要").trim(), toks = raw.match(/[A-Za-z0-9_'-]+|\s+|./gu) || [], lines = []; let cur = "", units = 0;
  for (const tok of toks) {
    if (/^\s+$/.test(tok)) { if (cur && units + 1 <= 34) { cur += " "; units += 1; } continue; }
    let tw = 0; for (const c of tok) tw += c.charCodeAt(0) > 255 ? 2 : 1;
    if (units + tw > 34 && cur.trim()) { lines.push(cur.trim()); if (lines.length >= 3) break; cur = tok.slice(0, 34); units = Math.min(tw, 34); }
    else if (tw > 34) { lines.push(tok.slice(0, 34)); if (lines.length >= 3) break; } else { cur += tok; units += tw; }
  }
  if (cur.trim() && lines.length < 3) lines.push(cur.trim());
  const eye = [escHtml(fv?.org || fv?.source_name || "具身纪要"), escHtml(fv?.status || "精选访谈"), escHtml(ssrDate(fv?.effective_date || fv?.published_at || ""))].filter(Boolean).join(" · ");
  const y0 = lines.length <= 1 ? 186 : (lines.length === 2 ? 166 : 146);
  const tspans = lines.map((ln, i) => `<text x="44" y="${y0 + i * 40}" fill="#F4F3EF" font-size="25" font-weight="500" font-family="-apple-system,PingFang SC,Microsoft YaHei,sans-serif">${escHtml(ln)}</text>`).join("");
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><rect width="640" height="360" fill="#121210"/><rect x="18" y="18" width="604" height="324" rx="8" fill="none" stroke="#FFFFFF" stroke-opacity="0.12"/><line x1="44" y1="82" x2="596" y2="82" stroke="#FFFFFF" stroke-opacity="0.08"/><circle cx="50" cy="54" r="4.5" fill="#E28B5B"/><text x="64" y="59" fill="#A3A19A" font-size="13" font-family="ui-monospace,SF Mono,Menlo,monospace">${eye}</text>${tspans}</svg>`)}`;
}
function slimBootJson(boot, fb) {
  if (!boot || typeof boot !== "object" || !Array.isArray(boot.items)) return fb;
  try {
    const items = boot.items.slice(0, 36).map((it) => {
      if (!it || typeof it !== "object") return it; const c = { ...it }; delete c.events;
      if (Array.isArray(c.drafting_orgs) && c.drafting_orgs.length > 4) { c.drafting_orgs_count = c.drafting_orgs_count || c.drafting_orgs.length; c.drafting_orgs_preview = c.drafting_orgs.slice(0, 3); delete c.drafting_orgs; }
      return c; });
    return JSON.stringify({ generated_at: boot.generated_at || "", counts: boot.counts || null, frontpage: boot.frontpage || null, has_weekly_digest: Boolean(boot.has_weekly_digest), standards_summary: boot.standards_summary || null, hourly_pulse: boot.hourly_pulse ? { synced_at: boot.hourly_pulse.synced_at || "", window_24h: boot.hourly_pulse.window_24h || null } : null, wire: Array.isArray(boot.wire) ? boot.wire.slice(0, 8) : [], items });
  } catch { return fb; }
}
function ssrTags(tracks, extra) {
  const seen = new Set(), chips = [];
  for (const t of tracks || []) if (SSR_SHORT[t] && !seen.has(t)) { seen.add(t); chips.push(`<span class="tag-chip">${escHtml(SSR_SHORT[t])}</span>`); }
  if (extra) chips.push(`<span class="tag-chip">${escHtml(extra)}</span>`);
  return `<div class="tag-row">${chips.join("")}</div>`;
}
function renderSsrHome(boot) {
  if (!boot || !Array.isArray(boot.items)) return "";
  const items = boot.items.filter((it) => it && typeof it === "object" && it.media_type !== "video").map((it) => {
    const tracks = Array.isArray(it.tracks) && it.tracks.length ? it.tracks.filter((t) => Boolean(SSR_SHORT[t])).slice(0, 3) : (SSR_SHORT[it.track] ? [it.track] : ["standard"]);
    return { ...it, id: String(it.id || it.project_key || it.url || it.title || ""), title: String(it.title || "").trim(), summary: String(it.summary || "").trim(), tracks, effective_date: ssrDate(it.published_at || it.first_seen || "") };
  }).sort((a, b) => (b.effective_date || "").localeCompare(a.effective_date || "")); const coreDocs = items.filter((it) => it.relevance === "core"), bc = boot.counts || null;
  const tabBtns = SSR_TRACKS.map(([id, label]) => {
    const cnt = id === "all" ? (bc ? (bc.core_docs ?? coreDocs.length) : coreDocs.length) : id === "standard" ? Math.max(Number(bc?.core_tracks?.standard ?? 0), coreDocs.filter((x) => x.tracks.includes("standard") || x.tracks.includes("committee")).length) : (bc ? (bc.core_tracks?.[id] ?? 0) : coreDocs.filter((x) => x.tracks.includes(id)).length);
    return `<button type="button" class="track-tab${id === "all" ? " is-active" : ""}" data-ssr-track="${escHtml(id)}">${escHtml(label)}<span>${escHtml(cnt)}</span></button>`;
  }).join("");
  const flashFb = items.filter((it) => /早报|Daily|快讯|短讯|速递/i.test(`${it.source_name || ""} ${it.title || ""}`) && it.track !== "standard" && it.track !== "policy").slice(0, 5);
  const hasWire = Array.isArray(boot.wire) && boot.wire.length > 0, wireCards = (hasWire ? boot.wire : flashFb).slice(0, 8);
  const flashIds = hasWire ? new Set() : new Set(flashFb.map((x) => x.id));
  const shown = coreDocs.filter((it) => !flashIds.has(it.id)).slice(0, 16), fp = boot.frontpage && typeof boot.frontpage === "object" ? boot.frontpage : null, edNotes = (fp?.editor_notes && typeof fp.editor_notes === "object") ? fp.editor_notes : {};
  let topHtml = `<section class="hero"><div class="hero-eyebrow">具身纪要 · 前沿技术、产业与资本、政策法规与标准体系</div><h1 class="hero-h1">具身纪要</h1><p class="hero-lead">持续追踪前沿技术、产业与资本、政策法规与标准体系进展。深度研报（除封面专题外）与数据接口向订阅用户开放。</p></section>`;
  if (fp && (fp.cover || fp.featured_video || fp.deadlines?.length)) {
    const c = fp.cover;
    const coverHtml = c
      ? `<article class="fp-cover"><div class="fp-kicker-row"><span class="fp-kicker">${escHtml(c.kicker || "深度专题")}</span><span class="fp-kicker-meta">${escHtml([c.free_full ? "免费全文" : "订阅解锁", c.reading_time_min ? `约 ${c.reading_time_min} 分钟阅读` : "", c.date_range || ""].filter(Boolean).join(" · "))}</span></div><h1 class="fp-title" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">${escHtml(c.headline || "")}</h1>${c.deck ? `<p class="fp-deck">${escHtml(c.deck)}</p>` : ""}${c.anchors?.length ? `<div class="fp-anchors">${c.anchors.map((a) => `<span class="fp-anchor-chip">${escHtml(a)}</span>`).join("")}</div>` : ""}<div class="fp-actions"><button type="button" class="fp-cta-primary" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">阅读封面专题全文 →</button><button type="button" class="text-btn" data-ssr-view="industry">产业与资本 →</button><button type="button" class="text-btn is-muted" data-ssr-view="standards">标准体系 →</button></div></article>`
      : `<article class="fp-cover"><div class="hero-eyebrow">具身纪要 · 前沿技术、产业与资本、政策法规与标准体系</div><h1 class="fp-title">具身纪要</h1><p class="fp-deck">持续追踪前沿技术、产业与资本、政策法规与标准体系进展。</p></article>`;
    const dlHtml = fp.deadlines?.length ? `<div class="fp-deadlines"><div class="fp-aside-head"><span class="fp-aside-title">正在公示 · 截止倒计时</span><button type="button" class="text-btn is-muted" data-ssr-view="standards">标准体系 →</button></div>${fp.deadlines.slice(0, 3).map((d) => `<button type="button" class="fp-dl-row" data-ssr-deadline-id="${escHtml(d.id || "")}" data-ssr-deadline-url="${escHtml(d.url || "")}"><span class="fp-dl-days${Number(d.days_left) <= 10 ? " is-urgent" : ""}">剩 ${escHtml(d.days_left ?? 0)} 天</span><div class="fp-dl-body"><div class="fp-dl-title">${escHtml(d.title || "")}</div><div class="fp-dl-meta">${escHtml([d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ""].filter(Boolean).join(" · "))}</div></div></button>`).join("")}</div>` : "";
    const fv = fp.featured_video, fvId = /^[A-Za-z0-9_-]{11}$/.test(String(fv?.video_id || "").trim()) ? String(fv.video_id).trim() : "";
    const vidHtml = fv?.video_id ? `<article class="fp-video" data-ssr-featured-video="${escHtml(fv.video_id)}"><div class="fp-video-thumb${fvId ? "" : " is-poster-fb"}"><img src="${fvId ? `/thumb/${fvId}.jpg?q=max` : escHtml(ssrVideoPosterSvg(fv))}" alt="${escHtml(fv.title || "")}" decoding="async" /><div class="vf-play-veil"><div class="fp-play-btn"><span class="vg-mini-tri"></span></div><span class="vf-corner-tag">${escHtml(`${fv.status || "精选访谈"} · ${fv.org || ""}`)}</span></div></div><div class="fp-video-title">${escHtml(fv.title || "")}</div>${(fv.takeaway || fv.summary) ? `<p class="fp-video-takeaway">${escHtml(fv.takeaway || fv.summary)}</p>` : ""}</article>` : "";
    const lensesHtml = fp.pillars?.length ? `<section class="fp-lenses">${fp.pillars.slice(0, 4).map((p, idx) => { const m = String(p.headline_metric || p.metric || "查看详情").trim(); return `<button type="button" class="fp-lens-card" data-ssr-view="${escHtml(p.target_view || "industry")}" data-ssr-sub="${escHtml(p.target_sub || "matrix")}"><div class="fp-lens-top"><span class="fp-lens-code">${escHtml(p.code || String(p.order || idx + 1).padStart(2, "0"))}</span><span class="fp-lens-formula">${escHtml(p.support_formula || p.kicker || "")}</span></div><div class="fp-lens-name">${escHtml(p.name || p.title || "")}</div><p class="fp-lens-essence">${escHtml(p.essence || p.essence_rule || p.desc || "")}</p><span class="fp-lens-metric">${escHtml(m.endsWith("→") ? m : `${m} →`)}</span></button>`; }).join("")}</section>` : "";
    topHtml = `<section class="frontpage-grid">${coverHtml}<aside class="fp-aside">${dlHtml}${vidHtml}</aside></section>${lensesHtml}<div class="stream-head"><h2 class="stream-title">最新动态</h2><span class="stream-sub">按四大领域分类浏览</span></div>`;
  }
  const rowsHtml = shown.map((it) => {
    const isUrg = it.status === "拟立项" || it.status === "正在审批", note = edNotes[it.project_key] || edNotes[it.id] || "";
    const codeHtml = (it.std_code || it.plan_code) ? `<span class="row-code">${escHtml(it.std_code || it.plan_code)}</span>` : "";
    const subHtml = note ? `<div class="row-ed-note">${escHtml(note)}</div>` : (it.summary ? `<div class="row-sub">${escHtml(it.summary)}</div>` : "");
    return `<div class="clean-row" data-ssr-item-id="${escHtml(it.id)}"><span class="row-date">${escHtml(it.effective_date || "—")}</span><div><div class="row-title">${codeHtml}${escHtml(it.title)}</div>${subHtml}${ssrTags(it.tracks, (it.media_type === "wechat" || String(it.url || "").includes("mp.weixin.qq.com")) ? "公众号" : null)}</div><div class="row-end">${it.status ? `<span class="row-end-status${isUrg ? " is-urgent" : ""}">${escHtml(it.status)}</span>` : ""}${escHtml(it.org || it.source_name || "")}</div></div>`;
  }).join("");
  const totalHint = Number(bc?.core_docs ?? coreDocs.length), moreHtml = totalHint > shown.length ? `<button type="button" class="text-btn is-muted" data-ssr-more="1">载入全部动态（共 ${escHtml(totalHint)} 条）</button>` : "";
  const railHtml = wireCards.length ? `<aside class="dual-rail"><div><div class="rail-block-head"><span class="rail-block-title">${hasWire ? "一手快讯 · X / 微博" : "高频速递"}</span><span class="rail-block-sub">${hasWire ? "业内大脑实时发声" : "不冲刷左侧主线"}</span></div>${wireCards.map((w, idx) => { const nm = String(w.author_name || w.source_name || w.org || "速递"); return `<div class="wire-item" data-ssr-wire-idx="${idx}"><div class="wire-head"><div class="wire-author-wrap"><span class="wire-avatar">${escHtml(/^[\u4e00-\u9fff]/.test(nm) ? nm.slice(0, 1) : nm.slice(0, 2).toUpperCase())}</span><span class="wire-name">${escHtml(nm)}</span>${w.author_handle ? `<span class="wire-handle">${escHtml(w.author_handle)}</span>` : ""}</div><span class="wire-time">${escHtml(ssrDate(w.published_at || w.effective_date || "").slice(5))}</span></div><p class="wire-text">${escHtml(w.text || w.title || "")}</p>${ssrTags(w.tracks || [w.track || "industry"], null)}</div>`; }).join("")}</div></aside>` : "";
  return `${topHtml}<div class="track-strip"><div class="track-tabs">${tabBtns}</div><div class="feed-controls"><input type="search" class="inline-search" placeholder="筛选当前列表…" /><div class="rel-toggle"><button type="button" class="rel-opt is-active" data-ssr-rel="core">核心</button><button type="button" class="rel-opt" data-ssr-rel="all">全部</button></div></div></div><div class="dual-grid${wireCards.length === 0 ? " is-single" : ""}"><section class="dual-main"><div class="clean-list" id="home-feed-list">${rowsHtml}</div><div class="load-more-wrap" id="home-more-wrap">${moreHtml}</div></section>${railHtml}</div>`;
}
async function buildRootHtml(request, env, ctx, url, ram) {
  const now = Date.now(), tpl = ram.get("__tpl__");
  const tplP = (tpl && now < tpl.softExp)
    ? Promise.resolve({ ok: true, html: tpl.body, baseHeaders: tpl.headersObj })
    : fetch(new Request(`${url.origin}/index.html`, { method: "GET" }), { cf: { cacheTtl: 30, cacheEverything: true } }).catch(() => fetch(request)).then(async (r) => {
        if (!r?.ok) return { ok: false, resp: r }; const text = await r.text(), hObj = {}; r.headers.forEach((v, k) => { hObj[k] = v; });
        ram.set("__tpl__", { body: text, headersObj: hObj, softExp: now + SOFT_TTL, hardExp: now + 300_000 });
        return { ok: true, html: text, baseHeaders: hObj }; });
  const [tplRes, bootText] = await Promise.all([tplP, env.RADAR_KV.get("bootstrap.json", { type: "text", cacheTtl: 60 }).catch(() => null)]);
  if (!tplRes?.ok) return { ok: false, resp: tplRes?.resp || fetch(request) }; let html = tplRes.html, ssrRendered = false, inlineJson = bootText;
  const headers = new Headers(tplRes.baseHeaders || {}); for (const h of ["Content-Length", "Content-Encoding", "ETag", "Link"]) headers.delete(h);
  headers.set("Content-Type", "text/html; charset=utf-8"); headers.set("Cache-Control", HTML_CC); Object.entries(SEC_HDRS).forEach(([k, v]) => headers.set(k, v));
  const jsMatch = html.match(/src="(\.\/assets\/app\.js\?v=[0-9a-f]+)"/); if (jsMatch) headers.append("Link", `<${jsMatch[1].slice(1)}>; rel=modulepreload; as=script`);
  if (bootText && bootText.startsWith("{")) {
    try {
      const parsed = JSON.parse(bootText); ram.set("snap:bootstrap.json", { doc: parsed, exp: now + SOFT_TTL }); inlineJson = slimBootJson(parsed, bootText);
      const ssrHtml = renderSsrHome(parsed), mainRe = /<main\s+class="container page-canvas"\s+id="page-canvas">\s*<div class="loading-state">[\s\S]*?<\/div>\s*<\/main>/;
      if (ssrHtml && mainRe.test(html)) { html = html.replace(mainRe, `<main class="container page-canvas" id="page-canvas" data-ssr="1">${ssrHtml}</main>`); ssrRendered = true; }
    } catch { ssrRendered = false; }
    if (html.includes("</body>")) { html = html.replace("</body>", `<script id="__RADAR_BOOT__" type="application/json">${String(inlineJson).replace(/<\//g, "<\\/")}</script>\n</body>`); headers.set("X-Radar-Boot", "injected"); }
  } else headers.set("X-Radar-Boot", "none"); headers.set("X-Radar-SSR", ssrRendered ? "rendered" : "none"); const headersObj = {}; headers.forEach((v, k) => { headersObj[k] = v; });
  const entry = { body: html, headersObj, softExp: now + SOFT_TTL, hardExp: now + HARD_TTL, refreshing: false }; ram.set("/", entry);
  bg(ctx, caches.default.put(rootCacheReq(url.origin), new Response(html, { status: 200, headers: { ...headersObj, "X-Radar-Cache": "HIT" } })));
  return { ok: true, entry };
}
async function handleRootHtml(request, env, ctx, url) {
  if (request.method !== "GET" && request.method !== "HEAD") return fetch(request); const t0 = performance.now(), ram = getRam(env), now = Date.now(), mem = ram.get("/");
  if (mem && now < mem.hardExp) {
    if (now >= mem.softExp && !mem.refreshing) { mem.refreshing = true; bg(ctx, buildRootHtml(request, env, ctx, url, ram).finally(() => { mem.refreshing = false; })); }
    return new Response(request.method === "HEAD" ? null : mem.body, { status: 200, headers: { ...mem.headersObj, "X-Radar-Cache": "HIT", "X-Radar-Tier": "RAM", "Server-Timing": edgeTiming(t0) } });
  }
  const cached = await caches.default.match(rootCacheReq(url.origin));
  if (cached) {
    const body = await cached.text(), headersObj = {}; cached.headers.forEach((v, k) => { headersObj[k] = v; });
    ram.set("/", { body, headersObj, softExp: now + 15_000, hardExp: now + HARD_TTL, refreshing: false });
    return new Response(request.method === "HEAD" ? null : body, { status: cached.status, headers: { ...headersObj, "X-Radar-Cache": "HIT", "X-Radar-Tier": "POP", "Server-Timing": edgeTiming(t0) } });
  }
  const built = await buildRootHtml(request, env, ctx, url, ram);
  return !built.ok ? built.resp : new Response(request.method === "HEAD" ? null : built.entry.body, { status: 200, headers: { ...built.entry.headersObj, "X-Radar-Cache": "MISS", "Server-Timing": edgeTiming(t0) } });
}
async function serveKvResource(request, env, ctx, url, { kvKey, cachePath, contentType, coldJson = null }) {
  if (request.method !== "GET" && request.method !== "HEAD") return jsonResp({ error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" });
  const t0 = performance.now(), ram = getRam(env), now = Date.now(), cache = caches.default;
  const cacheKey = new Request(`${url.origin}${cachePath}`, { method: "GET" }), inm = request.headers.get("If-None-Match") || "";
  const notMod = (etag, hit, src = "", tier = "") => new Response(null, { status: 304, headers: { ETag: etag, "Cache-Control": src === "pages-fallback" ? "public, max-age=60, s-maxage=120" : DATA_CC, "X-Radar-Cache": hit, "Access-Control-Allow-Origin": "*", ...(tier ? { "X-Radar-Tier": tier } : {}), "Server-Timing": edgeTiming(t0), ...(src ? { "X-Radar-Data-Source": src } : {}), ...SEC_HDRS } });
  const refreshKv = async () => {
    const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "arrayBuffer", cacheTtl: 60 }); if (value === null) return null;
    const updatedAt = typeof metadata?.updatedAt === "string" ? metadata.updatedAt : "", etag = `"kv-${kvKey}-${updatedAt || (await sha256Hex(value)).slice(0, 16)}"`;
    const headersObj = { "Content-Type": contentType, "Cache-Control": DATA_CC, "X-Radar-Data-Source": "cloudflare-kv", "Access-Control-Allow-Origin": "*", ETag: etag, ...(updatedAt ? { "X-Radar-Updated-At": updatedAt } : {}), ...SEC_HDRS };
    const bytes = new Uint8Array(value), entry = { bytes, etag, headersObj, softExp: Date.now() + SOFT_TTL, hardExp: Date.now() + HARD_TTL, refreshing: false };
    ram.set(cachePath, entry); bg(ctx, cache.put(cacheKey, new Response(bytes, { status: 200, headers: { ...headersObj, "X-Radar-Cache": "HIT" } })));
    return entry;
  }; const mem = ram.get(cachePath);
  if (mem && now < mem.hardExp) {
    if (now >= mem.softExp && !mem.refreshing) { mem.refreshing = true; bg(ctx, refreshKv().finally(() => { mem.refreshing = false; })); }
    return etagMatches(inm, mem.etag) ? notMod(mem.etag, "HIT", "cloudflare-kv", "RAM") : new Response(request.method === "HEAD" ? null : mem.bytes, { status: 200, headers: { ...mem.headersObj, "X-Radar-Cache": "HIT", "X-Radar-Tier": "RAM", "Server-Timing": edgeTiming(t0) } });
  }
  const cached = await cache.match(cacheKey);
  if (cached) {
    const cEtag = cached.headers.get("ETag") || "", bytes = new Uint8Array(await cached.arrayBuffer()), headersObj = {};
    cached.headers.forEach((v, k) => { headersObj[k] = v; }); headersObj["Content-Type"] = contentType; headersObj["Access-Control-Allow-Origin"] = "*";
    ram.set(cachePath, { bytes, etag: cEtag, headersObj, softExp: now + SOFT_TTL, hardExp: now + HARD_TTL, refreshing: false });
    return etagMatches(inm, cEtag) ? notMod(cEtag, "HIT", "", "POP") : new Response(request.method === "HEAD" ? null : bytes, { status: cached.status, headers: { ...headersObj, "X-Radar-Cache": "HIT", "X-Radar-Tier": "POP", "Server-Timing": edgeTiming(t0) } });
  }
  const fresh = await refreshKv();
  if (fresh) return etagMatches(inm, fresh.etag) ? notMod(fresh.etag, "MISS", "cloudflare-kv") : new Response(request.method === "HEAD" ? null : fresh.bytes, { status: 200, headers: { ...fresh.headersObj, "X-Radar-Cache": "MISS", "Server-Timing": edgeTiming(t0) } });
  if (coldJson !== null) { const r = jsonResp(coldJson, 200, { "Cache-Control": "public, max-age=60, s-maxage=120", "X-Radar-Cache": "MISS", "Access-Control-Allow-Origin": "*", "Server-Timing": edgeTiming(t0) }); bg(ctx, cache.put(cacheKey, r.clone())); return r; }
  const originResp = await fetch(new Request(`${url.origin}${cachePath}`, { method: "GET" })), originEtag = originResp.headers.get("ETag") || "";
  if (originResp.ok && originEtag && etagMatches(inm, originEtag)) return notMod(originEtag, "MISS", "pages-fallback"); const fbH = new Headers(originResp.headers);
  if (originResp.ok) fbH.set("Content-Type", contentType);
  fbH.set("X-Radar-Data-Source", "pages-fallback"); fbH.set("Cache-Control", "public, max-age=60, s-maxage=120"); fbH.set("Access-Control-Allow-Origin", "*"); fbH.set("Server-Timing", edgeTiming(t0));
  Object.entries(SEC_HDRS).forEach(([k, v]) => fbH.set(k, v));
  return new Response(request.method === "HEAD" ? null : originResp.body, { status: originResp.status, headers: fbH });
}
async function serveBinaryProxy(request, ctx, cacheUrl, targets, defType, cc, ttl, missMsg) {
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method Not Allowed", { status: 405 });
  const cache = caches.default, ck = new Request(cacheUrl, { method: "GET" }), hit = await cache.match(ck);
  if (hit) { const h = new Headers(hit.headers); h.set("X-Radar-Cache", "HIT"); return new Response(request.method === "HEAD" ? null : hit.body, { status: hit.status, headers: h }); }
  let up = null;
  for (const t of targets) {
    try {
      const sig = typeof AbortSignal?.timeout === "function" ? AbortSignal.timeout(2500) : undefined;
      const r = await fetch(t, { headers: { "User-Agent": "Mozilla/5.0" }, ...(sig ? { signal: sig } : {}), cf: { cacheTtl: ttl, cacheEverything: true } });
      if (r.ok && r.status === 200) { up = r; break; }
    } catch { /* next */ }
  }
  if (!up) return new Response(missMsg, { status: 404, headers: { "Cache-Control": "public, max-age=300", ...SEC_HDRS } });
  const headers = { "Content-Type": defType || up.headers.get("Content-Type") || "application/octet-stream", "Cache-Control": cc, "X-Radar-Cache": "MISS", "Access-Control-Allow-Origin": "*", ...SEC_HDRS };
  const resp = new Response(await up.arrayBuffer(), { status: 200, headers }); bg(ctx, cache.put(ck, resp.clone()));
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
}
function extractDeadlines(boot, radar) {
  if (radar && typeof radar === "object") {
    const hit = _DL_MAP.get(radar); if (hit && hit.bootGen === boot?.generated_at) return hit.list;
  }
  const refIso = String(radar?.generated_at || boot?.generated_at || new Date().toISOString());
  const refDate = /^\d{4}-\d{2}-\d{2}/.test(refIso) ? refIso.slice(0, 10) : new Date().toISOString().slice(0, 10);
  const refMs = Date.parse(`${refDate}T00:00:00+08:00`), byKey = new Map();
  const add = (raw) => {
    if (!raw || typeof raw !== "object") return; const dl = String(raw.deadline || "").trim(); if (!/^\d{4}-\d{2}-\d{2}$/.test(dl)) return;
    const dlMs = Date.parse(`${dl}T00:00:00+08:00`);
    const daysLeft = (!Number.isNaN(dlMs) && !Number.isNaN(refMs)) ? Math.round((dlMs - refMs) / 86400000) : ((typeof raw.days_left === "number" && Number.isFinite(raw.days_left)) ? Math.round(raw.days_left) : -1);
    if (daysLeft < 0) return; const key = String(raw.id || raw.code || raw.title || dl); if (!key || byKey.has(key)) return;
    byKey.set(key, { id: String(raw.id || ""), title: String(raw.title || ""), code: String(raw.code || raw.plan_code || raw.std_code || raw.level || "标准"), status: String(raw.status || ""), org: String(raw.org || ""), deadline: dl, days_left: daysLeft, drafting_orgs_count: Number(raw.drafting_orgs_count ?? (Array.isArray(raw.drafting_orgs) ? raw.drafting_orgs.length : 0)), url: String(raw.url || "") });
  }; for (const arr of [radar?.deadlines, radar?.standards_summary?.sample_deadlines, boot?.frontpage?.deadlines]) if (Array.isArray(arr)) arr.forEach(add);
  for (const it of (Array.isArray(radar?.items) ? radar.items : [])) {
    if (!it || typeof it !== "object" || it.track !== "standard") continue; const dl = String(it.deadline || (String(it.summary || "").match(DEADLINE_RE)?.[1] || "")).trim();
    if (dl) add({ ...it, id: it.id || it.project_key || "", code: it.plan_code || it.std_code || it.level || "标准", deadline: dl });
  }
  const list = [...byKey.values()].sort((a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline));
  if (radar && typeof radar === "object") _DL_MAP.set(radar, { bootGen: boot?.generated_at, list });
  return list;
}
const mkMap = (arr, fb) => { const o = { ...fb }; for (const it of (Array.isArray(arr) ? arr : [])) if (it?.id && it?.label) o[String(it.id)] = String(it.label); return o; };
function evalCompliance(taxDoc, url) {
  const prof = taxDoc?.compliance_profiles && typeof taxDoc.compliance_profiles === "object" ? taxDoc.compliance_profiles : {};
  const mMap = mkMap(prof.morphologies, DEF_MORPH), kMap = mkMap(prof.markets, DEF_MKT), sMap = mkMap(prof.subsystems, DEF_SUB);
  let morph = (url.searchParams.get("morphology") || "biped_humanoid").trim() || "biped_humanoid"; if (morph !== "all" && morph !== "*" && !mMap[morph]) morph = "biped_humanoid";
  let mkt = (url.searchParams.get("market") || "cn").trim().toLowerCase() || "cn"; if (mkt !== "all" && mkt !== "*" && !kMap[mkt]) mkt = "cn";
  const rawSubs = (url.searchParams.get("subsystems") || "").trim(), subs = [];
  if (rawSubs && rawSubs !== "all" && rawSubs !== "*") for (const p of rawSubs.split(",")) { const c = p.trim(); if (c && sMap[c] && !subs.includes(c)) subs.push(c); }
  const ck = `${morph}|${mkt}|${subs.join(",")}`; let memo = taxDoc && typeof taxDoc === "object" ? _COMP_MAP.get(taxDoc) : null; if (memo?.has(ck)) return memo.get(ck);
  const rulesSrc = Array.isArray(prof.rules) && prof.rules.length ? prof.rules : FB_RULES;
  const okL = (vals, t) => !Array.isArray(vals) || !vals.length || t === "all" || t === "*" || vals.includes("*") || vals.includes("all") || vals.includes(t);
  const okS = (vals) => !subs.length || !Array.isArray(vals) || !vals.length || vals.includes("*") || vals.includes("all") || vals.some((s) => subs.includes(s));
  const rank = { mandatory: 0, high: 1, recommended: 2 };
  const matched = rulesSrc.filter((r) => r && typeof r === "object" && okL(r.morphologies, morph) && okL(r.markets, mkt) && okS(r.subsystems))
    .sort((a, b) => ((rank[a.severity] ?? 9) - (rank[b.severity] ?? 9)) || String(a.rule_id || a.pillar_code || "").localeCompare(String(b.rule_id || b.pillar_code || "")));
  const mandCnt = matched.filter((r) => r.severity === "mandatory").length, seenDl = new Set(), urgent = [];
  for (const r of matched) for (const std of (Array.isArray(r.matched_standards) ? r.matched_standards : [])) {
    if (!std?.deadline || (typeof std.days_left === "number" && std.days_left < 0)) continue; const dk = String(std.id || std.code || std.title || std.deadline);
    if (!seenDl.has(dk)) { seenDl.add(dk); urgent.push({ id: String(std.id || ""), code: String(std.code || "标准"), title: String(std.title || ""), status: String(std.status || ""), deadline: String(std.deadline), days_left: typeof std.days_left === "number" ? std.days_left : 0, url: String(std.url || ""), rule_id: String(r.rule_id || "") }); }
  }
  urgent.sort((a, b) => (a.days_left - b.days_left) || a.deadline.localeCompare(b.deadline));
  const mLbl = mMap[morph] || morph, kLbl = kMap[mkt] || mkt, sLbls = subs.length ? subs.map((s) => sMap[s] || s).join(" / ") : "全部核心子系统（默认全检）";
  const esc = (v) => String(v ?? "").replace(/\|/g, "｜").replace(/\[/g, "［").replace(/\]/g, "］").replace(/\r?\n/g, " ").trim();
  const sevL = { mandatory: "**强制红线**", high: "高优准入", recommended: "推荐对标" };
  const md = ["# 具身智能产品合规与标准对标底稿", "", `- **基准依据**：${String(taxDoc?.guideline_ref || GUIDELINE_FB)}`, `- **生成日期**：${String(taxDoc?.generated_at || new Date().toISOString()).slice(0, 10)}`, `- **本体构型**：${mLbl}（\`${morph}\`）`, `- **目标市场**：${kLbl}（\`${mkt}\`）`, `- **核查子系统**：${sLbls}`, `- **核查结论**：命中 **${matched.length}** 项合规条款（其中强制红线 **${mandCnt}** 项，近期公示窗口 **${urgent.length}** 项）`, ""];
  if (urgent.length) {
    md.push("## 一、近期标准公示与报批窗口（需优先跟进）", "", "| 截止日期 | 剩余天数 | 编号/层级 | 当前阶段 | 标准名称 |", "| :--- | :---: | :--- | :--- | :--- |");
    for (const d of urgent) { const u = safeHttpUrl(d.url); md.push(`| **${esc(d.deadline)}** | 剩 ${d.days_left} 天 | \`${esc(d.code || "标准")}\` | ${esc(d.status || "公示中")} | ${u ? `[${esc(d.title)}](${u.replace(/\)/g, "%29")})` : esc(d.title)} |`); }
    md.push("");
  }
  md.push(urgent.length ? "## 二、分项合规动作与标准对标清单" : "## 一、分项合规动作与标准对标清单", "", "| 规则编号 | 等级 | 体系板块 | 合规控制点 | 工程落地动作与依据标准 |", "| :--- | :--- | :---: | :--- | :--- |");
  if (!matched.length) md.push("| — | — | — | 当前筛选条件下暂无特定规则 | 建议放宽子系统筛选核查全量基线要求 |");
  else for (const r of matched) {
    const refs = r.standard_refs?.length ? r.standard_refs.slice(0, 3).join("；") : (r.matched_standards?.map((s) => s.code || s.title).filter(Boolean).join("；") || "—");
    md.push(`| \`${esc(r.rule_id || "—")}\` | ${sevL[r.severity] || esc(r.severity)} | \`${esc(r.pillar_code || "—")}\` | **${esc(r.title)}** | ${esc(`${r.action || ""}${refs ? `（依据：${refs}）` : ""}`)} |`);
  }
  md.push("");
  const res = { ok: true, query: { morphology: morph, morphology_label: mLbl, market: mkt, market_label: kLbl, subsystems: subs }, matched_rules: matched, mandatory_count: mandCnt, urgent_deadlines: urgent, markdown: md.join("\n") };
  if (taxDoc && typeof taxDoc === "object") { if (!memo) { memo = new Map(); _COMP_MAP.set(taxDoc, memo); } if (memo.size < 64) memo.set(ck, res); }
  return res;
}
async function serveProStream(request, env, kvKey, cors = false) {
  const { value, metadata } = await env.RADAR_KV.getWithMetadata(kvKey, { type: "stream" });
  if (value === null) return jsonResp(cors ? { ok: false, error: "Pro snapshot not yet synced" } : { error: "Pro snapshot not yet synced" }, 404, cors ? { "Access-Control-Allow-Origin": "*" } : {}, request.method);
  return new Response(request.method === "HEAD" ? null : value, { status: 200, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "private, no-store", "X-Radar-Data-Source": "cloudflare-kv-pro", ...(cors ? { "Access-Control-Allow-Origin": "*" } : {}), ...(metadata?.updatedAt ? { "X-Radar-Updated-At": String(metadata.updatedAt) } : {}), ...SEC_HDRS } });
}
const DIAG_MAP = { inflection: "inflection", "开始落地": "inflection", "真商业拐点": "inflection", engineering_gap: "engineering_gap", "卡在工程关": "engineering_gap", stack_shift: "stack_shift", "路线在变": "stack_shift", "底座重构预警": "stack_shift", hype_risk: "hype_risk", "宣传过热": "hype_risk", "伪风口预警": "hype_risk" };
const CHAIN_MAP = { agi_to_ceiling: "agi_to_ceiling", agi: "agi_to_ceiling", tech_to_industry: "tech_to_industry", tech: "tech_to_industry", market_to_reality: "market_to_reality", market: "market_to_reality", standard_to_policy: "standard_to_policy", standard: "standard_to_policy", policy: "standard_to_policy" };
const hayOf = (obj) => { let h = _HAY_MAP.get(obj); if (h === undefined) { h = JSON.stringify(obj).toLowerCase(); _HAY_MAP.set(obj, h); } return h; };
const mkTokMatch = (rawQ) => { const toks = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : []; return (obj) => Boolean(obj && typeof obj === "object" && (!toks.length || toks.every((t) => hayOf(obj).includes(t)))); };
async function handleApiV1(request, env, url, pathname) {
  if (request.method !== "GET" && request.method !== "HEAD") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS", "Access-Control-Allow-Origin": "*" });
  if (!(await authPro(request, env))) return jsonResp({ ok: false, error: "Pro authentication required", upgrade_url: PRO_UPGRADE_URL }, 401, { "Access-Control-Allow-Origin": "*" }, request.method);
  if (API_V1_PRO[pathname]) return serveProStream(request, env, API_V1_PRO[pathname], true);
  const ram = getRam(env), now = Date.now(), apiKey = `api1:${pathname}${url.search}`, hit = ram.get(apiKey);
  if (hit && now < hit.exp) return new Response(request.method === "HEAD" ? null : hit.bytes, { status: 200, headers: API1_HEADERS_OBJ });
  const sendOk = (payload) => {
    const bytes = ENC.encode(JSON.stringify(payload)); if (ram.size < 512) ram.set(apiKey, { bytes, exp: Date.now() + SOFT_TTL });
    return new Response(request.method === "HEAD" ? null : bytes, { status: 200, headers: API1_HEADERS_OBJ });
  }; const sendErr = (payload, status) => jsonResp(payload, status, { "Access-Control-Allow-Origin": "*" }, request.method);
  if (pathname === "/api/v1/pulse") {
    const [boot, meta] = await Promise.all([readSnap(env, url, "bootstrap.json", 60), readSnap(env, url, "meta.json", 60)]);
    const counts = { ...(boot?.counts || {}), ...(meta?.total_projects !== undefined ? { total_projects: meta.total_projects } : {}), ...(meta?.total_items !== undefined ? { total_items: meta.total_items } : {}), ...(meta?.tracks ? { tracks: meta.tracks } : {}), ...(meta?.digests_count ? { digests_count: meta.digests_count } : {}) };
    const topSignals = (Array.isArray(boot?.items) ? boot.items : []).filter((it) => it && typeof it === "object" && it.media_type !== "video").slice(0, 10).map((it) => ({ id: String(it.id || it.project_key || ""), title: String(it.title || ""), code: String(it.std_code || it.plan_code || ""), track: String(it.track || ""), tracks: Array.isArray(it.tracks) ? it.tracks : [], status: String(it.status || ""), org: String(it.org || it.source_name || ""), published_at: String(it.published_at || it.first_seen || ""), summary: String(it.summary || ""), url: String(it.url || "") }));
    return sendOk({ ok: true, generated_at: String(boot?.generated_at || meta?.generated_at || ""), hourly_pulse: boot?.hourly_pulse || meta?.hourly_pulse || null, tab_rollups: boot?.tab_rollups || null, counts, standards_summary: boot?.standards_summary || { total: 0, open_deadlines_count: 0, stage_counts: {} }, cover: boot?.frontpage?.cover || null, open_deadlines: Array.isArray(boot?.frontpage?.deadlines) ? boot.frontpage.deadlines : [], top_signals: topSignals });
  }
  if (pathname === "/api/v1/standards") {
    let doc = await readSnap(env, url, "standards.json", 60);
    if (!doc) {
      const radar = await readSnap(env, url, "radar.json", 60), fb = Array.isArray(radar?.items) ? radar.items.filter((it) => it && typeof it === "object" && it.track === "standard") : [];
      doc = { generated_at: String(radar?.generated_at || ""), total: fb.length, stage_counts: radar?.standards_summary?.stage_counts || {}, level_breakdown: radar?.standards_summary?.level_breakdown || [], deadlines: radar?.standards_summary?.sample_deadlines || [], top_orgs: radar?.standards_summary?.top_orgs_preview || [], top_committees: radar?.standards_summary?.top_committees_preview || [], items: fb };
    }
    const rawItems = Array.isArray(doc?.items) ? doc.items : (Array.isArray(doc?.standards) ? doc.standards : []); let idx = doc ? _STD_IDX.get(doc) : null;
    if (!idx) {
      idx = rawItems.map((it) => ({
        it, st: String(it?.status || "").trim().toLowerCase(),
        org: [it?.org, ...(Array.isArray(it?.drafting_orgs) && it.drafting_orgs.length ? it.drafting_orgs : (it?.drafting_orgs_preview || []))].join("\x00").toLowerCase(),
        hay: [it?.title, it?.std_code, it?.plan_code, it?.status, it?.level, it?.org, it?.summary, ...(Array.isArray(it?.drafting_orgs) ? it.drafting_orgs : [])].join(" ").toLowerCase(),
      })); if (doc) _STD_IDX.set(doc, idx);
    }
    const rawStage = (url.searchParams.get("stage") || "").trim(), rawOrg = (url.searchParams.get("org") || "").trim(), rawQ = (url.searchParams.get("q") || "").trim();
    const sl = (rawStage && rawStage.toLowerCase() !== "all" && rawStage !== "全部") ? rawStage.toLowerCase() : "";
    const ol = (rawOrg && rawOrg.toLowerCase() !== "all" && rawOrg !== "全部") ? rawOrg.toLowerCase() : ""; const toks = rawQ ? rawQ.toLowerCase().split(/\s+/).filter(Boolean) : [];
    const items = (!sl && !ol && !toks.length) ? rawItems : idx.filter((r) => (!sl || r.st === sl) && (!ol || r.org.includes(ol)) && (!toks.length || toks.every((t) => r.hay.includes(t)))).map((r) => r.it);
    return sendOk({ ok: true, generated_at: String(doc?.generated_at || ""), query: { stage: rawStage, org: rawOrg, q: rawQ }, total: Number(doc?.total ?? rawItems.length), count: items.length, stage_counts: doc?.stage_counts && typeof doc.stage_counts === "object" ? doc.stage_counts : {}, level_breakdown: Array.isArray(doc?.level_breakdown) ? doc.level_breakdown : [], deadlines: Array.isArray(doc?.deadlines) ? doc.deadlines : [], top_orgs: Array.isArray(doc?.top_orgs) ? doc.top_orgs : [], top_committees: Array.isArray(doc?.top_committees) ? doc.top_committees : [], items });
  }
  if (pathname === "/api/v1/deadlines") {
    const rawMax = url.searchParams.get("max_days"); let maxDays = null;
    if (rawMax !== null && rawMax.trim() !== "") { maxDays = Number(rawMax); if (!Number.isFinite(maxDays) || maxDays < 0) return sendErr({ ok: false, error: "max_days must be a non-negative number" }, 400); }
    const [boot, radar] = await Promise.all([readSnap(env, url, "bootstrap.json", 60), readSnap(env, url, "radar.json", 60)]); let deadlines = extractDeadlines(boot, radar);
    if (maxDays !== null) deadlines = deadlines.filter((d) => d.days_left <= maxDays);
    return sendOk({ ok: true, generated_at: String(radar?.generated_at || boot?.generated_at || ""), count: deadlines.length, deadlines });
  }
  if (pathname === "/api/v1/theses") {
    const doc = (await readSnap(env, url, "theses.json", 60)) || (await readSnap(env, url, "digests.json", 60)); let theses = Array.isArray(doc?.theses) ? doc.theses : [];
    const lens = (url.searchParams.get("lens") || "").trim().toLowerCase(), cat = (url.searchParams.get("category") || "").trim(), q = (url.searchParams.get("q") || "").trim().toLowerCase();
    if (lens && lens !== "all" && lens !== "全部") theses = theses.filter((t) => [t?.lens, t?.chain_id].some((v) => String(v || "").trim().toLowerCase() === lens) || String(t?.lens_label || "").toLowerCase().includes(lens));
    if (cat && cat.toLowerCase() !== "all" && cat !== "全部") { const cl = cat.toLowerCase(); theses = theses.filter((t) => String(t?.category || "").trim().toLowerCase() === cl); }
    if (q) theses = theses.filter((t) => t && typeof t === "object" && hayOf(t).includes(q));
    return sendOk({ ok: true, updated_at: String(doc?.updated_at || doc?.generated_at || ""), count: theses.length, theses });
  }
  if (pathname === "/api/v1/taxonomy") {
    const pParam = (url.searchParams.get("pillar") || "").trim().toUpperCase();
    if (pParam && pParam !== "ALL" && !/^[A-F](?:,[A-F])*$/.test(pParam)) return sendErr({ ok: false, error: "Invalid pillar parameter (expected A..F)" }, 400);
    const wanted = (pParam && pParam !== "ALL") ? new Set(pParam.split(",")) : null, tax = await readSnap(env, url, "taxonomy.json", 60);
    const pillars = (Array.isArray(tax?.pillars) ? tax.pillars : []).filter((p) => !wanted || wanted.has(String(p?.code || "").toUpperCase()));
    return sendOk({ ok: true, generated_at: String(tax?.generated_at || ""), guideline_ref: String(tax?.guideline_ref || GUIDELINE_FB), summary: tax?.summary && typeof tax.summary === "object" ? tax.summary : {}, pillars });
  }
  if (pathname === "/api/v1/compliance") return sendOk(evalCompliance(await readSnap(env, url, "taxonomy.json", 60), url));
  if (pathname === "/api/v1/framework") {
    const rawDiag = (url.searchParams.get("diagnosis") || "").trim(), rawChain = (url.searchParams.get("chain") || "").trim(), rawQ = (url.searchParams.get("q") || "").trim();
    const wDiag = (rawDiag && rawDiag.toLowerCase() !== "all" && rawDiag !== "全部") ? (DIAG_MAP[rawDiag] || DIAG_MAP[rawDiag.toLowerCase()] || "") : null;
    if (wDiag === "") return sendErr({ ok: false, error: "Invalid diagnosis parameter (expected inflection, engineering_gap, stack_shift, or hype_risk)" }, 400);
    const wChain = (rawChain && rawChain.toLowerCase() !== "all" && rawChain !== "全部") ? (CHAIN_MAP[rawChain.toLowerCase()] || "") : null;
    if (wChain === "") return sendErr({ ok: false, error: "Invalid chain parameter (expected agi_to_ceiling, tech_to_industry, market_to_reality, or standard_to_policy)" }, 400);
    const matches = mkTokMatch(rawQ), fw = await readSnap(env, url, "framework.json", 60), allM = Array.isArray(fw?.cross_matrix) ? fw.cross_matrix : [];
    const diagBk = { inflection: 0, engineering_gap: 0, stack_shift: 0, hype_risk: 0 };
    for (const r of allM) { const c = DIAG_MAP[r?.diagnosis_code] || DIAG_MAP[r?.diagnosis]; if (c && c in diagBk) diagBk[c] += 1; }
    let chains = Array.isArray(fw?.chains) ? fw.chains : [], cross = allM, cases = Array.isArray(fw?.case_decodings) ? fw.case_decodings : [], pol = Array.isArray(fw?.policy_via_standards) ? fw.policy_via_standards : [];
    if (wDiag) cross = cross.filter((r) => (DIAG_MAP[r?.diagnosis_code] || DIAG_MAP[r?.diagnosis] || "") === wDiag);
    if (wChain) { chains = chains.filter((c) => String(c?.id || "") === wChain); cases = cases.filter((c) => String(c?.primary_chain || "") === wChain); if (wChain !== "standard_to_policy") pol = []; }
    if (rawQ) { cross = cross.filter(matches); cases = cases.filter(matches); pol = pol.filter(matches); }
    return sendOk({ ok: true, version: Number(fw?.version || 1), generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""), thesis_statement: String(fw?.thesis_statement || "不能只看单一标准或展厅演示，需要把 AI 大模型进展、工程量产指标、实际交付与融资流向、政策与标准规则放在一起交叉核对。"), query: { diagnosis: wDiag || rawDiag, chain: wChain || rawChain, q: rawQ }, summary: fw?.summary && typeof fw.summary === "object" ? fw.summary : {}, count: cross.length, counts: { chains: chains.length, cross_matrix: cross.length, case_decodings: cases.length, policy_via_standards: pol.length }, diagnosis_breakdown: diagBk, chains, cross_matrix: cross, case_decodings: cases, policy_via_standards: pol });
  }
  if (pathname === "/api/v1/market" || pathname === "/api/v1/ledgers") {
    const isL = pathname === "/api/v1/ledgers";
    const secMap = isL
      ? { "": "all", all: "all", pillars: "pillars", chains: "pillars", cross_verification: "cross_matrix", cross: "cross_matrix", cross_matrix: "cross_matrix", agi_spillover: "agi_spillover", agi: "agi_spillover", shipments_ledger: "shipments", shipments: "shipments", funding_ledger: "funding", funding: "funding", policy_signals: "policy_via_standards", policy: "policy_via_standards", policy_via_standards: "policy_via_standards" }
      : { "": "all", all: "all", shipments: "shipments", shipment: "shipments", funding: "funding", agi: "agi", agi_spillover: "agi" };
    const rawSec = (url.searchParams.get("section") || "").trim().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(secMap, rawSec)) return sendErr({ ok: false, error: isL ? "Invalid section parameter (expected all, pillars, cross_matrix, agi_spillover, shipments, funding, or policy_via_standards)" : "Invalid section parameter (expected shipments, funding, agi, or all)" }, 400);
    const normSec = secMap[rawSec], rawQ = (url.searchParams.get("q") || "").trim(), matches = mkTokMatch(rawQ);
    const fw = await readSnap(env, url, "framework.json", 60), ledgers = fw?.market_ledgers && typeof fw.market_ledgers === "object" ? fw.market_ledgers : {}, rf = ledgers.funding && typeof ledgers.funding === "object" ? ledgers.funding : {};
    const pick = (arr, sec) => (normSec === "all" || normSec === sec) ? (Array.isArray(arr) ? arr : []).filter(matches) : [];
    const shipments = pick(ledgers.shipments, "shipments"), rot = pick(rf.rotation_summary, "funding"), deals = pick(rf.deals, "funding");
    if (!isL) {
      const agi = pick(ledgers.agi_spillover, "agi");
      return sendOk({ ok: true, generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""), section: normSec, query: { section: normSec, q: rawQ }, counts: { shipments: shipments.length, funding_layers: rot.length, funding_deals: deals.length, agi_spillover: agi.length }, shipments, funding: { rotation_summary: rot, deals, live_funding_signals: pick(rf.live_funding_signals, "funding") }, agi_spillover: agi, live_tech_signals: pick(ledgers.live_tech_signals, "agi") });
    }
    const chains = pick(fw?.chains, "pillars"), cross = pick(fw?.cross_matrix, "cross_matrix"), agi = pick(ledgers.agi_spillover, "agi_spillover"), pol = pick(fw?.policy_via_standards, "policy_via_standards");
    return sendOk({ ok: true, canonical_source: "framework.json", version: Number(fw?.version || 1), generated_at: String(fw?.generated_at || ""), updated_at: String(fw?.updated_at || fw?.generated_at || ""), thesis_statement: String(fw?.thesis_statement || ""), section: normSec, query: { section: normSec, q: rawQ }, counts: { chains: chains.length, cross_matrix: cross.length, shipments: shipments.length, funding_deals: deals.length, agi_spillover: agi.length, policy_via_standards: pol.length }, chains, cross_matrix: cross, shipments, funding: { rotation_summary: rot, deals }, agi_spillover: agi, policy_via_standards: pol });
  }
  return sendErr({ ok: false, error: "Unknown API v1 endpoint" }, 404);
}
function parseStripeSig(hdr) {
  if (!hdr) return null; let ts = ""; const v1 = [];
  for (const p of hdr.split(",")) {
    const i = p.indexOf("="); if (i <= 0) continue; const k = p.slice(0, i).trim(), v = p.slice(i + 1).trim();
    if (k === "t" && /^\d+$/.test(v)) ts = v; else if (k === "v1" && /^[0-9a-f]{64}$/i.test(v)) v1.push(v.toLowerCase());
  }
  return (ts && v1.length) ? { timestamp: Number(ts), timestampRaw: ts, v1Sigs: v1 } : null;
}
async function mintProKey(env, { plan, source, sessionId, claimId, doneKey, email = "", extraRecord = {} }) {
  const normPlan = plan === "team_enterprise" ? "team_enterprise" : "pro_annual", seats = normPlan === "team_enterprise" ? 10 : 1;
  const rawKey = `rbt_live_${randomHex(16)}`, keyHash = await sha256Hex(rawKey), now = new Date(), createdAt = now.toISOString(), expiresAt = new Date(now.getTime() + LICENSE_DAYS * 86400 * 1000).toISOString();
  await Promise.all([
    env.RADAR_KV.put(`pro_key:${keyHash}`, JSON.stringify({ active: true, plan: normPlan, seats, created_at: createdAt, expires_at: expiresAt, source, session_id: sessionId, email: String(email || "").slice(0, 160), ...extraRecord })),
    env.RADAR_KV.put(`billing_claim:${claimId}`, JSON.stringify({ raw_key: rawKey, key_hash: keyHash, plan: normPlan, seats, expires_at: expiresAt, claimed: false, created_at: createdAt }), { expirationTtl: CLAIM_TTL }),
    env.RADAR_KV.put(doneKey, JSON.stringify({ key_hash: keyHash, claim_id: claimId, plan: normPlan, seats, expires_at: expiresAt, processed_at: createdAt }), { expirationTtl: WH_DONE_TTL }),
  ]); purgeAuthRam(getRam(env), keyHash);
  console.log(JSON.stringify({ event: "pro_key_minted", source, plan: normPlan, seats, hashPrefix: keyHash.slice(0, 8), claim_id: claimId, expires_at: expiresAt }));
  return { keyHash, plan: normPlan, seats, expiresAt };
}
async function handleBilling(request, env, url, pathname) {
  if (pathname === "/api/billing/plans") {
    if (request.method !== "GET" && request.method !== "HEAD") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
    return jsonResp({ ok: true, checkout_mode: env.STRIPE_SECRET_KEY ? "stripe" : ((env.PAYMENT_LINK_PRO || env.PAYMENT_LINK_TEAM) ? "payment_link" : "concierge"), capabilities: { stripe_checkout: Boolean(env.STRIPE_SECRET_KEY), payment_link_pro: Boolean(env.PAYMENT_LINK_PRO), payment_link_team: Boolean(env.PAYMENT_LINK_TEAM), stripe_webhook: Boolean(env.STRIPE_WEBHOOK_SECRET), lemonsqueezy_webhook: Boolean(env.LEMONSQUEEZY_WEBHOOK_SECRET), instant_key_activation: true }, tiers: BILLING_TIERS }, 200, { "Access-Control-Allow-Origin": "*" }, request.method);
  }
  if (pathname === "/api/billing/checkout") {
    if (request.method !== "POST") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    const body = await request.json().catch(() => null), plan = String(body?.plan || "").trim();
    if (plan !== "pro_annual" && plan !== "team_enterprise") return jsonResp({ ok: false, error: "Invalid plan (expected pro_annual or team_enterprise)" }, 400, { "Access-Control-Allow-Origin": "*" });
    const email = String(body?.email || "").trim().slice(0, 160);
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return jsonResp({ ok: false, error: "Invalid email format" }, 400, { "Access-Control-Allow-Origin": "*" });
    if (env.STRIPE_SECRET_KEY) {
      const cfgPrice = plan === "team_enterprise" ? env.STRIPE_PRICE_TEAM : env.STRIPE_PRICE_PRO, useUsd = String(body?.currency || "").trim().toLowerCase() === "usd";
      const form = new URLSearchParams({ mode: env.STRIPE_CHECKOUT_MODE || "payment", success_url: `${url.origin}/?claim_session={CHECKOUT_SESSION_ID}`, cancel_url: `${url.origin}/?subscribe=1`, "metadata[plan]": plan, "metadata[seats]": plan === "team_enterprise" ? "10" : "1", client_reference_id: plan, "line_items[0][quantity]": "1" });
      if (email) form.set("customer_email", email); if (cfgPrice) form.set("line_items[0][price]", String(cfgPrice));
      else {
        form.set("line_items[0][price_data][currency]", useUsd ? "usd" : "cny");
        form.set("line_items[0][price_data][unit_amount]", String(plan === "team_enterprise" ? (useUsd ? 42900 : 299900) : (useUsd ? 4500 : 29900)));
        form.set("line_items[0][price_data][product_data][name]", plan === "team_enterprise" ? "具身智能与机器人动态 · 机构研报与团队版（年付 10 席位）" : "具身智能与机器人动态 · 深度研报个人订阅（年付 1 席位）");
      }
      const sr = await fetch("https://api.stripe.com/v1/checkout/sessions", { method: "POST", headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, "Content-Type": "application/x-www-form-urlencoded" }, body: form.toString() });
      const sd = await sr.json().catch(() => null);
      return (!sr.ok || !sd?.url) ? jsonResp({ ok: false, error: sd?.error?.message || "Stripe checkout session creation failed" }, 502, { "Access-Control-Allow-Origin": "*" }) : jsonResp({ ok: true, mode: "redirect", plan, session_id: String(sd.id || ""), checkout_url: String(sd.url) }, 200, { "Access-Control-Allow-Origin": "*" });
    }
    const link = plan === "team_enterprise" ? env.PAYMENT_LINK_TEAM : env.PAYMENT_LINK_PRO;
    if (link) {
      let uStr = String(link).trim();
      if (email) { try { const u = new URL(uStr); if (!u.searchParams.has("prefilled_email")) u.searchParams.set("prefilled_email", email); uStr = u.toString(); } catch { /* ignore */ } }
      return jsonResp({ ok: true, mode: "redirect", plan, checkout_url: uStr }, 200, { "Access-Control-Allow-Origin": "*" });
    }
    const orderRef = `ord_${Date.now()}_${randomHex(4)}`, seats = plan === "team_enterprise" ? 10 : 1, amt = plan === "team_enterprise" ? 2999 : 299;
    await env.RADAR_KV.put(`order_intent:${orderRef}`, JSON.stringify({ order_ref: orderRef, plan, seats, amount_cny: amt, email, created_at: new Date().toISOString(), status: "pending_concierge" }), { expirationTtl: ORDER_TTL });
    return jsonResp({ ok: true, mode: "concierge", order_ref: orderRef, plan, seats, amount_cny: amt, message: "订单意向已登记，可复制采购编号联系开通或直接输入订阅码激活。" }, 200, { "Access-Control-Allow-Origin": "*" });
  }
  if (pathname === "/api/billing/claim") {
    if (request.method !== "POST") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
    const body = await request.json().catch(() => null), sid = String(body?.session_id || "").trim();
    if (!/^(?:cs|ls)_[A-Za-z0-9_-]{3,128}$/.test(sid)) return jsonResp({ ok: false, error: "订单凭证编号格式无效" }, 400); const ck = `billing_claim:${sid}`, claim = await kvGetJson(env, ck, 0);
    if (!claim) return jsonResp({ ok: false, error: "未找到待认领的订单凭证，若刚完成支付请稍候重试。" }, 404);
    if (claim.claimed === true || !claim.raw_key) return jsonResp({ ok: false, error: "该订单订阅码已认领展示过一次，明文订阅码仅支持单次提取。" }, 409);
    const rawKey = String(claim.raw_key), keyHash = String(claim.key_hash || (await sha256Hex(rawKey))), plan = String(claim.plan || "pro_annual"), seats = Number(claim.seats || (plan === "team_enterprise" ? 10 : 1)), exp = String(claim.expires_at || "");
    await env.RADAR_KV.put(ck, JSON.stringify({ key_hash: keyHash, plan, seats, expires_at: exp, claimed: true, claimed_at: new Date().toISOString() }), { expirationTtl: CLAIM_TTL });
    const sec = getSignSec(env);
    return jsonResp({ ok: true, pro: true, key: rawKey, plan, seats, expires_at: exp }, 200, (sec && /^[0-9a-f]{64}$/.test(keyHash)) ? { "Set-Cookie": await buildSessionCookie(keyHash, sec) } : {});
  }
  return jsonResp({ ok: false, error: "Unknown billing endpoint" }, 404);
}
async function handleWebhooks(request, env, pathname) {
  if (request.method !== "POST") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
  if (pathname === "/api/webhooks/stripe") {
    const sec = env.STRIPE_WEBHOOK_SECRET || ""; if (!sec) return jsonResp({ ok: false, error: "Stripe webhook secret not configured" }, 503);
    const rawBody = await request.text(), sig = parseStripeSig(request.headers.get("Stripe-Signature") || "");
    if (!sig) return jsonResp({ ok: false, error: "Malformed Stripe-Signature header" }, 401);
    if (Math.abs(Math.floor(Date.now() / 1000) - sig.timestamp) > STRIPE_TOL) return jsonResp({ ok: false, error: "Stripe signature timestamp out of tolerance" }, 401);
    const expected = await hmacSignHex(sec, `${sig.timestampRaw}.${rawBody}`);
    let ok = false; for (const c of sig.v1Sigs) if (await timingSafeStrEqual(c, expected)) { ok = true; break; }
    if (!ok) return jsonResp({ ok: false, error: "Invalid Stripe signature" }, 401);
    let ev; try { ev = JSON.parse(rawBody); } catch { return jsonResp({ ok: false, error: "Invalid JSON payload" }, 400); }
    if (ev?.type !== "checkout.session.completed") return jsonResp({ ok: true, ignored: true, type: String(ev?.type || "") }, 200);
    const sess = ev?.data?.object, sid = String(sess?.id || "").trim();
    if (!/^cs_[A-Za-z0-9_-]{3,128}$/.test(sid)) return jsonResp({ ok: false, error: "Invalid Stripe checkout session id" }, 400);
    if (sess?.payment_status === "unpaid") return jsonResp({ ok: true, pending_payment: true, session_id: sid }, 200);
    const dk = `webhook_done:stripe:${sid}`, ex = await kvGetJson(env, dk, 0);
    if (ex) return jsonResp({ ok: true, idempotent: true, session_id: sid, key_hash: ex.key_hash, plan: ex.plan, expires_at: ex.expires_at }, 200);
    const m = await mintProKey(env, { plan: String(sess?.metadata?.plan || sess?.client_reference_id || "pro_annual").trim(), source: "stripe", sessionId: sid, claimId: sid, doneKey: dk, email: String(sess?.customer_details?.email || sess?.customer_email || "") });
    return jsonResp({ ok: true, minted: true, session_id: sid, key_hash: m.keyHash, plan: m.plan, seats: m.seats, expires_at: m.expiresAt }, 200);
  }
  if (pathname === "/api/webhooks/lemonsqueezy") {
    const sec = env.LEMONSQUEEZY_WEBHOOK_SECRET || ""; if (!sec) return jsonResp({ ok: false, error: "LemonSqueezy webhook secret not configured" }, 503);
    const rawBody = await request.text(), sig = (request.headers.get("X-Signature") || "").trim().toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(sig)) return jsonResp({ ok: false, error: "Malformed X-Signature header" }, 401);
    if (!(await timingSafeStrEqual(sig, await hmacSignHex(sec, rawBody)))) return jsonResp({ ok: false, error: "Invalid LemonSqueezy signature" }, 401);
    let p; try { p = JSON.parse(rawBody); } catch { return jsonResp({ ok: false, error: "Invalid JSON payload" }, 400); }
    const evName = String(p?.meta?.event_name || request.headers.get("X-Event-Name") || "").trim();
    if (evName !== "order_created") return jsonResp({ ok: true, ignored: true, event_name: evName }, 200); const oid = String(p?.data?.id || "").trim();
    if (!/^[A-Za-z0-9_-]{1,120}$/.test(oid)) return jsonResp({ ok: false, error: "Invalid LemonSqueezy order id" }, 400);
    const cid = oid.startsWith("ls_") ? oid : `ls_${oid}`, dk = `webhook_done:lemonsqueezy:${oid}`, ex = await kvGetJson(env, dk, 0);
    if (ex) return jsonResp({ ok: true, idempotent: true, order_id: oid, claim_session_id: cid, key_hash: ex.key_hash, plan: ex.plan, expires_at: ex.expires_at }, 200);
    const plan = (String(p?.meta?.custom_data?.plan || "").trim() === "team_enterprise" || /team|enterprise|机构/.test(String(p?.data?.attributes?.first_order_item?.variant_name || "").toLowerCase())) ? "team_enterprise" : "pro_annual";
    const m = await mintProKey(env, { plan, source: "lemonsqueezy", sessionId: cid, claimId: cid, doneKey: dk, email: String(p?.data?.attributes?.user_email || ""), extraRecord: { order_id: oid } });
    return jsonResp({ ok: true, minted: true, order_id: oid, claim_session_id: cid, key_hash: m.keyHash, plan: m.plan, seats: m.seats, expires_at: m.expiresAt }, 200);
  }
  return jsonResp({ ok: false, error: "Unknown webhook endpoint" }, 404);
}
export default {
  async scheduled(controller, env, ctx) {
    let dispatched = false, dispatchStatus = 0;
    if (env.GH_DISPATCH_TOKEN) {
      try {
        const r = await fetch("https://api.github.com/repos/elizen/embodied-standard-radar/actions/workflows/sync-data.yml/dispatches", { method: "POST", headers: { Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, Accept: "application/vnd.github+json", "Content-Type": "application/json", "User-Agent": "robotics-radar-worker" }, body: JSON.stringify({ ref: "main", inputs: { enrich_details: "false" } }) });
        dispatchStatus = r.status; dispatched = r.ok;
      } catch (e) { console.error(JSON.stringify({ event: "cron_dispatch_error", error: String(e) })); }
    }
    try { const u = new URL("https://robotics.elizen.me/"); await handleRootHtml(new Request(u.toString(), { method: "GET" }), env, ctx, u); } catch (e) { console.error(JSON.stringify({ event: "cron_warm_error", error: String(e) })); }
    console.log(JSON.stringify({ event: "cron_tick", cron: controller?.cron || "", dispatched, dispatch_status: dispatchStatus })); }, async fetch(request, env, ctx) {
    const url = new URL(request.url), pathname = url.pathname;
    try {
      if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: { ...SEC_HDRS, "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, OPTIONS", "Access-Control-Allow-Headers": "Authorization, Content-Type, If-None-Match, Stripe-Signature, X-Signature", "Access-Control-Max-Age": "86400" } });
      if (pathname === "/") return handleRootHtml(request, env, ctx, url); const rootName = pathname.slice(1);
      if (Object.prototype.hasOwnProperty.call(ROOT_TYPES, rootName)) return serveKvResource(request, env, ctx, url, { kvKey: rootName, cachePath: `/${rootName}`, contentType: ROOT_TYPES[rootName] });
      const tm = pathname.match(THUMB_RE);
      if (tm) {
        const vid = tm[1], hi = url.searchParams.get("q") === "max";
        return serveBinaryProxy(request, ctx, `${url.origin}/thumb/${vid}.jpg${hi ? "?q=max" : ""}`, hi ? [`https://i.ytimg.com/vi/${vid}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`, `https://i.ytimg.com/vi/${vid}/mqdefault.jpg`] : [`https://i.ytimg.com/vi/${vid}/mqdefault.jpg`, `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`], "image/jpeg", "public, max-age=2592000, immutable", 2592000, "Thumbnail unavailable");
      }
      if (pathname.startsWith("/fonts/")) return FONT_RE.test(pathname) ? serveBinaryProxy(request, ctx, `${url.origin}${pathname}`, [`https://fonts.gstatic.com${pathname.slice("/fonts".length)}`], "font/woff2", "public, max-age=31536000, immutable", 31536000, "Font unavailable") : notFound();
      if (pathname.startsWith("/data/_sync/")) {
        if (request.method !== "PUT") return jsonResp({ error: "Method not allowed" }, 405, { Allow: "PUT, OPTIONS" });
        if (!(await verifyAdmin(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) return jsonResp({ error: "Unauthorized" }, 401);
        const fn = pathname.slice("/data/_sync/".length); if (!SYNC_FILES.has(fn)) return jsonResp({ error: "Unsupported snapshot file" }, 400);
        if (Number(request.headers.get("Content-Length") || 0) > MAX_BYTES) return jsonResp({ error: "Payload too large" }, 413); const buf = await request.arrayBuffer();
        if (!buf.byteLength || buf.byteLength > MAX_BYTES) return jsonResp({ error: "Invalid payload size" }, 400); const err = validateSyncPayload(fn, new Uint8Array(buf));
        if (err) return jsonResp({ error: err }, 400); const updatedAt = new Date().toISOString(); await env.RADAR_KV.put(fn, buf, { metadata: { updatedAt, bytes: buf.byteLength } });
        const cache = caches.default, ram = getRam(env); ram.delete(`snap:${fn}`); purgeApiRam(ram);
        if (Object.prototype.hasOwnProperty.call(ROOT_TYPES, fn)) { ram.delete(`/${fn}`); bg(ctx, cache.delete(new Request(`${url.origin}/${fn}`, { method: "GET" }))); }
        if (PUBLIC_FILES.has(fn)) { ram.delete(`/data/${fn}`); bg(ctx, cache.delete(new Request(`${url.origin}/data/${fn}`, { method: "GET" }))); }
        if (fn === "bootstrap.json" || fn === "meta.json") { ram.delete("/"); ram.delete("__tpl__"); bg(ctx, cache.delete(rootCacheReq(url.origin))); }
        console.log(JSON.stringify({ event: "sync_updated", file: fn, bytes: buf.byteLength, updatedAt }));
        return jsonResp({ ok: true, file: fn, bytes: buf.byteLength, updated_at: updatedAt });
      }
      if (pathname === "/api/_admin/keys" || pathname.startsWith("/api/_admin/keys/")) {
        if (!(await verifyAdmin(request.headers.get("Authorization") || "", env.INGEST_TOKEN || ""))) return jsonResp({ error: "Unauthorized" }, 401); const ram = getRam(env);
        if (request.method === "PUT" && pathname === "/api/_admin/keys") {
          const b = await request.json().catch(() => null); if (!b || !/^[0-9a-f]{64}$/.test(String(b.hash || ""))) return jsonResp({ error: "Invalid key hash" }, 400);
          const rec = { active: b.active !== false, plan: String(b.plan || "pro_annual"), seats: Number(b.seats || 1), note: String(b.note || "").slice(0, 120), created_at: String(b.created_at || new Date().toISOString()), expires_at: String(b.expires_at || "") };
          await env.RADAR_KV.put(`pro_key:${b.hash}`, JSON.stringify(rec)); purgeAuthRam(ram, b.hash);
          console.log(JSON.stringify({ event: "pro_key_registered", hashPrefix: b.hash.slice(0, 8), expires_at: rec.expires_at }));
          return jsonResp({ ok: true, hash: b.hash, expires_at: rec.expires_at });
        }
        if (request.method === "DELETE" && pathname.startsWith("/api/_admin/keys/")) {
          const hash = pathname.slice("/api/_admin/keys/".length).trim(); if (!/^[0-9a-f]{64}$/.test(hash)) return jsonResp({ error: "Invalid hash" }, 400);
          await env.RADAR_KV.delete(`pro_key:${hash}`); purgeAuthRam(ram, hash);
          return jsonResp({ ok: true, revoked: hash });
        }
        return jsonResp({ error: "Method not allowed" }, 405);
      }
      if (pathname === "/api/auth/activate") {
        if (request.method !== "POST") return jsonResp({ error: "Method not allowed" }, 405); const b = await request.json().catch(() => null), k = String(b?.key || "").trim();
        if (!k || k.length < 12 || k.length > 128) return jsonResp({ ok: false, error: "订阅码格式无效" }, 400); const h = await sha256Hex(k), rec = await lookupProKey(env, h);
        if (!rec) return jsonResp({ ok: false, error: "订阅码无效或已过期" }, 401); const sec = getSignSec(env);
        return jsonResp({ ok: true, pro: true, plan: rec.plan || "pro_annual", seats: rec.seats || 1, expires_at: rec.expires_at || "" }, 200, sec ? { "Set-Cookie": await buildSessionCookie(h, sec) } : {});
      }
      if (pathname === "/api/auth/session") {
        if (request.method !== "GET") return jsonResp({ error: "Method not allowed" }, 405); const a = await authPro(request, env);
        return a ? jsonResp({ pro: true, plan: a.record.plan || "pro_annual", seats: a.record.seats || 1, expires_at: a.record.expires_at || "" }, 200) : jsonResp({ pro: false }, 200);
      }
      if (pathname === "/api/auth/logout") return request.method !== "POST" ? jsonResp({ error: "Method not allowed" }, 405) : jsonResp({ ok: true, pro: false }, 200, { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` });
      if (PRO_ROUTES[pathname]) return (request.method !== "GET" && request.method !== "HEAD") ? jsonResp({ error: "Method not allowed" }, 405) : ((await authPro(request, env)) ? serveProStream(request, env, PRO_ROUTES[pathname], false) : jsonResp({ error: "Pro subscription required" }, 401));
      if (pathname === "/api/leads/subscribe") {
        if (request.method !== "POST") return jsonResp({ ok: false, error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS", "Access-Control-Allow-Origin": "*" });
        const b = await request.json().catch(() => null), email = String(b?.email || "").trim().toLowerCase();
        if (!email || email.length > 160 || !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(email)) return jsonResp({ ok: false, error: "请输入有效的邮箱地址" }, 400, { "Access-Control-Allow-Origin": "*" });
        const eh = await sha256Hex(email), lk = `lead:${eh}`, ex = await kvGetJson(env, lk, 0), nowIso = new Date().toISOString();
        await env.RADAR_KV.put(lk, JSON.stringify({ email, email_hash: eh, source: String(b?.source || "weekly_summary").trim().slice(0, 64), created_at: ex?.created_at || nowIso, updated_at: nowIso, active: true }));
        return jsonResp({ ok: true, already_subscribed: Boolean(ex), message: "已登记邮箱，每周日免费发送一期重点汇总。" }, 200, { "Access-Control-Allow-Origin": "*" });
      }
      if (pathname.startsWith("/api/v1/")) return handleApiV1(request, env, url, pathname); if (pathname.startsWith("/api/billing/")) return handleBilling(request, env, url, pathname);
      if (pathname.startsWith("/api/webhooks/")) return handleWebhooks(request, env, pathname);
      if (pathname.startsWith("/data/")) {
        const fn = pathname.slice("/data/".length); if (!PUBLIC_FILES.has(fn) && (request.method === "GET" || request.method === "HEAD")) return notFound();
        return serveKvResource(request, env, ctx, url, { kvKey: fn, cachePath: `/data/${fn}`, contentType: "application/json; charset=utf-8", coldJson: fn === "wire.json" ? { generated_at: "", items: [] } : null });
      }
      return fetch(request);
    } catch (e) {
      console.error(JSON.stringify({ event: "worker_error", path: pathname, method: request.method, error: e instanceof Error ? e.message : String(e) }));
      return jsonResp({ error: "Internal server error" }, 500);
    } }, };
