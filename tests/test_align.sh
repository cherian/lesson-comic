#!/bin/bash
# align.py allowlist tests. usage: tests/test_align.sh <scratch-school-root> <dir-with-ORIGINAL-tools>
set -u; R="$1"; O="$2"; T="$(cd "$(dirname "$0")/../tools" && pwd)"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
X=$(mktemp -d); trap 'rm -rf "$X"' EXIT
d=0; n=0
for ch in $R/grade-*/*/*/ch*/; do [ -f $ch/data.js ] || continue; w=$(dirname $ch)/work/$(basename $ch | cut -c1-4)
  if [ ! -f "$w/sr.txt" ] || [ ! -f "$w/tg.txt" ]; then
    echo "SKIP alignment comparison for $ch: sr.txt or tg.txt is missing from $w"; continue
  fi
  n=$((n+1))
  python3 $O/align.py $ch >/dev/null 2>&1; a=$?
  if [ $a = 0 ]; then
    [ -f "$w/review.txt" ] && cp "$w/review.txt" "$X/rv-old.txt" || { d=1; echo "  baseline succeeded without review: $ch"; }
  fi
  python3 $T/align.py $ch >/dev/null 2>&1; b=$?
  { [ $a = $b ] && { [ $a != 0 ] || cmp -s "$X/rv-old.txt" "$w/review.txt"; }; } || { d=1; echo "  differs: $ch (baseline=$a current=$b)"; }; done
if [ "$n" -gt 0 ]; then
  ok "unopted units: same exit + byte-identical successful review.txt ($n chapters)" '[ $d = 0 ]'
else
  echo "SKIP alignment comparison: no chapters with authoring fixtures are available"
fi
U=$R/grade-4/reading/robin-hood; CH=$U/ch05-three-servants
have_allowlist_fixtures=1
for fixture in "$U/unit.json" "$CH/data.js" "$U/work/ch05/sr.txt" "$U/work/ch05/tg.txt" "$U/work/ch05/keys.json"; do
  if [ ! -f "$fixture" ]; then
    echo "SKIP alignment allowlist tests: missing $fixture"; have_allowlist_fixtures=0; break
  fi
done
if [ "$have_allowlist_fixtures" = 1 ]; then
cp $CH/data.js "$X/dj.bak"; cp $U/unit.json "$X/uj.bak"
python3 - $CH/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',open(p).read().strip()))
L['qa']['items'][0]['model']+=' Maybe they worked together that night.'; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
python3 -c "import json;p='$U/unit.json';u=json.load(open(p));u.pop('alignCommonWords',None);json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)"   # the fixture unit may be opted in
ok "unopted: common words fail" '! python3 $T/align.py $CH >/dev/null 2>&1'
python3 -c "import json;p='$U/unit.json';u=json.load(open(p));u['alignCommonWords']=True;json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)"
ok "opted in: common words pass" 'python3 $T/align.py $CH >/dev/null 2>&1'
python3 - $CH/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',open(p).read().strip()))
L['qa']['items'][0]['model']+=' There was a famine.'; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
ok "opted in: famine still fails (no prefix match from family)" 'python3 $T/align.py $CH 2>&1 | grep -q famine'
cp "$X/dj.bak" $CH/data.js; cp "$X/uj.bak" $U/unit.json; python3 $T/align.py $CH >/dev/null
fi
echo "align tests: $pass passed, $fail failed"; [ $fail = 0 ]
