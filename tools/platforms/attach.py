# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Put the platform cross-reference into the database file.

  python tools/platforms/attach.py <lolas-db.jsonl.gz> <xref.json>
Adds, without changing anything already there:
  header "platform_list": {"platforms": {id: entry}, "lookup": {name key: id}}
  each game "plat": [our platform ids], "sys": [system / variant names inside them, where known],
            "stores": [store names, where Wikidata lists a store as the platform]
The file is rewritten in place only when everything worked.
"""
import gzip, json, os, sys

KEEP = ("name", "launchbox", "type", "maker", "short", "generation", "family", "systems", "variants", "stores", "aka",
        "wikidata", "igdb", "igdb_slug", "mobygames", "mobygames_slug", "gamefaqs", "screenscraper", "tgdb", "libretro",
        "handles", "games")

def q_index(platforms):
    """Wikidata item -> [(platform id, system or variant name or None)]."""
    idx = {}
    for pid, p in platforms.items():
        named = {v["wikidata"]: v["name"] for v in p.get("variants", []) if v.get("wikidata")}
        systems = p.get("systems", [])
        main = set(systems[0].get("wikidata", [])) if systems else set()
        for q in p.get("wikidata", []):
            sysname = named.get(q)
            if not sysname and systems and q not in main:
                sysname = next((s["name"] for s in systems if q in s.get("wikidata", [])), None)
            lst = idx.setdefault(q, [])
            if pid not in [x[0] for x in lst]: lst.append((pid, sysname))
    return idx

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

def main(db, xref_path):
    xref = json.load(open(xref_path, encoding="utf-8"))
    platforms = {pid: {k: p[k] for k in KEEP if k in p} for pid, p in xref["platforms"].items()}
    idx = q_index(platforms)
    tmp = db + ".tmp"
    tagged = total = 0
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
            plat, sysn, shop = tag(g, idx, xref.get("store_items", {}))
            if plat: g["plat"] = plat; tagged += 1
            if sysn: g["sys"] = sysn
            if shop: g["stores"] = shop
            dst.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    lb = sum(1 for p in platforms.values() if p.get("launchbox"))
    if lb < 150 or tagged < 0.85 * total:          # LaunchBox unreachable or a broken draft: keep the file as it was
        os.remove(tmp)
        sys.exit(f"platform list not attached: {lb} LaunchBox platforms, {tagged:,} of {total:,} games tagged")
    os.replace(tmp, db)
    print(f"platform list: {len(platforms)} platforms, {len(xref.get('lookup', {}))} lookup names; "
          f"{tagged:,} of {total:,} games tagged")
    return tagged, total

if __name__ == "__main__":
    main(*sys.argv[1:3])
