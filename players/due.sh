#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Starts the weekly database build, the monthly history archive and the website refresh when they are due,
# and the hourly alert check, in case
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
# Steam store pass: it restarts itself, but if no copy is running or queued, start one
if ! busy store.yml; then
  echo "store pass is not running: starting it"; gh workflow run store.yml --ref main -R "$repo"
fi
# website: refresh the player graphs every 6 hours (the site's own timer is as unreliable as the others)
if [ $(( now - $(last site.yml) )) -gt $(( 6 * 3600 )) ] && ! busy site.yml; then
  echo "website refresh is due: starting it"; gh workflow run site.yml --ref main -R "$repo"
fi
# alerts: runs started with the job's own token never start the Alert job, so ask for its full check
# every hour; it opens the "needs attention" issue on any problem and closes it once all is well
if ! busy alert.yml; then gh workflow run alert.yml --ref main -R "$repo" || echo "could not start the alert check"; fi
# player-history gatekeeper (Cloudflare): refresh the full history it hands out once a day
if [ $(( now - $(last history-api.yml) )) -gt $(( 24 * 3600 )) ] && ! busy history-api.yml; then
  echo "history gatekeeper refresh is due: starting it"; gh workflow run history-api.yml --ref main -R "$repo" || true
fi
