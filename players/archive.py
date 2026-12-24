# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Pack each finished month of hourly samples into one compressed file.

  python players/archive.py <data folder> <output folder>
For every month before the current one that has raw samples and no
data/archived/YYYY-MM marker, writes <output>/player-history-YYYY-MM.csv.gz
(utc,source,key,count) and prints the month. The workflow uploads the file
to a GitHub Release and only then writes the marker, so raw files are never
pruned before they are archived.
"""
import csv, datetime as dt, glob, gzip, os, sys

def months_to_archive(root, today):
    this_month = f"{today:%Y-%m}"
    months = set()
    for folder in glob.glob(f"{root}/raw/*"):
        name = os.path.basename(folder)
        try: dt.date.fromisoformat(name)
        except ValueError: continue
        m = name[:7]
        if m < this_month and not os.path.exists(f"{root}/archived/{m}"):
            months.add(m)
    return sorted(months)

def pack(root, month, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    path = f"{out_dir}/player-history-{month}.csv.gz"
    n = 0
    with gzip.open(path, "wt", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["utc", "source", "key", "count"])
        for day in sorted(glob.glob(f"{root}/raw/{month}-*")):
            for f in sorted(glob.glob(f"{day}/*.csv")):
                stamp = f"{os.path.basename(day)}T{os.path.basename(f)[:2]}:{os.path.basename(f)[2:4]}Z"
                with open(f, encoding="utf-8") as src:
                    for r in csv.DictReader(src):
                        w.writerow([stamp, r["source"], r["key"], r["count"]]); n += 1
    return path, n

def main(root="store/data", out_dir="archive-out"):
    today = dt.datetime.now(dt.timezone.utc).date()
    for m in months_to_archive(root, today):
        path, n = pack(root, m, out_dir)
        print(f"{m} {path} {n}")

if __name__ == "__main__":
    main(*sys.argv[1:])
