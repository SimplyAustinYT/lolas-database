#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# One hour of the market collector (market/collect.py): read, save to the private history branch, then report.
# Saving always happens first; a slow-down or many failures then end the run with an error so the alert fires.
set -u
rm -rf mk; git worktree prune
git fetch -q history data || { echo "cannot reach the private history"; exit 1; }
git worktree add -q mk history/data && git -C mk checkout -q -B data
python market/collect.py dl/lolas-db.jsonl.gz mk/data; code=$?
cd mk
git config user.name "lolas-database bot"; git config user.email "actions@users.noreply.github.com"
git add -A data/market
git commit -qm "Market facts $(date -u +%Y-%m-%dT%H:%MZ)" || { echo "nothing new to save"; exit $code; }
for i in 1 2 3 4 5; do
  git push -q history data && { echo "saved"; exit $code; }
  git fetch -q history data
  # only this run's one new save is moved on top (safe even after the history is squashed)
  git rebase -q -X theirs --onto history/data HEAD~1 || { git rebase --abort; echo "could not save"; exit 1; }
done
exit 1
