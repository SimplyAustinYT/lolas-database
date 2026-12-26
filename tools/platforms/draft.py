# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Draft the platform cross-reference from what collect.py gathered.

  python tools/platforms/draft.py <collected folder> <out folder>
Writes xref.json (one entry per platform), decisions.md (only what needs a person) and report.md (everything).

Model
  platform  - one LaunchBox platform; its LaunchBox name is the display name. Wikidata items games use that no
              LaunchBox platform covers become extra platforms, named in LaunchBox's "Maker System" style.
  family    - platforms that are really one system (Arcade boards, Neo Geo AES/MVS, the MSX line) can share a
              family; families are only PROPOSED here, from evidence, and need a yes.
  variant   - a real model or regional name inside a platform (Famicom inside NES), from Wikidata items with games
              or the frontends' regional systems. Used as a filter, never as a separate platform.
  aka       - every other name the platform goes by in any source, minus names two platforms claim.
Every other source's system is placed by, strongest first:
  id     - an explicit link (our LaunchBox->Wikidata map, IGDB id or slug, libretro database name, a shared handle)
  name   - full name or LaunchBox alternate name matches (case, punctuation, a leading maker ignored)
  alias  - Skyscraper folder aliases, only when unique and nothing stronger exists
A system that lands on two platforms is never guessed: it becomes a family proposal or a report line.
"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "matching"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "build"))
from names import key

MAKERS = ("nintendo", "sega", "sony", "microsoft", "snk", "nec", "atari", "commodore", "amstrad", "acorn", "apple",
          "bandai", "coleco", "mattel", "magnavox", "philips", "fujitsu", "sharp", "sinclair", "tiger", "watara",
          "casio", "epoch", "emerson", "entex", "fairchild", "gce", "vtech", "tandy", "texas instruments", "ibm",
          "the 3do company", "panasonic", "hartung", "funtech", "nokia", "memorex", "konami", "ouya", "wow wee",
          "google", "thomson", "tangerine", "bit corporation", "rca", "tomy", "namco", "capcom", "taito", "sammy")
# Wikidata items games list that are not platforms: kinds of device, CPUs, services, "cross-platform"
NOT_PLATFORM_TYPES = ("integrated circuit", "microprocessor", "social networking", "website", "class of", "type of",
                      "video game genre", "concept", "computer hardware", "product category", "software category")
NOT_PLATFORM = {"Q16338", "Q68", "Q174666", "Q17517", "Q355", "Q177234", "Q1121542", "Q3783103", "Q203315", "Q5297",
                "Q667808", "Q7397", "Q11016", "Q10928179", "Q22645", "Q14656", "Q1797918"}
# Stores and download services: a store layer on top of a platform, never a platform of their own
STORES = {"Q337535": "Steam", "Q821067": "Virtual Console", "Q2014637": "WiiWare", "Q739711": "Epic Games Store",
          "Q2228253": "GOG.com", "Q1129036": "Xbox Live Arcade", "Q97295574": "Xbox Game Pass"}
VARIANT_NOISE = re.compile(r"\b(msu|install|hacks?|apps?|applications|steam|ports?|emulators?|homebrew|bios|"
                           r"widescreen|2 ?players|demos?|unlicensed|translations?)\b", re.I)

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

def split_names(names):
    """LaunchBox alternates sometimes hold a list: 'PSX, PSOne, PS'."""
    out = []
    for n in names:
        out += [p.strip() for p in n.split(",")] if n.count(",") >= 1 and len(n) < 60 else [n]
    return [n for n in out if n]

def name_forms(name):
    """(key, maker) pairs: the full name with maker None, and each form with a leading maker dropped tagged with
    that maker, so 'Nintendo Super System' -> ('super system', 'nintendo')."""
    if not name: return set()
    k = key(name)
    out = {(k, None), (k.replace(" ", ""), None)}
    for m in MAKERS:
        if k.startswith(m + " ") and len(k) > len(m) + 3:
            r = k[len(m) + 1:]; out |= {(r, m), (r.replace(" ", ""), m)}
    return {x for x in out if len(x[0]) >= 2}

