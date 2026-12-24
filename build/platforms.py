# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Join platform names across sources.

  python build/platforms.py <build/out folder> [LaunchBox platform names file]
Reads games.jsonl / entities.json, writes platforms.json:
  {"launchbox": {"Sony Playstation 2": ["Q10680"]}, "wikidata": {"Q10680": "PlayStation 2"},
   "unmatched": [...]}
"""
import collections, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import key

HERE = os.path.dirname(__file__)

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
    by_key = collections.defaultdict(list)
    for q, (label, n) in wd_platforms.items():
        if not label: continue
        forms = {label} | {part.strip() for part in label.split("/")}      # "Sega Genesis/Mega Drive"
        for f in list(forms):
            if f.endswith(" series"): forms.add(f[:-7])                     # "NEC PC-9800 series"
        for f in list(forms):
            forms.update(short_names(f))                                    # "NEC PC-8800" -> "PC-8800"
        for f in forms:
            if key(f) and (n, q) not in by_key[key(f)]: by_key[key(f)].append((n, q))
    out, unmatched = {}, []
    for lb in lb_names:
        qids = []
        for c in [lb] + aliases.get(lb, []):          # named exactly: any size of platform
            for n, q in sorted(by_key.get(key(c), []), reverse=True):
                if q not in qids and n >= 1: qids.append(q)
        if not qids:                                  # maker dropped: needs a few games to trust
            for c in short_names(lb):
                for n, q in sorted(by_key.get(key(c), []), reverse=True):
                    if q not in qids and n >= min_games: qids.append(q)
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
    json.dump({"launchbox": mapping, "wikidata": {q: names.get(q, q) for q in counts if counts[q] >= 5},
               "unmatched": unmatched}, open(f"{out}/platforms.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rep = ["# Platform map", "", f"LaunchBox platforms matched: {len(mapping)}. Unmatched: {len(unmatched)}.", "",
           "## Unmatched (add to matching/platform_aliases.json if Wikidata has them under another name)", ""]
    rep += [f"- {u}" for u in unmatched]
    rep += ["", "## Matched", "", "| LaunchBox | Wikidata |", "|---|---|"]
    rep += [f"| {lb} | {', '.join(f'{names.get(q, q)} ({q}, {counts[q]:,})' for q in qs)} |" for lb, qs in sorted(mapping.items())]
    open(f"{out}/platforms_report.md", "w", encoding="utf-8").write("\n".join(rep) + "\n")
    print(f"{len(mapping)} LaunchBox platforms matched, {len(unmatched)} unmatched: {', '.join(unmatched[:40])}")

if __name__ == "__main__":
    main(*sys.argv[1:])
