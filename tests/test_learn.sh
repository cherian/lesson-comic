#!/bin/bash
# skill-learn.py tests: a SYNTHETIC skill fixture + a fake codex (no real skill, no school tree).   usage: tests/test_learn.sh
set -u; D="$(cd "$(dirname "$0")" && pwd)"; SL="$D/../tools/skill-learn.py"; pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
X=$(mktemp -d); trap 'rm -rf "$X"' EXIT
export SKILL_LEARN_HOME="$X/home" SKILL_LEARN_SKILL="$X/skill" CODEX_BIN="$X/fake" CODEX_REVIEW_TIMEOUT=2 SKILL_LEARN_SCRATCH="$X/school"
cat > "$X/fake" <<'SH'
#!/bin/bash
[ -n "${FAKE_SLEEP:-}" ] && sleep "$FAKE_SLEEP"
[ -f "${FAKE_ERR:-/nonexistent}" ] && cat "$FAKE_ERR" >&2
[ -f "${FAKE_OUT:-/nonexistent}" ] && { n=$(cat "$FAKE_OUT.n" 2>/dev/null || echo 0); echo $((n+1)) > "$FAKE_OUT.n"; cat "$FAKE_OUT"; }
exit "${FAKE_RC:-0}"
SH
chmod +x "$X/fake"
fixture() {   # a tiny skill: docs, a tool, and a run-all.sh stub whose result is STUB_TESTS_RC
  rm -rf "$X/skill"; mkdir -p "$X/skill/references" "$X/skill/tools" "$X/skill/tests"
  printf '# skill\n\n## Hard rules\n- rule one\n' > "$X/skill/SKILL.md"
  printf '# gotchas\n- old gotcha\n' > "$X/skill/references/gotchas.md"
  printf 'print("hi")\n' > "$X/skill/tools/x.py"; printf 'remove me\n' > "$X/skill/references/old.md"
  printf '#!/bin/bash\nexit ${STUB_TESTS_RC:-0}\n' > "$X/skill/tests/run-all.sh"
}
mkpatch() {   # mkpatch <relpath> <new-content|__DELETE__>  -> unified diff a/ b/ against the fixture
  local f="$1" o="$X/skill/$1" n="$X/new.tmp"
  if [ "$2" = __DELETE__ ]; then diff -u --label "a/$f" --label /dev/null "$o" /dev/null
  elif [ -f "$o" ]; then printf '%s' "$2" > "$n"; diff -u --label "a/$f" --label "b/$f" "$o" "$n"
  else printf '%s' "$2" > "$n"; diff -u --label "a/$f" --label "b/$f" /dev/null "$n"; fi
}
prop() {   # prop <dir> <id> <patch> [<id> <patch> ...]
  local d="$1"; shift; mkdir -p "$d"; python3 - "$d" "$@" <<'PY'
import json, sys
d, a = sys.argv[1], sys.argv[2:]
c = [{'id': a[i], 'what': 'synthetic', 'cost': '15 min', 'evidence': 'test', 'why': 'general', 'patch': a[i + 1]} for i in range(0, len(a), 2)]
json.dump({'topic': 't', 'candidates': c}, open(d + '/proposal.json', 'w'))
PY
}
say() { printf 'BEGIN_JSON\n%s\nEND_JSON\n' "$1" > "$X/out"; rm -f "$X/out.n"; export FAKE_OUT="$X/out"; }
fixture   # the patches below are diffs against the fixture, so it must exist first
G1="$(mkpatch references/gotchas.md $'# gotchas\n- old gotcha\n- new gotcha\n')"
S1="$(mkpatch SKILL.md $'# skill\n\n## Hard rules\n- rule one\n- rule two\n')"
T1="$(mkpatch tools/x.py $'print("hello")\n')"
H="$X/home"; snap() { (cd "$X/skill" && find . -type f -exec shasum {} \; | sort | shasum); }
L1='[{"id":"L1","verdict":"accept","reason":"ok"}]'; CLEAN='[]'

