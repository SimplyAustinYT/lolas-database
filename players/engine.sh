#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Loads the private engine: the scrapers, matching, builders and ranking that are not published. They live on the
# `engine` branch of the private repo SimplyAustinYT/lolas-history and are laid over this checkout at the same paths.
# Every job that runs the code calls this straight after actions/checkout. Needs HISTORY_TOKEN (the same key that
# reaches the private history).
#
#   bash players/engine.sh                 in a GitHub job
#   bash players/engine.sh --local DIR     on a computer: lay a local copy of the engine branch over this checkout
#
# Safety: it tries the fetch several times; it stops the job (exit 1) rather than run without the engine; it never
# saves the key in git's settings; and it makes Python errors short (file and line, never the source code) so the
# public job logs don't show the engine's code.
set -u
here=$(pwd)
if [ "${1:-}" = "--local" ]; then
  src="${2:?give the folder of the engine branch}"
  (cd "$src" && git archive HEAD) | tar -x -C "$here" || { echo "could not copy the engine from $src"; exit 1; }
  echo "engine laid over this checkout from $src ($(git -C "$src" rev-parse --short HEAD))"
  exit 0
fi
if [ -z "${HISTORY_TOKEN:-}" ]; then echo "::error::HISTORY_TOKEN is not set: cannot load the private engine"; exit 1; fi
url="https://x-access-token:${HISTORY_TOKEN}@github.com/SimplyAustinYT/lolas-history.git"
ok=0
for i in 1 2 3 4 5 6; do
  # the empty extraheader stops actions/checkout's own token being sent instead of ours, for this one command only
  if git -c "http.https://github.com/.extraheader=" fetch -q --depth 1 "$url" "+refs/heads/engine:refs/engine/head" 2>/dev/null; then ok=1; break; fi
  echo "::warning::could not reach the private engine (try $i of 6)"; sleep $(( i * 15 ))
done
[ $ok = 1 ] || { echo "::error::the private engine could not be loaded, so this job stops instead of running without it"; exit 1; }
git archive refs/engine/head | tar -x -C "$here" || { echo "::error::could not unpack the private engine"; exit 1; }
sha=$(git rev-parse --short refs/engine/head)

# short Python errors in the public logs: the error and where it happened, never lines of the engine's code
mkdir -p "$here/.engine"
cat > "$here/.engine/sitecustomize.py" <<'PY'
import os, sys, traceback
def _short(kind, value, tb):
    where = " < ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in traceback.extract_tb(tb)[-5:][::-1])
    sys.stderr.write(f"{kind.__name__}: {str(value)[:300]}\n  at {where}\n")
sys.excepthook = _short
PY
if [ -n "${GITHUB_ENV:-}" ]; then
  { echo "PYTHONPATH=$here/.engine${PYTHONPATH:+:$PYTHONPATH}"; echo "ENGINE_SHA=$sha"; echo "ENGINE_SHA_FULL=$(git rev-parse refs/engine/head)"; } >> "$GITHUB_ENV"
fi
# the engine's files are not part of the public checkout: keep them out of anything git might add or show
grep -qx ".engine/" .git/info/exclude 2>/dev/null || echo ".engine/" >> .git/info/exclude
git archive refs/engine/head | tar -t | grep -v '/$' >> .git/info/exclude
echo "private engine $sha loaded"
