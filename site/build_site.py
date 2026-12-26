# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Build the LOLAS database website: a static, unlisted site for GitHub Pages.

  python site/build_site.py <lolas-db.jsonl.gz> <player data folder> <output folder>

The player data folder is the data branch's data/ folder (raw/, daily/, steam_store.csv);
it may be missing, and the site is then built without player numbers.

The output is plain files: the pages and scripts from site/static/, plus JSON the
pages read:
  data/home.json                  counts, score sources, platforms, most played
  data/games/<n>.json             1,000 shards of games, by the number in the Q id
  data/search/<xx>.json           games with a word starting with those two letters
  data/platforms.json             every platform with its game count
  data/platform_ids.json          every platform with its names and ids in other databases and frontends
  data/platform/<slug>.json       the 1,000 best-known games on a platform
  data/genres.json, data/genre/<slug>.json   the same per genre
No picture is copied: pages load pictures from Steam and IGDB by ID.
"""
import collections, csv, datetime as dt, glob, gzip, json, os, re, shutil, sys, unicodedata

SHARDS = 1000
DAILY_DAYS = 30        # the website shows the last 30 days only: the long-run player history stays private
PLATFORM_LIST = 1000   # best-known games listed per platform and per genre (pages filter and sort these)
GENRE_MIN = 50         # genres with fewer games get no page
RELATED_FOR = 60000    # the best-known games get "more in the series / from the developer / similar" rows
TREND_MIN = 2000       # trending: games with at least this many players now or a day ago
SEARCH_STOP = {"the", "of", "a", "an", "and", "in", "on", "to", "for", "de", "la", "le", "el", "les", "der", "die", "das"}
METACRITIC, OPENCRITIC, GAMERANKINGS, IGDB, STEAM = "Q150248", "Q21039459", "Q3100484", "IGDB", "Q337535"
OC_TOP, OC_REC = "Q114712322", "Q119576498"
OUTLET_NAMES = {METACRITIC: "Metacritic", OPENCRITIC: "OpenCritic", GAMERANKINGS: "GameRankings", IGDB: "IGDB",
                STEAM: "Steam users", "Q131917281": "CriticDB"}
COMPAT_NAMES = {"rpcs3": "RPCS3 (PS3)", "pcsx2": "PCSX2 (PS2)", "xenia": "Xenia (Xbox 360)",
                "shadps4": "shadPS4 (PS4)", "vita3k": "Vita3K (PS Vita)",
                "azahar": "Azahar (3DS)", "xemu": "xemu (Xbox)"}

def shard_of(qid):
    digits = re.sub(r"\D", "", qid) or "0"
    return int(digits) % SHARDS

def fold(text):
    """Lower case, accents off, anything not a letter or digit becomes a space."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()

def words(text):
    return [w for w in fold(text).split() if len(w) >= 2 and w not in SEARCH_STOP] or \
           [w for w in fold(text).split() if w][:1]

def slug(text):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", fold(text))).strip("-") or "x"

# ---------- score card: the same rules as the LOLAS theme's card (helper ScoreCard.cs) ----------

def metascore_colour(s): return "#66CC33" if s >= 75 else "#FFCC33" if s >= 50 else "#FF0000"
def oc_tier(s): return "Mighty" if s >= 84 else "Strong" if s >= 75 else "Fair" if s >= 70 else "Weak"
OC_RING = {"Mighty": "#FC430A", "Strong": "#9E00B4", "Fair": "#4AA1CE", "Weak": "#80B06A"}
OC_REC_COLOUR = {"Mighty": "#FFD86F", "Strong": "#7873F5", "Fair": "#76C8FF", "Weak": "#638151"}
def igdb_colour(s): return "#23C40E" if s >= 70 else "#FFB84D" if s >= 40 else "#F44336"
def round_half_up(x): return int(x + 0.5)

def first_id(g, key):
    v = (g.get("ids") or {}).get(key) or []
    return v[0] if v else None

def metacritic_url(g):
    mc = first_id(g, "metacritic")
    if not mc: return None
    return "https://www.metacritic.com/" + mc.rstrip("/") + "/" if mc.lower().startswith("game/") \
        else "https://www.metacritic.com/game/" + mc.strip("/") + "/"

def opencritic_url(oc, name):
    oc = oc.strip("/")
    if "/" in oc: return "https://opencritic.com/game/" + oc
    s = re.sub(r"-+", "-", "".join(c if c.isascii() and c.isalnum() else "-" for c in (name or "game").lower())).strip("-")
    return f"https://opencritic.com/game/{oc}/{s or 'game'}"

def best_score(g):
    scores = g.get("scores") or []
    for o in (METACRITIC, OPENCRITIC, GAMERANKINGS, IGDB):
        mine = [s for s in scores if s.get("by") == o and s.get("method") != OC_REC]
        if o == OPENCRITIC and any(s.get("method") == OC_TOP for s in mine):
            mine = [s for s in mine if s.get("method") == OC_TOP]
        if mine:
            return next((s for s in mine if s.get("platform") is None), mine[0])
    return None

