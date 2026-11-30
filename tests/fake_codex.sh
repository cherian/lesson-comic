#!/bin/bash
# fake codex for tests: FAKE_MODE = none | findings | malformed | timeout | incomplete
[ "$1" = exec ] || exit 1
case "${FAKE_MODE:-none}" in
  none) printf 'thinking...\nBEGIN_FINDINGS\n[]\nEND_FINDINGS\n' ;;
  findings) printf 'BEGIN_FINDINGS\n[{"severity":"medium","item":"panel 4","problem":"says fought","quote":"defied","page":"p. 2","fix":"use defied"},{"severity":"low","item":"mc-2","problem":"p","quote":"","page":"","fix":"f"}]\nEND_FINDINGS\n' ;;
  malformed) printf 'BEGIN_FINDINGS\n[{"severity": "high", oops]\nEND_FINDINGS\n' ;;
  timeout) sleep 5 ;;
  incomplete) printf 'I could not read the files.\n' ;;
  echo) printf 'BEGIN_FINDINGS\n[{"severity": "high|medium|low", "item": "x", "problem": "p", "fix": "f"}]\nEND_FINDINGS\n' >&2; printf 'partial answer\n' ;;
  badexit) printf 'BEGIN_FINDINGS\n[]\nEND_FINDINGS\n'; exit 1 ;;
  badsev) printf 'BEGIN_FINDINGS\n[{"severity":"high|medium|low","item":"x","problem":"p","fix":"f"}]\nEND_FINDINGS\n' ;;
esac
