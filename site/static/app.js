// LOLAS database site. SPDX-License-Identifier: GPL-3.0-only
// Plain script, no libraries. Pages: #/ home, #/game/<Q id>, #/search/<words>, #/platforms, #/platform/<slug>, #/about
"use strict";
(function () {
  const app = document.getElementById("app");
  const cache = new Map();
  const SHARDS = 1000;
  const fmt = new Intl.NumberFormat("en-GB");
  const n = (x) => fmt.format(x);

  const BUILD = (document.querySelector('meta[name="lolas-build"]') || {}).content || "";
  function getJSON(path) {
    if (!cache.has(path)) {
      const url = BUILD && path.startsWith("data/") ? path + (path.includes("?") ? "&" : "?") + "b=" + encodeURIComponent(BUILD) : path;
      cache.set(path, fetch(url).then((r) => { if (!r.ok) throw new Error(r.status + " " + path); return r.json(); })
        .catch((e) => { cache.delete(path); throw e; }));
    }
    return cache.get(path);
  }
  // Wikidata's device names in everyday words, first letter capital, no repeats
  const CONTROL_WORDS = {"computer mouse": "mouse", "computer keyboard": "keyboard", "game controller": "controller",
    "touchscreen": "touch screen", "motion controller": "motion controls"};
  const controlNames = (list) => {
    const out = [];
    for (const n of list) { const w = CONTROL_WORDS[String(n).toLowerCase()] || String(n); if (!out.some((o) => o.toLowerCase() === w.toLowerCase())) out.push(w); }
    const t = out.join(", ");
    return t ? t[0].toUpperCase() + t.slice(1) : "";
  };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const enc = encodeURIComponent;
  function fold(s) {
    return String(s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  }
  const STOP = new Set(["the", "of", "a", "an", "and", "in", "on", "to", "for", "de", "la", "le", "el", "les", "der", "die", "das"]);
  const shardOf = (q) => parseInt(q.replace(/\D/g, "") || "0", 10) % SHARDS;
  const safeUrl = (u) => (/^https:\/\//.test(u || "") ? u : null);

  // ---------- pictures: loaded from Steam and IGDB by ID, never stored ----------
  const STEAM = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/";
  const IGDB = "https://images.igdb.com/igdb/image/upload/";
  // Newer Steam games keep their header in a hashed folder: the store pass records where (HDR[appid]).
  const HDR = {};
  const steamImg = (appid, file) => STEAM + enc(appid) + "/" + (file === "header.jpg" && HDR[appid] ? HDR[appid].split("/").map(enc).join("/") : file);
  const igdbImg = (id, size) => IGDB + "t_" + size + "/" + enc(id) + ".jpg";
  // The site's own platform art (box-style banners), from art.lolasdatabase.com.
  // Not every platform has each picture: one that fails to load simply removes itself.
  const OWN_ART = "https://art.lolasdatabase.com/";
  // ART_V changes whenever the pictures are replaced, so browsers fetch the new one instead of an old saved copy
  const ART_V = "becd7b4";
  const ownArt = (kind, slugName, cls) => `<img class="own-art ${cls}" src="${OWN_ART}${kind}/${enc(slugName)}.webp?v=${ART_V}" alt="" fetchpriority="high" decoding="async">`;
  document.addEventListener("error", (e) => { const t = e.target; if (t && t.classList && t.classList.contains("own-art")) t.remove(); }, true);
  // Box art (libretro-thumbnails) and App Store icons, for games with no other picture: shown whole, not cropped
  const BOXART = "https://thumbnails.libretro.com/";
  const boxImg = (ref) => !ref ? null : ref.startsWith("r:") ? BOXART + ref.slice(2).split("/").map(enc).join("/")
    : ref.startsWith("a:") && /^[a-z0-9-]+\.mzstatic\.com\//.test(ref.slice(2)) ? "https://" + ref.slice(2) : null;
  const isBox = (u) => /\/Named_Boxarts\/|^https:\/\/[a-z0-9-]+\.mzstatic\.com\/|\/t_cover_/.test(u || "");
  // An art box: tries each picture in turn, then shows the game's name on a styled panel.
  function art(urls, name, cls) {
    const list = urls.filter(Boolean);
    const data = esc(JSON.stringify(list.slice(1)));
    const first = list[0] ? `<img src="${esc(list[0])}" alt="" loading="lazy" decoding="async" data-next="${data}"${isBox(list[0]) ? ' class="boxart"' : ""}>` : "";
    return `<div class="art ${cls || ""}" data-name="${esc(name || "")}">${first}${list.length ? "" : panel(name)}</div>`;
  }
  const panel = (name) => `<div class="title-panel">${esc(name)}</div>`;
  // A picture that fails to load tries the next one (no inline handlers, so the page can run under a strict CSP).
  document.addEventListener("error", (e) => {
    const t = e.target;
    if (!t || t.tagName !== "IMG") return;
    if (t.classList.contains("bd")) {   // the page backdrop: try the next picture, else no backdrop
      let rest = []; try { rest = JSON.parse(t.dataset.next || "[]"); } catch (x) { rest = []; }
      if (rest.length) { t.dataset.next = JSON.stringify(rest.slice(1)); t.src = rest[0]; } else t.parentNode.remove();
    } else if (t.closest(".rc-art")) t.closest(".rc-art").remove();   // recomp banner: plain colour if the picture fails
    else if (t.closest(".sub-art")) t.remove();                         // subscription card art: the others fill the strip
    else if (t.closest(".hh-row") || t.closest(".bt-tile") || t.closest(".pf-art") || t.closest(".now-art")) t.remove();  // home banner wall, Browse tiles: the rest carry on
    else if (t.closest(".art")) next(t);
  }, true);
  const LOLAS = {
    next(img) {
      let rest = [];
      try { rest = JSON.parse(img.dataset.next || "[]"); } catch (e) { rest = []; }
      if (rest.length) { img.dataset.next = JSON.stringify(rest.slice(1)); img.classList.toggle("boxart", isBox(rest[0])); img.src = rest[0]; return; }
      const box = img.parentNode; const name = box.closest("[data-name]");
      img.remove(); box.insertAdjacentHTML("beforeend", panel(name ? name.dataset.name : ""));
    },
  };
  const next = LOLAS.next;
  const capsuleArt = (appid, igdb, name, cls) => art([
    appid && steamImg(appid, "header.jpg"),
    igdb && igdb.artwork && igdbImg(igdb.artwork, "screenshot_med"),
    igdb && igdb.screenshot && igdbImg(igdb.screenshot, "screenshot_med"),
    igdb && igdb.cover && igdbImg(igdb.cover, "cover_big"),
    igdb && igdb.box && boxImg(igdb.box),
  ], name, cls);

  // a list's picture reference (see art_ref in the site build): an IGDB artwork id, or c:<cover>, r:<box art>, a:<app icon>
  const pic = (id) => !id ? null : id.startsWith("c:") ? { cover: id.slice(2) } : /^[ra]:/.test(id) ? { box: id } : { artwork: id };

  // ---------- header: nav, search box with suggestions ----------
  function setNav(which) {
    document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === which));
    // a page inside a dropdown lights up its group's heading (ROM lookup is under Games)
    document.querySelectorAll(".nav-group").forEach((g) => { const head = g.firstElementChild;
      if (head && g.querySelector(".nav-menu .on")) head.classList.add("on"); });
  }
  // dropdown headings open their menu on a tap or click (hover alone doesn't exist on phones); one open at a time
  const closeMenus = (except) => document.querySelectorAll(".nav-group.open").forEach((g) => { if (g !== except) {
    g.classList.remove("open"); const h = g.querySelector(".nav-head"); if (h) h.setAttribute("aria-expanded", "false"); } });
  document.querySelectorAll(".nav-head").forEach((h) => h.addEventListener("click", (e) => {
    e.stopPropagation(); const g = h.parentElement, open = !g.classList.contains("open");
    closeMenus(g); g.classList.toggle("open", open); h.setAttribute("aria-expanded", String(open));
    if (open) { const first = g.querySelector(".nav-menu a"); if (first && e.detail === 0) first.focus(); } }));
  document.addEventListener("click", (e) => { if (!e.target.closest(".nav-group") || e.target.closest(".nav-menu a")) closeMenus(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && document.querySelector(".nav-group.open")) {
    const g = document.querySelector(".nav-group.open"); closeMenus(); const h = g.querySelector(".nav-head"); if (h) h.focus(); } });
  window.addEventListener("hashchange", () => closeMenus());
  const form = document.getElementById("search-form"), box = document.getElementById("q"), sug = document.getElementById("suggest");
  let sugItems = [], sugOn = -1, sugTimer = 0;
  // the header box also identifies a ROM: a CRC32, MD5 or SHA-1 checksum, or a disc serial like SLUS-20946, goes to the ROM lookup
  const ROM_CODE = /^(?:[0-9a-f]{8}|[0-9a-f]{32}|[0-9a-f]{40}|[a-z]{4}[-_ ]?\d{3}\.?\d{2})$/i;
  form.addEventListener("submit", (e) => { e.preventDefault(); const q = box.value.trim(); if (!q) return; hideSug();
    location.hash = (ROM_CODE.test(q) && !/^\d+$/.test(q) ? "#/lookup/" : "#/search/") + enc(q); });
  box.addEventListener("input", () => { clearTimeout(sugTimer); sugTimer = setTimeout(suggest, 120); });
  box.addEventListener("keydown", (e) => {
    if (sug.hidden || !sugItems.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); sugOn = (sugOn + (e.key === "ArrowDown" ? 1 : -1) + sugItems.length) % sugItems.length;
      sug.querySelectorAll("a").forEach((a, i) => a.classList.toggle("on", i === sugOn));
    } else if (e.key === "Enter" && sugOn >= 0) { e.preventDefault(); location.hash = "#/game/" + sugItems[sugOn][0]; hideSug(); }
    else if (e.key === "Escape") hideSug();
  });
  document.addEventListener("click", (e) => { if (!form.contains(e.target)) hideSug(); });
  function hideSug() { sug.hidden = true; sugOn = -1; }
  async function suggest() {
    const q = box.value.trim();
    if (fold(q).length < 2) return hideSug();
    const res = await find(q, 8);
    if (box.value.trim() !== q) return;
    sugItems = res; sugOn = -1;
    if (!res.length) return hideSug();
    sug.innerHTML = res.map((e) => `<a role="option" href="#/game/${esc(e[0])}" data-name="${esc(e[1])}">
      ${capsuleArt(e[6], pic(e[7]), e[1], "thumb small")}<span>${esc(e[1])}<small>${esc([e[2], e[3]].filter(Boolean).join(" · "))}</small></span></a>`).join("");
    sug.hidden = false;
    sug.querySelectorAll("a").forEach((a) => a.addEventListener("click", hideSug));
  }

  // ---------- search: shards by the first two letters of each word ----------
  async function find(q, limit) {
    const qw = fold(q).split(" ").filter((w) => w && !STOP.has(w));
    const words = qw.length ? qw : fold(q).split(" ").filter(Boolean);
    const key = words.find((w) => w.length >= 2);
    if (!key) return [];
    let list;
    try { list = await getJSON("data/search/" + key.slice(0, 2) + ".json"); } catch (e) { return []; }
    const full = fold(q);
    const hits = [];
    for (const e of list) {
      const hay = " " + fold(e[1]) + " " + (e[8] || "") + " ";
      if (words.every((w) => hay.includes(" " + w))) {
        const nm = fold(e[1]);
        // best known first; an exact name jumps the queue, and a name that starts with the words gets a lift
        const rank = (nm === full ? 1e9 : 0) + e[4] * (nm.startsWith(full) ? 1.5 : 1);
        hits.push([rank, e]);
      }
    }
    hits.sort((a, b) => b[0] - a[0]);
    return hits.slice(0, limit).map((h) => h[1]);
  }

  // ---------- pages ----------
  // keep the page description in step with the page (shared links and search previews show it)
  const metaDesc = document.querySelector('meta[name="description"]'), baseDesc = metaDesc ? metaDesc.content : "";
  new MutationObserver(() => {
    if (!metaDesc) return;
    const t = document.title.replace(/ · LOLAS Game Sniffer$/, "");
    metaDesc.content = t && t !== "LOLAS Game Sniffer" ? `${t}: from the open LOLAS game database, with scores, platforms, ROM checksums, player counts and prices.` : baseDesc;
  }).observe(document.querySelector("title"), { childList: true });
  async function route() {
    // "#/about#use-the-data": page, then a section. Split before decoding, so a searched "C#" (sent as %23) stays whole
    // short links people will guess: #/credits and #/sources are sections of the About page
    if (/^#\/?(credits|sources)\/?$/i.test(location.hash)) { location.replace("#/about#credits"); return; }
    const [rawH, rawAnchor] = location.hash.replace(/^#\/?/, "").split("#");
    const h = decodeURIComponent(rawH || ""), anchor = rawAnchor ? decodeURIComponent(rawAnchor).replace(/[^\w-]/g, "") : "";
    const [page, ...rest] = h.split("/");
    if (anchor) setTimeout(() => { const el = document.getElementById(anchor); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" }); }, 400);
    const arg = rest.join("/");
    window.scrollTo(0, 0);
    try {
      if (page !== "search") box.value = "";
      hideSug();
      if (page === "game" && arg) { setNav(""); await gamePage(rest[0], null, rest[1] === "on" ? rest[2] : ""); }
      else if (page === "search") { setNav(""); await searchPage(arg); }
      else if (page === "platforms") { setNav("platforms"); await platformsPage(); }
      else if (page === "platform" && arg) {
        setNav("platforms");
        // #/platform/arcade/type/fighting: the Arcade page opened on one kind of arcade game
        try { if (rest[1] === "type" && rest[2]) await listPage("platform", rest[0], { type: rest[2] });
          else if (rest[1] === "system" && rest[2]) await listPage("platform", rest[0], { sys: rest.slice(2).join("/") }); else await listPage("platform", arg); }
        catch (e) {     // an old platform link: the platform list renamed its page
          const moved = await getJSON("data/platform_moved.json").catch(() => ({}));
          if (moved[arg]) { location.replace("#/platform/" + enc(moved[arg])); return; }
          throw e;
        }
      }
      else if (page === "genre" && arg) { setNav("browse"); await listPage("genre", arg); }
      else if (page === "browse") { setNav("browse"); await browsePage(arg); }
      else if (page === "upcoming" || page === "coming-soon") { setNav("browse"); await upcomingPage(arg); }
      else if (page === "ports" || page === "recompilations") { setNav("browse"); await portsPage(arg); }
      else if (page === "about") { setNav("about"); await aboutPage(); }
      else if (page === "lookup") { setNav("tools"); await lookupPage(arg); }
      else if (page === "subscriptions" || page === "subs") { setNav("subs"); await subsPage(rest[0] || ""); }
      else if (page === "tools" || page === "emulators") { setNav("tools"); await toolsPage(arg === "frontends" || arg === "collection" ? "" : arg, arg === "frontends" || arg === "collection" ? arg : "emulators"); }
      else if (page === "frontends") { setNav("tools"); await toolsPage("", "frontends"); }
      else if (page === "preview") { setNav(""); await gamePage(PREVIEW.game, Object.assign({}, PREVIEW, { variant: "buttons" })); }
      else if (!page || page === "home") { setNav("home"); await homePage(); }
      else {
        setNav("");
        document.title = "Not found · LOLAS Game Sniffer";
        app.innerHTML = lolaLost("Lola can't find that page", "She's sniffed everywhere, but there's nothing at this address. Try the search box at the top, or one of these:");
      }
    } catch (e) {
      const gone = /^404\b/.test(e.message || "");
      app.innerHTML = gone
        ? lolaLost("Lola couldn't sniff that out", "This page isn't in the database (any more). Try the search box at the top, or one of these:")
        : `<div class="empty"><h1>Something went wrong</h1><p>${esc(e.message)}</p><p><a href="#/">Back to the home page</a></p></div>`;
    }
  }
  window.addEventListener("hashchange", route);
  // Every link to another website opens in a new tab, so this site stays open behind it (a safety net for any
  // link that forgot target="_blank").
  // A safety net: a link to anything but a web address (javascript:, data:, a file) never opens, whatever data it came from
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("a[href]");
    const h = a && (a.getAttribute("href") || "");
    if (h && !/^(https?:|#|mailto:|blob:|\/|[\w.-]+\.(html|svg|json)$)/i.test(h)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("a[href]");
    if (!a || !/^https?:/i.test(a.getAttribute("href") || "") || a.host === location.host) return;
    a.target = "_blank"; a.rel = "noopener noreferrer";
  }, true);

  // ---------- Coming soon: the unreleased games people are waiting for ----------
  // data/upcoming.json rows: [id, name, date or year, platforms, hype score, tier, trend, picture, steam, wishlist rank,
  //   IGDB follows, delayed, beta/early access status, genres]
  const soonDay = (d) => d.length === 10 ? new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : d;
  const daysTo = (d) => d.length === 10 ? Math.ceil((Date.parse(d + "T00:00:00") - Date.now()) / 864e5) : null;
  const soonWhen = (d) => { const x = daysTo(d); return x == null ? `Expected ${d}` : x <= 0 ? "Out now" : x === 1 ? "Tomorrow" : x < 60 ? `In ${x} days` : soonDay(d); };
  // what a hype score means, in plain words, with the tiers as a colour scale
  const HYPE_KEY = `<div class="hype-key" role="note"><p><span class="hk-badge">72</span> <b>is a hype score.</b> Every upcoming game gets one, out of 100. The higher it is, the more people are excited about it right now.</p>
    <p class="hk-tiers"><span><span class="hk-badge">35+</span> Anticipated</span><span><span class="hk-badge">55+</span> Very anticipated</span><span><span class="hk-badge">75+</span> Extremely anticipated</span><span class="note">It measures excitement, not quality.</span></p></div>`;
  const soonCard = (r) => `<a class="capsule soon-card" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}">${capsuleArt(r[8], pic(r[7]), r[1])}
      <span class="soon-score" title="Hype meter">${r[4]}</span>
      <div class="capsule-info"><b>${esc(r[1])}</b><span class="note">${esc(soonWhen(r[2]))}${r[11] ? " · delayed" : ""}</span></div></a>`;
  async function homeSoon() {
    const el = document.getElementById("home-soon");
    if (!el) return;
    const d = await getJSON("data/upcoming.json").catch(() => null);
    const next = ((d && d.games) || []).filter((r) => r[2].length === 10 && daysTo(r[2]) > 0 && r[4] >= 35)
      .sort((a, b) => a[2].localeCompare(b[2])).slice(0, 8);
    if (next.length < 3 || !el.isConnected) return;
    el.hidden = false;
    el.innerHTML = `<div class="graph-head"><h2 style="margin:0">Coming soon</h2><a class="panel-link" href="#/upcoming">Every upcoming game →</a></div>
      ${sub("The next big releases, soonest first. Only games with real excitement behind them are shown.")}${HYPE_KEY}
      <div class="capsules soon-row">${next.map(soonCard).join("")}</div>`;
  }
  // ---- Fan-made PC ports: every game with a native PC port or recompilation (data/ports.json rows:
  // [id, name, platforms, released, in development, taken down, stars, picture, steam app, year])
  const PORT_KINDS = [["", "All"], ["out", "Ready to play"], ["dev", "In development"], ["down", "Taken down"]];
  async function portsPage(arg) {
    document.title = "Fan-made PC ports · LOLAS Game Sniffer";
    const d = await getJSON("data/ports.json");
    const all = d.games || [];
    const kind = PORT_KINDS.some(([k]) => k === arg) ? arg : "";
    const pick = (r) => !kind || (kind === "out" ? r[3] > 0 : kind === "dev" ? !r[3] && r[4] > 0 : r[5] > 0);
    const state = (r) => r[3] ? `<span class="pt-tag out">${r[3] > 1 ? r[3] + " ready" : "Ready to play"}</span>`
      : r[4] ? `<span class="pt-tag dev">In development</span>` : "";
    const row = (r) => `<a class="soon-line port-line" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}">
        ${capsuleArt(r[8], pic(r[7]), r[1], "small")}
        <span class="sl-name"><b>${esc(r[1])}</b><small>${esc([(r[2] || []).slice(0, 2).join(", "), r[9]].filter(Boolean).join(" · "))}</small></span>
        <span class="pt-tags">${state(r)}${r[5] ? `<span class="pt-tag down">${r[5] > 1 ? r[5] + " taken down" : "Taken down"}</span>` : ""}</span></a>`;
    const list = all.filter(pick);
    app.innerHTML = `<div class="stack soon-page">
      <section class="soon-hero"><div><p class="ph-kind">Fan-made PC ports</p><h1>Console games, rebuilt to run natively on PC</h1>
        <p>Fans have rebuilt hundreds of console games so they run on a PC without an emulator, often with widescreen, high frame rates and mods. Each game here links to its projects. You need your own copy of the game, and LOLAS only links to these projects: it doesn't host, test or vouch for them.</p></div>
        <div class="soon-stats"><div><b>${n(all.length)}</b><span>games</span></div><div><b>${n(all.filter((r) => r[3]).length)}</b><span>ready to play</span></div><div><b>${n(all.filter((r) => r[5]).length)}</b><span>taken down</span></div></div></section>
      <nav class="soon-fams" aria-label="Show">${PORT_KINDS.map(([k, t]) => `<a href="#/ports${k ? "/" + k : ""}" class="${k === kind ? "on" : ""}">${t}</a>`).join("")}</nav>
      <section><input class="port-find" type="search" placeholder="Find a game" aria-label="Find a game"><div class="soon-list ports-list"></div>
        <button type="button" class="more-btn ports-more" hidden>Show more</button></section>
      ${kind === "down" ? `<p class="note">Taken down means the project was removed after a legal notice, usually from the game's publisher. Each game's page links the notice and the project's page on Decomp Buddy.</p>` : ""}
      <p class="note">Most-starred projects first. Found via <a href="${RECOMP_FEED}" target="_blank" rel="noopener noreferrer">awesome-decomp-games</a> and <a href="https://decompbuddy.com" target="_blank" rel="noopener noreferrer">Decomp Buddy</a>. Updated ${esc(d.built || "weekly")}.</p>
    </div>`;
    const box = app.querySelector(".ports-list"), more = app.querySelector(".ports-more"), find = app.querySelector(".port-find");
    let shown = 0, rows = list;
    const fill = (reset) => {
      if (reset) { shown = 0; box.innerHTML = ""; }
      box.insertAdjacentHTML("beforeend", rows.slice(shown, shown + 40).map(row).join("") || (shown ? "" : `<p class="note">No games match.</p>`));
      shown += 40; more.hidden = shown >= rows.length;
    };
    find.addEventListener("input", () => { const q = fold(find.value.trim()); rows = q ? list.filter((r) => fold(r[1]).includes(q)) : list; fill(true); });
    more.addEventListener("click", () => fill(false));
    fill(true);
  }
  const SOON_FAMS = [["", "All"], ["pc", "PC"], ["ps", "PlayStation"], ["xbox", "Xbox"], ["nintendo", "Switch"]];
  async function upcomingPage(arg) {
    document.title = "Coming soon · LOLAS Game Sniffer";
    const d = await getJSON("data/upcoming.json");
    const all = d.games || [];
    const fam = SOON_FAMS.some(([k]) => k === arg) ? arg : "";
    const games = fam ? all.filter((r) => familiesOf(r[3]).has(fam)) : all;
    const dated = games.filter((r) => r[2].length === 10 && daysTo(r[2]) > 0).sort((a, b) => a[2].localeCompare(b[2]));
    const later = games.filter((r) => r[2].length !== 10).sort((a, b) => a[2].localeCompare(b[2]) || b[4] - a[4]);
    const months = new Map();
    for (const r of dated) { const k = r[2].slice(0, 7); if (!months.has(k)) months.set(k, []); months.get(k).push(r); }
    const years = new Map();
    for (const r of later) { const k = r[2] || "No date yet"; if (!years.has(k)) years.set(k, []); years.get(k).push(r); }
    const row = (r) => `<a class="soon-line" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}">
        <span class="sl-day">${r[2].length === 10 ? `<b>${esc(String(+r[2].slice(8)))}</b><small>${esc(new Date(r[2] + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "short" }))}</small>` : `<b>${esc(r[2].slice(0, 4) || "TBA")}</b>`}</span>
        ${capsuleArt(r[8], pic(r[7]), r[1], "small")}
        <span class="sl-name"><b>${esc(r[1])}</b><small class="sl-plats">${r[3].map((p) => `<i style="--c:${PLATFORM_COLOUR[p] || "#3b4b5c"}">${esc(SHORT.reduce((x, [re, to]) => x.replace(re, to), p))}</i>`).join("")}</small></span>
        <span class="sl-tags">${r[12] ? `<span class="sl-tag beta">${esc(r[12])}</span>` : ""}${r[11] ? `<span class="sl-tag delay">Delayed</span>` : ""}${r[6] === "rising" ? `<span class="sl-tag up">Hype rising</span>` : ""}</span>
        <span class="sl-hype" title="${esc(r[5])}"><i style="width:${r[4]}%"></i><b>${r[4]}</b></span>
        <span class="sl-when">${esc(soonWhen(r[2]))}</span></a>`;
    const top = games.slice().sort((a, b) => b[4] - a[4]).slice(0, 10);
    const rising = games.filter((r) => r[6] === "rising").sort((a, b) => b[4] - a[4]).slice(0, 10);
    const tests = games.filter((r) => r[12]).slice(0, 10);
    const delayed = games.filter((r) => r[11]).sort((a, b) => b[4] - a[4]).slice(0, 10);
    const strip = (title, list, note) => list.length ? `<section><div class="graph-head"><h2 style="margin:0">${title}</h2></div>${note ? sub(note) : ""}<div class="capsules soon-row">${list.map(soonCard).join("")}</div></section>` : "";
    const monthName = (k) => new Date(k + "-15T12:00:00Z").toLocaleDateString("en-GB", { month: "long", year: "numeric" });
    app.innerHTML = `<div class="stack soon-page">
      <section class="soon-hero"><div><p class="ph-kind">Coming soon</p><h1>The games people are waiting for</h1>
        <p>Lola sniffs out the unreleased games people are genuinely excited about, and ranks them by how much buzz each one has. Only games with real interest behind them make the list, so the flood of shovelware and asset flips stays out.</p></div>
        <div class="soon-stats"><div><b>${n(all.length)}</b><span>upcoming games</span></div><div><b>${n(all.filter((r) => r[2].length === 10).length)}</b><span>with a release day</span></div><div><b>${n(all.filter((r) => r[4] >= 55).length)}</b><span>very anticipated</span></div></div></section>
      ${HYPE_KEY}
      <nav class="soon-fams" aria-label="Platform">${SOON_FAMS.map(([k, t]) => `<a href="#/upcoming${k ? "/" + k : ""}" class="${k === fam ? "on" : ""}">${t}</a>`).join("")}</nav>
      ${(() => { const w = watchList(), ids = Object.keys(w); if (!ids.length) return "";
          const byId = new Map(all.map((r) => [r[0], r]));
          const rows = ids.map((id) => byId.get(id) || [id, w[id][0], w[id][1] || "", [], 0, "", "", "", null, 0, 0, 0, "", []])
            .sort((a, b) => (a[2] || "9999").localeCompare(b[2] || "9999"));
          return strip("Your watchlist", rows, "Saved in this browser only. Tap ☆ Watch on any upcoming game to add it."); })()}
      ${strip("Most anticipated", top, "")}
      ${strip("Hype rising", rising, "Buzz around these has been climbing lately.")}
      ${strip("Tests and early access", tests, "Alphas, betas and early access: ways to play some of these before release.")}
      ${strip("Delayed", delayed, "Release dates that have slipped since Lola started tracking them.")}
      <section class="panel"><h2 class="h3" style="margin-top:0">Release calendar</h2>${sub("By release day. Dates can still change.")}
        ${[...months].map(([k, list]) => `<h3 class="soon-month">${esc(monthName(k))} <small>${list.length} game${list.length > 1 ? "s" : ""}</small></h3><div class="soon-list">${list.map(row).join("")}</div>`).join("") || `<p class="note">No release days set${fam ? " for this platform" : ""} yet.</p>`}
        ${[...years].map(([k, list]) => `<h3 class="soon-month">${esc(/^\d{4}$/.test(k) ? `Expected in ${k}` : k)} <small>no release day yet</small></h3><div class="soon-list">${list.map(row).join("")}</div>`).join("")}
      </section>
      <p class="note">Updated ${esc(d.built || "daily")}. The hype meter measures excitement, not quality. Trailer reactions with data from <a href="https://returnyoutubedislike.com" target="_blank" rel="noopener noreferrer">Return YouTube Dislike</a>.</p>
    </div>`;
  }

  async function homePage() {
    document.title = "LOLAS Game Sniffer";
    const d = await getJSON("data/home.json");
    Object.assign(HDR, d.headers || {});
    const PICS = d.pics || {};
    const top = d.mostPlayed || [];
    const at = d.playersAt ? when(d.playersAt) : "";
    const srcColour = { metacritic: "#66CC33", opencritic: "#FC430A", gamerankings: "#FFCC33", igdb: "#9147FF" };
    const srcName = { metacritic: "Metacritic", opencritic: "OpenCritic", gamerankings: "GameRankings", igdb: "IGDB" };
    const maxSrc = Math.max(1, ...d.cardSources.map((s) => s[1]));
    const f = top[0];
    const tr = d.trending || { up: [], down: [] };
    const pct = (v) => `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "▲" : "▼"} ${Math.abs(v)}%</span>`;
    const playRow = (t, i, extra) => `<a class="row" href="#/game/${esc(t[0])}/on/windows" data-name="${esc(t[1])}"><span class="n">${i + 1}</span>
        ${capsuleArt(t[2], pic(PICS[t[2]]), t[1], "small")}<span class="nm">${esc(t[1])}</span><span class="v">${extra}</span></a>`;
    const listRow = (r, i) => `<a class="row" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}"><span class="n">${i + 1}</span>
        ${capsuleArt(r[5], pic(r[6]), r[1], "small")}<span class="nm">${esc(r[1])}<small>${esc([r[2], r[7]].filter(Boolean).join(" · "))}</small></span><span class="v">${r[3] ? badge(r[3], r[4]) : ""}</span></a>`;
    const charts = [
      ["Top 100 played", top.slice(10, 50).map((t, i) => playRow(t, i + 10, n(t[3]))).join(""), `Numbers 11 to 100 (the top 10 are above). Steam's own player counts, sampled ${at}.`,
        top.slice(50, 100).map((t, i) => playRow(t, i + 50, n(t[3]))).join(""), 10],
      ["Top free games", (d.freePlayed || []).slice(0, 50).map((t, i) => playRow(t, i, n(t[3]))).join(""),
        `The most played free-to-play games on Steam right now (free in Steam's own store, or tagged Free to Play by its players). Sampled ${at}.`,
        (d.freePlayed || []).slice(50, 100).map((t, i) => playRow(t, i + 50, n(t[3]))).join("")],
      ["Trending", tr.up.length ? tr.up.map((t, i) => playRow(t, i, `${n(t[3])} ${pct(t[4])}`)).join("") : "", "Players now against the same time yesterday, games with 2,000+ players."],
      ["Falling", tr.down.length ? tr.down.map((t, i) => playRow(t, i, `${n(t[3])} ${pct(t[4])}`)).join("") : "", "Biggest drops against the same time yesterday."],
      ["New on Steam", (d.newOnSteam || []).map((t, i) => playRow(t, i, t[3] ? `${n(t[3])} playing` : "")).join(""), "From Steam's new-release and coming-soon lists, busiest first."],
      ["Top rated", (d.topRated || []).map(listRow).join(""), "The highest critic scores among well-known games."],
      ["Idle games", (d.idlePlayed || []).map((t, i) => playRow(t, i, n(t[3]))).join(""),
        "Games Steam's players tag as idle or desktop companions. They play themselves, so everyone who leaves one open counts as playing (and some are farmed by bots for items to sell), so they're kept out of the rankings above."],
    ].filter((c) => c[1]);
    app.innerHTML = `<div class="stack">
      <section class="home-hero">
        <div class="hh-art" aria-hidden="true"><div class="hh-wall">${[0, 1, 2, 3].map((r) => { const row = top.slice(0, 16).filter((_, i) => i % 4 === r);
          const imgs = row.map((t) => `<img src="${esc(steamImg(t[2], "header.jpg"))}" alt="">`).join("");
          return `<div class="hh-row${r % 2 ? " rev" : ""}">${imgs}${imgs}</div>`; }).join("")}</div></div>
        <div class="hh-body">
          <p class="hh-eyebrow">LOLAS GAME SNIFFER</p>
          <h1>Everything about every game, <span>in one place.</span></h1>
          <p class="hh-lead">Scores, prices, live player counts and every platform for ${n(d.games)} games, the most anticipated games still to come, fan-made PC ports, and the emulators and frontends that play them all. Free and open, always updating.</p>
          <div class="hh-cta"><a class="btn" href="#/browse">Browse games</a><a class="btn ghost" href="#/platforms">Explore platforms</a></div>
        </div>
      </section>
      <section class="hh-features" aria-label="What's here">
        ${[["#/browse", "Critic scores", "Metacritic, OpenCritic and IGDB, plus how long it takes to beat.", '<path d="M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.6 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/>'],
           ["#/subscriptions", "Prices today", "Steam, Xbox, PlayStation and PC shops, and which subscriptions include it.", '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.5"/>'],
           ["#/browse", "Live players", `Steam player counts every hour for ${n(d.steamGames)} games, with their history.`, '<path d="M3 20h18"/><path d="M6 16l4-5 4 3 5-7"/>'],
           ["#/platforms", "Every platform", `${n(d.platformCount || 0)} consoles, handhelds and computers, by generation.`, '<rect x="2" y="7" width="20" height="11" rx="4"/><path d="M7 11v3M5.5 12.5h3"/><circle cx="16" cy="12" r="1"/><circle cx="18" cy="14" r="1"/>'],
           ["#/lookup", "Identify a ROM or disc", d.lookup ? `${n((d.lookup.crc || 0) + (d.lookup.serial || 0) + (d.lookup.mame || 0))} checksums, disc serials and MAME sets.` : "Checksums, disc serials and MAME sets.", '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/>'],
           ["#/emulators", "Emulators and frontends", d.tools ? `${n(d.tools.emulators || 0)} emulators and ${n(d.tools.frontends || 0)} frontends, matched to their platforms.` : "Matched to the platforms they play.", '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'],
           ["#/upcoming", "Coming soon", "The most anticipated upcoming games, with a hype score, countdowns and trailers.", '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>'],
           ["#/ports", "Fan-made PC ports", d.recompGames ? `${n(d.recompGames)} games with native PC ports and recompilations, and which were taken down.` : "Native PC ports and recompilations of console games, and which were taken down.", '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"/>']]
          .map(([h, t, p, ic]) => `<a class="hh-feat" href="${h}"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ic}</svg><span class="hh-t">${t}</span><span class="hh-p">${esc(p)}</span></a>`).join("")}
      </section>
      <section id="home-soon" hidden></section>
      ${d.steamTotal ? `<section class="panel" id="steam-total"></section>` : ""}
      <section class="random-cta"><button type="button" class="sniff" data-random><span aria-hidden="true">🐾</span> Sniff out a random game</button><span class="note">Lola picks one of the 3,000 best-known games for you.</span></section>
      ${f ? `<section><h2>Top 10 most played on Steam right now</h2>${sub(`Ranked by how many people were in each game at the last hourly check (${at}), using Steam's own player count. Number 1 shows its last 48 hours.`)}
        <a class="feature" href="#/game/${esc(f[0])}/on/windows" data-name="${esc(f[1])}">
          ${art([steamImg(f[2], "capsule_616x353.jpg"), steamImg(f[2], "header.jpg")], f[1])}
          <div class="feature-info"><span class="label">#1 most played · checked ${esc(at)}</span><span class="name">${esc(f[1])}</span>
          <span class="big-count">${n(f[3])}</span><span class="note" style="font-size:14px">playing now</span>
          ${(d.featureHourly || []).length >= 2 ? `<div class="spark" aria-hidden="true"></div><span class="note spark-note"></span>` : ""}</div>
        </a></section>` : ""}
      ${top.length > 1 ? `<section class="capsules top10" aria-label="Most played, numbers 2 to 10">${top.slice(1, 10).map((t, i) => `
        <a class="capsule" href="#/game/${esc(t[0])}/on/windows" data-name="${esc(t[1])}">
          <div style="position:relative">${capsuleArt(t[2], pic(PICS[t[2]]), t[1])}<span class="rank">#${i + 2}</span></div>
          <div class="capsule-info"><b>${esc(t[1])}</b><span>${n(t[3])} playing</span></div></a>`).join("")}</section>` : ""}
      <section class="panel charts"><div class="charts-head"><div><h2 style="margin:0">Steam charts</h2>${sub("Live from Steam, updated every hour. Pick a chart; each one says how it is worked out underneath.")}</div>
        <div class="tabs" role="tablist" aria-label="Charts">${charts.map((c, i) => `<button type="button" role="tab" data-c="${i}" class="${i ? "" : "on"}" aria-selected="${i ? "false" : "true"}">${esc(c[0])}</button>`).join("")}</div></div>
        <div class="chart-body"></div></section>
      ${dealsBlock(d.deals)}
      ${((o) => o && o.length ? `<section><h2>On this day</h2>${sub("The best-reviewed games first released on today's date in years gone by, with the critic score the LOLAS theme shows.")}<div class="capsules small-caps">${o.map((x) => `
          <a class="capsule" href="#/game/${esc(x[0])}" data-name="${esc(x[1])}">${capsuleArt(x[3], pic(x[4]), x[1])}
          <div class="capsule-info"><b>${esc(x[1])}</b><span class="note">${esc(x[5])}</span>${x[6] ? `<span class="cap-score">${badge(x[6][0], x[6][1])}</span>` : ""}</div></a>`).join("")}</div></section>` : "")((d.onThisDay || {})[`${String(new Date().getMonth() + 1).padStart(2, "0")}-${String(new Date().getDate()).padStart(2, "0")}`])}

      <section class="grid2">
        <div class="panel"><h2>Where the score card comes from</h2>${sub("Each game shows one critic score. This counts how many games get theirs from each review site.")}<div class="bars">
          ${d.cardSources.map((s) => `<div><div class="bar-top"><span>${srcName[s[0]]}</span><b>${n(s[1])}</b></div>
            <div class="bar"><i style="width:${(100 * s[1] / maxSrc).toFixed(1)}%;background:${srcColour[s[0]]}"></i></div></div>`).join("")}
          <p class="note" style="margin:4px 0 0">Each game shows one score, in this order: Metacritic first, the others only when Metacritic has none.</p></div></div>
        <div class="panel"><h2>${(d.platforms || []).some((p) => p.sold) ? "Best-selling platforms" : "Biggest platforms by number of games"}</h2>${sub("How many of each console, handheld or computer were sold, from Wikidata (each figure's date is beside it). The number of games is how many in this database are on it. Phones, tablets and operating systems are left out. Updated once a week with the database.")}<table class="list"><thead><tr><th>Platform</th><th>Sold</th><th>Games</th></tr></thead><tbody>
          ${(d.platforms || []).map((p) => `<tr><td><a href="#/platform/${esc(p.slug)}">${esc(p.name)}</a></td><td><b>${esc(sold(p.sold))}</b>${p.sold_as_of ? ` <span class="note">(${esc(p.sold_as_of.slice(0, 4))})</span>` : ""}</td><td class="note">${n(p.games)}</td></tr>`).join("")}
          </tbody></table><p style="margin:12px 0 0"><a href="#/platforms">All ${n(d.platformCount)} platforms →</a></p></div>
      </section>
      ${(d.genres || []).length ? `<section><h2>Browse by genre</h2>${sub("The number beside each genre is how many games in this database have it. Most games have more than one genre.")}<div class="chips" style="gap:8px">${d.genres.map((g) => `<a class="linkbtn" href="#/genre/${esc(g.slug)}">${esc(g.name)} <span class="note">${n(g.games)}</span></a>`).join("")}
        <a class="linkbtn" href="#/browse">All ${n(d.genreCount)} genres →</a></div></section>` : ""}
    </div>`;
    wireCharts(charts);
    const sp = app.querySelector(".spark");
    if (sp) spark(sp, app.querySelector(".spark-note"), d.featureHourly);
    const stb = app.querySelector("#steam-total");
    if (stb) steamTotal(stb, d.steamTotal);
    homeSoon();
  }
  // Everyone on Steam: Valve's own count of people signed in and people in a game, read once an hour.
  function steamTotal(el, t) {
    const hourly = (t.hourly || []).map((x) => [new Date(x[0]), x[2], x[1]]);
    const daily = (t.daily || []).map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]]);
    const now = hourly[hourly.length - 1];
    const views = [];
    if (hourly.length >= 2) views.push(["48 hours", hourly.map((x) => [x[0], x[1]]), false]);
    if (daily.length >= 2) views.push(["30 days", daily, true]);
    el.innerHTML = `<div class="graph-head"><div style="display:flex;flex-direction:column;gap:4px">
        <h2 style="margin:0">Everyone on Steam right now</h2>
        <p class="sub" style="margin:2px 0 6px">Steam's own count, read every hour: people playing a game, and everyone signed in to Steam (many leave it running in the background).</p>
        <div style="display:flex;flex-wrap:wrap;align-items:baseline;gap:18px">
          <span><span style="font-size:34px;font-weight:900;color:#fff">${now ? n(now[1]) : "–"}</span> <span class="note" style="font-size:14px">in game</span></span>
          <span><span style="font-size:22px;font-weight:700;color:var(--text)">${now ? n(now[2]) : "–"}</span> <span class="note" style="font-size:14px">signed in</span></span></div></div>
        ${views.length > 1 ? `<div class="tabs" role="group" aria-label="Time range">${views.map((v, i) => `<button type="button" data-v="${i}" class="${i ? "" : "on"}" aria-pressed="${i ? "false" : "true"}">${esc(v[0])}</button>`).join("")}</div>` : ""}</div>
      <div class="graph"></div>
      <p class="note" style="margin:10px 0 0">${now ? `Last read ${esc(when(now[0].toISOString()))}. ` : ""}The graph shows people in game; the 30-day view shows each day's average with the peak shaded.
        Highest seen since we started counting (${esc(when(t.since))}): ${n(t.peakInGame[0])} in game, ${n(t.peakOnline[0])} signed in.</p>`;
    const g = el.querySelector(".graph");
    const draw = (i) => views[i] ? chart(g, views[i][1], views[i][2]) : (g.innerHTML = `<p class="note">Not enough readings yet; the graph fills in hour by hour.</p>`);
    el.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
      el.querySelectorAll(".tabs button").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      draw(+b.dataset.v);
    }));
    draw(0);
  }
  // A small 48-hour player graph for the #1 game (the full graph with tabs is on the game page).
  function spark(el, note, raw) {
    const pts = raw.map((x) => [new Date(x[0]).getTime(), x[1]]);
    const W = 300, H = 70, t0 = pts[0][0], t1 = pts[pts.length - 1][0] || t0 + 1;
    const lo = Math.min(...pts.map((x) => x[1])), hi = Math.max(...pts.map((x) => x[1]));
    const pad = (hi - lo) * 0.12 || hi * 0.05 || 1, a = Math.max(0, lo - pad), b = hi + pad;
    const X = (t) => ((t - t0) / Math.max(1, t1 - t0)) * W, Y = (v) => H - ((v - a) / (b - a)) * H;
    const line = pts.map((x) => `${X(x[0]).toFixed(1)},${Y(x[1]).toFixed(1)}`).join(" ");
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><polygon points="0,${H} ${line} ${W},${H}" fill="#66C0F4" fill-opacity="0.15"></polygon>
      <polyline points="${line}" fill="none" stroke="#66C0F4" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"></polyline></svg>`;
    note.textContent = `Last 48 hours · low ${short(lo)}, peak ${short(hi)}`;
  }
  // Deals right now: [id, name, year, steam, pic, store, currency, now, was, % off, link, ends, score]
  function dealsBlock(d) {
    if (!d || (!d.free && !d.big)) return "";
    const tile = (x) => `<a class="capsule deal" href="${esc(x[10])}" target="_blank" rel="noopener noreferrer" data-name="${esc(x[1])}">
      ${capsuleArt(x[3], pic(x[4]), x[1])}
      <div class="deal-info"><b class="deal-name">${esc(x[1])}</b>
        <div class="deal-left"><span class="deal-store">${esc(x[5])}</span>${x[11] ? `<span class="deal-store">Until ${esc(new Date(x[11] + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short" }))}</span>` : ""}</div>
        <div class="deal-price">${x[7] === 0
          ? `<span class="deal-free">FREE</span>`
          : `<span class="deal-off">-${esc(x[9])}%</span><span class="deal-now">${esc(money(x[7], x[6]))}</span>`}
          <s class="deal-was">${esc(money(x[8], x[6]))}</s></div>
      </div></a>`;
    return `<section><h2>Deals right now</h2>${sub("Checked every hour from Steam's specials and CheapShark's newest deals. * Prices may not be accurate: each opens the shop in a new tab, so check the actual price there before buying.")}
      ${d.free ? `<h3 class="deal-h">Free right now <span class="note">(normally paid)</span></h3><div class="capsules small-caps">${d.free.map(tile).join("")}</div>` : ""}
      ${d.big ? `<h3 class="deal-h">Big sales <span class="note">75% or more off, best reviewed first</span></h3><div class="capsules small-caps">${d.big.map(tile).join("")}</div>` : ""}</section>`;
  }
  function wireCharts(charts) {
    const body = app.querySelector(".chart-body");
    if (!body) return;
    const show = (i) => {
      // every list starts with 20 rows (Top 100 with 10); the rest (and any second part) wait behind Show more
      const tmp = document.createElement("div"); tmp.innerHTML = (charts[i][1] || "") + (charts[i][3] || "");
      const rows = [...tmp.children], FIRST = charts[i][4] || 20, more = rows.length > FIRST;
      body.innerHTML = `<div class="rows"></div>${more ? `<div class="rows more-rows" hidden></div>` : ""}
        <div class="chart-foot"><p class="note" style="margin:0">${esc(charts[i][2])}</p>${more ? `<button type="button" class="more-btn chart-more">Show all ${rows.length}</button>` : ""}</div>`;
      const [first, rest] = body.querySelectorAll(".rows");
      rows.forEach((r, k) => (k < FIRST ? first : rest).appendChild(r));
      const b = body.querySelector(".chart-more");
      if (b) b.addEventListener("click", () => { body.querySelector(".more-rows").hidden = false; b.remove(); });
      app.querySelectorAll(".charts .tabs button").forEach((b) => { const on = +b.dataset.c === i; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); });
    };
    app.querySelectorAll(".charts .tabs button").forEach((b) => b.addEventListener("click", () => show(+b.dataset.c)));
    show(0);
  }
  async function randomGame() {
    const pool = await getJSON("data/random.json").catch(() => []);
    if (pool.length) location.hash = "#/game/" + pool[Math.floor(Math.random() * pool.length)];
  }
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest && ev.target.closest("[data-random]");
    if (b) { ev.preventDefault(); randomGame(); }
  });
  // ---- Emulators, frontends and tools: one place to find how to play each platform.
  // ---------- Emulators, frontends and collection tools: one page, three tabs ----------
  const TOOL_TABS = [["emulators", "Emulators", "#/emulators"], ["frontends", "Frontends", "#/emulators/frontends"], ["collection", "Collection tools", "#/emulators/collection"]];
  // Licences that make a program open source (its code can be read, changed and shared)
  const OPEN_LICENCE = /\b(GPL|LGPL|MIT|BSD|MPL|ISC|Apache|Zlib|Unlicense|CC0|WTFPL|BSL|Artistic)/i;
  const OS_LIST = ["Windows", "macOS", "Linux", "Android", "iOS"];
  async function toolsPage(plat, tab = "emulators") {
    const d = await getJSON("data/tools.json");
    const t = TOOL_TABS.find((x) => x[0] === tab) || TOOL_TABS[0];
    document.title = `${t[1]} · LOLAS Game Sniffer`;
    const emus = d.emulators || [];
    const links = (e) => `<div class="tool-links">${[["Website", e.url], ["Source code", e.source]].filter((l) => safeUrl(l[1])).map((l) =>
      `<a class="linkbtn" href="${esc(l[1])}" target="_blank" rel="noopener noreferrer">${l[0]} ↗</a>`).join("")}</div>`;
    const licBadge = (e) => !e.licence ? "" : OPEN_LICENCE.test(e.licence) ? `<span class="lic open" title="${esc(e.licence)}">Open source</span>`
      : `<span class="lic" title="${esc(e.licence)}">${esc(/free/i.test(e.licence) ? "Free" : /source/i.test(e.licence) ? "Source available" : /non-?commercial|NC/i.test(e.licence) ? "Free, non-commercial" : e.licence.slice(0, 24))}</span>`;
    const osChips = (e) => `<span class="os-row">${OS_LIST.map((o) => `<i class="${(e.os || []).includes(o) ? "on" : ""}" title="${(e.os || []).includes(o) ? "Runs on " : "Not on "}${o}">${o}</i>`).join("")}</span>`;
    // opts.pick: [id, name to show (a RetroArch pick names its core), note]; opts.label: the badge text
    const card = (e, opts = {}) => `<div class="tool${opts.best ? " best" : ""}${opts.accurate ? " accurate" : ""}" id="t-${esc(e.id)}">
      <div class="tool-head"><b>${esc(opts.pick && opts.pick[1] ? opts.pick[1] : e.name)}</b>${opts.label ? `<span class="tool-best">${esc(opts.label)}</span>` : ""}${licBadge(e)}</div>
      ${opts.pick && opts.pick[2] ? `<p class="tool-pick">${esc(opts.pick[2])}</p>` : ""}
      ${e.release ? ((age) => `<p class="tool-rel${age > 730 ? " old" : ""}">${((v) => /^(latest|continu?ous|nightly|preview|dev|release-[0-9a-f]{6,})$/i.test(v) || !v ? "Latest build" : "Latest release " + esc(v))(String(e.release[0]).replace(/^release_/, "").replace(/_/g, "."))} · ${esc(new Date(e.release[1] + "T12:00:00Z").toLocaleDateString("en-GB", { month: "short", year: "numeric" }))}${age > 730 ? " · no new release for over 2 years" : ""}</p>`)((Date.now() - Date.parse(e.release[1])) / 864e5) : ""}
      ${e.achievements ? `<span class="tool-ra" title="Has RetroAchievements built in">RetroAchievements</span>` : ""}
      ${e.os && e.os.length ? osChips(e) : ""}
      <p>${esc(e.about || "")}</p>
      ${!opts.noSystems && e.systems && e.systems.length ? `<div class="chips">${e.systems.slice(0, 8).map(([sp, nm]) => `<a class="chip" href="#/emulators/${esc(sp)}" style="--c:${brandColour({ name: nm })}">${esc(shortName(nm))}</a>`).join("")}${e.systems.length > 8 ? `<span class="chip more">+${e.systems.length - 8} more</span>` : ""}</div>` : ""}
      ${e.lolas ? `<p class="tool-lolas"><b>With LOLAS:</b> ${esc(e.lolas)}</p>` : ""}
      ${e.compat ? `<p class="note" style="margin:0">Its compatibility ratings show on each game's page.</p>` : ""}
      ${links(e)}</div>`;
    const tabs = `<nav class="tabs tool-tabs" aria-label="Sections">${TOOL_TABS.map(([k, label, href]) => `<a class="${k === t[0] ? "on" : ""}" href="${href}"${k === t[0] ? ' aria-current="page"' : ""}>${label}
      <span class="note">${k === "emulators" ? emus.length : (d.frontends || []).filter((f) => (f.kind || "frontend") === (k === "frontends" ? "frontend" : "tool")).length}</span></a>`).join("")}</nav>`;

    if (t[0] !== "emulators") {
      const intro = { frontends: "Frontends gather every system's games into one place to browse and launch. Where the LOLAS database works with one, it says how.",
        collection: "Tools that tidy, check and scrape a game collection, and can use the database's ids and checksums." }[t[0]];
      app.innerHTML = `<div class="stack tools-page"><div><h1>${esc(t[1])}</h1>${sub(intro)}</div>${tabs}<div class="tools" id="tool-list">${
        (d.frontends || []).filter((f) => (f.kind || "frontend") === (t[0] === "frontends" ? "frontend" : "tool")).map((e) => card(e)).join("")}</div></div>`;
      return;
    }

    // every machine any emulator plays, with what plays it
    const machines = new Map();
    for (const e of emus) for (const [sp, nm] of e.systems || []) {
      if (!machines.has(sp)) machines.set(sp, { sp, name: nm, emus: [] });
      machines.get(sp).emus.push(e);
    }
    const best = d.best || {}, accurate = d.accurate || {};
    const ra = emus.find((e) => e.id === "retroarch");

    // ---- one machine: how to play it today ----
    const m = plat && machines.get(plat);
    if (m) {
      const colour = brandColour({ name: m.name });
      const top = best[m.sp] && m.emus.find((e) => e.id === best[m.sp][0]);
      const acc = accurate[m.sp] && m.emus.find((e) => e.id === accurate[m.sp][0]);
      const rest = m.emus.filter((e) => e !== top && e !== acc).sort((a, b) => (b.systems.length > 40) - (a.systems.length > 40) || a.name.localeCompare(b.name));
      const cores = (ra && ra.cores && ra.cores[m.sp]) || [];
      const nice = shortName(m.name);
      document.title = `Play the ${nice} · Emulators · LOLAS Game Sniffer`;
      app.innerHTML = `<div class="stack tools-page">
        <div class="crumbs"><a href="#/emulators">Emulators</a> › ${esc(nice)}</div>
        <section class="emu-band" style="--c:${colour}"><div><p class="ph-kind">How to play it today</p><h1>${esc(nice)}</h1>
          <p>${m.emus.length} emulator${m.emus.length > 1 ? "s" : ""} play${m.emus.length > 1 ? "" : "s"} its games${cores.length ? `, plus ${cores.length} RetroArch core${cores.length > 1 ? "s" : ""}` : ""}. You need your own copies of the games: LOLAS never links to downloads of them.</p></div>
          <a class="emu-plat-link" href="#/platform/${esc(slug(m.name))}">Its games and history →</a></section>
        ${top ? `<section><h2 class="h3">Best way to play</h2><div class="tools featured">${card(top, { best: true, noSystems: true, label: "Best for most people", pick: best[m.sp] })}${acc ? card(acc, { accurate: true, noSystems: true, label: "Most accurate", pick: accurate[m.sp] }) : ""}</div>
          ${((lk) => lk && m.emus.some((e) => e.id === lk[0]) ? `<p class="emu-looks"><b>For looks: ${esc(lk[1])}.</b> ${esc(lk[2])} ${esc((best[m.sp] || [])[1] || top.name)} is still the pick for most people.</p>` : "")((d.looks || {})[m.sp])}
          ${((bc) => top.id === "mednafen" && bc ? `<p class="emu-looks easy"><b>Easiest way to use it: ${esc(bc)} in RetroArch.</b> Mednafen on its own has no menus, so most people play its emulator through RetroArch's ${esc(bc)} core, or add the Mednaffe front end.</p>` : "")(cores.find((c) => /^Beetle/.test(c) && !/HW|Super/.test(c)))}</section>` : ""}
        ${rest.length ? `<section><h2 class="h3">${top ? "Other ways to play it" : "Ways to play it"}</h2><div class="tools" id="tool-list">${rest.map((e) => card(e, { noSystems: true })).join("")}</div></section>` : `<div id="tool-list"></div>`}
        ${((pv) => pv.length ? `<section class="panel"><h2 class="h3" style="margin-top:0">Preservation projects</h2>${pv.map(([nm, by, about, url]) => `<p class="emu-pres"><b>${esc(nm)}</b> by ${esc(by)}. ${esc(about)} <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">About the project ↗</a></p>`).join("")}</section>` : "")((d.preservation || {})[m.sp] || [])}
        ${cores.length ? `<section class="panel"><h2 class="h3" style="margin-top:0">RetroArch cores for it</h2>${sub("RetroArch runs emulators as \u201ccores\u201d. Install one of these from its Online Updater.")}<div class="chips">${cores.map((c) => `<span class="chip" style="--c:${colour}">${esc(c)}</span>`).join("")}</div></section>` : ""}
        <p><a href="#/emulators">← Every machine and emulator</a></p></div>`;
      return;
    }

    // ---- every machine and emulator ----
    const groups = new Map();
    for (const x of machines.values()) {
      const b = brandOf({ name: x.name }) || (/arcade|mame|neo geo|cps|naomi/i.test(x.name) ? "Arcade" : "Other");
      if (!groups.has(b)) groups.set(b, []);
      groups.get(b).push(x);
    }
    const order = [...groups.entries()].sort((a, b) => (a[0] === "Other") - (b[0] === "Other") || b[1].length - a[1].length);
    const openCount = emus.filter((e) => OPEN_LICENCE.test(e.licence || "")).length;
    app.innerHTML = `<div class="stack tools-page">
      <section class="emu-hero"><div><p class="hh-eyebrow">EMULATORS</p><h1>Play any machine on what you already own</h1>
        <p>Emulators act like the original console or computer, so its games run on your PC, Mac, phone or handheld. Lola has checked ${n(emus.length)} of them across ${n(machines.size)} machines, and picked the best for each.</p></div>
        <div class="soon-stats"><div><b>${n(emus.length)}</b><span>emulators</span></div><div><b>${n(machines.size)}</b><span>machines</span></div><div><b>${n(openCount)}</b><span>open source</span></div></div></section>
      ${tabs}
      <div class="emu-controls">
        <input type="search" id="emu-find" placeholder="Find a machine or emulator" aria-label="Find a machine or emulator" autocomplete="off">
        <div class="emu-os" role="group" aria-label="Runs on">${["Any device", ...OS_LIST].map((o, i) => `<button type="button" data-os="${i ? o : ""}" class="${i ? "" : "on"}">${o}</button>`).join("")}</div>
        <label class="emu-open"><input type="checkbox" id="emu-open"> Open source only</label>
      </div>
      <section id="emu-machines"></section>
      <section><div class="graph-head"><h2 style="margin:0">Every emulator</h2><span class="note" id="emu-count"></span></div><div class="tools" id="tool-list"></div></section>
    </div>`;
    const find = app.querySelector("#emu-find"), openBox = app.querySelector("#emu-open");
    let os = "";
    const fits = (e) => (!os || (e.os || []).includes(os)) && (!openBox.checked || OPEN_LICENCE.test(e.licence || ""));
    const draw = () => {
      const q = find.value.trim().toLowerCase();
      const hit = (txt) => !q || txt.toLowerCase().includes(q);
      // machines: those with at least one emulator that fits the device and licence filters
      const tiles = order.map(([brand, list]) => {
        const shown = list.filter((x) => (hit(x.name) || hit(shortName(x.name))) && x.emus.some(fits)).sort((a, b) => b.emus.length - a.emus.length || a.name.localeCompare(b.name));
        return shown.length ? `<div class="emu-group"><h3>${esc(brand)} <small>${shown.length}</small></h3><div class="emu-tiles">${shown.map((x) => {
          const b = best[x.sp] && x.emus.find((e) => e.id === best[x.sp][0] && fits(e));
          const k = x.emus.filter(fits).length;
          const cut = shortName(x.name).replace(new RegExp("^" + brand.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + " "), "");
          const tileName = /^[A-Za-z]/.test(cut) && cut !== shortName(x.name) ? cut : shortName(x.name);   // "Game Boy", but "Nintendo 64" stays whole
          return `<a class="emu-tile" href="#/emulators/${esc(x.sp)}" style="--c:${brandColour({ name: x.name })}"><b>${esc(tileName)}</b><span>${b ? "Best: " + esc(best[x.sp][1] || b.name) : ""}</span><small>${k} way${k > 1 ? "s" : ""} to play</small></a>`; }).join("")}</div></div>` : "";
      }).join("");
      app.querySelector("#emu-machines").innerHTML = `<h2 style="margin:0 0 8px">Pick a machine</h2>${tiles || `<p class="note">No machine matches that.</p>`}`;
      const list = emus.filter((e) => fits(e) && (hit(e.name) || hit(e.about || "") || (e.systems || []).some(([, nm]) => hit(nm))))
        .sort((a, b) => b.systems.length - a.systems.length || a.name.localeCompare(b.name));
      app.querySelector("#tool-list").innerHTML = list.map((e) => card(e)).join("") || `<p class="note">No emulator matches that.</p>`;
      app.querySelector("#emu-count").textContent = `${list.length} of ${emus.length}`;
    };
    find.addEventListener("input", draw);
    openBox.addEventListener("change", draw);
    app.querySelectorAll(".emu-os button").forEach((b) => b.addEventListener("click", () => {
      os = b.dataset.os; app.querySelectorAll(".emu-os button").forEach((x) => x.classList.toggle("on", x === b)); draw();
    }));
    draw();
  }
  // ---- ROM lookup: find a game from its file. The checksum is worked out here in the browser; the file never leaves
  // the visitor's computer. Zips are read from their own index (each file's CRC is stored there), so nothing is unpacked.
  const CRC_TABLE = (() => { const t = new Uint32Array(256); for (let i = 0; i < 256; i++) { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[i] = c >>> 0; } return t; })();
  async function crc32File(file, progress) {
    let crc = 0xFFFFFFFF; const step = 4 << 20;
    for (let pos = 0; pos < file.size; pos += step) {
      const buf = new Uint8Array(await file.slice(pos, pos + step).arrayBuffer());
      for (let i = 0; i < buf.length; i++) crc = CRC_TABLE[(crc ^ buf[i]) & 0xFF] ^ (crc >>> 8);
      if (progress) progress(Math.min(1, (pos + step) / file.size));
    }
    return ((crc ^ 0xFFFFFFFF) >>> 0).toString(16).toUpperCase().padStart(8, "0");
  }
  async function zipEntries(file) {
    // the end-of-central-directory record is in the last 64 KB; it points at the list of files with their CRCs
    const tail = new DataView(await file.slice(Math.max(0, file.size - 65558)).arrayBuffer());
    let e = -1;
    for (let i = tail.byteLength - 22; i >= 0; i--) if (tail.getUint32(i, true) === 0x06054b50) { e = i; break; }
    if (e < 0) return null;
    const count = tail.getUint16(e + 10, true), size = tail.getUint32(e + 12, true), off = tail.getUint32(e + 16, true);
    const cd = new DataView(await file.slice(off, off + size).arrayBuffer());
    const out = []; let p = 0;
    for (let i = 0; i < count && p + 46 <= cd.byteLength; i++) {
      if (cd.getUint32(p, true) !== 0x02014b50) break;
      const crc = cd.getUint32(p + 16, true), nlen = cd.getUint16(p + 28, true), xlen = cd.getUint16(p + 30, true), clen = cd.getUint16(p + 32, true);
      const name = new TextDecoder().decode(new Uint8Array(cd.buffer, cd.byteOffset + p + 46, nlen));
      if (!name.endsWith("/")) out.push([name, crc.toString(16).toUpperCase().padStart(8, "0")]);
      p += 46 + nlen + xlen + clen;
    }
    return out;
  }
  async function findCode(code) {
    const c = code.toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (!c) return null;
    const tries = [];
    if (/^[0-9A-F]{8}$/.test(c)) tries.push(["crc", c, c.slice(0, 2)]);
    tries.push(["serial", c, c.slice(0, 1)]);
    const m = code.trim().toLowerCase().replace(/\.(zip|7z|chd)$/, "");
    if (/^[a-z0-9_]{1,24}$/.test(m)) tries.push(["mame", m, m.slice(0, 1)]);
    for (const [kind, k, b] of tries) {
      const d = await getJSON(`data/${kind}/${b}.json`).catch(() => ({}));
      if (d[k]) return [kind, k, d[k]];
    }
    return null;
  }
  // ---------- ROM lookup: identify game files (or a whole folder) on the visitor's own computer ----------
  // Checksums are worked out in the browser; no file ever leaves the computer. Results can be copied or saved as CSV.
  const codeKind = (v) => { const c = v.trim(); if (!c) return "";
    if (/^[0-9a-f]{8}$/i.test(c)) return "CRC32 checksum"; if (/^[a-z]{4}[-_ ]?\d{3}\.?\d{2}$/i.test(c)) return "disc serial";
    if (/^[0-9a-f]{32}$/i.test(c) || /^[0-9a-f]{40}$/i.test(c)) return "MD5 / SHA-1 (only CRC32 is matched)";
    if (/^[a-z0-9_]{1,24}(\.zip|\.7z)?$/i.test(c)) return "MAME set name"; return "serial or code"; };
  async function lookupPage(arg) {
    document.title = "ROM lookup · LOLAS Game Sniffer";
    const home = await getJSON("data/home.json").catch(() => ({}));
    const lk = home.lookup || {};
    app.innerHTML = `<div class="stack lookup-page">
      <section class="lk-hero"><div class="lk-hero-text"><p class="hh-eyebrow">ROM LOOKUP</p><h1>Identify any game file</h1>
        <p class="lk-lead">Drop in ROMs, disc images, zips or a whole folder. Lola works out each file's fingerprint and tells you exactly which game it is, the platform and where to read more.</p>
        <p class="lk-private"><b>Private by design:</b> files are read only in your browser; nothing is uploaded.</p></div>
        <div class="lk-stats">${[["Checksums", lk.crc, "No-Intro and Redump"], ["Disc serials", lk.serial, "PlayStation, Sega and more"], ["MAME sets", lk.mame, "arcade games"]]
          .map(([t, v, s_]) => v ? `<div><b>${n(v)}</b><span>${t}</span><small>${s_}</small></div>` : "").join("")}</div></section>
      <div class="lk-inputs">
        <section class="lk-drop drop" tabindex="0">${LOLA_SNIFF}<b>Drop game files or a folder here</b>
          <span class="note">ROMs, disc images or .zip files · checked on your computer</span>
          <div class="lk-btns"><label class="btn">Choose files<input type="file" id="lk-file" multiple hidden></label>
            <label class="btn ghost">Choose a folder<input type="file" id="lk-dir" webkitdirectory multiple hidden></label></div></section>
        <section class="panel lk-code-box"><h2 class="h3">Or type a code</h2>
          <form id="lk-form" class="lk-form"><input id="lk-code" placeholder="Checksum, disc serial or MAME set" autocomplete="off" spellcheck="false" value="${esc(arg || "")}"><button type="submit">Find</button></form>
          <p class="note lk-kind" aria-live="polite"></p>
          <div class="lk-examples">${[["3337EC46", "CRC32"], ["SLUS-20946", "Disc serial"], ["sf2", "MAME set"]].map(([c, w]) =>
            `<button type="button" class="lk-ex" data-code="${c}"><code>${c}</code><span>${w}</span></button>`).join("")}</div>
          <details class="lk-help"><summary>What works best</summary><ul>
            <li><b>Cartridge games</b> and single-file images: drop the file; its CRC32 is matched against No-Intro and Redump.</li>
            <li><b>CD and DVD games:</b> the serial printed on the disc or box (like SLUS-20946) is the surest match.</li>
            <li><b>Arcade:</b> by MAME set name (sf2.zip, or just sf2).</li>
            <li><b>Files over 2 GB:</b> use the serial number instead.</li></ul></details></section>
      </div>
      <section class="panel lk-res-panel"><div class="lk-res-head"><h2 class="h3">Results</h2><span class="lk-sum note"></span>
          <div class="lk-actions" hidden><button type="button" class="lk-copy">Copy list</button><button type="button" class="lk-csv">Save as CSV</button><button type="button" class="lk-clear">Clear</button></div></div>
        <div id="lk-out" class="lk-results"><p class="note lk-empty">Nothing looked up yet. Drop a file, pick a folder, or try one of the examples.</p></div></section>
      <p class="note">For frontends and tools, the same answers are plain files (<code>data/crc/</code>, <code>data/serial/</code>, <code>data/mame/</code>), described on the <a href="#/about#use-the-data">About page</a>.</p>
    </div>`;
    const out = app.querySelector("#lk-out"), sum = app.querySelector(".lk-sum"), acts = app.querySelector(".lk-actions");
    const MATCH = { crc: "CRC32", serial: "Serial", mame: "MAME set" };
    const found = [];        // [file or code, game name, platforms, match kind, key] for copy and CSV
    let hits = 0, misses = 0;
    const tally = () => { sum.textContent = `${n(hits)} found · ${n(misses)} not found`; acts.hidden = !(hits + misses); };
    const show = (label, hit) => {
      const empty = out.querySelector(".lk-empty"); if (empty) empty.remove();
      const row = document.createElement("div"); row.className = "lk-result" + (hit ? "" : " miss");
      if (hit) {
        hits++; const [q, name, plats] = hit[2];
        found.push([label, name, (plats || []).join(" / "), MATCH[hit[0]] || hit[0], hit[1]]);
        row.innerHTML = `<div class="lk-art"></div><div class="lk-game"><a class="lk-name" href="#/game/${esc(q)}${(plats || [])[0] ? "/on/" + esc(slug(plats[0])) : ""}">${esc(name)}</a>
            <div class="lk-plats">${(plats || []).map((p) => `<span class="chip">${esc(p)}</span>`).join("")}</div>
            ${label.toUpperCase() !== String(hit[1]).toUpperCase() ? `<span class="lk-file">${esc(label)}</span>` : ""}</div>
          <div class="lk-match"><span class="lk-ok">✓ ${esc(MATCH[hit[0]] || hit[0])} match</span><code>${esc(hit[1])}</code></div>`;
        loadGame(q).then((g) => { const box = row.querySelector(".lk-art"); if (g && box) box.innerHTML = capsuleArt(g.steam, Object.assign({}, g.igdb || {}, g.box ? { box: g.box } : {}), name, "small"); }).catch(() => {});
      } else {
        misses++; found.push([label, "", "", "", "not found"]);
        row.innerHTML = `<div class="lk-art"></div><div class="lk-game"><span class="lk-name">${esc(label)}</span><span class="note">Not in the No-Intro, Redump or MAME lists. A hacked, translated or modified file has a different fingerprint.</span></div>
          <div class="lk-match"><span class="lk-none">Not found</span></div>`;
      }
      out.prepend(row); tally();
    };
    const kindEl = app.querySelector(".lk-kind"), codeEl = app.querySelector("#lk-code");
    codeEl.addEventListener("input", () => { const k = codeKind(codeEl.value); kindEl.textContent = k ? "Looks like a " + k : ""; });
    app.querySelectorAll(".lk-ex").forEach((b) => b.addEventListener("click", () => { codeEl.value = b.dataset.code; app.querySelector("#lk-form").requestSubmit(); }));
    app.querySelector("#lk-form").addEventListener("submit", async (ev) => { ev.preventDefault(); const v = codeEl.value.trim(); if (v) show(v, await findCode(v)); });
    const handle = async (files) => {
      for (const f of files) {
        if (/^\./.test(f.name) || /\.(txt|nfo|jpg|png|xml|dat|cue|m3u|sav|srm|state)$/i.test(f.name)) continue;   // not game data
        const empty = out.querySelector(".lk-empty"); if (empty) empty.remove();
        const status = document.createElement("p"); status.className = "note lk-status"; status.textContent = `Sniffing ${f.name}…`; out.prepend(status);
        try {
          const setName = f.name.toLowerCase().replace(/\.(zip|7z)$/, "");
          if (setName !== f.name.toLowerCase() && /^[a-z0-9_]{1,24}$/.test(setName)) {
            const d = await getJSON(`data/mame/${setName.slice(0, 1)}.json`).catch(() => ({}));
            if (d[setName]) { status.remove(); show(f.name, ["mame", setName, d[setName]]); continue; }
          }
          const head = new Uint8Array(await f.slice(0, 4).arrayBuffer());
          if (head[0] === 0x50 && head[1] === 0x4B) {
            const list = await zipEntries(f) || [];
            status.remove();
            if (!list.length) show(f.name + " (zip could not be read)", null);
            for (const [name, crc] of list) show(`${f.name} › ${name}`, await findCode(crc));
          } else if (f.size > 2 * 1024 ** 3) {
            status.textContent = `${f.name} is very large; try its serial number instead.`;
          } else {
            const crc = await crc32File(f, (x) => { status.textContent = `Sniffing ${f.name}… ${Math.round(x * 100)}%`; });
            status.remove(); show(f.name, await findCode(crc) || null);
          }
        } catch (e) { status.textContent = `${f.name}: could not be read.`; }
      }
    };
    app.querySelector("#lk-file").addEventListener("change", (ev) => handle([...ev.target.files]));
    app.querySelector("#lk-dir").addEventListener("change", (ev) => handle([...ev.target.files]));
    const drop = app.querySelector(".lk-drop");
    drop.addEventListener("dragover", (ev) => { ev.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (ev) => { ev.preventDefault(); drop.classList.remove("over"); handle([...ev.dataTransfer.files]); });
    const lines = () => found.map((r) => r.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(","));
    app.querySelector(".lk-copy").addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(found.map((r) => r[4] === "not found" ? `${r[0]}\tnot found` : `${r[0]}\t${r[1]}\t${r[2]}`).join("\n")); sum.textContent += " · copied"; } catch (e) { }
    });
    app.querySelector(".lk-csv").addEventListener("click", () => {
      const blob = new Blob([["\"file or code\",\"game\",\"platforms\",\"matched by\",\"fingerprint\"", ...lines()].join("\n")], { type: "text/csv" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "lola-rom-lookup.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    });
    app.querySelector(".lk-clear").addEventListener("click", () => { found.length = 0; hits = misses = 0; out.innerHTML = `<p class="note lk-empty">Cleared.</p>`; tally(); acts.hidden = true; sum.textContent = ""; });
    if (arg) { kindEl.textContent = "Looks like a " + codeKind(arg); app.querySelector("#lk-form").requestSubmit(); }
  }
  // ---- "About this game": the opening of the game's Wikipedia article, read live from Wikipedia (CC BY-SA 4.0),
  // so it is always current and the database file doesn't grow. Shown only when the article is a real article.
  async function aboutFromWikipedia(g) {
    const link = (g.links || []).find((l) => /^https:\/\/en\.wikipedia\.org\/wiki\//.test(l[1]));
    const box = app.querySelector("#about-game");
    if (!link || !box) return;
    const title = decodeURIComponent(link[1].split("/wiki/")[1] || "");
    try {
      const r = await fetch("https://en.wikipedia.org/api/rest_v1/page/summary/" + encodeURIComponent(title), {headers: {Accept: "application/json"}});
      if (!r.ok) return;
      const d = await r.json();
      if (d.type !== "standard" || !d.extract || box.isConnected === false) return;
      box.innerHTML = `<div class="label" style="margin-bottom:10px">About this game</div><p class="about-text"></p>
        <p class="note" style="margin:8px 0 0">From <a target="_blank" rel="noopener noreferrer"></a> on Wikipedia, available under
        <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>.</p>`;
      box.querySelector(".about-text").textContent = d.extract;
      const a = box.querySelector(".note a");
      a.textContent = "the article “" + (d.title || title) + "”";
      a.href = (d.content_urls && d.content_urls.desktop && safeUrl(d.content_urls.desktop.page)) ? d.content_urls.desktop.page : link[1];
      box.hidden = false;
    } catch (e) { /* no summary: the page is complete without it */ }
  }
  // ---- how long to beat (IGDB players' times) and the awards panel ----
  const hours = (m) => {
    if (m < 60) return `${m} mins`;
    const h = Math.round(m / 30) / 2, whole = Math.floor(h);
    return `${whole ? whole : ""}${h % 1 ? "½" : ""} hour${h > 1 ? "s" : ""}`;
  };
  const ICON = {
    beat: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="13" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 13V9M9 2h6M12 2v3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    complete: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 21V4M5 4h11l-2 4 2 4H5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>',
    master: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10v4a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M10 17h4" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>',
  };
  // ---------- prices and performance (weekly store and Steam facts) ----------
  const money = (v, cur) => v == null || v === "" ? "–" : new Intl.NumberFormat(cur === "GBP" ? "en-GB" : "en-US", { style: "currency", currency: cur }).format(v);
  // Each store's price shown in that store's own style (colours and layout read from the stores' pages, Dec 2026).
  // Store names are plain text in the store's colours: no store logos are copied.
  const STORE = { "Steam": "steam", "Xbox": "xbox", "PlayStation Store": "ps", "Nintendo eShop": "eshop",
    "GOG": "gog", "Epic Games Store": "epic", "Humble Store": "humble", "Ubisoft Store": "ubi", "EA app": "ea",
    "Fanatical": "fanatical", "Green Man Gaming": "gmg", "Gamesplanet": "gp",
    "Battle.net": "bnet", "App Store": "apple", "Google Play": "gplay", "Meta Quest Store": "meta", "itch.io": "itch",
    "Game Jolt": "gj", "Amazon Luna": "luna" };
  function priceRow(r, cur, variant) {
    const [store, ed, now, was, ends, url, extra] = r;
    const k = STORE[store] || "other";
    const off = was && now != null && was > now ? Math.round((1 - now / was) * 100) : 0;
    const m = (v) => esc(money(v, cur));
    const endTxt = ends ? new Date(ends + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "numeric", year: "numeric" }) : "";
    let price;
    if (r[7] === "pending") price = `<span class="s-pending">Check store</span>`;
    else if (r[7] === "unsold") price = `<span class="s-pending">See the store</span>`;
    else if (r[7] === "search") price = `<span class="s-pending">Find it in the store ↗</span>`;
    else if (r[7] === "link") price = `<span class="s-pending">See the price on its site ↗</span>`;   // a shop with no price feed (Battle.net)
    else if (now == null) price = `<span class="note">price read weekly</span>`;
    else if (k === "steam") price = `<span class="sp">${off ? `<span class="sp-off">-${off}%</span><span class="sp-pr"><s>${m(was)}</s><b>${now === 0 ? "Free" : m(now)}</b></span>` : `<span class="sp-pr"><b>${now === 0 ? "Free to Play" : m(now)}</b></span>`}</span>`;
    else if (k === "xbox") price = `<span class="xp">${off ? `<span class="xp-tag">-${off}%</span><s>${m(was)}</s>` : ""}<b class="${off ? "sale" : ""}">${now === 0 ? "Free" : m(now)}</b></span>`;
    else if (k === "ps") price = `<span class="pp"><b>${now === 0 ? "Free" : m(now)}</b>${off ? `<s>${m(was)}</s><span class="pp-tag">Save ${off}%</span>` : ""}</span>`;
    else if (k === "eshop") price = `<span class="ep">${off ? `<s>${m(was)}</s>` : ""}<b>${now === 0 ? "Free download" : m(now)}</b>${off ? `<span class="ep-off">(-${off}%)</span>` : ""}</span>`;
    else price = `<span class="op">${off ? `<span class="op-tag">-${off}%</span><s>${m(was)}</s>` : ""}<b>${now === 0 ? "Free" : m(now)}</b></span>`;
    const low = r[7] && typeof r[7] === "object" ? r[7] : null;      // lowest in our readings, once there's a week of them
    const lowTxt = low && now != null && now > low.lowest + 0.001 ? `Lowest seen ${money(low.lowest, cur)} (${new Date(low.on + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short" })})` : "";
    const sub = [ed, ends ? (k === "ps" ? "Offer ends " : k === "eshop" ? "Offer until: " : "Sale ends ") + endTxt : "", lowTxt].filter(Boolean);
    const badges = (extra || []).map((b) => b === "gamepass" ? `<span class="gp-pill">GAME PASS</span>`
      : b === "psplus" ? `<span class="psplus-pill" title="Included with a PlayStation Plus membership">PS Plus</span>` : "").join("")
      + (low && now != null && now <= low.lowest + 0.001 && was ? `<span class="low-pill" title="The lowest price we've seen here since ${esc(low.since)}">LOWEST YET</span>` : "");
    return `<a class="srow s-${k} v-${variant}" href="${esc(url || "#")}" target="_blank" rel="noopener nofollow">
      <span class="s-name">${esc(store === "PlayStation Store" ? "PlayStation Store" : store)}${badges}</span>
      <span class="s-price">${price}</span>
      ${sub.length ? `<span class="s-sub">${sub.map((x) => `<span>${esc(x)}</span>`).join("")}</span>` : ""}</a>`;
  }
  // A subscription that includes the game: [service id, service, tier, how, {region: [per month, cur, billed, months]}, url, note]
  const SUB_HOW = { included: "Included", claim: "Claim free", stream: "Stream it" };
  function subRow(x, rg) {
    const [sid, sname, tier, how, pr, url, note] = x;
    const p = (pr || {})[rg];
    const price = p ? `<span class="sub-pr"><b>${esc(money(p[0], p[1]))}</b><small>/mo</small></span>${p[3] && p[3] !== 1 ? `<span class="sub-billed">billed ${esc(money(p[2], p[1]))} ${p[3] === 12 ? "yearly" : `every ${p[3]} months`}</span>` : ""}`
      : `<span class="sub-billed">See price on its site</span>`;
    const what = how === "claim" ? "This month's free game: claim it, keep it while you're a member"
      : how === "stream" ? "Stream the original, no download" : sid === "psplus" && tier === "Extra" && !note ? "In the game library (also in Premium)"
      : "In the game library";
    // "Also in Premium and Ultimate": only the cheapest tier gets a row, the dearer ones that have it are named
    const text = note && /^Also in /.test(note) ? `${what} · ${note}` : (note || what);
    return `<a class="subrow sub-${esc(sid)}" href="${esc(url)}" target="_blank" rel="noopener nofollow">
      <span class="subrow-name"><b>${esc(sname)}</b><small>${esc(sname === tier ? "" : tier)}</small></span>
      <span class="subrow-mid"><span class="subrow-how">${esc(SUB_HOW[how] || "Included")}</span><span class="subrow-what">${esc(text)}</span></span>
      <span class="subrow-price">${price}</span></a>`;
  }
  // Which machine a store sells for, to check a pre-order against the platforms a game is announced for
  const STORE_FAMILY = (store) => store === "Xbox" ? "xbox" : store === "PlayStation Store" ? "ps" : store === "Nintendo eShop" ? "nintendo" : "pc";
  const familiesOf = (plats) => new Set((plats || []).map((p) => /xbox/i.test(p) ? "xbox" : /playstation|^ps\d/i.test(p) ? "ps"
    : /switch|nintendo/i.test(p) ? "nintendo" : /windows|^pc|mac|linux|steam/i.test(p) ? "pc" : "").filter(Boolean));
  function pricePanel(m, g) {
    const soon = g && upcoming(g);
    let hidden = 0;
    if (soon && m.prices) {         // a pre-order only for a platform the game is announced for
      const fams = familiesOf(g.platforms);
      if (fams.size) m = Object.assign({}, m, { prices: Object.fromEntries(Object.entries(m.prices).map(([r, rows]) =>
        [r, rows.filter((x) => { const ok = x[0] === "Xbox" && fams.has("pc") || fams.has(STORE_FAMILY(x[0])); if (!ok) hidden++; return ok; })])) });
    }
    // m.prices = {US: [[store, edition, now, was, endsISO, url, [badges]], ...], GB: [...]}; m.subs = [subscription rows]
    const subs = m.subs || [];
    const regions = ["GB", "US"].filter((r) => (m.prices && (m.prices[r] || []).length) || subs.some((x) => (x[4] || {})[r]) || (r === "GB" && m.ggdeals));
    if (!regions.length && !subs.length) return "";
    if (!regions.length) regions.push("GB");
    const cur = { US: "USD", GB: "GBP" };
    const variant = "buttons";   // style C, chosen 27 Dec 2026
    const pref = (() => { try { return localStorage.getItem("lolas-region"); } catch (e) { return null; } })();
    const first = regions.includes(pref) ? pref : regions[0];
    return `<div class="panel market"><div class="graph-head"><div class="label">${soon ? "Pre-order or wishlist · prices today*" : "Ways to play it · prices today*"}</div>
      <div class="tabs" role="group" aria-label="Region">${regions.map((r) => `<button type="button" data-r="${r}" class="${r === first ? "on" : ""}" aria-pressed="${r === first}">${r === "GB" ? "UK £" : "US $"}</button>`).join("")}</div></div>
      ${regions.map((r) => `<div class="price-list stores-${variant}" data-r="${r}"${r === first ? "" : " hidden"}>
        ${(m.prices && (m.prices[r] || []).length) ? `<div class="buy-head"><span class="buy-kind">${soon ? "Pre-order" : "Buy it"}</span><span class="note">${soon ? "pay now or reserve it, yours on release day" : "pay once, yours to keep"}</span></div>${m.prices[r].map((x) => priceRow(x, cur[r], variant)).join("")}` : ""}
        ${r === "GB" && m.ggdeals ? `<a class="ggd-row" href="${esc(m.ggdeals[3])}" target="_blank" rel="noopener nofollow">
          <span>Cheapest official PC shop now <b>${esc(money(m.ggdeals[0], m.ggdeals[2]))}</b>${m.ggdeals[1] != null ? ` · lowest ever <b>${m.ggdeals[1] === 0 ? "free (a giveaway)" : esc(money(m.ggdeals[1], m.ggdeals[2]))}</b>` : ""}</span>
          <span class="ggd-src">Prices from GG.deals ↗</span></a>` : ""}
        ${subs.length ? `<div class="buy-head subs-head2"><span class="buy-kind sub-kind">Play it with a subscription</span><span class="note">monthly price, while you're a member</span></div>${subs.map((x) => subRow(x, r)).join("")}
          <a class="note sub-more" href="#/subscriptions">Compare every subscription →</a>` : ""}
      </div>`).join("")}
      <p class="price-warn"><b>* Prices may not be accurate.</b> Visit the store or service for the actual price before buying or subscribing.${soon ? " Pre-order prices and editions can change before release." : ""}</p>
      ${soon && hidden ? `<p class="note" style="margin:6px 0 0">${hidden} store listing${hidden > 1 ? "s" : ""} for platforms this game isn't announced for ${hidden > 1 ? "are" : "is"} left out.</p>` : ""}
      <p class="note sniff-note"><span aria-hidden="true">🐾</span> Lola hasn't sniffed out every store and subscription yet, so some ways to buy or play this game may be missing here.</p>
      <p class="note" style="margin:6px 0 0">Read from each store's and service's own website ${m.checked ? `on ${esc(m.checked)}` : "every week"}. Names and colours are their owners' trademarks.</p></div>`;
  }
  function perfPanel(m) {
    const fps = m.fps || [];      // [[device name, average fps, samples, [% of play per 5-fps band from 0]], ...]
    const RATE = { verified: ["Verified", "ok"], playable: ["Playable", "mid"], unsupported: ["Unsupported", "bad"] };
    const chips = (m.devices || []).map(([dev, r]) => RATE[r] ? `<span class="dev-chip ${RATE[r][1]}">${esc(dev)} · ${RATE[r][0]}</span>` : "").join("");
    const bars = (h) => `<div class="fps-bars" aria-hidden="true">${h.map((v, i) => `<span style="height:${Math.max(2, Math.min(100, v))}%" title="${i * 5}–${i * 5 + 4} fps: ${v}%"></span>`).join("")}</div>
      <div class="fps-axis"><span>0</span><span>30</span><span>60</span><span>90</span><span>120 fps</span></div>`;
    if (!fps.length && !chips && !m.proton) return "";
    return `<div class="panel perf"><div class="label" style="margin-bottom:12px">Performance · measured by players</div>
      ${fps.length ? `<div class="fps-grid">${fps.map(([dev, avg, n, h]) => `<div class="fps-card"><span class="note">${esc(dev)}</span>
        <span class="fps-val">${esc(Math.round(avg))}<small> fps average</small></span>${h && h.length ? bars(h) : ""}<span class="note">from ${n.toLocaleString("en-GB")} play samples</span></div>`).join("")}</div>` : ""}
      ${chips ? `<div class="dev-chips">${chips}</div>` : ""}
      ${m.proton ? `<p style="margin:12px 0 0">Linux / Proton: <b class="proton ${esc(m.proton[0])}">${esc(m.proton[0][0].toUpperCase() + m.proton[0].slice(1))}</b> <span class="note">from ${esc(m.proton[1])} player reports on ProtonDB</span></p>` : ""}
      ${m.anticheat ? `<p style="margin:6px 0 0">Anti-cheat: ${esc(m.anticheat)}</p>` : ""}
      <p class="note" style="margin:10px 0 0">Frame rates and device ratings: Valve, from players who share anonymous data on Steam. Linux ratings: ProtonDB.</p></div>`;
  }
  function steamStatsPanel(m) {
    const s = m.steamspy; if (!s) return "";
    const h = (min) => min ? (min / 60).toFixed(1) + " h" : "–";
    return `<div class="panel"><div class="label" style="margin-bottom:10px">On Steam</div><dl class="kv" style="grid-template-columns:150px 1fr;font-size:14px">
      <dt>Owners (estimate)</dt><dd>${esc(s.owners)}</dd><dt>Average playtime</dt><dd>${h(s.avg)}</dd><dt>Typical playtime</dt><dd>${h(s.median)}</dd>
      ${s.tags ? `<dt>Players' tags</dt><dd>${s.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join(" ")}</dd>` : ""}</dl>
      <p class="note" style="margin:10px 0 0">Estimates from SteamSpy. "Typical" is the median: half of players played longer.</p></div>`;
  }
  function marketWire(root) {
    root.querySelectorAll(".market .tabs button").forEach((b) => b.addEventListener("click", () => {
      const panel = b.closest(".market");
      panel.querySelectorAll(".tabs button").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      panel.querySelectorAll(".price-list").forEach((l) => { l.hidden = l.dataset.r !== b.dataset.r; });
      try { localStorage.setItem("lolas-region", b.dataset.r); } catch (e) { }     // the Subscriptions page uses the same choice
    }));
  }

  // Preview of the new cards with real numbers from the 27 Dec 2026 lab runs (Hollow Knight). Not linked from the menu.
  const PREVIEW = { game: "Q29300592", checked: "27 Dec 2026",
    prices: {
      US: [["Steam", "", 7.49, 14.99, null, "https://store.steampowered.com/app/367520/"],
           ["Xbox", "Voidheart Edition", 7.49, 14.99, "2026-12-28", "https://www.xbox.com/en-US/games/store/x/9MW9469V91LM", ["gamepass"]],
           ["PlayStation Store", "Voidheart Edition", 14.99, 14.99, null, "https://store.playstation.com/en-us/concept/232654", ["psplus"]]],
      GB: [["Steam", "", 6.39, 12.79, null, "https://store.steampowered.com/app/367520/"],
           ["Nintendo eShop", "Switch", 5.49, 10.99, "2026-12-31", "https://www.nintendo.com/en-gb/Games/Nintendo-Switch-download-software/Hollow-Knight-1125772.html"],
           ["Xbox", "Voidheart Edition", 5.99, 11.99, "2026-12-28", "https://www.xbox.com/en-GB/games/store/x/9MW9469V91LM", ["gamepass"]],
           ["PlayStation Store", "Voidheart Edition", 11.59, 11.59, null, "https://store.playstation.com/en-gb/concept/232654", ["psplus"]]] },
    fps: [["Steam Deck (LCD)", 58, 433371, [1.01,0.28,0.21,0.06,0.09,0,1.16,0,0,0,0,0,97.18,0,0,0,0,0,0,0,0,0,0,0,0]],
          ["Steam Deck OLED", 87, 576622, [0.2,0.25,0.21,0.03,0.03,0.03,0.46,0,0,4.62,0,0.01,0,0,0,0,0,0.01,94.16,0.01,0,0,0,0,0]]],
    devices: [["Steam Deck", "verified"], ["Steam Frame", "verified"]],
    proton: ["platinum", "388"],
    steamspy: { owners: "20 million to 50 million", avg: 2151, median: 1004, tags: ["Metroidvania", "Platformer", "Souls-like", "Difficult", "Great Soundtrack", "Indie", "2D", "Singleplayer"] } };

  function ttbPanel(t, hltb) {
    if (!t) return "";
    const rows = [["beat", "Time to beat", "the main story"], ["complete", "Time to complete", "main story and extras"],
                  ["master", "Time to master", "everything, 100%"]].filter((r) => t[r[0]]);
    if (!rows.length) return "";
    if (t.unsure) return `<div class="panel ttb"><div class="label" style="margin-bottom:12px">How long to beat</div>
      <p style="margin:0">IGDB players' times for this game vary too much to show a fair average${t.count ? ` (${n(t.count)} ${t.count === 1 ? "time" : "times"} logged)` : ""}, often because online or multiplayer hours get counted as the story.</p>
      ${hltb ? `<p style="margin:10px 0 0"><a href="${esc(hltb)}" target="_blank" rel="noopener noreferrer">See HowLongToBeat</a> for times checked by its community.</p>` : ""}</div>`;
    return `<div class="panel ttb"><div class="label" style="margin-bottom:12px">How long to beat</div>
      ${rows.map(([k, a, b]) => `<div class="ttb-row"><span class="ttb-icon ${k}">${ICON[k]}</span><div><span class="ttb-label">${a}</span>
        <span class="ttb-value">${esc(hours(t[k]))}</span><span class="note">${b}</span></div></div>`).join("")}
      <p class="note" style="margin:6px 0 0">Average of ${t.count ? n(t.count) + " " : ""}IGDB players' own times.${hltb ? ` <a href="${esc(hltb)}" target="_blank" rel="noopener noreferrer">See HowLongToBeat</a>.` : ""}</p></div>`;
  }
  const LAUREL = (y) => `<svg class="laurel" viewBox="0 0 120 64" aria-hidden="true">
    <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
      <path d="M38 58C22 52 12 38 14 18"/><path d="M82 58c16-6 26-20 24-40"/>
      ${[0, 1, 2, 3, 4].map((i) => { const yy = 52 - i * 8, x = 32 - i * 3.2; return `<path d="M${x} ${yy}c-6-1-10-5-11-10 6 1 10 5 11 10z" fill="currentColor" stroke="none"/><path d="M${120 - x} ${yy}c6-1 10-5 11-10-6 1-10 5-11 10z" fill="currentColor" stroke="none"/>`; }).join("")}
    </g>${y ? `<text x="60" y="40" text-anchor="middle" font-size="18" font-weight="700" fill="currentColor">${esc(y)}</text>` : ""}</svg>`;
  function awardsPanel(list) {
    if (!list || !list.length) return "";
    const items = list.slice(0, 12).map(([name, y]) => {
      const m = String(name).split(/\s+[\u2013\u2014\u2212-]\s+|\s+for\s+/i);
      const who = m.length > 1 ? m[0] : "", what = m.length > 1 ? m.slice(1).join(" – ") : name;
      const top = /game of the year|best game\b/i.test(name);
      return `<div class="award${top ? " top" : ""}">${LAUREL(y)}<b>${esc(what)}</b>${who ? `<span class="note">${esc(who)}</span>` : ""}</div>`;
    }).join("");
    return `<section><h2>Awards</h2>${sub(`${list.length} award${list.length === 1 ? "" : "s"} this game won, from Wikidata.${list.length > 12 ? " The first 12 are shown." : ""}`)}<div class="awards">${items}</div></section>`;
  }
  // A short plain-English line under a heading, so anyone can tell what a section shows and how it's counted.
  const sub = (text) => `<p class="sub">${esc(text)}</p>`;
  const stat = (a, b, c) => `<div class="stat"><span class="label">${esc(a)}</span><b>${esc(b)}</b><span>${esc(c)}</span></div>`;
  function builtDate(s) {
    if (!s) return "recently";
    const d = new Date(s.length === 17 ? s.slice(0, 16) + "Z" : s);
    return isNaN(d) ? s : d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  }
  function when(iso) {
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  async function loadGame(q) {
    const shard = await getJSON("data/games/" + shardOf(q) + ".json");
    return shard[q];
  }

  // ---- Play it on Antstream Arcade: games in the list Antstream publishes, on the platform you came from first
  function antstreamStrip(list, onPlat) {
    if (!list || !list.length) return "";
    const xs = list.slice().sort((a, b) => (b[0] === onPlat) - (a[0] === onPlat));
    return `<section class="play-on sub-antstream"><div><b>Play it on Antstream Arcade</b>
      <span>Stream the ${esc(xs[0][0])} version${xs.length > 1 ? ` (also ${xs.slice(1).map((x) => esc(x[0])).join(", ")})` : ""} with an Antstream subscription.</span></div>
      <a href="https://www.antstream.com/games/${esc(xs[0][1])}" target="_blank" rel="noopener noreferrer">Open on Antstream ↗</a></section>`;
  }

  // ---- Recompilation banner: the LOLAS Recomp plugin's banner, as the LaunchBox theme shows it on game details.
  // Same rules: a project with a published release = "RECOMPILATION AVAILABLE" (blue); one still in development =
  // "RECOMPILATION IN DEVELOPMENT" (quiet slate, dimmed art). The whole strip opens the project's own page (its
  // release page when there is one). The site only links: it never downloads, installs or vouches for anything.
  const RECOMP_FEED = "https://github.com/SubmitGame/awesome-decomp-games";
  // The row of trailers and pictures under the main one: one row; arrows (and swipe or trackpad) move along it
  function thumbStrip(wrap) {
    if (!wrap) return;
    const row = wrap.querySelector(".thumbs"), prev = wrap.querySelector(".prev"), next = wrap.querySelector(".next");
    const update = () => {
      const more = row.scrollWidth > row.clientWidth + 2;
      prev.hidden = next.hidden = !more;
      prev.disabled = row.scrollLeft <= 2;
      next.disabled = row.scrollLeft + row.clientWidth >= row.scrollWidth - 2;
    };
    const step = (dir) => row.scrollBy({ left: dir * row.clientWidth * 0.75, behavior: "smooth" });
    prev.addEventListener("click", () => step(-1));
    next.addEventListener("click", () => step(1));
    row.addEventListener("scroll", update, { passive: true });
    if ("ResizeObserver" in window) new ResizeObserver(update).observe(row);
    row.querySelectorAll("img").forEach((im) => im.addEventListener("load", update, { once: true }));
    update();
  }
  const upcoming = (g) => (g.date && g.date > todayISO()) || (!g.date && g.year && g.year > new Date().getFullYear());

  // Trailers: Steam's own (streamed from Steam, where the browser plays HLS itself), else IGDB's YouTube ones
  const HLS_OK = (() => { try { return !!document.createElement("video").canPlayType("application/vnd.apple.mpegurl"); } catch (e) { return false; } })();
  function trailersOf(g) {
    const m = g.media || {};
    const steam = HLS_OK ? (m.movies || []).map(([id, name, thumb, hls]) => ({ kind: "steam", name, thumb, src: hls })) : [];
    const yt = (m.yt || []).filter(([id]) => /^[\w-]{11}$/.test(id)).map(([id, name]) => ({ kind: "yt", id, name, thumb: `https://i.ytimg.com/vi/${id}/mqdefault.jpg` }));
    return (steam.length ? steam : yt).slice(0, 4);
  }
  // Plays muted by itself (browsers only allow that), unless the visitor saves data or wants less motion; a click plays it
  const QUIET = () => (matchMedia("(prefers-reduced-motion: reduce)").matches || matchMedia("(max-width: 700px)").matches
    || (navigator.connection && (navigator.connection.saveData || /(^|-)2g$/.test(navigator.connection.effectiveType || ""))));
  function playTrailer(main, t, clicked) {
    if (!main || !t) return;
    if (main._io) { main._io.disconnect(); main._io = null; }
    const auto = clicked || !QUIET();
    if (!auto) {
      main.innerHTML = `<button type="button" class="tr-poster" aria-label="Play the trailer"><img src="${esc(t.thumb)}" alt=""><span class="tr-play big" aria-hidden="true"></span></button>`;
      main.querySelector(".tr-poster").addEventListener("click", () => playTrailer(main, t, true));
      return;
    }
    if (t.kind === "steam") {
      main.innerHTML = `<video class="tr-video" src="${esc(t.src)}" poster="${esc(t.thumb.replace("movie.293x165", "movie.600x337"))}" muted autoplay playsinline controls preload="metadata"></video><span class="tr-label">${esc(t.name || "Trailer")} · from Steam</span>`;
      const v = main.querySelector("video");
      v.play().catch(() => {});
      if ("IntersectionObserver" in window) { main._io = new IntersectionObserver((es) => es.forEach((e) => { if (!e.isIntersecting && !v.paused) v.pause(); }), { threshold: 0.25 }); main._io.observe(v); }
    } else {
      main.innerHTML = `<iframe class="tr-yt" src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(t.id)}?autoplay=1&mute=1&playsinline=1&rel=0&modestbranding=1" title="${esc(t.name || "Trailer")}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>`;
    }
  }

  // Steam's news for the game: the developers' own posts and the press Steam picks up. Headlines and links only.
  // ---- RetroAchievements: the game's achievement set, for emulators with RetroAchievements built in ----
  function raPanel(...a) { return guard("raPanel", _raPanel, a); }
  function _raPanel(g) {
    const r = g.ra;
    if (!r || !r.id || !r.ach) return "";
    const url = `https://retroachievements.org/game/${encodeURIComponent(r.id)}`;
    const avg = r.pts && r.ach ? Math.round(r.pts / r.ach) : 0;
    const feel = avg >= 15 ? "a tough set" : avg >= 8 ? "a mix of easy and hard" : avg ? "mostly easier ones" : "";
    const upd = r.upd ? new Date(r.upd + "T12:00:00Z").toLocaleDateString("en-GB", { month: "long", year: "numeric" }) : "";
    const icon = r.icon && /^\/Images\/[\w.-]+$/.test(r.icon) ? `<img src="https://media.retroachievements.org${esc(r.icon)}" alt="" width="64" height="64" loading="lazy">` : "";
    return `<div class="panel ra-panel"><div class="graph-head" style="margin-bottom:12px"><div class="label">Achievements · RetroAchievements</div>
        <a class="panel-link" href="${url}" target="_blank" rel="noopener noreferrer">See every achievement ↗</a></div>
      <div class="ra-top">${icon}<div class="ra-stats">
        <div><b>${n(r.ach)}</b><span>achievements</span></div><div><b>${n(r.pts)}</b><span>points</span></div>${r.lb ? `<div><b>${n(r.lb)}</b><span>leaderboard${r.lb > 1 ? "s" : ""}</span></div>` : ""}</div></div>
      ${avg ? `<p class="ra-line">About <b>${n(avg)} points</b> per achievement: ${feel}. Harder achievements are worth more points.</p>` : ""}
      ${upd ? `<p class="ra-line">Set last updated ${esc(upd)}.</p>` : ""}
      <p class="note" style="margin:8px 0 0">Earn them by playing in an emulator with RetroAchievements built in, such as RetroArch, DuckStation, PCSX2, PPSSPP or Dolphin (marked on the <a href="#/emulators">emulator pages</a>), signed in with a free RetroAchievements account.</p></div>`;
  }
  function newsPanel(...a) { return guard("newsPanel", _newsPanel, a); }
  function _newsPanel(g) {
    const latin = (t) => { const l = t.match(/\p{L}/gu) || []; return l.length && l.filter((c) => c.charCodeAt(0) < 128).length / l.length >= 0.85; };
    const feed = upcoming(g) ? ((g.media || {}).feed || []).map(([src, title, url, ts]) => [title, url, "dev:" + src, ts, 1]) : [];
    const items = ((g.media || {}).news || []).concat(feed).filter((x) => safeUrl(x[1]) && latin(x[0])).sort((a, b) => (b[3] || 0) - (a[3] || 0));
    if (!items.length) return "";
    const dev = (x) => /community announcements|steam_community|^steam$|^dev:/i.test(x[2]);
    const ago = (t) => { const d = Math.round((Date.now() / 1e3 - t) / 86400); return d < 1 ? "today" : d === 1 ? "yesterday" : d < 30 ? d + " days ago" : new Date(t * 1e3).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }); };
    return `<section class="panel news-panel"><div class="graph-head"><h2 class="h3">${upcoming(g) ? "Latest news and updates" : "In the news"}</h2>${g.steam ? `<a class="panel-link" href="https://store.steampowered.com/news/app/${encodeURIComponent(g.steam)}" target="_blank" rel="noopener noreferrer">All news on Steam ↗</a>` : ""}</div>
      <div class="news-list">${items.slice(0, 6).map((x) => `<a class="news-item ${dev(x) ? "dev" : "press"}" href="${esc(x[1])}" target="_blank" rel="noopener noreferrer">
        <span class="news-src">${/^dev:/.test(x[2]) ? "Official " + esc(x[2].slice(4)) : dev(x) ? "From the developers" : esc(x[2])}</span><b>${esc(x[0])}</b><span class="note">${x[3] ? esc(ago(x[3])) : ""}</span></a>`).join("")}</div>
      <p class="note" style="margin:8px 0 0">From Steam's news for this game${feed.length ? " and its own YouTube and Bluesky accounts" : ""}. Headlines link to the full post; LOLAS doesn't copy the articles.</p></section>`;
  }

  // An optional panel that hits a problem with its data hides itself instead of breaking the whole page
  function guard(name, fn, args) {
    try { return fn(...args); } catch (e) { console.warn(`${name} left out:`, e); return ""; }
  }
  // ---- unreleased games: hype meter, Steam before release, timeline, official links ----
  function hypePanel(...a) { return guard("hypePanel", _hypePanel, a); }
  function _hypePanel(g) {
    const h = (g.pre || {}).hype, m = g.media || {};
    if (!h) return "";
    const v = m.views || [];
    const peak = Math.max(1, ...v);
    const TREND = { rising: ["Rising", "up"], cooling: ["Cooling off", "down"] };
    const sig = [h.trend === "rising" ? ["↑", "buzz climbing lately"] : h.trend === "cooling" ? ["↓", "buzz quieter lately"] : null].filter(Boolean);
    return `<div class="panel hype"><div class="graph-head"><div class="label">Hype meter</div>${h.trend ? `<span class="hype-trend ${TREND[h.trend][1]}">${TREND[h.trend][0]}</span>` : ""}</div>
      <div class="hype-top"><div class="hype-dial" style="--p:${h.score}"><b>${h.score}</b><small>/100</small></div>
        <div><div class="hype-tier">${esc(h.tier)}</div><div class="hype-sigs">${sig.map(([a, b]) => `<span><b>${esc(a)}</b> ${esc(b)}</span>`).join("")}</div></div></div>
      ${v.length >= 4 ? `<div class="hype-views" role="img" aria-label="Interest week by week, last ${v.length} weeks">${v.map((x, i) => `<i style="height:${Math.max(3, Math.round(100 * x / peak))}%" title="${v.length - 1 - i ? (v.length - 1 - i) + " weeks ago" : "this week"}"></i>`).join("")}</div>
        <div class="hype-axis"><span>${v.length} weeks ago</span><span>this week</span></div>` : ""}
      <p class="note" style="margin:8px 0 0">Lola's own measure of how much buzz a game has before release, from across the web. It measures excitement, not quality or sales.</p></div>`;
  }
  function steamSoonPanel(...a) { return guard("steamSoonPanel", _steamSoonPanel, a); }
  function _steamSoonPanel(g) {
    if (!g.steam) return "";
    // Steam already showing a price for an unreleased game means pre-purchase is open (Steam's own status may not be read yet)
    const steamPriced = Object.values(((g.market || {}).prices) || {}).some((rows) => rows.some((r) => r[0] === "Steam" && r[2] != null));
    const st = (g.media || {}).st || {}, w = (g.media || {}).wish;
    const app = encodeURIComponent(g.steam);
    return `<div class="panel steam-soon"><div class="label" style="margin-bottom:10px">On Steam</div><dl class="kv" style="grid-template-columns:150px 1fr;font-size:14px">
      <dt>Release</dt><dd>${esc(st.text || (g.date ? new Date(g.date + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : g.year ? String(g.year) : "Coming soon"))}</dd>
      ${st.pre || steamPriced ? `<dt>Pre-purchase</dt><dd>Open now</dd>` : st.soon ? `<dt>Pre-purchase</dt><dd>Not open yet</dd>` : ""}
      ${w ? `<dt>Most wishlisted</dt><dd>#${n(w)} of Steam's unreleased games</dd>` : ""}
      ${st.demo ? `<dt>Demo</dt><dd><a href="https://store.steampowered.com/app/${encodeURIComponent(st.demo)}/" target="_blank" rel="noopener noreferrer">Play the free demo ↗</a></dd>` : ""}</dl>
      <div class="soon-btns"><a class="soon-btn" href="https://store.steampowered.com/app/${app}/" target="_blank" rel="noopener noreferrer">Wishlist on Steam ↗</a>
        <a class="soon-btn ghost" href="https://store.steampowered.com/news/app/${app}" target="_blank" rel="noopener noreferrer">Steam news ↗</a></div>
      <p class="note" style="margin:10px 0 0">Playtime, owners and player counts appear once the game is out.</p></div>`;
  }
  const TL = { beta: ["Test", "🧪"], event: ["Showcase", "📺"], video: ["Video", "▶"], news: ["Update", "📰"], delay: ["Delay", "⏳"], date: ["Date", "📅"], release: ["Release", "🚀"] };
  function timelinePanel(...a) { return guard("timelinePanel", _timelinePanel, a); }
  function _timelinePanel(g) {
    const tl = ((g.pre || {}).timeline || []).slice();
    const end = g.date || (g.year ? String(g.year) : "");
    if (end) tl.push([end, "release", g.date ? "Release day" : `Expected in ${g.year}`, ""]);
    if (tl.length < 2) return "";
    const today = todayISO();
    const day = (d) => d.length === 10 ? new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : d;
    return `<div class="panel timeline"><div class="label" style="margin-bottom:10px">Timeline</div><ol class="tl">${tl.map(([d, k, text, url]) => {
      const t = TL[k] || ["", "•"], future = d > today;
      return `<li class="tl-${esc(k)}${future ? " future" : ""}"><span class="tl-dot" aria-hidden="true">${t[1]}</span><span class="tl-when">${esc(day(d))}${future && k !== "release" ? " · coming" : ""}</span>
        <span class="tl-what">${safeUrl(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text)}</span></li>`; }).join("")}</ol>
      <p class="note" style="margin:8px 0 0">Showcases, tests, videos, news and date changes that Lola has tracked for this game.</p></div>`;
  }
  const HOLDERS = /(^|\.)(xbox|microsoft|playstation|sony|nintendo|steampowered|ea|ubisoft|bethesda|rockstargames|bandainamcoent|capcom|square-enix|segasammy|sega|konami|warnerbros|2k|epicgames|activision|blizzard|battle)\.(com|net|co\.jp|co\.uk|jp)$/i;
  function siteCheck(url, g) {
    let host = "";
    try { host = new URL(url).hostname.replace(/^www\./, ""); } catch (e) { return null; }
    const label = host.split(".").slice(-2)[0].replace(/-/g, "");                 // e.g. "playground-games.com" -> playgroundgames
    const key = (x) => String(x == null ? "" : x).toLowerCase().normalize("NFKD").replace(/[^a-z0-9]/g, "");
    const list = (x) => (Array.isArray(x) ? x : x ? [x] : []);       // series, developers and publishers can be one name or a list
    const names = [g.name, ...list(g.dev), ...list(g.pub), ...list(g.series)].map(key).filter((x) => x.length >= 3);
    // the first real word of the game's name counts too (metrothegame.com for Metro 2039)
    const word = ((g.name || "").toLowerCase().normalize("NFKD").match(/[a-z0-9]{4,}/g) || []).find((w) => !/^(the|game|games|world|edition|official)$/.test(w));
    const ok = HOLDERS.test(host) || (word && label.includes(word))
      || names.some((x) => x.includes(label) || (label.length >= 4 && label.includes(x.slice(0, Math.max(4, Math.min(x.length, 8))))));
    const shady = /free|download|crack|torrent|vbucks|giveaway|keygen|cheat|hack|apk|mod-?menu/i.test(host);
    return { host, ok: ok && !shady };
  }
  function linksPanel(...a) { return guard("linksPanel", _linksPanel, a); }
  function _linksPanel(g) {
    const L = (g.media || {}).links || {};
    const rows = [L.site && ["Official website", L.site], L.x && ["X", "https://x.com/" + encodeURIComponent(L.x)],
      L.bluesky && ["Bluesky", "https://bsky.app/profile/" + encodeURIComponent(L.bluesky)],
      L.youtube && ["YouTube channel", "https://www.youtube.com/channel/" + encodeURIComponent(L.youtube)],
      L.reddit && ["Reddit", "https://www.reddit.com/r/" + encodeURIComponent(L.reddit) + "/"],
      L.discord && ["Discord", "https://discord.gg/" + encodeURIComponent(L.discord)],
      g.steam && ["Steam store page", "https://store.steampowered.com/app/" + encodeURIComponent(g.steam) + "/"]].filter((x) => x && safeUrl(x[1]));
    if (!rows.length) return "";
    // Wikidata can be edited by anyone, so the website shows its own address, and is flagged when that address
    // doesn't belong to the game, its developer or publisher, or a platform holder
    const site = L.site && safeUrl(L.site) ? siteCheck(L.site, g) : null;
    return `<div class="panel official"><div class="label" style="margin-bottom:10px">Official links</div><div class="off-links">${rows.map(([t, u]) =>
      `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)}${t === "Official website" && site ? ` <small>${esc(site.host)}</small>` : ""} ↗</a>`).join("")}</div>
      ${site && !site.ok ? `<p class="note off-warn">The website address (${esc(site.host)}) doesn't match the game, its developer or its publisher. It comes from Wikidata, which anyone can edit, so check it before signing in or buying anything there.</p>` : ""}
      <p class="note" style="margin:8px 0 0">From the game's Wikidata entry and its Steam page.</p></div>`;
  }

  // Reviews before a game is out, or in its first week, are early: say so, and why they can mislead
  function earlyReviews(g) {
    if (!g.date) return !!(g.year && g.year > new Date().getFullYear());
    return Date.parse(g.date + "T00:00:00") > Date.now() - 7 * 864e5;
  }
  const EARLY_NOTE = `<p class="note early-note"><b>Early reviews can be unreliable.</b> Critics often review before release from a preview build that may not be what ships on day one (launch patches change a lot), some early coverage comes from paid or sponsored access, and early-access or launch-week hype can lift scores that settle later. Check again a week or two after release.</p>`;

  // A game not out yet: a live countdown strip in the style of the Recomp banner, art drifting behind it
  function countdownStrip(...a) { return guard("countdownStrip", _countdownStrip, a); }
  function _countdownStrip(g, artUrl) {
    const dated = g.date && g.date > todayISO();
    const yearOnly = !g.date && g.year && g.year > new Date().getFullYear();
    if (!dated && !yearOnly) return "";
    const when = dated ? new Date(g.date + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" }) : String(g.year);
    const unit = (k, label) => `<span class="cd-u"><b data-k="${k}">--</b><i>${label}</i></span>`;
    return `<section class="cd-wrap"><div class="cd ${dated ? "dated" : "tba"}"${dated ? ` data-at="${esc(g.date)}"` : ""}>
        <span class="rc-tex" aria-hidden="true"></span>
        ${artUrl ? `<span class="rc-art cd-art" aria-hidden="true"><img src="${esc(artUrl)}" alt="" loading="lazy"></span>` : ""}
        <span class="rc-fade cd-fade" aria-hidden="true"></span>
        <span class="cd-text"><span class="cd-title">${dated ? "Releasing in" : "Expected"}</span>
          ${dated ? `<span class="cd-timer" role="timer" aria-live="off">${unit("d", "days")}${unit("h", "hours")}${unit("m", "mins")}${unit("s", "secs")}</span>`
                  : `<span class="cd-big">${esc(g.year)}</span>`}
          <span class="cd-sub">${dated ? esc(when) : "No set release date yet · dates often move"}${g.media && g.media.hype ? ` · <b>${n(g.media.hype)}</b> following it on IGDB` : ""}</span></span>
        <span class="cd-acts"><button type="button" class="cd-act" data-act="watch" aria-pressed="false">☆ Watch</button></span>
        ${g.steam ? `<a class="rc-tag cd-tag" href="https://store.steampowered.com/app/${encodeURIComponent(g.steam)}/" target="_blank" rel="noopener noreferrer">Wishlist on Steam <svg viewBox="0 0 8 12" width="7" height="10" aria-hidden="true"><path d="M1.5 1l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg></a>` : ""}
        <span class="rc-glow cd-glow" aria-hidden="true"></span>
      </div>${dated ? `<p class="note recomp-note">Counts down to midnight on release day, your time. Stores often unlock at a set hour instead, and dates can still slip.</p>` : ""}</section>`;
  }
  // A watchlist kept only in this browser (nothing is sent anywhere): {game id: [name, date or year]}
  const WATCH_KEY = "lolas-watch";
  function watchList() { try { const w = JSON.parse(localStorage.getItem(WATCH_KEY) || "{}"); return w && typeof w === "object" ? w : {}; } catch (e) { return {}; } }
  function setWatch(id, entry) {
    const w = watchList();
    if (entry) w[id] = entry; else delete w[id];
    try { localStorage.setItem(WATCH_KEY, JSON.stringify(w)); return true; } catch (e) { return false; }
  }
  function wireCountdown(g) {
    const box = document.querySelector(".cd");
    if (!box) return;
    const watch = box.querySelector('[data-act="watch"]');
    const show = () => { const on = !!watchList()[g.id]; watch.textContent = on ? "★ Watching" : "☆ Watch"; watch.setAttribute("aria-pressed", String(on)); };
    if (watch) { show(); watch.addEventListener("click", () => { const on = !!watchList()[g.id]; if (!setWatch(g.id, on ? null : [g.name, g.date || String(g.year || "")])) watch.textContent = "Can't save in this browser"; else show(); }); }
  }
  function startCountdowns() {
    const els = [...document.querySelectorAll(".cd.dated")];
    if (!els.length) return;
    const tick = () => {
      if (!els.some((el) => el.isConnected)) { clearInterval(timer); return; }
      for (const el of els) {
        const left = Date.parse(el.dataset.at + "T00:00:00") - Date.now();
        if (left <= 0) { el.classList.add("out"); el.querySelector(".cd-title").textContent = "Out now"; el.querySelector(".cd-timer").hidden = true; continue; }
        const parts = { d: Math.floor(left / 864e5), h: Math.floor(left / 36e5) % 24, m: Math.floor(left / 6e4) % 60, s: Math.floor(left / 1e3) % 60 };
        for (const [k, v] of Object.entries(parts)) {
          const b = el.querySelector(`[data-k="${k}"]`), t = k === "d" ? String(v) : String(v).padStart(2, "0");
          if (b && b.textContent !== t) { b.textContent = t; b.classList.remove("flip"); void b.offsetWidth; b.classList.add("flip"); }
        }
      }
    };
    const timer = setInterval(tick, 1000); tick();
  }

  function recompBanner(list, artUrl) {
    const items = (list || []).filter((e) => safeUrl(e.release_url || e.url));
    if (!items.length) return "";
    const up = items.filter((e) => !e.taken_down), down = items.filter((e) => e.taken_down);
    const live = up.filter((e) => e.release), gone = !up.length;
    const top = live[0] || up[0] || down[0], indev = !gone && !live.length;
    const count = gone ? down.length : indev ? up.length : live.length;
    const td = top.taken_down || {};
    const title = gone ? (count > 1 ? `${count} RECOMPILATIONS TAKEN DOWN` : "RECOMPILATION TAKEN DOWN")
                : indev ? (count > 1 ? `${count} RECOMPILATIONS IN DEVELOPMENT` : "RECOMPILATION IN DEVELOPMENT")
                        : (count > 1 ? `${count} RECOMPILATIONS AVAILABLE` : "RECOMPILATION AVAILABLE");
    const main = gone ? `${top.name}  ·  removed${td.by ? ` after a notice from ${td.by}` : " after a legal notice"}`
               : indev ? `${top.name}  ·  no Windows release yet` : `Play ${top.name} natively on PC`;
    const tag = gone ? "VIEW DETAILS" : indev ? "VIEW PROJECT" : "VIEW RELEASE";
    const href = top.release_url || top.url;
    const dbLink = (e) => e.db && /^[a-z0-9-]{1,200}$/.test(e.db)
      ? ` · <a href="https://decompbuddy.com/games/${esc(e.db)}" target="_blank" rel="noopener noreferrer">Decomp Buddy</a>` : "";
    const line = (e) => e.taken_down
      ? `taken down${e.taken_down.date ? ` ${esc(e.taken_down.date)}` : ""}${e.taken_down.by ? ` after a notice from ${esc(e.taken_down.by)}` : ""}${safeUrl(e.taken_down.notice) ? ` · <a href="${esc(e.taken_down.notice)}" target="_blank" rel="noopener noreferrer">the notice</a>` : ""}`
      : `${e.release ? `release ${esc(e.release)}${e.release_date ? ` · ${esc(e.release_date)}` : ""}` : "in development, no release yet"}${e.repo ? ` · ${esc(e.repo)}` : ""}${dbLink(e)}`;
    const shown = [...up, ...down];
    const more = shown.length > 1 ? `<details class="recomp-more"><summary>All ${shown.length} projects</summary><ul>${shown.map((e) =>
      `<li><a href="${esc(e.release_url || e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.name)}</a>
       <span class="note">${line(e)}</span></li>`).join("")}</ul></details>` : "";
    const via = items.some((e) => e.db)
      ? `<a href="${RECOMP_FEED}" target="_blank" rel="noopener noreferrer">awesome-decomp-games</a> and <a href="https://decompbuddy.com" target="_blank" rel="noopener noreferrer">Decomp Buddy</a>`
      : `<a href="${RECOMP_FEED}" target="_blank" rel="noopener noreferrer">awesome-decomp-games</a>`;
    const downNote = gone ? ` This project was taken down by a legal notice${safeUrl(td.notice) ? ` (<a href="${esc(td.notice)}" target="_blank" rel="noopener noreferrer">read it</a>)` : ""}; the link opens its page on Decomp Buddy.` : "";
    return `<section class="recomp-wrap" id="recomp">
      <a class="recomp ${gone ? "indev down" : indev ? "indev" : "avail"}" href="${esc(href)}" target="_blank" rel="noopener noreferrer" title="${esc(top.repo || top.name)}${top.release ? " · " + esc(top.release) : ""}">
        <span class="rc-tex" aria-hidden="true"></span>
        ${artUrl ? `<span class="rc-art" aria-hidden="true"><img src="${esc(artUrl)}" alt="" loading="lazy"></span>` : ""}
        <span class="rc-fade" aria-hidden="true"></span>
        <span class="rc-text"><span class="rc-title">${esc(title)}</span><span class="rc-main">${esc(main)}</span></span>
        <span class="rc-tag">${tag}<svg viewBox="0 0 8 12" width="7" height="10" aria-hidden="true"><path d="M1.5 1l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg></span>
        <span class="rc-glow" aria-hidden="true"></span>
      </a>
      <p class="note recomp-note">Found via ${via}. LOLAS only links to these projects: it doesn't host, test or vouch for them, and you need your own copy of the game.${downNote}</p>
      ${more}
    </section>`;
  }
  // Stores that sell each kind of platform, so a game opened from (say) the PS5 list shows PlayStation's price first.
  // Only platforms whose store still sells games and that we read prices from.
  const STORE_FOR = [[/playstation [45]\b/i, "ps"], [/xbox (one|series)/i, "xbox"], [/switch/i, "eshop"], [/^windows$/i, "steam"]];
  const STORE_NAME = { ps: "PlayStation Store", xbox: "Xbox", eshop: "Nintendo eShop", steam: "Steam" };
  // Where to look the game up when we haven't read its price yet.
  const storeSearch = (k, name, region, steam) => ({
    ps: `https://store.playstation.com/${region === "GB" ? "en-gb" : "en-us"}/search/${encodeURIComponent(name)}`,
    xbox: `https://www.xbox.com/${region === "GB" ? "en-GB" : "en-US"}/search/results/games?q=${encodeURIComponent(name)}`,
    eshop: region === "GB" ? `https://www.nintendo.com/en-gb/Search/Search-299117.html?q=${encodeURIComponent(name)}` : `https://www.nintendo.com/us/search/#q=${encodeURIComponent(name)}`,
    steam: steam ? `https://store.steampowered.com/app/${encodeURIComponent(steam)}/` : null })[k];
  async function gamePage(q, market, from) {
    const g = await loadGame(q);
    market = market || g && g.market;
    if (!g) { app.innerHTML = lolaLost("Lola couldn't sniff out that game", "It isn't in the database (any more). Try the search box at the top, or one of these:"); return; }
    document.title = g.name + " · LOLAS Game Sniffer";
    if (g.steam && g.steamHeader) HDR[g.steam] = g.steamHeader;
    const ig = g.igdb || {};
    const shots = [];
    if (ig.screenshot) shots.push([igdbImg(ig.screenshot, "1080p"), igdbImg(ig.screenshot, "screenshot_med")]);
    if (ig.artwork) shots.push([igdbImg(ig.artwork, "1080p"), igdbImg(ig.artwork, "screenshot_med")]);
    if (g.steam) shots.push([steamImg(g.steam, "library_hero.jpg"), steamImg(g.steam, "library_hero.jpg")]);
    if (g.steam) shots.push([steamImg(g.steam, "capsule_616x353.jpg"), steamImg(g.steam, "capsule_616x353.jpg")]);
    const ownBox = from && g.boxBy ? Object.entries(g.boxBy).find(([p]) => slug(p) === from) : null;
    const side = [g.steam && steamImg(g.steam, "header.jpg"), ig.cover && igdbImg(ig.cover, "cover_big"), ownBox && boxImg(ownBox[1]), boxImg(g.box)];
    let plat = g.platforms || [];
    // The platform the visitor came from (#/game/<id>/on/<platform page>) leads the breadcrumb and the chips;
    // otherwise the game's first platform does.
    // Steam charts open games as their Windows version, even when Wikidata forgot to list Windows
    if (from === "windows" && g.steam && !plat.some((p) => slug(p) === "windows")) plat = plat.concat("Windows");
    const here = (from && plat.find((p) => slug(p) === from)) || plat[0];
    if (here) plat = [here].concat(plat.filter((p) => p !== here));
    let store = from && here && (STORE_FOR.find(([re]) => re.test(here)) || [])[1];
    if (store === "steam" && !g.steam) store = null;     // a PC game not on Steam: no Steam row
    if (store) {
      // came from a platform with a store: that store leads; if we haven't read its price yet, say so there
      // rather than leaving another platform's price on top
      const prices = Object.assign({ US: [], GB: [] }, (market && market.prices) || {});
      market = Object.assign({ checked: market && market.checked }, market || {}, { prices: Object.fromEntries(Object.entries(prices).map(([r, rows]) => {
        rows = rows.slice().sort((a, b) => (STORE[b[0]] === store) - (STORE[a[0]] === store));
        if (!rows.some((x) => STORE[x[0]] === store)) {
          const url = storeSearch(store, g.name, r, g.steam);
          if (url) rows.unshift([STORE_NAME[store], "Price not yet confirmed", null, null, "", url, [], "pending"]);
        }
        return [r, rows];
      })) });
    }
    const genre = (g.genres || [])[0];
    const trailers = trailersOf(g);
    const bg = [g.steam && steamImg(g.steam, "library_hero.jpg"), ig.artwork && igdbImg(ig.artwork, "1080p"), ig.screenshot && igdbImg(ig.screenshot, "1080p")].filter(Boolean);
    app.innerHTML = `${bg.length ? `<div class="backdrop" aria-hidden="true"><img src="${esc(bg[0])}" alt="" data-next="${esc(JSON.stringify(bg.slice(1)))}" class="bd"></div>` : ""}<div class="stack game" data-name="${esc(g.name)}">
      <div style="display:flex;flex-direction:column;gap:6px">
        <div class="crumbs"><a href="#/platforms">All Games</a>${here ? ` › <a href="#/platform/${esc(slug(here))}">${esc(here)}</a>` : ""}${genre ? ` › ${esc(genre)}` : ""} › ${esc(g.name)}</div>
        <h1>${esc(g.name)}</h1>
      </div>
      <section class="hero">
        <div class="media">
          ${art(shots.length ? [shots[0][0]].concat(shots.slice(1).map((s) => s[0])) : [], g.name, "main")}
          ${shots.length + trailers.length > 1 ? `<div class="thumbs-wrap"><button type="button" class="th-nav prev" aria-label="Earlier pictures" hidden>‹</button><div class="thumbs" role="group" aria-label="Trailers and pictures">${trailers.map((t, i) => `<button type="button" class="tr${i ? "" : " on"}" data-tr="${i}" aria-label="Trailer: ${esc(t.name || "trailer " + (i + 1))}"><div class="art small"><img src="${esc(t.thumb)}" alt="" loading="lazy"></div><span class="tr-play" aria-hidden="true"></span></button>`).join("")}${shots.map((s, i) => `<button type="button" class="${i || trailers.length ? "" : "on"}" data-big="${esc(s[0])}" aria-label="Picture ${i + 1}">${art([s[1]], g.name, "small")}</button>`).join("")}</div><button type="button" class="th-nav next" aria-label="More pictures" hidden>›</button></div>` : ""}
        </div>
        <div class="facts">
          ${art(side, g.name, ig.cover && !g.steam ? "contain" : "")}
          ${g.aka && g.aka.length ? `<p class="note" style="margin:0">Also known as ${esc(g.aka.slice(0, 4).join(", "))}</p>` : ""}
          ${g.cabinet ? `<p class="note" style="margin:0">Also ran in arcades in ${esc(g.cabinet.join(" and "))} cabinets, which played the console cartridge for time, so it isn't listed as an arcade game.</p>` : ""}
          <dl class="kv">
            ${g.reviews ? `<dt>All reviews</dt><dd><span class="${revClass(g.reviews.percent)}" style="font-weight:700">${esc(g.reviews.desc)}</span> <span class="note">(${n(g.reviews.total)})</span></dd>` : ""}
            ${g.year ? `<dt>${releaseLabel(g)}</dt><dd>${esc(g.date ? new Date(g.date + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) : g.year)}${releaseSoon(g)}${g.releases && g.releases.length > 1 ? ` <button type="button" class="more-rel" aria-expanded="false">all dates</button><span class="rel-list" hidden>${g.releases.map((r) => `<br>${esc(r[1])}${r[0] ? " · " + esc(r[0]) : ""}`).join("")}</span>` : ""}</dd>` : ""}
            ${g.dev && g.dev.length ? `<dt>Developer</dt><dd>${esc([...new Set(g.dev)].slice(0, 3).join(", "))}${filledFrom(g, "dev")}</dd>` : ""}
            ${g.pub && g.pub.length ? `<dt>Publisher</dt><dd>${esc([...new Set(g.pub)].slice(0, 3).join(", "))}${filledFrom(g, "pub")}</dd>` : ""}
            ${g.series && g.series.length ? `<dt>Series</dt><dd>${esc([...new Set(g.series)].join(", "))}</dd>` : ""}
            ${g.maxPlayers ? `<dt>Players</dt><dd>${g.maxPlayers === 1 ? "1" : "up to " + esc(g.maxPlayers)}</dd>` : ""}
            ${g.ratings ? `<dt>Age ratings</dt><dd>${g.ratings.map((r) => `${esc(r[0])} ${esc(r[1].replace(new RegExp("^" + r[0] + "\\s*", "i"), ""))}`).join(" · ")}</dd>` : g.esrb ? `<dt>ESRB</dt><dd>${esc(g.esrb)}</dd>` : ""}
            ${g.input && g.input.length ? `<dt>Controls</dt><dd>${esc(controlNames(g.input))}</dd>` : ""}
          </dl>
        </div>
        ${g.genres && g.genres.length || plat.length ? `<div class="game-tags">
          ${g.genres && g.genres.length ? `<div class="gt-row"><span class="gt-label">Genres</span><div class="chips">${g.genres.slice(0, 10).map((x) => `<span class="chip">${esc(x)}</span>`).join("")}</div></div>` : ""}
          ${plat.length ? `<div class="gt-row"><span class="gt-label">Platforms</span>${platGroups(plat, here && from ? here : "", g.later || [])}</div>` : ""}
          ${(g.also_on || []).length ? `<div class="gt-row"><span class="gt-label">Also plays on</span><div class="pchips">${g.also_on.map(([m, src, note]) => platChip(m, `the ${SHORT.reduce((x, [re, r]) => x.replace(re, r), src) || src} version${note ? ", " + note : ""}`)).join("")}</div></div>` : ""}
        </div>` : ""}
      </section>
      ${countdownStrip(g, bg[0] || (shots[0] || [])[0] || side.filter(Boolean)[0])}
      ${upcoming(g) ? `<section class="grid2 scores-row">${hypePanel(g)}${steamSoonPanel(g)}</section>${newsPanel(g)}<section class="grid2 scores-row">${timelinePanel(g)}${linksPanel(g)}</section>` : ""}
      ${recompBanner(g.recomp, (shots[0] || [])[1] || side.filter(Boolean)[0])}
      ${antstreamStrip(g.antstream, here)}
      <section class="panel about-game" id="about-game" hidden></section>
      ${g.players && typeof g.players === "object" ? `${g.chartKind ? `<p class="panel idle-note">${g.chartKind === "idle"
          ? "<b>An idle game.</b> It plays itself, so everyone who leaves it open counts as playing, and idle games are often farmed by bots for items to sell. Its count is kept out of the site's Steam rankings and shown under Idle games instead."
          : "<b>Not a game.</b> Steam counts people using this app like players, so it's kept out of the site's game rankings."}</p>` : ""}<section class="panel" id="players"></section>` : ""}
      ${upcoming(g) ? "" : newsPanel(g)}
      <section class="grid2 scores-row">
        ${g.card ? `<div class="panel"><div class="label" style="margin-bottom:12px">${earlyReviews(g) ? `Early reviews · not final` : "Critic score · as the LOLAS theme shows it"}</div>${card(g.card)}${earlyReviews(g) ? EARLY_NOTE : ""}</div>` : ""}
        ${raPanel(g)}
        ${g.reviews ? `<div class="panel"><div class="graph-head" style="margin-bottom:10px"><div class="label">Steam user reviews</div>${g.steam ? `<a class="panel-link" href="https://store.steampowered.com/app/${encodeURIComponent(g.steam)}/#app_reviews_hash" target="_blank" rel="noopener noreferrer">Read the reviews on Steam ↗</a>` : ""}</div>
          <div class="reviews-desc ${revClass(g.reviews.percent)}">${esc(g.reviews.desc)}</div>
          <div style="margin:4px 0 10px">${g.reviews.percent}% of ${n(g.reviews.total)} reviews are positive</div>
          <div class="bar" style="background:#A34C25;height:8px"><i style="width:${g.reviews.percent}%;background:#66C0F4"></i></div></div>`
          : ""}
      </section>
      ${(g.scores && g.scores.length) || g.ttb ? `<section class="grid2 scores-row">
        ${g.scores && g.scores.length ? `<div class="panel"><div class="label" style="margin-bottom:8px">${earlyReviews(g) ? "Early reviews so far" : "All critic scores"}</div><table class="list other-scores"><tbody>
          ${g.scores.filter((s, i, all) => s[2] || !all.some((o, j) => j !== i && o[0] === s[0] && o[1] === s[1] && o[2])).filter((s, i, all) => all.findIndex((o) => o[0] === s[0] && o[1] === s[1] && (o[2] || "") === (s[2] || "")) === i).slice(0, 10).map((s) => `<tr><td>${esc(s[0])}${s[2] ? ` <span class="note">(${esc(s[2])})</span>` : ""}</td><td>${esc(s[1])}</td></tr>`).join("")}</tbody></table></div>` : ""}
        ${g.ttb ? ttbPanel(g.ttb, ((g.links || []).find((l) => /howlongtobeat/i.test(l[1])) || [])[1]) : ""}
      </section>` : ""}
      ${market ? `${market.game === PREVIEW.game && market.variant ? `<p class="panel preview-note">Test page: real prices, sale dates, Game Pass and PS Plus, read from the stores on ${esc(PREVIEW.checked)}.</p>` : ""}
        <section class="grid2 scores-row">${pricePanel(market, g)}${upcoming(g) ? "" : perfPanel(market)}</section>${upcoming(g) ? "" : steamStatsPanel(market)}` : ""}
      ${awardsPanel(g.awards)}
      ${relatedRows(g.related, from && here && slug(here) === from ? from : "")}
      <section class="grid2">
        <div class="panel"><div class="label" style="margin-bottom:12px">Details</div><dl class="kv" style="grid-template-columns:130px 1fr;font-size:14px">
          ${g.modes && g.modes.length ? `<dt>Modes</dt><dd>${esc(g.modes.join(", "))}</dd>` : ""}
          ${g.engine && g.engine.length ? `<dt>Engine</dt><dd>${esc(g.engine.join(", "))}</dd>` : ""}
          ${g.follows && g.follows.length ? `<dt>Comes after</dt><dd>${g.follows.map((x) => `<a href="#/game/${esc(x[0])}${from && here && slug(here) === from ? "/on/" + esc(from) : ""}">${esc(x[1])}</a>`).join(", ")}</dd>` : ""}
          ${g.followedBy && g.followedBy.length ? `<dt>Followed by</dt><dd>${g.followedBy.map((x) => `<a href="#/game/${esc(x[0])}${from && here && slug(here) === from ? "/on/" + esc(from) : ""}">${esc(x[1])}</a>`).join(", ")}</dd>` : ""}
          ${g.compat && g.compat.length ? `<dt>Emulators</dt><dd class="compat">${g.compat.map((c) => `${esc(c[0])}: <b>${esc(c[1])}</b>`).join("<br>")}</dd>` : ""}
          ${g.steam ? `<dt>Steam app</dt><dd>${esc(g.steam)}</dd>` : ""}
          <dt>LOLAS ID</dt><dd>${esc(g.id)}</dd>
        </dl></div>
        <div class="panel" style="display:flex;flex-direction:column;gap:12px"><div class="label">Find it elsewhere</div>
          <div class="chips" style="gap:6px">${(g.links || []).filter((l) => safeUrl(l[1])).map((l) => `<a class="linkbtn" href="${esc(l[1])}" target="_blank" rel="noopener noreferrer">${esc(l[0])}</a>`).join("")}</div>
          <p class="note" style="margin:auto 0 0">Pictures load straight from Steam and IGDB and are never copied; they belong to their publishers.</p></div>
      </section>
    </div>`;
    app.querySelectorAll(".thumbs button").forEach((b) => b.addEventListener("click", () => {
      app.querySelectorAll(".thumbs button").forEach((x) => x.classList.toggle("on", x === b));
      const main = app.querySelector(".media .main");
      b.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
      if (b.dataset.tr) { playTrailer(main, trailers[+b.dataset.tr], true); return; }
      if (main._io) { main._io.disconnect(); main._io = null; }
      main.innerHTML = `<img src="${esc(b.dataset.big)}" alt="" decoding="async" data-next="[]">`;
    }));
    if (trailers.length) playTrailer(app.querySelector(".media .main"), trailers[0], false);
    thumbStrip(app.querySelector(".thumbs-wrap"));
    if (market) marketWire(app);
    if (g.players && typeof g.players === "object") players(app.querySelector("#players"), g.players, g.steam);
    aboutFromWikipedia(g);
    startCountdowns();
    wireCountdown(g);
    const mr = app.querySelector(".more-rel");
    if (mr) mr.addEventListener("click", () => { const l = app.querySelector(".rel-list"); l.hidden = !l.hidden; mr.setAttribute("aria-expanded", l.hidden ? "false" : "true"); mr.textContent = l.hidden ? "all dates" : "hide"; });
  }
  // "More in the series", "More from <developer>", "Similar games": capsules with art, like Steam's "more like this".
  function relatedRows(r, from) {
    if (!r) return "";
    const onPart = from ? "/on/" + esc(from) : "";
    const rowOf = (title, items, why) => `<section><h2>${esc(title)}</h2>${why ? sub(why) : ""}<div class="capsules small-caps">${items.map((x) => `
      <a class="capsule" href="#/game/${esc(x[0])}${onPart}" data-name="${esc(x[1])}">${capsuleArt(x[3], pic(x[4]), x[1])}
      <div class="capsule-info"><b>${esc(x[1])}</b><span class="note">${esc(x[2] || "")}</span></div></a>`).join("")}</div></section>`;
    const ser = r.series && (/^the /i.test(r.series[0]) ? r.series[0] : "the " + r.series[0]);
    return [r.series && rowOf("More in " + ser + " series", r.series[1], "Other games in the same series, in release order around this one."),
            r.dev && rowOf("More from " + r.dev[0], r.dev[1], "The best-known other games by the same developer."),
            r.similar && rowOf("Similar games", r.similar[0], "Well-known games that share the most genres with this one, preferring ones on the same platforms.")].filter(Boolean).join("");
  }
  // game page platforms, grouped by the company behind them, each group in that company's colour
  const PLAT_FAMILY = [
    [/^Nintendo|^Game Boy|^Famicom|^Virtual Boy|^Super Nintendo/, "Nintendo", "#d0000f"],
    [/PlayStation|^Sony/, "PlayStation", "#0067c4"],
    [/^Microsoft Xbox|^Xbox/, "Xbox", "#107c10"],
    [/MSX/, "MSX", "#4a5a6a"],   // LaunchBox's "Microsoft MSX": a computer standard many companies built, not an Xbox
    [/^(Windows|Apple Mac OS|Linux|MS-DOS|DOS|SteamOS)$|^PC\b/, "PC", "#2a5d84"],
    [/^(iOS|Android|Windows Phone|Windows Mobile|Fire OS)$/, "Mobile", "#6b4fbb"],
    [/^Sega/, "Sega", "#1747a6"], [/^Atari/, "Atari", "#b3261e"], [/^SNK|^Neo Geo/, "SNK", "#8a6d00"],
    [/^NEC|^PC Engine|^TurboGrafx/, "NEC", "#a33d00"], [/^Arcade/, "Arcade", "#7a3f99"],
  ];
  const SHORT = [[/^Sony /, ""], [/^Microsoft (?=Xbox)/, ""], [/^Nintendo (?=Switch|Wii|GameCube)/, ""]];
  // a machine as a small chip in its own colour, linking to its page, with what works on it underneath
  // A game not out yet: "Releasing" with a set day, "Expected" with only a year (dates often slip), "Released" once out
  // the visitor's own date (not UTC), so "Releasing" turns into "Released" at the same midnight the countdown reaches
  const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  // a fact Wikidata didn't have, filled from the Steam store, IGDB or libretro's lists: say where it came from
  const FILLED_FROM = { steam: "the Steam store", igdb: "IGDB", libretro: "libretro's game lists" };
  function filledFrom(g, key) {
    const src = g.filled && FILLED_FROM[g.filled[key]];
    return src ? ` <span class="note src-note">from ${esc(src)}</span>` : "";
  }
  function releaseLabel(g) {
    if (g.date && g.date > todayISO()) return "Releasing";
    if (!g.date && g.year && g.year > new Date().getFullYear()) return "Expected";
    return "Released";
  }
  function releaseSoon(g) {
    if (!(g.date && g.date > todayISO())) return !g.date && releaseLabel(g) === "Expected" ? ' <span class="soon">not out yet</span>' : "";
    const days = Math.ceil((Date.parse(g.date + "T00:00:00") - Date.now()) / 864e5);   // to local midnight, as the countdown
    return ` <span class="soon">${days <= 1 ? "tomorrow" : days < 60 ? "in " + days + " days" : "not out yet"}</span>`;
  }
  function platChip(name, note, suffix = "") {
    return `<a class="pchip" style="--c:${PLATFORM_COLOUR[name] || "#3b4b5c"}" href="#/platform/${esc(slug(name))}"><b>${esc(SHORT.reduce((x, [re, r]) => x.replace(re, r), name) || name)}${esc(suffix)}</b>${note ? `<small>${esc(note)}</small>` : ""}</a>`;
  }
  function platGroups(plat, here, later) {
    const groups = new Map();
    for (const p of plat) {
      const fam = PLAT_FAMILY.find(([re]) => re.test(p));
      const key = fam ? fam[1] : (p.split(" ")[0] || "Other");
      if (!groups.has(key)) groups.set(key, { colour: fam ? fam[2] : "#3b4b5c", list: [] });
      groups.get(key).list.push(p);
    }
    const short = (p) => SHORT.reduce((x, [re, r]) => x.replace(re, r), p) || p;
    return `<div class="plat-groups">${[...groups].map(([fam, gr]) => `<div class="pg" style="--c:${gr.colour}"><span class="pg-h">${esc(fam)}</span><div class="pg-b">${gr.list.map((p) =>
      `<a class="${p === here ? "here" : ""}"${PLATFORM_COLOUR[p] ? ` style="--c:${PLATFORM_COLOUR[p]}"` : ""} href="#/platform/${esc(slug(p))}" title="${esc(p)}${later.includes(p) ? " · a later release here (a re-release, collection or older game)" : ""}">${esc(short(p))}${later.includes(p) ? ' <span class="later">later</span>' : ""}</a>`).join("")}</div></div>`).join("")}</div>`;
  }
  const chipBlock = (title, list) => list && list.length ? `<div style="display:flex;flex-direction:column;gap:6px"><span class="note">${esc(title)}:</span><div class="chips">${list.slice(0, 8).map((x) => `<span class="chip">${esc(x)}</span>`).join("")}</div></div>` : "";
  const revClass = (p) => (p >= 70 ? "rev-pos" : p >= 40 ? "rev-mixed" : "rev-neg");
  function slug(s) { return fold(s).replace(/ +/g, "-") || "x"; }

  // The score card, in each source's own style (same rules as the LOLAS theme).
  function card(c) {
    if (!c) return `<p class="note" style="margin:0">No critic score yet for this game.</p>`;
    const link = (t) => (safeUrl(c.url) ? `<a class="card-link" href="${esc(c.url)}" target="_blank" rel="noopener noreferrer">${esc(t)} <span style="color:#66C0F4">↗</span></a>` : "");
    if (c.source === "opencritic") {
      const ring = (pct, col, txt) => `<div class="oc-ring"><svg viewBox="0 0 64 64" width="64" height="64" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="none" stroke="#2A2F3A" stroke-width="7"></circle>
        <circle cx="32" cy="32" r="28" fill="none" stroke="${esc(col)}" stroke-width="7" stroke-dasharray="${(1.7593 * pct).toFixed(1)} 176" transform="rotate(-90 32 32)" stroke-linecap="round"></circle></svg><b>${esc(txt)}</b></div>`;
      return `<div class="oc">${ring(c.score, c.colour, c.text)}${c.recommend != null ? ring(c.recommend, c.recommendColour, c.recommend + "%") : ""}
        <div style="display:flex;flex-direction:column;gap:3px"><span class="card-name">OpenCritic</span><span style="color:${esc(c.colour)};font-weight:700">${esc(c.tier)}</span>
        ${c.recommend != null ? `<span class="note">${c.recommend}% of critics recommend</span>` : ""}${link(c.link)}</div></div>`;
    }
    if (c.source === "igdb") {
      return `<div class="igdb"><span class="igdb-score" style="color:${esc(c.colour)}">★ ${esc(c.text)}</span><div style="display:flex;flex-direction:column;gap:3px">
        <span class="card-name">IGDB critics</span>${c.detail ? `<span class="note">${esc(c.detail)}</span>` : ""}${link(c.link)}</div></div>`;
    }
    const amber = c.colour === "#FFCC33" ? " amber" : "";   // Metacritic itself puts white on green and dark on amber
    return `<div class="card-mc"><div class="mc-box${amber}" style="background:${esc(c.colour)}">${esc(c.text)}</div>
      <div style="display:flex;flex-direction:column;gap:4px"><span class="card-name">${c.source === "gamerankings" ? "GameRankings" : "metacritic"}</span>${link(c.link)}</div></div>`;
  }

  // The gatekeeper's own answer: OK, or its JSON "no history for this game". Anything else (an old copy of the
  // site asking an address that has moved, a network page) is a failure the visitor should hear about.
  const HISTORY_FAIL = `<p class="note">The player history couldn't be loaded right now. Try refreshing the page.</p>`;
  const historyAnswer = (r) => r.ok || (r.status === 404 && /json/.test(r.headers.get("content-type") || ""));
  // Player graph: last 48 hourly samples, 30 days and all time (daily average and peak).
  async function players(el, p, steamId) {
    const api = homeData && homeData.historyApi;
    if (p.gated && api && steamId && !p._loaded) {   // history is served one game at a time by the gatekeeper
      el.innerHTML = `<p class="note">Sniffing out the player history…</p>`;
      try {
        const r = await fetch(api + "/history/" + enc(steamId));
        if (r.status === 429) { el.innerHTML = `<p class="note">Too many games looked up in a minute. Try again shortly.</p>`; return; }
        if (!historyAnswer(r)) { el.innerHTML = HISTORY_FAIL; return; }
        const d = r.ok ? await r.json() : {};
        p = { hourly: d.hourly || [], daily: (d.daily || []).slice(-30), all: d.daily || [], _loaded: 1 };
      } catch (e) { el.innerHTML = HISTORY_FAIL; return; }
    }
    const hourly = (p.hourly || []).map((x) => [new Date(x[0]), x[1]]);
    const daily = (p.daily || []).map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]]);
    const now = hourly.length ? hourly[hourly.length - 1] : (p.now ? [new Date(p.now[0]), p.now[1]] : null);
    const peak = hourly.length ? Math.max(...hourly.slice(-24).map((x) => x[1])) : (p.peak24 != null ? p.peak24 : null);
    const views = [];
    if (hourly.length >= 2) views.push(["48 hours", hourly.map((x) => [x[0], x[1]])]);
    if (daily.length >= 2) {
      views.push(["30 days", daily.slice(-30).map((x) => [x[0], x[1], x[2]])]);
    }
    if (p.all && p.all.length >= 2) views.push(["All time", p.all.map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]])]);
    else if (api && steamId && !p._loaded) views.push(["All time", null]);   // loaded one game at a time from the gatekeeper
    el.innerHTML = `<div class="graph-head"><div style="display:flex;flex-direction:column;gap:4px"><span class="label">Players in game at the last check (Steam)</span>
      <div style="display:flex;flex-wrap:wrap;align-items:baseline;gap:12px"><span style="font-size:34px;font-weight:900;color:#fff">${now ? n(now[1]) : "–"}</span>
      ${peak != null ? `<span class="note" style="font-size:14px">24-hour peak ${n(peak)}</span>` : ""}</div></div>
      ${views.length > 1 ? `<div class="tabs" role="group" aria-label="Time range">${views.map((v, i) => `<button type="button" data-v="${i}" class="${i ? "" : "on"}" aria-pressed="${i ? "false" : "true"}">${esc(v[0])}</button>`).join("")}</div>` : ""}</div>
      <div class="graph"></div>
      <p class="note" style="margin:10px 0 0">${now ? `Last sample ${esc(when(now[0].toISOString()))}. ` : ""}Lola checks player numbers around the clock. The 30-day view shows each day's average with the peak shaded.</p>`;
    const g = el.querySelector(".graph");
    const draw = async (i) => {
      const v = views[i];
      if (!v) { g.innerHTML = `<p class="note">Not enough samples yet.</p>`; return; }
      if (v[1] === null) {
        g.innerHTML = `<p class="note">Sniffing out the full history…</p>`;
        try {
          const r = await fetch(api + "/history/" + enc(steamId));
          if (r.status === 429) { g.innerHTML = `<p class="note">Too many games looked up in a minute. Try again shortly.</p>`; return; }
          if (!historyAnswer(r)) { g.innerHTML = HISTORY_FAIL; return; }
          const d = r.ok ? await r.json() : { daily: [] };
          v[1] = (d.daily || []).map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]]);
        } catch (e) { g.innerHTML = HISTORY_FAIL; return; }
        if (v[1].length < 2) { g.innerHTML = `<p class="note">No longer history for this game yet.</p>`; v[1] = null; return; }
      }
      chart(g, v[1], i > 0);
    };
    el.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
      el.querySelectorAll(".tabs button").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      draw(+b.dataset.v);
    }));
    draw(0);
  }
  function chart(el, pts, isDaily) {
    const W = 900, H = 220;
    const t0 = pts[0][0].getTime(), t1 = pts[pts.length - 1][0].getTime() || t0 + 1;
    const top = Math.max(1, ...pts.map((x) => x[2] != null ? x[2] : x[1]));
    const nice = niceMax(top);
    const X = (t) => ((t.getTime() - t0) / Math.max(1, t1 - t0)) * W;
    const Y = (v) => H - (v / nice) * H;
    const line = pts.map((x) => `${X(x[0]).toFixed(1)},${Y(x[1]).toFixed(1)}`).join(" ");
    const peakArea = isDaily ? `<polygon points="${pts.map((x) => `${X(x[0]).toFixed(1)},${Y(x[2]).toFixed(1)}`).join(" ")} ${pts.slice().reverse().map((x) => `${X(x[0]).toFixed(1)},${Y(x[1]).toFixed(1)}`).join(" ")}" fill="#66C0F4" fill-opacity="0.18"></polygon>` : "";
    const grid = [0, 0.25, 0.5, 0.75, 1].map((f) => `<line x1="0" x2="${W}" y1="${(H * f).toFixed(1)}" y2="${(H * f).toFixed(1)}" stroke="#1E2A38" vector-effect="non-scaling-stroke"></line>`).join("");
    const lbl = [1, 0.75, 0.5, 0.25, 0].map((f) => `<span>${short(nice * f)}</span>`).join("");
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => {
      const d = new Date(t0 + f * (t1 - t0));
      return `<span>${esc(isDaily ? d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : d.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }))}</span>`;
    }).join("");
    el.innerHTML = `<div style="display:flex;gap:10px"><div style="display:flex;flex-direction:column;justify-content:space-between;font-size:11px;color:#8F98A0;height:220px;text-align:right;width:46px">${lbl}</div>
      <div style="flex:1;min-width:0;position:relative"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Players over time, ${esc(short(Math.min(...pts.map((x) => x[1]))))} to ${esc(short(Math.max(...pts.map((x) => x[1]))))}">
      ${grid}${peakArea}<polygon points="0,${H} ${line} ${W},${H}" fill="#66C0F4" fill-opacity="${isDaily ? 0.08 : 0.12}"></polygon>
      <polyline points="${line}" fill="none" stroke="#66C0F4" stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"></polyline>
      <line class="cursor" x1="0" x2="0" y1="0" y2="${H}" stroke="#C7D5E0" stroke-opacity="0" vector-effect="non-scaling-stroke"></line></svg>
      <div class="tip" hidden></div>
      <div style="display:flex;justify-content:space-between;font-size:11px;color:#8F98A0;margin-top:6px">${ticks}</div></div></div>`;
    const svg = el.querySelector("svg"), tip = el.querySelector(".tip"), cur = el.querySelector(".cursor");
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect(); const fx = (e.clientX - r.left) / r.width;
      const t = t0 + fx * (t1 - t0);
      let best = pts[0];
      for (const x of pts) if (Math.abs(x[0] - t) < Math.abs(best[0] - t)) best = x;
      const px = (X(best[0]) / W) * r.width;
      cur.setAttribute("x1", X(best[0])); cur.setAttribute("x2", X(best[0])); cur.setAttribute("stroke-opacity", "0.5");
      tip.hidden = false; tip.style.left = px + "px";
      tip.textContent = (isDaily ? best[0].toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) + ": avg " + n(best[1]) + ", peak " + n(best[2])
        : best[0].toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) + ": " + n(best[1]));
    });
    svg.addEventListener("pointerleave", () => { tip.hidden = true; cur.setAttribute("stroke-opacity", "0"); });
  }
  function niceMax(v) { const p = Math.pow(10, Math.floor(Math.log10(v))); for (const m of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p; return 10 * p; }
  function short(v) { return v >= 1e6 ? (v / 1e6).toFixed(v >= 1e7 ? 0 : 1).replace(/\.0$/, "") + "M" : v >= 1e3 ? (v / 1e3).toFixed(v >= 1e4 ? 0 : 1).replace(/\.0$/, "") + "K" : String(Math.round(v)); }

  async function searchPage(q) {
    document.title = (q ? q + " · " : "") + "Search · LOLAS Game Sniffer";
    box.value = q;
    if (fold(q).length < 2) { app.innerHTML = `<div class="empty"><h1>Search</h1><p>Type at least two letters in the search box.</p></div>`; return; }
    app.innerHTML = `<p class="loading">Searching…</p>`;
    const res = await find(q, 100);
    app.innerHTML = `<div class="stack"><div><h1>Search</h1><p class="note" style="font-size:14px;margin:6px 0 0">${res.length ? `${res.length === 100 ? "Top 100" : res.length} result${res.length === 1 ? "" : "s"} for “${esc(q)}”, best known first` : `No scent of “${esc(q)}”. Try fewer or shorter words.`}</p></div>
      <div class="rows">${res.map((e) => `<a class="row search-row" href="#/game/${esc(e[0])}" data-name="${esc(e[1])}">${capsuleArt(e[6], pic(e[7]), e[1], "small")}
        <span class="nm">${esc(e[1])}<small>${esc([e[2], e[3]].filter(Boolean).join(" · "))}</small></span><span class="v">${e[5] ? badge(e[5][0], e[5][1]) : ""}</span></a>`).join("")}</div></div>`;
  }

  // A small score badge in the card's colour (dark text on the light colours, white on the rest).
  const badge = (text, colour) => `<span style="display:inline-block;min-width:36px;text-align:center;padding:3px 6px;border-radius:2px;background:${esc(colour)};color:${["#FFCC33", "#FFB84D", "#66CC33", "#23C40E"].includes(colour) ? "#1A1A1A" : "#fff"};font-weight:700">${esc(text)}</span>`;

  // Lola sniffing with a magnifying glass (the file sniffer), and Lola puzzled (pages that aren't there)
  const LOLA_SNIFF = `<span class="lola-art sniffing" aria-hidden="true"><img src="logo.svg" alt="">
    <svg class="lola-glass" viewBox="0 0 60 60"><circle cx="24" cy="24" r="15" fill="rgba(103,193,245,.18)" stroke="#67c1f5" stroke-width="5"/>
      <path d="M35 35 L52 52" stroke="#67c1f5" stroke-width="7" stroke-linecap="round"/><path d="M15 19 A10 10 0 0 1 23 13" stroke="#fff" stroke-width="2.5" fill="none" stroke-linecap="round" opacity=".7"/></svg>
    <span class="lola-sniffs"><i></i><i></i><i></i></span></span>`;
  const LOLA_PUZZLED = `<span class="lola-art puzzled" aria-hidden="true"><img src="logo.svg" alt=""><b class="lola-q">?</b></span>`;
  const lolaLost = (title, text) => `<div class="lola-lost">${LOLA_PUZZLED}<h1>${esc(title)}</h1><p>${text}</p>
    <p class="lola-links"><a class="linkbtn" href="#/">Home</a><a class="linkbtn" href="#/platforms">Platforms</a><a class="linkbtn" href="#/browse">Browse</a><a class="linkbtn" href="#/" data-random>🐾 A random game</a></p></div>`;
  const sold = (u) => !u ? "" : u >= 1e9 ? (u / 1e9).toFixed(1).replace(/\.0$/, "") + " billion" : u >= 1e6 ? (u / 1e6).toFixed(u >= 1e8 ? 0 : 1).replace(/\.0$/, "") + " million" : n(u);
  const PLAT_GROUPS = [["Console", "Consoles"], ["Handheld", "Handhelds"], ["Computer", "Computers"], ["PC / OS", "PC and operating systems"],
    ["Arcade", "Arcade"], ["Pinball", "Pinball"], ["Mobile", "Phones and tablets"], ["", "Other"]];
  // ---------- Platforms: today's machines first, then each console generation, newest first ----------
  // The current generation as people play it now (Switch is still current alongside Switch 2), with PC and its stores.
  const NOW_PLATFORMS = [["Nintendo Switch 2", "ns2"], ["Sony Playstation 5", "ps5"], ["Microsoft Xbox Series X/S", "xbs"], ["Nintendo Switch", "ns"], ["Windows", "pc"]];
  const PC_STORES = [["Steam", "https://store.steampowered.com/", "steam"], ["Epic Games Store", "https://store.epicgames.com/", "epic"],
    ["GOG", "https://www.gog.com/", "gog"], ["Xbox app (PC)", "https://www.xbox.com/apps/xbox-app-for-pc", "xbox"],
    ["EA app", "https://www.ea.com/ea-app", "ea"], ["Ubisoft Connect", "https://www.ubisoft.com/ubisoft-connect", "ubi"],
    ["Battle.net", "https://shop.battle.net/", "bnet"], ["itch.io", "https://itch.io/", "itch"], ["Game Jolt", "https://gamejolt.com/", "gj"], ["Humble Store", "https://www.humblebundle.com/store", "humble"]];
  const GEN_NAMES = { 9: "Ninth generation", 8: "Eighth generation", 7: "Seventh generation", 6: "Sixth generation", 5: "Fifth generation",
    4: "Fourth generation (16-bit)", 3: "Third generation (8-bit)", 2: "Second generation", 1: "First generation" };
  const OTHER_GROUPS = [["Computer", "Home computers"], ["Handheld", "Other handhelds"], ["Arcade", "Arcade"], ["Mobile", "Phones and tablets"],
    ["PC / OS", "Operating systems"], ["", "Everything else"]];
  // The brand a platform is sold under (Wikidata's "manufacturer" is often the factory, like Foxconn)
  const BRANDS = ["Nintendo", "Sony", "Microsoft", "Sega", "Atari", "NEC", "SNK", "Bandai", "Commodore", "Amstrad", "Sinclair", "Apple",
    "Mattel", "Coleco", "Magnavox", "Philips", "Panasonic", "3DO", "Fujitsu", "Sharp", "Acorn", "Tiger", "Valve", "Meta", "Panic", "Ouya", "Nokia"];
  const brandOf = (p) => /MSX/.test(p.name) ? "" : BRANDS.find((b) => p.name.startsWith(b + " ") || p.name === b || (p.maker || "").startsWith(b))
    || (/^PlayStation/.test(p.name) ? "Sony" : /^(Xbox|Windows)/.test(p.name) ? "Microsoft" : /^Game Boy|^Famicom|^Virtual Boy/.test(p.name) ? "Nintendo" : "");
  const BRAND_COLOUR = { Nintendo: "#d0000f", Sony: "#0067c4", Microsoft: "#107c10", Sega: "#1747a6", Atari: "#b3261e", NEC: "#a33d00",
    SNK: "#8a6d00", Bandai: "#c4122f", Commodore: "#2f5aa8", Amstrad: "#7a2b8f", Sinclair: "#b8401a", Apple: "#4a4f57", Mattel: "#c8102e",
    Coleco: "#2b6cb0", Magnavox: "#6b4f2a", Philips: "#0b5ed7", Panasonic: "#0041c0", "3DO": "#7c3aed", Valve: "#1f3b5a", Meta: "#0668e1",
    Acorn: "#1f7a4d", Fujitsu: "#c1121f", Sharp: "#9b1c31", Tiger: "#e07a00", Panic: "#c99a00", Ouya: "#e2264d", Nokia: "#124191" };
  // each machine's own colour where it has one (Wii and Wii U are Nintendo's cyan, not its red), else its maker's
  const PLATFORM_COLOUR = {
    "Mattel Intellivision": "#1520b1",   // the deep blue of its boxes, not Mattel's red
    "Nintendo Entertainment System": "#c8102e", "Nintendo Famicom Disk System": "#c8102e", "Super Nintendo Entertainment System": "#5b4ab8",
    "Nintendo 64": "#008d44", "Nintendo GameCube": "#6a4fa3", "Nintendo Wii": "#00a7d4", "Nintendo Wii U": "#009ac7",
    "Nintendo Switch": "#e60012", "Nintendo Switch 2": "#e60012", "Nintendo Game Boy": "#6f8f1c", "Nintendo Game Boy Color": "#8e3bb5",
    "Nintendo Game Boy Advance": "#4b3f99", "Nintendo DS": "#3a7dc4", "Nintendo 3DS": "#ce181e", "Nintendo Virtual Boy": "#b0101c",
    "Nintendo Game & Watch": "#b8901d", "Nintendo Pokemon Mini": "#5c2d91",
    "Sony Playstation": "#003791", "Sony Playstation 2": "#13017d", "Sony Playstation 3": "#003087", "Sony Playstation 4": "#003791",
    "Sony Playstation 5": "#0070d1", "Sony PSP": "#2b2b6e", "Sony Playstation Vita": "#0070d1",
    "Microsoft Xbox": "#107c10", "Microsoft Xbox 360": "#5c9e1e", "Microsoft Xbox One": "#107c10", "Microsoft Xbox Series X/S": "#107c10",
    "Sega SG-1000": "#1747a6", "Sega Master System": "#d7141a", "Sega Genesis": "#0060a8", "Sega Game Gear": "#2a2a72",
    "Sega CD": "#1747a6", "Sega 32X": "#c8102e", "Sega Saturn": "#2e3192", "Sega Dreamcast": "#e8601c",
    "NEC TurboGrafx-16": "#e46d12", "NEC TurboGrafx-CD": "#e46d12", "PC Engine SuperGrafx": "#e46d12",
    "SNK Neo Geo": "#a87b0b", "SNK Neo Geo AES": "#a87b0b", "SNK Neo Geo CD": "#a87b0b", "SNK Neo Geo Pocket Color": "#2d6db5",
    "Atari 2600": "#b3261e", "Atari 7800": "#b3261e", "Atari Lynx": "#e8730c", "Atari Jaguar": "#c8102e",
  };
  const brandColour = (p) => PLATFORM_COLOUR[p.name] || BRAND_COLOUR[brandOf(p)] || "#3b4b5c";
  const artUrl = (a) => a && (a[0] ? steamImg(a[0], "header.jpg") : a[1] ? igdbImg(a[1], "screenshot_med") : "");
  const shortName = (nm) => nm.replace(/^(Sony|Microsoft) /, "").replace("Playstation", "PlayStation");
  // main machines that get a picture card whatever their sales or library size (chosen by hand)
  const ALWAYS_MAJOR = new Set(["Sega 32X"]);
  async function platformsPage() {
    document.title = "Platforms · LOLAS Game Sniffer";
    const list = await getJSON("data/platforms.json");
    const byName = new Map(list.map((p) => [p.name, p]));
    const pop = (a, b) => (b.sold || 0) - (a.sold || 0) || b.games - a.games;
    // a machine that sold a million or has a real library gets a picture card (Master System, Neo Geo, Sega CD, Lynx...)
    const major = (p) => (p.sold || 0) >= 1e6 || p.games >= 150 || ALWAYS_MAJOR.has(p.name);
    const facts = (p) => `<span class="pf-nums"><span><b>${n(p.games)}</b> games</span>${p.sold ? `<span><b>${esc(sold(p.sold))}</b> sold</span>` : ""}</span>`;
    // a big card: the machine's best-known games behind it, its brand's colour, white type
    const card = (p) => { const imgs = (p.art || []).map(artUrl).filter(Boolean);
      return `<a class="pf-card" href="#/platform/${esc(p.slug)}" style="--c:${esc(brandColour(p))}">
        <span class="pf-art" aria-hidden="true">${imgs.slice(0, 1).map((u) => `<img src="${esc(u)}" alt="" loading="lazy">`).join("")}</span>
        <span class="pf-body"><span class="pf-brand">${esc(brandOf(p) || p.type || "")}${p.since ? ` · ${esc(p.since)}` : ""}</span>
          <span class="pf-name">${esc(shortName(p.name))}</span>${facts(p)}</span></a>`; };
    // a small one, for the less-known machines of a generation and the long tail
    const mini = (p) => `<a class="pf-mini" href="#/platform/${esc(p.slug)}" style="--c:${esc(brandColour(p))}"><span class="pf-dot"></span>
      <span class="pf-mini-name">${esc(shortName(p.name))}</span><span class="pf-mini-meta">${esc([p.since, n(p.games) + " games"].filter(Boolean).join(" · "))}</span></a>`;
    const nowCards = NOW_PLATFORMS.map(([nm, k]) => { const p = byName.get(nm); if (!p) return "";
      const imgs = (p.art || []).map(artUrl).filter(Boolean);
      return `<a class="now-card2" href="#/platform/${esc(p.slug)}" style="--c:${esc(k === "pc" ? "#1b4a6e" : brandColour(p))}">
        <span class="now-art" aria-hidden="true">${imgs.slice(0, 1).map((u) => `<img src="${esc(u)}" alt="" loading="lazy">`).join("")}</span>
        <span class="now-body"><span class="pf-brand">${k === "pc" ? "Windows · Steam · every PC store" : esc(brandOf(p))}${p.since && k !== "pc" ? ` · since ${esc(p.since)}` : ""}</span>
          <span class="now-name2">${esc(k === "pc" ? "PC" : shortName(nm))}</span>${facts(p)}</span></a>`; }).join("");
    const nowSet = new Set(NOW_PLATFORMS.map(([nm]) => nm));
    // one section per kind of machine: consoles and handhelds by generation, then computers, arcade, PC, phones, the rest
    const kindOf = (p) => /^(Windows|Windows 3\.x|Apple Mac OS|Classic Mac OS|Linux|MS-DOS|Web Browser|SteamOS|ChromeOS|Amiga ?OS)$/i.test(p.name) ? "pc" : p.type === "Console" ? (p.generation ? "console" : "other") : p.type === "Handheld" ? "handheld"
      : p.type === "Computer" ? "computer" : p.type === "Arcade" || p.type === "Pinball" ? "arcade" : p.type === "PC / OS" ? "pc"
      : p.type === "Mobile" ? "mobile" : "other";
    const rest = list.filter((p) => !nowSet.has(p.name));
    const ofKind = (k) => rest.filter((p) => kindOf(p) === k).sort(pop);
    const gridOf = (big, small, also) => `${big.length ? `<div class="pf-grid">${big.map(card).join("")}</div>` : ""}
        ${small.length ? `<div class="pf-minis">${big.length && also ? `<span class="pf-also">${esc(also)}</span>` : ""}${small.map(mini).join("")}</div>` : ""}`;
    const byGeneration = (xs, idp) => {
      const gens = new Map();
      xs.filter((p) => p.generation).forEach((p) => gens.set(p.generation, (gens.get(p.generation) || []).concat(p)));
      return [...gens].sort((a, b) => b[0] - a[0]).map(([g, ys]) => {
        ys.sort(pop);
        const yrs = ys.map((p) => p.since).filter(Boolean), span = yrs.length ? `${Math.min(...yrs)}–${Math.max(...yrs)}` : "";
        return `<section class="pf-gen" id="${idp}-${g}"><div class="pf-gen-head"><span class="pf-gen-n">${g}</span>
          <div><h3 class="pf-gen-t">${esc(GEN_NAMES[g] || `Generation ${g}`)}</h3><span class="note">${esc(span)} · ${n(ys.length)} machine${ys.length === 1 ? "" : "s"}</span></div></div>
          ${gridOf(ys.filter(major), ys.filter((p) => !major(p)), "Also this generation")}</section>`;
      }).join("");
    };
    const consoles = ofKind("console"), handhelds = ofKind("handheld"), computers = ofKind("computer"), arcade = ofKind("arcade");
    const pcs = ofKind("pc"), phones = ofKind("mobile"), others = ofKind("other");
    // home computers: a picture card needs a real library, however many were sold (ZX81: 12 games)
    const compBig = computers.filter((p) => major(p) && p.games >= 50).slice(0, 16);
    // arcade: the Arcade card (every arcade game), then its boards by maker, biggest maker first, then kinds of game
    const arc = arcade.find((p) => p.name === "Arcade");
    const boardsOf = arcade.filter((p) => p !== arc && p.type === "Arcade");
    const makers = new Map();
    boardsOf.forEach((p) => makers.set(p.maker || "Other", (makers.get(p.maker || "Other") || []).concat(p)));
    const makerHtml = [...makers].sort((a, b) => b[1].reduce((t, p) => t + p.games, 0) - a[1].reduce((t, p) => t + p.games, 0)).map(([m, ys]) => {
      ys.sort((a, b) => b.games - a.games);
      return `<div class="pf-maker"><h3 class="pf-maker-t">${esc(m)} <span class="note">${n(ys.length)} board${ys.length === 1 ? "" : "s"}</span></h3>
        ${gridOf(ys.filter((p) => p.games >= 10), ys.filter((p) => p.games < 10), "Also by " + m)}</div>`;
    }).join("");
    const typesHtml = arc && (arc.types || []).length ? `<div class="pf-minis"><span class="pf-also">By type of game</span>${arc.types.map(([k, tt, c]) =>
      `<a class="pf-mini" href="#/platform/${esc(arc.slug)}/type/${esc(k)}" style="--c:${esc(brandColour(arc))}"><span class="pf-dot"></span><span class="pf-mini-name">${esc(tt)}</span><span class="pf-mini-meta">${n(c)} games</span></a>`).join("")}</div>` : "";
    const pinball = arcade.filter((p) => p.type === "Pinball");
    const SECTIONS = [
      ["consoles", "Consoles", "Home consoles by generation, newest first.", byGeneration(consoles, "gen"), consoles.length],
      ["handhelds", "Handhelds", "Handheld machines by generation, newest first.",
        byGeneration(handhelds, "hgen") + ((hs) => hs.length ? `<div class="pf-minis"><span class="pf-also">More handhelds</span>${hs.map(mini).join("")}</div>` : "")(handhelds.filter((p) => !p.generation)), handhelds.length],
      ["computers", "Home computers", "Home and personal computers, with the games made for them.", gridOf(compBig, computers.filter((p) => !compBig.includes(p)), "More computers"), computers.length],
      ["arcade", "Arcade", "Every arcade game, then the hardware they ran on, by maker.",
        `${arc ? `<div class="pf-grid">${card(arc)}</div>` : ""}${makerHtml}${typesHtml}${pinball.length ? `<div class="pf-minis"><span class="pf-also">Pinball</span>${pinball.map(mini).join("")}</div>` : ""}`, arcade.length],
      ["pc", "PC and digital stores", "Windows, Mac, Linux and DOS, and the stores that sell PC games.",
        `${gridOf(pcs.filter(major), pcs.filter((p) => !major(p)), "More")}<div class="pc-stores"><span class="label">PC stores</span>${PC_STORES.map(([nm, url, k]) => `<a class="pc-store st-${k}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(nm)} ↗</a>`).join("")}</div>`, pcs.length],
      ["phones", "Phones and tablets", "", gridOf(phones.filter(major), phones.filter((p) => !major(p)), "More"), phones.length],
      ["others", "Everything else", "", `<details class="pf-more"><summary><span class="pf-more-t">Show ${n(others.length)} more</span></summary>${((big) => gridOf(big, others.filter((p) => !big.includes(p)), ""))(others.filter(major).slice(0, 8))}</details>`, others.length],
    ].filter((x) => x[4]);
    const sectionsHtml = SECTIONS.map(([id, t, why, body]) => `<section id="${id}" class="pf-sec"><h2>${esc(t)}</h2>${why ? sub(why) : ""}${body}</section>`).join("");
    const oldest = list.filter((p) => p.since).sort((a, b) => a.since - b.since)[0];
    app.innerHTML = `<div class="stack plats-page">
      <div class="plats-head"><div><h1>Platforms</h1><p class="lk-lead">${n(list.length)} consoles, handhelds and computers${oldest ? `, from ${esc(shortName(oldest.name))} in ${esc(oldest.since)} to today` : ""}. Each one opens its best-known games, how to play them now and more.</p></div>
        <form class="plat-find" role="search"><input type="search" name="q" placeholder="Find a platform" aria-label="Find a platform" autocomplete="off"></form></div>
      <nav class="pf-jump" aria-label="Jump to">${[["now", "Play today"], ...SECTIONS.map(([id, t]) => [id, t])]
        .map(([id, t]) => `<a href="#${id}" data-jump="${id}">${esc(t)}</a>`).join("")}</nav>
      <div id="plat-results" hidden></div>
      <div id="plat-browse">
        <section id="now"><h2>Play today</h2>${sub("The machines new games come out for. Switch is still going strong next to Switch 2.")}
          <div class="now-cards2">${nowCards}</div>
          <div class="pc-stores"><span class="label">PC stores</span>${PC_STORES.map(([nm, url, k]) => `<a class="pc-store st-${k}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(nm)} ↗</a>`).join("")}</div></section>
        ${sectionsHtml}
      </div></div>`;
    // jump links scroll within the page (the address keeps its #/platforms route)
    app.querySelectorAll("[data-jump]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault();
      const t = document.getElementById(a.dataset.jump); if (t) { if (t.tagName === "DETAILS") t.open = true; t.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); } }));
    const input = app.querySelector(".plat-find input"), res = app.querySelector("#plat-results"), browse = app.querySelector("#plat-browse");
    const find = () => {
      const words = fold(input.value).split(/\s+/).filter(Boolean);
      res.hidden = !words.length; browse.hidden = !!words.length; app.querySelector(".pf-jump").hidden = !!words.length;
      if (!words.length) return;
      const xs = list.filter((p) => words.every((w) => fold(p.name + " " + (p.short || "") + " " + (p.maker || "") + " " + brandOf(p)).includes(w))).sort(pop);
      res.innerHTML = xs.length ? `<div class="pf-grid">${xs.slice(0, 24).map(card).join("")}</div>${xs.length > 24 ? `<div class="pf-minis">${xs.slice(24).map(mini).join("")}</div>` : ""}` : `<p class="note">No platform matches.</p>`;
    };
    input.addEventListener("input", find);
    app.querySelector(".plat-find").addEventListener("submit", (e) => e.preventDefault());
  }

  // ---------- Subscriptions: each service's tiers and prices, and the games in it, read from its own pages ----------
  // What each tier includes, in our own words (game counts come from the services' lists, read hourly).
  const SUB_TIERS = {
    "gamepass:essential": ["Online multiplayer on console and PC", "A smaller library of games", "Member deals"],
    "gamepass:premium": ["Everything in Essential", "A bigger library of games on console and PC", "Xbox-made games join within a year of launch"],
    "gamepass:ultimate": ["Everything in Premium", "New Xbox games on the day they launch", "EA Play and cloud gaming included"],
    "gamepass:pc": ["The PC library only", "New Xbox games on PC the day they launch", "EA Play on PC"],
    "ea:play": ["EA's library of games on console (on PC, this tier is called EA Play)", "Trials of new EA games before launch", "10% off EA digital purchases"],
    "ubi:premium": ["New Ubisoft games on day one, at their best editions", "Ubisoft's library of games", "On PC, Xbox and cloud (prices here are the Xbox store's)"],
    "antstream:premium": ["1,500+ classic games streamed, no downloads", "Monthly new games, tournaments and challenge modes", "Couch co-op and cross play"],
    "antstream:console": ["The same library on PS4, PS5 and Xbox Series", "Annual or lifetime, bought from the console store", "Monthly new games and tournaments"],
    "nso:online": ["Online play in Nintendo Switch games", "Cloud saves for most games", "NES, Super NES and Game Boy classics"],
    "nso:expansion": ["Everything in Nintendo Switch Online", "Nintendo 64, Game Boy Advance, Mega Drive and GameCube classics", "Some paid add-ons and Switch 2 upgrade packs included"],
    "gfn:performance": ["Stream your own PC games from Steam, Epic, Ubisoft and more", "Up to 1440p, sessions up to 6 hours", "A free tier with adverts and shorter sessions also exists"],
    "gfn:ultimate": ["Everything in Performance", "Top-end streaming rigs, up to 4K and 120+ fps", "Longest sessions"],
    "meta:plus": ["A catalogue of Quest VR games to play", "Two hand-picked games each month", "Member deals and online play"],
    "humble:choice": ["A set of PC games each month to keep", "Skip any month", "Member discounts in the Humble Store"],
    "netflix:ads": ["Netflix Games included with every plan", "Phone, tablet and TV games, no adverts or in-app purchases in the games"],
    "netflix:standard": ["Netflix Games included", "No adverts on films and series"],
    "netflix:premium": ["Netflix Games included", "Best picture and the most screens at once"],
    "apple:arcade": ["Games with no ads or in-app purchases", "On iPhone, iPad, Mac and Apple TV", "Share with up to five family members"],
    "psplus:essential": ["Online multiplayer", "Monthly Games: claim them to keep while you're a member", "Cloud saves and member discounts"],
    "psplus:extra": ["Everything in Essential", "The Game Catalogue of PS4 and PS5 games", "Ubisoft+ Classics"],
    "psplus:premium": ["Everything in Extra", "The Classics Catalogue (PS1, PS2, PSP and more)", "Game trials and cloud streaming"],
  };
  const SUB_LISTS = {
    gamepass: [["coming", "Coming soon"], ["leaving", "Leaving soon"], ["recent", "Recently added"], ["popular", "Most popular"], ["all", "All games"], ["ea_play", "EA Play"]],
    antstream: [["all", "All games"]],
    ea: [["ea_play", "EA Play games (on Xbox)"]],
    ubi: [["ubisoft_classics", "Ubisoft+ Classics (on PlayStation)"]],
    psplus: [["monthly", "Monthly Games"], ["catalogue", "Game Catalogue"], ["classics", "Classics"], ["ubisoft_classics", "Ubisoft+ Classics"]],
  };
  // Services whose prices and game lists we can't read (they don't share them, or ask not to be read by robots): a direct link
  const SUB_LINKS = [
    ["ea", "EA Play", "Electronic Arts", "https://www.ea.com/ea-play", "EA games library and trials on PC, Xbox and PlayStation. (On Xbox and PC it also comes with Game Pass Ultimate, listed above.)"],
    ["ubi", "Ubisoft+", "Ubisoft", "https://store.ubisoft.com/ubisoftplus", "Ubisoft's games, new ones on day one with Premium, on PC, Xbox and Luna. (Ubisoft+ Classics comes with PS Plus Extra.)"],
    ["nso", "Nintendo Switch Online", "Nintendo", "https://www.nintendo.com/switch/online/", "Online play, cloud saves, and NES, SNES, Game Boy, N64, Mega Drive and GameCube classics with the Expansion Pack."],
    ["humble", "Humble Choice", "Humble Bundle", "https://www.humblebundle.com/membership", "A set of PC games each month to keep, plus Humble's store discounts."],
    ["luna", "Amazon Luna and Prime Gaming", "Amazon", "https://luna.amazon.com/", "Cloud gaming, and free games to claim with Amazon Prime."],
    ["apple", "Apple Arcade", "Apple", "https://www.apple.com/apple-arcade/", "Ad-free games on iPhone, iPad, Mac and Apple TV."],
    ["gplay", "Google Play Pass", "Google", "https://play.google.com/about/play-pass/", "Android games and apps without ads or in-app purchases."],
    ["netflix", "Netflix Games", "Netflix", "https://www.netflix.com/browse/genre/839338", "Games included with a Netflix plan, on phones, TVs and the web."],
    ["meta", "Meta Horizon+", "Meta", "https://www.meta.com/meta-horizon-plus/", "Quest VR games each month and a catalogue to play."],
    ["gfn", "GeForce NOW", "NVIDIA", "https://www.nvidia.com/geforce-now/", "Cloud streaming of PC games you already own on Steam, Epic, Ubisoft and more."],
  ];
  // what each service is and where it plays, and the groups the Subscriptions page shows them in
  const SUB_INFO = {
    gamepass: { on: ["Xbox", "PC", "Cloud"], what: "Hundreds of games on Xbox and PC, with new Xbox games on day one in Ultimate." },
    psplus: { on: ["PS5", "PS4", "Cloud"], what: "Online play, monthly games to keep, and a catalogue of PS5, PS4 and classic games." },
    ea: { on: ["PC", "Xbox", "PS5"], what: "EA's games library and early trials. Comes with Game Pass Ultimate on Xbox and PC." },
    ubi: { on: ["PC", "Xbox", "Cloud"], what: "Ubisoft's games, with new ones on day one in Premium." },
    nso: { on: ["Switch", "Switch 2"], what: "Online play, cloud saves, and classic Nintendo and Sega games." },
    gfn: { on: ["Cloud"], what: "Streams PC games you already own on Steam, Epic, Ubisoft and more, on almost any screen." },
    luna: { on: ["Cloud"], what: "Amazon's cloud gaming, and free games to claim with Prime." },
    antstream: { on: ["PC", "Phone", "Xbox", "PS", "Cloud"], what: "Over a thousand arcade, console and home computer classics, streamed." },
    apple: { on: ["iPhone", "iPad", "Mac", "Apple TV"], what: "Games with no adverts or in-app purchases." },
    gplay: { on: ["Android"], what: "Android games and apps with no adverts or in-app purchases." },
    netflix: { on: ["Phone", "TV", "Web"], what: "Games come with every Netflix plan, with no adverts or in-app purchases." },
    meta: { on: ["Quest VR"], what: "A catalogue of Quest VR games, plus two hand-picked games each month." },
    humble: { on: ["PC"], what: "A set of PC games each month that are yours to keep." },
    epic: { on: ["PC"], what: "A free PC game or two every week, yours to keep once claimed." },
  };
  const SUB_GROUPS = [
    ["Console and PC game libraries", "A library of games to play while you're subscribed.", ["gamepass", "psplus", "ea", "ubi", "nso"]],
    ["Cloud streaming", "Games run on the service's computers and stream to your screen.", ["gfn", "luna"]],
    ["Classic and retro games", "Older games, streamed or played in the service's app.", ["antstream"]],
    ["Phone, tablet and TV", "Games for mobile devices and TVs.", ["apple", "gplay", "netflix"]],
    ["Virtual reality", "Games for VR headsets.", ["meta"]],
    ["Games to keep", "Games you claim or buy as part of the deal, and keep for good.", ["humble", "epic"]],
  ];
  const subMoney = (v, cur) => v == null ? "" : new Intl.NumberFormat("en-GB", { style: "currency", currency: cur || "GBP" }).format(v);
  const subRegion = () => { try { return localStorage.getItem("lolas-region") || "GB"; } catch (e) { return "GB"; } };
  const setSubRegion = (r) => { try { localStorage.setItem("lolas-region", r); } catch (e) { } };
  // a strip of art from the service's best-known games (hotlinked from Steam or IGDB by id, as everywhere on this site)
  const subArt = (sv) => (sv.art || []).length ? `<span class="sub-art" aria-hidden="true">${sv.art.map(([st, pc]) => {
    const u = st ? steamImg(st, "header.jpg") : pc ? igdbImg(pc, "screenshot_med") : "";
    return u ? `<img src="${esc(u)}" alt="" loading="lazy">` : ""; }).join("")}</span>` : "";
  function fromPrice(sv, rg) {      // cheapest per month: a monthly plan, or a yearly one divided by 12
    let best = null;
    for (const t of sv.tiers || []) {
      const p = (t.prices || {})[rg] || {};
      for (const [k, n] of [["1", 1], ["3", 3], ["12", 12]]) if (p[k] && (best == null || p[k][1] / n < best[0])) best = [p[k][1] / n, p[k][2], "month"];
    }
    if (best) return best;
    for (const t of sv.tiers || []) { const p = ((t.prices || {})[rg] || {})["0"]; if (p) return [p[1], p[2], "lifetime"]; }
    return null;
  }
  const SUB_WARN = `<p class="price-warn"><b>* Prices may not be accurate.</b> They're read from each service's own website and change often, with offers, regional pricing and taxes. Check the official site for the actual price before you subscribe.</p>`;
  async function subsPage(id) {
    const d = await getJSON("data/subscriptions.json").catch(() => ({ services: [] }));
    let rg = subRegion();
    const draw = () => {
      if (id) return subDetail(d, id, rg, (r) => { rg = r; setSubRegion(r); draw(); });
      document.title = "Subscriptions · LOLAS Game Sniffer";
      const regionTabs = `<div class="tabs sub-region">${[["GB", "UK £"], ["US", "US $"]].map(([r, t]) => `<button type="button" data-rg="${r}" class="${r === rg ? "on" : ""}">${t}</button>`).join("")}</div>`;
      const hasPrice = (x) => (x.tiers || []).some((t) => Object.keys(t.prices || {}).length);
      const paid = (d.services || []).filter((x) => !x.free && (x.noprices || hasPrice(x) || !SUB_LINKS.some(([k]) => k === x.id)));
      const free = (d.services || []).filter((x) => x.free);
      const byId = new Map((d.services || []).map((x) => [x.id, x]));
      const links = new Map(SUB_LINKS.map(([k, name, maker, url, what]) => [k, { id: k, name, maker, url, what }]));
      // one card per service, every card laid out the same way: what it is, where it plays, its price, how many games, how fresh
      const card = (id) => {
        const sv = byId.get(id), ln = links.get(id), info = SUB_INFO[id] || {};
        if (!sv && !ln) return "";
        const name = (sv || ln).name, maker = (sv || ln).maker;
        const priced = sv && hasPrice(sv), fp = priced ? fromPrice(sv, rg) : null;
        const games = sv ? (sv.entries || Math.max(0, ...(sv.tiers || []).map((t) => t.games || 0))) : 0;
        const href = sv ? `#/subscriptions/${esc(id)}` : esc(ln.url), ext = !sv;
        const price = sv && sv.free ? `<b>Free</b>` : fp ? `from <b>${esc(subMoney(fp[0], fp[1]))}</b><small>${fp[2] === "lifetime" ? " once" : "/month"}*</small>`
          : priced ? `<span class="svc-none">No ${rg === "GB" ? "UK" : "US"} price yet</span>` : `<span class="svc-none">Price on their site</span>`;
        const fresh = sv && sv.hand ? `Hand-checked ${esc(fmtDay(sv.hand.checked).replace(/ \d{4}$/, ""))}` : sv && (sv.free || games || priced) ? "Updated hourly" : "Link only";
        const news = id === "gamepass" && (sv.lists.recent || [])[0] ? `New: ${esc(sv.lists.recent[0][1])}`
          : id === "psplus" && (sv.lists.monthly || []).length ? `This month: ${esc(sv.lists.monthly.slice(0, 2).map((x) => x[1]).join(", "))}`
          : id === "epic" && (sv.lists.now || [])[0] ? `Free now: ${esc(sv.lists.now.map((x) => x[0]).join(", "))}` : "";
        return `<a class="svc" href="${href}"${ext ? ' target="_blank" rel="noopener noreferrer"' : ""}>
          <span class="svc-band sub-${esc(id)}"><span class="svc-name">${esc(name)}</span><span class="svc-maker">${esc(maker)}</span></span>
          <span class="svc-body">
            <span class="svc-on">${(info.on || []).map((x) => `<span>${esc(x)}</span>`).join("")}</span>
            <span class="svc-what">${esc(info.what || (ln && ln.what) || "")}</span>
            <span class="svc-price">${price}</span>
            <span class="svc-facts"><span>${games ? `${n(games)} games` : sv && sv.free ? `${n((sv.lists.now || []).length)} free now` : ""}</span><span>${fresh}</span></span>
            ${news ? `<span class="svc-news">${news}</span>` : ""}
            <span class="svc-go">${ext ? "Official site ↗" : sv.free ? "See the free games →" : "Tiers, prices and games →"}</span>
          </span></a>`;
      };
      // what changed lately, from the lists read every hour
      const gp = byId.get("gamepass"), ps = byId.get("psplus"), ep = byId.get("epic");
      const upd = [
        gp && (gp.lists.recent || []).length && ["Just added to Game Pass", gp.lists.recent.slice(0, 5), "#/subscriptions/gamepass"],
        gp && (gp.lists.coming || []).length && ["Coming to Game Pass", gp.lists.coming.slice(0, 5), "#/subscriptions/gamepass"],
        gp && (gp.lists.leaving || []).length && ["Leaving Game Pass soon", gp.lists.leaving.slice(0, 5), "#/subscriptions/gamepass"],
        ps && (ps.lists.monthly || []).length && ["PlayStation Plus games this month", ps.lists.monthly.slice(0, 5), "#/subscriptions/psplus"],
        ep && ((ep.lists.now || []).length || (ep.lists.next || []).length) && ["Free on Epic", [...(ep.lists.now || []).map((x) => [null, x[0], "free now"]), ...(ep.lists.next || []).map((x) => [null, x[0], x[1] ? "from " + fmtDay(x[1]) : "next"])], "#/subscriptions/epic"],
      ].filter(Boolean);
      const updBox = upd.length ? `<section><h2>What's new</h2>${sub(`From the services' own lists, read every hour${d.checked ? `; last read ${esc(fmtDay(d.checked))}` : ""}.`)}
        <div class="svc-updates">${upd.map(([t, list, h]) => `<div class="svc-upd"><a class="svc-upd-h" href="${h}">${esc(t)} →</a><ul>${list.map((x) =>
          `<li>${x[0] ? `<a href="#/game/${esc(x[0])}">${esc(x[1])}</a>` : esc(x[1])}${x[2] && typeof x[2] === "string" && !/^Q\d/.test(x[2]) ? ` <span class="note">${esc(x[2])}</span>` : ""}</li>`).join("")}</ul></div>`).join("")}</div></section>` : "";
      app.innerHTML = `<div class="stack subs-page">
        <div class="subs-head"><div><h1>Subscriptions</h1><p class="lk-lead">Every way to play games for a monthly fee, side by side: what each one is, where it plays, what it costs and what's in it.</p></div>${regionTabs}</div>
        ${updBox}
        ${SUB_GROUPS.map(([title, note, ids]) => { const cards = ids.map(card).join(""); return cards ? `<section><h2>${esc(title)}</h2>${sub(note)}<div class="svc-grid">${cards}</div></section>` : ""; }).join("")}
        ${SUB_WARN}
        <p class="note">"Updated hourly" prices and lists come from each service's own pages. "Hand-checked" prices were copied from the service's own page on that date, for services whose sites can't be read automatically. "Link only" services don't publish prices we can read: their card opens their site. Service names and colours are their owners' trademarks.</p></div>`;
      app.querySelectorAll(".sub-region button").forEach((b) => b.addEventListener("click", () => { rg = b.dataset.rg; setSubRegion(rg); draw(); }));
    };
    draw();
  }
  const fmtDay = (x) => /^\d{4}-\d\d-\d\d/.test(x || "") ? new Date(x.slice(0, 10) + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : (x || "");
  function subGame(x) {
    const art = x[0] ? capsuleArt(x[3], pic(x[4]), x[1]) : `<div class="cap-noart">${esc(x[1])}</div>`;
    const inner = `${art}<div class="capsule-info"><b>${esc(x[1])}</b>${x[2] ? `<span class="note">${esc(x[2])}</span>` : ""}${x[5] ? `<span class="cap-score">${badge(x[5][0], x[5][1])}</span>` : ""}</div>`;
    return x[0] ? `<a class="capsule" href="#/game/${esc(x[0])}" data-name="${esc(x[1])}">${inner}</a>`
      : x[7] ? `<a class="capsule" href="${esc(x[7])}" target="_blank" rel="noopener noreferrer">${inner}</a>`
      : x[6] ? `<a class="capsule" href="https://store.playstation.com/en-gb/concept/${esc(x[6])}" target="_blank" rel="noopener noreferrer">${inner}</a>` : `<div class="capsule">${inner}</div>`;
  }
  function subDetail(d, id, rg, setRg) {
    const sv = (d.services || []).find((x) => x.id === id);
    if (!sv) { app.innerHTML = lolaLost("Lola can't find that subscription", "It isn't one we track. Try the <a href=\"#/subscriptions\">Subscriptions page</a>, or one of these:"); return; }
    document.title = sv.name + " · Subscriptions · LOLAS Game Sniffer";
    const regionTabs = `<div class="tabs sub-region">${[["GB", "UK £"], ["US", "US $"]].map(([r, t]) => `<button type="button" data-rg="${r}" class="${r === rg ? "on" : ""}">${t}</button>`).join("")}</div>`;
    const most = Math.max(0, ...(sv.tiers || []).map((t) => t.games || 0));
    const tiers = (sv.tiers || []).map((t) => { t = Object.assign({}, t, { best: most && t.games === most });
      const p = (t.prices || {})[rg] || {}; const m1 = p["1"], m3 = p["3"], m12 = p["12"], life = p["0"]; const trial = (t.trial || {})[rg];
      // always a monthly figure up front; a yearly-only plan shows its monthly equivalent and "billed yearly"
      const lead = m1 ? [m1[1], m1[2], ""] : m12 ? [m12[1] / 12, m12[2], `billed ${subMoney(m12[1], m12[2])} yearly`] : null;
      return `<div class="tier${t.best ? " best" : ""}"><div class="tier-top"><b class="tier-name">${esc(t.name)}</b>${t.best ? `<span class="tier-tag">Most games</span>` : ""}</div>
        ${t.where ? `<div class="tier-alt">${esc(t.where)}</div>` : ""}
        <div class="tier-price">${lead ? `<b>${esc(subMoney(lead[0], lead[1]))}</b><span>/month*</span>${lead[2] ? `<small class="tier-billed">${esc(lead[2])}</small>` : ""}`
          : life ? `<b>${esc(subMoney(life[1], life[2]))}</b><span> once*</span><small class="tier-billed">lifetime, no monthly fee</small>`
          : `<span class="note">No ${rg === "GB" ? "UK" : "US"} price we can read: <a href="${esc(sv.url)}" target="_blank" rel="noopener noreferrer">see the official site ↗</a></span>`}</div>
        ${m12 && m1 ? `<div class="tier-alt">or ${esc(subMoney(m12[1] / 12, m12[2]))}/month billed yearly (${esc(subMoney(m12[1], m12[2]))})</div>` : ""}
        ${life && lead ? `<div class="tier-alt">or ${esc(subMoney(life[1], life[2]))} once, for life</div>` : ""}
        ${t.source ? `<div class="tier-alt">Price from ${esc(t.source)}</div>` : ""}
        ${(t.family || {})[rg] ? `<div class="tier-alt">Family plan, up to 8 accounts: ${esc(subMoney(t.family[rg][0], t.family[rg][1]))} a year (${esc(subMoney(t.family[rg][0] / 12, t.family[rg][1]))}/month)</div>` : ""}
        ${m3 ? `<div class="tier-alt">or ${esc(subMoney(m3[1] / 3, m3[2]))}/month billed every 3 months (${esc(subMoney(m3[1], m3[2]))})</div>` : ""}
        ${p["6"] ? `<div class="tier-alt">or ${esc(subMoney(p["6"][1] / 6, p["6"][2]))}/month billed every 6 months (${esc(subMoney(p["6"][1], p["6"][2]))})</div>` : ""}
        ${trial ? `<div class="tier-alt">Trial offer: ${esc(subMoney(trial, m1 ? m1[2] : ""))}</div>` : ""}
        <ul class="tier-gets">${(SUB_TIERS[sv.id + ":" + t.id] || []).map((x) => `<li>${esc(x)}</li>`).join("")}${t.games ? `<li><b>${n(t.games)} games</b> in it today</li>` : ""}</ul></div>`;
    }).join("");
    const lists = sv.free ? [["now", "Free now"], ["next", "Coming next"]] : (SUB_LISTS[sv.id] || []).filter(([k]) => (sv.lists[k] || []).length);
    const epicRow = (x) => `<a class="epic-row" href="${x[3] ? "https://store.epicgames.com/p/" + esc(x[3]) : esc(sv.url)}" target="_blank" rel="noopener noreferrer">
      <span class="epic-name">${esc(x[0])}</span>
      <span class="epic-when">${x[1] ? `<span><small>From</small> ${esc(fmtDay(x[1]))}</span>` : ""}${x[2] ? `<span><small>Until</small> ${esc(fmtDay(x[2]))}</span>` : ""}</span>
      <span class="epic-go">Claim on Epic ↗</span></a>`;
    app.innerHTML = `<div class="stack subs-page"><div class="crumbs"><a href="#/subscriptions">Subscriptions</a> › ${esc(sv.name)}</div>
      <header class="sub-band sub-${esc(sv.id)}"><div><h1>${esc(sv.name)}</h1><p>${esc(sv.maker)}</p></div>
        <a class="sub-official" href="${esc(sv.url)}" target="_blank" rel="noopener noreferrer">Official site ↗</a></header>
      ${tiers ? `<section><div class="graph-head"><h2>Tiers and prices</h2>${regionTabs}</div><div class="tiers">${tiers}</div>
        ${sv.hand ? ((h) => { const age = h.checked ? Math.round((Date.now() - Date.parse(h.checked + "T12:00:00Z")) / 864e5) : 999;
          const u = (h.urls || {})[rg] || sv.url;
          return `<p class="note${age > 90 ? " warn" : ""}">Prices checked by hand on ${esc(h.checked ? fmtDay(h.checked) : "an unknown date")} from <a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(h.source || sv.maker)} ↗</a>, as ${esc(sv.maker)}'s site isn't one we can read automatically.${age > 90 ? " That was over 3 months ago, so they may be out of date." : ""} Check the official site before buying.</p>`; })(sv.hand) : ""}
        ${sv.via ? `<p class="note">These prices are from <a href="${esc(sv.via_url)}" target="_blank" rel="noopener noreferrer">${esc(sv.via)} ↗</a>, as ${esc(sv.name)} doesn't share its own prices with us. They can differ on other platforms; check <a href="${esc(sv.url)}" target="_blank" rel="noopener noreferrer">the official site ↗</a>.</p>` : ""}${SUB_WARN}</section>` : ""}
      ${sv.noprices ? `<section class="sub-noprice"><h2>Prices</h2><p>This service doesn't share its prices or plan details with us, so we can't show them here. Its plans and prices are on its own site: <a href="${esc(sv.url)}" target="_blank" rel="noopener noreferrer">${esc(sv.name)} official site ↗</a>.</p><p class="note">Its game list is one it publishes for sites like ours; the games link straight to their pages on ${esc(sv.name)}.</p></section>` : ""}
      ${lists.length ? `<section><h2>${sv.free ? "Free games" : "Games"}</h2>
        <div class="tabs sub-tabs">${lists.map(([k, t], i) => `<button type="button" data-l="${k}" class="${i ? "" : "on"}">${esc(t)} <span class="note">${n((sv.lists[k] || []).length)}</span></button>`).join("")}</div>
        ${!sv.free ? `<form class="filters sub-find"><label>Find <input type="search" name="q" placeholder="a game in this list" autocomplete="off"></label><span class="note sub-count2"></span></form>` : ""}
        <div class="sub-list"></div></section>` : ""}
      <p class="note">${sv.free ? "Claim free games on the official store before the offer ends; they're yours to keep." : lists.length ? "Games join and leave these lists; the lists are read every hour from the service's own pages. A game's own page here shows the service's badge while it's in." : ""} Service names and colours are their owners' trademarks.</p></div>`;
    app.querySelectorAll(".sub-region button").forEach((b) => b.addEventListener("click", () => setRg(b.dataset.rg)));
    const box = app.querySelector(".sub-list"); if (!box) return;
    let cur = lists[0] && lists[0][0];
    const show = () => {
      const q = fold((app.querySelector(".sub-find input") || {}).value || "");
      const xs = (sv.lists[cur] || []).filter((x) => !q || fold(sv.free ? x[0] : x[1]).includes(q));
      const c = app.querySelector(".sub-count2");
      const full = sv.id === "gamepass" && cur === "all" ? Math.max(0, ...(sv.tiers || []).map((t) => t.games || 0)) : 0;
      if (c) c.innerHTML = full > xs.length && !q ? `${n(xs.length)} of the ${n(full)} games we know by name; <a href="${esc(sv.url)}" target="_blank" rel="noopener noreferrer">the full list is on the official site ↗</a>` : `${n(xs.length)} shown`;
      box.innerHTML = sv.free ? `<div class="epic-rows">${xs.map(epicRow).join("") || `<p class="note">Nothing here right now.</p>`}</div>`
        : (xs.length ? `<div class="capsules small-caps">${xs.slice(0, 300).map(subGame).join("")}</div>${xs.length > 300 ? `<p class="note">Showing 300 of ${n(xs.length)}: use Find to narrow it down.</p>` : ""}` : `<p class="note">Nothing here right now.</p>`);
    };
    app.querySelectorAll(".sub-tabs button").forEach((b) => b.addEventListener("click", () => {
      cur = b.dataset.l; app.querySelectorAll(".sub-tabs button").forEach((x) => x.classList.toggle("on", x === b)); show(); }));
    const f = app.querySelector(".sub-find"); if (f) { f.addEventListener("input", show); f.addEventListener("submit", (e) => e.preventDefault()); }
    show();
  }

  // A platform's or genre's best-known games, with Steam-style sorting, filters and a name search (all in the page: up to 5,000 games).
  // A platform page's top: the machine at a glance, its best-known games as pictures, games by year, how to play it
  // today and where to read more. Everything shown comes from the site's own data files and is escaped.
  function platHero(d, s) {
    const fam = PLAT_FAMILY.find(([re]) => re.test(d.name));
    const colour = PLATFORM_COLOUR[d.name] || (fam ? fam[2] : "#2a475e");
    const facts = [["Games", n(d.games)], d.sold ? ["Sold", sold(d.sold)] : null, d.since ? ["Released", d.since] : null,
      d.generation ? ["Generation", ordinal(d.generation)] : null, d.ra ? ["RetroAchievements", n(d.ra) + " sets"] : null,
      d.later ? ["Re-releases", n(d.later)] : null].filter(Boolean);
    // the games this machine is known for: never a game that was out before it (a re-release, a Wii game on a Wii U)
    const ranked = d.list.slice().sort((a, b) => b[8] - a[8]).filter((r) => r[5] || r[6]);
    const own = ranked.filter((r) => !r[10]);
    const top = (own.length >= 4 ? own : ranked).slice(0, 12);
    // by year of release; re-releases of older games (a 1990 game on Switch) are left out so the chart is the machine's own years
    const years = {}; d.list.forEach((r) => { if (r[2] && !r[10] && r[2] >= (d.since ? d.since - 1 : 1950) && r[2] <= new Date().getFullYear() + 1) years[r[2]] = (years[r[2]] || 0) + 1; });
    const ys = Object.keys(years).map(Number).sort((a, b) => a - b);
    const peak = Math.max(1, ...Object.values(years));
    const span = ys.length ? Array.from({ length: ys[ys.length - 1] - ys[0] + 1 }, (_, i) => ys[0] + i) : [];
    const others = (d.emulators || []).filter((e) => (!d.best || e[0] !== d.best[0]) && (!d.accurate || e[0] !== d.accurate[0]) && (!d.looks || e[0] !== d.looks[0]));
    return `<section class="ph" style="--c:${esc(colour)}">
        <div class="ph-band"><div class="ph-band-text"><p class="ph-kind">${esc([d.type, d.maker].filter(Boolean).join(" · ") || "Platform")}</p><h1>${esc(d.name)}</h1>
          ${d.aka && d.aka.length ? `<p class="ph-aka">Also known as ${d.aka.slice(0, 6).map(esc).join(", ")}</p>` : ""}
          ${(d.links || []).length ? `<div class="ph-links">${d.links.map(([t, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)} ↗</a>`).join("")}</div>` : ""}</div>
          ${ownArt("banner", s, "ph-box")}</div>
        <div class="ph-facts">${facts.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>
      </section>
      ${top.length ? `<section><h2>Best known on ${esc(d.short || d.name)}</h2><div class="capsules ph-top">${top.map((r) => `<a class="capsule" href="#/game/${esc(r[0])}/on/${esc(s)}" data-name="${esc(r[1])}">${capsuleArt(r[5], pic(r[6]), r[1])}
        <div class="capsule-info"><b>${esc(r[1])}</b><span class="note">${esc(r[2] || "")}${r[10] ? " · later release" : ""}</span>${r[3] ? `<span class="cap-score">${badge(r[3], r[4])}</span>` : ""}</div></a>`).join("")}</div></section>` : ""}
      <section class="panel ph-about" id="ph-about" hidden></section>
      ${d.specs && Object.keys(d.specs).length >= 3 ? `<section class="panel ph-specs"><h2 class="h3" style="margin-top:0">Inside the machine</h2>
        <dl class="spec-grid">${[["cpu", "Processor"], ["graphics", "Graphics"], ["memory", "Memory"], ["sound", "Sound"], ["display", "Display"], ["media", "Games came on"], ["controllers", "Most controllers"]]
          .filter(([k]) => d.specs[k]).map(([k, t]) => `<div><dt>${t}</dt><dd>${esc(d.specs[k])}</dd></div>`).join("")}</dl>
        <p class="note" style="margin:10px 0 0">From <a href="https://en.wikipedia.org/" target="_blank" rel="noopener noreferrer">Wikipedia</a>, via the <a href="https://gamesdb.launchbox-app.com/" target="_blank" rel="noopener noreferrer">LaunchBox Games Database</a>.</p></section>` : ""}
      <div class="ph-two">
        ${span.length > 2 ? `<section class="panel"><h2 class="h3">Games by year</h2>${sub(`Of the ${n(d.list.length)} best-known games here, by the year each came out.`)}
          <div class="ph-years" role="img" aria-label="Games by year, ${span[0]} to ${span[span.length - 1]}">${span.map((y) => `<i style="height:${Math.round(100 * (years[y] || 0) / peak)}%" title="${y}: ${n(years[y] || 0)}"></i>`).join("")}</div>
          <div class="ph-axis"><span>${span[0]}</span><span>${span[span.length - 1]}</span></div></section>` : ""}
        <section class="panel ph-play"><h2 class="h3">How to play it today</h2>
          <div class="ph-line"><span>Plays on</span><div class="pchips">${platChip(d.name, "its own games")}${(d.plays_on || []).map(([m, how, note]) => platChip(m, (how === "some" ? "some games" : how === "most" ? "nearly all games" : "all games") + (note ? ", " + note : ""))).join("")}</div></div>
          ${(d.plays_from || []).length ? `<div class="ph-line"><span>Also plays</span><div class="pchips">${d.plays_from.map(([m, how, note]) => platChip(m, (how === "some" ? "some of them" : how === "most" ? "nearly all of them" : "all of them") + (note ? ", " + note : ""), " games")).join("")}</div></div>` : ""}
          ${d.stores && d.stores.length ? `<p class="ph-line"><span>Buy games</span>${d.stores.map(esc).join(", ")}</p>`
            : OFFICIAL_STORE[d.name] ? `<p class="ph-line"><span>Buy games</span><a href="${esc(OFFICIAL_STORE[d.name][1])}" target="_blank" rel="noopener noreferrer">${esc(OFFICIAL_STORE[d.name][0])} ↗</a></p>` : ""}
          ${d.best ? `<p class="ph-line"><span>Best for most people</span><span><a href="#/tools/${esc(d.pid || "")}">${esc(d.best[1])}</a>${d.best[2] ? ` <span class="note">${esc(d.best[2])}</span>` : ""}</span></p>` : ""}
          ${d.accurate ? `<p class="ph-line"><span>Most accurate</span><span><a href="#/tools/${esc(d.pid || "")}">${esc(d.accurate[1])}</a>${d.accurate[2] ? ` <span class="note">${esc(d.accurate[2])}</span>` : ""}</span></p>` : ""}
          ${d.looks ? `<p class="ph-line"><span>For looks</span><span><a href="#/tools/${esc(d.pid || "")}">${esc(d.looks[1])}</a> <span class="note">${esc(d.looks[2])}</span></span></p>` : ""}
          ${others.length ? `<p class="ph-line"><span>Also plays it</span>${others.map((e) => esc(e[1])).join(", ")}</p>` : ""}
          ${(d.cores || []).length ? `<p class="ph-line"><span>RetroArch cores</span>${d.cores.map(esc).join(", ")}</p>` : ""}
          ${!d.stores && !OFFICIAL_STORE[d.name] && !d.best && !others.length && !(d.cores || []).length ? `<p class="note">No store or emulator listed for this platform yet.</p>` : ""}
          ${d.emulators && d.emulators.length ? `<p class="note" style="margin:8px 0 0"><a href="#/emulators">All emulators and frontends →</a></p>` : ""}
          ${/^Nintendo Switch/.test(d.name) ? `<p class="note" style="margin:8px 0 0">No emulators are listed for this machine. Nintendo is actively taking down Switch emulators and the pages that link to them, so LOLAS doesn't list or link any. The way to play its games is the console itself.</p>` : ""}
          ${(d.preserved || []).length ? `<div class="ph-pres"><h3 class="h3">Preservation projects</h3>${d.preserved.map(([nm, by, about, url]) => `<p class="ph-line"><span>${esc(nm)}</span><span>${esc(about)} By ${esc(by)}. <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">About the project ↗</a></span></p>`).join("")}</div>` : ""}
        </section></div>`;
  }
  const OFFICIAL_STORE = {     // today's machines: their own store (a plain link, no prices read)
    "Nintendo Switch": ["Nintendo eShop", "https://www.nintendo.com/store/games/"], "Nintendo Switch 2": ["Nintendo eShop", "https://www.nintendo.com/store/games/"],
    "Sony Playstation 5": ["PlayStation Store", "https://store.playstation.com/"], "Sony Playstation 4": ["PlayStation Store", "https://store.playstation.com/"],
    "Microsoft Xbox Series X/S": ["Microsoft Store", "https://www.xbox.com/games/store"], "Microsoft Xbox One": ["Microsoft Store", "https://www.xbox.com/games/store"],
    "Windows": ["Steam", "https://store.steampowered.com/"], "Apple Mac OS": ["Steam", "https://store.steampowered.com/"], "Linux": ["Steam", "https://store.steampowered.com/"],
    "Apple iOS": ["App Store", "https://apps.apple.com/"], "Android": ["Google Play", "https://play.google.com/store/games"],
  };
  // "About this platform": the opening of its English Wikipedia article, read live (CC BY-SA 4.0), found from its Wikidata id
  async function platAbout(d, s) {
    const box = app.querySelector("#ph-about");
    const wd = (d.links || []).find((l) => l[0] === "Wikidata");
    const qid = wd && (wd[1].match(/\/(Q\d+)$/) || [])[1];
    if (!box || (!qid && !d.wikipedia)) return;
    try {
      // its Wikipedia article: named in the platform list (arcade boards), else found from its Wikidata item
      const e = d.wikipedia ? null : await fetch(`https://www.wikidata.org/w/api.php?action=wbgetentities&ids=${qid}&props=sitelinks&sitefilter=enwiki&format=json&origin=*`).then((r) => r.json());
      const title = d.wikipedia || ((((e.entities || {})[qid] || {}).sitelinks || {}).enwiki || {}).title;
      if (!title) return;
      const r = await fetch("https://en.wikipedia.org/api/rest_v1/page/summary/" + encodeURIComponent(title.replace(/ /g, "_")), { headers: { Accept: "application/json" } });
      if (!r.ok) return;
      const w = await r.json();
      if (w.type !== "standard" || !w.extract || !box.isConnected) return;
      // the console photo (where there is one) sits to the left, as wide as a game card above; none: the text fills the box
      box.innerHTML = `<div class="ph-about-body">${ownArt("console", s, "ph-console")}<div class="ph-about-text"><h2 class="h3">About the ${esc(d.name)}</h2><p class="about-text"></p>
        <p class="note" style="margin:8px 0 0">From <a target="_blank" rel="noopener noreferrer"></a> on Wikipedia, available under
        <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>.</p></div>
</div>`;
      const card = app.querySelector(".ph-top .capsule");
      if (card) box.style.setProperty("--card-w", card.getBoundingClientRect().width + "px");
      box.querySelector(".about-text").textContent = w.extract;
      const a = box.querySelector(".note a");
      a.textContent = "the article “" + (w.title || title) + "”";
      a.href = "https://en.wikipedia.org/wiki/" + encodeURIComponent((w.title || title).replace(/ /g, "_"));
      box.hidden = false;
    } catch (x) { /* no blurb: the rest of the page stands */ }
  }
  const ordinal = (x) => x + (["th", "st", "nd", "rd"][(x % 100 - 20) % 10] || ["th", "st", "nd", "rd"][x % 100] || "th");
  async function listPage(kind, s, opts = {}) {
    const d = await getJSON(`data/${kind}/` + enc(s) + ".json");
    document.title = d.name + " · LOLAS Game Sniffer";
    const decades = [...new Set(d.list.map((r) => r[2] && Math.floor(r[2] / 10) * 10).filter(Boolean))].sort();
    const back = kind === "genre" ? `<a href="#/browse">Genres</a>` : `<a href="#/platforms">Platforms</a>`;
    app.innerHTML = `<div class="stack"><div class="crumbs">${back} › ${esc(d.name)}</div>
      ${kind === "platform" ? platHero(d, s) : ""}
      <div${kind === "platform" ? ' class="plat-all"' : ""}><h1${kind === "platform" ? ' class="h2"' : ""}>${kind === "platform" ? "Every game" : esc(d.name)}</h1><p class="note" style="font-size:14px;margin:6px 0 0">${n(d.games)} games${d.games > d.list.length ? `; the ${n(d.list.length)} best known are listed here. Use the search box at the top for the rest` : ""}.</p>
        <p class="note" style="margin:6px 0 0">"Best known" puts the games this machine is famous for first. Later releases (below) come after its own games. Scores are the critic score the LOLAS theme shows.${d.later ? ` A "later release" is a game that came to this machine after a life elsewhere: a re-release, a collection, a remaster, or a game it plays from an older machine. They are listed, but never as what the machine is best known for.` : ""}</p>
        ${kind !== "platform" && d.aka && d.aka.length ? `<p class="note" style="margin:6px 0 0">Also known as: ${d.aka.map(esc).join(", ")}</p>` : ""}
        ${kind !== "platform" && d.stores && d.stores.length ? `<p class="note" style="margin:6px 0 0">Stores: ${d.stores.map(esc).join(", ")}</p>` : ""}
        ${kind !== "platform" && d.emulators && d.emulators.length ? `<p class="note" style="margin:6px 0 0">${d.best ? `Best for most people: <b>${esc(d.best[1])}</b>${d.accurate ? ` · most accurate: <b>${esc(d.accurate[1])}</b>` : ""} · ` : ""}${((o) => o.length ? `Also plays it: ${o.map((e) => esc(e[1])).join(", ")} · ` : "")(d.emulators.filter((e) => !d.best || e[0] !== d.best[0]))}<a href="#/tools/${esc(d.pid || "")}">see them all</a></p>` : ""}</div>
      <form class="filters" aria-label="Sort and filter">
        <label>Find <input type="search" name="q" placeholder="a game in ${esc(d.name)}" autocomplete="off"></label>
        <label>Sort by <select name="sort"><option value="pop">Best known</option><option value="score">Highest score</option><option value="new">Newest</option><option value="old">Oldest</option><option value="az">Name A–Z</option></select></label>
        <label>Score <select name="min"><option value="0">Any</option><option value="1">Has a score</option><option value="60">60+</option><option value="75">75+</option><option value="90">90+</option></select></label>
        <label>Released <select name="dec"><option value="">Any time</option>${decades.map((x) => `<option value="${x}">${x}s</option>`).join("")}</select></label>
        ${d.ra ? `<label>RetroAchievements <select name="ra"><option value="">Any</option><option value="yes">Has a set (${n(d.ra)})</option></select></label>` : ""}
        ${d.later ? `<label>Later releases <select name="later"><option value="">Show</option><option value="hide">Hide (${n(d.later)})</option></select></label>` : ""}
        ${(d.types || []).length ? `<label>Type <select name="type"><option value="">All</option>${d.types.map(([k, t, c]) => `<option value="${esc(k)}"${opts.type === k ? " selected" : ""}>${esc(t)} (${n(c)})</option>`).join("")}</select></label>` : ""}
        ${d.systems && d.systems.length > 1 ? `<label>System <select name="sys"><option value="">All</option>${d.systems.map(([x, c]) => `<option value="${esc(x)}"${opts.sys === x ? " selected" : ""}>${esc(x)} (${n(c)})</option>`).join("")}</select></label>` : ""}
        ${kind === "genre" ? `<label>Platform <select name="plat"><option value="">Any</option>${(d.plats || [...new Set(d.list.map((r) => r[7]).filter(Boolean))].sort()).map((p, i) => `<option value="${i}">${esc(p)}</option>`).join("")}</select></label>` : ""}
        <span class="note count" aria-live="polite"></span>
      </form>
      <div class="rows list-rows"></div></div>`;
    const form = app.querySelector(".filters"), rows = app.querySelector(".list-rows"), count = app.querySelector(".count");
    const typeRows = new Map((d.types || []).map(([k, , , at]) => [k, new Set(at.map((i) => d.list[i]))]));
    const num = (t) => (t ? parseFloat(String(t).replace("%", "")) * (/^\d\.\d$/.test(t) ? 10 : 1) : -1);
    let ticket = 0;
    const draw = async () => {
      const f = Object.fromEntries(new FormData(form));
      const words = fold(f.q || "").split(/\s+/).filter(Boolean);
      // the find box also uses the site search's other names ("GTA 6" finds Grand Theft Auto VI)
      const mine = ++ticket;
      const also = words.length && fold(f.q).length >= 2 ? new Set((await find(f.q, 5000)).map((e) => e[0])) : new Set();
      if (mine !== ticket) return;
      let list = d.list.filter((r) => (!words.length || also.has(r[0]) || words.every((w) => fold(r[1]).includes(w))) && (+f.min === 0 || (+f.min === 1 ? r[3] : num(r[3]) >= +f.min))
        && (!f.dec || (r[2] && Math.floor(r[2] / 10) * 10 === +f.dec)) && (f.plat === "" || f.plat === undefined || (d.plats ? (r[9] || []).includes(+f.plat) : r[7] === [...new Set(d.list.map((x) => x[7]).filter(Boolean))].sort()[+f.plat])) && (!f.sys || (r[9] || []).includes(f.sys)) && (!f.type || (typeRows.get(f.type) || new Set()).has(r)) && (f.later !== "hide" || !r[10]) && (f.ra !== "yes" || r[11]));
      const by = { pop: (a, b) => b[8] - a[8], score: (a, b) => num(b[3]) - num(a[3]) || b[8] - a[8],
        new: (a, b) => (b[2] || 0) - (a[2] || 0) || b[8] - a[8], old: (a, b) => (a[2] || 9999) - (b[2] || 9999) || b[8] - a[8],
        az: (a, b) => a[1].localeCompare(b[1]) }[f.sort];
      list = list.slice().sort(by);
      const total = list.length;
      list = list.slice(0, shown);
      count.textContent = total > shown ? `${n(shown)} of ${n(total)} shown` : `${n(total)} shown`;
      more.hidden = total <= shown;
      rows.innerHTML = list.length ? list.map((r, i) => `<a class="row" href="#/game/${esc(r[0])}${kind === "platform" ? "/on/" + esc(s) : f.plat && d.plats ? "/on/" + esc(slug(d.plats[+f.plat])) : ""}" data-name="${esc(r[1])}"><span class="n">${i + 1}</span>${capsuleArt(r[5], pic(r[6]), r[1], "small")}
        <span class="nm">${esc(r[1])}<small>${esc([r[2], kind === "genre" ? (f.plat && d.plats ? d.plats[+f.plat] : r[7]) : (r[9] || []).join(", "), kind !== "genre" && r[10] ? "later release" : ""].filter(Boolean).join(" · "))}</small></span>
        <span class="v">${r[3] ? badge(r[3], r[4]) : ""}</span></a>`).join("") : `<p class="note">No games match these filters.</p>`;
    };
    let shown = 300;
    const more = document.createElement("button");
    more.type = "button"; more.className = "more-btn"; more.textContent = "Show 300 more";
    rows.after(more);
    more.addEventListener("click", () => { shown += 300; draw(); });
    const again = () => { shown = 300; draw(); };
    form.addEventListener("change", again);
    let typing;
    form.addEventListener("input", (e) => { if (e.target.name === "q") { clearTimeout(typing); typing = setTimeout(again, 150); } });
    form.addEventListener("submit", (e) => e.preventDefault());
    draw();
    if (kind === "platform") platAbout(d, s);
  }

  // ---------- Browse: picture tiles to start from, then one grid of games narrowed with filters ----------
  const PLAT_FAMS = [
    ["Nintendo", /^(Nintendo|Super Nintendo|Game Boy|Famicom|Virtual Boy)/], ["PlayStation", /PlayStation|Playstation|^Sony/],
    ["Xbox", /Xbox/], ["PC", /^(Windows|Apple Mac OS|Linux|MS-DOS|Web Browser|SteamOS|Windows 3\.x)$/], ["Sega", /^Sega/],
    ["Atari", /^Atari/], ["Arcade", /^Arcade|^SNK|Neo Geo/], ["Phones and tablets", /^(Apple iOS|Android|Windows Phone|Apple TV|Amazon Fire TV)/],
    ["Home computers", /^(Commodore|Amstrad|Sinclair|Acorn|BBC|Microsoft MSX|MSX|Apple II|Dragon|Oric|Tandy|Texas Instruments|Sharp|NEC PC|Fujitsu|Thomson|Enterprise|Camputers|Mattel Aquarius|Coleco Adam|Elektronika)/],
  ];
  const famOf = (p) => (PLAT_FAMS.find(([, re]) => re.test(p)) || ["Other"])[0];
  const BROWSE_PICKS = [["best", "Best of all time", "The highest critic scores"], ["gems", "Hidden gems", "Great scores, less well known"],
    ["new", "New this year", `Released in ${new Date().getFullYear()}`], ["ra", "RetroAchievements", "Games with achievement sets"]];
  const numScore = (t) => { const v = parseFloat(t); return isNaN(v) ? null : v <= 10 ? v * 10 : v; };
  async function browsePage(arg) {
    document.title = "Browse · LOLAS Game Sniffer";
    const d = await getJSON("data/browse.json");
    const st = Object.fromEntries(new URLSearchParams(arg || ""));
    const list = (k) => (st[k] || "").split(",").filter(Boolean).map(Number);
    const fams = {};
    d.plats.forEach((p, i) => (fams[famOf(p)] = fams[famOf(p)] || []).push(i));
    const pcount = new Array(d.plats.length).fill(0);
    // a game counts for a platform it came out on; a re-release there (a collection, a port of an older game) only
    // when "Include later releases" is ticked, so ticking Wii shows Wii games, not every old game sold again on it
    const reOn = (r, i) => (r[15] || []).includes(i);
    d.games.forEach((r) => { if (!(r[13] & 1)) r[9].forEach((i) => { if (st.re || !reOn(r, i)) pcount[i]++; }); });
    const famOrder = Object.keys(fams).sort((a, b) => fams[b].reduce((s, i) => s + pcount[i], 0) - fams[a].reduce((s, i) => s + pcount[i], 0));
    const tile = (g) => { const [st_, pc, nm] = g.art || [];
      const u = st_ ? steamImg(st_, "header.jpg") : pc ? igdbImg(pc, "screenshot_med") : "";
      return `<button type="button" class="bt-tile${st.g === g.id ? " on" : ""}" data-g="${esc(g.id)}">${u ? `<img src="${esc(u)}" alt="" loading="lazy">` : ""}
        <span class="bt-name">${esc(g.name)}</span><span class="bt-n">${n(g.games)} games</span></button>`; };
    const check = (k, v, label, cnt, on) => `<label class="bf-check"><input type="checkbox" data-k="${k}" value="${v}"${on ? " checked" : ""}><span>${esc(label)}</span>${cnt != null ? `<small>${n(cnt)}</small>` : ""}</label>`;
    const gsel = d.genres.find((g) => g.id === st.g);
    const decades = [2020, 2010, 2000, 1990, 1980, 1970];
    app.innerHTML = `<div class="stack browse-page">
      <div class="browse-head"><div><h1>Browse games</h1><p class="lk-lead">Start with a genre, or narrow the grid down with the filters: platform, sub-genre, theme, decade and score. The address changes as you go, so any view can be shared.</p></div></div>
      <section><div class="bt-grid">${d.genres.filter((g) => g.games).map(tile).join("")}</div>
        <div class="bt-picks">${BROWSE_PICKS.map(([k, t, sub_]) => `<button type="button" class="bt-pick${st.pick === k ? " on" : ""}" data-pick="${k}"><b>${esc(t)}</b><span>${esc(sub_)}</span></button>`).join("")}</div></section>
      <div class="browse-body">
        <details class="bf" open><summary>Filters</summary>
          <form class="bf-form">
            <label class="bf-find">Find <input type="search" name="q" value="${esc(st.q || "")}" placeholder="a game in these results" autocomplete="off"></label>
            ${gsel && gsel.subs.length ? `<details open><summary>${esc(gsel.name)} type</summary>${gsel.subs.map(([i, nm, c]) => check("s", i, nm, c, list("s").includes(i))).join("")}</details>` : ""}
            <details open><summary>Platform</summary>${famOrder.map((f) => `<details class="bf-fam"${fams[f].some((i) => list("p").includes(i)) ? " open" : ""}><summary>${esc(f)}</summary>
              ${fams[f].sort((a, b) => pcount[b] - pcount[a]).filter((i) => pcount[i]).map((i) => check("p", i, d.plats[i], pcount[i], list("p").includes(i))).join("")}</details>`).join("")}</details>
            <details${list("t").length ? " open" : ""}><summary>Theme</summary>${d.themes.map(([t, c], i) => c ? check("t", i, t, c, list("t").includes(i)) : "").join("")}</details>
            <details open><summary>Released</summary><select name="dec"><option value="">Any time</option>${decades.map((x) => `<option value="${x}"${String(x) === st.dec ? " selected" : ""}>${x}s</option>`).join("")}<option value="1960"${st.dec === "1960" ? " selected" : ""}>Before 1970</option></select></details>
            <details open><summary>Critic score</summary><select name="min"><option value="">Any</option>${[60, 75, 85, 90].map((x) => `<option value="${x}"${String(x) === st.min ? " selected" : ""}>${x}+</option>`).join("")}</select></details>
            <details${st.ra || st.adult || st.re ? " open" : ""}><summary>More</summary>
              <label class="bf-check"><input type="checkbox" name="re"${st.re ? " checked" : ""}><span>Include later releases on a platform (re-releases, collections, older games)</span></label>
              <label class="bf-check"><input type="checkbox" name="ra"${st.ra ? " checked" : ""}><span>Has RetroAchievements</span></label>
              <label class="bf-check"><input type="checkbox" name="adult"${st.adult ? " checked" : ""}><span>Show adult games</span></label></details>
          </form></details>
        <div class="browse-main">
          <div class="bf-bar"><div class="bf-chips"></div><label class="bf-sort">Sort <select name="sort">${[["pop", "Best known"], ["score", "Highest score"], ["new", "Newest"], ["old", "Oldest"], ["az", "Name A–Z"]].map(([v, t]) => `<option value="${v}"${(st.sort || "pop") === v ? " selected" : ""}>${t}</option>`).join("")}</select></label></div>
          <p class="note bf-count" aria-live="polite"></p>
          <div class="capsules browse-grid"></div>
          <button type="button" class="more-btn bf-more" hidden>Show more</button>
        </div></div>
      <p class="note">Genres come from Wikidata, folded into main genres and sub-genres here; themes are kept apart. The grid holds the ${n(d.games.length)} best-known games; each genre and platform page lists more.</p></div>`;
    const form = app.querySelector(".bf-form"), grid = app.querySelector(".browse-grid"), more = app.querySelector(".bf-more");
    const save = () => {
      const q = new URLSearchParams();
      if (st.g) q.set("g", st.g); if (st.pick) q.set("pick", st.pick);
      for (const k of ["s", "p", "t"]) { const v = [...form.querySelectorAll(`input[data-k="${k}"]:checked`)].map((x) => x.value); if (v.length) q.set(k, v.join(",")); }
      for (const k of ["q", "dec", "min"]) { const v = form.elements[k] && form.elements[k].value.trim(); if (v) q.set(k, v); }
      for (const k of ["ra", "adult", "re"]) if (form.elements[k].checked) q.set(k, "1");
      const so = app.querySelector('select[name="sort"]').value; if (so !== "pop") q.set("sort", so);
      history.replaceState(null, "", "#/browse/" + q.toString());
      return Object.fromEntries(q);
    };
    let shown = 48;
    // with platforms ticked, a card names the ticked platform(s) the game is on, not where it first came out
    const onWhat = (r, P, f) => {
      if (!P.length) return r[7];
      const hit = P.filter((x) => r[9].includes(x) && (f.re || !reOn(r, x)));
      if (!hit.length) return r[7];
      const names = hit.slice(0, 2).map((x) => SHORT.reduce((t, [re, to]) => t.replace(re, to), d.plats[x]) || d.plats[x]).join(", ");
      return hit.every((x) => reOn(r, x)) ? names + " (later release)" : names;
    };
    const draw = (reset) => {
      const f = save(); if (reset) shown = 48;
      const P = (f.p || "").split(",").filter(Boolean).map(Number), S = (f.s || "").split(",").filter(Boolean).map(Number), T = (f.t || "").split(",").filter(Boolean).map(Number);
      const gi = d.genres.findIndex((g) => g.id === f.g), year = new Date().getFullYear(), q = fold(f.q || ""), min = +f.min || 0, dec = +f.dec || 0;
      let rows = d.games.filter((r) => (f.adult || !(r[13] & 1)) && (gi < 0 || r[10].includes(gi)) && (!S.length || S.some((x) => r[11].includes(x)))
        && (!P.length || P.some((x) => r[9].includes(x) && (f.re || !reOn(r, x)))) && (!T.length || T.some((x) => r[12].includes(x)))
        && (!dec || (dec === 1960 ? r[2] && r[2] < 1970 : r[2] >= dec && r[2] < dec + 10)) && (!min || (numScore(r[3]) || 0) >= min)
        && (!f.ra || r[13] & 2) && (!q || fold(r[1]).includes(q))
        && (f.pick !== "new" || r[2] === year) && (f.pick !== "ra" || r[13] & 2) && (f.pick !== "best" && f.pick !== "gems" || numScore(r[3]) >= 85));
      const sort = f.sort || (f.pick === "best" || f.pick === "gems" ? "score" : "pop");
      if (f.pick === "gems") { const cut = d.games[Math.floor(d.games.length * 0.25)][8]; rows = rows.filter((r) => r[8] < cut); }
      // "Best known" on console filters uses fame every platform shares, so Steam reviews don't bury Mario under PC games
      const pcOnly = !P.length || P.some((x) => famOf(d.plats[x]) === "PC");
      const known = pcOnly ? 8 : 14;
      const by = { pop: (a, b) => (b[known] || 0) - (a[known] || 0), score: (a, b) => (numScore(b[3]) || 0) - (numScore(a[3]) || 0) || b[8] - a[8],
        new: (a, b) => (b[2] || 0) - (a[2] || 0) || b[8] - a[8], old: (a, b) => (a[2] || 9999) - (b[2] || 9999) || b[8] - a[8], az: (a, b) => a[1].localeCompare(b[1]) };
      rows.sort(by[sort] || by.pop);
      app.querySelector(".bf-count").textContent = `${n(rows.length)} game${rows.length === 1 ? "" : "s"}`;
      grid.innerHTML = rows.slice(0, shown).map((r) => `<a class="capsule" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}">${capsuleArt(r[5], pic(r[6]), r[1])}
        <div class="capsule-info"><b>${esc(r[1])}</b><span class="note">${esc([r[2], onWhat(r, P, f)].filter(Boolean).join(" · "))}</span>${r[3] ? `<span class="cap-score">${badge(r[3], r[4])}</span>` : ""}</div></a>`).join("")
        || `<p class="note">No games match all of these. Try removing a filter.</p>`;
      more.hidden = rows.length <= shown;
      // chips for what's chosen, each one removes itself
      const chips = [];
      if (f.g) chips.push(["g", "", d.genres[gi] ? d.genres[gi].name : f.g]);
      if (f.pick) chips.push(["pick", "", (BROWSE_PICKS.find((x) => x[0] === f.pick) || [, f.pick])[1]]);
      S.forEach((x) => chips.push(["s", x, d.subs[x]])); P.forEach((x) => chips.push(["p", x, d.plats[x]])); T.forEach((x) => chips.push(["t", x, d.themes[x][0]]));
      if (dec) chips.push(["dec", "", dec === 1960 ? "Before 1970" : dec + "s"]); if (min) chips.push(["min", "", min + "+ score"]);
      if (f.ra) chips.push(["ra", "", "RetroAchievements"]); if (f.q) chips.push(["q", "", `“${f.q}”`]);
      app.querySelector(".bf-chips").innerHTML = chips.map(([k, v, t]) => `<button type="button" class="bf-chip" data-k="${k}" data-v="${v}">${esc(t)} <span aria-hidden="true">×</span><span class="sr">remove</span></button>`).join("")
        + (chips.length > 1 ? `<button type="button" class="bf-clear">Clear all</button>` : "");
    };
    app.querySelectorAll(".bt-tile").forEach((b) => b.addEventListener("click", () => {
      st.g = st.g === b.dataset.g ? "" : b.dataset.g; const q = new URLSearchParams(save()); q.delete("s");
      if (st.g) q.set("g", st.g); else q.delete("g"); location.hash = "#/browse/" + q.toString(); }));
    app.querySelectorAll(".bt-pick").forEach((b) => b.addEventListener("click", () => {
      const q = new URLSearchParams(save()); if (q.get("pick") === b.dataset.pick) q.delete("pick"); else q.set("pick", b.dataset.pick);
      q.delete("sort"); st.pick = q.get("pick") || ""; history.replaceState(null, "", "#/browse/" + q.toString());
      app.querySelectorAll(".bt-pick").forEach((x) => x.classList.toggle("on", x.dataset.pick === st.pick)); draw(true); }));
    form.addEventListener("input", () => draw(true));
    form.addEventListener("change", (e) => {
      // the later-releases box changes the platform counts too, so it redraws the whole page
      if (e.target && e.target.name === "re") { browsePage(new URLSearchParams(save()).toString()); return; }
      draw(true);
    });
    form.addEventListener("submit", (e) => e.preventDefault());
    app.querySelector('select[name="sort"]').addEventListener("change", () => draw(true));
    more.addEventListener("click", () => { shown += 48; draw(false); });
    app.querySelector(".bf-chips").addEventListener("click", (e) => {
      const c = e.target.closest(".bf-chip"), all = e.target.closest(".bf-clear");
      if (all) { location.hash = "#/browse/"; return; }
      if (!c) return;
      const k = c.dataset.k, v = c.dataset.v;
      if (k === "g" || k === "pick") { const q = new URLSearchParams(save()); q.delete(k); if (k === "g") q.delete("s"); location.hash = "#/browse/" + q.toString(); return; }
      if (["s", "p", "t"].includes(k)) { const i = form.querySelector(`input[data-k="${k}"][value="${v}"]`); if (i) i.checked = false; }
      else if (k === "ra") form.elements.ra.checked = false; else if (form.elements[k]) form.elements[k].value = "";
      draw(true); });
    if (window.matchMedia("(max-width: 860px)").matches) app.querySelector(".bf").open = false;
    draw(true);
  }

  // When each automatic job last finished well (data/status.json, written by the site build)
  async function jobStatus() {
    const el = document.getElementById("job-status");
    const d = await getJSON("data/status.json").catch(() => null);
    if (!el || !d || !(d.jobs || []).length) return;
    const ago = (t) => { const m = Math.round((Date.now() - Date.parse(t)) / 6e4); return m < 90 ? `${m} min ago` : m < 2880 ? `${Math.round(m / 60)} hours ago` : `${Math.round(m / 1440)} days ago`; };
    el.hidden = false;
    const sample = d.latest_sample ? Date.parse(d.latest_sample.replace(/Z$/, ":00Z").replace(/:00:00Z$/, ":00Z")) : NaN;
    el.innerHTML = `<div class="label" style="margin-bottom:8px">Behind the scenes · status</div><div class="job-list">${d.jobs.map(([label, ok, status, concl, hours]) => {
      if (/^Player counts/.test(label) && !isNaN(sample)) {      // samples arrive hourly, whatever the keeper's run length
        const fresh = Date.now() - sample < 2.5 * 36e5;
        return `<div class="job ${fresh ? "ok" : "late"}"><b>${esc(label)}</b><span>${fresh ? "OK" : "Late"} · latest sample ${esc(ago(new Date(sample).toISOString()))}</span></div>`;
      }
      const fresh = ok && (Date.now() - Date.parse(ok)) < hours * 36e5;
      const state = status && status !== "completed" ? "Running now" : !ok ? "Not run yet" : fresh ? "OK" : "Late";
      return `<div class="job ${fresh || state === "Running now" ? "ok" : "late"}"><b>${esc(label)}</b><span>${esc(state)}${ok ? " · last good run " + esc(ago(ok)) : ""}</span></div>`; }).join("")}</div>
      <p class="note" style="margin:8px 0 0">Updated each time the site rebuilds (about every hour).</p>`;
  }
  async function aboutPage() {
    document.title = "About · LOLAS Game Sniffer";
    const d = await getJSON("data/home.json");
    setTimeout(jobStatus, 0);
    const ext = (u, t) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${t}</a>`;
    const stat = (v, label) => v ? `<div class="ab-stat"><b>${v}</b><span>${label}</span></div>` : "";
    const feat = (href, title, text) => `<a class="ab-feat" href="${href}"><b>${title}</b><span>${text}</span></a>`;
    const CREDITS = [
      ["Game details", [["https://www.wikidata.org/", "Wikidata", "the facts behind every game page (CC0)"],
        ["https://www.igdb.com/", "IGDB", "game details, pictures and play times · Powered by IGDB"],
        ["https://gamesdb.launchbox-app.com/", "LaunchBox Games Database", "LaunchBox links and console facts"],
        ["https://en.wikipedia.org/", "Wikipedia", "game summaries, review scores and console facts (CC BY-SA)"]]],
      ["Scores", [["https://opencritic.com/", "OpenCritic", "critic scores"], ["https://www.igdb.com/", "IGDB", "critic scores"],
        ["https://store.steampowered.com/", "Steam", "player reviews"]]],
      ["Players and prices", [["https://store.steampowered.com/", "Steam", "player numbers, prices and store details · Data provided by Steam, not affiliated with Valve"],
        ["https://steamspy.com/", "SteamSpy", "owner and play time estimates"],
        ["https://www.cheapshark.com/", "CheapShark", "PC prices and deals"], ["https://gg.deals/", "GG.deals", "lowest prices"],
        ["https://www.protondb.com/", "ProtonDB", "how well games run on Linux and Steam Deck"]]],
      ["Pictures and trailers", [["https://github.com/libretro-thumbnails/libretro-thumbnails", "libretro-thumbnails", "box art for older games"],
        ["https://apps.apple.com/", "App Store", "icons for App Store games"], ["https://www.youtube.com/", "YouTube", "trailers"],
        ["https://returnyoutubedislike.com", "Return YouTube Dislike", "trailer reactions"]]],
      ["Playing today", [["https://retroachievements.org/", "RetroAchievements", "achievements for classic games"],
        ["https://github.com/SubmitGame/awesome-decomp-games", "awesome-decomp-games", "fan-made PC ports"], ["https://decompbuddy.com", "Decomp Buddy", "fan-made PC ports"],
        ["", "RPCS3, PCSX2, Xenia, shadPS4, Vita3K, Azahar and xemu", "emulator compatibility lists"]]],
      ["ROM, disc and arcade lookup", [["https://github.com/libretro/libretro-database", "libretro-database", "with No-Intro, Redump, TOSEC and GameTDB (MIT)"],
        ["https://www.mamedev.org/", "MAME", "arcade games (GPL)"], ["https://teknoparrot.com/en/Compatibility", "TeknoParrot", "the arcade hardware each game ran on"]]],
    ];
    const credits = CREDITS.map(([group, rows]) => `<div class="cred-group"><h3>${group}</h3>${rows.map(([u, name, what]) =>
      `<div class="cred-item"><b>${u ? ext(u, name) : name}</b><span>${what}</span></div>`).join("")}</div>`).join("");
    const DATA = [
      [ext("https://github.com/SimplyAustinYT/lolas-database/releases/download/db-latest/lolas-db.jsonl.gz", "lolas-db.jsonl.gz"), "the whole database, one game per line, rebuilt every week · fields explained in " + ext("https://github.com/SimplyAustinYT/lolas-database/blob/main/FORMAT.md", "FORMAT.md")],
      ["<code>data/crc/&lt;2&gt;.json</code>", "find a game from a ROM's CRC32 checksum"],
      ["<code>data/serial/&lt;1&gt;.json</code>", "find a game from a disc or cartridge serial (SLUS20946, no dash)"],
      ["<code>data/mame/&lt;1&gt;.json</code>", "find an arcade game from its MAME set name (sf2 → Street Fighter II)"],
      ["<code>data/platform_ids.json</code>", "every platform with its names and ids in LaunchBox, IGDB, ScreenScraper, TheGamesDB, libretro, EmulationStation and Playnite"],
      ["<code>data/tools.json</code>", "emulators and frontends, and the platforms they play"],
    ];
    app.innerHTML = `<div class="stack about-page">
      <section class="ab-hero panel">
        <div class="ab-hero-text">
          <p class="ab-kicker">About</p>
          <h1>LOLAS Game Sniffer</h1>
          <p class="ab-lead">A free, open guide to video games, from the first computer games of the 1940s to the ones coming out next year.</p>
          <p>Look up any game to see where it came out, what critics and players made of it, how many people are playing it right now, where it's cheapest, which subscriptions include it, and how to play it today. Browse every console, handheld and computer, see what's trending, and identify a ROM or disc from its checksum or serial.</p>
          <p>It's named after Lola, a dog with a nose for finding things. The site is the home of the LOLAS database, made for the LOLAS theme for LaunchBox and Big Box, and the data is free for any frontend, theme or tool to use.</p>
        </div>
        <div class="ab-stats">${stat(n(d.games), "games")}${stat(d.platformCount && n(d.platformCount), "platforms")}${stat(d.tracked && n(d.tracked), "Steam games followed")}${stat(d.withArt && n(d.withArt), "games with pictures")}</div>
      </section>
      <section class="panel"><h2>What you can do here</h2><div class="ab-feats">
        ${feat("#/browse", "Find any game", "Every game by platform, genre, year and score.")}
        ${feat("#/", "See what's played", "Most played and trending games, with player history for each.")}
        ${feat("#/subscriptions", "Compare subscriptions", "What Game Pass, PlayStation Plus and others include, and what they cost.")}
        ${feat("#/platforms", "Explore platforms", "Every console, handheld and computer, with its best-known games.")}
        ${feat("#/emulators", "Play it today", "The easiest ways to play older games on today's hardware.")}
        ${feat("#/lookup", "Identify a ROM or disc", "Name a game from its checksum or serial.")}
        ${feat("#/upcoming", "Coming soon", "Release dates and the games people are excited for.")}
        ${feat("#/ports", "Fan-made PC ports", "Classic games rebuilt to run natively on PC.")}
      </div></section>
      <section class="panel ab-promise"><h2>Free, open and private</h2><div class="ab-points">
        <div><b>Free to use</b><span>No sign-up, no keys, no adverts. The full database can be downloaded below.</span></div>
        <div><b>Nothing about you</b><span>The database holds nothing about anyone's games, collection or computer. Matching a library happens only on that person's own PC.</span></div>
        <div><b>Pictures stay with their owners</b><span>Nothing is copied: every picture is shown from its own site and belongs to its publisher.</span></div>
        <div><b>Player history, one game at a time</b><span>Each game's history is free to view on its page. Copying or republishing it in bulk isn't allowed (${ext("https://github.com/SimplyAustinYT/lolas-database/blob/main/NOTICE.md#using-the-data", "terms")}).</span></div>
      </div></section>
      <div class="panel" id="job-status" hidden></div>
      ${d.progress ? ((p) => {
        const row = (label, done, total) => `<div class="prog"><div class="prog-head"><b>${label}</b><span>${n(done)} of ${n(total)} · ${Math.floor(100 * done / Math.max(1, total))}%</span></div>
          <div class="bar"><i style="width:${Math.min(100, 100 * done / Math.max(1, total)).toFixed(1)}%"></i></div></div>`;
        return `<section class="panel" id="progress"><h2>How complete the database is</h2>${sub("How much of Steam's catalogue the database covers so far. It keeps growing as new games come out.")}
          <div class="ab-progress">${row("Player numbers", p.players, p.apps)}${row("Store details and pictures", p.store_done, p.apps)}</div></section>`; })(d.progress) : ""}
      <section class="panel" id="use-the-data"><h2>Use the data in your frontend, theme or tool</h2>
        ${sub("Everything here is free to use. Please keep a copy rather than asking again for every game, and credit the sources below.")}
        <div class="data-list">${DATA.map(([k, v]) => `<div class="data-item"><div class="data-k">${k}</div><div class="data-v">${v}</div></div>`).join("")}</div>
        <p class="note">Games carry their IGDB, Steam, MobyGames, Giant Bomb, GameFAQs, HowLongToBeat and other ids, and platforms carry the names EmulationStation, Batocera, RetroPie and Playnite give them, so the data joins to almost any library. The <a href="#/lookup">ROM lookup</a> page shows the lookup files at work.</p>
      </section>
      <section class="panel" id="credits"><h2>Sources and credits</h2>
        ${sub("Thank you to everyone behind these projects. Each is used within its own licence and terms.")}
        <div class="cred-grid">${credits}</div>
        <p class="note">Full credits and licences: ${ext("https://github.com/SimplyAustinYT/lolas-database/blob/main/CREDITS.md", "CREDITS.md")}.</p>
      </section></div>`;
  }

  let homeData = null;
  getJSON("data/home.json").then((d) => { homeData = d; document.getElementById("built").textContent = "database built " + builtDate(d.built); })
    .catch(() => {}).finally(route);
})();
