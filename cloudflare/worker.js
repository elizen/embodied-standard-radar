/**
 * Embodied AI & Standard Radar — Edge Data & Pro Subscription Auth Worker
 *
 * Routes on robotics.elizen.me:
 *  - GET  /data/{meta,radar,changes,digests,wire}.json -> Public free layer from RADAR_KV
 *  - GET  /data/{sources,feedback_profile,pro-*}.json  -> Strict HTTP 404
 *  - PUT  /data/_sync/<file>                           -> Bearer INGEST_TOKEN -> write to RADAR_KV
 *  - PUT  /api/_admin/keys                             -> Bearer INGEST_TOKEN -> register Pro key hash
 *  - DELETE /api/_admin/keys/<hash>                    -> Bearer INGEST_TOKEN -> revoke Pro key
 *  - POST /api/auth/activate                           -> Validate Access Key -> set HttpOnly Pro cookie
 *  - GET  /api/auth/session                            -> Check active Pro session
 *  - POST /api/auth/logout                             -> Clear Pro session cookie
 *  - GET  /api/pro/{standards,digests}.json            -> Strictly authenticated Pro payloads from KV
 */

const PUBLIC_FILES = new Set([
  "meta.json",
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

const MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
const SESSION_COOKIE = "radar_pro_session";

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

  // 1. Check Authorization: Bearer rbt_live_...
  const auth = request.headers.get("Authorization") || "";
  if (auth.startsWith("Bearer ")) {
    const provided = auth.slice(7).trim();
    if (provided) {
      const hash = await sha256Hex(provided);
      const record = await lookupActiveProKey(env, hash);
      if (record) return { hash, record };
    }
  }

  // 2. Check HttpOnly signed session cookie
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

export default {
  async fetch(request, env) {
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

      // 3. Subscriber Auth Endpoints: /api/auth/{activate,session,logout}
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
        const maxAgeSec = 30 * 86400; // 30-day rolling browser session (still re-checks KV on every Pro fetch)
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

      // 4. Strictly Authenticated Pro Data Endpoints: /api/pro/{standards,digests}.json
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

      // 5. Public free data reads: GET/HEAD /data/<file>
      if (pathname.startsWith("/data/")) {
        if (request.method !== "GET" && request.method !== "HEAD") {
          return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
        }
        const filename = pathname.slice("/data/".length);
        if (!PUBLIC_FILES.has(filename)) {
          return notFoundResponse();
        }
        const { value, metadata } = await env.RADAR_KV.getWithMetadata(filename, { type: "stream" });
        if (value !== null) {
          const updatedAt = metadata && typeof metadata.updatedAt === "string" ? metadata.updatedAt : "";
          const headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
            "X-Radar-Data-Source": "cloudflare-kv",
            "Access-Control-Allow-Origin": "*",
            ...COMMON_SECURITY_HEADERS,
          };
          if (updatedAt) {
            headers["X-Radar-Updated-At"] = updatedAt;
            headers["ETag"] = `"kv-${filename}-${updatedAt}"`;
          }
          return new Response(request.method === "HEAD" ? null : value, { status: 200, headers });
        }

        // Cold-start fallback for wire.json (return clean empty wire if not synced yet)
        if (filename === "wire.json") {
          return jsonResponse({ generated_at: "", items: [] }, 200, { "Access-Control-Allow-Origin": "*" });
        }

        const originResp = await fetch(request);
        const fallbackHeaders = new Headers(originResp.headers);
        fallbackHeaders.set("X-Radar-Data-Source", "pages-fallback");
        fallbackHeaders.set("Cache-Control", "public, max-age=60");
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
