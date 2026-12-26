# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Steam's own totals once an hour: everyone signed in, and everyone in a game.

  python players/steam_total.py <data folder>
Reads Valve's public stats (https://www.valvesoftware.com/about/stats: {"users_online": "33,011,398",
"users_ingame": "9,453,874"}) and adds one line to <data folder>/steam_total.csv (utc, online, ingame).
It is kept apart from the per-game samples, so if Steam changes or drops this page only the totals stop.
"""
import csv, datetime as dt, json, os, sys, time, urllib.request

URL = "https://www.valvesoftware.com/about/stats"
UA = {"User-Agent": "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"}
FIELDS = ["utc", "online", "ingame"]

def parse(doc):
    """(online, ingame) as ints, or None when the answer doesn't look right."""
    try:
        on = int(str(doc["users_online"]).replace(",", ""))
        ing = int(str(doc["users_ingame"]).replace(",", ""))
    except (KeyError, TypeError, ValueError):
        return None
    if not (100_000 <= on <= 500_000_000 and 10_000 <= ing <= on): return None
    return on, ing

def get(tries=3, sleep=time.sleep):
    for i in range(tries):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=30).read())
        except Exception as e:
            print(f"steam totals: {type(e).__name__}", file=sys.stderr)
            sleep(10 * (i + 1))
    return None

def append(path, utc, online, ingame):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new: w.writerow(FIELDS)
        w.writerow([utc, online, ingame])

def main(folder, fetch=get, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    got = parse(fetch() or {})
    if not got:
        print("steam totals: no usable answer this hour"); return 1
    utc = now.strftime("%Y-%m-%dT%H:%MZ")
    append(os.path.join(folder, "steam_total.csv"), utc, *got)
    print(f"steam totals {utc}: {got[0]:,} online, {got[1]:,} in game")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
