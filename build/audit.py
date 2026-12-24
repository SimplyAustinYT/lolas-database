# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Sweep the built data for outliers and logic problems.

  python build/audit.py <build/out folder>
Writes <out>/audit.md and prints it. Findings are warnings for review; only
the hard checks in assemble.py stop a build.
"""
import collections, gzip, json, statistics, sys

def audit(db):
    games, names = db["games"], db["names"]
    by_id = {g["id"]: g for g in games}
    out = []
    def section(title, items, limit=15, note=""):
        out.append(f"\n## {title} ({len(items):,})")
        if note: out.append(note)
        for i in items[:limit]: out.append(f"- {i}")

    # 1. outlets whose scores look off (wrong scale or one bad entry)
    per_outlet = collections.defaultdict(list)
    for g in games:
        for s in g.get("scores", []): per_outlet[s["by"]].append((s["score"], g["id"], s["raw"]))
    odd_outlets, odd_scores = [], []
    for by, vals in per_outlet.items():
        xs = [v for v, _, _ in vals]
        if len(xs) >= 30:
            med = statistics.median(xs)
            if med < 30: odd_outlets.append(f"{names.get(by, by)} ({by}): median {med:.0f} over {len(xs)} scores - wrong scale?")
            sd = statistics.pstdev(xs) or 1
            for v, gid, raw in vals:
                if abs(v - med) > 4 * sd and v < 20:
                    odd_scores.append(f"{by_id[gid]['name']} ({gid}): {names.get(by, by)} {raw} vs median {med:.0f}")
    section("Outlets with suspicious score scales", odd_outlets)
    section("Single scores far from their outlet's usual range", odd_scores)

    # 2. same outlet scoring the same game more than once on one platform
    dupes = []
    for g in games:
        seen = collections.Counter((s["by"], s.get("platform"), s.get("method")) for s in g.get("scores", []))
        for (by, p, _m), c in seen.items():
            if c > 1: dupes.append(f"{g['name']} ({g['id']}): {names.get(by, by)} x{c} on {names.get(p, p or 'any platform')}")
    section("Duplicate scores (same outlet, same platform)", dupes,
            note="The matcher should pick one: prefer the one with a review count, else the highest-ranked claim.")

    # 3. release years before the platform's first game year (bad dates or wrong platform)
    first_year = collections.defaultdict(list)
    for g in games:
        for p, y in g.get("released", {}).items():
            if p: first_year[p].append(y)
    p05 = {p: sorted(ys)[len(ys) // 20] for p, ys in first_year.items() if len(ys) >= 40}
    early = []
    for g in games:
        for p, y in g.get("released", {}).items():
            if p in p05 and y < p05[p] - 8:
                early.append(f"{g['name']} ({g['id']}): {names.get(p, p)} {y}, but 95% of that platform's games are {p05[p]}+")
    section("Release years far earlier than the platform's games", early)

    # 4. many platforms (often compilations / engines / wrong class)
    wide = sorted((g for g in games if len(g.get("platforms", [])) >= 15), key=lambda g: -len(g["platforms"]))
    section("Games on 15+ platforms (check they are single games)", [f"{g['name']} ({g['id']}): {len(g['platforms'])}" for g in wide])

    # 5. matching risks: the same key used by many different games on the same platform
    key_plat = collections.defaultdict(set)
    for g in games:
        for k in g.get("keys", [])[:1]:
            for p in g.get("platforms", []) or [""]:
                key_plat[(k, p)].add(g["id"])
    clashes = sorted(((k, p, ids) for (k, p), ids in key_plat.items() if len(ids) > 1), key=lambda x: -len(x[2]))
    section("Name clashes: different games with the same name on the same platform", 
            [f"'{k}' on {names.get(p, p or 'no platform')}: {len(ids)} games ({', '.join(sorted(ids)[:5])})" for k, p, ids in clashes],
            note="Year and IDs must break these ties; with no tie-breaker the matcher must show nothing.")

    # 6. structure
    no_plat = [g for g in games if not g.get("platforms")]
    self_ref = [f"{g['name']} ({g['id']})" for g in games if g["id"] in g.get("follows", []) + g.get("followedBy", [])]
    missing_names = sorted({q for g in games for k in ("platforms", "dev", "pub") for q in g.get(k, []) if q not in names})
    bad_ordinal = [f"{g['name']} ({g['id']}): '{s['n']}'" for g in games for s in g.get("series", []) if "n" in s and not s["n"].replace(".", "").replace("+", "").isalnum()]
    long_names = [f"{g['id']}: {len(g['names'])} names" for g in games if len(g.get("names", [])) > 60]
    empty_keys = [f"{g['name']} ({g['id']})" for g in games if not g.get("keys")]
    section("Games with no platform", [f"{g['name']} ({g['id']})" for g in no_plat], limit=5)
    section("Sequel links pointing at themselves", self_ref)
    section("Platforms/companies with no name", missing_names, limit=10)
    section("Non-numeric series order", bad_ordinal, limit=10)
    section("Games with 60+ names (alias spam?)", long_names, limit=10)
    section("Games with no usable name key", empty_keys, limit=10)

    # 7. external ID oddities
    multi = [f"{g['name']} ({g['id']}): {len(g['ids']['steam'])} Steam IDs" for g in games if len(g.get("ids", {}).get("steam", [])) > 3]
    steam_shared = collections.defaultdict(list)
    for g in games:
        for s in g.get("ids", {}).get("steam", []): steam_shared[s].append(g["id"])
    shared = [f"Steam {s}: {', '.join(v[:5])}" for s, v in steam_shared.items() if len(v) > 1]
    section("Games with many Steam IDs", multi, limit=10)
    section("Steam IDs shared by several games", shared, limit=10,
            note="Player counts for these must not be shown on every game sharing the ID without checking.")

    head = [f"# Data sweep", "", f"Games checked: {len(games):,}. Outlets with scores: {len(per_outlet):,}."]
    return "\n".join(head + out) + "\n"

def main(out="build/out"):
    db = json.load(gzip.open(f"{out}/lolas-db.json.gz", "rt", encoding="utf-8"))
    text = audit(db)
    open(f"{out}/audit.md", "w", encoding="utf-8").write(text)
    print(text)

if __name__ == "__main__":
    main(*sys.argv[1:])
