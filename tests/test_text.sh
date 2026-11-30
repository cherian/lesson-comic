#!/bin/bash
# Lane C tests on a SCRATCH school copy (+ local fixtures; no live network).   usage: tests/test_text.sh <scratch-school-root> <work-dir>
set -u; R="$1"; X="$2"; T="$(cd "$(dirname "$0")/../tools" && pwd)"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
RD="$R/grade-4/reading"; RH="$RD/robin-hood"; RC="$RD/robinson-crusoe"; mkdir -p "$X"; X=$(cd "$X" && pwd -P)
if [ ! -f "$RH/unit.json" ] || [ ! -f "$RC/unit.json" ] || ! compgen -G "$RH/ch01-*/data.js" >/dev/null || ! compgen -G "$RH/ch02-*/data.js" >/dev/null || ! compgen -G "$RC/ch07-*/data.js" >/dev/null; then
  echo "SKIP text tests: Robin Hood ch01/ch02 or Robinson Crusoe ch07 is missing"; exit 0
fi
for fixture in "$RH/work/ch01/read.txt" "$RH/work/ch01/qa-evidence.json" "$RH/work/ch02/read.txt" "$RH/work/ch02/qa-evidence.json" "$RC/work/ch07/read.txt"; do
  [ -f "$fixture" ] || { echo "SKIP text tests: missing $fixture"; exit 0; }
done
have_zips=1
for u in "$RH" "$RC"; do
  zip=$(python3 -c 'import json,os,sys; print(os.path.join(sys.argv[1],json.load(open(os.path.join(sys.argv[1],"unit.json")))["zip"]))' "$u")
  [ -f "$zip" ] || have_zips=0
done
# read-text + tg-text byte identity (both units)
if [ "$have_zips" = 1 ]; then
for u in robin-hood robinson-crusoe; do rm -rf "$X/b-$u"; mkdir -p "$X/b-$u"; (cd "$RD/$u/work" && find . -name read.txt -o -name sr.txt -o -name tg.txt -o -name tg-vocab.json | cpio -pdm "$X/b-$u" 2>/dev/null); done
[ ! -f "$RH/work/tg-list2.txt" ] || mv "$RH/work/tg-list2.txt" "$X/tg-list2.txt"   # regenerate from the guide
python3 $T/read-text.py $RH >/dev/null && python3 $T/read-text.py $RC >/dev/null && python3 $T/tg-text.py $RH >/dev/null && python3 $T/tg-text.py $RC >/dev/null
d=0; for u in robin-hood robinson-crusoe; do for f in $(cd "$X/b-$u" && find . -type f); do cmp -s "$X/b-$u/$f" "$RD/$u/work/$f" || { d=1; echo "  diff $u $f"; }; done; done
ok "read-text + tg-text byte-identical (both units)" '[ $d = 0 ]'
# List 2 keeps the already reviewed text byte-for-byte. Synthetic parser coverage lives in test_portability.py.
d=0
for n in 01 02 03 04 05 06 07; do cmp -s "$X/b-robin-hood/ch$n/tg.txt" "$RH/work/ch$n/tg.txt" || d=1; done
for n in 08 09 10; do
  sed -n '/^=== VERIFIED TEACHER GUIDE VOCABULARY LIST 2 /,$p' "$RH/work/ch$n/tg.txt" > "$X/list2-$n.txt"
  sed -n '/^=== VERIFIED TEACHER GUIDE VOCABULARY LIST 2 /,$p' "$X/b-robin-hood/ch$n/tg.txt" > "$X/list2-before-$n.txt"
  [ -s "$X/list2-$n.txt" ] && cmp -s "$X/list2-before-$n.txt" "$X/list2-$n.txt" || d=1
done
ok "Robin Hood List 2 matches reviewed text in Ch8-10; Ch1-7 unchanged" '[ $d = 0 ]'
else
  echo "SKIP source extraction and original-guide comparisons: ignored source zips are missing"
