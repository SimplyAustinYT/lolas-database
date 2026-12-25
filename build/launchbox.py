# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Link LaunchBox Games Database IDs to LOLAS (Wikidata) IDs.

  python build/launchbox.py platforms <Metadata.xml> <out/lb_platforms.txt>
  python build/launchbox.py match <Metadata.xml> <build/out folder>

LaunchBox's names and text are read only while matching. The only thing
written is lbdb.json: {"<LaunchBox ID>": ["<Wikidata ID>", "<how>"]}.
"""
import collections, json, os, re, sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import key, keys
from matcher import Index, RANK, wiki_title
from igdb import igdb_platform_ids

def iter_xml(path, tags):
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag in tags:
            yield el.tag, {c.tag: (c.text or "").strip() for c in el}
            el.clear()

def lb_year(rec):
    y = (rec.get("ReleaseYear") or rec.get("ReleaseDate") or "")[:4]
    return int(y) if y.isdigit() else None

def load_games(out):
    # IGDB's platform lists (igdb.py, run earlier in the build) count too: Wikidata often lists only some systems
    facts = {}
    if os.path.exists(f"{out}/igdb_facts.json"):
        try: facts = json.load(open(f"{out}/igdb_facts.json", encoding="utf-8"))
        except Exception as e: print(f"ignoring igdb_facts.json: {e}")
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            extra, _ = igdb_platform_ids((facts.get(g["id"]) or {}).get("platforms") or [])
            if extra: g["platforms"] = g.get("platforms", []) + [p for p in extra if p not in g.get("platforms", [])]
            if "keys" not in g:
                ks = []
                for n in g.get("names", []) + [g["name"]]:
                    for k in keys(n):
                        if k not in ks: ks.append(k)
                g["keys"] = ks
            yield g

# Store re-releases of older games: "Arcade Archives Rolling Thunder", "ACA NEOGEO Metal Slug 3".
# The rest of the name is the original game, on another platform and from an earlier year.
RERELEASE = re.compile(r"^(?:arcade archives|aca neo ?geo|sega ages|johnny turbo'?s arcade|"
                       r"atari flashback classics|namco museum archives|capcom arcade stadium)\s*[:\-]?\s+(.+)$", re.I)

def rerelease(idx, name, year):
    """The original game behind a store re-release, when its name belongs to one game only."""
    m = RERELEASE.match((name or "").strip())
    if not m: return None
    rest = m.group(1).strip()
    k = keys(rest)[0] if keys(rest) else ""
    if not k or (len(k.split()) < 2 and len(k) < 6): return None
    gs = {g["id"]: g for g in idx.keys.get(k, [])}
    if len(gs) != 1: return None
    g = next(iter(gs.values()))
    first = min(g.get("released", {}).values(), default=None)
    if year and first and first > year: return None          # a re-release can't predate the original
    return g["id"]

SAMPLE_PLATFORMS = {"Nintendo Entertainment System", "Super Nintendo Entertainment System", "Sony Playstation",
                    "Sony Playstation 2", "Sega Genesis", "Arcade", "Nintendo Switch", "Microsoft Xbox 360",
                    "Nintendo DS", "Windows", "Commodore 64"}

def match(xml_path, out):
    pm = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
    ents = {}
    if os.path.exists(f"{out}/entities.json"):
        ents = json.load(open(f"{out}/entities.json", encoding="utf-8"))
        ents = {q: (v if isinstance(v, str) else v.get("name", "")) for q, v in ents.items()}
    idx = Index(list(load_games(out)), pm, ents)
    alts = collections.defaultdict(list)
    games = []
    for tag, rec in iter_xml(xml_path, {"Game", "GameAlternateName"}):
        if tag == "GameAlternateName":
            if rec.get("DatabaseID") and rec.get("AlternateName"):
                alts[rec["DatabaseID"]].append(rec["AlternateName"])
        elif rec.get("DatabaseID", "").isdigit():
            games.append((rec["DatabaseID"], rec.get("Name", ""), rec.get("Platform", ""),
                          lb_year(rec), rec.get("WikipediaURL", ""), rec.get("Developer", "")))
    links, stats = {}, collections.Counter()
    per_plat = collections.defaultdict(collections.Counter)
    why, why_plat = collections.Counter(), collections.defaultdict(collections.Counter)
    samples = collections.defaultdict(list)
    for lbid, name, plat, year, wurl, dev in games:
        q, how = idx.by_wiki(wurl), "wiki"
        miss = collections.Counter()
        if not q:
            q, how = idx.by_name([name], plat, year, dev, miss), "name"
        if not q and alts.get(lbid):
            miss = collections.Counter()
            q, how = idx.by_name([name] + alts[lbid], plat, year, dev, miss), "alt"
        stats["games"] += 1; per_plat[plat]["games"] += 1
        if not q:
            q2 = rerelease(idx, name, year)
            if q2: q, how = q2, "rerelease"
        if q and miss.get("linked although Wikidata lists other platforms"):
            how = "port"
        if q:
            links[lbid] = [q, how]; stats[how] += 1; per_plat[plat]["linked"] += 1
        else:
            r = max(miss, key=RANK.get) if miss else "no name found"
            why[r] += 1; why_plat[plat][r] += 1
            if plat in SAMPLE_PLATFORMS and len(samples[(plat, r)]) < 400:
                samples[(plat, r)].append(f"{name} ({year or '?'})")
    json.dump(links, open(f"{out}/lbdb.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines = ["# LaunchBox link", "", f"LaunchBox games: {stats['games']:,}. Linked: {len(links):,} "
             f"({100 * len(links) / max(1, stats['games']):.0f}%) - by Wikipedia link {stats['wiki']:,}, "
             f"by name {stats['name']:,}, by alternate name {stats['alt']:,}, "
             f"as a port Wikidata does not list {stats['port']:,}, "
             f"as a store re-release (Arcade Archives and the like) {stats['rerelease']:,}.", "",
             "| LaunchBox platform | Games | Linked |", "|---|---|---|"]
    for p, c in sorted(per_plat.items(), key=lambda x: -x[1]["games"])[:120]:
        w = why_plat[p]
        top = ", ".join(f"{r} {n:,}" for r, n in w.most_common(2))
        lines.append(f"| {p} | {c['games']:,} | {100 * c['linked'] / c['games']:.0f}% | {top} |")
    lines[4:6] = ["| LaunchBox platform | Games | Linked | Main reasons for misses |", "|---|---|---|---|"]
    lines += ["", "## Why games were not linked", ""] + [f"- {r}: {n:,}" for r, n in why.most_common()]
    lines += ["", "## Sample misses (every 20th of the first 400, to find matching gaps)", ""]
    for (p, r), names in sorted(samples.items()):
        lines.append(f"- **{p}, {r}:** " + "; ".join(names[::20]))
    open(f"{out}/lbdb_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(lines[2])

def platforms(xml_path, dest):
    names = sorted({rec["Name"] for tag, rec in iter_xml(xml_path, {"Platform"}) if rec.get("Name")})
    open(dest, "w", encoding="utf-8").write("\n".join(names) + "\n")
    print(len(names), "LaunchBox platforms")

if __name__ == "__main__":
    {"platforms": platforms, "match": match}[sys.argv[1]](*sys.argv[2:])
