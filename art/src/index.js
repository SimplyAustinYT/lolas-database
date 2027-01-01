// SPDX-License-Identifier: GPL-3.0-only
// Serves the site's platform art. Pictures load on lolasdatabase.com's own pages (or when opened
// directly); other sites embedding them get a 403. The pictures themselves are all rights reserved.
const SITES = ["https://lolasdatabase.com", "https://www.lolasdatabase.com"];

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET" && request.method !== "HEAD") return new Response("", { status: 405 });
    if (!/^\/(banner|logo|fanart|console)\/[a-z0-9-]+\.webp$/.test(url.pathname)) return new Response("", { status: 404 });
    const ref = request.headers.get("Referer") || "";
    if (ref && !SITES.some((s) => ref === s || ref.startsWith(s + "/"))) return new Response("", { status: 403 });
    const res = await env.ASSETS.fetch(request);
    if (!res.ok) return res;
    const out = new Response(res.body, res);
    out.headers.set("Cache-Control", "public, max-age=604800");
    out.headers.set("Access-Control-Allow-Origin", ref ? new URL(ref).origin : SITES[0]);
    out.headers.set("Cross-Origin-Resource-Policy", "cross-origin");
    out.headers.set("X-Content-Type-Options", "nosniff");
    return out;
  },
};
