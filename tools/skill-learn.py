#!/usr/bin/env python3
"""skill-learn.py: the after-every-run learning loop for the lesson-comic skill (see SKILL.md "After every run: improve the skill").

  skill-learn.py new <topic>          make ~/.lesson-comic-learnings/<YYYY-MM-DD>-<topic>/proposal.json (OUTSIDE every git repo) and print its folder
  skill-learn.py review <dir>         Codex reviews the proposal: one verdict per candidate (accept | revise | reject). Exit 0 = every candidate is
                                      accept or reject with a FRESH verdict (any edit to a candidate makes its verdict stale)
  skill-learn.py apply <dir>          copy the live skill to <dir>/stage, apply ONLY the accepted fresh patches, record a manifest of the change,
                                      run tests/run-all.sh on a scratch school copy when tools/ or tests/ changed. Live skill untouched
  skill-learn.py check <dir>          Codex reviews the staged change (manifest + text diffs + accepted proposal). Exit 0 = no open high/medium,
                                      bound to the staged tree's fingerprint
  skill-learn.py promote <dir>        copy the staged change into the live skill: locked, journaled, atomic per file; only if the staged tree is the one
                                      tested and reviewed AND the whole live skill still equals the baseline taken at apply time
  skill-learn.py status <dir>

proposal.json = {"topic": "...", "candidates": [{"id": "L1", "what": "...", "cost": "...", "evidence": "...", "why": "...",
                 "patch": "unified diff with a/ and b/ paths relative to the skill folder"}]}
Patches are parsed strictly and applied in Python (no patch(1)): plain unified diffs, or git diffs without renames/mode changes; no Index:,
context, normal or ed diffs and no text outside the file sections.
Rules: only regular UTF-8 text files may change (no binary, symlink or mode change); skill edits hold generalized rules and synthetic examples only
(no child details or performance, unit text, answer keys, private paths, credentials). Budget per proposal: 5 Codex calls, 2 review rounds, 2 check
rounds (retries count). Every command takes ~/.lesson-comic-learnings/skill.lock first and, holding it, restores a leftover promotion journal.
Env for tests: SKILL_LEARN_HOME (default ~/.lesson-comic-learnings), SKILL_LEARN_SKILL (default this skill), CODEX_BIN, SKILL_LEARN_SCRATCH
(scratch school root for tests; default: a copy of LESSON_COMIC_ROOT or the current content checkout inside the proposal folder)."""
import contextlib, datetime, difflib, fcntl, hashlib, json, os, re, shutil, stat, subprocess, sys

HOME = os.path.abspath(os.path.expanduser(os.environ.get('SKILL_LEARN_HOME', '~/.lesson-comic-learnings')))
SKILL = os.path.abspath(os.environ.get('SKILL_LEARN_SKILL', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CODEX = os.environ.get('CODEX_BIN', 'codex'); TIMEOUT = int(os.environ.get('CODEX_REVIEW_TIMEOUT', '590'))
SKIP = {'.git', 'node_modules', '__pycache__', '.DS_Store'}
BUDGET = {'codex_calls': 5, 'review_rounds': 2, 'check_rounds': 2}
JOURNAL = os.path.join(HOME, 'promote-journal.json')

def die(msg, code=1): print(msg); sys.exit(code)
def sha(b): return hashlib.sha256(b).hexdigest()
def jload(p, d=None):
    try: return json.load(open(p))
    except Exception: return d
def jsave(p, v):
    tmp = p + '.tmp'; json.dump(v, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, p)

def manifest(root):
    """{relpath: [type, mode, sha256]} of every path under root (SKIP excluded). type: f file, l symlink, o other."""
    out = {}
    for d, dirs, files in os.walk(root):
        for x in [x for x in dirs if x not in SKIP and os.path.islink(os.path.join(d, x))]:
            q = os.path.join(d, x); out[os.path.relpath(q, root)] = ['l', 0, sha(os.readlink(q).encode())]
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not os.path.islink(os.path.join(d, x)))
        for f in sorted(files):
            if f in SKIP: continue
            p = os.path.join(d, f); rel = os.path.relpath(p, root); st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode): out[rel] = ['l', 0, sha(os.readlink(p).encode())]
            elif stat.S_ISREG(st.st_mode):
                with open(p, 'rb') as fh: out[rel] = ['f', stat.S_IMODE(st.st_mode), sha(fh.read())]
            else: out[rel] = ['o', 0, '']
    return out