def score_card(g):
    best = best_score(g)
    if not best or best.get("score", 0) < 1: return None
    s = max(1.0, min(100.0, float(best["score"])))
    by = best["by"]
    if by == OPENCRITIC:
        tier = oc_tier(s)
        rec = next((x for x in g.get("scores", []) if x.get("by") == OPENCRITIC and x.get("method") == OC_REC and x.get("score", 0) > 0), None)
        oc = first_id(g, "opencritic")
        return {"source": "opencritic", "score": round_half_up(s), "text": str(round_half_up(s)), "tier": tier,
                "colour": OC_RING[tier], "recommend": round_half_up(rec["score"]) if rec else None,
                "recommendColour": OC_REC_COLOUR[tier], "link": "Read Reviews",
                "url": opencritic_url(oc, g.get("name")) if oc else None}
    if by == GAMERANKINGS:
        return {"source": "gamerankings", "score": round_half_up(s), "text": f"{round_half_up(s)}%",
                "colour": metascore_colour(s), "link": "Read Critic Reviews", "url": metacritic_url(g)}
    if by == IGDB:
        n = best.get("reviews")
        sl = first_id(g, "igdb")
        return {"source": "igdb", "score": round_half_up(s), "text": f"{round_half_up(s) / 10:.1f}", "colour": igdb_colour(s),
                "detail": f"{n} critic rating{'' if n == 1 else 's'}" if n else None, "link": "View on IGDB",
                "url": f"https://www.igdb.com/games/{sl}" if sl else None}
    return {"source": "metacritic", "score": round_half_up(s), "text": str(round_half_up(s)), "colour": metascore_colour(s),
            "link": "Read Critic Reviews", "url": metacritic_url(g)}

# ---------- links ----------

LINKS = [
    ("steam", "Steam", "https://store.steampowered.com/app/{}/"),
    ("gog", "GOG", "https://www.gog.com/en/game/{}"),
    ("epic", "Epic Games Store", "https://store.epicgames.com/p/{}"),
    ("humble", "Humble Store", "https://www.humblebundle.com/store/{}"),
    ("pcgw", "PCGamingWiki", "https://www.pcgamingwiki.com/wiki/{}"),
    ("hltb", "HowLongToBeat", "https://howlongtobeat.com/game/{}"),
    ("igdb", "IGDB", "https://www.igdb.com/games/{}"),
    ("moby", "MobyGames", "https://www.mobygames.com/game/{}"),
    ("giantbomb", "Giant Bomb", "https://www.giantbomb.com/wd/{}/"),
    ("gamefaqs", "GameFAQs", "https://gamefaqs.gamespot.com/{}"),
    ("klov", "KLOV", "https://www.arcade-museum.com/game_detail.php?game_id={}"),
    ("sega_retro", "Sega Retro", "https://segaretro.org/{}"),
    ("thegamesdb", "TheGamesDB", "https://thegamesdb.net/game.php?id={}"),
    ("steamgriddb", "SteamGridDB", "https://www.steamgriddb.com/game/{}"),
    ("retroachievements", "RetroAchievements", "https://retroachievements.org/game/{}"),
    ("speedrun", "speedrun.com", "https://www.speedrun.com/{}"),
    ("rawg", "RAWG", "https://rawg.io/games/{}"),
    ("lutris", "Lutris", "https://lutris.net/games/{}/"),
]

def links(g):
    out = []
    ids = g.get("ids") or {}
    for key, label, pattern in LINKS:
        v = ids.get(key)
        if v and isinstance(v[0], str) and v[0]:
            out.append([label, pattern.format(v[0].replace(" ", "_") if key == "pcgw" else v[0])])
    mc = metacritic_url(g)
    if mc: out.insert(1 if ids.get("steam") else 0, ["Metacritic", mc])
    oc = first_id(g, "opencritic")
    if oc: out.insert(2 if ids.get("steam") else 1, ["OpenCritic", opencritic_url(oc, g.get("name"))])
    if g.get("wiki"): out.append(["Wikipedia", "https://en.wikipedia.org/wiki/" + g["wiki"].replace(" ", "_")])
    if g["id"].startswith("Q"): out.append(["Wikidata", "https://www.wikidata.org/wiki/" + g["id"]])
    return out

# ---------- players ----------

def read_players(root):
    """hourly[appid] = [[utc, count], ...] for the last 48 samples; daily[appid] = [[day, avg, max], ...]
    (build() shows only the last DAILY_DAYS of it);
    latest = (utc, {appid: count}) from the newest sample."""
    hourly, daily, latest = collections.defaultdict(list), collections.defaultdict(list), (None, {})
    if not root or not os.path.isdir(root): return hourly, daily, latest
    files = sorted(glob.glob(f"{root}/raw/*/*.csv"))[-48:]
    for f in files:
        day, hm = os.path.basename(os.path.dirname(f)), os.path.basename(f)[:4]
        utc = f"{day}T{hm[:2]}:{hm[2:]}Z"
        counts = {}
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("source") == "steam":
                    try: counts[r["key"]] = int(r["count"])
                    except (TypeError, ValueError): pass
        for k, c in counts.items(): hourly[k].append([utc, c])
        if counts: latest = (utc, counts)
    for f in sorted(glob.glob(f"{root}/daily/steam/*.csv")):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                try: daily[r["key"]].append([r["day"], int(float(r["avg"])), int(float(r["max"]))])
                except (KeyError, TypeError, ValueError): pass
    return hourly, daily, latest

