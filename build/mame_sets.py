# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""MAME set names for arcade games, from MAME's own source (GPL), so frontends can find a game from its ROM file name
(sf2.zip -> Street Fighter II).
  python build/mame_sets.py scan <MAME src/mame folder> <out.json>
  python build/mame_sets.py attach <lolas-db.jsonl.gz> <sets.json>
scan: every GAME() entry: {set: [parent or "", title, year]} (no BIOS sets, no mechanical/fruit machines).
attach: matches each main set (not a clone) to the one arcade game with that title, its release year within a year
when both are known; clones follow their main set. Adds to the game "ids": {"mame": [main sets]} and to the header
"mame": {set: game id} for every main set and clone. Set names and titles are facts; nothing else is kept.
"""
import collections, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "matching"))
from names import key

GAME = re.compile(r'\bGAMEL?\(\s*(\d{4}|\?{4})\s*,\s*(\w+)\s*,\s*(\w+)\s*,[^"\n]*"[^"\n]*"\s*,\s*"([^"\n]*)"\s*,\s*([^)\n]*)\)')
SKIP_FLAGS = re.compile(r"BIOS|MECHANICAL")
SET_NAME = re.compile(r"^[a-z0-9_]{1,24}$")

def scan(src):
    sets = {}
    for root, _, files in os.walk(src):
        for f in files:
            if not f.endswith(".cpp"): continue
            try: text = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
            except OSError: continue
            for year, name, parent, title, flags in GAME.findall(text):
                if SKIP_FLAGS.search(flags) or not SET_NAME.match(name): continue
                sets[name] = ["" if parent == "0" else parent, title, int(year) if year.isdigit() else 0]
    for name, v in sets.items():       # Neo Geo and other boards name their BIOS as "parent": that is no parent game
        if v[0] and v[0] not in sets: v[0] = ""
    return sets

def titles(t):
    """'Metal Slug - Super Vehicle-001' -> Metal Slug - Super Vehicle-001, then Metal Slug (the part before ' - ')."""
    t = re.sub(r"\s*\([^)]*\)", "", t)
    out = []
    for part in t.split(" / "):
        part = re.sub(r"^Vs\.\s*", "", part.strip())
        if part: out.append(part)
    return out + [p.split(" - ")[0].strip() for p in out if " - " in p]

def first_year(g):
    r = g.get("released") or {}
    return min(r.values()) if r else None

ARCADE = {"arcade", "neogeo"}

def match(sets, games):
    """Main sets first look among arcade (and Neo Geo) games; if none has the title, among all games, where the
    release year must then be exact (Wikidata sometimes leaves the arcade original off a game's platforms).
    Several games with the title: the one released within a year of the set is taken, if only one is."""
    by = {g["id"]: g for g in games}
    arc_index, all_index = collections.defaultdict(set), collections.defaultdict(set)
    for g in games:
        arcade = bool(ARCADE & set(g.get("plat") or []))
        for n in [g["name"]] + (g.get("names") or []):
            k = key(n)
            if not k: continue
            all_index[k].add(g["id"])
            if arcade: arc_index[k].add(g["id"])
    def pick(hits, year, exact):
        if year:
            near = {q for q in hits if (first_year(by[q]) is None and not exact) or
                    (first_year(by[q]) is not None and abs(first_year(by[q]) - year) <= (0 if exact else 1))}
        else:
            near = hits if not exact else set()
        return next(iter(near)) if len(near) == 1 else None
    main, stats = {}, collections.Counter()
    for name, (parent, title, year) in sets.items():
        if parent: continue
        q = None
        for t in titles(title):
            hits = arc_index.get(key(t), set())
            if hits: q = pick(hits, year, exact=False)
            else:
                hits = all_index.get(key(t), set())
                if hits: q = pick(hits, year, exact=True)
                if q: stats["arcade version not on Wikidata, exact year"] += 1
            if hits: break
        if not q: stats["no safe match"] += 1; continue
        main[name] = q
    allsets = dict(main)
    for name, (parent, title, year) in sets.items():
        if parent and parent in main: allsets[name] = main[parent]
    stats["main sets"], stats["clones"] = len(main), len(allsets) - len(main)
    return main, allsets, stats

def attach(db, sets_file):
    sets = json.load(open(sets_file, encoding="utf-8"))
    if len(sets) < 10000: print(f"MAME sets: only {len(sets)} sets read; database left as it was"); return
    with gzip.open(db, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        games = [json.loads(l) for l in f if l.strip()]
    main, allsets, stats = match(sets, games)
    per_game = collections.defaultdict(list)
    for name, q in main.items(): per_game[q].append(name)
    header["mame"] = dict(sorted(allsets.items()))
    header.setdefault("sources", {})["mame"] = {"use": "MAME set names for arcade games (sf2 -> Street Fighter II), "
                                                       "from MAME's source code (GPL-2.0+)", "url": "https://github.com/mamedev/mame"}
    tmp = db + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as out:
        out.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for g in games:
            ids = g.get("ids") or {}
            ids.pop("mame", None)
            if per_game.get(g["id"]): ids["mame"] = sorted(per_game[g["id"]])
            if ids: g["ids"] = ids
            out.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, db)
    arc = sum(1 for g in games if ARCADE & set(g.get("plat") or []))
    print(f"MAME sets: {len(per_game):,} games have set names ({arc:,} arcade and Neo Geo games in all); " + ", ".join(f"{k} {v:,}" for k, v in stats.items()))

if __name__ == "__main__":
    if sys.argv[1] == "scan":
        s = scan(sys.argv[2])
        if len(s) < 10000: sys.exit(f"MAME scan looks incomplete ({len(s)} sets)")
        json.dump(s, open(sys.argv[3], "w", encoding="utf-8"), separators=(",", ":"))
        print(f"MAME: {len(s):,} sets")
    else:
        attach(sys.argv[2], sys.argv[3])