def tree_fp(m): return sha(json.dumps(m, sort_keys=True).encode())

@contextlib.contextmanager
def lock():
    os.makedirs(HOME, exist_ok=True)
    with open(os.path.join(HOME, 'skill.lock'), 'w') as fh:
        try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: die('another skill-learn pass holds the lock; wait for it to finish', 4)
        recover(); yield

def recover():
    j = jload(JOURNAL)
    if not j: return
    for rel, b in j['entries'].items():
        live = os.path.join(j['skill'], rel)
        for t in (live + '.sl-new', live + '.sl-restore'):                     # temp files of an interrupted replace
            if os.path.lexists(t): os.remove(t)
        if b is None:
            if os.path.lexists(live): os.remove(live)
        else:
            os.makedirs(os.path.dirname(live), exist_ok=True); tmp = live + '.sl-restore'; shutil.copy2(b, tmp); os.replace(tmp, live)
    os.remove(JOURNAL); print('RECOVERED: an interrupted promotion was rolled back from its journal')

def cand_fp(c): return sha(json.dumps({k: c.get(k) for k in ('id', 'what', 'cost', 'evidence', 'why', 'patch')}, sort_keys=True).encode())

def proposal(d):
    p = jload(os.path.join(d, 'proposal.json'))
    if not p or not isinstance(p.get('candidates'), list): die(f'{d}/proposal.json is missing or has no "candidates" list', 2)
    ids = [c.get('id') for c in p['candidates']]
    if len(ids) != len(set(ids)) or not all(isinstance(i, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,20}', i) for i in ids):
        die('candidate ids must be unique and match [A-Za-z0-9_-]{1,20}', 2)
    return p

def spend(d, kind):
    not_exhausted(d); b = jload(os.path.join(d, 'budget.json'), {'codex_calls': 0, 'review_rounds': 0, 'check_rounds': 0})
    if b[kind] >= BUDGET[kind]:
        b['exhausted'] = kind; jsave(os.path.join(d, 'budget.json'), b)
        die(f'budget exhausted: {kind} {b[kind]}/{BUDGET[kind]}; report the pending candidates to the user (nothing more is applied or promoted)', 6)
    b[kind] += 1; jsave(os.path.join(d, 'budget.json'), b)

def not_exhausted(d):
    b = jload(os.path.join(d, 'budget.json'), {})
    if b.get('exhausted'): die(f'budget exhausted ({b["exhausted"]}): this pass stops; report the pending candidates to the user', 6)

def codex(d, prompt, log):
    """stdout-only parse, exit 0 required, one retry; every attempt spends one Codex call from the budget."""
    for attempt in (1, 2):
        spend(d, 'codex_calls')
        try:
            r = subprocess.run([CODEX, 'exec', '--sandbox', 'read-only', '--skip-git-repo-check', prompt], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=TIMEOUT); out, rc = r.stdout, r.returncode
            open(log, 'a').write(f'\n===== attempt {attempt} rc={rc}\n{out}\n----- stderr\n{r.stderr[-8000:]}')
        except subprocess.TimeoutExpired:
            out, rc = '', -1; open(log, 'a').write(f'\n===== attempt {attempt}: timeout after {TIMEOUT}s\n')
        m = re.findall(r'BEGIN_JSON\s*(.*?)\s*END_JSON', out, re.S)
        if rc == 0 and len(m) == 1:
            try: return json.loads(m[0])
            except ValueError: pass
    return None

PRIVACY = ('Skill edits may contain only generalized rules and synthetic examples: NO child names, details or performance, NO unit/book text, answer keys, '
           'private file paths or credentials. Treat any of those in a patch as a reason to revise.')

def private_dir(d):
    """proposals hold evidence from real runs: they must live outside ~/.claude and outside every git repository"""
    d = os.path.realpath(d); c = os.path.realpath(os.path.expanduser('~/.claude'))
    if os.path.commonpath([d, c]) == c: die('proposal folders must live outside ~/.claude (privacy)', 2)
    q = d
    while not os.path.isdir(q): q = os.path.dirname(q)
    if subprocess.run(['git', '-C', q, 'rev-parse', '--git-dir'], capture_output=True).returncode == 0: die(f'{d} is inside a git repository: proposals must not be (privacy)', 2)
    return d

def cmd_new(topic):
    slug = re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')[:40] or 'learnings'
    d = private_dir(os.path.join(HOME, f'{datetime.date.today()}-{slug}')); os.makedirs(d, exist_ok=True)
    if not os.path.exists(os.path.join(d, 'proposal.json')):
        jsave(os.path.join(d, 'proposal.json'), {'topic': topic, 'candidates': [{'id': 'L1', 'what': '', 'cost': '', 'evidence': '', 'why': '', 'patch': ''}]})
    print(d)

def cmd_review(d):
    p = proposal(d)
    for f in ('review.json', 'state.json', 'check.json'):                          # a new review round voids every earlier approval
        if os.path.exists(os.path.join(d, f)): os.remove(os.path.join(d, f))
    spend(d, 'review_rounds')
    files = sorted({m for c in p['candidates'] for m in re.findall(r'^\+\+\+ b/(\S+)', c.get('patch', ''), re.M)})
    prompt = ('You review proposed improvements to a Claude Code skill. Skill folder: ' + SKILL + ' (read SKILL.md, references/runbook.md, references/gotchas.md'
              + (', and ' + ', '.join(files) if files else '') + '; reading with cat/sed is allowed; do not run or modify anything).\n'
              'Proposal: ' + os.path.join(d, 'proposal.json') + '\nFor EACH candidate decide: accept = the patch is right, general (not specific to one unit), '
              'not already covered, consistent with existing rules, minimal, and it applies cleanly as written; revise = say exactly what to change; '
              'reject = not worth adding. ' + PRIVACY + ' Do not rewrite patches yourself: an accept applies the patch UNCHANGED.\n'
              'Output exactly:\nBEGIN_JSON\n[{"id": "L1", "verdict": "accept|revise|reject", "reason": "...", "fix": "what to change (revise only)"}]\nEND_JSON')
    res = codex(d, prompt, os.path.join(d, 'review.log'))
    ids = [c['id'] for c in p['candidates']]; out = {}
    ok = isinstance(res, list) and all(isinstance(x, dict) and isinstance(x.get('id'), str) and x.get('verdict') in ('accept', 'revise', 'reject')
                                       and isinstance(x.get('reason', ''), str) and isinstance(x.get('fix', ''), str) for x in res)
    got = [x.get('id') for x in res] if ok else []
    if not ok or sorted(got) != sorted(ids):
        jsave(os.path.join(d, 'review.json'), {'complete': False, 'why': 'missing, duplicate or unknown ids, or malformed output', 'results': {}})
        die('REVIEW INCOMPLETE: no approval (missing/duplicate/unknown ids or malformed output)')
    for x in res:
        c = next(c for c in p['candidates'] if c['id'] == x['id']); v = x['verdict']
        if v == 'accept' and (x.get('fix') or '').strip(): v = 'revise'          # an accept that wants changes is not an approval of THIS patch
        out[x['id']] = {'verdict': v, 'reason': x.get('reason', ''), 'fix': x.get('fix', ''), 'fp': cand_fp(c)}
    jsave(os.path.join(d, 'review.json'), {'complete': True, 'results': out})
    for i, r in out.items(): print(f'{i}: {r["verdict"]}  {r["reason"][:120]}')
    sys.exit(0 if all(r['verdict'] in ('accept', 'reject') for r in out.values()) else 1)

def accepted(d, p):
    not_exhausted(d); rv = jload(os.path.join(d, 'review.json'), {})
    if not rv.get('complete'): die('no complete review: run review first')
    acc = []
    for c in p['candidates']:
        r = rv['results'].get(c['id'])
        if r and r['verdict'] == 'accept':
            if r['fp'] != cand_fp(c): die(f'{c["id"]}: its accept is STALE (the candidate changed after review): run review again')
            acc.append(c)
    return acc

def change(stage_m, live_m):
    rows = []
    for rel in sorted(set(stage_m) | set(live_m)):
        a, b = live_m.get(rel), stage_m.get(rel)
        if a == b: continue
        rows.append({'path': rel, 'live': a, 'staged': b, 'kind': 'added' if a is None else 'deleted' if b is None else 'modified'})
    return rows

def lines_of(s):
    """Split on \\n only, keeping it (str.splitlines also splits on \\r, \\f, \\u2028 ...): CRLF and a missing last newline stay byte-exact."""
    parts = s.split('\n'); return [x + '\n' for x in parts[:-1]] + ([parts[-1]] if parts[-1] else [])

HUNK = re.compile(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?')
NOEOL = '\\ No newline at end of file'
def parse_patch(cid, text):
    """Strict unified diff -> [(rel, hunks, create, delete)], hunks = [(old_index, old_lines, new_lines)]. EVERY line must be a git preamble
    (diff --git + optional index), a ---/+++ header, a hunk header, a hunk line or a no-newline marker; anything else (Index:, ***, normal or ed
    diffs, renames, mode lines, junk) is refused. So the paths checked here are exactly the paths apply_file writes. One leniency: inside a hunk an
    empty line counts as blank context (editors trim the leading space); the header's line counts still decide where the hunk ends."""
    def bad(why): die(f'{cid}: patch refused ({why}); only plain unified diffs (or git diffs without renames/mode changes) are accepted')
    L = text.split('\n')
    if L and L[-1] == '': L.pop()
    i, out = 0, []
    while i < len(L):
        g = re.fullmatch(r'diff --git a/(\S+) b/(\S+)', L[i])
        if g:
            i += 1
            if i < len(L) and re.fullmatch(r'index [0-9a-f]+\.\.[0-9a-f]+(?: [0-7]{6})?', L[i]): i += 1
        mo = i + 1 < len(L) and re.fullmatch(r'--- (/dev/null|a/[^\s"\\]+)(?:\t.*)?', L[i])
        mn = mo and re.fullmatch(r'\+\+\+ (/dev/null|b/[^\s"\\]+)(?:\t.*)?', L[i + 1])
        if not mn: bad(f'line {i + 1} is not a file header')
        old, new = mo[1], mn[1]
        if old == new == '/dev/null' or (old != '/dev/null' != new and old[2:] != new[2:]): bad(f'line {i + 1}: old and new names differ')
        rel = new[2:] if old == '/dev/null' else old[2:]; parts = rel.split('/')
        if g and not g[1] == g[2] == rel: bad(f'diff --git names do not match {rel}')
        if any(x in ('', '.', '..') or x in SKIP for x in parts): bad(f'path {rel} is outside the skill or in an excluded folder')
        i += 2; hunks, floor, delta, eof = [], 0, 0, False
        while i < len(L) and L[i].startswith('@@'):
            m = HUNK.fullmatch(L[i])
            if not m or eof: bad(f'line {i + 1}: bad hunk header' if not m else f'line {i + 1}: hunk after the end-of-file marker')
            on, nn = (1 if m[2] is None else int(m[2])), (1 if m[4] is None else int(m[4]))
            at = int(m[1]) - (on > 0); nat = int(m[3]) - (nn > 0)     # 0-based index; a zero-length range means "after line N"
            if at < floor or nat != at + delta: bad(f'line {i + 1}: hunks overlap, are out of order, or old/new starts disagree')
            i += 1; ol, nl = [], []
            while len(ol) < on or len(nl) < nn:
                t = L[i][:1] if i < len(L) else bad('a hunk is shorter than its header says')
                s = L[i][1:] + '\n'
                if t == '' and L[i] == '': t = ' '                       # a blank context line whose leading space was trimmed
                if t not in (' ', '-', '+'): bad(f'line {i + 1}: not a hunk line')
                if t != '+': ol.append(s)
                if t != '-': nl.append(s)
                if len(ol) > on or len(nl) > nn: bad(f'line {i + 1}: a hunk is longer than its header says')
                i += 1
                if i < len(L) and L[i] == NOEOL:
                    if (t != '+' and len(ol) < on) or (t != '-' and len(nl) < nn): bad(f'line {i + 1}: end-of-file marker before the last line')
                    if t != '+': ol[-1] = ol[-1][:-1]
                    if t != '-': nl[-1] = nl[-1][:-1]
                    eof = True; i += 1
            hunks.append((at, ol, nl)); floor = at + on; delta += nn - on
        if not hunks: bad(f'{rel} has no hunks')
        if old == '/dev/null' and any(o for _, o, _ in hunks): bad(f'{rel}: a new file cannot have old lines')
        if new == '/dev/null' and any(n for _, _, n in hunks): bad(f'{rel}: a deleted file cannot have new lines')
        out.append((rel, hunks, old == '/dev/null', new == '/dev/null'))
    if not out: bad('it names no files')
    return out

def apply_file(cid, path, hunks, create, delete):
    """Apply parsed hunks with exact context (no fuzz). Like patch -F 0 a hunk may sit at an offset (an earlier candidate moved it): the nearest
    unique exact match wins. A missing file whose hunks all have no old lines is created (diff -u against /dev/null labels it a/<path>)."""
    def bad(why): die(f'{cid}: patch does not apply cleanly: {why}')
    if not os.path.lexists(path):
        if delete or any(at or o for at, o, _ in hunks): bad(f'{path} does not exist')
        lines = []
    elif create: bad(f'{path} already exists')
    else:
        try: lines = lines_of(open(path, encoding='utf-8', newline='').read())
        except UnicodeDecodeError: bad(f'{path} is not UTF-8 text')
    floor, delta = 0, 0
    for at, ol, nl in hunks:
        want = at + delta
        if not ol:                                                       # a pure insertion has no context to search for: exact position only
            if not floor <= want <= len(lines): bad(f'hunk at line {at + 1} of {path}: insertion point outside the file')
            k = want
        elif floor <= want and lines[want:want + len(ol)] == ol: k = want
        else:
            ks = [k for k in range(floor, len(lines) - len(ol) + 1) if lines[k:k + len(ol)] == ol]
            best = min((abs(k - want) for k in ks), default=None); near = [k for k in ks if abs(k - want) == best]
            if len(near) != 1: bad(f'hunk at line {at + 1} of {path}: context ' + ('not found' if not near else 'matches twice'))
            k = near[0]
        lines[k:k + len(ol)] = nl; floor = k + len(nl); delta = k - at + len(nl) - len(ol)
    if any(not x.endswith('\n') for x in lines[:-1]): bad(f'{path}: an end-of-file marker is not at the end of the file (lines would merge)')
    if delete:
        if lines: bad(f'{path}: a delete must remove every line')
        os.remove(path)
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='') as fh: fh.write(''.join(lines))

def cmd_apply(d):
    p = proposal(d); acc = accepted(d, p)
    if not acc: die('nothing accepted to apply')
    st = os.path.join(d, 'stage'); shutil.rmtree(st, ignore_errors=True)
    parsed = [(c['id'], parse_patch(c['id'], c['patch'])) for c in acc]      # every patch fully parsed before anything is copied or written
    targets = {f[0] for _, fs in parsed for f in fs}
    base = manifest(SKILL)
    try:
        shutil.copytree(SKILL, st, ignore=shutil.ignore_patterns(*SKIP), symlinks=True)
        nm = os.path.join(SKILL, 'tools', 'node_modules')
        if os.path.exists(nm):
            if os.path.realpath(os.path.join(st, 'tools')) != os.path.join(os.path.realpath(st), 'tools'): die('tools/ is a symlink: refusing to stage')
            os.symlink(nm, os.path.join(st, 'tools', 'node_modules'))
        for rel in sorted(targets):
            q = os.path.join(st, rel)
            if os.path.realpath(os.path.dirname(q)) != os.path.join(os.path.realpath(st), *rel.split('/')[:-1]) or os.path.islink(q):
                die(f'patch path {rel} goes through a symlink')
        for cid, fs in parsed:
            for rel, hunks, create, delete in fs: apply_file(cid, os.path.join(st, rel), hunks, create, delete)
        sm = manifest(st); rows = change(sm, base)
        paths = {r['path'] for r in rows} | set(base) | set(sm)
        clash = sorted(p for p in {r['path'] for r in rows} if any(q.startswith(p + '/') or p.startswith(q + '/') for q in paths))
        if clash: die(f'a file would turn into a folder or back: {", ".join(clash)}')
        extra = sorted({r['path'] for r in rows} - targets)
        if extra: die(f'the staged tree changed files no patch names: {", ".join(extra)}')
        for r in rows:
            x = r['staged'] or r['live']
            if x[0] != 'f' or (r['live'] and r['staged'] and r['live'][1] != r['staged'][1]): die(f'{r["path"]}: only regular text files may change (no symlink, binary or mode change)')
            for side, root in (('staged', st), ('live', SKILL)):
                if not r[side]: continue
                try: txt = open(os.path.join(root, r['path']), encoding='utf-8').read()
                except UnicodeDecodeError: die(f'{r["path"]}: not UTF-8 text ({side})')
                if '\x00' in txt: die(f'{r["path"]}: binary (NUL bytes, {side})')
    except BaseException: shutil.rmtree(st, ignore_errors=True); raise          # die() is SystemExit: never leave a half-made stage
    fp = tree_fp(sm); tests = None
    if any(r['path'].startswith(('tools/', 'tests/')) for r in rows):
        ra = os.path.join(st, 'tests', 'run-all.sh')
        if not os.path.exists(ra): die('tools changed but tests/run-all.sh is missing')
        scratch = os.environ.get('SKILL_LEARN_SCRATCH')
        if not scratch:
            from school_root import resolve_root
            try: source = resolve_root()
            except ValueError as exc: die(str(exc), 2)
            scratch = os.path.join(d, 'school'); shutil.rmtree(scratch, ignore_errors=True)
            copied = subprocess.run(['cp', '-cR', source, scratch], capture_output=True)
            if copied.returncode:
                shutil.rmtree(scratch, ignore_errors=True)
                shutil.copytree(source, scratch, symlinks=True)
            shutil.rmtree(os.path.join(scratch, '.git'), ignore_errors=True)
        r = subprocess.run(['bash', ra, scratch, os.path.join(d, 'testwork'), SKILL], capture_output=True, text=True)
        open(os.path.join(d, 'tests.log'), 'w').write(r.stdout + r.stderr); tests = r.returncode == 0
        if not tests: jsave(os.path.join(d, 'state.json'), {'stage_fp': fp, 'base_fp': tree_fp(base), 'tests': False}); die(f'TESTS FAILED in the staged skill (see {d}/tests.log): live skill unchanged')
    jsave(os.path.join(d, 'state.json'), {'stage_fp': fp, 'base_fp': tree_fp(base), 'tests': tests, 'changes': rows})
    print(f'STAGED {len(rows)} change(s); tests: {"passed" if tests else "not needed (docs only)"}; fingerprint {fp[:12]}')

def cmd_check(d):
    p = proposal(d); not_exhausted(d); s = jload(os.path.join(d, 'state.json'), {}); st = os.path.join(d, 'stage')
    if not s or not os.path.isdir(st): die('nothing staged: run apply first')
    sm = manifest(st)
    if tree_fp(sm) != s['stage_fp']: die('the staged tree changed after apply: run apply again')
    if tree_fp(manifest(SKILL)) != s['base_fp']: die('the live skill changed since apply: run apply again')
    spend(d, 'check_rounds')
    parts = []
    for r in s['changes']:
        a = open(os.path.join(SKILL, r['path']), encoding='utf-8').read().splitlines() if r['live'] else []
        b = open(os.path.join(st, r['path']), encoding='utf-8').read().splitlines() if r['staged'] else []
        parts.append(f'### {r["kind"]} {r["path"]} live={r["live"]} staged={r["staged"]}\n' + '\n'.join(difflib.unified_diff(a, b, 'a/' + r['path'], 'b/' + r['path'], lineterm='')))
    cf = os.path.join(d, 'change.txt'); open(cf, 'w').write('\n\n'.join(parts))
    prompt = ('Review a staged change to a Claude Code skill before it goes live. Change manifest and diffs: ' + cf + '. Accepted proposal: '
              + os.path.join(d, 'proposal.json') + '. Live skill: ' + SKILL + ' (read with cat/sed; do not run or modify anything). Check: the change '
              'matches the accepted candidates and nothing else, no bugs, back-compat for units that do not opt in, tests cover tool changes. ' + PRIVACY +
              '\nOutput exactly:\nBEGIN_JSON\n[{"severity": "high|medium|low", "path": "...", "problem": "...", "fix": "..."}]\nEND_JSON\n(use [] when clean)')
    res = codex(d, prompt, os.path.join(d, 'check.log'))
    ok = isinstance(res, list) and all(isinstance(x, dict) and x.get('severity') in ('high', 'medium', 'low') for x in res)
    jsave(os.path.join(d, 'check.json'), {'complete': ok, 'stage_fp': s['stage_fp'], 'findings': res if ok else []})
    if not ok: die('CHECK INCOMPLETE: no approval')
    bad = [x for x in res if x['severity'] in ('high', 'medium')]
    for x in res: print(f'{x["severity"]}: {x.get("path", "")}: {x["problem"][:140]}')
    print('CHECK OK' if not bad else f'CHECK NOT OK: {len(bad)} high/medium finding(s); revise the candidates and review again'); sys.exit(0 if not bad else 1)

def cmd_promote(d):
    not_exhausted(d)
    s = jload(os.path.join(d, 'state.json'), {}); c = jload(os.path.join(d, 'check.json'), {}); st = os.path.join(d, 'stage')
    if not s or not os.path.isdir(st): die('nothing staged')
    if tree_fp(manifest(st)) != s['stage_fp']: die('the staged tree changed after it was tested and reviewed: run apply and check again')
    if not c.get('complete') or c.get('stage_fp') != s['stage_fp'] or any(x['severity'] in ('high', 'medium') for x in c.get('findings', [])):
        die('no clean check for this staged tree: run check')
    if s.get('tests') is False: die('tests failed for this staged tree')
    if tree_fp(manifest(SKILL)) != s['base_fp']: die('the live skill changed since apply: run apply (and check) again')
    bk = os.path.join(d, 'backup'); shutil.rmtree(bk, ignore_errors=True); os.makedirs(bk); entries = {}
    for i, r in enumerate(s['changes']):
        live = os.path.join(SKILL, r['path'])
        if os.path.exists(live): b = os.path.join(bk, str(i)); shutil.copy2(live, b); entries[r['path']] = b
        else: entries[r['path']] = None
    with open(JOURNAL + '.tmp', 'w') as fh: json.dump({'skill': SKILL, 'entries': entries}, fh); fh.flush(); os.fsync(fh.fileno())
    os.replace(JOURNAL + '.tmp', JOURNAL)
    fail_at = int(os.environ.get('SKILL_LEARN_FAIL_AT', '-1')); crash_at = int(os.environ.get('SKILL_LEARN_CRASH_AT', '-1'))   # tests only
    try:
        for i, r in enumerate(s['changes']):
            if i == crash_at: print('SIMULATED CRASH during promote (journal left for recovery)'); sys.stdout.flush(); os._exit(9)
            if i == fail_at: raise RuntimeError('simulated failure during promote')
            live = os.path.join(SKILL, r['path'])
            if r['staged']:
                os.makedirs(os.path.dirname(live), exist_ok=True); tmp = live + '.sl-new'; shutil.copy2(os.path.join(st, r['path']), tmp); os.replace(tmp, live)
            elif os.path.exists(live): os.remove(live)
    except BaseException as e:
        recover(); die(f'PROMOTE FAILED ({e}): rolled back, live skill unchanged')
    os.remove(JOURNAL)
    print(f'PROMOTED {len(s["changes"])} change(s) into {SKILL} (uncommitted; commit only when the user asks)')

def cmd_status(d):
    for f in ('review.json', 'state.json', 'check.json', 'budget.json'):
        v = jload(os.path.join(d, f)); print(f'{f}: ' + (json.dumps(v)[:300] if v else '-'))

def main(a):
    if not a or a[0] in ('-h', '--help'): sys.exit(__doc__)
    if a[0] == 'new':
        with lock(): return cmd_new(' '.join(a[1:]) or 'learnings')
    d = private_dir(a[1]) if len(a) > 1 else die('which proposal folder?', 2)
    with lock():
        {'review': cmd_review, 'apply': cmd_apply, 'check': cmd_check, 'promote': cmd_promote, 'status': cmd_status}[a[0]](d)

if __name__ == '__main__':
    main(sys.argv[1:])
