/**
 * Embodied AI & Standard Radar — Edge Performance, Data & Pro Auth Worker
 *
 * Routes on robotics.elizen.me:
 *  - GET  /                                            -> Edge HTML with injected __RADAR_BOOT__ + PoP Cache (Single RTT!)
 *  - GET  /thumb/<11-char-yt-id>.jpg                   -> China-accessible cached YouTube thumbnail proxy (30d immutable)
 *  - GET  /data/{meta,bootstrap,videos,radar,changes,digests,wire}.json -> PoP-cached public layer from RADAR_KV (+ ETag 304)
 *  - GET  /data/{sources,feedback_profile,pro-*}.json  -> Strict HTTP 404
 *  - PUT  /data/_sync/<file>                           -> Bearer INGEST_TOKEN -> write to RADAR_KV & purge PoP cache
 *  - PUT  /api/_admin/keys                             -> Bearer INGEST_TOKEN -> register Pro key hash
 *  - DELETE /api/_admin/keys/<hash>                    -> Bearer INGEST_TOKEN -> revoke Pro key
 *  - POST /api/auth/activate                           -> Validate Access Key -> set HttpOnly Pro cookie
 *  - GET  /api/auth/session                            -> Check active Pro session
 *  - POST /api/auth/logout                             -> Clear Pro session cookie
 *  - GET  /api/pro/{standards,digests}.json            -> Strictly authenticated Pro payloads from KV
 */

const PUBLIC_FILES = new Set([
  "meta.json",
  "bootstrap.json",
  "videos.json",
  "radar.json",
  "changes.json",
  "digests.json",
  "wire.json",
]);

const SYNC_FILES = new Set([
  ...PUBLIC_FILES,
  "pro-standards.json",
  "pro-digests.json",
]);

const PRO_ROUTES = {
  "/api/pro/standards.json": "pro-standards.json",
  "/api/pro/digests.json": "pro-digests.json",
};

const THUMB_RE = /^\/thumb\/([A-Za-z0-9_-]{11})\.jpg$/;
const FONT_RE = /^\/fonts\/s\/(notoserifsc|inter|newsreader|ibmplexmono)\/v[0-9]+\/[A-Za-z0-9._-]+\.woff2$/;
const MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
const SESSION_COOKIE = "radar_pro_session";
const DATA_CACHE_CONTROL = "public, max-age=120, s-maxage=1800, stale-while-revalidate=3600";
const HTML_CACHE_CONTROL = "public, max-age=30, s-maxage=1800, stale-while-revalidate=3600";
const THUMB_CACHE_CONTROL = "public, max-age=2592000, immutable";
const FONT_CACHE_CONTROL = "public, max-age=31536000, immutable";

const COMMON_SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
};

async function sha256Hex(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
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
  return crypto.subtle.timingSafeEqual(ha, hb);
}

async function verifyAdminBearer(authHeader, expectedSecret) {
  if (!authHeader || !expectedSecret || !authHeader.startsWith("Bearer ")) return false;
  return timingSafeStrEqual(authHeader.slice(7).trim(), expectedSecret);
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

function jsonResponse(payload, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...COMMON_SECURITY_HEADERS,
      ...extraHeaders,
    },
  });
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

async function lookupActiveProKey(env, keyHash) {
  if (!keyHash || !/^[0-9a-f]{64}$/.test(keyHash)) return null;
  const raw = await env.RADAR_KV.get(`pro_key:${keyHash}`, { type: "json" });
  if (!raw || raw.active !== true) return null;
  if (raw.expires_at) {
    const expMs = Date.parse(raw.expires_at);
    if (!Number.isNaN(expMs) && Date.now() > expMs) return null;
  }
  return raw;
}

