#!/bin/bash
# usage: new-unit.sh <school-root> <grade-number> <subject> <unit-slug> <path-to-zip>
# Creates <root>/grade-N/<subject>/<unit-slug>/{source,work}, writes unit.json from the template, THEN moves the zip into source/.
# Safe for odd file names (spaces, &, #): values are substituted by Python, never by sed. The zip is untouched if anything fails.
set -eu
ROOT="$1"; G="$2"; SUBJ="$3"; SLUG="$4"; ZIP="$5"
[ -f "$ZIP" ] || { echo "zip not found: $ZIP"; exit 1; }
case "$G" in ''|*[!0-9]*) echo "grade must be a number, got: $G"; exit 1;; esac
case "$SUBJ$SLUG" in *[!a-zA-Z0-9_-]*) echo "subject and unit-slug may only contain letters, digits, - and _"; exit 1;; esac
D="$ROOT/grade-$G/$SUBJ/$SLUG"; [ ! -e "$D" ] || { echo "already exists: $D"; exit 1; }
mkdir -p "$D/source" "$D/work"
if ! python3 - "$(dirname "$0")/../references/unit.template.json" "$D/unit.json" "$G" "$SUBJ" "source/$(basename "$ZIP")" <<'PY'
import sys
src, dst, grade, subj, zp = sys.argv[1:6]
t = open(src, encoding='utf-8').read()
for k, v in (('__GRADE__', grade), ('__SUBJECT__', subj), ('__ZIP__', zp.replace('\\', '\\\\').replace('"', '\\"'))): t = t.replace(k, v)
open(dst, 'w', encoding='utf-8').write(t)
PY
then rmdir "$D/source" "$D/work" "$D" 2>/dev/null || true; echo "could not write unit.json; the zip was not moved"; exit 1; fi
mv "$ZIP" "$D/source/"
TD="$(cd "$(dirname "$0")" && pwd)"
echo "created $D"; echo "next: list the zip's PDFs (unzip -l) and fill unit.json (title, series, readText, style), then:"
echo "  python3 $TD/find-sources.py $D        # find, validate and install the Teacher's Guide; records the search in sources.json"
echo "  python3 $TD/extract.py $D --index --write"
