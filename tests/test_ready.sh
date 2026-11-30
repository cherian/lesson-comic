#!/bin/bash
# ready.py tests on a SCRATCH school copy (fake codex).   usage: tests/test_ready.sh <scratch-school-root>
set -u; R="$1"; D="$(cd "$(dirname "$0")" && pwd)"; T="$D/../tools"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
U="$R/grade-4/reading/robin-hood"; CH="$U/ch05-three-servants"; P4="$U/ch04-little-john-sheriffs-service"; export CODEX_BIN="$D/fake_codex.sh" FAKE_MODE=none
if [ ! -f "$U/unit.json" ] || [ ! -f "$CH/data.js" ] || [ ! -f "$P4/data.js" ]; then
  echo "SKIP ready tests: Robin Hood ch04 or ch05 is missing"; exit 0
fi
for fixture in sr.txt tg.txt keys.json read.txt qa-evidence.json; do
  [ -f "$U/work/ch05/$fixture" ] || { echo "SKIP ready tests: missing $U/work/ch05/$fixture"; exit 0; }
done
[ -f "$U/work/ch04/keys.json" ] || { echo "SKIP ready tests: missing $U/work/ch04/keys.json"; exit 0; }
st() { python3 -c "import json;print([c['status'] for c in json.load(open('$U/unit.json'))['chapters'] if c['n']==5][0])"; }
# Ready must work after a real candidate -> accept run with WebP-only panel art.
python3 - "$CH" "$U/unit.json" <<'PY'
import json, pathlib, re, subprocess, sys
ch = pathlib.Path(sys.argv[1]); path = ch / 'data.js'
lesson = json.loads(re.sub(r'^\s*window\.LESSON\s*=\s*|;\s*$', '', path.read_text().strip()))
for panel in lesson['panels']:
    image = ch / panel['img']
    if image.suffix != '.png': continue
    target = image.with_suffix('.webp')
    subprocess.run(['cwebp', '-quiet', '-q', '80', '-m', '6', str(image), '-o', str(target)], check=True)
    image.unlink(); panel['img'] = target.name
path.write_text('window.LESSON = ' + json.dumps(lesson, ensure_ascii=False, indent=1) + ';\n')
p=sys.argv[2]; u=json.load(open(p)); [c.update(status='todo', cover='03-flee-tonight.webp') for c in u['chapters'] if c['n']==5]; json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)
PY
W="$U/work/ch05"; mkdir -p "$W/candidates"
python3 - "$CH/03-flee-tonight.webp" "$W/candidates/03-flee-tonight.png" <<'PY'
from PIL import Image
import sys
Image.open(sys.argv[1]).save(sys.argv[2])
PY
python3 "$T/images.py" accept "$CH" 03-flee-tonight >/dev/null
ok "candidate accept produces final WebP and PNG master" '[ -f "$CH/03-flee-tonight.webp" ] && [ ! -f "$CH/03-flee-tonight.png" ] && [ -f "$W/masters/03-flee-tonight.png" ]'
python3 $T/build-index.py $R >/dev/null; rm -f $U/work/ch05/review-codex.*; python3 $T/images.py init $CH >/dev/null
ok "refuses without --root" '! python3 $T/ready.py $CH >/dev/null 2>&1'
ok "refuses with no review" '! python3 $T/ready.py $CH --root $R >/dev/null 2>&1 && [ "$(st)" = todo ]'
python3 $T/codex-review.py run $U --chapters 5 >/dev/null
cp $CH/data.js /tmp/r5.bak; python3 - $CH/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',open(p).read().strip())); L['panels'][0]['caption']+=' X'; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
ok "refuses a stale review (content edited)" '! python3 $T/ready.py $CH --root $R >/dev/null 2>&1 && [ "$(st)" = todo ]'
cp /tmp/r5.bak $CH/data.js
cp $P4/data.js /tmp/r4.bak; python3 - $P4/data.js <<'PY'
import sys,re,json
p=sys.argv[1]; L=json.loads(re.sub(r'^window\.LESSON = |;\s*$','',open(p).read().strip())); L['panels'][0]['bubbles'][0]['x']=97; open(p,'w').write('window.LESSON = '+json.dumps(L,ensure_ascii=False,indent=1)+';\n')
PY
sha_u=$(shasum $U/unit.json $CH/index.html $R/index.html $R/grade-4/*/*/index.html | shasum)
python3 $T/ready.py $CH --root $R > /tmp/ready.log 2>&1; rc=$?
ok "downstream failure (previous chapter qa.js) rolls back" '[ $rc != 0 ] && grep -q "ROLLED BACK" /tmp/ready.log && [ "$(st)" = todo ] && [ "$sha_u" = "$(shasum $U/unit.json $CH/index.html $R/index.html $R/grade-4/*/*/index.html | shasum)" ]'
cp /tmp/r4.bak $P4/data.js; python3 $T/build-page.py $P4 >/dev/null
python3 $T/ready.py $CH --root $R > /tmp/ready.log 2>&1; rc=$?
ok "todo -> ready transition" '[ $rc = 0 ] && [ "$(st)" = ready ] && grep -q "READY:" /tmp/ready.log'
ok "ready keeps the WebP cover in the manifest" 'python3 -c '\''import json,sys; assert next(c for c in json.load(open(sys.argv[1]))["chapters"] if c["n"] == 5)["cover"] == "03-flee-tonight.webp"'\'' "$U/unit.json"'
ok "unit page links the new chapter" 'grep -q "ch05-three-servants/index.html" $U/index.html'
ok "previous chapter next-link points here" 'grep -q "ch05-three-servants" $P4/index.html'
echo "ready tests: $pass passed, $fail failed"; [ $fail = 0 ]
