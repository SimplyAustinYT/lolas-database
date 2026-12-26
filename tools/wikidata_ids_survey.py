# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Diagnostics only: which Wikidata external-id properties for games exist, how many video games carry each, and
which the database doesn't collect yet. Prints a table to the log.
  python tools/wikidata_ids_survey.py
"""
import json, re, sys, time, urllib.parse, urllib.request
UA = "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database; property survey)"
API = "https://query.wikidata.org/sparql"
HAVE = {"P1733", "P1933", "P2725", "P2816", "P2858", "P2864", "P4477", "P4769", "P4806", "P5247", "P5794", "P5971",
        "P6278", "P6337", "P7881", "P8261", "P12054"}
WORDS = re.compile(r"game|software|title|rom|app|program|cartridge|arcade|achievement|emulat|speedrun|launchbox|"
                   r"screenscraper|backloggd|rawg|mobygames|igdb|nintendo|playstation|xbox|steam|store", re.I)

def q(sparql, timeout=120):
    req = urllib.request.Request(API, data=urllib.parse.urlencode({"query": sparql, "format": "json"}).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["results"]["bindings"]

def main():
    props = q("""SELECT ?p ?label WHERE { ?p wikibase:propertyType wikibase:ExternalId ; rdfs:label ?label .
                 FILTER(LANG(?label) = "en") }""")
    cands = [(b["p"]["value"].rsplit("/", 1)[1], b["label"]["value"]) for b in props]
    cands = [(p, l) for p, l in cands if WORDS.search(l)]
    print(f"{len(cands)} external-id properties with a game-like label; counting their use on video games\n")
    rows = []
    for p, label in cands:
        try:
            n = int(q(f"SELECT (COUNT(?g) AS ?n) WHERE {{ ?g wdt:{p} ?v ; wdt:P31 wd:Q7889 . }}", timeout=60)[0]["n"]["value"])
        except Exception as e:
            n = -1
        if n != 0: rows.append((n, p, label))
        time.sleep(0.5)
    rows.sort(reverse=True)
    print(f"{'games':>8}  {'property':9} {'have':5} label")
    for n, p, label in rows:
        if n >= 200 or n < 0:
            print(f"{n:8,}  {p:9} {'yes' if p in HAVE else '':5} {label}")

if __name__ == "__main__":
    main()
