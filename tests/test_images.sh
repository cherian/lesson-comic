#!/bin/bash
# Lane A tests: stub provider, on a SCRATCH copy of a unit (never the live school tree).
# usage: tests/test_images.sh <scratch-school-root>
set -u; R="$1"; T="$(cd "$(dirname "$0")/../tools" && pwd)"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
U="$R/grade-4/reading/robin-hood"; CH="$U/ch05-three-servants"; W="$U/work/ch05"; MV="$R/grade-4/history/medieval-europe/ch05-charlemagne"
export IMAGE_PROVIDER=stub
have_book_fixtures=1
for fixture in "$U/unit.json" "$CH/data.js" "$(dirname "$MV")/unit.json" "$MV/data.js" "$W/scenes.tsv"; do
  if [ ! -f "$fixture" ]; then
    echo "SKIP book image tests: missing $fixture"; have_book_fixtures=0; break
  fi
done
if [ "$have_book_fixtures" = 1 ]; then
# These tests also run against the pre-migration school fixture. Author the test
# chapters with final WebP names, leaving candidate and screenshot names as PNG.
python3 - "$CH" "$MV" <<'PY'
import json, pathlib, re, subprocess, sys
for arg in sys.argv[1:]:
    ch = pathlib.Path(arg)
    path = ch / 'data.js'
    source = re.sub(r'^\s*(?://[^\n]*\n\s*)*window\.LESSON\s*=\s*|;\s*$', '', path.read_text().strip())
    lesson = json.loads(source)
    for panel in lesson['panels']:
        image = ch / panel['img']
        if image.suffix != '.png': continue
        target = image.with_suffix('.webp')
        subprocess.run(['cwebp', '-quiet', '-q', '80', '-m', '6', str(image), '-o', str(target)], check=True)
        image.unlink()
        panel['img'] = target.name
    path.write_text('window.LESSON = ' + json.dumps(lesson, ensure_ascii=False, indent=1) + ';\n')
