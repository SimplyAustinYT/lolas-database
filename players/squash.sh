#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Shrinks the private history repo: replaces the `data` branch's long chain of saves with one save holding exactly
# the same files. Old hourly samples are already out of the files (players/track.py keeps 35 days, and only deletes a
# month once it is archived); this removes the old copies git keeps behind the scenes.
#
# Safety, in order:
#   1. every archived month's backup (a release in the private repo) is downloaded and its fingerprint checked
#      against the one recorded when it was made; any missing or different file stops everything
#   2. the new branch holds the identical file tree (checked)
#   3. it is swapped in only if nothing else has saved since it was read (--force-with-lease)
# DRY_RUN=1 (the default) checks everything and changes nothing.
set -euo pipefail
DRY="${DRY_RUN:-1}"
REPO="SimplyAustinYT/lolas-history"
git fetch -q history data
old=$(git rev-parse history/data)
tree=$(git rev-parse "history/data^{tree}")
commits=$(git rev-list --count history/data)
echo "data branch: $commits saves, newest ${old:0:12}"

# 1. backups first
work=$(mktemp -d)
checked=0
for marker in $(git ls-tree --name-only history/data data/archived/ 2>/dev/null); do
  month=$(basename "$marker")
  line=$(git show "history/data:$marker")
  want=$(sed -n 's/.*sha256=\([0-9a-f]\{64\}\).*/\1/p' <<<"$line")
  file="player-history-$month.csv.gz"
  gh release download "history-$month" -R "$REPO" -p "$file" -D "$work" --clobber \
    || { echo "::error::backup for $month is missing (release history-$month)"; exit 1; }
  got=$(sha256sum "$work/$file" | cut -d' ' -f1)
  if [ -n "$want" ] && [ "$want" != "$got" ]; then
    echo "::error::backup for $month does not match its recorded fingerprint"; exit 1
  fi
  gzip -t "$work/$file" || { echo "::error::backup for $month is damaged"; exit 1; }
  [ -z "$want" ] && echo "$month: backup present and readable (made before fingerprints were recorded)" \
                 || echo "$month: backup present, fingerprint matches"
  checked=$((checked + 1))
done
echo "$checked archived months checked"

# 1b. the whole history must have a locked backup from the last two days (backup.yml, daily) before it is shrunk
made=$(gh release view backup-latest -R "$REPO" --json assets -q '[.assets[].createdAt]|max' 2>/dev/null || true)
if [ -z "$made" ] || [ $(( $(date +%s) - $(date -d "$made" +%s) )) -gt $(( 2 * 86400 )) ]; then
  echo "::error::no full backup from the last two days (backup-latest: ${made:-none}); not shrinking"; exit 1
fi
echo "full backup from $made"

# 2. one save with the same files
git config user.name "lolas-database bot"; git config user.email "actions@users.noreply.github.com"
new=$(git commit-tree "$tree" -m "Player history as of $(date -u +%FT%TZ) (earlier saves squashed; $commits before this, archived months in releases)")
[ "$(git rev-parse "$new^{tree}")" = "$tree" ] || { echo "::error::squashed copy differs"; exit 1; }
echo "squashed copy ${new:0:12} holds the identical files"

# 3. swap it in, only if nothing saved meanwhile
if [ "$DRY" = "1" ]; then echo "dry run: nothing changed"; exit 0; fi
if git push -q --force-with-lease="refs/heads/data:$old" history "$new:refs/heads/data"; then
  echo "done: the data branch is now one save (was $commits). GitHub frees the old space over the following days."
else
  echo "another job saved while this ran; nothing changed - it will be tried again next time"
fi
