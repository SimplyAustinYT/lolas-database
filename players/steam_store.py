# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Steam store facts per game, about 500 games each hour (Steam's store allows about 200
requests every 5 minutes, so the whole list takes weeks; the busiest games go first and each
game is checked again after 30 days).

  python players/steam_store.py <steam_apps.txt> <data folder>
For each game: the Metacritic score Steam shows on its store page (appdetails, no key) and Steam's
own user review summary (IUserReviewsService/GetAppReviews, no key), plus the plain facts from the
same store call (name, type, release year, developers, publishers, genres, systems) so games that
are on Steam but not on Wikidata can still go in the database. No descriptions or pictures are kept.
<data>/steam_store.csv:  appid,checked,mc,review_desc,positive,negative,total,name,type,year,dev,pub,genres,os
(lists inside a field are joined with " | ")
"""
import csv, datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

UA = "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"
DETAILS = "https://store.steampowered.com/api/appdetails?appids={}&filters=basic,metacritic,release_date,developers,publishers,genres,platforms&l=english"
REVIEWS = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?input_json={}"
RECHECK_DAYS = 30
GAP = 1.7                      # seconds between store-page calls: about 35 a minute, under Steam's 200 per 5 minutes
REVIEW_GAP = 0.4               # (no longer slept: the review lookup fits inside the store-page gap)
MAX_GAP = 8.0                  # slowest spacing after Steam says "slow down"
FIELDS = ["appid", "checked", "mc", "review_desc", "positive", "negative", "total", "name", "type", "year", "dev", "pub", "genres", "os",
          "header"]
JOIN = " | "

class RateLimited(Exception):
    pass

def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (429, 403): raise RateLimited(e.code)
        raise

# ---------- parsing (pure functions, unit-tested) ----------

def parse_details(doc, appid):
    """Metacritic score (int) or None."""
    d = (doc or {}).get(str(appid)) or {}
    if not d.get("success"): return None
    mc = (d.get("data") or {}).get("metacritic") if isinstance(d.get("data"), dict) else None
    s = (mc or {}).get("score")
    return int(s) if isinstance(s, (int, float)) and 0 < s <= 100 else None

def parse_facts(doc, appid):
    """The plain store facts: {name, type, year, dev, pub, genres, os} (strings); type "none" when Steam has no page."""
    d = (doc or {}).get(str(appid)) or {}
    data = d.get("data") if d.get("success") else None
    if not isinstance(data, dict): return {"type": "none"}
    clean = lambda v: " ".join(str(v).replace("|", "/").split())[:200]
    year = ""
    for tok in re.findall(r"\b(19[4-9]\d|20[0-4]\d)\b", ((data.get("release_date") or {}).get("date") or "")):
        year = tok
    plats = data.get("platforms") or {}
    return {"name": clean(data.get("name") or ""), "type": clean(data.get("type") or ""), "year": year,
            "dev": JOIN.join(clean(x) for x in (data.get("developers") or [])[:5] if x),
            "pub": JOIN.join(clean(x) for x in (data.get("publishers") or [])[:5] if x),
            "genres": JOIN.join(clean(g.get("description")) for g in (data.get("genres") or [])[:6] if isinstance(g, dict) and g.get("description")),
            "os": JOIN.join(k for k in ("windows", "mac", "linux") if plats.get(k)),
            "header": header_path(data.get("header_image"), appid)}

def header_path(url, appid):
    """Newer Steam games keep their pictures under a hashed folder ('.../apps/123/abc123/header.jpg'), so the plain
    '.../apps/123/header.jpg' is missing. Keep the part after '/apps/<appid>/' (no query), only from Steam's own hosts."""
    m = re.match(r"^https://[a-z0-9.-]*steamstatic\.com/.*?/apps/" + str(appid) + r"/([A-Za-z0-9_./-]{1,120}?\.jpg)(\?|$)", url or "")
    return m.group(1) if m and ".." not in m.group(1) else "-"     # "-": looked, Steam gave no usable picture

def parse_reviews(doc):
    """(description, positive, negative, total) or None."""
    q = ((doc or {}).get("response") or doc or {}).get("query_summary") or {}
    tot = q.get("total_reviews")
    if not isinstance(tot, int): return None
    return (q.get("review_score_desc") or "", int(q.get("total_positive") or 0), int(q.get("total_negative") or 0), tot)

def reviews_url(appid):
    # every language, Steam purchases, newest first (so no 30-day window), one review only
    return REVIEWS.format(urllib.parse.quote(json.dumps(
        {"appid": appid, "filter": 1, "languages": ["all"], "review_type": 0, "num_per_page": 1})))