PY
reset() { mkdir -p "$W/hold"; for s in "$@"; do [ -f "$CH/$s.webp" ] && mv "$CH/$s.webp" "$W/hold/"; done; rm -rf "$W/candidates" "$W/images.json" "$W/picfix.json" "$W/logs/genall."*; mkdir -p "$W/candidates"; }
restore() { mv "$W/hold/"*.webp "$CH/" 2>/dev/null; rm -rf "$W/candidates/"* "$W/images.json"; }
# 1 queue derives from data.js; 3 missing images queued
reset 03-flee-tonight 10-set-forth 20-betrayed
ok "queue = 3 missing WebP panels" '[ "$(python3 $T/images.py queue $CH | wc -l | tr -d " ")" = 3 ]'
# 2 end to end, 3 streams, concurrent completions keep a consistent state
STUB_SLEEP=1 $T/genall.sh $CH --streams 3 >/dev/null 2>&1
ok "3 candidates after genall" '[ "$(ls $W/candidates | wc -l | tr -d " ")" = 3 ]'
ok "state says candidate=3" 'python3 $T/images.py status $CH | grep -q "candidate=3"'
# 3 accept promotes; redo of a PROMOTED image re-queues it and records the fix
master_sha=$(shasum "$W/candidates/03-flee-tonight.png" | cut -d' ' -f1)
python3 $T/images.py accept $CH 03-flee-tonight 10-set-forth 20-betrayed >/dev/null
ok "accepted 3" 'python3 $T/images.py status $CH | grep -q "accepted=37"'
ok "accept preserves the candidate PNG as a master" '[ "$master_sha" = "$(shasum "$W/masters/03-flee-tonight.png" | cut -d" " -f1)" ] && [ ! -e "$W/candidates/03-flee-tonight.png" ]'
ok "accepted art is WebP without a chapter PNG" 'python3 -c '\''from PIL import Image; import sys; assert Image.open(sys.argv[1]).format == "WEBP"'\'' "$CH/03-flee-tonight.webp" && [ ! -e "$CH/03-flee-tonight.png" ]'
python3 $T/images.py sheet $CH --status accepted --out "$W/accepted-sheet.png" >/dev/null
ok "accepted WebP art produces PNG contact sheets" '[ -f "$W/accepted-sheet-1.png" ]'
python3 $T/images.py redo $CH 10-set-forth --fix "NO hats." >/dev/null
ok "redo re-queues a promoted image" '[ "$(python3 $T/images.py queue $CH)" = 10-set-forth ]'
ok "fix lands in the prompt" 'python3 $T/style.py $CH --prompt 10-set-forth | grep -q "NO hats.$"'
# 4 quota stop: preflight fails with exit 5, nothing else generated
restore; reset 03-flee-tonight 10-set-forth 20-betrayed
STUB_FAIL='03-*' $T/genall.sh $CH >/dev/null 2>&1; rc=$?
ok "quota preflight exits 5" '[ $rc = 5 ]'
ok "nothing generated after quota" '[ "$(ls $W/candidates | wc -l | tr -d " ")" = 0 ]'
# 5 quota mid-batch stops the other streams
STUB_FAIL='10-*' STUB_SLEEP=1 $T/genall.sh $CH --streams 1 >/dev/null 2>&1; rc=$?
ok "mid-batch quota exits 5" '[ $rc = 5 ]'
ok "20-betrayed not generated after stop" '[ ! -f $W/candidates/20-betrayed.png ]'
# 6 cancel + restart
rm -f $W/candidates/*; python3 $T/images.py init $CH >/dev/null
( STUB_SLEEP=4 $T/genall.sh $CH --streams 1 >/dev/null 2>&1 & ); sleep 2; $T/genall.sh $CH --cancel >/dev/null; sleep 6
ok "cancel leaves no batch" '[ ! -f $W/logs/genall.pid ] || ! kill -0 $(cut -d" " -f1 $W/logs/genall.pid) 2>/dev/null'
python3 $T/images.py init $CH >/dev/null; $T/genall.sh $CH >/dev/null 2>&1
ok "restart completes the rest" '[ "$(ls $W/candidates | wc -l | tr -d " ")" = 3 ]'
# 7 missing scene = error before any paid call
restore; reset 03-flee-tonight; cp $W/scenes.tsv $W/scenes.bak; grep -v "^03-flee-tonight" $W/scenes.bak > $W/scenes.tsv
$T/genall.sh $CH >/dev/null 2>&1; rc=$?
ok "missing scene exits 2" '[ $rc = 2 ]'; mv $W/scenes.bak $W/scenes.tsv; restore
# 8 SVG/map panels never queued (Medieval Ch5 has a map prompt in scenes.tsv but an SVG in data.js)
python3 $T/images.py init $MV >/dev/null
ok "medieval queues nothing (maps are SVG)" '[ -z "$(python3 $T/images.py queue $MV)" ]'
ok "no svg slug in medieval state" '! grep -q map $R/grade-4/history/medieval-europe/work/ch05/images.json'
# 9 unknown character token is an error
mkdir -p $U/work; echo '{"ROB":"Robin"}' > $U/work/characters.json; printf '99-x\tSee {NOBODY} here.\n' >> $W/scenes.tsv
ok "unknown token fails" '! python3 $T/style.py $CH --prompt 99-x >/dev/null 2>&1'
printf '98-y\tSee {ROB} here.\n' >> $W/scenes.tsv
ok "known token expands" 'python3 $T/style.py $CH --prompt 98-y | grep -q "See Robin here."'
# 10 a failed REDO keeps redo intent (the old promoted picture is not re-accepted)
restore; python3 $T/images.py init $CH >/dev/null; python3 $T/images.py redo $CH 10-set-forth >/dev/null
STUB_ERR='10-*' $T/genall.sh $CH >/dev/null 2>&1; rc=$?
ok "failed redo exits 3 and stays redo" '[ $rc = 3 ] && python3 $T/images.py status $CH | grep -q "redo=1"'
# 11 an interrupted 'generating' entry is requeued when no batch runs
python3 $T/images.py mark $CH 10-set-forth generating >/dev/null
ok "orphaned generating -> redo again" 'python3 $T/images.py status $CH | grep -q "redo=1"'
# 12 partial failure after preflight exits 3; a second concurrent batch exits 4
reset 03-flee-tonight 20-betrayed; STUB_ERR='20-*' $T/genall.sh $CH >/dev/null 2>&1; rc=$?
ok "a failed picture after preflight exits 3" '[ $rc = 3 ]'
reset 03-flee-tonight 20-betrayed; ( STUB_SLEEP=3 $T/genall.sh $CH --streams 1 >/dev/null 2>&1 & ); sleep 1; $T/genall.sh $CH >/dev/null 2>&1; rc=$?
ok "second concurrent batch exits 4" '[ $rc = 4 ]'; sleep 7; restore
sed -i "" -e '/^99-x	/d' -e '/^98-y	/d' $W/scenes.tsv; rm -f $U/work/characters.json $R/grade-4/history/medieval-europe/work/ch05/images.json
fi
# 13 failed encoding leaves the candidate, accepted art and master intact;
# repeated acceptance and deframing never overwrite the previous originals.
python3 - "$T" "$R/webp-lifecycle" <<'PY'
import json, pathlib, subprocess, sys
from PIL import Image, ImageDraw
tools, root = map(pathlib.Path, sys.argv[1:])
ch = root / 'ch01-test'; w = root / 'work' / 'ch01'
ch.mkdir(parents=True); (w / 'candidates').mkdir(parents=True)
(ch / 'data.js').write_text('window.LESSON = ' + json.dumps({'panels': [{'img': '01-art.webp'}]}) + ';\n')
candidate = w / 'candidates' / '01-art.png'; final = ch / '01-art.webp'; master = w / 'masters' / '01-art.png'
def accept(command='accept'):
    return subprocess.run([sys.executable, str(tools / 'images.py'), command, str(ch), '01-art'], capture_output=True, text=True)
Image.new('RGB', (200, 120), (80, 120, 160)).save(candidate)
assert accept().returncode == 0
old_final, old_master = final.read_bytes(), master.read_bytes()
candidate.write_bytes(b'invalid PNG candidate')
assert accept().returncode != 0, 'failed encoding must return failure'
assert candidate.read_bytes() == b'invalid PNG candidate'
assert final.read_bytes() == old_final and master.read_bytes() == old_master
image = Image.new('RGB', (200, 120), 'white'); draw = ImageDraw.Draw(image)
for x in range(8, 192): draw.line((x, 8, x, 111), fill=(30 + x % 120, 60, 120))
image.save(candidate); framed = candidate.read_bytes()
assert accept('deframe').returncode == 0
assert Image.open(final).format == 'WEBP' and Image.open(master).format == 'PNG'
assert master.read_bytes() != framed, 'deframe must keep the cropped PNG master'
archived = [p.read_bytes() for p in (w / 'rejected').iterdir() if p.is_file()]
assert old_final in archived and old_master in archived and framed in archived
assert json.loads((w / 'images.json').read_text())['01-art']['status'] == 'deframed'
PY
rc=$?; ok "encoding failure and deframe preserve all original art" '[ $rc = 0 ]'
echo "images tests: $pass passed, $fail failed"; [ $fail = 0 ]
