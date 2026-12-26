# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Recompilations and native PC ports: which games have one, and where it lives.
  python build/recomp.py <lolas-db.jsonl.gz> [feed.json]
Reads the public awesome-decomp-games list (CC0, https://github.com/SubmitGame/awesome-decomp-games), the same list
the LOLAS Recomp plugin starts from, matches each project to our games by platform and title, and adds to each
matched game:
  "recomp": [{"name": "Ship of Harkinian", "repo": "HarbourMasters/Shipwright", "url": "https://github.com/...",
              "type": "decompilation", "release": "9.3.3", "release_url": "https://...", "release_date": "2026-12-19",
              "stars": 6283}]
Projects with a published release come first. Left out: tools, emulators, servers, debug files, ROM hacks, disassemblies, browser ports, ports to
other consoles, handhelds, VR or phones, projects the list flags as AI-made, ones with very few stars, ones gone quiet or archived
with no release, decompilations that don't ship builds, and anything for PC, DOS or phones (already PC games). Only names, links and release facts are kept: no files, no descriptions.
"""
import collections, gzip, json, os, re, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "matching"))
from names import key

FEED = "https://raw.githubusercontent.com/SubmitGame/awesome-decomp-games/main/data/games.json"
FEED_PAGE = "https://github.com/SubmitGame/awesome-decomp-games"
UA = {"User-Agent": "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"}
KEEP_TYPES = {"static-recomp", "decompilation", "source-port", "engine-remake"}
SKIP_PLATFORMS = {"", "pc", "dos", "mobile", "other", "mac", "web/flash", "multi"}
# the list's platform names that our platform lookup doesn't already know
PLATFORM_ALIASES = {
    "ps1": ["psx"], "ps2": ["ps2"], "ps3": ["ps3"], "ps4": ["ps4"], "ps5": ["ps5"], "ps vita": ["psvita"], "psp": ["psp"],
    "n64": ["n64"], "gamecube": ["gc"], "wii": ["wii"], "wii u": ["wiiu"], "switch": ["switch"], "switch 2": ["switch2"],
    "switch2": ["switch2"], "snes": ["snes"], "nes": ["nes"], "gba": ["gba"], "game boy": ["gb"], "game boy color": ["gbc"],
    "ds": ["nds"], "3ds": ["3ds"], "xbox": ["xbox"], "og xbox": ["xbox"], "xbox 360": ["xbox360"], "xone": ["xboxone"],
    "xsx": ["xboxseries"], "genesis": ["megadrive"], "master system/game gear": ["mastersystem", "gamegear"],
    "sms": ["mastersystem"], "sega cd/32x": ["segacd", "sega32x"], "segacd": ["segacd"], "dreamcast": ["dreamcast"],
    "saturn": ["saturn"], "arcade": ["arcade"], "neo geo": ["neogeo"], "zx spectrum": ["zxspectrum"],
    "bbc micro/acorn": ["bbcmicro", "electron", "archimedes"], "commodore 64/8-bit": ["c64", "vic20", "plus4"],
    "amiga": ["amiga"], "ami": ["amiga"], "apple ii": ["appleii"], "atari 8-bit": ["atari8bit"], "atari 2600": ["atari2600"],
    "atari jaguar": ["atarijaguar"], "atari st": ["atarist"], "atari lynx": ["atarilynx"], "virtual boy": ["virtualboy"],
    "cdi": ["cdi"], "msx": ["msx"], "pc-98/pc-88": ["pc98", "pc88"],
}
PAREN = re.compile(r"^(.*?)\s*\(([^()]+)\)\s*$")
# a port to another console or phone, a Mac-only builder or a library, not a PC port
NOT_PC = re.compile(r"\b(ps5|playstation 5|xbox port|longshot xbox|iphone|ipad|android|onionos|miyoo|3ds port|for the 3ds|"
                    r"nintendo 3ds port|psp port|-psp\b|psp recomp|vita port|wii virtual console|godot|libsm64|mac builder|"
                    r"apple silicon|ps4 port|-ps4|-nx|nx port|switch port)\b", re.I)
EMULATOR = re.compile(r"\bemulator\b(?![- ]free)", re.I)
# not a playable port at all: helpers, servers, debug files, transcodes for other hardware
NOT_A_PORT = re.compile(r"(?<!no )\bserver\b|\b(symbol database|debug|transcode|68k|asset extractor|randomizer tracker|rom ?hack|hack|an upgrade to)\b", re.I)
# ported to a handheld or the Vita: judged on the project's own name only (Vita-original games say "PS Vita" elsewhere)
HANDHELD = re.compile(r"\b(ps ?vita|vita|handheld|r36s?|voxel|quest vr|meta quest)\b", re.I)
MIN_STARS = {True: 5, False: 10}   # with a release / still in development: keeps out empty or abandoned stubs

def fetch(url=FEED):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())

def platforms(name, lookup, known):
    n = (name or "").strip().lower()
    if n in SKIP_PLATFORMS: return []
    out = [p for p in PLATFORM_ALIASES.get(n, []) if p in known]
    pid = lookup.get(key(name or ""))
    if pid and pid not in out: out.append(pid)
    return out

def split_title(t):
    """'Super Mario World (SuperMarioWorldRecomp)' -> ('Super Mario World', 'SuperMarioWorldRecomp');
    nested brackets too: 'Astro Bot (Astro Bot PC Port (AstroHybrid))' -> ('Astro Bot', 'Astro Bot PC Port (AstroHybrid)')."""
    t = (t or "").strip()
    m = PAREN.match(t)
    if m:
        game = re.sub(r"\s*\([^()]*\)$", "", m.group(1)).strip() or m.group(1)
        return game, m.group(2)
    if t.endswith(")"):                 # the last bracket group, nested brackets allowed
        depth = 0
        for i in range(len(t) - 1, -1, -1):
            depth += {")": 1, "(": -1}.get(t[i], 0)
            if depth == 0:
                game, project = t[:i].strip(), t[i + 1:-1].strip()
                game = re.sub(r"\s*\([^()]*\)$", "", game).strip() or game   # 'Black Ops (Wii) (WebGPU)'
                return (game, project) if game else (t, "")
    return t, ""

NOISE = re.compile(r"\s+(?:recomp(?:iled|ilation)?|pc port|native pc|pc|port)$", re.I)
# edition and platform words the list adds to a game's name ("Paper Mario 64", "Parasite Eve 2 HD Remaster")
EDITION = re.compile(r"\s+(?:ds|64|hd|hd remaster(?:ed)?|remaster(?:ed)?|complete edition|online)$", re.I)
PAIR = re.compile(r"^(.+\s)(\S+) and (\S+)$")

def title_variants(title):
    """Tried in order: the title, the title without a trailing 'Recomp'/'PC', then each half of a pair
    ('Pokémon Gold and Silver' -> Pokémon Gold, Pokémon Silver; 'A / B' -> A, B). A pair can match two games."""
    out = [[title]]
    bare = NOISE.sub("", title).strip()
    if bare and bare != title: out.append([bare])
    plain = EDITION.sub("", bare or title).strip()
    if plain and plain not in (title, bare): out.append([plain])
    if " / " in title:
        parts = [x.strip() for x in title.split(" / ")]
        if all(len(x.split()) >= 2 for x in parts): out.append(parts)
    m = PAIR.match(title)
    if m and m.group(1).strip(): out.append([m.group(1) + m.group(2), m.group(1) + m.group(3)])
    return out

def usable(p):
    t, rel = p.get("type"), bool(p.get("release"))
    if t not in KEEP_TYPES or p.get("ai_flag") or not (p.get("repo") or p.get("url")) or p.get("link_ok") is False: return False
    if not rel and (p.get("inactive") or p.get("archived")): return False
    text = " ".join(str(p.get(k) or "") for k in ("title", "repo", "description"))
    if NOT_PC.search(text) or EMULATOR.search(text) or NOT_A_PORT.search(text): return False
    if HANDHELD.search(" ".join(str(p.get(k) or "") for k in ("title", "repo"))) and p.get("platform") != "PS Vita": return False
    if (p.get("stars") or 0) < MIN_STARS[rel]: return False
    if t == "decompilation":   # a decompilation on its own isn't playable: only one that ships its own builds counts
        return rel and (p.get("releases") or 0) >= 3
    return True

def https(u):
    return u if isinstance(u, str) and u.startswith("https://") and len(u) < 400 else None

def entry(p, game_title, project):
    repo = p.get("repo") or ""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo): repo = ""
    e = {"name": (project or repo.split("/")[-1] or game_title)[:120], "type": p["type"]}
    if repo: e["repo"] = repo
    u = https(p.get("url")) or (f"https://github.com/{repo}" if repo else None)
    if u: e["url"] = u
    if p.get("release"):
        e["release"] = str(p["release"])[:60]
        if https(p.get("release_url")): e["release_url"] = p["release_url"]
        if p.get("release_date"): e["release_date"] = str(p["release_date"])[:10]
    if isinstance(p.get("stars"), int): e["stars"] = p["stars"]
    return e

def match(projects, games, lookup):
    known = set(lookup.values())
    index = collections.defaultdict(set)
    for g in games:
        for pid in g.get("plat") or []:
            for n in [g["name"]] + (g.get("names") or []):
                k = key(n)
                if k: index[(pid, k)].add(g["id"])
    out, stats = collections.defaultdict(list), collections.Counter()
    for p in projects:
        if not usable(p): stats["left out"] += 1; continue
        pids = platforms(p.get("platform"), lookup, known)
        if not pids: stats["platform not used"] += 1; continue
        title, project = split_title(p.get("title"))
        targets = []
        full_hits = {q for pid in pids for q in index.get((pid, key(title)), ())}
        for variant in title_variants(title):
            if full_hits and len(variant) == 1 and EDITION.sub("", variant[0]) == variant[0] and variant[0] != title \
                    and variant[0] != NOISE.sub("", title).strip():
                continue          # the edition-stripped name is only a fallback when the full title found nothing
            found = []
            for t in variant:
                hits = {q for pid in pids for q in index.get((pid, key(t)), ())}
                if len(hits) == 1: found.append(next(iter(hits)))
            if found and len(found) == len(variant): targets = found; break
        if not targets: stats["no single title match"] += 1; continue
        e = entry(p, title, project)
        for q in dict.fromkeys(targets):
            if not any(x.get("url") == e.get("url") for x in out[q]): out[q].append(e); stats["matched"] += 1
    for q in list(out):
        lst = sorted(out[q], key=lambda e: (not e.get("release"), -(e.get("stars") or 0)))
        seen, keep = set(), []
        for e in lst:              # forks under the same name: keep the best-known one
            if e["name"].lower() not in seen: seen.add(e["name"].lower()); keep.append(e)
        out[q] = keep[:5]
    return out, stats

def main(db, feed_file=None):
    try:
        data = json.load(open(feed_file, encoding="utf-8")) if feed_file else fetch()
    except Exception as e:
        print(f"Recompilations: list not reachable ({type(e).__name__}); database left as it was"); return
    projects = data.get("games") if isinstance(data, dict) else None
    if not projects or len(projects) < 500:
        print(f"Recompilations: list looks wrong ({len(projects or [])} projects); database left as it was"); return
    with gzip.open(db, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        games = [json.loads(l) for l in f if l.strip()]
    lookup = (header.get("platform_list") or {}).get("lookup") or {}
    got, stats = match(projects, games, lookup)
    header.setdefault("sources", {})["awesome_decomp_games"] = {
        "use": "recompilations and native PC ports for console games: project name, link and latest release (CC0)",
        "url": FEED_PAGE}
    tmp = db + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as out:
        out.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for g in games:
            g.pop("recomp", None)
            if got.get(g["id"]): g["recomp"] = got[g["id"]]
            out.write(json.dumps(g, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, db)
    rel = sum(1 for l in got.values() if l[0].get("release"))
    print(f"Recompilations: {len(projects):,} projects read, {len(got):,} games matched ({rel:,} with a release); "
          + ", ".join(f"{k} {v:,}" for k, v in stats.items()))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
