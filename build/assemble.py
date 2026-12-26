# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Join the collected parts into the published database and a coverage report.

  python build/assemble.py <build/out folder>
Writes <out>/lolas-db.jsonl.gz and <out>/report.md. Stops without writing the
database if the result looks broken, so a bad week never replaces a good one.
"""
import collections, datetime as dt, gzip, json, os, re, sys
from igdb import igdb_platform_ids
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import keys

MIN_GAMES = 150_000
SOURCES = {
    "wikidata": {"licence": "CC0-1.0", "url": "https://www.wikidata.org/"},
}
OPTIONAL = {  # file -> source entry, added only when the stage produced it
    "lbdb.json": ("launchbox", {"use": "ID links only (LaunchBox ID -> LOLAS ID); no LaunchBox content",
                                "url": "https://gamesdb.launchbox-app.com/"}),
    "dumps.json": ("libretro-database", {"licence": "MIT", "url": "https://github.com/libretro/libretro-database",
                                         "notice": "Copyright (c) libretro team. Includes No-Intro and Redump naming."}),
    "compat.json": ("emulator-compatibility", {"use": "RPCS3, PCSX2, Xenia, shadPS4 and Vita3K compatibility ratings",
                                               "url": "https://rpcs3.net/compatibility, https://github.com/PCSX2/pcsx2"}),
    "wikipedia_scores.json": ("wikipedia", {"licence": "CC BY-SA 4.0", "use": "Metacritic and GameRankings scores from "
                                            "the review boxes of English Wikipedia articles (numbers only, no text)",
                                            "url": "https://en.wikipedia.org/"}),
    "igdb_scores.json": ("igdb", {"use": "IGDB's critic score average (3+ critics), joined by Wikidata's IGDB IDs",
                                  "url": "https://www.igdb.com/", "terms": "Twitch Developer Services Agreement"}),
    "igdb_art.json": ("igdb-images", {"use": "IDs of each game's cover, artwork and screenshot on IGDB's image server "
                                       "(images.igdb.com); the pictures themselves are never copied",
                                       "url": "https://www.igdb.com/", "terms": "Twitch Developer Services Agreement"}),
    "igdb_facts.json": ("igdb-facts", {"use": "first release year and platforms from IGDB, only for games that "
                                         "Wikidata gives no year or no platform", "url": "https://www.igdb.com/",
                                         "terms": "Twitch Developer Services Agreement"}),
    "igdb_ttb.json": ("igdb-ttb", {"use": "how long games take, from IGDB players' submitted times: to beat the main "
                                   "story, to complete it with extras, to master it (100%)", "url": "https://www.igdb.com/",
                                   "terms": "Twitch Developer Services Agreement"}),
    "steam_only.json": ("steam-only", {"use": "games on Steam with no Wikidata item: name, year, developers, publishers, "
                                         "genres and systems from the Steam store (id \"steam:<app ID>\")",
                                         "url": "https://store.steampowered.com/"}),
    "steam_store.json": ("steam-store", {"use": "Metacritic score shown on each game's Steam store page, and Steam's "
                                          "own user review summary", "url": "https://store.steampowered.com/"}),
}


def add_igdb_facts(by_id, facts):
    """Release year from IGDB for games Wikidata gives none, and IGDB's platforms added to Wikidata's
    (Wikidata often lists only some of a game's systems). Never removes or replaces what Wikidata says."""
    years = plats = 0; unknown = collections.Counter()
    for q, f in facts.items():
        g = by_id.get(q)
        if not g: continue
        if not g.get("released") and isinstance(f.get("year"), int) and 1940 <= f["year"] <= 2040:
            g["released"] = {"": f["year"]}; years += 1
        ids, missing = igdb_platform_ids(f.get("platforms") or [])
        for n in missing: unknown[n] += 1
        new = [p for p in ids if p not in g.get("platforms", [])]
        if new: g.setdefault("platforms", []).extend(new); plats += 1
    return years, plats, unknown

def add_scores(g, extra):
    """Add scores from another source; one per outlet + platform + method, the first source kept."""
    have = {(s["by"], s.get("platform"), s.get("method")) for s in g.get("scores", [])}
    for s in extra:
        k = (s["by"], s.get("platform"), s.get("method"))
        if k not in have and 0 < s.get("score", 0) <= 100:
            g.setdefault("scores", []).append(s); have.add(k)

def load_games(out):
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)