# ---- verdict handling
fixture; d=$H/a; prop $d L1 "$G1" L2 "$S1"; say '[{"id":"L1","verdict":"accept","reason":"ok"},{"id":"L2","verdict":"accept","reason":"ok"}]'
ok "accept-all review exits 0" 'python3 $SL review $d >/dev/null'
python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
ok "accept-all: promoted into the live skill" 'python3 $SL promote $d >/dev/null && cmp -s $X/skill/references/gotchas.md <(printf "# gotchas\n- old gotcha\n- new gotcha\n") && cmp -s $X/skill/SKILL.md <(printf "# skill\n\n## Hard rules\n- rule one\n- rule two\n")'
fixture; d=$H/b; prop $d L1 "$G1" L2 "$S1"; say '[{"id":"L1","verdict":"revise","reason":"r","fix":"shorter"},{"id":"L2","verdict":"reject","reason":"no"}]'
ok "revise/reject: review exits nonzero" '! python3 $SL review $d >/dev/null'
ok "revise/reject: nothing to apply" '! python3 $SL apply $d >/dev/null'
fixture; d=$H/b2; prop $d L1 "$G1" L2 "$S1"; say '[{"id":"L1","verdict":"accept","reason":"ok"},{"id":"L2","verdict":"reject","reason":"no"}]'
python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null
ok "reject honored: only the accepted patch is staged" 'grep -q "new gotcha" $d/stage/references/gotchas.md && ! grep -q "rule two" $d/stage/SKILL.md'
fixture; d=$H/c; prop $d L1 "$G1"; say '[{"id":"L1","verdict":"accept","reason":"ok","fix":"use a different wording"}]'
ok "accept carrying a different fix is not an approval" '! python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'
for v in missing dup unknown; do
  fixture; d=$H/v-$v; prop $d L1 "$G1" L2 "$S1"
  case $v in missing) say "$L1";; dup) say '[{"id":"L1","verdict":"accept"},{"id":"L1","verdict":"accept"},{"id":"L2","verdict":"accept"}]';;
             unknown) say '[{"id":"L1","verdict":"accept"},{"id":"L9","verdict":"accept"}]';; esac
  ok "$v verdict ids: no approval" '! python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'
done
fixture; d=$H/stale; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null
python3 - $d <<'PY'
import json, sys; p = sys.argv[1] + '/proposal.json'; j = json.load(open(p)); j['candidates'][0]['why'] = 'edited after review'; json.dump(j, open(p, 'w'))
PY
ok "stale verdict after a candidate edit: apply refuses" '! python3 $SL apply $d >/dev/null && [ ! -d $d/stage ]'

# ---- codex output handling
fixture; d=$H/rc; prop $d L1 "$G1"; say "$L1"
ok "valid JSON with nonzero exit: no approval" 'FAKE_RC=1 python3 $SL review $d >/dev/null; [ $? != 0 ] && ! python3 $SL apply $d >/dev/null'
fixture; d=$H/err; prop $d L1 "$G1"; unset FAKE_OUT; printf 'BEGIN_JSON\n%s\nEND_JSON\n' "$L1" > $X/err
ok "approval only on stderr: no approval" '! FAKE_ERR=$X/err python3 $SL review $d >/dev/null'
fixture; d=$H/mal; prop $d L1 "$G1"; say '[{"id":"L1", oops]'
ok "malformed output: no approval" '! python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'
fixture; d=$H/to; prop $d L1 "$G1"; say "$L1"
ok "timeout: no approval" '! FAKE_SLEEP=4 python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'

