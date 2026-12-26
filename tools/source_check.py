# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Compare this build's database with last week's, source by source, so a source that quietly broke (an optional
step that failed, a list that moved) is noticed instead of shipping empty.
  python tools/source_check.py <new lolas-db.jsonl.gz> <previous lolas-db.jsonl.gz> <report.md>
Exit code 0 always; writes 'dropped=1' to $GITHUB_OUTPUT when any source fell by more than DROP of last week's
count (the build then fails after publishing, which opens the "needs attention" alert).
"""
import collections, gzip, json, os, sys

DROP = 0.3          # a fall of more than 30% is flagged
MIN_BASE = 50       # sources smaller than this last week are not judged

def counts(path):
    c = collections.Counter()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        c["LaunchBox links"] = len(header.get("launchbox") or {})
        c["MAME sets"] = len(header.get("mame") or {})
        c["platforms"] = len((header.get("platform_list") or {}).get("platforms") or {})
        for line in f:
            if not line.strip(): continue
            g = json.loads(line)
            c["games"] += 1
            for k, label in (("scores", "critic scores"), ("recomp", "recompilations"), ("ra", "RetroAchievements"),
                             ("ttb", "time to beat"), ("awards", "awards"), ("plat", "platform tags"),
                             ("dumpNames", "No-Intro/Redump names"), ("art", "pictures"),
                             ("players", "number of players"), ("esrb", "ESRB ratings")):
                if g.get(k): c[label] += 1
            for emu in (g.get("compat") or {}): c[f"compatibility: {emu}"] += 1
            for idk in (g.get("ids") or {}): c[f"id: {idk}"] += 1
    return c

def main(new, old, report):
    a = counts(new)
    b = counts(old) if old and os.path.exists(old) else collections.Counter()
    lines = ["# Sources compared with last week", "", "| Source | Last week | This build | Change |", "|---|---|---|---|"]
    dropped = []
    for k in sorted(set(a) | set(b)):
        was, now = b.get(k, 0), a.get(k, 0)
        ch = f"{(now - was) / was:+.0%}" if was else "new"
        flag = was >= MIN_BASE and now < was * (1 - DROP)
        if flag: dropped.append(f"{k}: {was:,} -> {now:,}")
        lines.append(f"| {k} | {was:,} | {now:,} | {ch}{' **DROPPED**' if flag else ''} |")
    if not b: lines.insert(2, "No earlier build to compare with.\n")
    if dropped: lines += ["", "## Dropped sources", ""] + [f"- {d}" for d in dropped]
    open(report, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    if dropped and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write("dropped=1\n")

if __name__ == "__main__":
    main(*sys.argv[1:4])