async function authenticateProRequest(request, env) {
  const secret = env.INGEST_TOKEN || "";
  if (!secret) return null;

  const auth = request.headers.get("Authorization") || "";
  if (auth.startsWith("Bearer ")) {
    const provided = auth.slice(7).trim();
    if (provided) {
      const hash = await sha256Hex(provided);
      const record = await lookupActiveProKey(env, hash);
      if (record) return { hash, record };
    }
  }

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
  return { hash: keyHash, record };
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

  const dlCount = Number(boot.standards_summary?.open_deadlines_count || 0);
  const hasWeekly = Boolean(boot.has_weekly_digest);
  const whisperText = `${hasWeekly ? "最新一期深度周报全文开放试读" : "深度周报与标准图谱"}${dlCount ? ` · 近期有 ${dlCount} 项标准处于公示期` : ""}`;

  const flashFallbacks = items
    .filter((it) => SSR_FLASH_RE.test(`${it.source_name || ""} ${it.title || ""}`) && it.track !== "standard" && it.track !== "policy")
    .slice(0, 5);
  const hasRealWire = Array.isArray(boot.wire) && boot.wire.length > 0;
  const wireCards = (hasRealWire ? boot.wire : flashFallbacks).slice(0, 8);
  const flashIds = hasRealWire ? new Set() : new Set(flashFallbacks.map((x) => x.id));
  const shownRows = coreDocs.filter((it) => !flashIds.has(it.id)).slice(0, 16);

  const fp = boot.frontpage && typeof boot.frontpage === "object" ? boot.frontpage : null;
  const edNotes = (fp && fp.editor_notes && typeof fp.editor_notes === "object") ? fp.editor_notes : {};

  let topHtml = "";
  if (fp && (fp.cover || fp.featured_video || (Array.isArray(fp.deadlines) && fp.deadlines.length))) {
    let coverHtml = "";
    if (fp.cover) {
      const c = fp.cover;
      const metaBits = [
        c.free_full ? "免费全文" : "Pro 会员",
        c.reading_time_min ? `约 ${c.reading_time_min} 分钟阅读` : "",
        c.date_range || "",
      ].filter(Boolean).join(" · ");
      const anchorsHtml = Array.isArray(c.anchors) && c.anchors.length
        ? `<div class="fp-anchors">${c.anchors.map((a) => `<span class="fp-anchor-chip">${escHtml(a)}</span>`).join("")}</div>`
        : "";
      const deckHtml = c.deck ? `<p class="fp-deck">${escHtml(c.deck)}</p>` : "";
      coverHtml = `<article class="fp-cover"><div class="fp-kicker-row"><span class="fp-kicker">${escHtml(c.kicker || "深度专题")}</span><span class="fp-kicker-meta">${escHtml(metaBits)}</span></div><h1 class="fp-title" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">${escHtml(c.headline || "")}</h1>${deckHtml}${anchorsHtml}<div class="fp-actions"><button type="button" class="fp-cta-primary" data-ssr-report-tab="${escHtml(c.period || "special")}" data-ssr-report-key="${escHtml(c.key || "")}">阅读封面专题全文 →</button><button type="button" class="text-btn is-muted" data-ssr-report-tab="weekly">本周周报试读 →</button></div></article>`;
    } else {
      coverHtml = `<article class="fp-cover"><div class="hero-eyebrow">EMBODIED AI &amp; STANDARDS · 公开动态免费开放</div><h1 class="fp-title">具身智能与标准动态</h1><p class="fp-deck">持续追踪标委会、国家与行业标准、部委政策、头部本体企业与前沿研究。</p></article>`;
    }

    let dlHtml = "";
    if (Array.isArray(fp.deadlines) && fp.deadlines.length) {
      const dlRows = fp.deadlines.slice(0, 3).map((d) => {
        const sub = [d.code, d.org, d.drafting_orgs_count ? `${d.drafting_orgs_count} 家起草` : ""].filter(Boolean).join(" · ");
        return `<button type="button" class="fp-dl-row" data-ssr-deadline-id="${escHtml(d.id || "")}" data-ssr-deadline-url="${escHtml(d.url || "")}"><span class="fp-dl-days${Number(d.days_left) <= 10 ? " is-urgent" : ""}">剩 ${escHtml(d.days_left ?? 0)} 天</span><div class="fp-dl-body"><div class="fp-dl-title">${escHtml(d.title || "")}</div><div class="fp-dl-meta">${escHtml(sub)}</div></div></button>`;
      }).join("");
      dlHtml = `<div class="fp-deadlines"><div class="fp-aside-head"><span class="fp-aside-title">正在公示 · 截止倒计时</span><button type="button" class="text-btn is-muted" data-ssr-std-sub="deadlines">全部 →</button></div>${dlRows}</div>`;
    }

    let vidHtml = "";
    if (fp.featured_video && fp.featured_video.video_id) {
      const fv = fp.featured_video;
      const vid = String(fv.video_id);
      const takeaway = fv.takeaway || fv.summary || "";
      const takeHtml = takeaway ? `<p class="fp-video-takeaway">${escHtml(takeaway)}</p>` : "";
      vidHtml = `<article class="fp-video" data-ssr-featured-video="${escHtml(vid)}"><div class="fp-video-thumb"><img src="/thumb/${escHtml(vid)}.jpg?q=max" alt="${escHtml(fv.title || "")}" decoding="async" /><div class="vf-play-veil"><div class="fp-play-btn"><span class="vg-mini-tri"></span></div><span class="vf-corner-tag">${escHtml(`${fv.status || "精选访谈"} · ${fv.org || ""}`)}</span></div></div><div class="fp-video-title">${escHtml(fv.title || "")}</div>${takeHtml}</article>`;
    }

    let dossiersHtml = "";
    if (Array.isArray(fp.dossiers) && fp.dossiers.length) {
      const cards = fp.dossiers.slice(0, 3).map((card) => {
        const attr = card.kind === "standards"
          ? `data-ssr-std-sub="${escHtml(card.target_tab || "coalitions")}"`
          : `data-ssr-report-tab="${escHtml(card.target_tab || "weekly")}" data-ssr-report-key="${escHtml(card.key || "")}"`;
        const desc = card.desc ? `<p class="fp-d-desc">${escHtml(card.desc)}</p>` : "";
        return `<button type="button" class="fp-dossier-card" ${attr}><div class="fp-d-kicker">${escHtml(card.kicker || "深度栏目")}</div><div class="fp-d-title">${escHtml(card.title || "")}</div>${desc}<span class="fp-d-arrow">进入阅读 →</span></button>`;
      }).join("");
      dossiersHtml = `<section class="fp-dossiers">${cards}</section>`;
    }

    topHtml = `<section class="frontpage-grid">${coverHtml}<aside class="fp-aside">${dlHtml}${vidHtml}</aside></section>${dossiersHtml}<div class="stream-head"><h2 class="stream-title">实时动态流</h2><span class="stream-sub">公开信息持续收录 · 点击标签交叉筛选</span></div>`;
  } else {
    topHtml = `<section class="hero"><div class="hero-eyebrow">EMBODIED AI &amp; STANDARDS · 公开动态免费开放</div><h1 class="hero-h1">具身智能与标准动态</h1><p class="hero-lead">持续追踪标委会、国家与行业标准、部委政策、头部本体企业与前沿研究。所有公开动态均可免费浏览与检索；完整标准库图谱与往期深度研报向订阅会员开放。</p></section>`;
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
  if (ctx && typeof ctx.waitUntil === "function") {
    ctx.waitUntil(cache.put(cacheKey, response.clone()).catch(() => {}));
  }
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : response;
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
  if (ctx && typeof ctx.waitUntil === "function") {
    ctx.waitUntil(cache.put(cacheKey, resp.clone()).catch(() => {}));
  }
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
  if (ctx && typeof ctx.waitUntil === "function") {
    ctx.waitUntil(cache.put(cacheKey, resp.clone()).catch(() => {}));
  }
  return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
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
            "Access-Control-Allow-Methods": "GET, HEAD, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Authorization, Content-Type",
            "Access-Control-Max-Age": "86400",
          },
        });
      }

      // 0a. Edge HTML shell with zero-RTT __RADAR_BOOT__ injection
      if (pathname === "/") {
        return handleRootHtml(request, env, ctx, url);
      }

      // 0b. China-accessible YouTube thumbnail proxy (strict 11-char ID whitelist, zero SSRF)
      const thumbMatch = pathname.match(THUMB_RE);
      if (thumbMatch) {
        return handleThumbProxy(request, ctx, url, thumbMatch[1]);
      }

      // 0c. China-accessible webfont slice proxy (strict family/version/filename whitelist, zero SSRF)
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
        const bytes = new Uint8Array(buf);
        let firstNonWs = 0;
        while (firstNonWs < bytes.length && bytes[firstNonWs] <= 32) firstNonWs += 1;
        if (firstNonWs >= bytes.length || bytes[firstNonWs] !== 0x7b) {
          return jsonResponse({ error: "Payload must be a JSON object" }, 400);
        }

        const updatedAt = new Date().toISOString();
        await env.RADAR_KV.put(filename, buf, {
          metadata: { updatedAt, bytes: buf.byteLength },
        });

        // Best-effort purge of local PoP edge cache for instant freshness after sync
        if (ctx && typeof ctx.waitUntil === "function") {
          const cache = caches.default;
          ctx.waitUntil(cache.delete(new Request(`${url.origin}/data/${filename}`, { method: "GET" })).catch(() => {}));
          if (filename === "bootstrap.json" || filename === "meta.json") {
            ctx.waitUntil(cache.delete(new Request(`${url.origin}/`, { method: "GET" })).catch(() => {}));
          }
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
        const maxAgeSec = 30 * 86400;
        const expSec = Math.floor(Date.now() / 1000) + maxAgeSec;
        const sig = await hmacSignHex(env.INGEST_TOKEN || "", `${keyHash}.${expSec}`);
        const cookieVal = `${SESSION_COOKIE}=${keyHash}.${expSec}.${sig}; Path=/; Max-Age=${maxAgeSec}; HttpOnly; Secure; SameSite=Lax`;
        return jsonResponse(
          { ok: true, pro: true, expires_at: record.expires_at || "" },
          200,
          { "Set-Cookie": cookieVal }
        );
      }

      if (pathname === "/api/auth/session") {
        if (request.method !== "GET") return jsonResponse({ error: "Method not allowed" }, 405);
        const auth = await authenticateProRequest(request, env);
        if (!auth) return jsonResponse({ pro: false }, 200);
        return jsonResponse({ pro: true, expires_at: auth.record.expires_at || "" }, 200);
      }

      if (pathname === "/api/auth/logout") {
        if (request.method !== "POST") return jsonResponse({ error: "Method not allowed" }, 405);
        return jsonResponse(
          { ok: true, pro: false },
          200,
          { "Set-Cookie": `${SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` }
        );
      }

      // 4. Strictly Authenticated Pro Data Endpoints (NEVER cached): /api/pro/{standards,digests}.json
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

      // 5. Public free data reads with PoP Cache + ETag 304: GET/HEAD /data/<file>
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
          const etag = updatedAt ? `"kv-${filename}-${updatedAt}"` : "";
          if (etagMatches(ifNoneMatch, etag)) {
            return new Response(null, {
              status: 304,
              headers: {
                ETag: etag,
                "Cache-Control": DATA_CACHE_CONTROL,
                "X-Radar-Cache": "MISS",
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
            ...COMMON_SECURITY_HEADERS,
          };
          if (updatedAt) headers["X-Radar-Updated-At"] = updatedAt;
          if (etag) headers["ETag"] = etag;
          const resp = new Response(value, { status: 200, headers });
          if (ctx && typeof ctx.waitUntil === "function") {
            ctx.waitUntil(cache.put(cacheKey, resp.clone()).catch(() => {}));
          }
          return request.method === "HEAD" ? new Response(null, { status: 200, headers }) : resp;
        }

        // Cold-start fallback for wire.json (cached 60s to prevent repeated slow misses)
        if (filename === "wire.json") {
          const wireResp = jsonResponse({ generated_at: "", items: [] }, 200, {
            "Cache-Control": "public, max-age=60, s-maxage=120",
            "X-Radar-Cache": "MISS",
            "Access-Control-Allow-Origin": "*",
          });
          if (ctx && typeof ctx.waitUntil === "function") {
            ctx.waitUntil(cache.put(cacheKey, wireResp.clone()).catch(() => {}));
          }
          return wireResp;
        }

        const originResp = await fetch(request);
        const fallbackHeaders = new Headers(originResp.headers);
        fallbackHeaders.set("X-Radar-Data-Source", "pages-fallback");
        fallbackHeaders.set("Cache-Control", "public, max-age=60, s-maxage=120");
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