def read_steam_total(root):
    """Steam's own totals (players/steam_total.py): last 48 hours, the last 30 days (daily average and peak of people
    in game) and the highest numbers seen since we started."""
    path = f"{root}/steam_total.csv" if root else None
    if not path or not os.path.exists(path): return None
    rows = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try: rows.append((r["utc"], int(r["online"]), int(r["ingame"])))
            except (KeyError, TypeError, ValueError): pass
    if not rows: return None
    days = collections.defaultdict(list)
    for utc, on, ing in rows: days[utc[:10]].append((on, ing))
    daily = [[d, round(sum(x[1] for x in v) / len(v)), max(x[1] for x in v), max(x[0] for x in v)] for d, v in sorted(days.items())]
    top_on, top_in = max(rows, key=lambda r: r[1]), max(rows, key=lambda r: r[2])
    return {"hourly": [list(r) for r in rows[-48:]], "daily": daily[-30:], "since": rows[0][0],
            "peakOnline": [top_on[1], top_on[0]], "peakInGame": [top_in[2], top_in[0]]}

def read_progress(root):
    """How far the two Steam jobs have got: {"apps", "store", "store_pics", "players"} counts, or None."""
    if not root or not os.path.exists(f"{root}/steam_apps.txt"): return None
    apps = {x.strip() for x in open(f"{root}/steam_apps.txt") if x.strip().isdigit()}
    store = pics = 0
    if os.path.exists(f"{root}/steam_store.csv"):
        for r in csv.DictReader(open(f"{root}/steam_store.csv", encoding="utf-8")):
            if r.get("appid") in apps:
                store += 1
                if r.get("type") == "none" or r.get("header"): pics += 1     # done: details read, picture looked for
    seen = 0
    if os.path.exists(f"{root}/state.json"):
        st = json.load(open(f"{root}/state.json", encoding="utf-8"))
        seen = len((set(st.get("last", {})) | set(st.get("zeros", {}))) & apps)
    return {"apps": len(apps), "store": store, "store_done": pics, "players": seen}

def read_headers(root):
    """{appid: path of its Steam header picture under /apps/<appid>/} from the hourly store pass (newer games keep
    their pictures in a hashed folder, so the plain address is missing for them)."""
    out = {}
    path = f"{root}/steam_store.csv" if root else None
    if not path or not os.path.exists(path): return out
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            h = (r.get("header") or "").strip()
            if h and h not in ("-", "header.jpg") and re.fullmatch(r"[A-Za-z0-9_./-]{1,120}\.jpg", h) and ".." not in h:
                out[r["appid"]] = h
    return out

def read_store(root):
    """Fresh Steam review summaries from the hourly store pass: {appid: (desc, percent, total, mc)}."""
    out = {}
    path = f"{root}/steam_store.csv" if root else None
    if not path or not os.path.exists(path): return out
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                total = int(r.get("total") or 0); pos = int(r.get("positive") or 0)
            except ValueError: continue
            if total > 0 and r.get("review_desc"):
                out[r["appid"]] = (r["review_desc"], round(100 * pos / total), total)
    return out

# ---------- main ----------

def year_of(g):
    ys = [v for v in (g.get("released") or {}).values() if isinstance(v, int)]
    return min(ys) if ys else None

def popularity(g, reviews):
    """How well known a game is, for ordering search results and lists: Steam reviews when there are
    any, plus critic scores, a Wikipedia article and how many languages name it."""
    steam = first_id(g, "steam")
    p = reviews[steam][2] // 20 if steam and steam in reviews else 0
    p += 300 * len({s.get("by") for s in g.get("scores") or []})
    if g.get("wiki"): p += 150
    return p + 25 * len(g.get("names") or []) + 5 * len(g.get("platforms") or [])

def cap(text):
    return text[:1].upper() + text[1:] if text else text

def mode(text):
    return cap(re.sub(r" video game$", "", text or ""))

def genre(text):
    """Wikidata's genre labels without the trailing "video game" / "game" ("Adventure video game" -> "Adventure")."""
    t = re.sub(r" (video )?games?$", "", text or "")
    return cap(t or text)

def history_api():
    """The gatekeeper's address from the HISTORY_API setting (an https origin, nothing else), or None."""
    v = (os.environ.get("HISTORY_API") or "").strip().rstrip("/")
    return v if re.fullmatch(r"https://[a-z0-9.-]+(:\d+)?", v) else None

