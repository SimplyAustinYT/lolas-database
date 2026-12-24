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

COMPANY_NOISE = {"inc", "ltd", "co", "corp", "corporation", "llc", "gmbh", "ag", "sa", "kk", "plc",
                 "games", "game", "studio", "studios", "entertainment", "software", "interactive",
                 "productions", "digital", "media", "the", "limited", "company", "group", "japan",
                 "america", "usa", "europe", "uk"}

def company_tokens(name):
    return {t for t in key(name).split() if t not in COMPANY_NOISE and len(t) > 1}

# Key tiers, strongest first. "main:" (subtitle dropped) is weakest and needs an exact year.
TIERS = ("", "num:", "sq:", "main:")

def tier_of(k):
    return next((t for t in TIERS[1:] if k.startswith(t)), "")

class Index:
    def __init__(self, games, platform_map, entities=None):
        self.wiki = {}
        self.keys = collections.defaultdict(list)
        self.platform_map = platform_map
        self.entities = entities or {}
        for g in games:
            if g.get("wiki"): self.wiki[g["wiki"]] = g["id"]
            seen = set()
            for k in g.get("keys", []):
                if k not in seen:
                    seen.add(k); self.keys[k].append(g)

    def by_wiki(self, url):
        t = wiki_title(url)
        return self.wiki.get(t) if t else None

    @staticmethod
    def years(g, qp):
        return [y for p, y in g.get("released", {}).items() if not qp or p in qp or p == ""]

    def dev_hits(self, hits, developer):
        want = set()
        for d in re.split(r"[,;/]", developer or ""):
            want |= company_tokens(d)
        if not want: return []
        out = []
        for q, g in hits.items():
            have = set()
            for e in g.get("dev", []) + g.get("pub", []):
                have |= company_tokens(self.entities.get(e, ""))
            if have & want: out.append(q)
        return out

    def by_name(self, names, platform, year, developer="", why=None):
        """One game ID or None. 'why' (a Counter) gets the reason for a miss."""
        qp = set(self.platform_map.get(platform, []))
        if not qp:
            if why is not None: why["platform not mapped"] += 1
            return None
        lb_keys = []
        for n in names:
            for k in keys(n):
                if k not in lb_keys: lb_keys.append(k)
        reason = "no name found"
        for tier in TIERS:
            hits, nameonly = {}, {}
            for k in (k for k in lb_keys if tier_of(k) == tier):
                for g in self.keys.get(k, []):
                    gp = set(g.get("platforms", []))
                    if gp and not gp & qp:
                        reason = max(reason, "name found, other platform", key=RANK.get); continue
                    yrs = self.years(g, qp)
                    if year and yrs and min(abs(year - y) for y in yrs) > 1:
                        reason = max(reason, "name found, year differs", key=RANK.get); continue
                    (hits if gp else nameonly)[g["id"]] = g
            if tier == "main:":      # weakest keys: need an exact year
                hits = {q: g for q, g in hits.items() if year and year in self.years(g, qp)}
                nameonly = {}
            q = self.pick(hits, year, qp, developer)
            if q: return q
            if hits: reason = "several games, could not pick"; break
            # games Wikidata gives no platform: only if nothing else carries the name at all
            if len(nameonly) == 1:
                q, g = next(iter(nameonly.items()))
                k_all = set(g.get("keys", [])) & set(lb_keys)
                if all(len(self.keys[k]) == 1 for k in k_all) and (not year or year in self.years(g, set())):
                    return q
            elif len(nameonly) > 1:
                reason = "several games, could not pick"
        if why is not None: why[reason] += 1
        return None

    def pick(self, hits, year, qp, developer):
        if len(hits) == 1: return next(iter(hits))
        if not hits: return None
        cand = hits
        if year:
            exact = {q: g for q, g in hits.items() if year in self.years(g, qp)}
            if len(exact) == 1: return next(iter(exact))
            if exact: cand = exact
        dev = self.dev_hits(cand, developer)
        return dev[0] if len(dev) == 1 else None

RANK = {"no name found": 0, "name found, other platform": 1, "name found, year differs": 2,
        "several games, could not pick": 3}

def load_games(out):
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            if "keys" not in g:
                ks = []
                for n in g.get("names", []) + [g["name"]]:
                    for k in keys(n):
                        if k not in ks: ks.append(k)
                g["keys"] = ks
            yield g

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
    for lbid, name, plat, year, wurl, dev in games:
        q, how = idx.by_wiki(wurl), "wiki"
        miss = collections.Counter()
        if not q:
            q, how = idx.by_name([name], plat, year, dev, miss), "name"
        if not q and alts.get(lbid):
            miss = collections.Counter()
            q, how = idx.by_name([name] + alts[lbid], plat, year, dev, miss), "alt"
        stats["games"] += 1; per_plat[plat]["games"] += 1
        if q:
            links[lbid] = [q, how]; stats[how] += 1; per_plat[plat]["linked"] += 1
        else:
            r = max(miss, key=RANK.get) if miss else "no name found"
            why[r] += 1; why_plat[plat][r] += 1
    json.dump(links, open(f"{out}/lbdb.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines = ["# LaunchBox link", "", f"LaunchBox games: {stats['games']:,}. Linked: {len(links):,} "
             f"({100 * len(links) / max(1, stats['games']):.0f}%) - by Wikipedia link {stats['wiki']:,}, "
             f"by name {stats['name']:,}, by alternate name {stats['alt']:,}.", "",
             "| LaunchBox platform | Games | Linked |", "|---|---|---|"]
    for p, c in sorted(per_plat.items(), key=lambda x: -x[1]["games"])[:120]:
        w = why_plat[p]
        top = ", ".join(f"{r} {n:,}" for r, n in w.most_common(2))
        lines.append(f"| {p} | {c['games']:,} | {100 * c['linked'] / c['games']:.0f}% | {top} |")
    lines[4:6] = ["| LaunchBox platform | Games | Linked | Main reasons for misses |", "|---|---|---|---|"]
    lines += ["", "## Why games were not linked", ""] + [f"- {r}: {n:,}" for r, n in why.most_common()]
    open(f"{out}/lbdb_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(lines[2])

def platforms(xml_path, dest):
    names = sorted({rec["Name"] for tag, rec in iter_xml(xml_path, {"Platform"}) if rec.get("Name")})
    open(dest, "w", encoding="utf-8").write("\n".join(names) + "\n")
    print(len(names), "LaunchBox platforms")

if __name__ == "__main__":
    {"platforms": platforms, "match": match}[sys.argv[1]](*sys.argv[2:])