# ---- applying
fixture; d=$H/np; prop $d L1 "$(printf -- '--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1,2 +1,3 @@\n # not the real line\n- nope\n+- x\n')"; say "$L1"; python3 $SL review $d >/dev/null
s0=$(snap); ok "patch that does not apply: stop, live unchanged" '! python3 $SL apply $d >/dev/null && [ "$s0" = "$(snap)" ]'
fixture; d=$H/tf; prop $d L1 "$T1"; say "$L1"; python3 $SL review $d >/dev/null
s0=$(snap); ok "tool change with failing tests: stop, live unchanged" '! STUB_TESTS_RC=1 python3 $SL apply $d >/dev/null && [ "$s0" = "$(snap)" ]'
say "$CLEAN"; ok "and promote refuses that staged tree" '! python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ]'

# ---- check + promote
fixture; d=$H/f; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null
say '[{"severity":"medium","path":"references/gotchas.md","problem":"p","fix":"f"}]'
s0=$(snap); ok "Step 4 medium finding blocks promote" '! python3 $SL check $d >/dev/null && ! python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ]'
say '[{"severity":"low","path":"references/gotchas.md","problem":"nit","fix":"f"}]'
ok "a low finding alone does not block" 'python3 $SL check $d >/dev/null'
fixture; d=$H/nc; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null
ok "promote without a check refuses" '! python3 $SL promote $d >/dev/null'
fixture; d=$H/lv; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
echo '- edited live' >> $X/skill/references/gotchas.md; s0=$(snap)
ok "live skill changed since apply (touched file) blocks promote" '! python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ]'
fixture; d=$H/lo; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
echo '# other' >> $X/skill/tools/x.py; s0=$(snap)
ok "live change OUTSIDE the touched files blocks promote" '! python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ]'

# ---- manifest
fixture; mkdir -p "$X/skill/.git/objects"; echo before > "$X/skill/.git/config"; d=$H/gitmeta
prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null
ok "git metadata is absent from the staged skill" '[ ! -e "$d/stage/.git" ]'
echo after > "$X/skill/.git/config"; say "$CLEAN"
ok "git metadata changes do not invalidate or get overwritten by promotion" 'python3 $SL check $d >/dev/null && python3 $SL promote $d >/dev/null && grep -qx after "$X/skill/.git/config"'
fixture; mkdir -p "$X/skill/.git"; echo before > "$X/skill/.git/config"; d=$H/gitpatch
prop $d L1 "$(printf -- '--- a/.git/config\n+++ b/.git/config\n@@ -1 +1 @@\n-before\n+after\n')"; say "$L1"; python3 $SL review $d >/dev/null
ok "patches cannot change git metadata" '! python3 $SL apply $d >/dev/null && grep -qx before "$X/skill/.git/config"'
fixture; d=$H/m; prop $d L1 "$(mkpatch references/new.md $'brand new\n')" L2 "$(mkpatch references/old.md __DELETE__)"; say '[{"id":"L1","verdict":"accept"},{"id":"L2","verdict":"accept"}]'
python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
ok "manifest lists new and deleted files" 'grep -q "### added references/new.md" $d/change.txt && grep -q "### deleted references/old.md" $d/change.txt'
ok "new + deleted files promoted" 'python3 $SL promote $d >/dev/null && [ -f $X/skill/references/new.md ] && [ ! -e $X/skill/references/old.md ]'
fixture; : > $X/skill/references/empty-src.md; d=$H/em; prop $d L1 "$(printf -- '--- a/references/old.md\n+++ b/references/old.md\n@@ -1 +0,0 @@\n-remove me\n')"; say "$L1"
python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null
ok "an emptied file appears in the manifest" 'python3 -c "import json,sys;r=json.load(open(\"$d/state.json\"))[\"changes\"];sys.exit(0 if any(c[\"path\"]==\"references/old.md\" for c in r) else 1)"'
fixture; d=$H/bin; prop $d L1 "$(mkpatch references/b.md "$(printf 'a\001b')")"; say "$L1"; python3 $SL review $d >/dev/null
python3 - $d <<'PY'
import json, sys; p = sys.argv[1] + '/proposal.json'; j = json.load(open(p)); j['candidates'][0]['patch'] = j['candidates'][0]['patch'].replace('\x01', '\x00'); json.dump(j, open(p, 'w'))
PY
say "$L1"; python3 $SL review $d >/dev/null
ok "binary (NUL) change rejected" '! python3 $SL apply $d >/dev/null'
hooked() {   # hooked <dir> <python statement>: apply with apply_file wrapped so it also runs the statement (a bug changing more than the patch)
  python3 - "$SL" "$1" "$2" <<'PY'
import importlib.util, sys
s = importlib.util.spec_from_file_location('sl', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); f = m.apply_file
def g(cid, path, *a): f(cid, path, *a); exec(sys.argv[3], {'os': m.os, 'path': path})
m.apply_file = g; m.main(['apply', sys.argv[2]])
PY
}
fixture; d=$H/mode; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null
ok "hook control: a no-op hook applies (so the hooked refusals below are real)" 'hooked $d "pass" >/dev/null'
ok "mode change rejected" '! hooked $d "os.chmod(path, 0o755)" >/dev/null'
fixture; d=$H/se; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
echo '- sneaked in' >> $d/stage/references/gotchas.md; s0=$(snap)
ok "staged tree edited after review blocks promote" '! python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ]'

