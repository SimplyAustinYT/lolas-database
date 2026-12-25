# SPDX-License-Identifier: GPL-3.0-only
"""Build the gatekeeper's private shards from the player history.

  python history-api/build.py <player data folder> <out folder>

Reads <data>/daily/steam/*.csv (day,key,min,avg,max,samples) and writes <out>/h/<n>.json:
{"<app ID>": [[day, avg, peak], ...]} for app IDs whose number % 1000 == n.
"""
import collections, csv, glob, json, os, sys

SHARDS = 1000

def build(data, out):
    daily = collections.defaultdict(list)
    for f in sorted(glob.glob(f"{data}/daily/steam/*.csv")):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                try: daily[r["key"]].append([r["day"], int(float(r["avg"])), int(float(r["max"]))])
                except (KeyError, TypeError, ValueError): pass
    shards = collections.defaultdict(dict)
    for app, rows in daily.items():
        if app.isdigit():
            rows.sort()
            shards[int(app) % SHARDS][app] = rows
    os.makedirs(f"{out}/h", exist_ok=True)
    for n in range(SHARDS):
        with open(f"{out}/h/{n}.json", "w", encoding="utf-8") as fh:
            json.dump(shards.get(n, {}), fh, separators=(",", ":"))
    print(f"history shards: {len(daily):,} games, {sum(len(v) for v in daily.values()):,} days")
    return len(daily)

if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2])
