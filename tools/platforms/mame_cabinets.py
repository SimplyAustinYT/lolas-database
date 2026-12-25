# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Which games ran in arcade cabinets that played unchanged home-console cartridges, from MAME's own sources.

  python tools/platforms/mame_cabinets.py <MAME src/mame folder> <out.json>
PlayChoice-10, Nintendo Super System and Super Famicom Box ran NES / SNES games for time; Sega Mega-Tech and
Mega Play ran Mega Drive (and Master System) games. A console game that Wikidata lists as "arcade" only because of
one of these is not an arcade game. Nintendo's VS. System is NOT here: its games were real arcade versions.
Writes {"cabinets": {name: {"console": platform id, "titles": [...]}}, "arcade_titles": [...]}:
arcade_titles are every real arcade game MAME knows (its GAME() entries outside these drivers, no bootlegs of
console games), so a game with a true arcade original (Gradius, Golden Axe, Tetris) is never moved. Titles only.
"""
import json, os, re, sys

CABINETS = {   # MAME driver file -> (cabinet name, our platform id for the console its cartridges came from)
    "playch10.cpp": ("PlayChoice-10", "nes"),
    "nss.cpp": ("Nintendo Super System", "snes"),
    "sfcbox.cpp": ("Super Famicom Box", "snes"),
    "megatech.cpp": ("Sega Mega-Tech", "megadrive mastersystem"),
    "megaplay.cpp": ("Sega Mega Play", "megadrive"),
}
GAME = re.compile(r'\bGAMEL?\(\s*(?:\d{4}|\?{4})\s*,\s*\w+\s*,\s*(\w+)\s*,[^"\n]*"[^"\n]*"\s*,\s*"([^"\n]*)"\s*,\s*([^)\n]*)\)')
NOT_ARCADE_ORIGINAL = re.compile(r"(bootleg|hack|mega ?drive|genesis|snes|famicom|\bnes\b|master system|console)", re.I)
TAG = re.compile(r"\s*\((?:PlayChoice-10|Nintendo Super System|Mega-Tech|Mega Play|Super Famicom Box)[^)]*\)")

def clean(title):
    t = TAG.sub("", title)
    t = re.sub(r"\s*\((?:set|Japan|US|USA|Europe|World|prototype|rev|older|newer|harder|bootleg)[^)]*\)", "", t, flags=re.I)
    return [p.strip() for p in t.split(" / ") if p.strip()]

def scan(src):
    cabinets, arcade = {}, set()
    for root, _, files in os.walk(src):
        for f in files:
            if not f.endswith(".cpp"): continue
            try: text = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
            except OSError: continue
            for parent, title, flags in GAME.findall(text):
                if "BIOS" in flags: continue
                if f in CABINETS:
                    name, console = CABINETS[f]
                    c = cabinets.setdefault(name, {"console": console, "titles": []})
                    for t in clean(title):
                        if t not in c["titles"]: c["titles"].append(t)
                else:
                    paren = " ".join(re.findall(r"\(([^)]*)\)", title))
                    if NOT_ARCADE_ORIGINAL.search(paren): continue
                    for t in re.sub(r"\s*\([^)]*\)", "", title).split(" / "):
                        t = re.sub(r"^Vs\.\s*", "", t.strip())       # "Vs. Excitebike": the VS. System arcade version
                        if t: arcade.add(t)
    return {"cabinets": cabinets, "arcade_titles": sorted(arcade)}

def main(src, out):
    d = scan(src)
    n = sum(len(c["titles"]) for c in d["cabinets"].values())
    if len(d["cabinets"]) < 5 or n < 80 or len(d["arcade_titles"]) < 5000:
        sys.exit(f"MAME scan looks incomplete ({len(d['cabinets'])} cabinets, {n} titles, {len(d['arcade_titles'])} arcade titles)")
    json.dump(d, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"MAME: {n} cabinet titles in {len(d['cabinets'])} cabinets, {len(d['arcade_titles']):,} real arcade titles")

if __name__ == "__main__":
    main(*sys.argv[1:3])
