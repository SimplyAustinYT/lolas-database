# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Number of players and ESRB rating for console games, from libretro-database (MIT), joined through the checksums
and serials the database already links to games.
  python build/libretro_facts.py <libretro-database folder> <lolas-db.jsonl.gz>
Reads metadat/maxusers ("users 2" per CRC) and metadat/esrb ("esrb_rating T" per serial or CRC). Adds to games:
  "players": 4        the most players any linked release supports
  "esrb": "T"         the rating most linked releases carry (E, E10+, T, M, AO, K-A, EC, RP)
Only checksums and serials that point to exactly one game are used (the same rule as the dump links).
"""
import collections, glob, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from libretro import parse_dat, first

ESRB = {"E", "E10+", "T", "M", "AO", "K-A", "EC", "RP"}

def keys_of(g):
    out = []
    for s in g.get("serial", []): out.append(("s", str(s).upper()))
    for rom in g.get("rom", []):
        c = first(rom, "crc")
        if c and re.fullmatch(r"[0-9A-Fa-f]{8}", c): out.append(("c", c.upper()))
        for s in rom.get("serial", []): out.append(("s", str(s).upper()))
    return out

def collect(repo, crcs, serials):
    players, ratings = {}, collections.defaultdict(collections.Counter)
    def game_for(k):
        return crcs.get(k[1]) if k[0] == "c" else serials.get(k[1])
    for dat in sorted(glob.glob(f"{repo}/metadat/maxusers/*.dat")):
        for g in parse_dat(open(dat, encoding="utf-8", errors="replace").read()):
            u = first(g, "users")
            if not (u and str(u).isdigit() and 1 <= int(u) <= 64): continue
            for k in keys_of(g):
                q = game_for(k)
                if q: players[q] = max(players.get(q, 0), int(u))
    for dat in sorted(glob.glob(f"{repo}/metadat/esrb/*.dat")):
        for g in parse_dat(open(dat, encoding="utf-8", errors="replace").read()):
            r = (first(g, "esrb_rating") or "").strip().upper()
            if r not in ESRB: continue
            for k in keys_of(g):
                q = game_for(k)
                if q: ratings[q][r] += 1
    return players, {q: c.most_common(1)[0][0] for q, c in ratings.items()}

def main(repo, db):
    with gzip.open(db, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        games = [json.loads(l) for l in f if l.strip()]
    crcs = {k.upper(): v for k, v in (header.get("crcs") or {}).items()}
    serials = {k.upper(): v for k, v in (header.get("serials") or {}).items()}
    players, esrb = collect(repo, crcs, serials)
    if not players and not esrb:
        print("libretro facts: nothing read; database left as it was"); return
    header.setdefault("sources", {})["libretro-facts"] = {
        "use": "number of players and ESRB rating, joined through linked checksums and serials (MIT)",
        "url": "https://github.com/libretro/libretro-database"}
    tmp = db + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as out:
        out.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for g in games:
            g.pop("players", None); g.pop("esrb", None)
            if g["id"] in players: g["players"] = players[g["id"]]
            if g["id"] in esrb: g["esrb"] = esrb[g["id"]]
            out.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, db)
    print(f"libretro facts: number of players for {len(players):,} games, ESRB rating for {len(esrb):,}")

if __name__ == "__main__":
    main(*sys.argv[1:3])
