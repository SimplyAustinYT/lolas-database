# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Turn the hourly job's steam_store.csv (data branch) into scores for the database.

  python build/steam_scores.py <steam_store.csv> <build/out folder>
Writes steam_store.json: {"Q...": [Metacritic score from the Steam page (platform: Windows),
Steam user rating (method "users", only with 10+ reviews)]}. A Steam ID shared by two games is skipped.
Also writes steam_only.json: games that are on Steam (type "game") but have no Wikidata item, built
from the store facts (name, year, developers, publishers, genres, systems), with id "steam:<app ID>".
"""
import collections, csv, json, os, sys

METACRITIC, STEAM, WINDOWS = "Q150248", "Q337535", "Q1406"
SYSTEMS = {"windows": "Q1406", "mac": "Q14116", "linux": "Q388"}   # Microsoft Windows, macOS, Linux on Wikidata
SPLIT = " | "
MIN_REVIEWS = 10

def scores_for(row):
    out = []
    if row.get("mc", "").isdigit() and 0 < int(row["mc"]) <= 100:
        out.append({"by": METACRITIC, "score": int(row["mc"]), "raw": f"{row['mc']}/100", "platform": WINDOWS, "src": "steam"})
    tot = int(row["total"]) if (row.get("total") or "").isdigit() else 0
    if tot >= MIN_REVIEWS:
        pct = round(100 * int(row.get("positive") or 0) / tot)
        if pct > 0:
            out.append({"by": STEAM, "score": pct, "raw": f"{pct}% positive", "method": "users", "reviews": tot,
                        "desc": row.get("review_desc") or "", "src": "steam"})
    return out

def steam_only_game(row):
    """A database entry for a Steam game with no Wikidata item, or None (not a game, or no name)."""
    name = (row.get("name") or "").strip()
    if row.get("type") != "game" or not name: return None
    split = lambda v: [x for x in (v or "").split(SPLIT) if x]
    g = {"id": f"steam:{row['appid']}", "name": name, "names": [name],
         "platforms": [SYSTEMS[o] for o in split(row.get("os")) if o in SYSTEMS] or [WINDOWS],
         "ids": {"steam": [str(row["appid"])]}, "src": "steam"}
    if (row.get("year") or "").isdigit() and 1940 <= int(row["year"]) <= 2040: g["released"] = {"": int(row["year"])}
    for key, field in (("dev", "dev"), ("pub", "pub"), ("genres", "genres")):
        if split(row.get(field)): g[key] = split(row.get(field))
    sc = scores_for(row)
    if sc: g["scores"] = sc
    return g

def main(csv_path, out):
    owners = collections.defaultdict(list)
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            for s in g.get("ids", {}).get("steam", []): owners[str(s)].append(g["id"])
    result, rows, shared, only = {}, 0, 0, []
    if os.path.exists(csv_path):
        for row in csv.DictReader(open(csv_path, encoding="utf-8")):
            rows += 1
            q = owners.get(row["appid"], [])
            if not q:
                g = steam_only_game(row)
                if g: only.append(g)
                continue
            if len(q) != 1: shared += len(q) > 1; continue
            sc = scores_for(row)
            if sc: result.setdefault(q[0], []).extend(sc)
    json.dump(result, open(f"{out}/steam_store.json", "w", encoding="utf-8"), separators=(",", ":"))
    json.dump(only, open(f"{out}/steam_only.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    mc = sum(1 for v in result.values() if any(s["by"] == METACRITIC for s in v))
    print(f"steam store: {rows:,} games checked so far, {len(result):,} games given scores "
          f"({mc:,} with Metacritic), {shared} shared Steam IDs skipped, {len(only):,} Steam-only games added")

if __name__ == "__main__":
    main(*sys.argv[1:])
