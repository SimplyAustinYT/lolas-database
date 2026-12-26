# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Join platform names across sources.

  python build/platforms.py <build/out folder> [LaunchBox platform names file]
Reads games.jsonl / entities.json, writes platforms.json:
  {"launchbox": {"Sony Playstation 2": ["Q10680"]}, "wikidata": {"Q10680": "PlayStation 2"},
   "unmatched": [...]}
"""
import collections, re, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import key

HERE = os.path.dirname(__file__)

# LaunchBox platforms that hold arcade games of every board (Wikidata files most arcade games under
# their board - CPS-2, Model 2, System 16... - not under "arcade")
ARCADE_LIKE = ("Arcade", "MAME", "FBneo", "FinalBurn Neo", "Arcade (MAME)")
BOARDS_SPARQL = """SELECT DISTINCT ?b ?bLabel WHERE { ?b wdt:P31/wdt:P279* wd:Q631229 .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""   # arcade system board

def arcade_boards():
    """Wikidata items that are arcade system boards, {qid: English label} (empty if Wikidata can't be reached)."""
    import urllib.parse, urllib.request
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": BOARDS_SPARQL, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)",
                                               "Accept": "application/sparql-results+json"})
    for i in range(4):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=120))
            return {b["b"]["value"].rsplit("/", 1)[-1]: b.get("bLabel", {}).get("value", "")
                    for b in d["results"]["bindings"]}
        except Exception as e:
            print("arcade boards query failed:", e)
    return set()

def add_arcade(mapping, boards, counts, min_games=1):
    """Every board with games joins each arcade-like LaunchBox platform (after its own matches)."""
    extra = sorted((q for q in boards if counts.get(q, 0) >= min_games), key=lambda q: -counts[q])
    for lb in ARCADE_LIKE:
        if lb in mapping or lb == "Arcade":
            have = mapping.setdefault(lb, [])
            have += [q for q in extra if q not in have]
    return mapping

ARCADE_BOARD = re.compile(r"^(Sega (Model \d|System \d+|Naomi( 2)?|ST-V|Triforce|Hikaru|Chihiro|Lindbergh)|Namco System \d+|"
                          r"Taito Type X\d*|Sammy Atomiswave|SNK Neo Geo MVS)$")

def add_board_platforms(mapping, unmatched, boards, aliases):
    """A LaunchBox platform named after one board (Sega Model 2, Sega Hikaru) that no Wikidata game lists
    gets that board plus everything the Arcade platform matches: Wikidata files most such games under arcade."""
    by_label = collections.defaultdict(list)
    for q, label in (boards.items() if isinstance(boards, dict) else []):
        if label and not label.startswith("Q"): by_label[key(label)].append(q)
    arcade = mapping.get("Arcade", [])
    for lb in unmatched:
        hits = [q for c in [lb] + aliases.get(lb, []) + short_names(lb) for q in by_label.get(key(c), [])]
        if (hits or ARCADE_BOARD.match(lb)) and arcade:
            # a board Wikidata has no item for (Sega Model 1 and 2) still matches its games through Arcade
            mapping[lb] = list(dict.fromkeys(hits + arcade))
    return mapping

def load_aliases():
    d = json.load(open(os.path.join(HERE, "..", "matching", "platform_aliases.json"), encoding="utf-8"))
    d.pop("_about", None)
    return d

def short_names(lb):
    """'Fairchild Channel F' -> 'Channel F': LaunchBox puts the maker first, Wikidata often doesn't."""
    w = lb.split()
    out = []
    for cut in (1, 2):
        rest = " ".join(w[cut:])
        if len(w) > cut and len(key(rest).replace(" ", "")) >= 3 and not key(rest).isdigit():
            out.append(rest)
    return out

