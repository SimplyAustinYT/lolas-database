// node history-api/test.mjs : checks the gatekeeper with a fake Cloudflare environment
import worker from "./src/index.js";
import assert from "node:assert/strict";
const shard = { "730": [["2026-12-24", 700000, 1235807]] };
let calls = 0;
const env = {
  ASSETS: { fetch: async (req) => new URL(req.url).pathname === "/h/730.json" ? new Response(JSON.stringify(shard)) : new Response("", { status: 404 }) },
  PER_VISITOR: { limit: async () => ({ success: ++calls <= 20 }) },
};
const get = (p, origin = "https://simplyaustin.club") => worker.fetch(new Request("https://x.workers.dev" + p, { headers: { Origin: origin } }), env);
let r = await get("/history/730");
assert.equal(r.status, 200); assert.deepEqual(await r.json(), { app: "730", daily: shard["730"] });
assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://simplyaustin.club");
assert.equal((await get("/history/1730")).status, 404);          // no history for that game
assert.equal((await get("/h/730.json")).status, 404);            // the shards themselves are never served
assert.equal((await get("/history/730x")).status, 404);
r = await get("/history/730", "https://evil.example");
assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://simplyaustin.club");   // other sites' pages can't read it
for (let i = 0; i < 20; i++) await get("/history/730");
r = await get("/history/730");
assert.equal(r.status, 429); assert.equal(r.headers.get("Retry-After"), "60");
// without the rate limiter (a settings mistake), it serves nothing rather than everything
r = await worker.fetch(new Request("https://x.workers.dev/history/730"), { ASSETS: env.ASSETS });
assert.equal(r.status, 503);
console.log("gatekeeper tests passed");
