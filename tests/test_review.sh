#!/bin/bash
# Lane B tests with a fake codex, on a SCRATCH unit copy.   usage: tests/test_review.sh <scratch-school-root>
set -u; R="$1"; D="$(cd "$(dirname "$0")" && pwd)"; T="$D/../tools"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
U="$R/grade-4/reading/robin-hood"; CH="$U/ch05-three-servants"; W="$U/work/ch05"; export CODEX_BIN="$D/fake_codex.sh"
for fixture in "$U/unit.json" "$CH/data.js" "$W/read.txt"; do
  [ -f "$fixture" ] || { echo "SKIP review tests: missing $fixture"; exit 0; }
done
rm -f $W/review-codex.*
FAKE_MODE=none python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "clean review passes check" 'python3 $T/codex-review.py check $CH >/dev/null'
cp $CH/data.js $CH/data.bak
python3 - $CH/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; s=open(p).read(); L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',s.strip()))
L['panels'][0]['bubbles'][0]['x']=11; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
ok "bubble move keeps review current" 'python3 $T/codex-review.py check $CH >/dev/null'
python3 - $CH/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; s=open(p).read(); L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',s.strip()))
L['panels'][0]['caption']+=' X'; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
ok "content edit makes review stale" '! python3 $T/codex-review.py check $CH >/dev/null'
cp $CH/data.bak $CH/data.js; echo " " >> $W/read.txt
ok "source (read.txt) edit makes review stale" '! python3 $T/codex-review.py check $CH >/dev/null'
sed -i '' '$ d' $W/read.txt
FAKE_MODE=findings python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "open medium finding fails check" '! python3 $T/codex-review.py check $CH >/dev/null'
python3 $T/codex-review.py resolve $CH F1 rejected --reason "book p. 2 says fought too" >/dev/null
ok "rejecting it passes (low stays)" 'python3 $T/codex-review.py check $CH >/dev/null'
FAKE_MODE=none python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "rejected finding carried into the next review" 'grep -q "\"rejected\"" $W/review-codex.json'
FAKE_MODE=malformed python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "malformed output = incomplete" '! python3 $T/codex-review.py check $CH >/dev/null && grep -q "\"complete\": false" $W/review-codex.json'
ok "malformed retried once" '[ $(grep -c "===== attempt" $W/review-codex.log) -ge 2 ]'
FAKE_MODE=incomplete python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "no findings block = incomplete" '! python3 $T/codex-review.py check $CH >/dev/null'
CODEX_REVIEW_TIMEOUT=1 FAKE_MODE=timeout python3 $T/codex-review.py run $U --chapters 5 >/dev/null
ok "timeout = incomplete" 'grep -q "timeout after 1s" $W/review-codex.log && ! python3 $T/codex-review.py check $CH >/dev/null'
for m in echo badexit badsev; do FAKE_MODE=$m python3 $T/codex-review.py run $U --chapters 5 >/dev/null; ok "$m = incomplete (not a pass)" '! python3 $T/codex-review.py check $CH >/dev/null'; done
FAKE_MODE=none python3 $T/codex-review.py run $U --chapters 5 >/dev/null; echo '{}' > $W/maps.pins.json
ok "maps.pins.json change makes review stale" '! python3 $T/codex-review.py check $CH >/dev/null'; rm -f $W/maps.pins.json
FAKE_MODE=none python3 $T/codex-review.py run $U --unit >/dev/null
ok "unit review + check" 'python3 $T/codex-review.py check --unit $U >/dev/null'
rm -f $CH/data.bak $W/review-codex.* $U/work/review-unit.*
echo "review tests: $pass passed, $fail failed"; [ $fail = 0 ]