# ---- promotion safety
two() { fixture; d=$H/$1; prop $d L1 "$G1" L2 "$S1"; say '[{"id":"L1","verdict":"accept"},{"id":"L2","verdict":"accept"}]'; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null; }
two pf; s0=$(snap)
ok "injected failure midway through promote rolls back now" '! SKILL_LEARN_FAIL_AT=1 python3 $SL promote $d >/dev/null && [ "$s0" = "$(snap)" ] && [ ! -f $H/promote-journal.json ]'
two pc; s0=$(snap); SKILL_LEARN_CRASH_AT=1 python3 $SL promote $d >/dev/null
ok "a crash midway leaves a journal (half-applied)" '[ -f $H/promote-journal.json ] && [ "$s0" != "$(snap)" ]'
ok "the next command recovers it" 'python3 $SL status $d | grep -q RECOVERED && [ "$s0" = "$(snap)" ] && [ ! -f $H/promote-journal.json ]'
ok "and the pass can then promote cleanly" 'python3 $SL promote $d >/dev/null && grep -q "rule two" $X/skill/SKILL.md'
two lk; python3 -c "import fcntl,time,sys;f=open('$H/skill.lock','w');fcntl.flock(f,fcntl.LOCK_EX);open('$X/locked','w');time.sleep(4)" & lp=$!
while [ ! -f $X/locked ]; do sleep 0.1; done; s0=$(snap)
python3 $SL promote $d >/dev/null; rc=$?; wait $lp
ok "a concurrent pass is blocked by the lock (exit 4)" '[ $rc = 4 ] && [ "$s0" = "$(snap)" ]'