fi
# qa-check policy
python3 -c "import json;p='$RH/unit.json';u=json.load(open(p));u['qaEvidence']='required';json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)"
ok "robin hood ch1 passes" 'python3 $T/qa-check.py $RH 1 >/dev/null'
ok "guide questions are not marked as written for this comic" 'python3 $T/qa-check.py $RH 1 >/dev/null && ! grep -q "question written for this comic" $RH/work/ch01/authoring-notes.md'
D1=$(ls -d $RH/ch01-*); cp $D1/data.js $X/rh1-data.js; sed -i '' -E 's/"tgq": *[0-9]+,? *//g' $D1/data.js
ok "questions without tgq are labelled as written for this comic" 'python3 $T/qa-check.py $RH 1 >/dev/null && grep -q "question written for this comic" $RH/work/ch01/authoring-notes.md && grep -q "Q&A questions were written for this comic from the book" $RH/work/ch01/authoring-notes.md'
cp $X/rh1-data.js $D1/data.js; python3 $T/qa-check.py $RH 1 >/dev/null
# authoring notes distinguish guide model answers from samples
python3 - "$RH" "$X" <<'PY'
import json,re,shutil,sys
from pathlib import Path
r,x=map(Path,sys.argv[1:]); m=json.loads((r/'unit.json').read_text()); c=next(c for c in m['chapters'] if c['n']==1)
l=json.loads(re.sub(r'^window\.LESSON\s*=\s*|;\s*$', '', (r/c['slug']/'data.js').read_text().strip()))
l['qa']['items']=l['qa']['items'][:4]
for kind,sources in [('tg', ['tg']*4), ('mixed', ['tg','tg','sample','sample'])]:
    u=x/('qa-notes-'+kind); w=u/'work/ch01'; w.mkdir(parents=True,exist_ok=True); (u/c['slug']).mkdir(exist_ok=True)
    shutil.copyfile(r/'unit.json',u/'unit.json')
    for name in ['read.txt','qa-evidence.json']: shutil.copyfile(r/'work/ch01'/name,w/name)
    for q,src in zip(l['qa']['items'],sources): q['modelSrc']=src
    (u/c['slug']/'data.js').write_text('window.LESSON = '+json.dumps(l)+';\n')
