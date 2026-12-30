#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# One hour's player sample: Steam player counts and netplay rooms (Steam store facts: store.yml, with a fallback here).
# Used by players.yml and keeper.yml (which also runs health.py and due.sh). Run from the repo root.
# Takes a fresh copy of the data branch each time and does nothing if this hour already has a sample.
set -u
rm -rf store; git worktree prune
git fetch -q history data || { echo "cannot reach the private player history"; exit 1; }
if git rev-parse --verify -q history/data >/dev/null; then
  git worktree add -q store history/data && git -C store checkout -q -B data
else
  git worktree add -q --orphan -b data store
fi
DAY=$(date -u +%F); HOUR=$(date -u +%H)
if ls store/data/raw/$DAY/$HOUR*.csv >/dev/null 2>&1; then
  echo "$(date -u +%H:%M) this hour already has a sample; nothing to do"; exit 0
fi
mkdir -p store/data
if [ ! -f store/data/steam_apps.txt ] || [ ! -f store/data/steam_store_new.updated ] || [ "$(date -u +%H)" = "00" ]; then
  python players/build_list.py store/data/steam_apps.txt || test -f store/data/steam_apps.txt || exit 1
fi
STEAM_BUDGET=30000 python players/track.py store/data/steam_apps.txt store/data || exit 1
python players/steam_total.py store/data || echo "steam totals step failed (sampling still saved)"
# Steam store facts now have their own job (store.yml). Only if it has saved nothing for 2 hours (stopped or
# broken) does this hour read a batch itself, so the store pass never stalls.
last_store=$(git log -1 --format=%ct history/data -- data/steam_store.csv 2>/dev/null || echo 0)
if [ $(( $(date +%s) - ${last_store:-0} )) -gt 7200 ]; then
  echo "store pass has saved nothing for 2 hours: reading a batch here"
  STORE_BUDGET=500 timeout 1800 python players/steam_store.py store/data/steam_apps.txt store/data \
    || echo "steam store step failed (sampling still saved)"
fi
cd store
git config user.name "lolas-database bot"
git config user.email "actions@users.noreply.github.com"
git add data
git commit -qm "Player samples $(date -u +%Y-%m-%dT%H:%MZ)" || exit 0
# the hour this sample is filed under (it can differ from the start time if the run crossed the hour)
new=$(git diff --name-only HEAD~1 HEAD -- data/raw 2>/dev/null | head -1)
if [ -n "$new" ]; then DAY=$(basename "$(dirname "$new")"); HOUR=$(basename "$new" | cut -c1-2); fi
for i in 1 2 3 4 5; do
  git push -q history data && exit 0
  git fetch -q history data
  # Another run (the keeper or GitHub's timer) saved this hour while we were sampling: keep theirs.
  if git ls-tree -r --name-only history/data -- "data/raw/$DAY/" | grep -q "/$HOUR[0-9][0-9]\.csv$"; then
    echo "another run already saved $DAY $HOUR:00; dropping this one"; exit 0
  fi
  # only this run's one new save is moved on top (safe even after the history is squashed)
  git rebase -q --onto history/data HEAD~1 || { git rebase --abort; echo "could not add this sample on top of the newer data"; exit 1; }
done
exit 1
