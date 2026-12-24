# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Join the collected parts into the published database and a coverage report.

  python build/assemble.py <build/out folder>
Writes <out>/lolas-db.json.gz and <out>/report.md. Stops without writing the
database if the result looks broken, so a bad week never replaces a good one.
"""
import collections, datetime as dt, gzip, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import keys

MIN_GAMES = 150_000
SOURCES = {
    "wikidata": {"licence": "CC0-1.0", "url": "https://www.wikidata.org/"},
}

def load_games(out):
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)

def add_keys(rec):
    ks = []
    for n in rec.get("names", [rec["name"]]):
        k = keys(n)
        if k and k[0] not in ks: ks.append(k[0])
    rec["keys"] = ks[:40]
    return rec

def check(games, entities):
    problems = []
    if len(games) < MIN_GAMES: problems.append(f"only {len(games)} games")
    for g in games:
        for s in g.get("scores", []):
            if not 0 <= s["score"] <= 100: problems.append(f"{g['id']} score {s['score']}")
        for y in g.get("released", {}).values():
            if not 1940 <= y <= 2040: problems.append(f"{g['id']} year {y}")
    if len(entities) < 1000: problems.append(f"only {len(entities)} entity names")
    return problems

def report(games, entities):
    n = len(games)
    have = collections.Counter()
    per = collections.defaultdict(collections.Counter)
    for g in games:
        tags = {k for k in ("scores", "series", "awards", "dev", "pub", "released", "wiki") if k in g}
        tags |= {"id:" + k for k in g.get("ids", {})}
        for t in tags: have[t] += 1
        for p in g.get("platforms", []):
            per[p]["games"] += 1
            for t in tags & {"scores", "series", "awards", "dev"}: per[p][t] += 1
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
    lines = [f"# LOLAS database build {dt.date.today()}", "", f"Games: **{n:,}**", "",
             "| Data | Games | % |", "|---|---|---|"]
    for t, c in sorted(have.items(), key=lambda x: -x[1]):
        lines.append(f"| {t} | {c:,} | {pct(c, n)} |")
    lines += ["", "## By platform (100+ games)", "",
              "| Platform | Games | Scores | Series | Awards | Developer |", "|---|---|---|---|---|---|"]
    for p, c in sorted(per.items(), key=lambda x: -x[1]["games"]):
        if c["games"] < 100: break
        lines.append(f"| {entities.get(p, p)} | {c['games']:,} | {pct(c['scores'], c['games'])} | "
                     f"{pct(c['series'], c['games'])} | {pct(c['awards'], c['games'])} | {pct(c['dev'], c['games'])} |")
    return "\n".join(lines) + "\n"

def main(out="build/out"):
    entities = json.load(open(f"{out}/entities.json", encoding="utf-8"))
    games = [add_keys(g) for g in load_games(out)]
    for g in games: entities.setdefault(g["id"], g["name"])   # sequels/follows point at games
    problems = check(games, entities)
    if problems:
        print("\n".join(problems[:50]))
        raise SystemExit(f"{len(problems)} problems - database not written")
    db = {"format": 1, "built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
          "sources": SOURCES, "credits": "See CREDITS.md in https://github.com/SimplyAustinYT/lolas-database",
          "names": entities, "games": games}
    with gzip.open(f"{out}/lolas-db.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(db, fh, ensure_ascii=False, separators=(",", ":"))
    open(f"{out}/report.md", "w", encoding="utf-8").write(report(games, entities))
    print(f"wrote {len(games)} games, {os.path.getsize(f'{out}/lolas-db.json.gz') / 1e6:.1f} MB")

if __name__ == "__main__":
    main(*sys.argv[1:])
