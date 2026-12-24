# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Health check for the data branch. Exit code 1 (and a clear message) if
anything looks wrong, so GitHub marks the run failed and emails the owner.

  python players/health.py <data folder> [now as ISO time, for tests]
"""
import csv, datetime as dt, glob, json, os, sys

MAX_AGE_HOURS = 3        # hourly job; allow GitHub's schedule delays
MIN_STEAM_ROWS = 2500    # of 3,500 asked per run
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
                     f"dormant (0 players {2}+ times in a row) {sum(1 for v in st.get('zeros', {}).values() if v >= 2):,}")
    return problems, notes

def main(root="store/data", now=None):
    now = dt.datetime.fromisoformat(now) if now else dt.datetime.now(dt.timezone.utc)
    problems, notes = check(root, now)
    print("\n".join(notes))
    if problems:
        print("PROBLEMS:\n- " + "\n- ".join(problems)); sys.exit(1)
    print("healthy")

if __name__ == "__main__":
    main(*sys.argv[1:])