class Placer:
    """Which platform(s) each name, ID and handle points to. A name with its maker dropped only matches a platform
    of the same maker, or one whose own name has no maker: 'Nintendo Super System' is never the 'Atari Super System'."""
    def __init__(self, maker_of=None):
        self.by_name = collections.defaultdict(set)      # key -> {(pid, maker dropped or None)}
        self.maker_of = maker_of or (lambda pid: "")      # the platform's own maker, as a key
        self.by = collections.defaultdict(lambda: collections.defaultdict(set))

    def add_names(self, pid, names, only_new=False):
        for n in names:
            for k, m in name_forms(n):
                if only_new and any(p != pid for p, _ in self.by_name.get(k, ())): continue
                self.by_name[k].add((pid, m))

    def link(self, kind, value, pid):
        if value not in (None, "", []): self.by[kind][value].add(pid)

    def _names(self, n):
        hit = set()
        for k, mq in name_forms(n):
            for pid, mt in self.by_name.get(k, ()):
                if mq is None or mq == mt or (mt is None and not self._other_maker(pid, mq)): hit.add(pid)
        return hit

    def _other_maker(self, pid, mq):
        own = self.maker_of(pid)
        return bool(own) and mq not in own

    def find(self, ids=(), names=(), aliases=()):
        hit = set()
        for kind, v in ids: hit |= self.by[kind].get(v, set())
        if hit: return hit, "id"
        for n in names: hit |= self._names(n)
        if hit: return hit, "name"
        for a in aliases:
            got = self._names(a)
            if len(got) == 1: hit |= got
        return hit, ("alias" if hit else None)

TYPE_WORDS = [("pinball", "Pinball"), ("arcade", "Arcade"), ("handheld", "Handheld"), ("portable", "Handheld"),
              ("mobile", "Mobile"), ("phone", "Mobile"), ("operating system", "PC / OS"), ("computer", "Computer"),
              ("console", "Console")]
LB_TYPE = {"Consoles": "Console", "Computers": "Computer", "Handhelds": "Handheld", "Arcade": "Arcade",
           "Mobile": "Mobile", "Pinball": "Pinball"}

def type_of(votes, lb_cat):
    if lb_cat in LB_TYPE: return LB_TYPE[lb_cat]
    c = collections.Counter()
    for v in votes:
        v = (v or "").lower()
        for w, t in TYPE_WORDS:
            if w in v: c[t] += 1; break
    return c.most_common(1)[0][0] if c else None

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", key(s)).strip("-")

def new_entry(name, **kw):
    e = {"name": name, "launchbox": None, "maker": None, "lb_category": None, "wikidata": [], "igdb": [],
         "igdb_slug": [], "mobygames": [], "mobygames_slug": [], "gamefaqs": [], "screenscraper": [], "tgdb": [],
         "libretro": [], "handles": {}, "variants": [], "names": set(), "type_votes": [], "how": {}}
    e.update(kw); return e

def add(lst, v):
    if v not in (None, "") and v not in lst: lst.append(v)

