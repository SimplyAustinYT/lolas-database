// node history-api/test.mjs : checks the gatekeeper with a fake Cloudflare environment
import worker from "./src/index.js";
import assert from "node:assert/strict";
const shard = { "730": [["2026-12-24", 700000, 1235807]] };
let calls = 0;
const env = {
  ASSETS: { fetch: async (req) => new URL(req.url).pathname === "/h/730.json" ? new Response(JSON.stringify(shard)) : new Response("", { status: 404 }) },
  PER_VISITOR: { limit: async () => ({ success: ++calls <= 20 }) },
};
const get = (p, origin = "https://lolasdatabase.com") => worker.fetch(new Request("https://x.workers.dev" + p, { headers: { Origin: origin } }), env);
let r = await get("/history/730");
assert.equal(r.status, 200); assert.deepEqual(await r.json(), { app: "730", daily: shard["730"], hourly: [] });   // older shard shape
shard["570"] = { d: [["2026-12-24", 500000, 800000]], h: [["2026-12-27T10:00Z", 612345]] };
env.ASSETS.fetch = async (req) => ({ "/h/730.json": shard, "/h/570.json": shard })[new URL(req.url).pathname]
  ? new Response(JSON.stringify(shard)) : new Response("", { status: 404 });
r = await get("/history/570");
assert.deepEqual(await r.json(), { app: "570", daily: shard["570"].d, hourly: shard["570"].h });   // 30 days + all time + 48 hours
calls = 0;
assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://lolasdatabase.com");
assert.equal((await get("/history/1730")).status, 404);          // no history for that game
assert.equal((await get("/h/730.json")).status, 404);            // the shards themselves are never served
assert.equal((await get("/history/730x")).status, 404);
r = await get("/history/730", "https://evil.example");
assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://lolasdatabase.com");   // other sites' pages can't read it
r = await get("/history/570", "https://lolasdatabase.com");
assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://lolasdatabase.com");   // the site's own domain
for (let i = 0; i < 20; i++) await get("/history/730");
r = await get("/history/730");
assert.equal(r.status, 429); assert.equal(r.headers.get("Retry-After"), "60");
// without the rate limiter (a settings mistake), it serves nothing rather than everything
r = await worker.fetch(new Request("https://x.workers.dev/history/730"), { ASSETS: env.ASSETS });
assert.equal(r.status, 503);
console.log("gatekeeper tests passed");
