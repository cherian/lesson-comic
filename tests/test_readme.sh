#!/bin/bash
# README ranges on a SCRATCH school copy.   usage: tests/test_readme.sh <scratch-school-root> <work-dir>
set -u; R="$1"; X="$2"; T="$(cd "$(dirname "$0")/../tools" && pwd)"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
RH="$R/grade-4/reading/robin-hood"; ME="$R/grade-4/history/medieval-europe"; mkdir -p "$X"
if [ ! -f "$RH/unit.json" ] || [ ! -f "$ME/unit.json" ] || ! compgen -G "$RH/ch*/data.js" >/dev/null || ! compgen -G "$ME/ch*/data.js" >/dev/null; then
  echo "SKIP readme tests: Robin Hood or Medieval Europe chapters are missing"; exit 0
fi
for fixture in "$RH/README.md" "$RH/work/readme-sources.md" "$ME/work/readme-sources.md"; do
  [ -f "$fixture" ] || { echo "SKIP readme tests: missing $fixture"; exit 0; }
done
cp "$RH/README.md" "$X/robin-hood.md"
ok "untrimmed Robin Hood README stays byte-identical" 'python3 $T/build-readme.py $RH >/dev/null && cmp -s $X/robin-hood.md $RH/README.md'
history_ranges() {
  python3 - "$ME" <<'PY'
import json,re,sys
from pathlib import Path
u=Path(sys.argv[1]); m=json.loads((u/'unit.json').read_text())
ranges=re.findall(r'^Book pp\. (\d+)-(\d+) \(pdf (\d+)-(\d+)\)', (u/'README.md').read_text(), re.M)
assert len(ranges)==sum((u/c['slug']/'data.js').exists() for c in m['chapters'])>0
for a,b,c,d in ranges:
    assert (int(c),int(d))==(int(a)+6,int(b)+6), (a,b,c,d)
PY
}
python3 - "$ME/unit.json" <<'PY'
import json,sys
p=sys.argv[1]; m=json.load(open(p)); m.pop('trim',None); json.dump(m,open(p,'w'),indent=2)
PY
ok "default trimming prints history PDF pages as Book pages +6" 'python3 $T/build-readme.py $ME >/dev/null && history_ranges'
python3 - "$ME/unit.json" <<'PY'
import json,sys
p=sys.argv[1]; m=json.load(open(p)); m['trim']=True; json.dump(m,open(p,'w'),indent=2)
PY
ok "explicit trimming prints history PDF pages as Book pages +6" 'python3 $T/build-readme.py $ME >/dev/null && history_ranges'
echo "readme tests: $pass passed, $fail failed"; [ $fail = 0 ]
