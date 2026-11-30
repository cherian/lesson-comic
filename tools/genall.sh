#!/bin/bash
# usage: genall.sh <chapter-dir> [--streams N] [slug ...]       generate pictures into work/chNN/candidates/
#        genall.sh <chapter-dir> --cancel                        stop a running batch (kills its provider processes)
# The list = images.py queue (data.js .webp panels not yet accepted, plus redo), or the slugs given.
# PREFLIGHT: the first picture is made alone; if it fails, nothing else runs. Quota/billing/auth (gen3.sh exit 5) stops the WHOLE batch at
# once (running providers are killed). Other failures retry once. Status changes go through images.py (one writer, locked).
# Exit: 0 all made, 3 some failed, 4 a batch is already running, 5 quota/billing/auth or cancelled, 2 bad queue (missing scene).
set -u
CH="$(cd "$1" && pwd)"; shift; T="$(cd "$(dirname "$0")" && pwd)"
NN="$(basename "$CH" | cut -c1-4)"; W="$(dirname "$CH")/work/$NN"; L="$W/logs"; mkdir -p "$L"
LOCK="$L/genall.lock.d"; PIDF="$L/genall.pid"; STOP="$L/genall.STOP"; FAILS="$L/genall.fails"
killtree() { local c; for c in $(pgrep -P "$1" 2>/dev/null); do killtree "$c"; done; kill -TERM "$1" 2>/dev/null; }
if [ "${1:-}" = "--cancel" ]; then
  [ -f "$PIDF" ] || { echo "no batch running"; exit 0; }
  pg=$(cut -d' ' -f1 "$PIDF"); echo cancel > "$STOP"; killtree "$pg"
  echo "cancelled batch $pg"; exit 0
fi
STREAMS=3; [ "${1:-}" = "--streams" ] && { STREAMS="$2"; shift 2; }
# atomic batch lock (mkdir); a lock left by a dead batch is taken over
if ! mkdir "$LOCK" 2>/dev/null; then
  old=$(cut -d' ' -f1 "$PIDF" 2>/dev/null)
  if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then echo "a batch is already running for $NN (pid $old)"; exit 4; fi
  rm -rf "$LOCK"; mkdir "$LOCK" 2>/dev/null || { echo "could not take the batch lock"; exit 4; }
fi
echo "$$ $(date +%s)" > "$PIDF"; rm -f "$STOP" "$FAILS"
cleanup() { for c in $(pgrep -P $$ 2>/dev/null); do killtree "$c"; done; rm -f "$PIDF"; rm -rf "$LOCK"; }
trap cleanup EXIT
trap '[ -f "$STOP" ] || echo cancel > "$STOP"; exit 5' INT TERM
if [ $# -gt 0 ]; then LIST="$*"; else LIST=$(python3 "$T/images.py" queue "$CH") || exit 2; fi
[ -n "$LIST" ] || { echo "nothing to generate"; python3 "$T/images.py" status "$CH"; exit 0; }
export GENALL_PID=$$
one() {   # one picture, one retry. On quota: record it and stop the whole batch now.
  local k="$1" rc
  [ -f "$STOP" ] && return 0
  for try in 1 2; do
    python3 "$T/images.py" mark "$CH" "$k" generating --provider "${IMAGE_PROVIDER:-unit}"
    "$T/run1.sh" "$CH" "$k"; rc=$?
    if [ $rc -eq 0 ]; then python3 "$T/images.py" mark "$CH" "$k" candidate; return 0; fi
    if [ $rc -eq 5 ]; then echo quota > "$STOP"; python3 "$T/images.py" mark "$CH" "$k" queued --note "quota stop"; kill -TERM "$GENALL_PID" 2>/dev/null; return 5; fi
    [ -f "$STOP" ] && return 0
  done
  python3 "$T/images.py" mark "$CH" "$k" queued --note "failed twice (see logs)"; echo "FAIL $k (twice)"; echo "$k" >> "$FAILS"; return 3
}
set -- $LIST; first="$1"; shift
one "$first"; rc=$?
if [ $rc -ne 0 ]; then echo "PREFLIGHT FAILED on $first (rc $rc): nothing else generated"; python3 "$T/images.py" status "$CH"; exit $([ $rc -eq 5 ] && echo 5 || echo 3); fi
if [ $# -gt 0 ]; then
  export -f one killtree; export CH T STOP FAILS
  printf '%s\n' "$@" | xargs -P "$STREAMS" -I{} bash -c 'one "$@"' _ {}
fi
python3 "$T/images.py" status "$CH"
if [ -f "$STOP" ]; then echo "STOPPED ($(cat "$STOP")): fix the provider, then rerun genall.sh"; exit 5; fi
if [ -s "$FAILS" ]; then echo "SOME FAILED: $(tr '\n' ' ' < "$FAILS")"; exit 3; fi
echo "GENALL DONE"
