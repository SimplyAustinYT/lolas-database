# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Build the list of Steam app IDs to track: every game Wikidata has a Steam ID for (P1733),
plus the games on Steam's own store lists (new releases, top sellers, coming soon), so a new
game is tracked from its first day, before Wikidata has it. Store-list games are remembered
in steam_store_new.txt and stay tracked. Nothing comes from any user's library."""
import datetime as dt, json, os, sys, urllib.parse, urllib.request
UA = "LOLAS-database/0.1 (https://github.com/SimplyAustinYT/lolas-database; player list)"
Q = "SELECT DISTINCT ?s WHERE { ?g wdt:P31 wd:Q7889; wdt:P1733 ?s . }"
STORE = "https://store.steampowered.com/api/featuredcategories?cc=gb&l=english"
STORE_LISTS = ("new_releases", "top_sellers", "coming_soon", "specials")

def http_json(url, data=None, timeout=300):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/json, application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def wikidata_ids(fetch=http_json):
    d = fetch("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": Q, "format": "json"}).encode())
    ids = {int(b["s"]["value"]) for b in d["results"]["bindings"]
           if b["s"]["value"].isdigit() and 0 < int(b["s"]["value"]) < 10**8}
    if len(ids) > 500_000: raise ValueError(f"{len(ids)} Steam IDs looks wrong")
    if len(ids) < 1000: raise ValueError(f"only {len(ids)} Steam IDs returned")
    return ids

def store_ids(fetch=http_json):
    """Apps (type 0; type 1 is a package/bundle) on Steam's store lists today."""
    d = fetch(STORE, None, 60)
    out = set()
    for name in STORE_LISTS:
        for it in (d.get(name) or {}).get("items") or []:
            if it.get("type") == 0 and isinstance(it.get("id"), int) and 0 < it["id"] < 10**8:
                out.add(it["id"])
    return out

def read_ids(path):
    if not os.path.exists(path): return set()
    return {int(x) for x in open(path) if x.strip().isdigit()}

def main(out="store/data/steam_apps.txt", fetch=http_json, today=None):
    folder = os.path.dirname(out) or "."
    extra_path = os.path.join(folder, "steam_store_new.txt")
    stamp_path = os.path.join(folder, "steam_store_new.updated")
    extra = read_ids(extra_path)
    try:
        found = store_ids(fetch)
        if found:
            extra |= found
            open(extra_path, "w").write("\n".join(map(str, sorted(extra))) + "\n")
            open(stamp_path, "w").write((today or dt.date.today()).isoformat() + f" {len(found)}\n")
        print(len(found), "games on Steam's store lists today,", len(extra), "kept from the store lists in all")
    except Exception as e:
        print("Steam store lists unavailable, keeping the ones kept so far:", e)
    try:
        ids = wikidata_ids(fetch)
    except Exception as e:
        old = read_ids(out)
        if not old: raise SystemExit(f"no Wikidata Steam list and no old list: {e}")
        print("Wikidata unavailable, keeping the old list:", e)
        ids = old
    ids |= extra
    open(out, "w").write("\n".join(map(str, sorted(ids))) + "\n")
    print(len(ids), "Steam app IDs")

if __name__ == "__main__":
    main(*sys.argv[1:])
