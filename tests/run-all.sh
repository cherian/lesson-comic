#!/bin/bash
# Run every test suite, each on its OWN fresh clone of a scratch school root (suites edit the tree).
# usage: tests/run-all.sh <scratch-school-root> <work-dir> [<baseline-skill-dir>]
#   baseline = the skill to compare against (test_align's original tools, test_template's old template); default: this skill as of
#   its last git commit (skill-learn.py passes the live skill when testing a staged copy).
# The scratch root itself is never modified. Exit 0 = every suite passed.
set -u; R="$(cd "$1" && pwd)" || exit 2; mkdir -p "$2" && X="$(cd "$2" && pwd)" || exit 2; D="$(cd "$(dirname "$0")" && pwd)"; fail=0
R=$(cd "$R" && pwd -P); X=$(cd "$X" && pwd -P)
case "$R$X" in *[[:space:]]*) echo "paths with spaces are not supported by the suites"; exit 2;; esac
case "$X/" in "$R/"*) echo "work dir must not be inside the scratch root"; exit 2;; esac
case "$R/" in "$X/"*) echo "scratch root must not be inside the work dir"; exit 2;; esac
if [ -n "${3:-}" ]; then B="$(cd "$3" && pwd)"
else top=$(git -C "$D" rev-parse --show-toplevel 2>/dev/null) && rel=$(git -C "$D/.." rev-parse --show-prefix) || { echo "not in git: pass a baseline skill dir"; exit 2; }
  B="$X/baseline"; rm -rf "$B"; mkdir -p "$B"
  if [ -n "$rel" ]; then
    git -C "$top" archive HEAD "$rel" | tar -x -C "$B" --strip-components=$(( $(printf %s "$rel" | tr -cd / | wc -c) )) || exit 2
  else
    git -C "$top" archive HEAD | tar -x -C "$B" || exit 2
  fi
fi
for s in images review text readme align ready template learn security; do
  w="$X/$s"; rm -rf "$w"; mkdir -p "$w"
  if [ "$s" != learn ] && [ "$s" != security ]; then
    cp -cR "$R" "$w/school" 2>/dev/null || { rm -rf "$w/school"; cp -R "$R" "$w/school"; } || { echo "FAIL $s: could not clone the scratch root"; fail=1; continue; }
    rm -rf "$w/school/.git"; fi
  case $s in
    text|readme) args=("$w/school" "$w/x") ;;
    align)    args=("$w/school" "$B/tools") ;;
    learn|security) args=() ;;
    *)        args=("$w/school") ;;
  esac
  LESSON_COMIC_ROOT="$w/school" BASE_TOOLS="$B/tools" bash "$D/test_$s.sh" ${args[@]+"${args[@]}"} > "$w/log" 2>&1; rc=$?
  echo "$([ $rc = 0 ] && echo ok || echo FAIL) $s: $(tail -1 "$w/log")"; [ $rc = 0 ] || fail=1
done
for suite in "$D"/test_*.py; do
  [ -f "$suite" ] || continue
  s=$(basename "$suite" .py); w="$X/$s"; mkdir -p "$w"
  [ "$s" != test_security ] || continue # the security shell suite also runs its browser tests
  python3 "$suite" > "$w/log" 2>&1; rc=$?
  echo "$([ $rc = 0 ] && echo ok || echo FAIL) $s: $(tail -1 "$w/log")"; [ $rc = 0 ] || fail=1
done
[ $fail = 0 ] && echo "ALL SUITES PASSED" || echo "SOME SUITES FAILED (logs in $X/<suite>/log)"
exit $fail