def build(folder):
    ours = load(folder, "ours", {"launchbox_to_wikidata": {}, "used": []})
    lb_list = load(folder, "launchbox") or []
    aliases = json.load(open(os.path.join(HERE, "..", "..", "matching", "platform_aliases.json"), encoding="utf-8"))
    aliases.pop("_about", None)
    lbmap, used = ours["launchbox_to_wikidata"], {u["q"]: u for u in ours["used"]}
    wd = load(folder, "wikidata", {})
    report = collections.defaultdict(list)
    plats = {}
    def maker_of(pid):
        e = plats.get(pid) or {}
        return key(" ".join([e.get("maker") or "", (e.get("launchbox") or "").split(" ")[0]]))
    P = Placer(maker_of)

    for r in lb_list:
        n = r["Name"]
        e = new_entry(n, launchbox=n, maker=r.get("Manufacturer"), lb_category=r.get("Category"),
                      names=set(split_names(r.get("alternates", []) + aliases.get(n, []))))
        plats[n] = e
        P.add_names(n, [n] + list(e["names"]))

    # 1. Wikidata items: by our LaunchBox map, then by name. Items on two platforms -> family evidence.
    q_to = collections.defaultdict(set)
    for lb, qs in lbmap.items():
        if lb not in plats: report["map_names_not_in_launchbox"].append((lb, len(qs))); continue
        if plats[lb]["lb_category"] == "Arcade" and lb != "Arcade" and len(qs) > 3:
            # the build lends a board platform (Sega Model 3) every arcade item so its games can match; for naming,
            # it keeps only items named after it and the rest stay with Arcade
            own = [q for q in qs if keys_of((wd.get(q) or {}).get("label")) & keys_of(lb)]
            report["arcade_board_items_left_with_arcade"].append((lb, len(qs) - len(own)))
            qs = own
        for q in qs: q_to[q].add(lb)
    shared = collections.defaultdict(list)          # frozenset(platforms) -> evidence
    for q in sorted(set(used) | set(q_to), key=lambda q: -used.get(q, {}).get("games", 0)):
        info = wd.get(q, {"label": used.get(q, {}).get("label", "")})
        games = used.get(q, {}).get("games", 0)
        label = info.get("label") or ""
        if q in STORES:
            if games: report["stores"].append((q, STORES[q], games, sorted(q_to.get(q, set()))))
            continue
        listed = info.get("igdb") or info.get("gamefaqs")        # game databases list it as a platform (web browser)
        if q in NOT_PLATFORM or (not listed and any(t in " ".join(info.get("types", [])).lower() for t in NOT_PLATFORM_TYPES)):
            if games: report["wikidata_not_platforms"].append((q, label, games, info.get("types", [])[:2]))
            continue
        pids = q_to.get(q) or P.find(names=[label] + info.get("aliases", []))[0]
        if not pids:
            # a parent item that is placed (Amiga 1200 -> Amiga) makes it a variant of that platform
            par = {p for x in info.get("parents", []) for p in (q_to.get(x) or P.by["q"].get(x) or set())}
            if len(par) == 1 and games:
                pid = next(iter(par))
                plats[pid]["variants"].append({"name": label or q, "wikidata": q, "games": games, "from": "wikidata parent"})
                add(plats[pid]["wikidata"], q); q_to[q].add(pid); P.link("q", q, pid)
                continue
            if games and label and (games >= 5 or info.get("igdb") or info.get("mobygames")):
                report["_new"].append((q, label, games, info)); continue
            if games and label:
                report["wikidata_minor_left_as_is"].append((q, label, games)); continue
            if games: report["wikidata_unlabelled"].append((q, games))
            continue
        if len(pids) > 1:
            shared[frozenset(pids)].append(f"Wikidata {q} {label} ({games} games)")
        for pid in pids:
            e = plats[pid]
            add(e["wikidata"], q); P.link("q", q, pid)
            e["names"] |= {label} | set(info.get("aliases", []))
            e["type_votes"] += info.get("types", [])
            if not e["maker"] and info.get("makers"): e["maker"] = info["makers"][0]
            for v in info.get("igdb", []): add(e["igdb_slug"], v); P.link("igdb_slug", v, pid)
            for v in info.get("mobygames", []): add(e["mobygames_slug"], v)
            for v in info.get("gamefaqs", []): add(e["gamefaqs"], v)
            if len(pids) == 1 and games and label and not (keys_of(label) & keys_of(pid)) and len(e["wikidata"]) > 1:
                e["variants"].append({"name": label, "wikidata": q, "games": games, "from": "wikidata"})

    # 2. Wikidata items no LaunchBox platform covers, with games: new platforms (named by IGDB / frontends later)
    by_label = {}
    for q, label, games, info in report.pop("_new", []):
        if key(label) in by_label:                       # two Wikidata items for one thing (BlackBerry OS)
            e = plats[by_label[key(label)]]; add(e["wikidata"], q); P.link("q", q, by_label[key(label)]); continue
        par = sorted({p for x in info.get("parents", []) for p in q_to.get(x, set())})
        if par: shared[frozenset(par + [f"wd:{q}"])].append(f"Wikidata {q} {label} is part of {', '.join(par)}")
        pid = f"wd:{q}"; by_label[key(label)] = pid
        maker = (info.get("makers") or [None])[0]
        plats[pid] = new_entry(label, maker=maker, wikidata=[q], names=set(info.get("aliases", [])),
                               type_votes=info.get("types", []), new=True, wd_label=label, wd_games=games)
        for v in info.get("igdb", []): add(plats[pid]["igdb_slug"], v); P.link("igdb_slug", v, pid)
        for v in info.get("mobygames", []): add(plats[pid]["mobygames_slug"], v)
        P.link("q", q, pid); P.add_names(pid, [label] + info.get("aliases", []), only_new=True)
    for pid, e in plats.items():       # what we now know about each platform also places later sources
        if not e.get("new"): P.add_names(pid, e["names"], only_new=True)

    # 3. IGDB
    try:
        from igdb import IGDB_PLATFORMS
    except Exception:
        IGDB_PLATFORMS = {}
    for r in load(folder, "igdb", []):
        ids = [("igdb_slug", r.get("slug"))] + ([("q", IGDB_PLATFORMS[r["name"]])] if r.get("name") in IGDB_PLATFORMS else [])
        pids, how = P.find(ids=ids, names=[r.get("name"), r.get("alternative_name")])
        if len(pids) > 1:
            shared[frozenset(pids)].append(f"IGDB {r['id']} {r['name']}"); continue
        if not pids: report["igdb_unplaced"].append((r["id"], r["name"], r.get("type"))); continue
        pid = next(iter(pids)); e = plats[pid]
        add(e["igdb"], r["id"]); add(e["igdb_slug"], r.get("slug")); e["how"].setdefault("igdb", how)
        P.link("igdb", r["id"], pid)
        if len(e["igdb"]) == 1:
            e["short"] = r.get("abbreviation"); e["generation"] = r.get("generation"); e["igdb_name"] = r.get("name")
            e["family_igdb"] = r.get("family")
        elif r.get("name") and not (keys_of(r["name"]) & keys_of(e["name"])):
            e["variants"].append({"name": r["name"], "igdb": r["id"], "from": "igdb"})
        e["names"] |= {r.get("name") or "", r.get("abbreviation") or "", r.get("alternative_name") or ""}
        e["type_votes"].append(r.get("type"))

    # 4. Playnite: IGDB ids and libretro database names
    for r in load(folder, "playnite", []):
        pids, how = P.find(ids=[("igdb", r.get("igdb"))], names=[r.get("name")])
        # a wrong IGDB id in Playnite's list (its Vectrex carries the Intellivision's): trust a name that is exactly
        # the platform's own LaunchBox name or alternate
        exact = (r.get("name") or "").strip().lower()
        by_name = {pid for pid in P.find(names=[r.get("name")])[0]
                   if exact in {plats[pid]["name"].lower()} | {a.strip().lower() for a in plats[pid]["names"]}}
        if how == "id" and len(by_name) == 1 and by_name != pids:
            report["playnite_igdb_id_disagrees"].append((r["id"], r["igdb"], sorted(pids), sorted(by_name)))
            pids, how = by_name, "name"
        if len(pids) != 1:
            if pids: shared[frozenset(pids)].append(f"Playnite {r['id']}")
            else: report["playnite_unplaced"].append((r["id"], r["name"]))
            continue
        pid = next(iter(pids)); e = plats[pid]
        e["handles"]["playnite"] = r["id"]; e["names"].add(r["name"]); e["how"].setdefault("playnite", how)
        e.setdefault("playnite_name", r["name"])
        for db in r.get("libretro", []): add(e["libretro"], db); P.link("libretro", db, pid)
        if r.get("igdb"): add(e["igdb"], r["igdb"]); P.link("igdb", r["igdb"], pid)

    # 5. Skyscraper handles + their ScreenScraper / MobyGames / TheGamesDB ids
    idmap = {r["id"]: r for r in load(folder, "skyscraper_idmap", [])}
    for r in load(folder, "skyscraper_peas", []):
        pids, how = P.find(ids=[("libretro", d) for d in r["libretro"]], names=[r["id"]], aliases=r["aliases"])
        if len(pids) != 1:
            if pids: report["skyscraper_on_several"].append((r["id"], sorted(pids)))
            else: report["skyscraper_unplaced"].append(r["id"])
            continue
        pid = next(iter(pids)); e = plats[pid]
        add(e["handles"].setdefault("es", []), r["id"]); e["how"].setdefault("skyscraper", how)
        P.link("handle", r["id"], pid)
        m = idmap.get(r["id"], {})
        for k in ("screenscraper", "mobygames", "tgdb"):
            if m.get(k): add(e[k], m[k])

    # 6. ES-DE, Batocera, RetroPie: handles, full names (used for naming new platforms) and regional variants
    for src in ("esde", "batocera", "retropie"):
        for r in load(folder, src, []):
            nm = r.get("name") or ""
            names = [nm, f"{r.get('manufacturer', '')} {nm}".strip()]
            pids, how = P.find(ids=[("handle", r["id"])], names=names)
            if not pids:
                # placed only through its parent platform tag (Batocera files game ports like doom, quake, flatpak
                # under "pc"): that is not a name for the platform, so it is reported and left out
                via, _ = P.find(ids=[("handle", p) for p in r.get("platforms", []) + [r.get("platform") or ""] if p])
                if via: report[f"{src}_ports_left_out"].append((r["id"], nm, sorted(via))); continue
            if len(pids) != 1:
                if pids: shared[frozenset(pids)].append(f"{src} {r['id']}")
                else: report[f"{src}_unplaced"].append((r["id"], nm))
                continue
            pid = next(iter(pids)); e = plats[pid]
            add(e["handles"].setdefault("es", []), r["id"]); P.link("handle", r["id"], pid)
            e["names"].add(nm)
            if src == "esde": e.setdefault("esde_name", nm)
            if src == "batocera": e["type_votes"].append(r.get("hardware"))
            if (how == "id" and nm and not VARIANT_NOISE.search(nm) and not (keys_of(nm) & keys_of(e["name"]))
                    and not (keys_of(nm) & {k for n in e["names"] - {nm} for k in keys_of(n)})):
                e["variants"].append({"name": nm, "es": r["id"], "from": src})

    # 7. Families proposed from shared evidence (never applied here)
    families = []
    for group, ev in sorted(shared.items(), key=lambda kv: -len(kv[1])):
        families.append({"platforms": sorted(plats[p]["name"] for p in group), "evidence": ev[:6], "n": len(ev)})
    arcade = sorted(e["name"] for e in plats.values() if e.get("lb_category") == "Arcade")
    families.insert(0, {"platforms": arcade, "evidence": ["LaunchBox files these under Arcade"], "n": len(arcade),
                        "proposal": "Arcade"})

    # 8. Finish: names for new platforms, our IDs, aka lists without clashes
    owner = collections.defaultdict(set)
    for pid, e in plats.items():
        e["names"] = {n.strip() for n in split_names(list(e["names"])) if n and n.strip()}
        for n in e["names"] | {e["name"]}: owner[key(n)].add(pid)
    clashes = {k for k, v in owner.items() if len(v) > 1}
    makers_k = set(MAKERS)
    taken, out = set(), {}
    ids_path = os.path.join(HERE, "ids.json")
    locked = json.load(open(ids_path, encoding="utf-8")) if os.path.exists(ids_path) else {}
    locked.pop("_about", None)
    order = sorted(plats.items(), key=lambda kv: (kv[1].get("new", False), kv[1]["name"].lower()))
    for pid, e in order:
        if e.get("new"):
            # LaunchBox has none: the frontends' full name (EmuMovies / HyperSpin use LaunchBox's, so the closest
            # open stand-in is ES-DE's "Maker System"), then Playnite's, then IGDB's with the maker, then Wikidata's
            base = e.get("esde_name") or e.get("playnite_name") or e.get("igdb_name") or e["name"]
            mk = key(e.get("maker") or "")
            known = next((m for m in MAKERS if re.search(rf"\b{re.escape(m)}\b", mk)), None)
            has_maker = any(key(base).startswith(m + " ") for m in MAKERS)
            e["name"] = base if (has_maker or not known or known in key(base)) else f"{known.title() if len(known) > 3 else known.upper()} {base}"
            e["name_from"] = "esde" if e.get("esde_name") else "playnite" if e.get("playnite_name") else \
                             "igdb" if e.get("igdb_name") else "wikidata"
        es = e["handles"].get("es", [])
        oid = locked.get(pid)                       # an id once given never changes (tools/platforms/ids.json)
        if not oid or oid in taken:
            oid = next((h for h in es if h not in taken and re.fullmatch(r"[a-z0-9]+", h)), None) or slug(e["name"])
        while oid in taken: oid += "-2"
        taken.add(oid)
        e["type"] = type_of(e.pop("type_votes"), e.get("lb_category"))
        aka = sorted(n for n in e.pop("names") if key(n) not in clashes and key(n) != key(e["name"])
                     and key(n) not in makers_k and len(n) <= 60 and not VARIANT_NOISE.search(n))
        e["aka"] = aka
        seen, vs = set(), []
        for v in sorted(e["variants"], key=lambda v: -(v.get("games") or 0)):
            if key(v["name"]) in seen: continue
            seen.add(key(v["name"])); vs.append(v)
        e["variants"] = vs
        e["games"] = sum(used.get(q, {}).get("games", 0) for q in e["wikidata"])
        # the year the platform itself came out: its busiest Wikidata item's date, else LaunchBox's release date
        main_q = max(e["wikidata"], key=lambda q: used.get(q, {}).get("games", 0), default=None)
        y = (wd.get(main_q) or {}).get("year") if main_q else None
        lbd = next((r.get("ReleaseDate", "")[:4] for r in lb_list if r["Name"] == e.get("launchbox")), "")
        if lbd.isdigit(): y = int(lbd)          # LaunchBox's date is the console's own launch, not a later model's
        if y: e["since"] = y
        e["key"] = pid
        out[oid] = {k: v for k, v in e.items()
                    if v not in (None, [], {}, "", set()) and (not k.endswith("_name") or k == "igdb_name")}
    report["aka_dropped_clashes"] = sorted(clashes)
    return out, report, families

