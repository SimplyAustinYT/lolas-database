# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Draft the platform cross-reference from what collect.py gathered.

  python tools/platforms/draft.py <collected folder> <out folder>
Writes xref.json (one entry per platform) and report.md (what joined, what clashed, what needs a decision).

One platform = one LaunchBox platform (its name is the display name). Every other source's systems are placed
under a platform by, strongest first:
  id     - an explicit link: the Wikidata item our LaunchBox map uses, an IGDB id, a libretro database name,
           the same short handle (nes, snes...) that another placed list uses
  name   - the full name, or LaunchBox's own alternate names, match exactly (ignoring case, punctuation, maker)
  alias  - Skyscraper's folder aliases; used only when nothing stronger places it and the alias is unique
A system that lands on two platforms is reported, never guessed. Nothing here touches the database.
"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "matching"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "build"))
from names import key

MAKERS = ("nintendo", "sega", "sony", "microsoft", "snk", "nec", "atari", "commodore", "amstrad", "acorn", "apple",
          "bandai", "coleco", "mattel", "magnavox", "philips", "fujitsu", "sharp", "sinclair", "tiger", "watara",
          "casio", "epoch", "emerson", "entex", "fairchild", "gce", "vtech", "tandy", "texas instruments", "ibm",
          "the 3do company", "panasonic", "hartung", "funtech", "nokia", "memorex", "konami", "ouya", "wow wee")

