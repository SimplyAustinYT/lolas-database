#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Connects the private player history (SimplyAustinYT/lolas-history) as the git remote "history".
# Needs the HISTORY_TOKEN secret: a fine-grained token with Contents read and write on that repo only.
# The public repo holds the code and the weekly database; the hourly player history stays private.
set -u
if [ -z "${HISTORY_TOKEN:-}" ]; then echo "HISTORY_TOKEN is not set: cannot reach the private player history"; exit 1; fi
# actions/checkout sends this repo's own token to every github.com address; the private repo needs ours instead
git config --local --unset-all http.https://github.com/.extraheader 2>/dev/null || true
git remote remove history 2>/dev/null || true
git remote add history "https://x-access-token:${HISTORY_TOKEN}@github.com/SimplyAustinYT/lolas-history.git"
git fetch -q history data || { echo "could not read the private player history (is HISTORY_TOKEN still valid?)"; exit 1; }
echo "private player history connected"
