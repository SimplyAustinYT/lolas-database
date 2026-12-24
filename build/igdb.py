# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""IGDB's critic score average for every game that has one.

  IGDB_CLIENT_ID=... IGDB_CLIENT_SECRET=... python build/igdb.py <build/out folder>
The keys are the project's own (GitHub secrets); users never need one. Pages through IGDB's games
that have a critic average (aggregated_rating), 500 at a time, under IGDB's 4 requests a second,
and joins them to our games by the IGDB ID (slug) Wikidata gives (P5794). Only the score and how
many critic reviews it averages are kept. Writes igdb_scores.json and igdb_report.md.
Without keys it writes nothing and says so (the build carries on).
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

TOKEN = "https://id.twitch.tv/oauth2/token"
GAMES = "https://api.igdb.com/v4/games"
UA = "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"
OUTLET = "IGDB"            # IGDB's critic average (not a Wikidata item)
MIN_CRITICS = 3            # an "average" of one or two reviews is not shown
PAGE = 500

def post(url, data, headers=None, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data.encode(), method="POST",
                                         headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) or i == tries - 1: raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i == tries - 1: raise
            time.sleep(2 * (i + 1))

def token(cid, secret):
    q = urllib.parse.urlencode({"client_id": cid, "client_secret": secret, "grant_type": "client_credentials"})
    try:
        return post(f"{TOKEN}?{q}", "")["access_token"]
    except urllib.error.HTTPError as e:
        why = e.read().decode("utf-8", "replace")[:200]
        raise SystemExit(f"IGDB: Twitch refused the keys ({e.code}): {why} - check that IGDB_CLIENT_ID holds the "
                         f"Client ID and IGDB_CLIENT_SECRET a current Client Secret (a new one replaces the old)")

def scores_from(rows):
    """{slug: score record} from IGDB game rows."""
    out = {}
    for r in rows:
        s, n, slug = r.get("aggregated_rating"), r.get("aggregated_rating_count") or 0, r.get("slug")
        if slug and isinstance(s, (int, float)) and 0 < s <= 100 and n >= MIN_CRITICS:
            out[slug] = {"by": OUTLET, "score": round(s, 1), "raw": f"{round(s)}/100 from {n} critics",
                         "reviews": n, "src": "igdb"}
    return out

def fetch_all(cid, tok, sleep=time.sleep, poster=post):
    rows, last = [], 0
    hdr = {"Client-ID": cid, "Authorization": f"Bearer {tok}"}
    while True:
        body = (f"fields id,slug,aggregated_rating,aggregated_rating_count; "
                f"where aggregated_rating != null & id > {last}; sort id asc; limit {PAGE};")
        page = poster(GAMES, body, hdr)
        if not page: break
        rows += page
        last = page[-1]["id"]
        sleep(0.3)                                   # well under 4 requests a second
        if len(page) < PAGE: break
    return rows

def join(out, by_slug):
    result = {}
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            for slug in g.get("ids", {}).get("igdb", []):
                rec = by_slug.get(slug)
                if rec:
                    result[g["id"]] = [rec]; break
    return result

def main(out):
    cid, secret = os.environ.get("IGDB_CLIENT_ID", "").strip(), os.environ.get("IGDB_CLIENT_SECRET", "").strip()
    if not cid or not secret:
        print("IGDB: no keys set (IGDB_CLIENT_ID / IGDB_CLIENT_SECRET secrets) - skipped"); return
    rows = fetch_all(cid, token(cid, secret))
    by_slug = scores_from(rows)
    result = join(out, by_slug)
    json.dump(result, open(f"{out}/igdb_scores.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines = ["# IGDB critic averages", "", f"- IGDB games with a critic average: {len(rows):,}",
             f"- with {MIN_CRITICS}+ critics: {len(by_slug):,}", f"- joined to our games: {len(result):,}"]
    open(f"{out}/igdb_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main(*sys.argv[1:])
