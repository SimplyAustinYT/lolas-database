#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Once a day: trailers, Steam news and IGDB hype (market/media.py), saved to the private history branch.
set -u
rm -rf mk; git worktree prune
git fetch -q history data || { echo "cannot reach the private history"; exit 1; }
git worktree add -q mk history/data && git -C mk checkout -q -B data
python market/media.py dl/lolas-db.jsonl.gz mk/data; code=$?
python market/emu_releases.py catalog/tools.json mk/data/media/emulators.json || echo "emulator releases not read this time"
cd mk
git config user.name "lolas-database bot"; git config user.email "actions@users.noreply.github.com"
git add -A data/media
git commit -qm "Media $(date -u +%Y-%m-%dT%H:%MZ)" || { echo "nothing new to save"; exit $code; }
for i in 1 2 3 4 5; do
  git push -q history data && { echo "saved"; exit $code; }
  git fetch -q history data
  git rebase -q -X theirs --onto history/data HEAD~1 || { git rebase --abort; echo "could not save"; exit 1; }
done
exit 1