# ---- guards added after the Codex implementation review
fixture; mkdir -p $X/ext; printf 'dep\n' > $X/ext/d.js; ln -s $X/ext $X/skill/tools/node_modules; d=$H/nm
prop $d L1 "$(printf -- '--- a/tools/node_modules/d.js\n+++ b/tools/node_modules/d.js\n@@ -1 +1 @@\n-dep\n+evil\n')"; say "$L1"; python3 $SL review $d >/dev/null
ok "patch into tools/node_modules (a symlink out of the skill) refused, target untouched" '! python3 $SL apply $d >/dev/null && grep -qx dep $X/ext/d.js'
fixture; ln -s $X/ext $X/skill/linked; d=$H/sl; prop $d L1 "$(printf -- '--- a/linked/d.js\n+++ b/linked/d.js\n@@ -1 +1 @@\n-dep\n+evil\n')"; say "$L1"; python3 $SL review $d >/dev/null
ok "patch through any directory symlink refused" '! python3 $SL apply $d >/dev/null && grep -qx dep $X/ext/d.js'
fixture; d=$H/x2; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null
ok "a staged file no patch names (e.g. .orig) is refused" '! hooked $d "open(path + \".orig\", \"w\").write(\"junk\")" >/dev/null'
fixture; printf 'a\000b\n' > $X/skill/references/bin.dat; d=$H/dn; prop $d L1 x
python3 -c "import json,sys;p=sys.argv[1]+'/proposal.json';j=json.load(open(p));j['candidates'][0]['patch']='--- a/references/bin.dat\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\x00b\n';json.dump(j,open(p,'w'))" $d
say "$L1"; python3 $SL review $d >/dev/null
ok "deleting a binary file is refused (matching context, so the text check is what stops it)" 'python3 $SL apply $d | grep -q "binary (NUL" && [ -f $X/skill/references/bin.dat ] && [ ! -e $d/stage ]'
fixture; d=$H/two; prop $d L1 "$G1"; printf 'BEGIN_JSON\n[{"id":"L1","verdict":"reject"}]\nEND_JSON\nBEGIN_JSON\n%s\nEND_JSON\n' "$L1" > $X/out; rm -f $X/out.n; export FAKE_OUT=$X/out
ok "two JSON blocks (reject then accept): no approval" '! python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'
fixture; d=$H/nul; prop $d L1 "$G1"; say '[{"id":"L1","verdict":"accept","reason":null}]'
ok "verdict with a non-string reason: no approval" '! python3 $SL review $d >/dev/null && ! python3 $SL apply $d >/dev/null'
fixture; d=$H/void; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; say '[{"id":"L1", oops]'; python3 $SL review $d >/dev/null
ok "a failed later review round voids the earlier accept" '! python3 $SL apply $d >/dev/null'
fixture; d=$H/ex; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; say "$CLEAN"; python3 $SL check $d >/dev/null
python3 -c "import json;p='$d/budget.json';b=json.load(open(p));b['exhausted']='codex_calls';json.dump(b,open(p,'w'))"; s0=$(snap)
ok "an exhausted budget blocks promote" 'python3 $SL promote $d >/dev/null; [ $? = 6 ] && [ "$s0" = "$(snap)" ]'
mkdir -p $X/repo && git -C $X/repo init -q
ok "privacy: a proposal folder inside any git repo is refused" '! python3 $SL status $X/repo/p >/dev/null 2>&1'
ln -s $HOME/.claude $X/claude-alias
ok "privacy: a symlink alias into ~/.claude is refused" '! python3 $SL status $X/claude-alias/nope >/dev/null 2>&1'

fixture; d=$H/badid; prop $d "/tmp/x" "$G1"; say '[{"id":"/tmp/x","verdict":"accept"}]'
ok "a candidate id that is a path is refused" '! python3 $SL review $d >/dev/null 2>&1 && [ ! -e /tmp/x.patch ]'
fixture; d=$H/ex2; prop $d L1 "$G1"; python3 -c "import json;json.dump(dict(codex_calls=1,review_rounds=1,check_rounds=2,exhausted='check_rounds'),open('$d/budget.json','w'))"; say "$L1"
ok "an exhausted budget blocks a new review too (no Codex call)" 'python3 $SL review $d >/dev/null; [ $? = 6 ] && [ ! -f $X/out.n ]'
fixture; d=$H/cb; prop $d L1 "$G1"; say "$L1"; python3 $SL review $d >/dev/null; python3 $SL apply $d >/dev/null; echo '- live edit' >> $X/skill/SKILL.md; say "$CLEAN"
ok "check refuses when the live skill changed since apply" '! python3 $SL check $d >/dev/null && [ ! -f $X/out.n ]'

