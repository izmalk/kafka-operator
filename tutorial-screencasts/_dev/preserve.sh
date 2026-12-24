#!/bin/bash
# Copy every source, output and working file of the screencast work into the repo.
set -euo pipefail
REPO=~/Documents/GitHub/kafka-operator
DST=$REPO/tutorial-screencasts
SRC=~/Downloads/Kafka-tutorial-screencast
W=/tmp/castana
DEV=$DST/_dev

mkdir -p "$DST"/{raw/1/trimmed,raw/2,demo,session} \
         "$DEV"/{analysis,built,history/before-live-stage-7-8,history/before-retime,remote,vm,docs-snapshot/pr623,notes}

# Raw recordings and final demos.
cp -p "$SRC"/1/tut-*.cast "$DST"/raw/1/
cp -p "$SRC"/1/trimmed/* "$DST"/raw/1/trimmed/
cp -p "$SRC"/2/*.cast "$DST"/raw/2/
cp -p "$SRC"/2/demo/stage-*.cast "$DST"/demo/

# Scripts.
cp -p "$W"/*.py "$W"/make_demos.sh "$W"/preserve.sh "$DEV"/

# Analysis outputs (segment dumps, reports, surveys, build logs, checksums).
cp -p "$W"/*.txt "$W"/*.log "$DEV"/analysis/
cp -p "$W"/built/*.cast "$DEV"/built/

# Earlier versions of the demos, replaced during the session.
cp -p "$W"/backup-demo/*.cast "$DEV"/history/before-live-stage-7-8/
cp -p "$W"/backup-demo-2/*.cast "$DEV"/history/before-retime/
cp -p "$W"/stage-1.before.cast "$DEV"/history/

# Recording helpers used on the host (my-ubuntu) and inside the VM.
cp -p "$W"/remote/* "$DEV"/remote/

# Tutorial pages the demo commands were checked against.
cp -p "$W"/pr623-*.md "$DEV"/docs-snapshot/pr623/
for f in $(git -C "$REPO" ls-tree --name-only tutorial-test-debug docs/tutorial/); do
  git -C "$REPO" show "tutorial-test-debug:$f" > "$DEV/docs-snapshot/$(basename "$f")"
done
git -C "$REPO" rev-parse tutorial-test-debug > "$DEV"/docs-snapshot/COMMIT

echo "copied:"; (cd "$DST" && find . -type f | sort | sed 's/^/  /' | head -200 && find . -type f | wc -l)
