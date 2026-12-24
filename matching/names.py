# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Turn any game name into comparable keys.

Handles the naming styles LOLAS users will have:
  - LaunchBox titles ("Castlevania: Symphony of the Night")
  - No-Intro / Redump file names ("Punisher, The (USA) (Rev 1)", "Final Fantasy VII (USA) (Disc 2)")
  - EmuMovies / HyperList names (No-Intro without language tags)
  - MAME descriptions ("Street Fighter II': Champion Edition (World 920513)")
  - Scene / GoodTools tags ("[!]", "[T-En by X]", "(U)")
"""
import re, unicodedata

TAG = re.compile(r"\s*(\([^()]*\)|\[[^\[\]]*\])")
REGION_WORDS = {
    "usa": "USA", "us": "USA", "u": "USA", "america": "USA", "north america": "USA",
    "europe": "Europe", "e": "Europe", "eu": "Europe", "pal": "Europe", "uk": "Europe",
    "united kingdom": "Europe", "japan": "Japan", "j": "Japan", "jp": "Japan",
    "world": "World", "w": "World", "korea": "Korea", "k": "Korea", "asia": "Asia",
    "brazil": "Brazil", "b": "Brazil", "france": "France", "germany": "Germany",
    "spain": "Spain", "italy": "Italy", "australia": "Australia", "china": "China",
}
FLAG_WORDS = {"beta": "beta", "proto": "proto", "prototype": "proto", "demo": "demo",
              "sample": "demo", "kiosk": "demo", "unl": "unlicensed", "pirate": "pirate",
              "hack": "hack", "aftermarket": "aftermarket", "homebrew": "homebrew"}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8,
         "ix": 9, "x": 10, "xi": 11, "xii": 12, "xiii": 13, "xiv": 14, "xv": 15, "xvi": 16}
ARTICLES = ("the", "a", "an")   # not "die", "la" etc. - "Die Hard", "La-Mulana" are titles
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10}

def parse(name):
    """Split a name into its base title and what the tags say."""
    info = {"regions": [], "flags": [], "disc": None, "revision": None, "translated": False}
    raw = (name or "").strip()
    raw = re.sub(r"\.(zip|7z|rar|chd|iso|cue|bin|rvz|wbfs|nsp|xci|cia|3ds|nds|gba|gbc|gb|"
                 r"sfc|smc|nes|n64|z64|v64|md|gen|sms|gg|pce|lnx|a26|a52|a78|j64|ws|wsc|"
                 r"ngp|ngc|dsk|tap|tzx|adf|lha|ipf|st|ssd|atr|d64|t64|crt|m3u|elf|wad|wua|lnk)$",
                 "", raw, flags=re.I)
    for m in TAG.finditer(raw):
        inner = m.group(1)[1:-1].strip()
        low = inner.lower()
        if m.group(1).startswith("[") and re.match(r"t[-+]?\w", low):
            info["translated"] = True
        round_brackets = m.group(1).startswith("(")
        for part in re.split(r"\s*,\s*", low):
            if round_brackets and part in REGION_WORDS:   # "[b]" is a bad dump, not Brazil
                r = REGION_WORDS[part]
                if r not in info["regions"]: info["regions"].append(r)
            elif round_brackets and part in FLAG_WORDS:
                info["flags"].append(FLAG_WORDS[part])
        dm = re.match(r"(?:disc|disk|cd)\s*(\d+)", low)
        if dm: info["disc"] = int(dm.group(1))
        rm = re.match(r"(?:rev|v)\s*([\w.]+)$", low)
        if rm: info["revision"] = rm.group(1)
    base = TAG.sub("", raw).strip()
    # "Punisher, The" -> "The Punisher"; "Legend of Zelda, The - A Link..." keeps subtitle
    m = re.match(r"^(.*?),\s*(the|a|an)\b(.*)$", base, flags=re.I)
    if m and (not m.group(3) or m.group(3).lstrip().startswith(("-", ":"))):
        base = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    info["title"] = re.sub(r"\s+", " ", base).strip()
    return info

def _fold(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.casefold()

SAFE_ROMAN = {k for k in ROMAN if len(k) > 1}   # "II", "VII" are numbers; "X", "V", "I" may be letters

def tokens(title, all_roman=False):
    s = _fold(title)
    s = s.replace("&", " and ").replace("+", " plus ")
    s = re.sub(r"(\w)'(\w)", r"\1\2", s)            # don't split "Assassin's"
    s = re.sub(r"[^\w]+", " ", s)
    out = []
    for t in s.split():
        if (t in SAFE_ROMAN or (all_roman and t in ROMAN and out)):
            t = str(ROMAN[t])
        elif t in NUMBER_WORDS and out:                 # "Part Two" -> 2, not leading
            t = str(NUMBER_WORDS[t])
        out.append(t)
    if out and out[0] in ARTICLES and len(out) > 1:
        out = out[1:]
    return out

def key(name, all_roman=False):
    """Strict key: same game whatever the punctuation, case, accents, article,
    numerals or dump tags."""
    return " ".join(tokens(parse(name)["title"], all_roman))

def main_title(title):
    """Title without its subtitle: 'Castlevania - Symphony of the Night' -> 'Castlevania'."""
    return re.split(r"\s+[-–:]\s+|:\s+|\s+~\s+", title, maxsplit=1)[0].strip()

def keys(name):
    """All keys to index or look up a name by, strongest first."""
    t = parse(name)["title"]
    ks = [key(t)]
    num = key(t, all_roman=True)                        # "Final Fantasy X" == "Final Fantasy 10"
    if num != ks[0]: ks.append("num:" + num)
    mt = key(main_title(t))
    if mt and mt != ks[0]: ks.append("main:" + mt)
    squash = ks[0].replace(" ", "")
    if squash != ks[0]: ks.append("sq:" + squash)       # "Mega Man" == "Megaman"
    return [k for k in ks if k]

def similarity(a, b):
    """0..1 score between two names, for fuzzy matching after keys fail."""
    ta, tb = set(tokens(parse(a)["title"], True)), set(tokens(parse(b)["title"], True))
    if not ta or not tb: return 0.0
    inter = len(ta & tb)
    # numbers must agree: "Street Fighter II" is not "Street Fighter III"
    na, nb = {t for t in ta if t.isdigit()}, {t for t in tb if t.isdigit()}
    if na != nb: return 0.0
    return 2 * inter / (len(ta) + len(tb))
