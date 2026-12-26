# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Emulator compatibility ratings, joined to LOLAS IDs by serial, then by title on the right platform.

  python build/compat.py <build/out folder> <rpcs3.json> <pcsx2 GameIndex.yaml> [xenia.jsonl shadps4.jsonl vita3k.jsonl]
Writes compat.json: {"Q...": {"rpcs3": "Playable", "pcsx2": "Perfect", "xenia": "Playable"}} and
compat_report.md. Any input may be missing; that emulator is then skipped.
"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
sys.path.insert(0, os.path.dirname(__file__))

PCSX2 = {1: "Nothing", 2: "Intro", 3: "Menu", 4: "In-game", 5: "Playable", 6: "Perfect"}
RPCS3_OK = {"Playable", "Ingame", "Intro", "Loadable", "Nothing"}
RANK = {"Nothing": 0, "Loadable": 1, "Boots": 1, "Intro": 2, "Menu": 3, "Ingame": 4, "In-game": 4, "Playable": 5, "Perfect": 6,
        # Azahar's and xemu's own words
        "Won't Boot": 0, "Broken": 0, "Starts": 1, "Intro/Menu": 2, "Bad": 3, "Okay": 4, "Great": 5}
AZAHAR = {0: "Perfect", 1: "Great", 2: "Okay", 3: "Bad", 4: "Intro/Menu", 5: "Won't Boot"}   # 99 = not tested
XEMU = {"Perfect", "Playable", "Starts", "Intro", "Broken"}                                    # "Unknown" = not tested

# GitHub issue trackers: (LaunchBox platform, label -> rating, ID pattern in the title)
TRACKERS = {
    "xenia":   ("Microsoft Xbox 360", {"state-nothing": "Nothing", "state-title": "Boots", "state-intro": "Intro",
                                       "state-menus": "Menu", "state-gameplay": "In-game", "state-playable": "Playable"},
                r"^\s*([0-9A-Fa-f]{8})\s*[-:]\s*(.+)$"),
    "shadps4": ("Sony Playstation 4", {"status-nothing": "Nothing", "status-boots": "Boots", "status-menus": "Menu",
                                       "status-ingame": "In-game", "status-playable": "Playable"},
                r"^\s*([A-Z]{4}\d{5})\s*[-:]\s*(.+)$"),
    "vita3k":  ("Sony Playstation Vita", {"Nothing": "Nothing", "Bootable": "Boots", "Intro": "Intro", "Menu": "Menu",
                                          "Ingame -": "In-game", "Ingame +": "In-game", "Playable": "Playable"},
                r"^(.+?)\s*\[([A-Z]{4}\d{5})\]\s*$"),
}

STATS = collections.defaultdict(collections.Counter)

def tracker_statuses(path, emulator):
    """[(id, title, rating)] from an issues file. Demos/soundtracks are skipped."""
    plat, labels, pat = TRACKERS[emulator]
    out = []
    for line in open(path, encoding="utf-8"):
        it = json.loads(line)
        m = re.match(pat, it.get("title", ""))
        if not m: continue
        gid, title = (m.group(2), m.group(1)) if emulator == "vita3k" else (m.group(1), m.group(2))
        if re.search(r"\b(demo|trial|soundtrack|theme|avatar)\b", title, re.I): continue
        rs = [labels[l] for l in it.get("labels", []) if l in labels]
        if rs: out.append((gid.upper(), title.strip(), max(rs, key=lambda r: RANK[r])))
    return out

def azahar_statuses(doc):
    """Azahar's compatibility_list.json: [{title, compatibility 0-5 (99 untested), releases: [{id}]}]."""
    out = {}
    for r in doc if isinstance(doc, list) else []:
        c = r.get("compatibility")
        if isinstance(c, int) and c in AZAHAR and r.get("title"):
            tid = ((r.get("releases") or [{}])[0].get("id") or r["title"]).upper()
            out[tid] = (r["title"], AZAHAR[c])
    return out

def xemu_statuses(doc):
    """xemu.app/compat.json: [{name, url: /titles/<title id>#..., status}]."""
    out = {}
    for r in doc if isinstance(doc, list) else []:
        st, name = r.get("status"), r.get("name")
        if st in XEMU and isinstance(name, str) and name:
            m = re.search(r"/titles/([0-9a-fA-F]{8})", r.get("url") or "")
            out[(m.group(1) if m else name).upper()] = (name, st)
    return out

def norm(serial):
    return re.sub(r"[^A-Z0-9]", "", (serial or "").upper())

def rpcs3_statuses(doc):
    res = doc.get("results", doc) if isinstance(doc, dict) else {}
    out = {}
    if isinstance(res, dict):
        items = res.items()
    elif isinstance(res, list):
        items = ((r.get("game_id") or r.get("id"), r) for r in res if isinstance(r, dict))
    else:
        items = []
    for gid, r in items:
        st = (r or {}).get("status")
        if gid and st in RPCS3_OK:
            out[norm(gid)] = st
    return out

def pcsx2_statuses(doc):
    out = {}
    for serial, r in (doc or {}).items():
        if isinstance(r, dict) and isinstance(r.get("compat"), int) and r["compat"] in PCSX2:
            out[norm(serial)] = PCSX2[r["compat"]]
    return out

