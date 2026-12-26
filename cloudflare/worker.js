/**
 * Embodied AI & Standard Radar — Edge Data Layer Worker
 *
 * Serves hourly-refreshed public radar snapshots directly from Cloudflare KV
 * on `robotics.elizen.me/data/*`, decoupling hourly database/data refreshes
 * from infrequent Cloudflare Pages static website deployments.
 *
 * - GET  /data/{meta,radar,changes,digests}.json  -> stream from RADAR_KV (fallback to static origin)
 * - GET  /data/sources.json, feedback_profile.json -> strict HTTP 404 (front-of-house sanitization)
 * - PUT  /data/_sync/{meta,radar,changes,digests}.json -> Bearer INGEST_TOKEN -> write to RADAR_KV
 */

const PUBLIC_FILES = new Set([
  "meta.json",
  "radar.json",
  "changes.json",
  "digests.json",
]);

const MAX_PAYLOAD_BYTES = 16 * 1024 * 1024; // 16 MiB safety bound (KV limit is 25 MiB)

const COMMON_SECURITY_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
};

async function verifyBearerToken(authHeader, expectedSecret) {
  if (!authHeader || !expectedSecret || !authHeader.startsWith("Bearer ")) {
    return false;
  }
  const provided = authHeader.slice(7).trim();
  if (!provided) return false;
  const encoder = new TextEncoder();
  const [providedHash, expectedHash] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(provided)),
    crypto.subtle.digest("SHA-256", encoder.encode(expectedSecret)),
  ]);
  return crypto.subtle.timingSafeEqual(providedHash, expectedHash);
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const pathname = url.pathname;

    try {
      // CORS preflight
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: {
            ...COMMON_SECURITY_HEADERS,
            "Access-Control-Allow-Methods": "GET, HEAD, PUT, OPTIONS",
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
        const ok = await verifyBearerToken(
          request.headers.get("Authorization") || "",
          env.INGEST_TOKEN || ""
        );
        if (!ok) {
          console.log(JSON.stringify({ event: "sync_unauthorized", path: pathname }));
          return jsonResponse({ error: "Unauthorized" }, 401);
        }

        const filename = pathname.slice("/data/_sync/".length);
        if (!PUBLIC_FILES.has(filename)) {
          return jsonResponse({ error: "Unsupported public snapshot file" }, 400);
        }

        const contentLenHeader = request.headers.get("Content-Length");
        if (contentLenHeader && Number(contentLenHeader) > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Payload too large" }, 413);
        }

        const buf = await request.arrayBuffer();
        if (buf.byteLength === 0 || buf.byteLength > MAX_PAYLOAD_BYTES) {
          return jsonResponse({ error: "Invalid payload size" }, 400);
        }

        // Fast structural sanity check: public radar snapshots are JSON objects
        const bytes = new Uint8Array(buf);
        let firstNonWs = 0;
        while (firstNonWs < bytes.length && bytes[firstNonWs] <= 32) {
          firstNonWs += 1;
        }
        if (firstNonWs >= bytes.length || bytes[firstNonWs] !== 0x7b /* '{' */) {
          return jsonResponse({ error: "Payload must be a JSON object" }, 400);
        }

        const updatedAt = new Date().toISOString();
        await env.RADAR_KV.put(filename, buf, {
          metadata: {
            updatedAt,
            bytes: buf.byteLength,
          },
        });

        console.log(
          JSON.stringify({
            event: "sync_updated",
            file: filename,
            bytes: buf.byteLength,
            updatedAt,
          })
        );
        return jsonResponse({
          ok: true,
          file: filename,
          bytes: buf.byteLength,
          updated_at: updatedAt,
        });
      }

      // 2. Public data reads: GET/HEAD /data/<file>
      if (pathname.startsWith("/data/")) {
        if (request.method !== "GET" && request.method !== "HEAD") {
          return jsonResponse({ error: "Method not allowed" }, 405, { Allow: "GET, HEAD, OPTIONS" });
        }

        const filename = pathname.slice("/data/".length);
        // Strictly block backstage JSONs (sources.json, feedback_profile.json) and unknown paths
        if (!PUBLIC_FILES.has(filename)) {
          return notFoundResponse();
        }

        const { value, metadata } = await env.RADAR_KV.getWithMetadata(filename, {
          type: "stream",
        });

        if (value !== null) {
          const updatedAt =
            metadata && typeof metadata.updatedAt === "string" ? metadata.updatedAt : "";
          const headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": "public, max-age=60, stale-while-revalidate=300",
            "X-Radar-Data-Source": "cloudflare-kv",
            ...COMMON_SECURITY_HEADERS,
          };
          if (updatedAt) {
            headers["X-Radar-Updated-At"] = updatedAt;
            headers["ETag"] = `"kv-${filename}-${updatedAt}"`;
          }
          return new Response(request.method === "HEAD" ? null : value, {
            status: 200,
            headers,
          });
        }

        // Cold-start fallback: pass through to underlying Cloudflare Pages static asset
        const originResp = await fetch(request);
        const fallbackHeaders = new Headers(originResp.headers);
        fallbackHeaders.set("X-Radar-Data-Source", "pages-fallback");
        fallbackHeaders.set("Cache-Control", "public, max-age=60");
        return new Response(request.method === "HEAD" ? null : originResp.body, {
          status: originResp.status,
          headers: fallbackHeaders,
        });
      }

      // Any unmatched route passes through to Cloudflare Pages origin
      return fetch(request);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      console.error(
        JSON.stringify({
          event: "worker_error",
          path: pathname,
          method: request.method,
          error: message,
        })
      );
      return jsonResponse({ error: "Internal server error" }, 500);
    }
  },
};
