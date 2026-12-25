# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Put the platform cross-reference into the database file.

  python tools/platforms/attach.py <lolas-db.jsonl.gz> <xref.json> [mame_cabinets.json]
Adds, without changing anything already there:
  header "platform_list": {"platforms": {id: entry}, "lookup": {name key: id}}
  each game "plat": [our platform ids], "sys": [system / variant names inside them, where known],
            "sysp": {platform id: [system names]}, "later": [platform ids it reached 10+ years after it first came out],
            "cabinet": [cabinets that ran this console game in arcades, when that's its only arcade release],
            "stores": [store names, where Wikidata lists a store as the platform]
The file is rewritten in place only when everything worked.
"""
import gzip, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "matching"))
from names import key

# Wikidata's general "arcade" items, and its items for cabinets that played unchanged console cartridges
GENERIC_ARCADE = {"Q192851", "Q113726751", "Q15613992", "Q1349717"}
CABINET_ITEMS = {"Q370601": "PlayChoice-10", "Q909092": "Nintendo Super System", "Q388384": "Sega Mega-Tech"}
MINI = re.compile(r"\b(mini|classic edition|classic mini|classic console)\b", re.I)
LATER_YEARS = 10      # on a platform 10+ years after the game first came out: a later release (Virtual Console...)

KEEP = ("name", "launchbox", "type", "maker", "short", "generation", "family", "since", "systems", "variants", "stores", "aka",
        "wikidata", "igdb", "igdb_slug", "mobygames", "mobygames_slug", "gamefaqs", "screenscraper", "tgdb", "libretro",
        "handles", "games")

def q_index(platforms):
    """Wikidata item -> [(platform id, system or variant name or None)]."""
    idx = {}
    for pid, p in platforms.items():
        # mini re-release consoles (NES Classic Edition, Mega Drive Mini) are re-releases, not models of the machine
        named = {v["wikidata"]: v["name"] + (" (re-release console)" if MINI.search(v["name"]) else "")
                 for v in p.get("variants", []) if v.get("wikidata")}
        systems = p.get("systems", [])
        main = set(systems[0].get("wikidata", [])) if systems else set()
        for q in p.get("wikidata", []):
            sysname = named.get(q)
            if not sysname and systems and q not in main:
                sysname = next((s["name"] for s in systems if q in s.get("wikidata", [])), None)
            lst = idx.setdefault(q, [])
            if pid not in [x[0] for x in lst]: lst.append((pid, sysname))
    return idx

class Cabinets:
    """MAME's lists (mame_cabinets.py): console games that also ran in PlayChoice-10, Super System, Super Famicom
    Box, Mega-Tech or Mega Play cabinets, and every real arcade title."""
    def __init__(self, data):
        self.titles = {}
        for name, c in (data or {}).get("cabinets", {}).items():
            for t in c["titles"]:
                self.titles.setdefault(key(t), []).append((name, c["console"].split()))
        self.arcade = {key(t) for t in (data or {}).get("arcade_titles", [])}

    def has_arcade_original(self, game):
        return bool({key(n) for n in [game.get("name", "")] + (game.get("names") or []) if n} & self.arcade)

    def console_only(self, game, plat):
        """[(cabinet, console platform id)] when the game is a console game that reached arcades only in such a
        cabinet: no arcade board in Wikidata, no real arcade version in MAME, and the game is on that console."""
        if self.has_arcade_original(game): return []
        keys = {key(n) for n in [game.get("name", "")] + (game.get("names") or []) if n}
        out = []
        for k in keys:
            for cab, consoles in self.titles.get(k, []):
                for c in consoles:
                    if c in plat and (cab, c) not in out: out.append((cab, c)); break
        return out

def later_releases(game, plat, idx, platforms):
    """Platforms the game reached 10+ years after it first came out (re-releases: Virtual Console, Switch Online,
    Arcade Archives, PC collections). Dated by the game's own release on that platform, else the platform's launch."""
    rel = {q: y for q, y in (game.get("released") or {}).items() if isinstance(y, int)}
    if not rel: return []
    first = min(rel.values())
    out = []
    for pid in plat:
        if pid == "arcade": continue
        mine = [rel[q] for q in game.get("platforms") or [] if q in rel and any(p == pid for p, _ in idx.get(q, []))]
        when = min(mine) if mine else platforms.get(pid, {}).get("since")
        if when and when - first >= LATER_YEARS: out.append(pid)
    return out

def tag_all(game, idx, stores, cabinets, platforms):
    """plat, sys, stores, and per-platform systems, cabinet moves and later releases for one game."""
    plat, sysn, shop = tag(game, idx, stores)
    sysp = {}
    for q in game.get("platforms") or []:
        for pid, sn in idx.get(q, []):
            if sn and sn not in sysp.setdefault(pid, []): sysp[pid].append(sn)
    moved = []
    if cabinets and "arcade" in plat:
        arc_qs = [q for q in game.get("platforms") or [] if any(p == "arcade" for p, _ in idx.get(q, []))]
        boards = [q for q in arc_qs if q not in GENERIC_ARCADE and q not in CABINET_ITEMS]
        if not boards:
            hits = cabinets.console_only(game, plat)
            if not cabinets.has_arcade_original(game):
                hits += [(CABINET_ITEMS[q], c) for q in arc_qs if q in CABINET_ITEMS
                         for c in ("nes", "snes", "megadrive", "mastersystem") if c in plat][:1]
            if hits:
                plat = [p for p in plat if p != "arcade"]
                sysp.pop("arcade", None)
                for cab, console in hits:
                    label = f"{cab} (arcade cabinet)"
                    if label not in sysp.setdefault(console, []): sysp[console].append(label)
                    if cab not in moved: moved.append(cab)
                sysn = [s for s in sysn if any(s in v for v in sysp.values())] + \
                       [f"{c} (arcade cabinet)" for c in moved if f"{c} (arcade cabinet)" not in sysn]
    later = later_releases(game, plat, idx, platforms)
    return plat, sysn, shop, {k: v for k, v in sysp.items() if v and k in plat}, moved, later

def tag(game, idx, stores=None):
    plat, sysn, shop = [], [], []
    for q in game.get("platforms") or []:
        if stores and q in stores:                 # a store: the platform it sells for, plus a store tag
            target, name = stores[q]
            if target and target not in plat: plat.append(target)
            if name not in shop: shop.append(name)
            continue
        for pid, s in idx.get(q, []):
            if pid not in plat: plat.append(pid)
            if s and s not in sysn: sysn.append(s)
    return (plat, sysn, shop) if stores is not None else (plat, sysn)

def main(db, xref_path, cabinets_path=None):
    xref = json.load(open(xref_path, encoding="utf-8"))
    cabinets = Cabinets(json.load(open(cabinets_path, encoding="utf-8"))) \
        if cabinets_path and os.path.exists(cabinets_path) else None
    platforms = {pid: {k: p[k] for k in KEEP if k in p} for pid, p in xref["platforms"].items()}
    idx = q_index(platforms)
    tmp = db + ".tmp"
    tagged = total = n_moved = n_later = 0
    with gzip.open(db, "rt", encoding="utf-8") as src, gzip.open(tmp, "wt", encoding="utf-8") as dst:
        header = json.loads(src.readline())
        header["platform_list"] = {"platforms": platforms, "lookup": xref.get("lookup", {}),
                                   "stores": xref.get("store_items", {}),
                                   "about": "LOLAS platform list: LaunchBox names first, one platform per machine, "
                                            "systems/variants as filters, stores as tags. See FORMAT.md."}
        dst.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for line in src:
            if not line.strip(): continue
            g = json.loads(line); total += 1
            plat, sysn, shop, sysp, moved, later = tag_all(g, idx, xref.get("store_items", {}), cabinets, platforms)
            if plat: g["plat"] = plat; tagged += 1
            if sysn: g["sys"] = sysn
            if sysp: g["sysp"] = sysp
            if shop: g["stores"] = shop
            if moved: g["cabinet"] = moved; n_moved += 1
            if later: g["later"] = later; n_later += 1
            dst.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    lb = sum(1 for p in platforms.values() if p.get("launchbox"))
    if lb < 150 or tagged < 0.85 * total:          # LaunchBox unreachable or a broken draft: keep the file as it was
        os.remove(tmp)
        sys.exit(f"platform list not attached: {lb} LaunchBox platforms, {tagged:,} of {total:,} games tagged")
    os.replace(tmp, db)
    print(f"platform list: {len(platforms)} platforms, {len(xref.get('lookup', {}))} lookup names; "
          f"{tagged:,} of {total:,} games tagged; {n_moved} console games moved off Arcade (cabinet versions only); "
          f"{n_later:,} games with later releases")
    return tagged, total

if __name__ == "__main__":
    main(*sys.argv[1:4])
