#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# One stint of the Steam store pass (about 25 minutes, then save and push). Used by store.yml, which runs these
# back to back. It only ever writes data/steam_store.csv, so it never clashes with the hourly samples.
set -u
rm -rf shop; git worktree prune
git fetch -q history data || { echo "cannot reach the private player history"; exit 1; }
git worktree add -q shop history/data && git -C shop checkout -q -B data
STORE_BUDGET=100000 STORE_SECONDS="${STINT_SECONDS:-1500}" STORE_BACKOFF=60 STORE_SUMMARY="$PWD/stint.txt" \
  python players/steam_store.py shop/data/steam_apps.txt shop/data || echo "::warning::store stint ended with an error"
cd shop
git config user.name "lolas-database bot"
git config user.email "actions@users.noreply.github.com"
git add data/steam_store.csv
git commit -qm "Steam store facts $(date -u +%Y-%m-%dT%H:%MZ): $(cat ../stint.txt 2>/dev/null || echo no summary)" || { echo "nothing new to save"; exit 0; }
for i in 1 2 3 4 5; do
  git push -q history data && { echo "saved"; exit 0; }
  git fetch -q history data
  # the hourly samples touch other files; if the store file changed too, this stint's copy is the newer one
  # only this stint's one new save is moved on top (safe even after the history is squashed)
  git rebase -q -X theirs --onto history/data HEAD~1 || { git rebase --abort; echo "could not save this stint"; exit 1; }
done
exit 1
