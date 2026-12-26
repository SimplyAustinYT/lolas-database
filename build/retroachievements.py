# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""RetroAchievements: which games have an achievement set, how many achievements and points, and the set's ID.

  RA_API_KEY=... python build/retroachievements.py <lolas-db.jsonl.gz>
Reads RetroAchievements' public game list for every game system (one call per system), matches each set to our
games by system and title, and adds to each matched game:  "ra": {"id": 1, "ach": 64, "pts": 600, "icon": "/Images/..png"}
RetroAchievements' terms let achievement titles, descriptions and related metadata be reused by community tools;
the achievement trigger logic is never read or kept. Without RA_API_KEY nothing happens. The key is a GitHub secret
and never appears in the output or the log.
"""
import collections, gzip, json, os, re, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "matching"))
from names import key

API = "https://retroachievements.org/API/"
UA = {"User-Agent": "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"}
SKIP = re.compile(r"~(hack|homebrew|prototype|demo|unlicensed|test kit|z)~|\[subset|\bsubset\b", re.I)

def call(endpoint, params, api_key, tries=4, sleep=time.sleep):
    url = API + endpoint + "?" + urllib.parse.urlencode({**params, "y": api_key})
    for i in range(tries):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
        except Exception as e:       # never print the URL: it holds the key
            print(f"  {endpoint} {params}: {type(e).__name__}", file=sys.stderr)
            sleep(5 * (i + 1))
    return None

def fetch(api_key, sleep=time.sleep, caller=call):
    """[{id, title, console, ach, pts, icon}] for every set with achievements, all game systems."""
    consoles = caller("API_GetConsoleIDs.php", {"a": 1, "g": 1}, api_key) or []
    out = []
    for c in consoles:
        if not c.get("IsGameSystem", True): continue
        rows = caller("API_GetGameList.php", {"i": c["ID"], "f": 1}, api_key) or []
        for r in rows:
            if not r.get("NumAchievements"): continue
            out.append({"id": r["ID"], "title": r.get("Title", ""), "console": c.get("Name") or r.get("ConsoleName", ""),
                        "ach": r["NumAchievements"], "pts": r.get("Points") or 0, "icon": r.get("ImageIcon") or ""})
        sleep(1.0)
    return out

def clean_title(t):
    """'Legend of Zelda, The: A Link to the Past' -> 'The Legend of Zelda: A Link to the Past'; drops RA's ~tags~."""
    t = re.sub(r"~[^~]*~\s*", "", t).strip()
    m = re.match(r"^(.*?), (The|A|An)(\b.*)$", t)
    if m: t = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    return t

def console_platforms(name, lookup):
    """RA system name ('NES/Famicom', 'Mega Drive/Genesis', 'PlayStation Portable') -> our platform ids."""
    out = []
    for part in [name] + name.split("/"):
        pid = lookup.get(key(part.strip()))
        if pid and pid not in out: out.append(pid)
    return out

def match(sets, games, lookup):
    """{our game id: set} where exactly one of our games on that system has that title (or alternate name)."""
    index = collections.defaultdict(list)          # (platform, title key) -> game ids
    for g in games:
        for pid in g.get("plat") or []:
            for n in [g["name"]] + (g.get("names") or []):
                k = key(n)
                if k and g["id"] not in index[(pid, k)]: index[(pid, k)].append(g["id"])
    out, unmatched, unknown = {}, 0, collections.Counter()
    for s in sets:
        if SKIP.search(s["title"]): continue
        pids = console_platforms(s["console"], lookup)
        if not pids: unknown[s["console"]] += 1; continue
        k = key(clean_title(s["title"]))
        hits = {q for p in pids for q in index.get((p, k), [])}
        if len(hits) == 1:
            q = next(iter(hits))
            if q not in out or s["ach"] > out[q]["ach"]: out[q] = s
        else: unmatched += 1
    return out, unmatched, unknown

def main(db, api_key=None):
    api_key = (api_key or os.environ.get("RA_API_KEY", "")).strip()
    if not api_key:
        print("RetroAchievements: no RA_API_KEY secret set - skipped"); return
    sets = fetch(api_key)
    if len(sets) < 1000:
        sys.exit(f"RetroAchievements: only {len(sets)} sets read; keeping the file as it was")
    with gzip.open(db, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        games = [json.loads(l) for l in f if l.strip()]
    lookup = (header.get("platform_list") or {}).get("lookup") or {}
    got, unmatched, unknown = match(sets, games, lookup)
    header.setdefault("sources", {})["retroachievements"] = {
        "use": "which games have a RetroAchievements set, its ID, achievement count and points (achievement metadata, "
               "which RetroAchievements lets community tools reuse; no trigger logic)", "url": "https://retroachievements.org/"}
    tmp = db + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as out:
        out.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for g in games:
            s = got.get(g["id"])
            if s: g["ra"] = {"id": s["id"], "ach": s["ach"], "pts": s["pts"], "icon": s["icon"]}
            out.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, db)
    print(f"RetroAchievements: {len(sets):,} sets read, {len(got):,} matched to games, {unmatched:,} not matched by title"
          + (f"; systems not in the platform list: {', '.join(f'{n} ({c})' for n, c in unknown.most_common(10))}" if unknown else ""))

if __name__ == "__main__":
    main(sys.argv[1])
