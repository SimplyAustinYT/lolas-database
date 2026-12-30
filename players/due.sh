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
# GitHub switches off a public repo's timed workflows after 60 days without commits (the bots only commit to the
# private history), and a switched-off workflow can't be started at all: switch any such one back on first
gh api "repos/$repo/actions/workflows" -q '.workflows[]|select(.state=="disabled_inactivity")|.id' 2>/dev/null | while read -r id; do
  echo "workflow $id was switched off for inactivity: switching it back on"; gh api -X PUT "repos/$repo/actions/workflows/$id/enable" || true
done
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
# market facts: hourly; a run that ended with an alert still saved, so any finished run counts
lastany() { t=$(gh run list -R "$repo" --workflow "$1" -L 1 --json createdAt -q '.[0].createdAt' 2>/dev/null); [ -n "$t" ] && date -d "$t" +%s || echo 0; }
if [ $(( now - $(lastany market.yml) )) -gt $(( 50 * 60 )) ] && ! busy market.yml; then
  echo "market facts run is overdue: starting it"; gh workflow run market.yml --ref main -R "$repo"
fi
# history shrink: from the 8th, once a month, if this month's has not run yet
if [ "$(date -u +%d)" -ge 8 ] && [ "$(date -u -d @"$(last squash.yml)" +%Y-%m)" != "$(date -u +%Y-%m)" ] && ! busy squash.yml; then
  echo "monthly history shrink is due: starting it"; gh workflow run squash.yml --ref main -R "$repo" -f dry_run=0
fi
# website: refresh the player charts every hour, after the hour's sample (the site's own timer is as unreliable as the others)
if [ $(( now - $(last site.yml) )) -gt $(( 50 * 60 )) ] && ! busy site.yml; then
  echo "website refresh is due: starting it"; gh workflow run site.yml --ref main -R "$repo"
fi
# alerts: runs started with the job's own token never start the Alert job, so ask for its full check
# every hour; it opens the "needs attention" issue on any problem and closes it once all is well
if ! busy alert.yml; then gh workflow run alert.yml --ref main -R "$repo" || echo "could not start the alert check"; fi
# player-history gatekeeper (Cloudflare): refresh the history it hands out every hour, so game pages show this hour's count
if [ $(( now - $(last history-api.yml) )) -gt $(( 50 * 60 )) ] && ! busy history-api.yml; then
  echo "history gatekeeper refresh is due: starting it"; gh workflow run history-api.yml --ref main -R "$repo" || true
fi
# trailers, news and pre-release extras: once a day
if [ $(( now - $(lastany media.yml) )) -gt $(( 22 * 3600 )) ] && ! busy media.yml; then
  echo "daily media run is due: starting it"; gh workflow run media.yml --ref main -R "$repo" || true
fi
# daily backup: due when the last good one is over a day old (a failing one is retried at most every 6 hours)
if [ $(( now - $(last backup.yml) )) -gt $(( 26 * 3600 )) ] && [ $(( now - $(lastany backup.yml) )) -gt $(( 6 * 3600 )) ] && ! busy backup.yml; then
  echo "daily backup is due: starting it"; gh workflow run backup.yml --ref main -R "$repo" || true
fi
# once a quarter (1st-7th of Jan, Apr, Jul, Oct): ask the owner, by an issue, to test unlocking a backup with
# their key, the one step no job can do (the key is deliberately not in GitHub or Cloudflare)
if [ "$(date -u +%d)" -le 7 ] && case "$(date -u +%m)" in 01|04|07|10) true;; *) false;; esac; then
  title="Quarterly check: unlock a backup ($(date -u +%Y-%m))"
  if [ -z "$(gh issue list -R "$repo" --state all --search "in:title \"$title\"" --json number -q '.[0].number' 2>/dev/null)" ]; then
    gh issue create -R "$repo" --title "$title" --body "A five-minute check that the backups really can be restored. On your PC, with the backup key:

1. Download the newest file from the private repo lolas-history, release **backup-latest**.
2. Run: \`age -d -i <your key file> lolas-history-backup-*.tar.gz.age | tar -xz\`
3. Run: \`git clone pack/lolas-history.bundle restored\` and check it has the data folder.

Close this issue when it works. If any step fails, say so here and it will be fixed. (See backup/README.md.)" >/dev/null && echo "opened the quarterly restore reminder" || true
  fi
fi
