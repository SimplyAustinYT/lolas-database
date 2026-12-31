// SPDX-License-Identifier: GPL-3.0-only
// LOLAS player-history gatekeeper: GET /history/<Steam app ID>
//   -> {"app": "730", "daily": [[day, avg, peak], ...], "hourly": [[utc, count], ...]}
// One game per request, 20 requests a minute per visitor; nothing else is served.
const SITES = ["https://lolasdatabase.com", "https://www.lolasdatabase.com", "https://simplyaustin.club", "https://simplyaustinyt.github.io"];
const SHARDS = 1000;

function headers(origin, extra = {}) {
  return {
    "Access-Control-Allow-Origin": SITES.includes(origin) ? origin : SITES[0],
    "Access-Control-Allow-Methods": "GET",
    "Vary": "Origin",
    "X-Content-Type-Options": "nosniff",
    ...extra,
  };
}
const json = (body, status, origin, extra) =>
  new Response(JSON.stringify(body), { status, headers: headers(origin, { "Content-Type": "application/json", ...extra }) });

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: headers(origin) });
    const m = url.pathname.match(/^\/history\/(\d{1,10})$/);
    if (request.method !== "GET" || !m) return json({ error: "not found" }, 404, origin);

    // the per-visitor limit is what stops the whole history being taken at once: without it, serve nothing
    if (!env.PER_VISITOR) return json({ error: "temporarily unavailable" }, 503, origin);
    const visitor = request.headers.get("CF-Connecting-IP") || "unknown";
    const { success } = await env.PER_VISITOR.limit({ key: visitor });
    if (!success) return json({ error: "too many requests: please slow down" }, 429, origin, { "Retry-After": "60" });

    const app = m[1];
    const shard = await env.ASSETS.fetch(new Request(new URL(`/h/${Number(app) % SHARDS}.json`, url.origin)));
    if (!shard.ok) return json({ error: "not found" }, 404, origin);
    const rec = (await shard.json())[app];
    if (!rec) return json({ error: "no history for this game yet" }, 404, origin);
    const daily = Array.isArray(rec) ? rec : rec.d || [];
    const hourly = Array.isArray(rec) ? [] : rec.h || [];
    return json({ app, daily, hourly }, 200, origin, { "Cache-Control": "private, max-age=3600" });
  },
};
