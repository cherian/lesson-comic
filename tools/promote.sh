#!/bin/bash
# usage: promote.sh <chapter-dir> <NN-slug> — converts an ACCEPTED PNG candidate to chapter WebP art.
# The PNG master stays in work/chNN/masters/. Previous art and masters are archived, never deleted.
set -eu
CH="$(cd "$1" && pwd)"; NAME="$2"; NN="$(basename "$CH" | cut -c1-4)"; WORK="$(dirname "$CH")/work/$NN"
CANDIDATE="$WORK/candidates/$NAME.png"; MASTER="$WORK/masters/$NAME.png"; FINAL="$CH/$NAME.webp"
[ -f "$CANDIDATE" ] || { echo "no candidate $CANDIDATE"; exit 1; }
# Encode completely before moving any candidate or previous accepted art.
TEMP=$(mktemp "$CH/.promote.XXXXXX")
trap 'rm -f "$TEMP"' EXIT
cwebp -quiet -q 80 -m 6 "$CANDIDATE" -o "$TEMP"
mkdir -p "$WORK/masters" "$WORK/rejected"
archive() {
  local source="$1" suffix="$2" dest
  [ -f "$source" ] || return 0
  dest=$(mktemp "$WORK/rejected/$NAME.$suffix.XXXXXX")
  mv "$source" "$dest"
}
archive "$FINAL" webp
archive "$MASTER" master.png
archive "$CH/$NAME.png" png
mv "$CANDIDATE" "$MASTER"
mv "$TEMP" "$FINAL"
echo "promoted $NAME.webp (PNG master: $MASTER)"
