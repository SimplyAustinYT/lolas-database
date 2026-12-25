# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Record live player counts so LOLAS can draw history graphs.

Sources (both keyless):
  steam   - Steam's public current-players call. The app list comes from public
            Wikidata (players/build_list.py). Steam allows 100,000 calls a day, so
            each run spends a fixed budget: busy games (100+ players last time) every
            run, everything else in rotation.
  netplay - RetroArch's netplay lobby list, rooms counted per game name

Layout (on the `data` branch):
  data/raw/YYYY-MM-DD/HHMM.csv       one file per run: source,key,count  (kept 35 days)
  data/daily/<source>/YYYY-MM.csv    day,key,min,avg,max,samples         (kept forever)
One file per run and one file per month means old files never change, so the
git history grows only by what each run adds.
A failed lookup is skipped, never written as zero.
"""
import csv, datetime as dt, glob, json, os, re, sys, time, urllib.error, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

UA = "LOLAS-database/0.1 (player history)"
STEAM = "https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid={}"
LOBBY = "http://lobby.libretro.com/list"
RAW_KEEP_DAYS = 35
BUSY = 100          # players at last sample that make a game "busy"
BUSY_CAP = 1500     # most busy games sampled every run

DORMANT_ZEROS = 2     # this many 0-player readings in a row make a quiet game "dormant"
DORMANT_SHARE = 0.25  # of the rotation budget; dormant games are still checked, about a week apart

def rotate(group, state, cursor_key, room):
    """The next `room` games of a group, advancing that group's own cursor."""
    if not group or room <= 0: return []
    cur = state.get(cursor_key, 0) % len(group)
    n = min(room, len(group))
    state[cursor_key] = (cur + n) % len(group)
    return [group[(cur + i) % len(group)] for i in range(n)]

def popularity(root):
    """Steam review counts from the store pages already read: a rough guide to which
    never-sampled games are likely busy (The Witcher 3 has 860,000 reviews)."""
    path = f"{root}/steam_store.csv"
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if (r.get("total") or "").isdigit(): out[r["appid"]] = int(r["total"])
    return out

