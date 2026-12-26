# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""The one set of matching rules, used by the build (LaunchBox link) and by the user side.

Build side:  Index(games, platform_map, entity_names).by_name(...)
User side:   m = Matcher(read_db("lolas-db.jsonl.gz"))      # build/assemble.py read_db
             m.match({"title": ..., "platform": ..., "year": ..., "developer": ...,
                      "launchbox_id": ..., "steam": ..., "wikipedia": ..., "serial": ...,
                      "crc": ..., "file": ..., "alternate_names": [...]})
             -> (LOLAS ID, how) or (None, reason)
The LOLAS helper's C# matcher must give the same answers as this file (tests/test_matcher.py).
"""
import collections, os, re, sys
from urllib.parse import unquote
sys.path.insert(0, os.path.dirname(__file__))
from names import key, keys, similarity, parse

def wiki_title(url):
    m = re.match(r"https?://en\.(?:m\.)?wikipedia\.org/wiki/([^#?]+)", url or "")
    if not m: return None
    t = unquote(m.group(1)).replace("_", " ").strip()
    return t[:1].upper() + t[1:] if t else None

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
    def year_ok(g, qp, year):
        """Year within 1 of this platform's release. When Wikidata gives no year for this platform,
        only a first-release year: a port can come out later, never earlier."""
        if not year: return True
        rel = g.get("released", {})
        own = [y for p, y in rel.items() if p in qp]
        if own: return min(abs(year - y) for y in own) <= 1
        other = list(rel.values())
        return not other or year >= min(other) - 1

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
        elsewhere, year_off = {}, {}
        for tier in TIERS:
            hits, nameonly = {}, {}
            for k in (k for k in lb_keys if tier_of(k) == tier):
                for g in self.keys.get(k, []):
                    gp = set(g.get("platforms", []))
                    if gp and not gp & qp:
                        reason = max(reason, "name found, other platform", key=RANK.get)
                        if tier == "": elsewhere[g["id"]] = (g, k)
                        continue
                    if not self.year_ok(g, qp, year):
                        reason = max(reason, "name found, year differs", key=RANK.get)
                        if tier == "": year_off[g["id"]] = g
                        continue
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
        q = self.other_platform(elsewhere, year, developer, platform)
        if q:
            if why is not None: why["linked although Wikidata lists other platforms"] += 1
            return q
        # the year differs (often a re-release year): accept one game when its developer or publisher matches
        dev = self.dev_hits(year_off, developer) if len(year_off) <= 3 else []
        if len(dev) == 1:
            if why is not None: why["linked by developer although the year differs"] += 1
            return dev[0]
        if why is not None: why[reason] += 1
        return None

    def other_platform(self, elsewhere, year, developer="", platform=""):
        """Wikidata often misses a port (a Switch or C64 version). Accept the game anyway when the
        name belongs to that one game only, the name is not a short common word, and the year is exact
        or the developer/publisher matches. Also accepted: a game first released in 2010 or later that
        reached a current console 0-3 years after (indie PC games ported to Switch, PS4, Vita, Xbox One);
        tested on a sample before adding (tools/launchbox_misses.py: 20 of 20 right). Older games are
        left out of that rule: same-named homebrew and unofficial clones made it wrong there."""
        if len(elsewhere) != 1: return None
        q, (g, k) = next(iter(elsewhere.items()))
        if len(self.keys.get(k, [])) != 1: return None
        if len(k.split()) < 2 and len(k) < 8: return None
        if year and year in self.years(g, set()): return q
        if self.dev_hits({q: g}, developer): return q
        first = min(g.get("released", {}).values(), default=None)
        if year and first and first >= 2010 and 0 <= year - first <= 3 and platform in MODERN_PORT_PLATFORMS: return q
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

MODERN_PORT_PLATFORMS = {"Nintendo Switch", "Nintendo Switch 2", "Sony Playstation 4", "Sony Playstation 5",
                         "Sony Playstation Vita", "Microsoft Xbox One", "Microsoft Xbox Series X/S", "Nintendo 3DS",
                         "Nintendo Wii U", "Android"}

RANK = {"no name found": 0, "name found, other platform": 1, "name found, year differs": 2,
        "several games, could not pick": 3}


def norm_serial(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())

STEAM_IN_PATH = re.compile(r"(?:steam://(?:rungameid|run)/|steamapps[\\/]common[\\/].*?appid=)(\d+)", re.I)
SERIAL_IN_PATH = re.compile(r"\b([A-Z]{4})[-_ ]?(\d{5})\b")       # SLUS-00067, BLUS30443

class Matcher:
    """User side: find one of the user's games in the LOLAS database. Runs on the user's PC only."""
    FUZZY_MIN = 0.85

    def __init__(self, db):
        self.db = db
        games = db.get("games", [])
        self.by_id = {g["id"]: g for g in games}
        self.index = Index(games, db.get("platforms", {}), db.get("names", {}))
        self.launchbox = db.get("launchbox", {})
        self.crcs = db.get("crcs", {})
        self.serials = {norm_serial(k): q for k, q in db.get("serials", {}).items()}
        self.steam = collections.defaultdict(set)
        for g in games:
            for sid in g.get("ids", {}).get("steam", []):
                self.steam[str(sid)].add(g["id"])
        self.dumpkey = collections.defaultdict(set)      # exact dump names: "Castlevania - ... (USA)"
        for g in games:
            for n in g.get("dumpNames", []):
                self.dumpkey[n.lower()].add(g["id"])

    def match(self, game):
        """game: dict with any of title, platform, year, developer, launchbox_id, steam, wikipedia,
        serial, crc, file, alternate_names. Returns (LOLAS ID, how) or (None, reason)."""
        lbid = str(game.get("launchbox_id") or "")
        if lbid and lbid in self.launchbox:
            return self.launchbox[lbid], "launchbox"
        steam = str(game.get("steam") or "")
        if not steam:
            m = STEAM_IN_PATH.search(game.get("file") or "")
            steam = m.group(1) if m else ""
        if steam and len(self.steam.get(steam, ())) == 1:
            return next(iter(self.steam[steam])), "steam"
        q = self.index.by_wiki(game.get("wikipedia"))
        if q: return q, "wikipedia"
        serial = norm_serial(game.get("serial"))
        if not serial:
            m = SERIAL_IN_PATH.search((game.get("file") or "").upper())
            serial = m.group(1) + m.group(2) if m else ""
        if serial and serial in self.serials:
            return self.serials[serial], "serial"
        crc = (game.get("crc") or "").upper()
        if crc and crc in self.crcs:
            return self.crcs[crc], "crc"
        stem = os.path.splitext(os.path.basename((game.get("file") or "").replace("\\", "/")))[0]
        if stem and len(self.dumpkey.get(stem.lower(), ())) == 1:
            return next(iter(self.dumpkey[stem.lower()])), "dump name"
        names = [n for n in [game.get("title")] + list(game.get("alternate_names") or [])
                 + ([stem] if stem and not stem.lower().startswith("steam") else []) if n]
        why = collections.Counter()
        q = self.index.by_name(names, game.get("platform", ""), game.get("year"), game.get("developer", ""), why)
        if q: return q, ("port" if why.get("linked although Wikidata lists other platforms") else "name")
        if why.get("several games, could not pick"):        # names tie exactly: fuzzy can't do better
            return None, "several games, could not pick"
        q = self.fuzzy(names, game.get("platform", ""), game.get("year"))
        if q: return q, "fuzzy"
        return None, (max(why, key=RANK.get) if why else "no name found")

    def fuzzy(self, names, platform, year):
        """Last resort: same platform, year within 1, numbers agree, one clear winner."""
        qp = set(self.index.platform_map.get(platform, []))
        if not qp or not names: return None
        scored = []
        for g in self.platform_games(frozenset(qp)):
            if not self.index.year_ok(g, qp, year): continue
            best = max(similarity(n, g["name"]) for n in names)      # the C# port has the main name only
            if best >= self.FUZZY_MIN: scored.append((best, g["id"]))
        scored.sort(reverse=True)
        if len(scored) == 1 or (len(scored) > 1 and scored[0][0] - scored[1][0] >= 0.1):
            return scored[0][1]
        return None

    _plat_cache = {}
    def platform_games(self, qp):
        if qp not in self._plat_cache:
            self._plat_cache[qp] = [g for g in self.by_id.values() if set(g.get("platforms", [])) & qp]
        return self._plat_cache[qp]