def add_keys(rec):
    """Every key the matcher uses, strict ones first (see matching/names.py keys())."""
    strict, loose = [], []
    for n in [rec["name"]] + rec.get("names", []):
        for i, k in enumerate(keys(n)):
            lst = strict if i == 0 else loose
            if k not in strict and k not in loose: lst.append(k)
    rec["keys"] = (strict[:40] + loose)[:60]
    return rec

def check(games, entities):
    problems = []
    if len(games) < MIN_GAMES: problems.append(f"only {len(games)} games")
    for g in games:
        for s in g.get("scores", []):
            if not 0 <= s["score"] <= 100: problems.append(f"{g['id']} score {s['score']}")
        for y in g.get("released", {}).values():
            if not 1940 <= y <= 2040: problems.append(f"{g['id']} year {y}")
    if len(entities) < 1000: problems.append(f"only {len(entities)} entity names")
    return problems

def report(games, entities):
    n = len(games)
    have = collections.Counter()
    per = collections.defaultdict(collections.Counter)
    for g in games:
        tags = {k for k in ("scores", "series", "awards", "dev", "pub", "released", "wiki") if k in g}
        tags |= {"id:" + k for k in g.get("ids", {})}
        for t in tags: have[t] += 1
        for p in g.get("platforms", []):
            per[p]["games"] += 1
            for t in tags & {"scores", "series", "awards", "dev"}: per[p][t] += 1
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
    lines = [f"# LOLAS database build {dt.date.today()}", "", f"Games: **{n:,}**", "",
             "| Data | Games | % |", "|---|---|---|"]
    for t, c in sorted(have.items(), key=lambda x: -x[1]):
        lines.append(f"| {t} | {c:,} | {pct(c, n)} |")
    lines += ["", "## By platform (100+ games)", "",
              "| Platform | Games | Scores | Series | Awards | Developer |", "|---|---|---|---|---|---|"]
    for p, c in sorted(per.items(), key=lambda x: -x[1]["games"]):
        if c["games"] < 100: break
        lines.append(f"| {entities.get(p, p)} | {c['games']:,} | {pct(c['scores'], c['games'])} | "
                     f"{pct(c['series'], c['games'])} | {pct(c['awards'], c['games'])} | {pct(c['dev'], c['games'])} |")
    return "\n".join(lines) + "\n"

# which LaunchBox platform each emulator's rating is for: a rating only shows on that platform
COMPAT_PLATFORMS = {"rpcs3": ["Sony Playstation 3"], "pcsx2": ["Sony Playstation 2"], "xenia": ["Microsoft Xbox 360"],
                    "shadps4": ["Sony Playstation 4"], "vita3k": ["Sony Playstation Vita"]}