PY
NT="$X/qa-notes-tg/work/ch01/authoring-notes.md"; NM="$X/qa-notes-mixed/work/ch01/authoring-notes.md"
ok "all-TG notes identify guide model answers" 'python3 $T/qa-check.py $X/qa-notes-tg 1 >/dev/null && ! grep -Eq "The guide has no answers|sample answers were written for this comic" $NT && grep -q "Guide model answers, word for word" $NT && grep -q "^## Q&A: the book sentences behind each answer$" $NT && [ "$(grep -c "^| qa-[1-4] (TG model) |" $NT)" = 4 ]'
ok "mixed notes count and label guide answers and samples" 'python3 $T/qa-check.py $X/qa-notes-mixed 1 >/dev/null && ! grep -Eq "The guide has no answers|sample answers were written for this comic" $NM && grep -q "2 Teacher.s Guide model answers" $NM && grep -q "2 sample answers written for this comic" $NM && grep -q "^## Q&A: the book sentences behind each answer$" $NM && [ "$(grep -c "^| qa-[12] (TG model) |" $NM)" = 2 ] && [ "$(grep -c "^| qa-[34] (sample) |" $NM)" = 2 ]'
rm $X/qa-notes-tg/work/ch01/qa-evidence.json
ok "TG notes without evidence do not claim book checks" 'python3 $T/qa-check.py $X/qa-notes-tg 1 >/dev/null && ! grep -q "each is checked against the book sentences" $NT && [ "$(grep -c "^| qa-[1-4] (TG model) |" $NT)" = 4 ]'
mv $RH/work/ch02/qa-evidence.json $X/ev2; ok "missing evidence file fails" '! python3 $T/qa-check.py $RH 2 >/dev/null'; mv $X/ev2 $RH/work/ch02/qa-evidence.json
python3 - $RC/unit.json required <<'PY'
import json,sys; p=sys.argv[1]; u=json.load(open(p)); u['qaEvidence']=sys.argv[2]; json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)
PY
ok "crusoe (mixed tg+sample, no evidence) fails when required" '! python3 $T/qa-check.py $RC 7 >/dev/null'
python3 - $RC/unit.json legacy <<'PY'
import json,sys; p=sys.argv[1]; u=json.load(open(p)); u['qaEvidence']=sys.argv[2]; json.dump(u,open(p,'w'),indent=1,ensure_ascii=False)
PY
ok "crusoe legacy is skipped" 'python3 $T/qa-check.py $RC 7 | grep -q SKIPPED'
# build-readme needs the hand-written sources file
[ -f $RH/work/readme-sources.md ] || printf '## Sources\n\n- test\n' > $RH/work/readme-sources.md; mv $RH/work/readme-sources.md $X/rs; ok "build-readme refuses without readme-sources.md" '! python3 $T/build-readme.py $RH >/dev/null 2>&1'; mv $X/rs $RH/work/readme-sources.md
ok "build-readme writes" 'python3 $T/build-readme.py $RH >/dev/null'
# find-sources against a local server: valid guide, non-PDF, title mismatch, network error
if [ "$have_zips" = 1 ]; then
PORT=$(python3 -c "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1])"); F="$X/fs"; rm -rf "$F"; mkdir -p "$F/srv" "$F/u/source"
cp "$RH/work/.cache/"*tg.pdf "$F/srv/good.pdf" 2>/dev/null || unzip -p "$RH/source/robin-hood.zip" Teacher/RobinHood_TG.pdf > "$F/srv/good.pdf"
echo "<html>not a pdf</html>" > "$F/srv/page.pdf"; unzip -p "$RC/source/robinson-crusoe.zip" "$(python3 -c "import json;print(json.load(open('$RC/unit.json'))['pdfs']['teacher'])")" > "$F/srv/other.pdf"
echo "<a href=\"http://127.0.0.1:$PORT/robin-hood-tg.pdf\">x</a>" > "$F/srv/list.html"; cp "$F/srv/good.pdf" "$F/srv/robin-hood-tg.pdf"
python3 -m http.server $PORT --bind 127.0.0.1 --directory "$F/srv" >/dev/null 2>&1 & SRV=$!; trap 'kill $SRV 2>/dev/null' EXIT; sleep 1
python3 -c "import zipfile; z=zipfile.ZipFile('$F/u/source/u.zip','w'); z.writestr('Reader/r.pdf', b'%PDF-1.4 tiny')"
mk() { echo '{"unit":"Robin Hood","zip":"source/u.zip","pdfs":{"reader":"Reader/r.pdf"},"chapters":[]}' > "$F/u/unit.json"; rm -f "$F/u/sources.json"; }
export FIND_SOURCES_NO_DEFAULTS=1
mk; python3 $T/find-sources.py $F/u --pattern "http://127.0.0.1:$PORT/page.pdf" --pattern "http://127.0.0.1:$PORT/other.pdf" --listing http://127.0.0.1:$PORT/none.html >/dev/null
ok "non-PDF + title mismatch -> not-found-after-search" 'grep -q "not-found-after-search" $F/u/sources.json && grep -q "not a PDF" $F/u/sources.json && grep -q "title mismatch" $F/u/sources.json'
mk; python3 $T/find-sources.py $F/u --pattern 'http://127.0.0.1:9/x.pdf' --listing http://127.0.0.1:9/ >/dev/null; rc=$?
ok "network error -> search-failed (exit 3)" '[ $rc = 3 ] && grep -q "search-failed" $F/u/sources.json'
mk; python3 $T/find-sources.py $F/u --listing http://127.0.0.1:$PORT/list.html >/dev/null
ok "listing link found, validated, installed" 'grep -q "\"state\": \"found\"" $F/u/sources.json && unzip -l $F/u/source/u.zip | grep -q Teacher/Robin_Hood_TG.pdf && grep -q teacherGuide $F/u/unit.json'
echo '<p><a href='"'"'docs/tg.pdf'"'"'>Robin Hood Teacher Guide</a></p>' > "$F/srv/rel.html"; mkdir -p "$F/srv/docs"; cp "$F/srv/good.pdf" "$F/srv/docs/tg.pdf"
mk; python3 $T/find-sources.py $F/u --listing http://127.0.0.1:$PORT/rel.html >/dev/null
ok "relative link + anchor-text match is found" 'grep -q "docs/tg.pdf" $F/u/sources.json && grep -q "\"state\": \"found\"" $F/u/sources.json'
python3 -c "
import http.server,threading,sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s): s.send_response(403); s.end_headers()
    def log_message(s,*a): pass
srv=http.server.HTTPServer(('127.0.0.1',0),H); open('$F/p403','w').write(str(srv.server_port)); srv.serve_forever()" & S403=$!; sleep 1
mk; python3 $T/find-sources.py $F/u --pattern "http://127.0.0.1:$(cat $F/p403)/x.pdf" --listing "http://127.0.0.1:$(cat $F/p403)/" >/dev/null; rc=$?
ok "403 responses -> search-failed, not absence" '[ $rc = 3 ] && grep -q search-failed $F/u/sources.json'; kill $S403 2>/dev/null
kill $SRV 2>/dev/null
ok "refuses a FILL title" '! python3 $T/find-sources.py <(true) 2>/dev/null; echo "{\"unit\":\"FILL: unit title\",\"zip\":\"x\",\"pdfs\":{},\"chapters\":[]}" > $F/u/unit.json; ! python3 $T/find-sources.py $F/u >/dev/null 2>&1'
else
  echo "SKIP guide-download validation fixtures: ignored source zips are missing"
fi
echo "text tests: $pass passed, $fail failed"; [ $fail = 0 ]
