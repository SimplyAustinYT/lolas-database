# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Emulator compatibility ratings, joined to LOLAS IDs by serial.

  python build/compat.py <build/out folder> <rpcs3.json> <pcsx2 GameIndex.yaml>
Writes compat.json: {"Q...": {"rpcs3": "Playable", "pcsx2": "Perfect"}} and
compat_report.md. Either input may be missing; that emulator is then skipped.
"""
import collections, json, os, re, sys

PCSX2 = {1: "Nothing", 2: "Intro", 3: "Menu", 4: "In-game", 5: "Playable", 6: "Perfect"}
RPCS3_OK = {"Playable", "Ingame", "Intro", "Loadable", "Nothing"}
RANK = {"Nothing": 0, "Loadable": 1, "Intro": 2, "Menu": 3, "Ingame": 4, "In-game": 4, "Playable": 5, "Perfect": 6}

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

def join(statuses, serial_to_q, emulator, into):
    linked = 0
    for s, st in statuses.items():
        q = serial_to_q.get(s)
        if not q: continue
        prev = into[q].get(emulator)
        # several serials (regions) per game: keep the best rating
        if prev is None or RANK.get(st, 0) > RANK.get(prev, 0):
            into[q][emulator] = st
        linked += 1
    return linked

def main(out, rpcs3_file=None, pcsx2_file=None):
    dumps = json.load(open(f"{out}/dumps.json", encoding="utf-8")) if os.path.exists(f"{out}/dumps.json") else {"serials": {}}
    s2q = {norm(s): q for s, q in dumps.get("serials", {}).items()}
    # serials also live in Wikidata-free form in the PS3 game IDs users have; nothing else to add here
    into = collections.defaultdict(dict)
    lines = ["# Emulator compatibility", ""]
    if rpcs3_file and os.path.exists(rpcs3_file):
        st = rpcs3_statuses(json.load(open(rpcs3_file, encoding="utf-8")))
        n = join(st, s2q, "rpcs3", into)
        lines.append(f"- RPCS3: {len(st):,} game IDs rated, {n:,} linked to games")
    else:
        lines.append("- RPCS3: list not available this build")
    if pcsx2_file and os.path.exists(pcsx2_file):
        import yaml
        st = pcsx2_statuses(yaml.safe_load(open(pcsx2_file, encoding="utf-8")))
        n = join(st, s2q, "pcsx2", into)
        lines.append(f"- PCSX2: {len(st):,} serials rated, {n:,} linked to games")
    else:
        lines.append("- PCSX2: list not available this build")
    json.dump(into, open(f"{out}/compat.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines.append(f"- Games with a rating: {len(into):,}")
    open(f"{out}/compat_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main(*sys.argv[1:])