LIST_FIELDS = ("wikidata", "igdb", "igdb_slug", "mobygames", "mobygames_slug", "gamefaqs", "screenscraper", "tgdb", "libretro")

def merge_into(target, src, as_system=True, store=False):
    for f in LIST_FIELDS:
        for v in src.get(f, []): add(target.setdefault(f, []), v)
    for h, v in src.get("handles", {}).items():
        if isinstance(v, list):
            for x in v: add(target.setdefault("handles", {}).setdefault(h, []), x)
        else: target.setdefault("handles", {}).setdefault(h, v)
    target["aka"] = sorted(set(target.get("aka", [])) | set(src.get("aka", [])) | {src["name"]} - {target["name"]})
    target.setdefault("variants", []).extend(src.get("variants", []))
    if as_system:
        target.setdefault("systems", []).append({k: src[k] for k in ("name", "launchbox", "games", "wikidata", "igdb", "short")
                                                 if src.get(k)} | ({"store": True} if store else {}))

def apply_decisions(out, decisions, report, qgames=None, sources=None):
    """Families become one platform (members kept as systems), stores become tags, then a name lookup is built."""
    qgames = qgames or {}
    seen = {}
    for oid in list(out):                       # two entries with one name (two Wikidata items for BlackBerry OS)
        k = key(out[oid]["name"])
        if k in seen and not out[oid].get("launchbox"):
            merge_into(out[seen[k]], out[oid], as_system=False); del out[oid]
        else: seen.setdefault(k, oid)
    by_lb = {p["launchbox"]: oid for oid, p in out.items() if p.get("launchbox")}
    by_name = {key(p["name"]): oid for oid, p in out.items()}
    find = lambda n: by_lb.get(n) or by_name.get(key(n))
    used_up = set()
    for fam in decisions.get("families", []):
        members = [(n, find(n)) for n in fam["members"]]
        missing = [n for n, oid in members if not oid]
        if missing: report["family_members_not_found"].append((fam["id"], missing))
        members = [(n, oid) for n, oid in members if oid]
        if not members: continue
        first = out[members[0][1]]
        fp = {"name": fam["name"], "launchbox": [out[o]["launchbox"] for _, o in members if out[o].get("launchbox")],
              "type": first.get("type"), "maker": first.get("maker"), "family": True, "aka": list(fam.get("aka", []))}
        for _, o in members: merge_into(fp, out[o])
        fp["games"] = sum(qgames.get(q, 0) for q in fp.get("wikidata", []))
        fp["key"] = fam["id"]
        used_up |= {o for _, o in members}
        out[fam["id"] if fam["id"] not in out or fam["id"] in used_up else fam["id"] + "-family"] = fp
    for o in used_up:
        if o in out and not out[o].get("family"): del out[o]
    for q, target in decisions.get("same_as", {}).items():     # another Wikidata item for the same platform
        home = next((o for o, p in out.items() if target in p.get("wikidata", [])), None)
        if home:
            for o in [o for o, p in out.items() if q in p.get("wikidata", []) and o != home]: del out[o]
            add(out[home]["wikidata"], q)
    for name, target in decisions.get("stores", {}).items():
        oid = find(name)
        if target and target not in out:
            report["store_target_missing"].append((name, target)); continue
        if oid and oid in out and not out[oid].get("family"):
            if target: merge_into(out[target], out[oid], store=True)
            del out[oid]
        if target: add(out[target].setdefault("stores", []), name)
    # name lookup for frontends: a platform's own names first (name, LaunchBox names, systems, short handles),
    # then its other names; a name two platforms claim at the same level is left out
    tiers = [collections.defaultdict(set), collections.defaultdict(set)]
    for oid, p in out.items():
        own = [p["name"]] + [s["name"] for s in p.get("systems", [])] + \
              ([p["launchbox"]] if isinstance(p.get("launchbox"), str) else p.get("launchbox", [])) + \
              p.get("handles", {}).get("es", [])
        other = p.get("aka", []) + p.get("libretro", []) + ([p["short"]] if p.get("short") else [])
        for t, names in ((0, own), (1, other)):
            for n in names:
                if n and key(n): tiers[t][key(n)].add(oid)
        for n in p.get("aka", []):                    # "Sony PlayStation Portable" is also "PlayStation Portable"
            for k in keys_of(n):
                if len(k) >= 3: tiers[1][k].add(oid)
        for n in own:                                # "Microsoft MSX" is also "MSX"
            for k in keys_of(n):
                if len(k) >= 3: tiers[1][k].add(oid)
    prefer = {key(k): v for k, v in decisions.get("lookup_prefer", {}).items()}
    lookup, clashes = {}, []
    for t in (0, 1):
        for k, v in sorted(tiers[t].items()):
            if k in lookup: continue
            if k in prefer and prefer[k] in out: lookup[k] = prefer[k]
            elif len(v) == 1: lookup[k] = next(iter(v))
            else: clashes.append((k, sorted(v)))
    for k, v in prefer.items():
        if v in out: lookup[k] = v
    for n, v in decisions.get("extra_names", {}).items():
        if v in out: lookup.setdefault(key(n), v)
        else: report["extra_name_target_missing"].append((n, v))
    # arcade boards the frontends list that nothing else placed are arcade systems
    if "arcade" in out:
        for r in (sources or {}).get("batocera", []):
            if r.get("hardware") == "arcade" and key(r["id"]) not in lookup and key(r.get("name", "")) not in lookup:
                lookup[key(r["id"])] = lookup[key(r["name"])] = "arcade"
                out["arcade"]["variants"].append({"name": r["name"], "es": r["id"], "from": "batocera"})
    for name, target in decisions.get("stores", {}).items():       # a store name finds the platform it sells for
        if target in out: lookup.setdefault(key(name), target)
    clashes = [c for c in clashes if c[0] not in lookup]
    report["lookup_names_left_out_two_owners"] = clashes
    return out, lookup

