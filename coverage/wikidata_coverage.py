# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""How much does Wikidata hold about video games in general?

Runs on GitHub Actions. Uses only public Wikidata - nothing about any user's
library. Writes coverage/report.md.
"""
import json, time, urllib.parse, urllib.request

UA = "LOLAS-database/0.1 (https://github.com/SimplyAustinYT/lolas-database; coverage)"
SPARQL = "https://query.wikidata.org/sparql"
FIELDS = {
    "P444": "review score (any outlet)", "P179": "series", "P155": "follows",
    "P156": "followed by", "P166": "award received", "P1411": "nominated for",
    "P178": "developer", "P123": "publisher", "P86": "composer", "P400": "platform",
    "P577": "release date", "P136": "genre", "P1733": "Steam ID", "P2725": "GOG ID",
    "P6337": "PCGamingWiki", "P2816": "HowLongToBeat", "P1933": "MobyGames",
    "P5794": "IGDB", "P4806": "Gaming-History", "P2858": "Killer List of Videogames",
    "P12054": "Metacritic game ID", "P4477": "Humble Store ID",
}

def query(q, tries=5):
    data = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(SPARQL, data=data, headers={
                "User-Agent": UA, "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:
            wait = 15 * (i + 1); print("retry", i, e, flush=True); time.sleep(wait)
    raise SystemExit("Wikidata query failed repeatedly")

def count(where):
    b = query(f"SELECT (COUNT(DISTINCT ?g) AS ?n) WHERE {{ ?g wdt:P31 wd:Q7889 . {where} }}")
    return int(b[0]["n"]["value"])

def main():
    total = count("")
    lines = ["# Wikidata video game coverage", "", f"Video games on Wikidata: **{total:,}**", "",
             "| Data | Games | % |", "|---|---|---|"]
    for p, label in FIELDS.items():
        n = count(f"?g wdt:{p} [] ."); time.sleep(2)
        lines.append(f"| {label} ({p}) | {n:,} | {100*n/total:.1f}% |")
    plats = query("""SELECT ?pl ?plLabel ?n WHERE {
        { SELECT ?pl (COUNT(DISTINCT ?g) AS ?n) WHERE { ?g wdt:P31 wd:Q7889; wdt:P400 ?pl . }
          GROUP BY ?pl ORDER BY DESC(?n) LIMIT 60 }
        OPTIONAL { ?pl rdfs:label ?en . FILTER(LANG(?en) = "en") }
        OPTIONAL { ?pl rdfs:label ?mul . FILTER(LANG(?mul) = "mul") }
        BIND(COALESCE(?en, ?mul) AS ?plLabel) }
        ORDER BY DESC(?n)""")
    lines += ["", "## Games per platform (top 60)", "", "| Platform | Games |", "|---|---|"]
    for b in plats:
        lines.append(f"| {b.get('plLabel', b['pl'])['value'].rsplit('/', 1)[-1]} | {int(b['n']['value']):,} |")
    open("coverage/report.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines[:3]))

if __name__ == "__main__":
    main()
