# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Link No-Intro / Redump / TOSEC dump names, serials and CRCs (via libretro-database,
MIT licence) to LOLAS IDs. Folders read: metadat/no-intro, metadat/redump, metadat/tosec (home computers and more;
TOSEC names carry the release year, which the match uses), metadat/serial (extra cartridge serials) and
metadat/homebrew.

  python build/libretro.py <libretro-database folder> <build/out folder>
Writes dumps.json: {"serials": {"SLUS-00067": "Q..."}, "crcs": {"1A2B3C4D": "Q..."},
"names": {"Q...": ["Castlevania - Symphony of the Night (USA)", ...]}} and dumps_report.md.
"""
import collections, glob, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import key, parse
from matcher import Index
sys.path.insert(0, os.path.dirname(__file__))

FOLDERS = ("no-intro", "redump", "tosec", "serial", "homebrew")
TOSEC_YEAR = re.compile(r"\((19[5-9]\d|20[0-4]\d)[^)]*\)")     # 'Elite (1985)(Firebird)' -> 1985

TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|(\()|(\))|([^\s()"]+)')

def parse_dat(text):
    """Parse clrmamepro DAT text into a list of game dicts. 'rom' children become a list."""
    tokens = [(m.group(1), m.group(2), m.group(3), m.group(4)) for m in TOKEN.finditer(text)]
    pos = 0
    def block():
        nonlocal pos
        d = {}
        while pos < len(tokens):
            q, op, cl, word = tokens[pos]
            if cl: pos += 1; return d
            name = word if word is not None else q
            pos += 1
            if pos >= len(tokens): break
            q2, op2, cl2, w2 = tokens[pos]
            if op2:
                pos += 1
                d.setdefault(name, []).append(block())
            else:
                pos += 1
                d.setdefault(name, []).append(q2 if q2 is not None else w2)
        return d
    games = []
    while pos < len(tokens):
        q, op, cl, word = tokens[pos]
        pos += 1
        if word in ("game", "machine") and pos < len(tokens) and tokens[pos][1]:
            pos += 1
            games.append(block())
        elif pos < len(tokens) and tokens[pos][1]:
            pos += 1; block()          # header ( ... )
    return games

def first(d, k):
    v = d.get(k)
    return v[0] if v else None

def system_name(dat_path):
    """'Sony - PlayStation 2.dat' -> 'PlayStation 2'; 'Sega - Mega Drive - Genesis.dat' -> 'Mega Drive - Genesis'."""
    base = os.path.basename(dat_path)[:-4]
    parts = base.split(" - ", 1)
    return parts[1] if len(parts) == 2 else base

def lb_platform_for(system, aliases):
    k = key(system)
    for lb, names in aliases.items():
        if k == key(lb) or any(k == key(n) for n in names):
            return lb
    return None

def main(repo, out):
    sys.path.insert(0, os.path.dirname(__file__))
    import platforms as P
    aliases = P.load_aliases()
    pm = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
    from launchbox import load_games
    idx = Index(list(load_games(out)), pm)
    serials, crcs, names = {}, {}, collections.defaultdict(list)
    clash = {"serials": set(), "crcs": set()}
    def put(d, kind, k, q):
        if k in clash[kind]: return
        if d.get(k, q) != q:                 # one serial/CRC, two games: trust neither
            clash[kind].add(k); d.pop(k, None); return
        d[k] = q
    report = collections.defaultdict(collections.Counter)
    dats = sorted(p for f in FOLDERS for p in glob.glob(f"{repo}/metadat/{f}/*.dat"))
    for dat in dats:
        folder = os.path.basename(os.path.dirname(dat))
        system = system_name(dat)
        lbp = lb_platform_for(system, aliases)
        qp = set(pm.get(lbp, [])) if lbp else set()
        try:
            games = parse_dat(open(dat, encoding="utf-8", errors="replace").read())
        except Exception as e:
            print("skip", dat, e); continue
        for g in games:
            nm = first(g, "name") or first(g, "description") or first(g, "comment")   # the serial lists use "comment"
            if not nm: continue
            report[system]["entries"] += 1
            report[(system, folder)]["entries"] += 1
            if not qp: continue
            m = TOSEC_YEAR.search(nm) if folder == "tosec" else None
            q = idx.by_name([nm], lbp, int(m.group(1)) if m else None)
            if not q: continue
            report[system]["linked"] += 1
            report[(system, folder)]["linked"] += 1
            if len(names[q]) < 12: names[q].append(nm)
            for s in g.get("serial", []): put(serials, "serials", s.upper(), q)
            for rom in g.get("rom", []):
                c = first(rom, "crc")
                if c and re.fullmatch(r"[0-9A-Fa-f]{8}", c): put(crcs, "crcs", c.upper(), q)
                for s in rom.get("serial", []): put(serials, "serials", s.upper(), q)
        if not qp: report[system]["no_platform"] = 1
    json.dump({"serials": serials, "crcs": crcs, "names": names},
              open(f"{out}/dumps.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    by_folder = collections.Counter()
    for k, c in report.items():
        if isinstance(k, tuple): by_folder[k[1] + " entries"] += c["entries"]; by_folder[k[1] + " linked"] += c["linked"]
    lines = ["# No-Intro / Redump / TOSEC link (libretro-database, MIT)", "",
             f"DAT files: {len(dats)}. Games with dump names: {len(names):,}. Serials: {len(serials):,}. CRCs: {len(crcs):,}. "
             f"Dropped as shared by two games: {len(clash['serials']):,} serials, {len(clash['crcs']):,} CRCs.", "",
             "By folder: " + ", ".join(f"{f} {by_folder[f + ' linked']:,} of {by_folder[f + ' entries']:,} linked" for f in FOLDERS), "",
             "| System | Entries | Linked | Note |", "|---|---|---|---|"]
    for s, c in sorted(((k, v) for k, v in report.items() if not isinstance(k, tuple)), key=lambda x: -x[1]["entries"]):
        note = "no platform match" if c.get("no_platform") else ""
        lines.append(f"| {s} | {c['entries']:,} | {100 * c['linked'] / max(1, c['entries']):.0f}% | {note} |")
    open(f"{out}/dumps_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(lines[2]); print(lines[4])

if __name__ == "__main__":
    main(*sys.argv[1:])