def build(db_path, data_root, out):
    if os.path.isdir(out): shutil.rmtree(out)
    here = os.path.dirname(os.path.abspath(__file__))
    shutil.copytree(os.path.join(here, "static"), out)
    for d in ("games", "search", "platform", "genre"): os.makedirs(f"{out}/data/{d}", exist_ok=True)

    hourly, daily, latest = read_players(data_root)
    store = read_store(data_root)
    headers = read_headers(data_root)
    with gzip.open(db_path, "rt", encoding="utf-8") as fh:
        header = json.loads(fh.readline())
        games = [json.loads(l) for l in fh if l.strip()]
    names = header.get("names", {})
    label = lambda q: names.get(q) or q
    # the LOLAS platform list (one platform per machine, LaunchBox names, systems as filters), when the file has it
    PL = (header.get("platform_list") or {}).get("platforms") or {}
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "platforms"))
    q_plat = {}
    if PL:
        import attach
        q_plat = attach.q_index(PL)
    plat_label = lambda q: PL[q_plat[q][0][0]]["name"] if q in q_plat else label(q)
    game_systems = {}       # game -> {platform name: [system names]}
    game_later = {}         # game -> {platform names it reached 10+ years after it first came out}

    reviews = dict(store)
    for g in games:   # reviews in the database fill any the hourly pass has not reached
        st = first_id(g, "steam")
        for s in g.get("scores") or []:
            if s.get("by") == STEAM and s.get("reviews") and st and st not in reviews:
                reviews[st] = (s.get("desc") or "", round(s["score"]), int(s["reviews"]))

    by_id = {g["id"]: g for g in games}
    steam_to_game = {}
    for g in games:
        for a in (g.get("ids") or {}).get("steam") or []:
            steam_to_game.setdefault(a, g["id"])

    shards = collections.defaultdict(dict)
    search = collections.defaultdict(list)
    platform_games = collections.defaultdict(list)
    card_sources = collections.Counter()
    pops = {g["id"]: popularity(g, reviews) for g in games}
    cards = {g["id"]: score_card(g) for g in games}
    years = {g["id"]: year_of(g) for g in games}
    pic_of = lambda g: ((g.get("art") or {}).get("igdb") or {}).get("artwork") or ((g.get("art") or {}).get("igdb") or {}).get("screenshot")
    item = lambda q: [q, by_id[q]["name"], years[q], first_id(by_id[q], "steam"), pic_of(by_id[q])]
    series_idx, dev_idx, genre_idx = (collections.defaultdict(list) for _ in range(3))
    for g in games:
        for x in g.get("series") or []:
            if isinstance(x, dict) and x.get("id"): series_idx[x["id"]].append(g["id"])
        for d in (g.get("dev") or [])[:2]: dev_idx[d].append(g["id"])
        for ge in g.get("genres") or []: genre_idx[ge].append(g["id"])
    for idx in (dev_idx, genre_idx):
        for lst in idx.values(): lst.sort(key=lambda q: -pops[q])
    for lst in series_idx.values(): lst.sort(key=lambda q: (years[q] or 9999, -pops[q]))
    notable = set(sorted(pops, key=lambda q: -pops[q])[:RELATED_FOR])

    def related(g):
        """Rows for the game page: more in the series, more from the developer, similar games."""
        q, out_rows, used = g["id"], {}, {g["id"]}
        ser = next((x["id"] for x in g.get("series") or [] if isinstance(x, dict) and len(series_idx.get(x.get("id"), [])) > 1), None)
        if ser:
            lst = series_idx[ser]
            if len(lst) > 12:   # long series: the games around this one
                i = lst.index(q); start = max(0, min(i - 6, len(lst) - 13)); lst = lst[start:start + 13]
            out_rows["series"] = [label(ser), [item(x) for x in lst if x != q][:12]]
            used |= set(lst)
        dv = (g.get("dev") or [None])[0]
        if dv and len(dev_idx.get(dv, [])) > 1:
            more = [x for x in dev_idx[dv][:30] if x not in used][:8]
            if more: out_rows["dev"] = [label(dv), [item(x) for x in more]]; used |= set(more)
        mine = set(g.get("genres") or [])
        if mine:
            plats = set(g.get("platforms") or [])
            score = collections.Counter()
            for ge in mine:
                for x in genre_idx[ge][:400]:
                    if x not in used: score[x] += 1
            ranked = sorted(score, key=lambda x: (-score[x], -bool(plats & set(by_id[x].get("platforms") or [])), -pops[x]))
            sim = [x for x in ranked if score[x] >= min(2, len(mine))][:8]
            if sim: out_rows["similar"] = [[item(x) for x in sim]]
        return out_rows

    for g in games:
        card = cards[g["id"]]
        if card: card_sources[card["source"]] += 1
        pop = pops[g["id"]]
        year = years[g["id"]]
        if PL:        # with the platform list, items it leaves out (cross-platform, personal computer...) list nothing
            plats = [PL[p]["name"] for p in g.get("plat") or [] if p in PL]
            per = collections.defaultdict(list)
            if "sysp" in g:          # systems per platform, worked out by the platform step (cabinets moved, etc.)
                for pid, names_ in g["sysp"].items():
                    if pid in PL: per[PL[pid]["name"]] = list(names_)
            else:
                for q in g.get("platforms") or []:
                    for pid, sn in q_plat.get(q, []):
                        if sn and pid in PL and sn not in per[PL[pid]["name"]]: per[PL[pid]["name"]].append(sn)
            if per: game_systems[g["id"]] = dict(per)
            if g.get("later"): game_later[g["id"]] = {PL[p]["name"] for p in g["later"] if p in PL}
        else:
            plats = [label(p) for p in g.get("platforms") or []]
        st = first_id(g, "steam")
        rec = {"id": g["id"], "name": g["name"], "year": year, "platforms": plats,
               "dev": [label(x) for x in g.get("dev") or []], "pub": [label(x) for x in g.get("pub") or []],
               "genres": [genre(label(x)) for x in g.get("genres") or []], "modes": [mode(label(x)) for x in g.get("modes") or []],
               "engine": [label(x) for x in g.get("engine") or []],
               "series": [label(s["id"]) for s in g.get("series") or [] if isinstance(s, dict)],
               "aka": [n for n in g.get("names") or [] if n != g["name"]][:6],
               "follows": [[q, by_id[q]["name"]] for q in g.get("follows") or [] if q in by_id],
               "followedBy": [[q, by_id[q]["name"]] for q in g.get("followedBy") or [] if q in by_id],
               "card": card, "links": links(g)}
        others = []
        for s in g.get("scores") or []:
            if s.get("by") == STEAM: continue
            outlet = OUTLET_NAMES.get(s["by"], label(s["by"]))
            if s.get("method") == OC_REC: outlet = "OpenCritic critics recommend"
            elif s.get("method") == OC_TOP: outlet = "OpenCritic top critic average"
            others.append([outlet, s.get("raw") or str(s.get("score")),
                           plat_label(s["platform"]) if s.get("platform") else None])
        rec["scores"] = others
        rel = g.get("released") or {}
        if len([p for p in rel if p]) > 1 or len(set(rel.values())) > 1:
            rec["releases"] = sorted(([plat_label(p) if p else "", y] for p, y in rel.items() if isinstance(y, int)), key=lambda r: (r[1], r[0]))
        if g.get("stores"): rec["stores"] = g["stores"]
        if g["id"] in game_later: rec["later"] = sorted(game_later[g["id"]])
        if g.get("cabinet"): rec["cabinet"] = g["cabinet"]
        if g["id"] in notable:
            r = related(g)
            if r: rec["related"] = r
        if g.get("compat"): rec["compat"] = [[COMPAT_NAMES.get(k, k), v] for k, v in g["compat"].items()]
        if g.get("awards"): rec["awards"] = [[label(a["id"]), a.get("year")] for a in g["awards"] if isinstance(a, dict)]
        if g.get("ttb"): rec["ttb"] = g["ttb"]
        if g.get("ra"): rec["ra"] = g["ra"]
        if g.get("recomp"): rec["recomp"] = g["recomp"]
        if g.get("players"): rec["maxPlayers"] = g["players"]      # number of players (not the Steam player history)
        if g.get("dates"):
            fd = min(g["dates"].values())
            if year and fd[:4] == str(year): rec["date"] = fd      # the earliest full date, if it is the first release
        ratings = [[sysname, label(q)] for key, sysname in (("rating_esrb", "ESRB"), ("rating_pegi", "PEGI"),
                   ("rating_usk", "USK"), ("rating_cero", "CERO")) for q in (g.get(key) or [])[:1]]
        if ratings: rec["ratings"] = ratings
        elif g.get("esrb"): rec["esrb"] = g["esrb"]
        if g.get("input"): rec["input"] = [label(q) for q in g["input"][:6]]
        art = (g.get("art") or {}).get("igdb")
        if art: rec["igdb"] = art
        if st:
            rec["steam"] = st
            if st in headers: rec["steamHeader"] = headers[st]
            if st in reviews:
                d, pct, total = reviews[st]
                rec["reviews"] = {"desc": d, "percent": pct, "total": total}
            if st in hourly or st in daily:
                rec["players"] = {"hourly": hourly.get(st, []), "daily": daily.get(st, [])[-DAILY_DAYS:]}
        shards[shard_of(g["id"])][g["id"]] = {k: v for k, v in rec.items() if v not in (None, [], {})}

        pic = (art or {}).get("artwork") or (art or {}).get("screenshot")
        entry = [g["id"], g["name"], year, plats[0] if plats else None, pop, [card["text"], card["colour"]] if card else 0, st, pic]
        seen = set()
        for n in [g["name"]] + [n for n in g.get("names") or [] if n.isascii()][:4]:
            for w in words(n):
                k = w[:2]
                if k not in seen:
                    seen.add(k); search[k].append(entry)
        alias = " ".join(sorted({fold(n) for n in g.get("names") or [] if n.isascii()} - {fold(g["name"])}))
        if alias: entry.append(alias)
        for p in plats: platform_games[p].append(g["id"])

    for n, part in shards.items():
        with open(f"{out}/data/games/{n}.json", "w", encoding="utf-8") as fh:
            json.dump(part, fh, ensure_ascii=False, separators=(",", ":"))
    for k, part in search.items():
        part.sort(key=lambda e: -e[4])
        with open(f"{out}/data/search/{k}.json", "w", encoding="utf-8") as fh:
            json.dump(part, fh, ensure_ascii=False, separators=(",", ":"))

    def row(q):
        """A list row: [id, name, year, score text, score colour, Steam ID, IGDB picture, first platform, popularity]."""
        g, c = by_id[q], cards[q]
        return [q, g["name"], years[q], c["text"] if c else None, c["colour"] if c else None, first_id(g, "steam"), pic_of(g),
                label((g.get("platforms") or [None])[0]) if g.get("platforms") else None, pops[q]]

    genre_list, by_name = [], collections.defaultdict(set)
    for ge, ids in genre_idx.items():   # "Action game" and "action video game" become one "Action" page
        by_name[genre(label(ge))].update(ids)
    for name, idset in by_name.items():
        if len(idset) < GENRE_MIN: continue
        ids = sorted(idset, key=lambda q: -pops[q]); s_ = slug(name)
        genre_list.append({"name": name, "slug": s_, "games": len(ids)})
        with open(f"{out}/data/genre/{s_}.json", "w", encoding="utf-8") as fh:
            json.dump({"name": name, "games": len(ids), "list": [row(q) for q in ids[:PLATFORM_LIST]]}, fh,
                      ensure_ascii=False, separators=(",", ":"))
    genre_list.sort(key=lambda x: -x["games"])
    with open(f"{out}/data/genres.json", "w", encoding="utf-8") as fh:
        json.dump(genre_list, fh, ensure_ascii=False, separators=(",", ":"))

    # emulators and frontends (catalog/tools.json), checked against our platform ids
    tools = {"emulators": [], "frontends": []}
    cat_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "tools.json")
    if os.path.exists(cat_path):
        cat = json.load(open(cat_path, encoding="utf-8"))
        for e in cat.get("emulators", []):
            e = dict(e); e["systems"] = [[sp, PL[sp]["name"]] for sp in e.get("systems", []) if sp in PL] if PL else []
            tools["emulators"].append(e)
        tools["frontends"] = cat.get("frontends", [])
        names = {e["id"]: e["name"] for e in cat.get("emulators", [])}
        plays = {e["id"]: set(e.get("systems", [])) for e in cat.get("emulators", [])}
        tools["best"] = {sp: [eid, names[eid]] for sp, eid in (cat.get("best") or {}).items()
                         if sp in PL and eid in names and sp in plays[eid]}
    with open(f"{out}/data/tools.json", "w", encoding="utf-8") as fh:
        json.dump(tools, fh, ensure_ascii=False, separators=(",", ":"))
    emus_for = collections.defaultdict(list)
    for e in tools["emulators"]:
        for sp, nm in e["systems"]: emus_for[nm].append([e["id"], e["name"]])
    plat_list = []
    by_pname = {v["name"]: v for v in PL.values()}
    for p, ids in platform_games.items():
        ids.sort(key=lambda q: -pops[q])
        s = slug(p)
        plat_list.append({"name": p, "slug": s, "games": len(ids)})
        sys_count = collections.Counter(x for q in ids for x in game_systems.get(q, {}).get(p, []))
        pick = ids[:PLATFORM_LIST]
        if sys_count:              # every system's best-known games make the page, so each filter has games
            have = set(pick)
            for x in sys_count:
                extra = [q for q in ids if x in game_systems.get(q, {}).get(p, []) and q not in have][:100]
                pick += extra; have.update(extra)
        # row: the 9 shared fields, then [10] systems on this platform, [11] 1 when it's a later release here
        rows = [row(q) + [game_systems.get(q, {}).get(p) or [], 1 if p in game_later.get(q, ()) else 0,
                          1 if by_id[q].get("ra") else 0] for q in pick]
        page = {"name": p, "games": len(ids), "list": rows}
        info = by_pname.get(p)
        if sys_count: page["systems"] = sys_count.most_common()
        if emus_for.get(p): page["emulators"] = emus_for[p]
        pid_ = next((k for k, v in PL.items() if v["name"] == p), None)
        if pid_: page["pid"] = pid_
        if pid_ and tools.get("best", {}).get(pid_): page["best"] = tools["best"][pid_]
        n_later = sum(1 for q in ids if p in game_later.get(q, ()))
        if n_later: page["later"] = n_later
        n_ra = sum(1 for q in ids if by_id[q].get("ra"))
        if n_ra: page["ra"] = n_ra
        if info:
            for k in ("type", "maker", "short", "stores"):
                if info.get(k): page[k] = info[k]
            if info.get("aka"): page["aka"] = info["aka"][:12]
        with open(f"{out}/data/platform/{s}.json", "w", encoding="utf-8") as fh:
            json.dump(page, fh, ensure_ascii=False, separators=(",", ":"))
    if PL:     # links to the old Wikidata-named platform pages keep working: old page name -> new one
        moved = {}
        for q, lst in q_plat.items():
            old, new = slug(label(q)), slug(PL[lst[0][0]]["name"])
            if old != new and old and label(q) != q: moved.setdefault(old, new)
        with open(f"{out}/data/platform_moved.json", "w", encoding="utf-8") as fh:
            json.dump(moved, fh, ensure_ascii=False, separators=(",", ":"))
    plat_list.sort(key=lambda x: -x["games"])
    with open(f"{out}/data/platforms.json", "w", encoding="utf-8") as fh:
        json.dump(plat_list, fh, ensure_ascii=False, separators=(",", ":"))

    utc, counts = latest
    top = []
    for appid, c in sorted(counts.items(), key=lambda kv: -kv[1]):
        q = steam_to_game.get(appid)
        if q: top.append([q, by_id[q]["name"], appid, c])
        if len(top) >= 100: break
    # trending: busy games whose players moved most against about a day ago
    up, down = [], []
    if utc:
        t1 = dt.datetime.strptime(utc, "%Y-%m-%dT%H:%MZ")
        for appid, c1 in counts.items():
            q = steam_to_game.get(appid)
            if not q: continue
            old = [(abs((t1 - dt.datetime.strptime(t, "%Y-%m-%dT%H:%MZ")).total_seconds() / 3600 - 24), c)
                   for t, c in hourly.get(appid, []) if 20 <= (t1 - dt.datetime.strptime(t, "%Y-%m-%dT%H:%MZ")).total_seconds() / 3600 <= 28]
            if not old: continue
            c0 = min(old)[1]
            if max(c0, c1) < TREND_MIN or c0 <= 0: continue
            pct = round(100 * (c1 - c0) / c0)
            (up if pct > 0 else down).append([q, by_id[q]["name"], appid, c1, pct])
        up.sort(key=lambda r: -r[4]); down.sort(key=lambda r: r[4])
    # new on Steam: games from Steam's new-release and coming-soon lists, busiest first
    new_ids = []
    p_new = f"{data_root}/steam_store_new.txt" if data_root else None
    if p_new and os.path.exists(p_new):
        new_ids = [l.strip() for l in open(p_new, encoding="utf-8") if l.strip().isdigit()]
    this_year = int(utc[:4]) if utc else dt.date.today().year
    fresh = [(a, steam_to_game[a]) for a in dict.fromkeys(new_ids)     # the lists also hold top sellers: new games only
             if a in steam_to_game and (years[steam_to_game[a]] or this_year) >= this_year - 1]
    fresh.sort(key=lambda aq: (-(counts.get(aq[0]) or 0), -pops[aq[1]]))
    new_on_steam = [[q, by_id[q]["name"], a, counts.get(a)] for a, q in fresh[:12]]
    # top rated: the best critic scores among well-known games
    rated = [q for q in cards if cards[q] and cards[q]["score"] >= 88 and pops[q] >= 600]
    rated.sort(key=lambda q: (-cards[q]["score"], -pops[q]))
    home = {"built": header.get("built"), "games": len(games), "cards": sum(card_sources.values()),
            "cardSources": [[s, card_sources.get(s, 0)] for s in ("metacritic", "opencritic", "gamerankings", "igdb")],
            "launchbox": len(header.get("launchbox") or {}), "steamGames": len(steam_to_game),
            "tracked": len(counts), "playersAt": utc, "platforms": plat_list[:8], "platformCount": len(plat_list),
            "mostPlayed": top, "withArt": sum(1 for g in games if (g.get("art") or {}).get("igdb")),
            "trending": {"up": up[:10], "down": down[:10]}, "newOnSteam": new_on_steam,
            "topRated": [row(q) for q in rated[:24]], "genres": genre_list[:12], "genreCount": len(genre_list)}
    # pictures for the home lists: Steam's real header address where it moved, IGDB artwork as the fallback
    home_apps = {r[2] for r in top + up[:10] + down[:10] + new_on_steam}
    home["headers"] = {a: headers[a] for a in home_apps if a in headers}
    home["pics"] = {a: pic_of(by_id[steam_to_game[a]]) for a in home_apps if a in steam_to_game and pic_of(by_id[steam_to_game[a]])}
    if top: home["featureHourly"] = hourly.get(top[0][2], [])[-48:]
    total = read_steam_total(data_root)
    if total: home["steamTotal"] = total
    # ROM lookup for people and frontends: data/crc/<first two hex digits>.json = {CRC32: [game id, name, [platforms]]}
    # (No-Intro / Redump checksums) and data/serial/<first character>.json = {disc or cartridge serial: [...]}
    def lookup_files(table, folder, bucket):
        groups = collections.defaultdict(dict)
        for k, q in table.items():
            g = by_id.get(q)
            if not g or not k: continue
            pl_ = g.get("plat") or []
            if folder == "mame": pl_ = sorted(pl_, key=lambda p: p not in ("arcade", "neogeo"))   # arcade first for set names
            plats_ = [PL[p]["name"] for p in pl_ if p in PL] if PL else [label(p) for p in g.get("platforms") or []]
            groups[bucket(k)][k] = [q, g["name"], plats_[:3]]
        os.makedirs(f"{out}/data/{folder}", exist_ok=True)
        for b, rows in groups.items():
            with open(f"{out}/data/{folder}/{b}.json", "w", encoding="utf-8") as fh:
                json.dump(rows, fh, ensure_ascii=False, separators=(",", ":"))
        return sum(len(v) for v in groups.values())
    n_crc = lookup_files({k.upper(): v for k, v in (header.get("crcs") or {}).items() if re.fullmatch(r"[0-9A-Fa-f]{8}", k)},
                         "crc", lambda k: k[:2])
    n_ser = lookup_files({re.sub(r"[^A-Z0-9]", "", k.upper()): v for k, v in (header.get("serials") or {}).items()},
                         "serial", lambda k: k[:1])
    n_mame = lookup_files({k: v for k, v in (header.get("mame") or {}).items() if re.fullmatch(r"[a-z0-9_]{1,24}", k)},
                          "mame", lambda k: k[:1])
    home["lookup"] = {"crc": n_crc, "serial": n_ser, "mame": n_mame}
    prog = read_progress(data_root)
    if prog: home["progress"] = prog
    # one small file for frontends: every platform with its names and ids elsewhere, and a spelling lookup
    keep = ("name", "launchbox", "type", "maker", "short", "since", "aka", "wikidata", "igdb", "igdb_slug", "mobygames",
            "mobygames_slug", "gamefaqs", "screenscraper", "tgdb", "libretro", "handles", "games")
    plat_export = {"about": "LOLAS platform list: our id -> names and ids in other databases and frontends. 'lookup' "
                            "turns a platform name into our id: lower-case it and keep only letters, digits and single spaces ('Sony PlayStation' -> 'sony playstation'). See FORMAT.md.",
                   "platforms": {pid: {k: v[k] for k in keep if k in v} for pid, v in PL.items()},
                   "lookup": (header.get("platform_list") or {}).get("lookup") or {}}
    with open(f"{out}/data/platform_ids.json", "w", encoding="utf-8") as fh:
        json.dump(plat_export, fh, ensure_ascii=False, separators=(",", ":"))
    # "sniff out a random game": a pool of well-known games with pictures
    pool = sorted((q for q in by_id if pic_of(by_id[q]) or by_id[q].get("ids", {}).get("steam")), key=lambda q: -pops[q])[:3000]
    with open(f"{out}/data/random.json", "w", encoding="utf-8") as fh:   # loaded only when someone asks for a random game
        json.dump(pool, fh, separators=(",", ":"))
    # big birthdays: the best-known games turning 10, 20, 25, 30 and 40 this year (release years only, no dates)
    this_year = int(str(home.get("built") or "")[:4] or 0) or __import__("datetime").datetime.utcnow().year
    bday = []
    for age in (10, 20, 25, 30, 40):
        picks = sorted((q for q in by_id if years[q] == this_year - age and (pic_of(by_id[q]) or first_id(by_id[q], "steam"))),
                       key=lambda q: -pops[q])[:6]
        if picks: bday.append([age, this_year - age, [item(q) for q in picks]])
    home["birthdays"] = bday
    # on this day: well-known games first released on this day of the year (full dates where Wikidata has them);
    # today's and tomorrow's lists, so the page can show whichever matches the visitor's own date
    first_date = {q: min(g["dates"].values()) for q, g in by_id.items() if g.get("dates")}
    today_utc = dt.datetime.now(dt.timezone.utc).date()
    otd = {}
    for d in (today_utc, today_utc + dt.timedelta(days=1)):
        md = d.strftime("%m-%d")
        picks = sorted((q for q, fd in first_date.items() if fd[5:] == md and int(fd[:4]) < d.year
                        and (pic_of(by_id[q]) or first_id(by_id[q], "steam"))), key=lambda q: -pops[q])[:8]
        if picks: otd[md] = [item(q) + [first_date[q][:4]] for q in picks]
    if otd: home["onThisDay"] = otd
    # version stamps, so browsers pick up new scripts and styles straight after a rebuild
    import hashlib
    idx = f"{out}/index.html"
    html = open(idx, encoding="utf-8").read()
    for f in ("app.js", "app.css"):
        v = hashlib.sha256(open(f"{out}/{f}", "rb").read()).hexdigest()[:10]
        html = html.replace(f'"{f}"', f'"{f}?v={v}"')
    # this build's stamp: the page asks for data files with it, so a refresh never mixes old and new data
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M")
    html = html.replace("<head>", f'<head>\n<meta name="lolas-build" content="{stamp}">', 1)
    open(idx, "w", encoding="utf-8").write(html)
    api = history_api()
    if api:   # the gatekeeper that hands out each game's full history (history-api/)
        home["historyApi"] = api
        idx = f"{out}/index.html"
        html = open(idx, encoding="utf-8").read().replace("connect-src 'self'", f"connect-src 'self' {api}")
        open(idx, "w", encoding="utf-8").write(html)
    with open(f"{out}/data/home.json", "w", encoding="utf-8") as fh:
        json.dump(home, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"site: {len(games)} games in {len(shards)} shards, {len(search)} search files, "
          f"{len(plat_list)} platforms, {len(top)} most played, players at {utc}")
    return home

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2], sys.argv[3])
