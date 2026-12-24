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
from names import key

def iter_xml(path, tags):
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag in tags:
            yield el.tag, {c.tag: (c.text or "").strip() for c in el}
            el.clear()

def wiki_title(url):
    m = re.match(r"https?://en\.(?:m\.)?wikipedia\.org/wiki/([^#?]+)", url or "")
    if not m: return None
    t = unquote(m.group(1)).replace("_", " ").strip()
    return t[:1].upper() + t[1:] if t else None

def lb_year(rec):
    y = (rec.get("ReleaseYear") or rec.get("ReleaseDate") or "")[:4]
    return int(y) if y.isdigit() else None

class Index:
    def __init__(self, games, platform_map):
        self.wiki = {}
        self.keys = collections.defaultdict(list)
        self.platform_map = platform_map
        for g in games:
            if g.get("wiki"): self.wiki[g["wiki"]] = g["id"]
            for k in g.get("keys", []):
                self.keys[k].append(g)

    def by_wiki(self, url):
        t = wiki_title(url)
        return self.wiki.get(t) if t else None

    def by_name(self, names, platform, year):
        qp = set(self.platform_map.get(platform, []))
        if not qp: return None
        hits = {}
        for n in names:
            k = key(n)
            for g in self.keys.get(k, []):
                gp = set(g.get("platforms", []))
                if not gp & qp: continue
                yrs = [y for p, y in g.get("released", {}).items() if p in qp or p == ""]
                if year and yrs and min(abs(year - y) for y in yrs) > 1: continue
                hits[g["id"]] = g
        if len(hits) == 1:
            return next(iter(hits))
        if len(hits) > 1 and year:      # tie-break on an exact year, else give up
            exact = [q for q, g in hits.items()
                     if any(y == year for p, y in g.get("released", {}).items() if p in qp or p == "")]
            if len(exact) == 1: return exact[0]
        return None

def load_games(out):
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            if "keys" not in g:
                g["keys"] = sorted({key(n) for n in g.get("names", [g["name"]]) if key(n)})
            yield g

def match(xml_path, out):
    pm = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
    idx = Index(list(load_games(out)), pm)
    alts = collections.defaultdict(list)
    games = []
    for tag, rec in iter_xml(xml_path, {"Game", "GameAlternateName"}):
        if tag == "GameAlternateName":
            if rec.get("DatabaseID") and rec.get("AlternateName"):
                alts[rec["DatabaseID"]].append(rec["AlternateName"])
        elif rec.get("DatabaseID", "").isdigit():
            games.append((rec["DatabaseID"], rec.get("Name", ""), rec.get("Platform", ""),
                          lb_year(rec), rec.get("WikipediaURL", "")))
    links, stats = {}, collections.Counter()
    per_plat = collections.defaultdict(collections.Counter)
    for lbid, name, plat, year, wurl in games:
        q, how = idx.by_wiki(wurl), "wiki"
        if not q:
            q, how = idx.by_name([name], plat, year), "name"
        if not q and alts.get(lbid):
            q, how = idx.by_name(alts[lbid], plat, year), "alt"
        stats["games"] += 1; per_plat[plat]["games"] += 1
        if q:
            links[lbid] = [q, how]; stats[how] += 1; per_plat[plat]["linked"] += 1
    json.dump(links, open(f"{out}/lbdb.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines = ["# LaunchBox link", "", f"LaunchBox games: {stats['games']:,}. Linked: {len(links):,} "
             f"({100 * len(links) / max(1, stats['games']):.0f}%) - by Wikipedia link {stats['wiki']:,}, "
             f"by name {stats['name']:,}, by alternate name {stats['alt']:,}.", "",
             "| LaunchBox platform | Games | Linked |", "|---|---|---|"]
    for p, c in sorted(per_plat.items(), key=lambda x: -x[1]["games"])[:80]:
        lines.append(f"| {p} | {c['games']:,} | {100 * c['linked'] / c['games']:.0f}% |")
    open(f"{out}/lbdb_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(lines[2])

def platforms(xml_path, dest):
    names = sorted({rec["Name"] for tag, rec in iter_xml(xml_path, {"Platform"}) if rec.get("Name")})
    open(dest, "w", encoding="utf-8").write("\n".join(names) + "\n")
    print(len(names), "LaunchBox platforms")

if __name__ == "__main__":
    {"platforms": platforms, "match": match}[sys.argv[1]](*sys.argv[2:])