def write_reports(out, report, families, dest):
    cov = lambda f: sum(1 for p in out.values() if f(p))
    n = len(out); lb = cov(lambda p: p.get("launchbox")); new = n - lb
    summary = (f"{n} platforms: {lb} LaunchBox platforms and {new} more that games use but LaunchBox lacks. "
               f"Linked to Wikidata {cov(lambda p: p.get('wikidata'))}, IGDB {cov(lambda p: p.get('igdb'))}, "
               f"MobyGames {cov(lambda p: p.get('mobygames') or p.get('mobygames_slug'))}, ScreenScraper "
               f"{cov(lambda p: p.get('screenscraper'))}, TheGamesDB {cov(lambda p: p.get('tgdb'))}, GameFAQs "
               f"{cov(lambda p: p.get('gamefaqs'))}, libretro {cov(lambda p: p.get('libretro'))}, EmulationStation short "
               f"name {cov(lambda p: p.get('handles', {}).get('es'))}, Playnite {cov(lambda p: p.get('handles', {}).get('playnite'))}. "
               f"{cov(lambda p: p.get('variants'))} have variants, "
               f"{sum(len(p.get('aka', [])) for p in out.values())} also-known-as names in all.")
    L = ["# Platform cross-reference: full report", "", summary, ""]
    for k, rows in sorted(report.items()):
        L += [f"## {k} ({len(rows)})"] + [f"- {r}" for r in rows[:500]] + [""]
    open(os.path.join(dest, "report.md"), "w", encoding="utf-8").write("\n".join(L))
    D = ["# Platform decisions", "", summary, "", "## Proposed families (one platform with variants?)", ""]
    if not families: D.append("All decided (tools/platforms/decisions.json). Anything new would be listed here.")
    for f in families:
        D.append(f"- {' + '.join(f['platforms'][:12])}{' …' if len(f['platforms']) > 12 else ''} ({f['n']} links: "
                 f"{'; '.join(f['evidence'][:3])})")
    D += ["", "## New platforms (games use them, LaunchBox has no platform)", ""]
    for oid, p in sorted(out.items(), key=lambda kv: -kv[1].get("games", 0)):
        if not p.get("launchbox"): D.append(f"- {p['name']} [{oid}] - {p.get('games', 0)} games, name from {p.get('name_from')}")
    open(os.path.join(dest, "decisions.md"), "w", encoding="utf-8").write("\n".join(D))
    return summary

def main(argv):
    folder, dest = argv[0], argv[1]
    os.makedirs(dest, exist_ok=True)
    out, report, families = build(folder)
    dec = os.path.join(HERE, "decisions.json")
    lookup = {}
    if os.path.exists(dec):
        qgames = {u["q"]: u["games"] for u in load(folder, "ours", {"used": []})["used"]}
        out, lookup = apply_decisions(out, json.load(open(dec, encoding="utf-8")), report, qgames,
                                      {"batocera": load(folder, "batocera", [])})
        families = []
    stores = {q: v for q, v in (json.load(open(dec, encoding="utf-8")).get("store_items", {}) if os.path.exists(dec) else {}).items()
              if v[0] is None or v[0] in out}
    json.dump({"platforms": out, "lookup": lookup, "store_items": stores}, open(os.path.join(dest, "xref.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(write_reports(out, report, families, dest))

if __name__ == "__main__":
    main(sys.argv[1:])
