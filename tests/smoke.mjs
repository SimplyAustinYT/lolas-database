// SPDX-License-Identifier: GPL-3.0-only
// Loads every main page of the freshly built site in a real browser before it goes live, and fails the build on any
// script error, any blocked inline handler, or a page that should show games but shows none.
//   node tests/smoke.mjs http://127.0.0.1:8000/
import { chromium } from "playwright";
const base = process.argv[2] || "http://127.0.0.1:8000/";
const pages = [
  ["#/", ".hh-feat"], ["#/browse", ".browse-grid .capsule"], ["#/browse/g=shooter&min=75", ".browse-grid .capsule"],
  ["#/platforms", ".pf-card"], ["#/platform/nintendo-switch", ".list-rows .row"], ["#/platform/windows", ".list-rows .row"],
  ["#/genre/action", ".list-rows .row"], ["#/game/Q29300592", ".game h1"], ["#/game/Q216995", ".ra-panel"], ["#/game/Q473852/on/windows", ".game h1"],
  ["#/subscriptions", ".svc"], ["#/subscriptions/gamepass", ".tier"], ["#/subscriptions/nso", ".tier"],
  ["#/emulators", ".emu-tile"], ["#/emulators/psx", ".emu-band"], ["#/emulators/saturn", ".emu-looks"], ["#/platform/nintendo-switch", ".ph-specs"], ["#/emulators/frontends", "main a"], ["#/lookup", "main form"], ["#/about", "main h1"], ["#/credits", "#credits"],
  ["#/search/mario", "main a[href*='#/game/']"],
  ["#/upcoming", ".hype-key"], ["#/upcoming/ps", ".soon-hero"], ["#/ports", ".port-line"], ["#/ports/down", ".soon-hero"], ["#/game/Q97656849", ".cd"],
];
const browser = await chromium.launch();
const page = await browser.newPage();
const problems = [];
let current = "";
page.on("pageerror", (e) => problems.push(`${current}: script error: ${e.message}`));
page.on("console", (m) => {
  if (m.type() !== "error") return;
  const t = m.text();
  if (/Content Security Policy|Uncaught|is not defined|TypeError|ReferenceError/.test(t)) problems.push(`${current}: ${t.slice(0, 200)}`);
});
for (const [hash, needs] of pages) {
  current = hash;
  await page.goto(base + hash, { waitUntil: "domcontentloaded" });
  try { await page.waitForSelector(needs, { timeout: 15000 }); }
  catch { problems.push(`${hash}: nothing matching ${needs} appeared`); }
  await page.waitForTimeout(400);
}
// the same key pages at phone width: no errors, and nothing wider than the screen (a sideways scroll)
const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
phone.on("pageerror", (e) => problems.push(`phone ${current}: script error: ${e.message}`));
phone.on("console", (m) => { if (m.type() === "error" && /Content Security Policy|Uncaught|TypeError|ReferenceError/.test(m.text())) problems.push(`phone ${current}: ${m.text().slice(0, 200)}`); });
for (const [hash, needs] of pages.filter(([h]) => ["#/", "#/browse", "#/platforms", "#/platform/nintendo-switch", "#/game/Q29300592", "#/subscriptions", "#/lookup", "#/upcoming", "#/ports", "#/game/Q97656849", "#/game/Q216995", "#/emulators", "#/emulators/psx", "#/emulators/saturn", "#/platform/nintendo-switch"].includes(h))) {
  current = hash;
  await phone.goto(base + hash, { waitUntil: "domcontentloaded" });
  try { await phone.waitForSelector(needs, { timeout: 15000, state: "attached" }); }
  catch {
    const seen = await phone.evaluate(() => [location.hash, (document.querySelector("main") || document.body).innerText.slice(0, 300)]).catch(() => ["?", "?"]);
    problems.push(`phone ${hash}: nothing matching ${needs} appeared (page at ${seen[0]} shows: ${JSON.stringify(seen[1])})`); continue;
  }
  await phone.waitForTimeout(500);
  const [w, vw] = await phone.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  if (w > vw + 2) problems.push(`phone ${hash}: page is ${w}px wide on a ${vw}px screen (sideways scroll)`);
}
await browser.close();
if (problems.length) { console.error("Site smoke test failed:\n" + problems.join("\n")); process.exit(1); }
console.log(`Site smoke test: ${pages.length} pages loaded cleanly`);
