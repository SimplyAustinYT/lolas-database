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
  // An art box: tries each picture in turn, then shows the game's name on a styled panel.
  function art(urls, name, cls) {
    const list = urls.filter(Boolean);
    const data = esc(JSON.stringify(list.slice(1)));
    const first = list[0] ? `<img src="${esc(list[0])}" alt="" loading="lazy" decoding="async" data-next="${data}">` : "";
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
    else if (t.closest(".art")) next(t);
  }, true);
  const LOLAS = {
    next(img) {
      let rest = [];
      try { rest = JSON.parse(img.dataset.next || "[]"); } catch (e) { rest = []; }
      if (rest.length) { img.dataset.next = JSON.stringify(rest.slice(1)); img.src = rest[0]; return; }
      const box = img.parentNode; const name = box.closest("[data-name]");
      img.remove(); box.insertAdjacentHTML("beforeend", panel(name ? name.dataset.name : ""));
    },
  };
  const next = LOLAS.next;
  const capsuleArt = (appid, igdb, name, cls) => art([
    appid && steamImg(appid, "header.jpg"),
    igdb && igdb.artwork && igdbImg(igdb.artwork, "screenshot_med"),
    igdb && igdb.screenshot && igdbImg(igdb.screenshot, "screenshot_med"),
  ], name, cls);

  const pic = (id) => (id ? { artwork: id } : null);

  // ---------- header: nav, search box with suggestions ----------
  function setNav(which) {
    document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === which));
  }
  const form = document.getElementById("search-form"), box = document.getElementById("q"), sug = document.getElementById("suggest");
  let sugItems = [], sugOn = -1, sugTimer = 0;
  form.addEventListener("submit", (e) => { e.preventDefault(); const q = box.value.trim(); if (q) { hideSug(); location.hash = "#/search/" + enc(q); } });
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
  async function route() {
    const h = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
    const [page, ...rest] = h.split("/");
    const arg = rest.join("/");
    window.scrollTo(0, 0);
    try {
      if (page !== "search") box.value = "";
      hideSug();
      if (page === "game" && arg) { setNav(""); await gamePage(arg); }
      else if (page === "search") { setNav(""); await searchPage(arg); }
      else if (page === "platforms") { setNav("platforms"); await platformsPage(); }
      else if (page === "platform" && arg) {
        setNav("platforms");
        try { await listPage("platform", arg); }
        catch (e) {     // an old platform link: the platform list renamed its page
          const moved = await getJSON("data/platform_moved.json").catch(() => ({}));
          if (moved[arg]) { location.replace("#/platform/" + enc(moved[arg])); return; }
          throw e;
        }
      }
      else if (page === "genre" && arg) { setNav("browse"); await listPage("genre", arg); }
      else if (page === "browse") { setNav("browse"); await browsePage(); }
      else if (page === "about") { setNav("about"); await aboutPage(); }
      else if (page === "lookup") { setNav("lookup"); lookupPage(arg); }
      else if (page === "tools") { setNav("tools"); await toolsPage(arg); }
      else { setNav("home"); await homePage(); }
    } catch (e) {
      const gone = /^404\b/.test(e.message || "");
      app.innerHTML = gone
        ? `<div class="empty"><h1>Lola couldn't sniff that out</h1><p>This page isn't in the database (any more). Try the search box, or:</p><p><a href="#/">Home</a> · <a href="#/platforms">All platforms</a> · <a href="#/browse">Browse</a> · <a href="#/" data-random>a random game</a></p></div>`
        : `<div class="empty"><h1>Something went wrong</h1><p>${esc(e.message)}</p><p><a href="#/">Back to the home page</a></p></div>`;
    }
  }
  window.addEventListener("hashchange", route);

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
    const playRow = (t, i, extra) => `<a class="row" href="#/game/${esc(t[0])}" data-name="${esc(t[1])}"><span class="n">${i + 1}</span>
        ${capsuleArt(t[2], pic(PICS[t[2]]), t[1], "small")}<span class="nm">${esc(t[1])}</span><span class="v">${extra}</span></a>`;
    const listRow = (r, i) => `<a class="row" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}"><span class="n">${i + 1}</span>
        ${capsuleArt(r[5], pic(r[6]), r[1], "small")}<span class="nm">${esc(r[1])}<small>${esc([r[2], r[7]].filter(Boolean).join(" · "))}</small></span><span class="v">${r[3] ? badge(r[3], r[4]) : ""}</span></a>`;
    const charts = [
      ["Top 100 played", top.slice(10).map((t, i) => playRow(t, i + 10, n(t[3]))).join(""), `Numbers 11 to 100 (the top 10 are above). Steam's own player counts, sampled ${at}.`],
      ["Trending", tr.up.length ? tr.up.map((t, i) => playRow(t, i, `${n(t[3])} ${pct(t[4])}`)).join("") : "", "Players now against the same time yesterday, games with 2,000+ players."],
      ["Falling", tr.down.length ? tr.down.map((t, i) => playRow(t, i, `${n(t[3])} ${pct(t[4])}`)).join("") : "", "Biggest drops against the same time yesterday."],
      ["New on Steam", (d.newOnSteam || []).map((t, i) => playRow(t, i, t[3] ? `${n(t[3])} playing` : "")).join(""), "From Steam's new-release and coming-soon lists, busiest first."],
      ["Top rated", (d.topRated || []).map(listRow).join(""), "The highest critic scores among well-known games."],
    ].filter((c) => c[1]);
    app.innerHTML = `<div class="stack">
      <div><h1>The database at a glance</h1><p class="note" style="font-size:14px;margin:6px 0 0">Built every week from open sources. Last built ${esc(builtDate(d.built))}.</p></div>
      <section class="stats">
        ${stat("Games", n(d.games), "with names, platforms and links")}
        ${stat("Critic score cards", n(d.cards), "games LOLAS can show a score for")}
        ${stat("Linked to LaunchBox", n(d.launchbox), "LaunchBox games matched directly")}
        ${stat("Steam games", n(d.steamGames), `player counts sampled hourly`)}
      </section>
      ${d.steamTotal ? `<section class="panel" id="steam-total"></section>` : ""}
      <section class="random-cta"><button type="button" class="sniff" data-random><span aria-hidden="true">🐾</span> Sniff out a random game</button><span class="note">Lola picks one of the 3,000 best-known games for you.</span></section>
      ${f ? `<section><h2>Top 10 most played on Steam right now</h2>${sub(`Ranked by how many people were in each game at the last hourly check (${at}), using Steam's own player count. Number 1 shows its last 48 hours.`)}
        <a class="feature" href="#/game/${esc(f[0])}" data-name="${esc(f[1])}">
          ${art([steamImg(f[2], "capsule_616x353.jpg"), steamImg(f[2], "header.jpg")], f[1])}
          <div class="feature-info"><span class="label">#1 most played · checked ${esc(at)}</span><span class="name">${esc(f[1])}</span>
          <span class="big-count">${n(f[3])}</span><span class="note" style="font-size:14px">playing now</span>
          ${(d.featureHourly || []).length >= 2 ? `<div class="spark" aria-hidden="true"></div><span class="note spark-note"></span>` : ""}</div>
        </a></section>` : ""}
      ${top.length > 1 ? `<section class="capsules top10" aria-label="Most played, numbers 2 to 10">${top.slice(1, 10).map((t, i) => `
        <a class="capsule" href="#/game/${esc(t[0])}" data-name="${esc(t[1])}">
          <div style="position:relative">${capsuleArt(t[2], pic(PICS[t[2]]), t[1])}<span class="rank">#${i + 2}</span></div>
          <div class="capsule-info"><b>${esc(t[1])}</b><span>${n(t[3])} playing</span></div></a>`).join("")}</section>` : ""}
      <section class="panel charts"><div class="charts-head"><div><h2 style="margin:0">Steam charts</h2>${sub("Live from Steam, updated every hour. Pick a chart; each one says how it is worked out underneath.")}</div>
        <div class="tabs" role="tablist" aria-label="Charts">${charts.map((c, i) => `<button type="button" role="tab" data-c="${i}" class="${i ? "" : "on"}" aria-selected="${i ? "false" : "true"}">${esc(c[0])}</button>`).join("")}</div></div>
        <div class="chart-body"></div></section>
      ${((o) => o && o.length ? `<section><h2>On this day</h2>${sub("Well-known games first released on today's date in years gone by.")}<div class="capsules small-caps">${o.map((x) => `
          <a class="capsule" href="#/game/${esc(x[0])}" data-name="${esc(x[1])}">${capsuleArt(x[3], pic(x[4]), x[1])}
          <div class="capsule-info"><b>${esc(x[1])}</b><span class="note">${esc(x[5])}</span></div></a>`).join("")}</div></section>` : "")((d.onThisDay || {})[`${String(new Date().getMonth() + 1).padStart(2, "0")}-${String(new Date().getDate()).padStart(2, "0")}`])}
      ${(d.birthdays || []).length ? `<section><h2>Big birthdays this year</h2>${sub("Well-known games that came out 10, 20, 25, 30 and 40 years ago. Only release years are known, so these are for the whole year.")}
        ${d.birthdays.map(([age, yr, items]) => `<div class="bday"><div class="bday-age"><b>${age}</b><span>years old<br>(${esc(yr)})</span></div><div class="capsules small-caps">${items.map((x) => `
          <a class="capsule" href="#/game/${esc(x[0])}" data-name="${esc(x[1])}">${capsuleArt(x[3], pic(x[4]), x[1])}
          <div class="capsule-info"><b>${esc(x[1])}</b></div></a>`).join("")}</div></div>`).join("")}</section>` : ""}
      <section class="grid2">
        <div class="panel"><h2>Where the score card comes from</h2>${sub("Each game shows one critic score. This counts how many games get theirs from each review site.")}<div class="bars">
          ${d.cardSources.map((s) => `<div><div class="bar-top"><span>${srcName[s[0]]}</span><b>${n(s[1])}</b></div>
            <div class="bar"><i style="width:${(100 * s[1] / maxSrc).toFixed(1)}%;background:${srcColour[s[0]]}"></i></div></div>`).join("")}
          <p class="note" style="margin:4px 0 0">Each game shows one score, in this order: Metacritic first, the others only when Metacritic has none.</p></div></div>
        <div class="panel"><h2>Biggest platforms by number of games</h2>${sub("How many games in this database are on each platform. A game on several platforms counts once on each.")}<table class="list"><thead><tr><th>Platform</th><th>Games</th></tr></thead><tbody>
          ${d.platforms.map((p) => `<tr><td><a href="#/platform/${esc(p.slug)}">${esc(p.name)}</a></td><td>${n(p.games)}</td></tr>`).join("")}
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
  function wireCharts(charts) {
    const body = app.querySelector(".chart-body");
    if (!body) return;
    const show = (i) => {
      body.innerHTML = `<div class="rows">${charts[i][1]}</div><p class="note" style="margin:10px 0 0">${esc(charts[i][2])}</p>`;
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
  async function toolsPage(plat) {
    document.title = "Emulators and frontends · LOLAS Game Sniffer";
    const d = await getJSON("data/tools.json");
    const plats = [...new Map(d.emulators.flatMap((e) => e.systems)).entries()].sort((a, b) => a[1].localeCompare(b[1]));
    const card = (e) => `<div class="tool" id="t-${esc(e.id)}"><div class="tool-head"><b>${esc(e.name)}</b>${e.licence ? `<span class="note">${esc(e.licence)}</span>` : ""}</div>
      <p>${esc(e.about || "")}</p>
      ${e.systems && e.systems.length ? `<div class="chips">${e.systems.slice(0, 14).map(([sp, nm]) => `<a class="chip" href="#/platform/${esc(slug(nm))}">${esc(nm)}</a>`).join("")}${e.systems.length > 14 ? `<span class="chip">+${e.systems.length - 14} more</span>` : ""}</div>` : ""}
      ${e.lolas ? `<p class="note" style="margin:0">With LOLAS: ${esc(e.lolas)}</p>` : ""}
      ${e.compat ? `<p class="note" style="margin:0">Its compatibility ratings show on each game's page.</p>` : ""}
      <p class="note" style="margin:0">${esc((e.os || []).join(" · "))}</p>
      <div class="chips">${[["Website", e.url], ["Source code", e.source]].filter((l) => safeUrl(l[1])).map((l) => `<a class="linkbtn" href="${esc(l[1])}" target="_blank" rel="noopener noreferrer">${l[0]}</a>`).join("")}</div></div>`;
    app.innerHTML = `<div class="stack"><div><h1>Emulators and frontends</h1>
      ${sub("Everything you need to play the games in this database, in one place. Emulators run the games; frontends gather your whole collection into one place to browse and launch; tools help sort and scrape. Pick a platform to see what plays it. Only official sites are linked, and no games or BIOS files are offered.")}</div>
      <div class="filters"><label>Platform <select id="tool-plat"><option value="">All platforms</option>${plats.map(([sp, nm]) => `<option value="${esc(sp)}">${esc(nm)}</option>`).join("")}</select></label></div>
      <section><h2>Emulators</h2>${sub("Programs that act like the original console or computer, so its games run on your device.")}<p class="panel" id="best-note" hidden style="margin:0 0 12px"></p><div class="tools" id="emus"></div></section>
      <section><h2>Frontends and tools</h2>${sub("Frontends show your games from every system in one place; tools tidy, check and scrape a collection. Where LOLAS data works with one, it says how.")}<div class="tools">${d.frontends.map(card).join("")}</div></section></div>`;
    const sel = app.querySelector("#tool-plat");
    const draw = () => {
      const v = sel.value, best = v && (d.best || {})[v];
      const list = d.emulators.filter((e) => !v || e.systems.some(([sp]) => sp === v))
        .sort((a, b) => (best ? (b.id === best[0]) - (a.id === best[0]) : 0));
      const bestNote = app.querySelector("#best-note");
      bestNote.innerHTML = best ? `<b>Best way to play:</b> ${esc(best[1])}, the emulator most guides recommend first for this platform today. It's shown first below; the others are good too.` : "";
      bestNote.hidden = !best;
      app.querySelector("#emus").innerHTML = list.map(card).join("") || `<p class="note">No emulator listed for this platform yet.</p>`;
    };
    sel.addEventListener("change", draw);
    if (plat) sel.value = plat;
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
  function lookupPage(arg) {
    document.title = "ROM lookup · LOLAS Game Sniffer";
    app.innerHTML = `<div class="stack"><div><h1>Sniff out a game from its file</h1>
      ${sub("Pick a game file (a ROM, or a .zip of one) and Lola works out its checksum and finds the game. The file stays on your computer: nothing is uploaded. You can also type a CRC32 checksum, a disc or cartridge serial number (like SLUS-20946) or an arcade game's MAME set name (like sf2).")}</div>
      <div class="panel lookup">
        <label class="drop"><input type="file" id="lk-file" multiple><span><b>Choose game files</b> or drop them here</span></label>
        <form id="lk-form" class="lk-form"><input id="lk-code" placeholder="CRC32, serial or MAME set, e.g. 3337EC46, SLUS-20946, sf2" autocomplete="off" value="${esc(arg || "")}"><button type="submit">Find</button></form>
        <div id="lk-out" class="rows"></div>
        <p class="note">Works for cartridge games and single-file images whose checksums No-Intro or Redump list. For CD and DVD games the serial number is usually the surest way; arcade games are found by their MAME file name (sf2.zip). For frontends and tools: the same answers are plain files, <code>data/crc/&lt;first two characters&gt;.json</code>, <code>data/serial/&lt;first character&gt;.json</code> and <code>data/mame/&lt;first character&gt;.json</code>, described on the About page.</p>
      </div></div>`;
    const out = app.querySelector("#lk-out");
    const show = (label, hit) => {
      const row = document.createElement("div"); row.className = "row lk-row";
      row.innerHTML = hit ? `<span class="nm"><a href="#/game/${esc(hit[2][0])}">${esc(hit[2][1])}</a><small>${esc((hit[2][2] || []).join(", "))}</small></span><span class="v note">${esc(label)} · ${({ crc: "checksum", serial: "serial", mame: "MAME set" })[hit[0]]} ${esc(hit[1])}</span>`
                          : `<span class="nm">${esc(label)}</span><span class="v note">not found</span>`;
      out.prepend(row);
    };
    app.querySelector("#lk-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const v = app.querySelector("#lk-code").value.trim();
      if (v) show(v, await findCode(v));
    });
    const handle = async (files) => {
      for (const f of files) {
        const status = document.createElement("p"); status.className = "note"; status.textContent = `Sniffing ${f.name}…`; out.prepend(status);
        try {
          // an arcade set is known by its file name (sf2.zip): try that first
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
    const drop = app.querySelector(".drop");
    drop.addEventListener("dragover", (ev) => { ev.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (ev) => { ev.preventDefault(); drop.classList.remove("over"); handle([...ev.dataTransfer.files]); });
    if (arg) app.querySelector("#lk-form").requestSubmit();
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
  function ttbPanel(t, hltb) {
    if (!t) return "";
    const rows = [["beat", "Time to beat", "the main story"], ["complete", "Time to complete", "main story and extras"],
                  ["master", "Time to master", "everything, 100%"]].filter((r) => t[r[0]]);
    if (!rows.length) return "";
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

  // ---- Recompilation banner: the LOLAS Recomp plugin's banner, as the LaunchBox theme shows it on game details.
  // Same rules: a project with a published release = "RECOMPILATION AVAILABLE" (blue); one still in development =
  // "RECOMPILATION IN DEVELOPMENT" (quiet slate, dimmed art). The whole strip opens the project's own page (its
  // release page when there is one). The site only links: it never downloads, installs or vouches for anything.
  const RECOMP_FEED = "https://github.com/SubmitGame/awesome-decomp-games";
  function recompBanner(list, artUrl) {
    const items = (list || []).filter((e) => safeUrl(e.release_url || e.url));
    if (!items.length) return "";
    const live = items.filter((e) => e.release), top = live[0] || items[0], indev = !live.length;
    const count = indev ? items.length : live.length;
    const title = indev ? (count > 1 ? `${count} RECOMPILATIONS IN DEVELOPMENT` : "RECOMPILATION IN DEVELOPMENT")
                        : (count > 1 ? `${count} RECOMPILATIONS AVAILABLE` : "RECOMPILATION AVAILABLE");
    const main = indev ? `${top.name}  ·  no Windows release yet` : `Play ${top.name} natively on PC`;
    const tag = indev ? "VIEW PROJECT" : "VIEW RELEASE";
    const href = top.release_url || top.url;
    const more = items.length > 1 ? `<details class="recomp-more"><summary>All ${items.length} projects</summary><ul>${items.map((e) =>
      `<li><a href="${esc(e.release_url || e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.name)}</a>
       <span class="note">${e.release ? `release ${esc(e.release)}${e.release_date ? ` · ${esc(e.release_date)}` : ""}` : "in development, no release yet"}${e.repo ? ` · ${esc(e.repo)}` : ""}</span></li>`).join("")}</ul></details>` : "";
    return `<section class="recomp-wrap" id="recomp">
      <a class="recomp ${indev ? "indev" : "avail"}" href="${esc(href)}" target="_blank" rel="noopener noreferrer" title="${esc(top.repo || top.name)}${top.release ? " · " + esc(top.release) : ""}">
        <span class="rc-tex" aria-hidden="true"></span>
        ${artUrl ? `<span class="rc-art" aria-hidden="true"><img src="${esc(artUrl)}" alt="" loading="lazy"></span>` : ""}
        <span class="rc-fade" aria-hidden="true"></span>
        <span class="rc-text"><span class="rc-title">${esc(title)}</span><span class="rc-main">${esc(main)}</span></span>
        <span class="rc-tag">${tag}<svg viewBox="0 0 8 12" width="7" height="10" aria-hidden="true"><path d="M1.5 1l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg></span>
        <span class="rc-glow" aria-hidden="true"></span>
      </a>
      <p class="note recomp-note">Found via <a href="${RECOMP_FEED}" target="_blank" rel="noopener noreferrer">awesome-decomp-games</a>, the same list the LOLAS Recomp plugin reads. LOLAS only links to these projects: it doesn't host, test or vouch for them, and you need your own copy of the game.</p>
      ${more}
    </section>`;
  }
  async function gamePage(q) {
    const g = await loadGame(q);
    if (!g) { app.innerHTML = `<div class="empty"><h1>Lola couldn't sniff out that game</h1><p>It isn't in the database (any more). <a href="#/">Back to the home page</a></p></div>`; return; }
    document.title = g.name + " · LOLAS Game Sniffer";
    if (g.steam && g.steamHeader) HDR[g.steam] = g.steamHeader;
    const ig = g.igdb || {};
    const shots = [];
    if (ig.screenshot) shots.push([igdbImg(ig.screenshot, "1080p"), igdbImg(ig.screenshot, "screenshot_med")]);
    if (ig.artwork) shots.push([igdbImg(ig.artwork, "1080p"), igdbImg(ig.artwork, "screenshot_med")]);
    if (g.steam) shots.push([steamImg(g.steam, "library_hero.jpg"), steamImg(g.steam, "library_hero.jpg")]);
    if (g.steam) shots.push([steamImg(g.steam, "capsule_616x353.jpg"), steamImg(g.steam, "capsule_616x353.jpg")]);
    const side = [g.steam && steamImg(g.steam, "header.jpg"), ig.cover && igdbImg(ig.cover, "cover_big")];
    const plat = g.platforms || [];
    const genre = (g.genres || [])[0];
    const bg = [g.steam && steamImg(g.steam, "library_hero.jpg"), ig.artwork && igdbImg(ig.artwork, "1080p"), ig.screenshot && igdbImg(ig.screenshot, "1080p")].filter(Boolean);
    app.innerHTML = `${bg.length ? `<div class="backdrop" aria-hidden="true"><img src="${esc(bg[0])}" alt="" data-next="${esc(JSON.stringify(bg.slice(1)))}" class="bd"></div>` : ""}<div class="stack game" data-name="${esc(g.name)}">
      <div style="display:flex;flex-direction:column;gap:6px">
        <div class="crumbs"><a href="#/platforms">All Games</a>${plat[0] ? ` › <a href="#/platform/${esc(slug(plat[0]))}">${esc(plat[0])}</a>` : ""}${genre ? ` › ${esc(genre)}` : ""} › ${esc(g.name)}</div>
        <h1>${esc(g.name)}</h1>
      </div>
      <section class="hero">
        <div class="media">
          ${art(shots.length ? [shots[0][0]].concat(shots.slice(1).map((s) => s[0])) : [], g.name, "main")}
          ${shots.length > 1 ? `<div class="thumbs" role="group" aria-label="Pictures">${shots.map((s, i) => `<button type="button" class="${i ? "" : "on"}" data-big="${esc(s[0])}" aria-label="Picture ${i + 1}">${art([s[1]], g.name, "small")}</button>`).join("")}</div>` : ""}
        </div>
        <div class="facts">
          ${art(side, g.name, ig.cover && !g.steam ? "contain" : "")}
          ${g.aka && g.aka.length ? `<p class="note" style="margin:0">Also known as ${esc(g.aka.slice(0, 4).join(", "))}</p>` : ""}
          ${g.ra ? `<a class="ra-badge" href="https://retroachievements.org/game/${encodeURIComponent(g.ra.id)}" target="_blank" rel="noopener noreferrer">
            ${g.ra.icon && /^\/Images\/[\w.-]+$/.test(g.ra.icon) ? `<img src="https://media.retroachievements.org${esc(g.ra.icon)}" alt="" width="32" height="32" loading="lazy">` : ""}
            <span><b>RetroAchievements</b><span class="note">${n(g.ra.ach)} achievements · ${n(g.ra.pts)} points</span></span></a>` : ""}
          ${g.cabinet ? `<p class="note" style="margin:0">Also ran in arcades in ${esc(g.cabinet.join(" and "))} cabinets, which played the console cartridge for time, so it isn't listed as an arcade game.</p>` : ""}
          <dl class="kv">
            ${g.reviews ? `<dt>All reviews</dt><dd><span class="${revClass(g.reviews.percent)}" style="font-weight:700">${esc(g.reviews.desc)}</span> <span class="note">(${n(g.reviews.total)})</span></dd>` : ""}
            ${g.year ? `<dt>Released</dt><dd>${esc(g.date ? new Date(g.date + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) : g.year)}${g.releases && g.releases.length > 1 ? ` <button type="button" class="more-rel" aria-expanded="false">all dates</button><span class="rel-list" hidden>${g.releases.map((r) => `<br>${esc(r[1])}${r[0] ? " · " + esc(r[0]) : ""}`).join("")}</span>` : ""}</dd>` : ""}
            ${g.dev && g.dev.length ? `<dt>Developer</dt><dd>${esc(g.dev.slice(0, 3).join(", "))}</dd>` : ""}
            ${g.pub && g.pub.length ? `<dt>Publisher</dt><dd>${esc(g.pub.slice(0, 3).join(", "))}</dd>` : ""}
            ${g.series && g.series.length ? `<dt>Series</dt><dd>${esc(g.series.join(", "))}</dd>` : ""}
            ${g.maxPlayers ? `<dt>Players</dt><dd>${g.maxPlayers === 1 ? "1" : "up to " + esc(g.maxPlayers)}</dd>` : ""}
            ${g.ratings ? `<dt>Age ratings</dt><dd>${g.ratings.map((r) => `${esc(r[0])} ${esc(r[1].replace(new RegExp("^" + r[0] + "\\s*", "i"), ""))}`).join(" · ")}</dd>` : g.esrb ? `<dt>ESRB</dt><dd>${esc(g.esrb)}</dd>` : ""}
            ${g.input && g.input.length ? `<dt>Controls</dt><dd>${esc(g.input.join(", "))}</dd>` : ""}
          </dl>
          ${chipBlock("Genres", g.genres)}
          ${plat.length ? `<div style="display:flex;flex-direction:column;gap:6px"><span class="note">Platforms:</span><div class="chips">${plat.slice(0, 12).map((p) => `<a class="chip" href="#/platform/${esc(slug(p))}"${(g.later || []).includes(p) ? ' title="Reached this platform 10 or more years after it first came out"' : ""}>${esc(p)}${(g.later || []).includes(p) ? ' <span class="note">later</span>' : ""}</a>`).join("")}${plat.length > 12 ? `<span class="chip">+${plat.length - 12} more</span>` : ""}</div></div>` : ""}
        </div>
      </section>
      ${recompBanner(g.recomp, (shots[0] || [])[1] || side.filter(Boolean)[0])}
      <section class="grid2 scores-row">
        <div class="panel"><div class="label" style="margin-bottom:12px">Critic score · as the LOLAS theme shows it</div>${card(g.card)}</div>
        ${g.reviews ? `<div class="panel"><div class="label" style="margin-bottom:10px">Steam user reviews</div>
          <div class="reviews-desc ${revClass(g.reviews.percent)}">${esc(g.reviews.desc)}</div>
          <div style="margin:4px 0 10px">${g.reviews.percent}% of ${n(g.reviews.total)} reviews are positive</div>
          <div class="bar" style="background:#A34C25;height:8px"><i style="width:${g.reviews.percent}%;background:#66C0F4"></i></div></div>`
          : ""}
      </section>
      ${(g.scores && g.scores.length) || g.ttb ? `<section class="grid2 scores-row">
        ${g.scores && g.scores.length ? `<div class="panel"><div class="label" style="margin-bottom:8px">All critic scores</div><table class="list other-scores"><tbody>
          ${g.scores.slice(0, 10).map((s) => `<tr><td>${esc(s[0])}${s[2] ? ` <span class="note">(${esc(s[2])})</span>` : ""}</td><td>${esc(s[1])}</td></tr>`).join("")}</tbody></table></div>` : ""}
        ${g.ttb ? ttbPanel(g.ttb, ((g.links || []).find((l) => /howlongtobeat/i.test(l[1])) || [])[1]) : ""}
      </section>` : ""}
      <section class="panel about-game" id="about-game" hidden></section>
      ${g.players && typeof g.players === "object" ? `<section class="panel" id="players"></section>` : ""}
      ${awardsPanel(g.awards)}
      ${relatedRows(g.related)}
      <section class="grid2">
        <div class="panel"><div class="label" style="margin-bottom:12px">Details</div><dl class="kv" style="grid-template-columns:130px 1fr;font-size:14px">
          ${g.modes && g.modes.length ? `<dt>Modes</dt><dd>${esc(g.modes.join(", "))}</dd>` : ""}
          ${g.engine && g.engine.length ? `<dt>Engine</dt><dd>${esc(g.engine.join(", "))}</dd>` : ""}
          ${g.follows && g.follows.length ? `<dt>Comes after</dt><dd>${g.follows.map((x) => `<a href="#/game/${esc(x[0])}">${esc(x[1])}</a>`).join(", ")}</dd>` : ""}
          ${g.followedBy && g.followedBy.length ? `<dt>Followed by</dt><dd>${g.followedBy.map((x) => `<a href="#/game/${esc(x[0])}">${esc(x[1])}</a>`).join(", ")}</dd>` : ""}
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
      main.innerHTML = `<img src="${esc(b.dataset.big)}" alt="" decoding="async" data-next="[]">`;
    }));
    if (g.players && typeof g.players === "object") players(app.querySelector("#players"), g.players, g.steam);
    aboutFromWikipedia(g);
    const mr = app.querySelector(".more-rel");
    if (mr) mr.addEventListener("click", () => { const l = app.querySelector(".rel-list"); l.hidden = !l.hidden; mr.setAttribute("aria-expanded", l.hidden ? "false" : "true"); mr.textContent = l.hidden ? "all dates" : "hide"; });
  }
  // "More in the series", "More from <developer>", "Similar games": capsules with art, like Steam's "more like this".
  function relatedRows(r) {
    if (!r) return "";
    const rowOf = (title, items, why) => `<section><h2>${esc(title)}</h2>${why ? sub(why) : ""}<div class="capsules small-caps">${items.map((x) => `
      <a class="capsule" href="#/game/${esc(x[0])}" data-name="${esc(x[1])}">${capsuleArt(x[3], pic(x[4]), x[1])}
      <div class="capsule-info"><b>${esc(x[1])}</b><span class="note">${esc(x[2] || "")}</span></div></a>`).join("")}</div></section>`;
    const ser = r.series && (/^the /i.test(r.series[0]) ? r.series[0] : "the " + r.series[0]);
    return [r.series && rowOf("More in " + ser + " series", r.series[1], "Other games in the same series, in release order around this one."),
            r.dev && rowOf("More from " + r.dev[0], r.dev[1], "The best-known other games by the same developer."),
            r.similar && rowOf("Similar games", r.similar[0], "Well-known games that share the most genres with this one, preferring ones on the same platforms.")].filter(Boolean).join("");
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

  // Player graph: last 48 hourly samples, 30 days and all time (daily average and peak).
  function players(el, p, steamId) {
    const hourly = (p.hourly || []).map((x) => [new Date(x[0]), x[1]]);
    const daily = (p.daily || []).map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]]);
    const now = hourly.length ? hourly[hourly.length - 1] : null;
    const peak = hourly.length ? Math.max(...hourly.slice(-24).map((x) => x[1])) : null;
    const views = [];
    if (hourly.length >= 2) views.push(["48 hours", hourly.map((x) => [x[0], x[1]])]);
    if (daily.length >= 2) {
      views.push(["30 days", daily.slice(-30).map((x) => [x[0], x[1], x[2]])]);
    }
    const api = homeData && homeData.historyApi;
    if (api && steamId) views.push(["All time", null]);   // loaded one game at a time from the history gatekeeper
    el.innerHTML = `<div class="graph-head"><div style="display:flex;flex-direction:column;gap:4px"><span class="label">Players in game at the last check (Steam)</span>
      <div style="display:flex;flex-wrap:wrap;align-items:baseline;gap:12px"><span style="font-size:34px;font-weight:900;color:#fff">${now ? n(now[1]) : "–"}</span>
      ${peak != null ? `<span class="note" style="font-size:14px">24-hour peak ${n(peak)}</span>` : ""}</div></div>
      ${views.length > 1 ? `<div class="tabs" role="group" aria-label="Time range">${views.map((v, i) => `<button type="button" data-v="${i}" class="${i ? "" : "on"}" aria-pressed="${i ? "false" : "true"}">${esc(v[0])}</button>`).join("")}</div>` : ""}</div>
      <div class="graph"></div>
      <p class="note" style="margin:10px 0 0">${now ? `Last sample ${esc(when(now[0].toISOString()))}. ` : ""}Busy games are sampled every hour, quieter ones in rotation. The 30-day view shows each day's average with the peak shaded.</p>`;
    const g = el.querySelector(".graph");
    const draw = async (i) => {
      const v = views[i];
      if (!v) { g.innerHTML = `<p class="note">Not enough samples yet.</p>`; return; }
      if (v[1] === null) {
        g.innerHTML = `<p class="note">Sniffing out the full history…</p>`;
        try {
          const r = await fetch(api + "/history/" + enc(steamId));
          if (r.status === 429) { g.innerHTML = `<p class="note">Too many games looked up in a minute. Try again shortly.</p>`; return; }
          const d = r.ok ? await r.json() : { daily: [] };
          v[1] = (d.daily || []).map((x) => [new Date(x[0] + "T12:00Z"), x[1], x[2]]);
        } catch (e) { g.innerHTML = `<p class="note">The full history couldn't be loaded right now.</p>`; return; }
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

  async function platformsPage() {
    document.title = "Platforms · LOLAS Game Sniffer";
    const list = await getJSON("data/platforms.json");
    app.innerHTML = `<div class="stack"><div><h1>Platforms</h1><p class="note" style="font-size:14px;margin:6px 0 0">${n(list.length)} platforms, sorted by how many games in this database are on each, largest first. Names follow LaunchBox; machines with several models (like Arcade or MSX) are one platform with a System filter inside.</p></div>
      <div class="plats">${list.map((p) => `<a class="plat" href="#/platform/${esc(p.slug)}"><span>${esc(p.name)}</span><span>${n(p.games)}</span></a>`).join("")}</div></div>`;
  }

  // A platform's or genre's best-known games, with Steam-style sorting and filters (all in the page: up to 1,000 games).
  async function listPage(kind, s) {
    const d = await getJSON(`data/${kind}/` + enc(s) + ".json");
    document.title = d.name + " · LOLAS Game Sniffer";
    const decades = [...new Set(d.list.map((r) => r[2] && Math.floor(r[2] / 10) * 10).filter(Boolean))].sort();
    const back = kind === "genre" ? `<a href="#/browse">Genres</a>` : `<a href="#/platforms">Platforms</a>`;
    app.innerHTML = `<div class="stack"><div class="crumbs">${back} › ${esc(d.name)}</div>
      <div><h1>${esc(d.name)}</h1><p class="note" style="font-size:14px;margin:6px 0 0">${n(d.games)} games${d.games > d.list.length ? `; the ${n(d.list.length)} best known are listed here. Use the search box for the rest` : ""}.</p>
        <p class="note" style="margin:6px 0 0">"Best known" ranks games by Steam reviews, critic scores and how widely they are written about. Scores are the critic score the LOLAS theme shows.${d.later ? ` A "later release" is a game that reached this platform 10 or more years after it first came out, such as a Virtual Console, Switch Online, Arcade Archives or PC collection release.` : ""}</p>
        ${d.aka && d.aka.length ? `<p class="note" style="margin:6px 0 0">Also known as: ${d.aka.map(esc).join(", ")}</p>` : ""}
        ${d.stores && d.stores.length ? `<p class="note" style="margin:6px 0 0">Stores: ${d.stores.map(esc).join(", ")}</p>` : ""}
        ${d.emulators && d.emulators.length ? `<p class="note" style="margin:6px 0 0">${d.best ? `Best way to play: <b>${esc(d.best[1])}</b> (the usual pick) · ` : ""}${((o) => o.length ? `Also plays it: ${o.map((e) => esc(e[1])).join(", ")} · ` : "")(d.emulators.filter((e) => !d.best || e[0] !== d.best[0]))}<a href="#/tools/${esc(d.pid || "")}">see them all</a></p>` : ""}</div>
      <form class="filters" aria-label="Sort and filter">
        <label>Sort by <select name="sort"><option value="pop">Best known</option><option value="score">Highest score</option><option value="new">Newest</option><option value="old">Oldest</option><option value="az">Name A–Z</option></select></label>
        <label>Score <select name="min"><option value="0">Any</option><option value="1">Has a score</option><option value="60">60+</option><option value="75">75+</option><option value="90">90+</option></select></label>
        <label>Released <select name="dec"><option value="">Any time</option>${decades.map((x) => `<option value="${x}">${x}s</option>`).join("")}</select></label>
        ${d.ra ? `<label>RetroAchievements <select name="ra"><option value="">Any</option><option value="yes">Has a set (${n(d.ra)})</option></select></label>` : ""}
        ${d.later ? `<label>Later releases <select name="later"><option value="">Show</option><option value="hide">Hide (${n(d.later)})</option></select></label>` : ""}
        ${d.systems && d.systems.length > 1 ? `<label>System <select name="sys"><option value="">All</option>${d.systems.map(([x, c]) => `<option value="${esc(x)}">${esc(x)} (${n(c)})</option>`).join("")}</select></label>` : ""}
        ${kind === "genre" ? `<label>Platform <select name="plat"><option value="">Any</option>${[...new Set(d.list.map((r) => r[7]).filter(Boolean))].sort().map((p) => `<option>${esc(p)}</option>`).join("")}</select></label>` : ""}
        <span class="note count" aria-live="polite"></span>
      </form>
      <div class="rows list-rows"></div></div>`;
    const form = app.querySelector(".filters"), rows = app.querySelector(".list-rows"), count = app.querySelector(".count");
    const num = (t) => (t ? parseFloat(String(t).replace("%", "")) * (/^\d\.\d$/.test(t) ? 10 : 1) : -1);
    const draw = () => {
      const f = Object.fromEntries(new FormData(form));
      let list = d.list.filter((r) => (+f.min === 0 || (+f.min === 1 ? r[3] : num(r[3]) >= +f.min))
        && (!f.dec || (r[2] && Math.floor(r[2] / 10) * 10 === +f.dec)) && (!f.plat || r[7] === f.plat) && (!f.sys || (r[9] || []).includes(f.sys)) && (f.later !== "hide" || !r[10]) && (f.ra !== "yes" || r[11]));
      const by = { pop: (a, b) => b[8] - a[8], score: (a, b) => num(b[3]) - num(a[3]) || b[8] - a[8],
        new: (a, b) => (b[2] || 0) - (a[2] || 0) || b[8] - a[8], old: (a, b) => (a[2] || 9999) - (b[2] || 9999) || b[8] - a[8],
        az: (a, b) => a[1].localeCompare(b[1]) }[f.sort];
      list = list.slice().sort(by).slice(0, 300);
      count.textContent = `${n(list.length)}${list.length === 300 ? "+" : ""} shown`;
      rows.innerHTML = list.length ? list.map((r, i) => `<a class="row" href="#/game/${esc(r[0])}" data-name="${esc(r[1])}"><span class="n">${i + 1}</span>${capsuleArt(r[5], pic(r[6]), r[1], "small")}
        <span class="nm">${esc(r[1])}<small>${esc([r[2], kind === "genre" ? r[7] : (r[9] || []).join(", "), kind !== "genre" && r[10] ? "later release" : ""].filter(Boolean).join(" · "))}</small></span>
        <span class="v">${r[3] ? badge(r[3], r[4]) : ""}</span></a>`).join("") : `<p class="note">No games match these filters.</p>`;
    };
    form.addEventListener("change", draw);
    form.addEventListener("submit", (e) => e.preventDefault());
    draw();
  }

  async function browsePage() {
    document.title = "Browse · LOLAS Game Sniffer";
    const [genres, plats] = await Promise.all([getJSON("data/genres.json"), getJSON("data/platforms.json")]);
    app.innerHTML = `<div class="stack"><div><h1>Browse</h1><p class="note" style="font-size:14px;margin:6px 0 0">${n(genres.length)} genres and ${n(plats.length)} platforms. The numbers are how many games in this database have that genre or platform. Each page sorts and filters its best-known games.</p></div>
      <section><h2>Genres</h2><div class="plats">${genres.map((g) => `<a class="plat" href="#/genre/${esc(g.slug)}"><span>${esc(g.name)}</span><span>${n(g.games)}</span></a>`).join("")}</div></section>
      <section><h2>Biggest platforms by number of games</h2><div class="plats">${plats.slice(0, 24).map((p) => `<a class="plat" href="#/platform/${esc(p.slug)}"><span>${esc(p.name)}</span><span>${n(p.games)}</span></a>`).join("")}</div>
      <p style="margin:12px 0 0"><a href="#/platforms">All ${n(plats.length)} platforms →</a></p></section></div>`;
  }

  async function aboutPage() {
    document.title = "About · LOLAS Game Sniffer";
    const d = await getJSON("data/home.json");
    app.innerHTML = `<div class="stack" style="max-width:760px"><h1>About the data</h1>
      <div class="panel" style="display:flex;flex-direction:column;gap:10px;font-size:15px">
        <p style="margin:0">The LOLAS Game Sniffer is named after Lola, a Staffy with an excellent nose. It shows the LOLAS database: one open file of game facts, built every week from public sources. It was made for the LOLAS LaunchBox and Big Box theme, so the theme can show names, scores and links for every game with no keys or sign-ups.</p>
        <p style="margin:0">It holds ${n(d.games)} games. Nothing about anyone's own games, collection or computer is in it: matching to a library happens only on that person's PC.</p>
        <p style="margin:0">Player numbers come from Steam every hour. Each game's page shows its full history; copying, scraping or republishing the player data in bulk is not allowed.</p>
        <p style="margin:0">Pictures are never stored. This site loads them straight from Steam and IGDB by their IDs; they belong to their publishers.</p></div>
      ${d.progress ? ((p) => {
        const row = (label, done, total, note) => `<div class="prog"><div class="prog-head"><b>${label}</b><span>${n(done)} of ${n(total)} · ${Math.floor(100 * done / Math.max(1, total))}%</span></div>
          <div class="bar"><i style="width:${Math.min(100, 100 * done / Math.max(1, total)).toFixed(1)}%"></i></div><p class="note" style="margin:4px 0 0">${note}</p></div>`;
        return `<div class="panel" id="progress" style="display:flex;flex-direction:column;gap:14px"><h2 style="margin:0">Steam collection progress</h2>
          ${sub("Two jobs work through every Steam game the database tracks, non-stop. These numbers update each time the site refreshes, about every 6 hours.")}
          ${row("Player counts", p.players, p.apps, "Every game's first player count. After that busy games are sampled every hour and the rest in rotation.")}
          ${row("Store details and pictures", p.store_done, p.apps, "Picture, review summary, Metacritic score on Steam, developer and year, read as fast as Steam allows, then re-checked every 30 days.")}
        </div>`; })(d.progress) : ""}
      <div class="panel" id="use-the-data" style="display:flex;flex-direction:column;gap:10px;font-size:15px"><h2 style="margin:0">Use the data in your frontend, theme or tool</h2>
        <p style="margin:0">Everything here is free to use, with no key or sign-up. Please keep a copy rather than asking again for every game, and credit the sources below.</p>
        <table class="list"><tbody>
          <tr><td><a href="https://github.com/SimplyAustinYT/lolas-database/releases/download/db-latest/lolas-db.jsonl.gz">lolas-db.jsonl.gz</a></td><td>the whole database, one game per line, rebuilt every week. The fields are explained in <a href="https://github.com/SimplyAustinYT/lolas-database/blob/main/FORMAT.md">FORMAT.md</a>.</td></tr>
          <tr><td><code>data/crc/&lt;first 2 characters&gt;.json</code></td><td>find a game from a ROM's CRC32 checksum: <code>{"3337EC46": [game id, name, [platforms]]}</code></td></tr>
          <tr><td><code>data/serial/&lt;first character&gt;.json</code></td><td>find a game from a disc or cartridge serial (SLUS20946 written without the dash)</td></tr>
          <tr><td><code>data/mame/&lt;first character&gt;.json</code></td><td>find an arcade game from its MAME set name, as in its ROM file name (sf2 → Street Fighter II), clones included</td></tr>
          <tr><td><code>data/platform_ids.json</code></td><td>every platform with its names and ids in LaunchBox, IGDB, ScreenScraper, TheGamesDB, libretro, EmulationStation and Playnite, and a lookup from any platform spelling to the database's id</td></tr>
          <tr><td><code>data/tools.json</code></td><td>emulators and frontends with the platforms they play, using the database's platform ids</td></tr>
        </tbody></table>
        <p style="margin:0">Games carry their IGDB, Steam, MobyGames, Giant Bomb, GameFAQs, HowLongToBeat and other ids, and the file's header maps LaunchBox game ids to games. Each platform carries its ScreenScraper, TheGamesDB and libretro ids and the names EmulationStation, Batocera, RetroPie and Playnite give it, so the data can be joined to almost any library. The <a href="#/lookup">ROM lookup</a> page shows the checksum and serial files at work.</p>
      </div>
      <div class="panel"><h2>Sources</h2><table class="list"><tbody>
        <tr><td>Wikidata</td><td>names, platforms, dates, people, series, links (CC0)</td></tr>
        <tr><td>Wikipedia</td><td>Metacritic and GameRankings scores from review boxes (CC BY-SA)</td></tr>
        <tr><td>Steam</td><td>player counts every hour, review summaries, pictures</td></tr>
        <tr><td>OpenCritic</td><td>Top Critic Average and Critics Recommend, via Wikidata</td></tr>
        <tr><td>IGDB</td><td>critic averages and picture IDs (Powered by IGDB)</td></tr>
        <tr><td>LaunchBox Games Database</td><td>ID links only</td></tr>
        <tr><td>libretro-database</td><td>No-Intro and Redump names (MIT)</td></tr>
        <tr><td>RPCS3, PCSX2, Xenia, shadPS4, Vita3K, Azahar, xemu</td><td>emulator compatibility ratings</td></tr>
        <tr><td>awesome-decomp-games</td><td>recompilations and native PC ports (CC0)</td></tr>
        <tr><td>RetroAchievements</td><td>which games have achievement sets</td></tr>
      </tbody></table><p class="note" style="margin:12px 0 0">Full credits and licences are in CREDITS.md in the database's repository.</p></div></div>`;
  }

  let homeData = null;
  getJSON("data/home.json").then((d) => { homeData = d; document.getElementById("built").textContent = "database built " + builtDate(d.built); })
    .catch(() => {}).finally(route);
})();