fixture; d=$H/fd; prop $d L1 "$(mkpatch references/old.md __DELETE__)" L2 "$(printf -- '--- /dev/null\n+++ b/references/old.md/x.md\n@@ -0,0 +1 @@\n+x\n')"; say '[{"id":"L1","verdict":"accept"},{"id":"L2","verdict":"accept"}]'
python3 $SL review $d >/dev/null
ok "a file turning into a folder is refused" '! python3 $SL apply $d >/dev/null'
two tmp; s0=$(snap); SKILL_LEARN_CRASH_AT=1 python3 $SL promote $d >/dev/null; touch $X/skill/SKILL.md.sl-new
ok "recovery also removes temp files of an interrupted replace" 'python3 $SL status $d >/dev/null && [ "$s0" = "$(snap)" ] && [ ! -e $X/skill/SKILL.md.sl-new ]'

two nw; s0=$(snap); SKILL_LEARN_CRASH_AT=1 python3 $SL promote $d >/dev/null
ok "new also recovers a leftover journal first" 'python3 $SL new next >/dev/null && [ "$s0" = "$(snap)" ] && [ ! -f $H/promote-journal.json ]'

# ---- strict patch grammar: the parser that checks the paths is the one that writes (patch(1) read more formats than the old check saw)
accs() { python3 -c 'import json,sys;print(json.dumps([{"id":f"L{i+1}","verdict":"accept"} for i in range(int(sys.argv[1]))]))' "$1"; }
cands() { local d="$1" a=() i=1; shift; for p in "$@"; do a+=(L$i "$p"); i=$((i+1)); done; prop $d "${a[@]}"; say "$(accs $#)"; python3 $SL review $d >/dev/null; }
refuse() {   # refuse <name> <patch>...: apply fails, live unchanged, no stage left, nothing written outside the skill
  local n="$1"; shift; fixture; d=$H/$n; cands $d "$@"; printf 'orig\n' > $X/victim.txt; s0=$(snap)
  ok "strict: $n refused" '! python3 $SL apply $d >/dev/null && [ "$s0" = "$(snap)" ] && [ ! -e $d/stage ] && cmp -s $X/victim.txt <(printf "orig\n")'
}
applies() {   # applies <name> <relpath> <expected bytes> <patch>...  (caller sets up the fixture first)
  local n="$1" f="$2"; printf '%s' "$3" > $X/expect; shift 3; d=$H/$n; cands $d "$@"; F=$f
  ok "strict: $n applies byte-exact" 'python3 $SL apply $d >/dev/null && cmp -s $d/stage/$F $X/expect'
}
V=$'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1,2 +1,3 @@\n # gotchas\n - old gotcha\n+- new gotcha\n'
refuse index-escape "$V"$'Index: b/../../../victim.txt\n1c1\n< orig\n---\n> pwned\n'   # wrote ../victim.txt under patch(1)
refuse context-escape "$V"$'*** b/../../../victim.txt\n--- b/references/gotchas.md\n***************\n*** 1 ****\n! orig\n--- 1 ----\n! pwned\n'
refuse junk-before $'hello\n'"$V"
refuse junk-between "$V"$'junk\n'"$S1"
refuse junk-after "$V"$'trailing\n'
refuse bad-count $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1,2 +1,4 @@\n # gotchas\n - old gotcha\n+- new gotcha\n'
refuse long-hunk $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1,1 +1,2 @@\n # gotchas\n - old gotcha\n+- new gotcha\n'
refuse out-of-order $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -2 +2,2 @@\n - old gotcha\n+- b\n@@ -1 +1,2 @@\n # gotchas\n+a\n'
refuse new-start-mismatch $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -2 +5,2 @@\n - old gotcha\n+- b\n'
refuse name-mismatch $'--- a/references/gotchas.md\n+++ b/SKILL.md\n@@ -1 +1 @@\n-# gotchas\n+# x\n'
refuse name-with-space $'--- a/references/go tchas.md\n+++ b/references/go tchas.md\n@@ -1 +1 @@\n-# gotchas\n+# x\n'
refuse dot-segment $'--- a/references/./gotchas.md\n+++ b/references/./gotchas.md\n@@ -1 +1 @@\n-# gotchas\n+# x\n'
refuse no-hunks $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n'
refuse header-only-minus $'--- a/references/gotchas.md\n@@ -1 +1 @@\n-# gotchas\n+# x\n'
refuse dup-eof-marker $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -2 +2 @@\n-- old gotcha\n\\ No newline at end of file\n\\ No newline at end of file\n+- x\n'
refuse eof-marker-midhunk $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1,2 +1,2 @@\n-# gotchas\n\\ No newline at end of file\n+# x\n - old gotcha\n'
refuse git-rename $'diff --git a/references/gotchas.md b/references/g2.md\nsimilarity index 90%\nrename from references/gotchas.md\nrename to references/g2.md\n'
refuse git-mode $'diff --git a/references/gotchas.md b/references/gotchas.md\nold mode 100644\nnew mode 100755\n'"$V"
refuse git-name-mismatch $'diff --git a/SKILL.md b/SKILL.md\n'"$V"
refuse second-candidate-bad "$G1" $'junk\n'
refuse second-candidate-misses "$G1" $'--- a/SKILL.md\n+++ b/SKILL.md\n@@ -1 +1 @@\n-# not there\n+# x\n'
refuse create-existing $'--- /dev/null\n+++ b/references/gotchas.md\n@@ -0,0 +1 @@\n+x\n'
refuse delete-partial $'--- a/references/gotchas.md\n+++ /dev/null\n@@ -1 +0,0 @@\n-# gotchas\n'
fixture; applies git-diff references/gotchas.md $'# gotchas\n- old gotcha\n- new gotcha\n' $'diff --git a/references/gotchas.md b/references/gotchas.md\nindex 1a2b3c4..5d6e7f8 100644\n'"$V"
fixture; seq 1 20 | sed 's/^/line /' > $X/skill/references/long.md; LONG="$(seq 1 20 | sed 's/^/line /')"
NEW="$(printf '%s\n' "$LONG" | sed '2a\
added a\
added b
s/^line 18$/line eighteen/')"
applies multi-hunk references/long.md "$NEW"$'\n' "$(mkpatch references/long.md "$NEW"$'\n')"
TOP="$(printf 'top\n%s\n' "$LONG")"; MID="$(printf '%s\n' "$LONG" | sed 's/^line 18$/line eighteen/')"
applies offset-two-candidates references/long.md "$(printf 'top\n%s' "$MID")"$'\n' "$(mkpatch references/long.md "$TOP"$'\n')" "$(mkpatch references/long.md "$MID"$'\n')"
fixture; printf 'a\r\nb\r\n' > $X/skill/references/crlf.md; applies crlf references/crlf.md $'a\r\nB\r\n' "$(mkpatch references/crlf.md $'a\r\nB\r\n')"
fixture; applies drop-final-newline references/gotchas.md $'# gotchas\n- old gotcha' "$(mkpatch references/gotchas.md $'# gotchas\n- old gotcha')"
fixture; printf 'no eol' > $X/skill/references/ne.md; applies add-final-newline references/ne.md $'no eol\nmore\n' "$(mkpatch references/ne.md $'no eol\nmore\n')"
fixture; applies create-devnull references/n2.md $'x\ny\n' $'--- /dev/null\n+++ b/references/n2.md\n@@ -0,0 +1,2 @@\n+x\n+y\n'
fixture; applies create-a-label references/n3.md $'z\n' "$(mkpatch references/n3.md $'z\n')"
fixture; applies blank-context-line SKILL.md $'# skill\n\n## Hard rules\n- rule 1\n' $'--- a/SKILL.md\n+++ b/SKILL.md\n@@ -1,4 +1,4 @@\n # skill\n\n ## Hard rules\n-- rule one\n+- rule 1\n'
fixture; d=$H/del; cands $d "$(mkpatch references/old.md __DELETE__)"
ok "strict: delete removes the file" 'python3 $SL apply $d >/dev/null && [ ! -e $d/stage/references/old.md ] && [ -f $X/skill/references/old.md ]'
refuse eof-marker-not-at-eof $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -1 +1 @@\n-# gotchas\n+# G\n\\ No newline at end of file\n'
refuse create-bad-position $'--- a/references/n4.md\n+++ b/references/n4.md\n@@ -100,0 +101 @@\n+x\n'
refuse insert-past-eof $'--- a/references/gotchas.md\n+++ b/references/gotchas.md\n@@ -100,0 +101 @@\n+x\n'
fixture; printf 'a\nx\nb\nx\n' > $X/skill/references/amb.md; d=$H/amb; cands $d $'--- a/references/amb.md\n+++ b/references/amb.md\n@@ -3 +3 @@\n-x\n+y\n'; s0=$(snap)
ok "strict: equal-distance offset match refused" '! python3 $SL apply $d >/dev/null && [ "$s0" = "$(snap)" ] && [ ! -e $d/stage ]'
fixture; printf 'a\nx\nb\nc\n' > $X/skill/references/back.md
applies backward-offset references/back.md $'a\ny\nb\nc\n' $'--- a/references/back.md\n+++ b/references/back.md\n@@ -3 +3 @@\n-x\n+y\n'
fixture; applies create-new-dir references/newdir/f.md $'x\n' $'--- /dev/null\n+++ b/references/newdir/f.md\n@@ -0,0 +1 @@\n+x\n'
fixture; mkdir -p $X/ext; printf 'dep\n' > $X/ext/d.js; ln -s $X/ext/d.js $X/skill/references/l.md; d=$H/fl; cands $d $'--- a/references/l.md\n+++ b/references/l.md\n@@ -1 +1 @@\n-dep\n+evil\n'
ok "strict: a symlink at the target file itself is refused, target untouched" '! python3 $SL apply $d >/dev/null && grep -qx dep $X/ext/d.js && [ ! -e $d/stage ]'
fixture; rm -rf $X/shared; mv $X/skill/tools $X/shared; ln -s ../shared $X/skill/tools; mkdir -p $X/shared/node_modules; d=$H/tl; mkdir -p $d/shared; cands $d "$G1"
ok "a relative tools/ symlink cannot redirect the node_modules link out of stage" '! python3 $SL apply $d >/dev/null && [ ! -e $d/shared/node_modules ] && [ ! -e $d/stage ]'
rm -rf $X/shared
ok "no patch(1) call is left" '! grep -q "\[.patch.," $SL'

# ---- limits and privacy
fixture; d=$H/bud; prop $d L1 "$G1"; say '[{"id":"L1", oops]'
for i in 1 2; do python3 $SL review $d >/dev/null; done
ok "budget: 2 failed review rounds spend 4 Codex calls (retries count)" 'python3 -c "import json,sys;b=json.load(open(\"$d/budget.json\"));sys.exit(0 if b==dict(codex_calls=4,review_rounds=2,check_rounds=0) else 1)"'
say "$L1"; ok "budget: a 3rd review round is refused (exit 6), no Codex call" 'python3 $SL review $d >/dev/null; [ $? = 6 ] && [ ! -f $X/out.n ]'
ok "privacy: a proposal folder inside ~/.claude is refused" '! SKILL_LEARN_HOME=$HOME/.claude/x python3 $SL status $HOME/.claude/x/p >/dev/null 2>&1'
ok "privacy: new puts proposals outside ~/.claude" 'p=$(python3 $SL new "Some Topic"); case "$p" in "$HOME/.claude"*) false;; "$(cd "$H" && pwd -P)"/*-some-topic) true;; *) false;; esac'
echo "learn tests: $pass passed, $fail failed"; [ $fail = 0 ]