def titles_of(doc, *fields):
    """{serial: title} from a dict keyed by serial, or a list of records with a game_id/id field."""
    res = doc.get("results", doc) if isinstance(doc, dict) else doc
    if isinstance(res, dict):
        items = res.items()
    elif isinstance(res, list):
        items = ((r.get("game_id") or r.get("id"), r) for r in res if isinstance(r, dict))
    else:
        items = []
    out = {}
    for gid, r in items:
        if gid and isinstance(r, dict):
            t = next((r[f] for f in fields if isinstance(r.get(f), str) and r[f]), None)
            if t: out[norm(gid)] = t
    return out

def join(statuses, serial_to_q, emulator, into, titles=None, platform=None, index=None):
    """statuses: {serial: rating}. titles: {serial: name} for a title match when the serial is unknown."""
    linked = 0
    for s, st in statuses.items():
        q = serial_to_q.get(s)
        if q: STATS[emulator]["by serial"] += 1
        elif index and titles and titles.get(s):
            q = index.by_name([titles[s]], platform, None)
            STATS[emulator]["by title" if q else "title not found"] += 1
        else:
            STATS[emulator]["no serial link, no title" if index else "no serial link (title matching off)"] += 1
        if not q: continue
        prev = into[q].get(emulator)
        # several serials (regions) per game: keep the best rating
        if prev is None or RANK.get(st, 0) > RANK.get(prev, 0):
            into[q][emulator] = st
        linked += 1
    return linked

def load_index(out):
    try:
        from matcher import Index
        from launchbox import load_games
        pm = json.load(open(f"{out}/platforms.json", encoding="utf-8"))["launchbox"]
        return Index(list(load_games(out)), pm)
    except Exception as e:
        print("title matching off:", e); return None

def main(out, rpcs3_file=None, pcsx2_file=None, xenia=None, shadps4=None, vita3k=None, azahar=None, xemu=None):
    index = load_index(out)
    dumps = json.load(open(f"{out}/dumps.json", encoding="utf-8")) if os.path.exists(f"{out}/dumps.json") else {"serials": {}}
    s2q = {norm(s): q for s, q in dumps.get("serials", {}).items()}
    # serials also live in Wikidata-free form in the PS3 game IDs users have; nothing else to add here
    into = collections.defaultdict(dict)
    lines = ["# Emulator compatibility", ""]
    if rpcs3_file and os.path.exists(rpcs3_file):
        doc = json.load(open(rpcs3_file, encoding="utf-8"))
        st = rpcs3_statuses(doc)
        tt = titles_of(doc, "title", "name")
        res = doc.get("results") if isinstance(doc, dict) else None
        sample = next(iter(res.values())) if isinstance(res, dict) and res else (res[0] if isinstance(res, list) and res else None)
        print(f"RPCS3 export: results is {type(res).__name__}, {len(tt):,} titles; first entry fields: "
              f"{sorted(sample) if isinstance(sample, dict) else sample!r}"[:300])
        n = join(st, s2q, "rpcs3", into, tt, "Sony Playstation 3", index)
        lines.append(f"- RPCS3: {len(st):,} game IDs rated, {n:,} linked to games")
    else:
        lines.append("- RPCS3: list not available this build")
    if pcsx2_file and os.path.exists(pcsx2_file):
        import yaml
        doc = yaml.safe_load(open(pcsx2_file, encoding="utf-8"))
        st = pcsx2_statuses(doc)
        n = join(st, s2q, "pcsx2", into, titles_of(doc, "name-en", "name"), "Sony Playstation 2", index)
        lines.append(f"- PCSX2: {len(st):,} serials rated, {n:,} linked to games")
    else:
        lines.append("- PCSX2: list not available this build")
    for emu, path in (("xenia", xenia), ("shadps4", shadps4), ("vita3k", vita3k)):
        if not (path and os.path.exists(path) and os.path.getsize(path)):
            lines.append(f"- {emu}: list not available this build"); continue
        rows = tracker_statuses(path, emu)
        st, titles = {}, {}
        for gid, title, r in rows:
            if RANK[r] >= RANK.get(st.get(gid), -1): st[gid] = r; titles[gid] = title
        n = join(st, s2q, emu, into, titles, TRACKERS[emu][0], index)
        lines.append(f"- {emu}: {len(st):,} games rated, {n:,} linked to games")
    for emu, path, reader, plat in (("azahar", azahar, azahar_statuses, "Nintendo 3DS"),
                                    ("xemu", xemu, xemu_statuses, "Microsoft Xbox")):
        if not (path and os.path.exists(path) and os.path.getsize(path)):
            lines.append(f"- {emu}: list not available this build"); continue
        try: rows = reader(json.load(open(path, encoding="utf-8")))
        except Exception as e: lines.append(f"- {emu}: list unreadable ({type(e).__name__})"); continue
        n = join({k: r for k, (t, r) in rows.items()}, {}, emu, into, {k: t for k, (t, r) in rows.items()}, plat, index)
        lines.append(f"- {emu}: {len(rows):,} games rated, {n:,} linked to games")
    lines += ["", "How ratings were linked:", ""] + [f"- {e}: " + ", ".join(f"{k} {v:,}" for k, v in c.most_common()) for e, c in STATS.items()]
    json.dump(into, open(f"{out}/compat.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines.append(f"- Games with a rating: {len(into):,}")
    open(f"{out}/compat_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main(*sys.argv[1:])
