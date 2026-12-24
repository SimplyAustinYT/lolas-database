# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Download the issue titles and labels of a public GitHub compatibility tracker.

  python build/gh_issues.py <owner/repo> <out.jsonl>
Keeps only title, labels and the issue URL - nothing about who wrote it.
"""
import json, os, sys, time, urllib.request

def fetch(repo, dest, max_pages=200):
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    n = 0
    with open(dest, "w", encoding="utf-8") as out:
        for page in range(1, max_pages + 1):
            url = f"https://api.github.com/repos/{repo}/issues?state=open&per_page=100&page={page}"
            req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "LOLAS-database",
                                                       **({"Authorization": f"Bearer {tok}"} if tok else {})})
            for attempt in range(4):
                try:
                    items = json.load(urllib.request.urlopen(req, timeout=60)); break
                except Exception as e:
                    if attempt == 3: raise
                    time.sleep(10 * (attempt + 1))
            if not items: break
            for it in items:
                if "pull_request" in it: continue
                out.write(json.dumps({"title": it.get("title", ""), "labels": [l["name"] for l in it.get("labels", [])],
                                      "url": it.get("html_url", "")}, ensure_ascii=False) + "\n")
                n += 1
    print(repo, n, "issues")

if __name__ == "__main__":
    fetch(sys.argv[1], sys.argv[2])
