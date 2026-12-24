# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Build the list of Steam app IDs to track from public Wikidata (P1733).
Nothing comes from any user's library."""
import json, sys, urllib.parse, urllib.request
UA = "LOLAS-database/0.1 (https://github.com/SimplyAustinYT/lolas-database; player list)"
Q = "SELECT DISTINCT ?s WHERE { ?g wdt:P31 wd:Q7889; wdt:P1733 ?s . }"

def main(out="store/data/steam_apps.txt"):
    data = urllib.parse.urlencode({"query": Q, "format": "json"}).encode()
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=data,
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        ids = sorted({int(b["s"]["value"]) for b in json.load(r)["results"]["bindings"]
                      if b["s"]["value"].isdigit() and 0 < int(b["s"]["value"]) < 10**8})
    if len(ids) > 500_000:
        raise SystemExit(f"{len(ids)} Steam IDs looks wrong - keeping the old list")
    if len(ids) < 1000:
        raise SystemExit(f"Only {len(ids)} Steam IDs returned - keeping the old list")
    open(out, "w").write("\n".join(map(str, ids)) + "\n")
    print(len(ids), "Steam app IDs")

if __name__ == "__main__":
    main(*sys.argv[1:])