def due(appids, known, busy, today, budget, first=()):
    """Games to check this run: never-checked busy games, then never-checked others in list order,
    then the longest-unchecked ones older than RECHECK_DAYS."""
    def age(a):
        c = known.get(a, {}).get("checked")
        return (today - dt.date.fromisoformat(c)).days if c else 10 ** 6
    fresh = [a for a in appids if a not in known]
    first = set(first)   # Steam's new-release and coming-soon games: their pictures and facts show on the home page
    fresh.sort(key=lambda a: (a not in busy and a not in first, -busy.get(a, 0)))
    # checked before the store facts were kept: fill those in next, busiest first
    nofacts = [a for a in appids if a in known and age(a) < RECHECK_DAYS
               and (not known[a].get("type") or (known[a].get("type") != "none" and not known[a].get("header")))]
    nofacts.sort(key=lambda a: (a not in first, -busy.get(a, 0)))
    old = sorted((a for a in appids if a in known and age(a) >= RECHECK_DAYS), key=age, reverse=True)
    return (fresh + nofacts + old)[:budget]

def load(path):
    if not os.path.exists(path): return {}
    with open(path, encoding="utf-8") as fh:
        return {int(r["appid"]): r for r in csv.DictReader(fh)}

def save(path, known):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        for a in sorted(known): w.writerow({k: known[a].get(k, "") for k in FIELDS})
    os.replace(tmp, path)

def main(apps_file="store/data/steam_apps.txt", root="store/data", fetch=get_json, sleep=time.sleep, clock=time.monotonic):
    appids = [int(x) for x in open(apps_file) if x.strip()]
    budget = int(os.environ.get("STORE_BUDGET", "500"))
    path = f"{root}/steam_store.csv"
    known = load(path)
    state = json.load(open(f"{root}/state.json")) if os.path.exists(f"{root}/state.json") else {}
    busy = {int(k): v for k, v in state.get("last", {}).items() if v >= 100}
    today = dt.datetime.now(dt.timezone.utc).date()
    p_new = f"{root}/steam_store_new.txt"
    new = [int(x) for x in open(p_new) if x.strip().isdigit()] if os.path.exists(p_new) else []
    todo = due(appids, known, busy, today, budget, new)
    # STORE_SECONDS: stop after this long (the store job runs in back-to-back stints and saves after each).
    # STORE_BACKOFF: when Steam says "slow down", pause this many seconds, then space requests further apart
    # (up to MAX_GAP) and speed back up while Steam is happy, instead of stopping. Gives up after 8 in a row.
    stop_at = clock() + float(os.environ["STORE_SECONDS"]) if os.environ.get("STORE_SECONDS") else None
    backoff = int(os.environ.get("STORE_BACKOFF", "0") or 0)
    gap, streak, in_row = GAP, 0, 0
    last_store = None
    done = mc = limited = 0
    i = 0
    while i < len(todo):
        if stop_at and clock() >= stop_at: print("time is up for this stint"); break
        a = todo[i]
        try:
            # pace store pages by the time between them (the review lookup, on another Steam service, fits in the gap)
            wait = gap - (clock() - last_store) if last_store is not None else 0
            if wait > 0: sleep(wait)
            if stop_at and clock() >= stop_at: print("time is up for this stint"); break
            last_store = clock()
            doc = fetch(DETAILS.format(a))
        except RateLimited:
            limited += 1; in_row += 1
            if backoff and in_row <= 8:
                gap = min(MAX_GAP, gap * 1.5); streak = 0
                print(f"Steam said slow down ({limited}); pausing {backoff}s, then one store page every {gap:.1f}s")
                save(path, known); sleep(backoff); continue          # same game again after the pause
            print("Steam asked us to slow down; stopping this run"); break
        except Exception as e:
            print(f"{a}: {e}"); i += 1; continue
        in_row = 0; streak += 1
        if streak >= 100 and gap > GAP: gap = max(GAP, gap / 1.2); streak = 0
        score, facts = parse_details(doc, a), parse_facts(doc, a)
        try:
            rev = parse_reviews(fetch(reviews_url(a)))
        except Exception:
            rev = None                       # the review summary is a different Steam service: its hiccups don't stop the store pass
        row = {"appid": a, "checked": today.isoformat(), "mc": score or "", "name": "", **facts}
        if rev: row.update(review_desc=rev[0], positive=rev[1], negative=rev[2], total=rev[3])
        elif a in known and known[a].get("total"):
            row.update({k: known[a].get(k, "") for k in ("review_desc", "positive", "negative", "total")})
        known[a] = row; done += 1; mc += bool(score); i += 1
        if done % 200 == 0: save(path, known)     # a cut-off run keeps what it read
    summary = f"{done} read, Steam said slow down {limited} times, ending at one page every {gap:.1f}s"
    if os.environ.get("STORE_SUMMARY"): open(os.environ["STORE_SUMMARY"], "w").write(summary)
    print("stint:", summary)
    save(path, known)
    have = sum(1 for r in known.values() if r.get("mc"))
    print(f"steam store: {done}/{len(todo)} checked this run ({mc} with a Metacritic score); "
          f"{len(known):,} of {len(appids):,} games known, {have:,} with a Metacritic score")

if __name__ == "__main__":
    main(*sys.argv[1:])