def write_db(out, head, games):
    """lolas-db.jsonl.gz, the one database file: line 1 holds everything that is not a game,
    then one game per line, so any reader (the LOLAS helper included) can take it a game at a time."""
    head = dict(head, compatPlatforms=COMPAT_PLATFORMS, games=len(games))
    with gzip.open(f"{out}/lolas-db.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps(head, ensure_ascii=False, separators=(",", ":")) + "\n")
        for g in games:
            fh.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {len(games)} games, {os.path.getsize(f'{out}/lolas-db.jsonl.gz') / 1e6:.1f} MB")

def read_db(path):
    """The whole database as one dict, games in db["games"] (for scripts and tests)."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        db = json.loads(fh.readline())
        db["games"] = [json.loads(l) for l in fh if l.strip()]
    return db

PS_CODE = re.compile(r"(?<![A-Z])(CUSA|PPSA|PCSA|PCSB|PCSE|PCSF|PCSG|PCSH|ELJM|PCJS|PLJM)(\d{5})(?!\d)")

def store_codes(games):
    """Game codes Wikidata records that a frontend or emulator also uses to name a game, added to the serial map:
    Nintendo GameCube/Wii game ids (GALE01, as Dolphin shows them), Switch title ids (0100...) and the PS4/PS5/Vita
    product code inside a PlayStation Store id (UP9000-CUSA00552_00-... -> CUSA-00552). A code two games share is dropped."""
    out, clash = {}, set()
    def put(k, q):
        if k in clash: return
        if out.get(k, q) != q: clash.add(k); out.pop(k, None); return
        out[k] = q
    for g in games:
        ids, q = g.get("ids") or {}, g["id"]
        for v in ids.get("nintendo_gameid", []):
            v = v.strip().upper()
            if re.fullmatch(r"[A-Z0-9]{6}", v): put(v, q)
        for v in ids.get("switch_titleid", []):
            v = v.strip().upper()
            if re.fullmatch(r"0100[0-9A-F]{12}", v): put(v, q)
        for v in ids.get("psstore_na", []):
            for prefix, num in PS_CODE.findall(v.upper()): put(f"{prefix}-{num}", q)
    return out

def main(out="build/out"):
    entities = json.load(open(f"{out}/entities.json", encoding="utf-8"))
    games = list(load_games(out))
    # games on Steam with no Wikidata item (steam_scores.py); a Wikidata game always wins its Steam ID
    have_steam = {s for g in games for s in g.get("ids", {}).get("steam", [])}
    steam_only = []
    if os.path.exists(f"{out}/steam_only.json"):
        try:
            steam_only = [g for g in json.load(open(f"{out}/steam_only.json", encoding="utf-8"))
                          if g["ids"]["steam"][0] not in have_steam]
        except Exception as e:
            print(f"ignoring steam_only.json: {e}"); steam_only = []
    games = [add_keys(g) for g in games + steam_only]
    for g in games: entities.setdefault(g["id"], g["name"])   # sequels/follows point at games
    problems = check(games, entities)
    if problems:
        print("\n".join(problems[:50]))
        raise SystemExit(f"{len(problems)} problems - database not written")
    sources = dict(SOURCES)
    if steam_only:
        sources[OPTIONAL["steam_only.json"][0]] = OPTIONAL["steam_only.json"][1]
        print(f"{len(steam_only):,} Steam-only games added")
    extra = {}
    def opt(fn):
        path = f"{out}/{fn}"
        if not os.path.exists(path): return None
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            print(f"ignoring {fn}: {e}"); return None
        name, meta = OPTIONAL[fn]; sources[name] = meta
        return data
    by_id = {g["id"]: g for g in games}
    lb = opt("lbdb.json")
    if lb: extra["launchbox"] = {k: v[0] for k, v in lb.items() if v[0] in by_id}
    dumps = opt("dumps.json")
    if dumps:
        extra["serials"] = {k: q for k, q in dumps.get("serials", {}).items() if q in by_id}
        extra["crcs"] = {k: q for k, q in dumps.get("crcs", {}).items() if q in by_id}
        for q, ns in dumps.get("names", {}).items():
            if q in by_id: by_id[q]["dumpNames"] = ns
    codes = store_codes(games)
    if codes:
        ser = extra.setdefault("serials", {})
        for k, q in codes.items():
            if k not in ser: ser[k] = q
    comp = opt("compat.json")
    if comp:
        for q, c in comp.items():
            if q in by_id: by_id[q]["compat"] = c
    for fn in ("wikipedia_scores.json", "steam_store.json", "igdb_scores.json"):
        more = opt(fn)
        for q, sc in (more or {}).items():
            if q in by_id: add_scores(by_id[q], sc)
    igf = opt("igdb_facts.json")
    if igf:
        ny, npl, unknown = add_igdb_facts(by_id, igf)
        print(f"IGDB filled {ny:,} release years and added platforms to {npl:,} games" +
              (f"; IGDB platforms not mapped: {', '.join(f'{n} ({c})' for n, c in unknown.most_common(15))}" if unknown else ""))
    for q, t in (opt("igdb_ttb.json") or {}).items():
        if q in by_id: by_id[q]["ttb"] = t
    art = opt("igdb_art.json")
    for q, a in (art or {}).items():
        if q in by_id: by_id[q]["art"] = {"igdb": a}
    if os.path.exists(f"{out}/platforms.json"):
        extra["platforms"] = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
    game_ids = {g["id"] for g in games}
    head = {"format": 1, "built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "sources": sources, "credits": "See CREDITS.md in https://github.com/SimplyAustinYT/lolas-database",
            # names of platforms, companies, genres, outlets... (each game carries its own name)
            "names": {**{q: n for q, n in entities.items() if q not in game_ids}, "IGDB": "IGDB (critic average)"}, **extra}
    write_db(out, head, games)
    open(f"{out}/report.md", "w", encoding="utf-8").write(report(games, entities))

if __name__ == "__main__":
    main(*sys.argv[1:])
