# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Turn the hourly job's steam_store.csv (data branch) into scores for the database.

  python build/steam_scores.py <steam_store.csv> <build/out folder>
Writes steam_store.json: {"Q...": [Metacritic score from the Steam page (platform: Windows),
Steam user rating (method "users", only with 10+ reviews)]}. A Steam ID shared by two games is skipped.
"""
import collections, csv, json, os, sys

METACRITIC, STEAM, WINDOWS = "Q150248", "Q337535", "Q1406"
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

def main(csv_path, out):
    owners = collections.defaultdict(list)
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            for s in g.get("ids", {}).get("steam", []): owners[str(s)].append(g["id"])
    result, rows, shared = {}, 0, 0
    if os.path.exists(csv_path):
        for row in csv.DictReader(open(csv_path, encoding="utf-8")):
            rows += 1
            q = owners.get(row["appid"], [])
            if len(q) != 1: shared += len(q) > 1; continue
            sc = scores_for(row)
            if sc: result.setdefault(q[0], []).extend(sc)
    json.dump(result, open(f"{out}/steam_store.json", "w", encoding="utf-8"), separators=(",", ":"))
    mc = sum(1 for v in result.values() if any(s["by"] == METACRITIC for s in v))
    print(f"steam store: {rows:,} games checked so far, {len(result):,} games given scores "
          f"({mc:,} with Metacritic), {shared} shared Steam IDs skipped")

if __name__ == "__main__":
    main(*sys.argv[1:])
