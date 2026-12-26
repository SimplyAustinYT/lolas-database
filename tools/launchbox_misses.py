# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Diagnostics only (changes nothing): why LaunchBox games whose name IS in Wikidata, but on other platforms, are
not linked, and what a looser port rule would add.
  python tools/launchbox_misses.py <Metadata.xml> <build/out folder>
Runs the real matcher, records every time the port rule turns a game down and why, then tries one candidate rule:
  accept the one Wikidata game with that name (name unique to it, not a short word) when the LaunchBox year is from
  its first release year up to PORT_YEARS later (ports and conversions come out after the original).
Prints counts by reason and platform, and 20 random sample gains to check by eye.
"""
import collections, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "matching")); sys.path.insert(0, os.path.join(HERE, "..", "build"))
import matcher
from launchbox import iter_xml, lb_year, load_games

PORT_YEARS = int(os.environ.get("PORT_YEARS", "6"))
# MODERN_ONLY=1: only games first released in 2010 or later, ported to a current console or PC (where same-named
# homebrew and unofficial clones of old games don't come up)
MODERN_ONLY = os.environ.get("MODERN_ONLY") == "1"
# SEVERAL=1: the candidate is instead "of several same-named games, the only one released within a year of LaunchBox's"
SEVERAL = os.environ.get("SEVERAL") == "1"
MODERN = {"Nintendo Switch", "Nintendo Switch 2", "Sony Playstation 4", "Sony Playstation 5", "Sony Playstation Vita",
          "Microsoft Xbox One", "Microsoft Xbox Series X/S", "Nintendo 3DS", "Nintendo Wii U", "Windows", "Linux",
          "Apple Mac OS", "Android", "Apple iOS"}

def main(xml_path, out):
    pm = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
    ents = {}
    if os.path.exists(f"{out}/entities.json"):
        ents = json.load(open(f"{out}/entities.json", encoding="utf-8"))
        ents = {q: (v if isinstance(v, str) else v.get("name", "")) for q, v in ents.items()}
    print("IGDB platform lists:", "used" if os.path.exists(f"{out}/igdb_facts.json") else
          "MISSING - counts will be higher than the real build's")
    idx = matcher.Index(list(load_games(out)), pm, ents)
    original = matcher.Index.other_platform
    turned_down = collections.Counter()
    state = {"cand": None}

    def other_platform(self, elsewhere, year, developer="", platform=""):
        q = original(self, elsewhere, year, developer, platform)
        state["cand"] = None
        if q or not elsewhere: return q
        if len(elsewhere) != 1:
            turned_down["several Wikidata games share the name"] += 1
            if SEVERAL and year:
                near = [(qq, g) for qq, (g, k) in elsewhere.items()
                        if any(abs(year - y) <= 1 for y in (g.get("released") or {}).values())]
                if len(near) == 1: state["cand"] = near[0]
            return None
        qq, (g, k) = next(iter(elsewhere.items()))
        if len(self.keys.get(k, [])) != 1: turned_down["the name also belongs to other games"] += 1; return None
        if len(k.split()) < 2 and len(k) < 8: turned_down["short one-word name"] += 1; return None
        first = min(g.get("released", {}).values(), default=None)
        if not year: turned_down["no LaunchBox year, developer differs"] += 1; return None
        if not first: turned_down["no Wikidata year, developer differs"] += 1; return None
        d = year - first
        bucket = ("earlier than the original" if d < 0 else f"{d} year(s) later" if d <= PORT_YEARS
                  else f"more than {PORT_YEARS} years later")
        turned_down["year differs, developer differs: " + bucket] += 1
        if not SEVERAL and 0 <= d <= PORT_YEARS and (not MODERN_ONLY or first >= 2010): state["cand"] = (qq, g)
        return None

    matcher.Index.other_platform = other_platform
    gains, per_plat = [], collections.Counter()
    n = 0
    for tag, rec in iter_xml(xml_path, {"Game"}):
        if not rec.get("DatabaseID", "").isdigit(): continue
        n += 1
        name, plat, year, dev = rec.get("Name", ""), rec.get("Platform", ""), lb_year(rec), rec.get("Developer", "")
        if idx.by_wiki(rec.get("WikipediaURL", "")): continue
        state["cand"] = None
        if idx.by_name([name], plat, year, dev, collections.Counter()): continue
        if state["cand"] and (not MODERN_ONLY or plat in MODERN):
            q, g = state["cand"]
            gains.append((name, plat, year, dev, q, g.get("name"), dict(g.get("released", {})), g.get("platforms", [])[:6]))
            per_plat[plat] += 1
    print(f"LaunchBox games read: {n:,}\n")
    print("Port rule turned these down (Wikidata has the name, on other platforms only):")
    for r, c in turned_down.most_common(): print(f"  {c:7,}  {r}")
    print(f"\nCandidate rule (unique name, LaunchBox year 0-{PORT_YEARS} years after the first release) would add "
          f"{len(gains):,} links. By platform:")
    for p, c in per_plat.most_common(25): print(f"  {c:6,}  {p}")
    random.seed(20261226)
    print("\n20 random sample gains (LaunchBox name | platform | year | developer  ->  Wikidata game | releases | platforms):")
    for s in random.sample(gains, min(20, len(gains))):
        print(f"  {s[0]} | {s[1]} | {s[2]} | {s[3] or '-'}  ->  {s[5]} ({s[4]}) | {s[6]} | {s[7]}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