def resolve(lb_names, wd_platforms, aliases, min_games=5):
    """lb_names: LaunchBox platform names. wd_platforms: {qid: (label, game_count)}.
    Returns {lb_name: [qids]} and the names left unmatched."""
    by_key = collections.defaultdict(list)       # the label as Wikidata writes it
    by_short = collections.defaultdict(list)     # the label with its first word(s) dropped: "NEC PC-8800" -> "PC-8800"
    for q, (label, n) in wd_platforms.items():
        if not label: continue
        forms = {label} | {part.strip() for part in label.split("/")}      # "Sega Genesis/Mega Drive"
        for f in list(forms):
            if f.endswith(" series"): forms.add(f[:-7])                     # "NEC PC-9800 series"
        for f in forms:
            if key(f) and (n, q) not in by_key[key(f)]: by_key[key(f)].append((n, q))
        for f in forms:
            for sf in short_names(f):
                if key(sf) and (n, q) not in by_short[key(sf)]: by_short[key(sf)].append((n, q))
    def hits(table, names, least):
        found = []
        for c in names:
            for n, q in sorted(table.get(key(c), []), reverse=True):
                if q not in found and n >= least: found.append(q)
        return found
    # a name another LaunchBox platform goes by ("Lynx" is the Atari Lynx) can't place a platform by its short form
    claimed = collections.defaultdict(set)
    for lb in lb_names:
        for c in [lb] + aliases.get(lb, []) + short_names(lb): claimed[key(c)].add(lb)
    out, unmatched = {}, []
    for lb in lb_names:
        named = [lb] + aliases.get(lb, [])
        # A full Wikidata label wins over a shortened one, so "Nintendo Entertainment System" is the NES
        # and never also "Super Nintendo Entertainment System" with "Super" dropped.
        mine = [c for c in named if not (claimed[key(c)] - {lb})]   # shortened labels only for names no one else uses
        qids = hits(by_key, named, 1) or hits(by_short, mine, 1)
        if not qids:                                  # maker dropped: needs a few games to trust
            for c in short_names(lb):
                if claimed[key(c)] - {lb}: continue
                qids = hits(by_key, [c], min_games) or hits(by_short, [c], min_games)
                if qids: break
        if qids: out[lb] = qids
        else: unmatched.append(lb)
    return out, unmatched

def main(out="build/out", lb_file=None):
    names = json.load(open(f"{out}/entities.json", encoding="utf-8"))
    counts = collections.Counter()
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            for p in json.loads(line).get("platforms", []): counts[p] += 1
    wd = {q: (names.get(q), n) for q, n in counts.items()}
    aliases = load_aliases()
    lb_names = sorted(aliases)
    if lb_file and os.path.exists(lb_file):
        lb_names = sorted(set(lb_names) | {l.strip() for l in open(lb_file, encoding="utf-8") if l.strip()})
    mapping, unmatched = resolve(lb_names, wd, aliases)
    boards = arcade_boards()
    mapping = add_arcade(mapping, boards, counts)
    mapping = add_board_platforms(mapping, unmatched, boards, aliases)
    unmatched = [u for u in unmatched if u not in mapping]
    print(f"arcade boards: {len(boards):,} on Wikidata, {sum(1 for b in boards if counts.get(b)):,} with games")
    json.dump({"launchbox": mapping, "wikidata": {q: names.get(q, q) for q in counts if counts[q] >= 5},
               "unmatched": unmatched}, open(f"{out}/platforms.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rep = ["# Platform map", "", f"LaunchBox platforms matched: {len(mapping)}. Unmatched: {len(unmatched)}.", "",
           "## Unmatched (add to matching/platform_aliases.json if Wikidata has them under another name)", ""]
    rep += [f"- {u}" for u in unmatched]
    rep += ["", "## Matched", "", "| LaunchBox | Wikidata |", "|---|---|"]
    rep += [f"| {lb} | {', '.join(f'{names.get(q, q)} ({q}, {counts[q]:,})' for q in qs[:12])}{' ...' if len(qs) > 12 else ''} |"
            for lb, qs in sorted(mapping.items())]
    open(f"{out}/platforms_report.md", "w", encoding="utf-8").write("\n".join(rep) + "\n")
    print(f"{len(mapping)} LaunchBox platforms matched, {len(unmatched)} unmatched: {', '.join(unmatched[:40])}")

if __name__ == "__main__":
    main(*sys.argv[1:])
