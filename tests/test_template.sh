#!/bin/bash
# Template change tests on a SCRATCH school copy.   usage: tests/test_template.sh <scratch-school-root>
# (a) a panel with no bubbles passes qa.js + study.js and shows no .script; (b) every chapter builds deterministically.
set -u; R="$1"; T="$(cd "$(dirname "$0")/../tools" && pwd)"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
# Every chapter must still build from the current template. Repeat the build with
# identical inputs to catch timestamp/random-state output; source data stays intact.
# Injection behavior is covered by test_security.sh instead of a single text diff.
O=$(mktemp -d); trap 'rm -rf "$O"' EXIT
d=0; n=0
for ch in "$R"/grade-*/*/*/ch*/; do [ -f "$ch/data.js" ] || continue
  python3 - "$T" "$ch" <<'PY'
import pathlib, sys
sys.path.insert(0, sys.argv[1])
from lesson_data import load_lesson
ch = pathlib.Path(sys.argv[2]); lesson = load_lesson(ch)
pins = ch.parent / 'work' / ch.name[:4] / 'maps.pins.json'
if any(panel.get('map') for panel in lesson.get('panels', [])) and not pins.exists():
    print(f'SKIP deterministic build for {ch}: missing {pins}')
    sys.exit(3)
PY
  fixture_rc=$?
  [ "$fixture_rc" != 3 ] || continue
  n=$((n+1))
  [ "$fixture_rc" = 0 ] || { d=1; echo "  invalid chapter data: $ch"; continue; }
  cp "$ch/data.js" "$O/data.bak"
  python3 "$T/build-page.py" "$ch" --name __o.html >/dev/null 2>&1 && python3 "$T/build-page.py" "$ch" --name __t.html >/dev/null 2>&1 || { d=1; echo "  build failed: $ch"; continue; }
  cmp -s "$ch/__o.html" "$ch/__t.html" || { d=1; echo "  nondeterministic build: $ch"; }
  cmp -s "$ch/data.js" "$O/data.bak" || { d=1; echo "  build changed data.js: $ch"; }
  rm -f "$ch/__t.html" "$ch/__o.html"
done
if [ "$n" -gt 0 ]; then
  ok "every chapter builds deterministically without changing its data ($n chapters)" '[ $d = 0 ]'
else
  echo "SKIP deterministic builds: no chapters with build fixtures are available"
fi
# (a) a bubble-less panel not referenced by comicSays
CH=$R/grade-4/reading/robin-hood/ch05-three-servants
if [ -f "$(dirname "$CH")/unit.json" ] && [ -f "$CH/data.js" ]; then
cp $CH/data.js $O/dj.bak
python3 - $CH/data.js $O/n <<'PY2' || { echo "fixture setup failed"; exit 1; }
import sys,re,json
p=sys.argv[1]; L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',open(p).read().strip()))
used={x if isinstance(x,int) else x[0] for x in (L.get('comicSays') or {}).get('panels',[])}
pn=next(p for p in L['panels'] if p['n'] not in used and p['n']>1 and p['bubbles']); pn['bubbles']=[]; open(sys.argv[2],'w').write(str(pn['n']))
open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY2
python3 $T/build-page.py $CH >/dev/null || { echo "rebuild failed"; exit 1; }
PN=$(cat $O/n)
ok "bubble-less panel passes qa.js" 'node $T/qa.js $CH >/dev/null 2>&1'
if [ -f "$(dirname "$CH")/work/ch05/keys.json" ]; then
  ok "bubble-less panel passes study.js" 'node $T/study.js $CH >/dev/null 2>&1'
else
  echo "SKIP bubble-less panel study.js: Robin Hood work/ch05/keys.json is missing"
fi
ok "that panel exists, has no bubbles and no script list at 390px" 'node -e "const {playwright}=require(\"$T/pw.js\");(async()=>{const b=await playwright.chromium.launch();const p=await b.newPage({viewport:{width:390,height:800}});await p.goto(\"file://$CH/index.html\");const r=await p.evaluate(()=>{const s=document.querySelector(\"#p$PN\");return s?[s.querySelectorAll(\".script\").length,s.querySelectorAll(\".bub\").length]:null});await b.close();process.exit(r&&r[0]===0&&r[1]===0?0:1)})()"'
cp $O/dj.bak $CH/data.js; python3 $T/build-page.py $CH >/dev/null
else
  echo "SKIP bubble-less panel tests: Robin Hood ch05 is missing"
fi
echo "template tests: $pass passed, $fail failed"; [ $fail = 0 ]
