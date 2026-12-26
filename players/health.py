# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Health check for the data branch. Exit code 1 (and a clear message) if
anything looks wrong, so GitHub marks the run failed and emails the owner.

  python players/health.py <data folder> [now as ISO time, for tests]
"""
import csv, datetime as dt, glob, json, os, sys

MAX_AGE_HOURS = 3        # hourly job; allow GitHub's schedule delays
MIN_STEAM_ROWS = 1500    # of 3,500 asked per run: never-checked games go first and many have no count (delisted),
                         # so the real test is the busy-games check below (every busy game answered again)
MIN_TRACKED = 100_000    # Steam list size

def check(root, now):
    problems, notes = [], []
    runs = sorted(glob.glob(f"{root}/raw/*/*.csv"))
    if not runs:
        return ["no samples at all"], notes
    last = runs[-1]
    day, hhmm = last.split("/")[-2], os.path.basename(last)[:4]
    when = dt.datetime.fromisoformat(f"{day}T{hhmm[:2]}:{hhmm[2:]}+00:00")
    age = (now - when).total_seconds() / 3600
    notes.append(f"last sample {when:%Y-%m-%d %H:%M}Z ({age:.1f} h ago), {len(runs)} sample files kept")
    if age > MAX_AGE_HOURS: problems.append(f"last sample is {age:.1f} hours old")
    rows = list(csv.DictReader(open(last, encoding="utf-8")))
    steam = [r for r in rows if r["source"] == "steam"]
    net = [r for r in rows if r["source"] == "netplay"]
    notes.append(f"last run: {len(steam)} Steam games, {len(net)} netplay games")
    if len(steam) < MIN_STEAM_ROWS: problems.append(f"only {len(steam)} Steam answers in the last run")
    bad = [r for r in rows if not r["count"].isdigit()]
    if bad: problems.append(f"{len(bad)} rows with a non-number count")
    huge = [r for r in steam if int(r["count"]) > 5_000_000]
    if huge: problems.append(f"impossible player counts: {huge[:3]}")
    apps = f"{root}/steam_apps.txt"
    n = sum(1 for _ in open(apps)) if os.path.exists(apps) else 0
    notes.append(f"Steam list: {n:,} games")
    if n < MIN_TRACKED: problems.append(f"Steam list has only {n} games")
    # gaps: hours in the last 24 with no sample
    stamps = set()
    for f in runs:
        d, t = f.split("/")[-2], os.path.basename(f)[:2]
        stamps.add(f"{d}T{t}")
    first = runs[0]
    started = dt.datetime.fromisoformat(f"{first.split('/')[-2]}T{os.path.basename(first)[:2]}:00+00:00")
    gaps = []
    for h in range(1, 25):
        t = now - dt.timedelta(hours=h)
        if t < started: break                      # before tracking began
        if f"{t:%Y-%m-%dT%H}" not in stamps:
            gaps.append(f"{t:%H}:00")
    if gaps: notes.append(f"hours with no sample in the last 24: {', '.join(sorted(gaps))}")
    if len(gaps) > 6: problems.append(f"{len(gaps)} missed hours in the last 24")
    state = f"{root}/state.json"
    if os.path.exists(state):
        st = json.load(open(state))
        notes.append(f"rotation cursor {st.get('cursor', 0):,}, busy games {sum(1 for v in st.get('last', {}).values() if v >= 100):,}, "
                     f"at 0 players once, waiting for their next check {sum(1 for v in st.get('zeros', {}).values() if v == 1):,}, "
                     f"dormant (0 players 2+ times in a row, checked about weekly) {sum(1 for v in st.get('zeros', {}).values() if v >= 2):,}")
    behaviour(root, now, runs, problems, notes)
    return problems, notes

BUSY = 100
STORE_LIST_MAX_AGE_DAYS = 3
STORE_SCORES_MAX_AGE_DAYS = 2

def behaviour(root, now, runs, problems, notes):
    """Is the tracking doing what it should, not just running?"""
    tracked = set()
    apps = f"{root}/steam_apps.txt"
    if os.path.exists(apps):
        tracked = {x.strip() for x in open(apps) if x.strip()}
    # 1. New games from Steam's own store lists reach the tracked list, and the store lists are read daily.
    extra_path, stamp_path = f"{root}/steam_store_new.txt", f"{root}/steam_store_new.updated"
    if os.path.exists(extra_path):
        extra = {x.strip() for x in open(extra_path) if x.strip()}
        missing = extra - tracked
        notes.append(f"games added from Steam's store lists: {len(extra):,}")
        if missing: problems.append(f"{len(missing)} games from Steam's store lists are not being tracked")
    if os.path.exists(stamp_path):
        day = dt.date.fromisoformat(open(stamp_path).read().split()[0])
        if (now.date() - day).days > STORE_LIST_MAX_AGE_DAYS:
            problems.append(f"Steam's store lists (new releases) not read since {day}")
    else:
        notes.append("Steam's store lists not read yet (they are read at midnight)")
    # 2. Busy games are sampled every hour: each busy game from the run before is in the last run.
    if len(runs) >= 2:
        def steam_counts(path):
            return {r["key"]: r["count"] for r in csv.DictReader(open(path, encoding="utf-8")) if r["source"] == "steam"}
        prev, last = steam_counts(runs[-2]), steam_counts(runs[-1])
        busy = [k for k, v in prev.items() if v.isdigit() and int(v) >= BUSY]
        if busy:
            kept = sum(1 for k in busy if k in last)
            notes.append(f"busy games sampled again in the next run: {kept}/{len(busy)}")
            if kept < 0.9 * len(busy): problems.append(f"only {kept} of {len(busy)} busy games were sampled again the next hour")
    # 3. The rotation reaches every tracked game: how many different games the last 24 hours covered.
    day_keys = set()
    for f in runs[-24:]:
        day_keys |= {r["key"] for r in csv.DictReader(open(f, encoding="utf-8")) if r["source"] == "steam"}
    if tracked:
        notes.append(f"different Steam games answered in the last 24 samples: {len(day_keys):,} of {len(tracked):,} tracked")
    # 4. Steam store scores (Metacritic, user reviews) keep being read.
    store = f"{root}/steam_store.csv"
    if os.path.exists(store):
        rows = list(csv.DictReader(open(store, encoding="utf-8")))
        newest = max((r["checked"] for r in rows if r.get("checked")), default=None)
        notes.append(f"Steam store pages read: {len(rows):,}, newest {newest}")
        if newest and (now.date() - dt.date.fromisoformat(newest)).days > STORE_SCORES_MAX_AGE_DAYS:
            problems.append(f"Steam store pages not read since {newest}")
    # 5. Steam's own totals (people online / in game) keep coming.
    tot = f"{root}/steam_total.csv"
    if os.path.exists(tot):
        last = None
        for r in csv.DictReader(open(tot, encoding="utf-8")): last = r
        if last:
            age = (now - dt.datetime.strptime(last["utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600
            notes.append(f"Steam totals: last read {last['utc']}, {int(last['ingame']):,} in game")
            if age > 12: problems.append(f"Steam's own totals not read for {age:.0f} hours (Valve's stats page may have changed)")

def main(root="store/data", now=None):
    now = dt.datetime.fromisoformat(now) if now else dt.datetime.now(dt.timezone.utc)
    problems, notes = check(root, now)
    print("\n".join(notes))
    if problems:
        print("PROBLEMS:\n- " + "\n- ".join(problems)); sys.exit(1)
    print("healthy")

if __name__ == "__main__":
    main(*sys.argv[1:])
