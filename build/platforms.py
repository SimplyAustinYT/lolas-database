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

def resolve(lb_names, wd_platforms, aliases, min_games=5):
    """lb_names: LaunchBox platform names. wd_platforms: {qid: (label, game_count)}.
    Returns {lb_name: [qids]} and the names left unmatched."""
    by_key = collections.defaultdict(list)
    for q, (label, n) in wd_platforms.items():
        if n >= min_games and label:
            by_key[key(label)].append((n, q))
    out, unmatched = {}, []
    for lb in lb_names:
        cands = [lb] + aliases.get(lb, [])
        qids = []
        for c in cands:
            for n, q in sorted(by_key.get(key(c), []), reverse=True):
                if q not in qids: qids.append(q)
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
    print(f"{len(mapping)} LaunchBox platforms matched, {len(unmatched)} unmatched: {', '.join(unmatched[:40])}")

if __name__ == "__main__":
    main(*sys.argv[1:])