def load(folder, name, default=None):
    p = os.path.join(folder, name + ".json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default

def keys_of(name):
    """Name keys: as written, and with a leading maker dropped ('Nintendo Game Boy' -> 'game boy')."""
    if not name: return set()
    k = key(name)
    out = {k, k.replace(" ", "")}
    for m in MAKERS:
        if k.startswith(m + " ") and len(k) > len(m) + 3:
            r = k[len(m) + 1:]; out |= {r, r.replace(" ", "")}
    return {x for x in out if len(x) >= 2}

def libretro_keys(db):
    """'Sega - Mega Drive - Genesis' -> keys for 'Sega Mega Drive Genesis', 'Mega Drive', 'Genesis'."""
    parts = [p.strip() for p in db.split(" - ")]
    out = keys_of(" ".join(parts)) | keys_of(" ".join(parts[1:]))
    for p in parts[1:]: out |= keys_of(p)
    return out

class Placer:
    """Tracks which LaunchBox platform(s) each key, ID and handle points to."""
    def __init__(self, anchors):
        self.anchors = anchors                    # LB name -> entry
        self.by_name = collections.defaultdict(set)
        for lb, a in anchors.items():
            for n in [lb] + a["lb_alternates"]:
                for k in keys_of(n): self.by_name[k].add(lb)
        self.by = collections.defaultdict(lambda: collections.defaultdict(set))   # kind -> value -> {LB}

    def link(self, kind, value, lb):
        if value not in (None, "", []): self.by[kind][value].add(lb)

    def find(self, ids=(), names=(), aliases=()):
        """Returns (set of LB names, how) using the strongest evidence that exists."""
        hit = set()
        for kind, v in ids:
            hit |= self.by[kind].get(v, set())
        if hit: return hit, "id"
        for n in names:
            for k in (n if isinstance(n, set) else keys_of(n)): hit |= self.by_name.get(k, set())
        if hit: return hit, "name"
        for a in aliases:
            got = set()
            for k in keys_of(a): got |= self.by_name.get(k, set())
            if len(got) == 1: hit |= got
        return hit, ("alias" if hit else None)

TYPE_WORDS = [("arcade", "Arcade"), ("handheld", "Handheld"), ("portable", "Handheld"), ("computer", "Computer"),
              ("operating system", "PC / OS"), ("console", "Console"), ("mobile", "Mobile"), ("phone", "Mobile")]

def type_of(votes):
    c = collections.Counter()
    for v in votes:
        v = (v or "").lower()
        for w, t in TYPE_WORDS:
            if w in v: c[t] += 1; break
    return c.most_common(1)[0][0] if c else None

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", key(s)).strip("-")

def build(folder):
    ours = load(folder, "ours", {"launchbox_to_wikidata": {}, "used": []})
    lb_list = load(folder, "launchbox")
    aliases = json.load(open(os.path.join(HERE, "..", "..", "matching", "platform_aliases.json"), encoding="utf-8"))
    aliases.pop("_about", None)
    lbmap = ours["launchbox_to_wikidata"]
    if not lb_list:   # without Metadata.xml: the LaunchBox names our own map and alias file know
        lb_list = [{"Name": n} for n in sorted(set(lbmap) | set(aliases))]
    anchors = {}
    for r in lb_list:
        n = r["Name"]
        anchors[n] = {"name": n, "launchbox": n, "maker": r.get("Manufacturer"), "lb_category": r.get("Category"),
                      "lb_alternates": r.get("alternates", []) + aliases.get(n, []), "wikidata": list(lbmap.get(n, [])),
                      "igdb": [], "mobygames": [], "screenscraper": [], "tgdb": [], "gamefaqs": [], "libretro": [],
                      "handles": {}, "variants": [], "aka": set(), "type_votes": [r.get("Category")], "how": {}}
    P = Placer(anchors)
    report = collections.defaultdict(list)
    used = {u["q"]: u for u in ours["used"]}

    # Wikidata items: placed by our own LaunchBox map first, then by name
    wd = load(folder, "wikidata", {})
    q_to_lb = collections.defaultdict(set)
    for lb, qs in lbmap.items():
        if lb not in anchors:      # a frontend name in our map that isn't a LaunchBox platform (MAME, FBneo...)
            report["map_names_not_in_launchbox"].append((lb, qs)); continue
        for q in qs: q_to_lb[q].add(lb)
    for q in sorted(set(used) | set(q_to_lb)):
        info = wd.get(q, {"label": used.get(q, {}).get("label", "")})
        lbs = q_to_lb.get(q) or P.find(names=[info.get("label")] + info.get("aliases", []))[0]
        if not lbs:
            if used.get(q, {}).get("games", 0): report["wikidata_unplaced"].append((q, info.get("label"), used[q]["games"]))
            continue
        if len(lbs) > 1:
            report["wikidata_shared"].append((q, info.get("label"), sorted(lbs), used.get(q, {}).get("games", 0)))
        for lb in lbs:
            a = anchors[lb]
            if q not in a["wikidata"]: a["wikidata"].append(q)
            a["aka"] |= {info.get("label") or ""} | set(info.get("aliases", []))
            a["type_votes"] += info.get("types", [])
            if not a["maker"] and info.get("makers"): a["maker"] = info["makers"][0]
            for k in ("igdb", "mobygames", "gamefaqs"):
                for v in info.get(k, []):
                    if v not in a[k]: a[k].append(v)
            if len(lbs) == 1 and info.get("label") and key(info["label"]) not in keys_of(lb) and used.get(q, {}).get("games"):
                a["variants"].append({"name": info["label"], "wikidata": q, "games": used[q]["games"], "from": "wikidata"})
            P.link("q", q, lb)
            for v in info.get("igdb", []): P.link("igdb_slug", v, lb)

    # IGDB platforms: by the Wikidata IGDB slug, by our IGDB name -> Wikidata map, then by name
    try:
        from igdb import IGDB_PLATFORMS
    except Exception:
        IGDB_PLATFORMS = {}
    ig = load(folder, "igdb", [])
    for r in ig:
        ids = [("igdb_slug", r.get("slug"))]
        q = IGDB_PLATFORMS.get(r.get("name"))
        if q: ids.append(("q", q))
        lbs, how = P.find(ids=ids, names=[r.get("name"), r.get("alternative_name")])
        if len(lbs) != 1:
            if lbs: report["igdb_shared"].append((r["id"], r["name"], sorted(lbs)))
            continue
        a = anchors[next(iter(lbs))]
        a["igdb"].append(r["id"]); a["how"]["igdb"] = how
        a["short"] = a.get("short") or r.get("abbreviation")
        a["aka"] |= {r.get("name") or "", r.get("abbreviation") or "", r.get("alternative_name") or ""}
        a["type_votes"].append(r.get("type")); a["generation"] = r.get("generation")
        P.link("igdb", r["id"], a["launchbox"])

    # Playnite (names close to LaunchBox's, with IGDB ids and libretro database names)
    for r in load(folder, "playnite", []):
        lbs, how = P.find(ids=[("igdb", r.get("igdb"))], names=[r.get("name")])
        if len(lbs) != 1:
            report["playnite_unplaced" if not lbs else "playnite_shared"].append((r["id"], r["name"], sorted(lbs)))
            continue
        lb = next(iter(lbs)); a = anchors[lb]
        a["handles"]["playnite"] = r["id"]; a["aka"].add(r["name"]); a["how"]["playnite"] = how
        for db in r.get("libretro", []):
            if db not in a["libretro"]: a["libretro"].append(db)
            P.link("libretro", db, lb)
        if r.get("igdb") and r["igdb"] not in a["igdb"]: a["igdb"].append(r["igdb"]); P.link("igdb", r["igdb"], lb)

    # Skyscraper handles (the RetroPie / ES short names) with their scraper IDs
    idmap = {r["id"]: r for r in load(folder, "skyscraper_idmap", [])}
    for r in load(folder, "skyscraper_peas", []):
        lbs, how = P.find(ids=[("libretro", d) for d in r["libretro"]], names=[r["id"]], aliases=r["aliases"])
        if len(lbs) != 1:
            report["skyscraper_unplaced" if not lbs else "skyscraper_shared"].append((r["id"], sorted(lbs)))
            continue
        lb = next(iter(lbs)); a = anchors[lb]
        a["handles"].setdefault("es", [])
        if r["id"] not in a["handles"]["es"]: a["handles"]["es"].append(r["id"])
        a["how"].setdefault("skyscraper", how)
        P.link("handle", r["id"], lb)
        m = idmap.get(r["id"], {})
        for k in ("screenscraper", "mobygames", "tgdb"):
            if m.get(k) and m[k] not in a[k]: a[k].append(m[k])

    # The EmulationStation family: same handles, plus full names that become variant names
    for src in ("esde", "batocera", "retropie"):
        for r in load(folder, src, []):
            ids = [("handle", r["id"])] + [("handle", p) for p in r.get("platforms", []) + [r.get("platform"), r.get("group")] if p]
            nm = r.get("name") or ""
            names = [nm, f"{r.get('manufacturer', '')} {nm}".strip()]
            lbs, how = P.find(ids=ids[:1], names=names)
            if not lbs: lbs, how = P.find(ids=ids)
            if len(lbs) != 1:
                report[f"{src}_unplaced" if not lbs else f"{src}_shared"].append((r["id"], nm, sorted(lbs)))
                continue
            lb = next(iter(lbs)); a = anchors[lb]
            hs = a["handles"].setdefault("es", [])
            if r["id"] not in hs: hs.append(r["id"])
            P.link("handle", r["id"], lb)
            a["aka"].add(nm)
            if src == "batocera": a["type_votes"].append(r.get("hardware"))
            if how == "id" and nm and not (keys_of(nm) & keys_of(lb)) and not any(key(v["name"]) == key(nm) for v in a["variants"]):
                a["variants"].append({"name": nm, "es": r["id"], "from": src})

    # Finish: our ID, type, aka list with clashes removed
    owner = collections.defaultdict(set)
    for lb, a in anchors.items():
        a["aka"] |= set(a.pop("lb_alternates"))
        a["aka"] = {x.strip() for x in a["aka"] if x and x.strip() and key(x) != key(lb)}
        for x in a["aka"]: owner[key(x)].add(lb)
    clashes = {k: sorted(v) for k, v in owner.items() if len(v) > 1}
    taken, out = set(), {}
    for lb, a in sorted(anchors.items(), key=lambda kv: kv[0].lower()):
        es = a["handles"].get("es", [])
        pid = next((h for h in es if h not in taken and re.fullmatch(r"[a-z0-9]+", h)), None) or slug(lb)
        while pid in taken: pid += "-2"
        taken.add(pid)
        a["type"] = type_of(a.pop("type_votes"))
        a["aka"] = sorted(x for x in a["aka"] if key(x) not in clashes)
        a["games"] = sum(used.get(q, {}).get("games", 0) for q in a["wikidata"])
        out[pid] = {k: v for k, v in a.items() if v not in (None, [], {}, "")}
    report["aka_clashes"] = sorted(clashes.items())
    return out, report

def write_report(out, report, path):
    L = ["# Platform cross-reference draft", ""]
    n = len(out)
    cov = lambda k: sum(1 for p in out.values() if p.get(k))
    L.append(f"{n} platforms. With Wikidata: {cov('wikidata')}, IGDB: {cov('igdb')}, ES short name: "
             f"{sum(1 for p in out.values() if p.get('handles', {}).get('es'))}, Playnite: "
             f"{sum(1 for p in out.values() if p.get('handles', {}).get('playnite'))}, libretro: {cov('libretro')}, "
             f"ScreenScraper: {cov('screenscraper')}, MobyGames: {cov('mobygames')}, TheGamesDB: {cov('tgdb')}, "
             f"with variants: {cov('variants')}.")
    L.append("")
    for k, rows in sorted(report.items()):
        L.append(f"## {k} ({len(rows)})")
        for r in rows[:400]: L.append(f"- {r}")
        L.append("")
    open(path, "w", encoding="utf-8").write("\n".join(L))

def main(argv):
    folder, dest = argv[0], argv[1]
    os.makedirs(dest, exist_ok=True)
    out, report = build(folder)
    json.dump(out, open(os.path.join(dest, "xref.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_report(out, report, os.path.join(dest, "report.md"))
    print(open(os.path.join(dest, "report.md")).read()[:600])

if __name__ == "__main__":
    main(sys.argv[1:])
