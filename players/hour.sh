#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# One hour's player sample: Steam player counts, netplay rooms, a batch of Steam store scores.
# Used by players.yml and keeper.yml (which also runs health.py and due.sh). Run from the repo root.
# Takes a fresh copy of the data branch each time and does nothing if this hour already has a sample.
set -u
rm -rf store; git worktree prune
git fetch -q origin data || true
if git rev-parse --verify -q origin/data >/dev/null; then
  git worktree add -q store origin/data && git -C store checkout -q -B data
else
  git worktree add -q --orphan -b data store
fi
if ls store/data/raw/$(date -u +%F)/$(date -u +%H)*.csv >/dev/null 2>&1; then
  echo "$(date -u +%H:%M) this hour already has a sample; nothing to do"; exit 0
fi
mkdir -p store/data
if [ ! -f store/data/steam_apps.txt ] || [ "$(date -u +%H)" = "00" ]; then
  python players/build_list.py store/data/steam_apps.txt || test -f store/data/steam_apps.txt || exit 1
fi
STEAM_BUDGET=3500 python players/track.py store/data/steam_apps.txt store/data || exit 1
STORE_BUDGET=500 timeout 1800 python players/steam_store.py store/data/steam_apps.txt store/data \
  || echo "steam store step failed (sampling still saved)"
cd store
git config user.name "lolas-database bot"
git config user.email "actions@users.noreply.github.com"
git add data
git commit -qm "Player samples $(date -u +%Y-%m-%dT%H:%MZ)" || exit 0
for i in 1 2 3 4 5; do git push -q origin data && exit 0; git pull -q --rebase origin data; done
exit 1