def pick(appids, state, budget, popular=None):
    """Choose which apps to sample this run: busy games (100+ players) every run, then the
    other games in rotation. Games that keep showing 0 players get a quarter of the rotation,
    so every game that has any players comes round about once a day."""
    last, zeros = state.get("last", {}), state.get("zeros", {})
    busy = sorted((a for a in appids if last.get(str(a), 0) >= BUSY),
                  key=lambda a: -last[str(a)])[:min(BUSY_CAP, budget)]
    seen = set(busy)
    rest = [a for a in appids if a not in seen]
    dormant = [a for a in rest if zeros.get(str(a), 0) >= DORMANT_ZEROS]
    dset = set(dormant)
    active = [a for a in rest if a not in dset]
    room = max(0, budget - len(busy))
    # Games never sampled yet come first, most-reviewed first, so a popular game isn't left
    # waiting days for the rotation to reach it (it then joins the hourly group if busy).
    popular = popular or {}
    fresh = sorted((a for a in active if str(a) not in last and str(a) not in zeros), key=lambda a: -popular.get(str(a), 0))
    fresh = fresh[:room // 2]
    if fresh:
        fset = set(fresh)
        active = [a for a in active if a not in fset]
        room -= len(fresh)
        busy = busy + fresh
    d_room = min(len(dormant), int(room * DORMANT_SHARE)) if active else min(len(dormant), room)
    a_room = min(len(active), room - d_room)
    d_room = min(len(dormant), room - a_room)          # hand back what the active group can't use
    return busy + rotate(active, state, "cursor", a_room) + rotate(dormant, state, "cursor_dormant", d_room)

def record(state, rows):
    """Remember each game's last count and how many 0-player readings it has had in a row."""
    last, zeros = state.setdefault("last", {}), state.setdefault("zeros", {})
    for src, key, n in rows:
        if src != "steam": continue
        if n == 0:
            # first run with this rule: a game already at 0 last time counts that reading too
            zeros[key] = zeros.get(key, 1 if last.get(key) == 0 else 0) + 1
        else:
            zeros.pop(key, None)
        last[key] = n

def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def parse_steam(doc):
    """Return player count, or None if Steam gave no usable answer."""
    resp = (doc or {}).get("response") or {}
    if resp.get("result") != 1 or "player_count" not in resp:
        return None
    n = resp["player_count"]
    return n if isinstance(n, int) and n >= 0 else None

def steam_one(appid, fetch=get_json, sleep=None):
    """One app's player count. Steam answers 404 for apps it has no count for (removed, unreleased,
    not a game): that is a final answer, so no retry. Network errors, 5xx and 429 are retried twice."""
    sleep = sleep or time.sleep
    for attempt in range(3):
        try:
            return appid, parse_steam(fetch(STEAM.format(appid)))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return appid, None
            sleep(2 * (attempt + 1))
        except Exception:
            sleep(2 * (attempt + 1))
    return appid, None

CRC = re.compile(r"^[0-9A-Fa-f]{8}$")

def parse_lobby(doc):
    """Count rooms per game, keyed by the game's CRC. Room hosts can type any game
    name, so names, user names and addresses are never stored - the CRC is looked
    up against the No-Intro / Redump database later."""
    counts = defaultdict(int)
    for room in doc or []:
        f = room.get("fields", room) if isinstance(room, dict) else {}
        crc = str(f.get("game_crc") or "").strip()
        if CRC.match(crc) and crc.strip("0"):
            counts[crc.upper()] += 1
    return dict(counts)

def sample(appids, fetch=get_json, workers=8):
    rows = []
    with ThreadPoolExecutor(workers) as ex:
        for appid, n in ex.map(lambda a: steam_one(a, fetch), appids):
            if n is not None:
                rows.append(("steam", str(appid), n))
    try:
        for name, n in parse_lobby(fetch(LOBBY)).items():
            rows.append(("netplay", name, n))
    except Exception as e:
        print("netplay lobby unavailable:", e)
    return rows

def no_answer(state, todo, rows):
    """Apps Steam has no player count for (removed or never released) count as 0-player readings,
    so they join the quiet games checked about once a week instead of using a daily slot.
    Only called when most of the run was answered, so a Steam outage changes nothing."""
    answered = {key for src, key, n in rows if src == "steam"}
    zeros = state.setdefault("zeros", {})
    for a in todo:
        k = str(a)
        if k not in answered:
            zeros[k] = zeros.get(k, 0) + 1

def append_raw(root, when, rows):
    folder = f"{root}/raw/{when:%Y-%m-%d}"
    os.makedirs(folder, exist_ok=True)
    with open(f"{folder}/{when:%H%M}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "key", "count"])
        for src, key, n in rows: w.writerow([src, key, n])

def rollup(root, today, days_back=2):
    """Rebuild the daily low/avg/peak for the last few days only, so finished
    months are never rewritten."""
    acc = defaultdict(list)
    for d in range(days_back):
        day = today - dt.timedelta(days=d)
        for path in glob.glob(f"{root}/raw/{day:%Y-%m-%d}/*.csv"):
            with open(path, encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    acc[(r["source"], day.isoformat(), r["key"])].append(int(r["count"]))
    by_file = defaultdict(dict)
    for (src, day, key), vals in acc.items():
        by_file[(src, day[:7])][(day, key)] = {
            "day": day, "key": key, "min": min(vals), "avg": round(sum(vals) / len(vals)),
            "max": max(vals), "samples": len(vals)}
    for (src, month), fresh in by_file.items():
        path = f"{root}/daily/{src}/{month}.csv"
        rows = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                rows = {(r["day"], r["key"]): r for r in csv.DictReader(fh)}
        rows.update(fresh)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, ["day", "key", "min", "avg", "max", "samples"])
            w.writeheader()
            for k in sorted(rows): w.writerow(rows[k])
    cutoff = today - dt.timedelta(days=RAW_KEEP_DAYS)
    for folder in glob.glob(f"{root}/raw/*"):
        try:
            day = dt.date.fromisoformat(os.path.basename(folder))
            # only remove a day once its month is safely archived (players/archive.py)
            if day < cutoff and os.path.exists(f"{root}/archived/{day:%Y-%m}"):
                for f in glob.glob(f"{folder}/*"): os.remove(f)
                os.rmdir(folder)
        except ValueError:
            pass

def main(apps_file="store/data/steam_apps.txt", root="store/data"):
    appids = [int(x) for x in open(apps_file) if x.strip()]
    budget = int(os.environ.get("STEAM_BUDGET", "3500"))
    state_path = f"{root}/state.json"
    state = json.load(open(state_path)) if os.path.exists(state_path) else {}
    now = dt.datetime.now(dt.timezone.utc)
    todo = pick(appids, state, budget, popularity(root))
    rows = sample(todo)
    record(state, rows)
    ok = sum(1 for r in rows if r[0] == "steam")
    if todo and ok >= len(todo) // 2:
        no_answer(state, todo, rows)
    print(f"steam: {ok}/{len(todo)} answered ({len(appids)} tracked), netplay games: {len(rows) - ok}")
    if ok == 0 and todo:
        raise SystemExit("Steam gave no answers this run - nothing written")
    append_raw(root, now, rows)
    json.dump(state, open(state_path, "w"), separators=(",", ":"))
    rollup(root, now.date())

if __name__ == "__main__":
    main(*sys.argv[1:])
