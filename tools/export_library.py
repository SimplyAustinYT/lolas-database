# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Export the IDs we can cross-match on from LaunchBox platform XML files.

Usage: python tools/export_library.py <LaunchBox Data/Platforms folder> <output file>
Writes only titles, platform, year and public IDs - never file paths.
"""
import json, os, re, sys, glob
import xml.etree.ElementTree as ET

ARCADE = {"Arcade", "FBneo", "Sega Naomi", "Sega Naomi 2", "Sammy Atomiswave",
          "Sega Model 3", "Sega Hikaru", "SNK Neo Geo MVS", "SNK Neo Geo AES"}
PS3 = re.compile(r"\b(B[CL][AEJKSU][SDMJ]\d{5}|NP[A-Z]{2}\d{5})\b", re.I)

def wiki_title(url):
    m = re.match(r"https?://en\.(?:m\.)?wikipedia\.org/wiki/(.+)", url or "")
    if not m: return None
    from urllib.parse import unquote
    return unquote(m.group(1)).split("#")[0].replace("_", " ")

def export(folder):
    out = []
    for f in sorted(glob.glob(os.path.join(folder, "*.xml"))):
        plat = os.path.basename(f)[:-4]
        for g in ET.parse(f).getroot().iter("Game"):
            ap = g.findtext("ApplicationPath") or ""
            fn = re.split(r"[\\/]", ap)[-1]
            rec = {"title": g.findtext("Title"), "platform": plat,
                   "year": (g.findtext("ReleaseDate") or "")[:4] or None}
            w = wiki_title(g.findtext("WikipediaURL"))
            if w: rec["wiki"] = w
            m = re.search(r"steam://rungameid/(\d+)", ap)
            if m: rec["steam"] = int(m.group(1))
            if plat in ARCADE and re.fullmatch(r"[a-z0-9_]{2,16}\.(zip|7z)", fn):
                rec["mame"] = fn.rsplit(".", 1)[0]
            m = PS3.search(ap)
            if m: rec["serial"] = m.group(1).upper()
            out.append(rec)
    return out

if __name__ == "__main__":
    data = export(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(data), "games written")
