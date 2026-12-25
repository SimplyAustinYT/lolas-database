#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Starts the weekly database build and the monthly history archive when they are due, in case
# GitHub's own timers don't (they haven't for this repo). Called by keeper.yml after each hour.
# Needs GH_TOKEN with actions: write. Safe to run often: it only starts a job that is overdue.
set -u
repo="$GITHUB_REPOSITORY"
last() {  # newest successful run of a workflow, as seconds since 1970 (0 if none)
  t=$(gh run list -R "$repo" --workflow "$1" --status success -L 1 --json createdAt -q '.[0].createdAt' 2>/dev/null)
  [ -n "$t" ] && date -d "$t" +%s || echo 0
}
busy() { [ -n "$(gh run list -R "$repo" --workflow "$1" -L 5 --json status -q '.[]|select(.status!="completed")|.status')" ]; }
now=$(date +%s)
# weekly build: due when the last good build is over 7 days old (Monday's timer would do the same)
if [ $(( now - $(last build.yml) )) -gt $(( 7 * 86400 )) ] && ! busy build.yml; then
  echo "weekly build is due: starting it"; gh workflow run build.yml --ref main -R "$repo"
fi
# monthly archive: from the 1st to the 7th, if last month has no archive marker on the data branch
if [ "$(date -u +%d)" -le 7 ]; then
  prev=$(date -u -d "$(date -u +%Y-%m-01) -1 day" +%Y-%m)
  if ! git ls-tree -r --name-only history/data 2>/dev/null | grep -q "^data/archived/$prev"; then
    if [ $(( now - $(last archive.yml) )) -gt 86400 ] && ! busy archive.yml; then
      echo "archive for $prev is due: starting it"; gh workflow run archive.yml --ref main -R "$repo"
    fi
  fi
fi
