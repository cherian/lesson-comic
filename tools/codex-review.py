#!/usr/bin/env python3
"""codex-review.py: content review of chapters by Codex (read-only), one run per chapter, in parallel.

  codex-review.py run <unit-dir> [--chapters 1,2] [--parallel 5]   full review -> work/chNN/review-codex.json (+ .md)
  codex-review.py run <unit-dir> --unit                            unit.json, README.md, sources.json -> work/review-unit.json
  codex-review.py check <chapter-dir> | --unit <unit-dir>          exit 0 only if the review is complete, its fingerprint is
                                                                   current and no high/medium finding is open
  codex-review.py resolve <chapter-dir> <F-id> rejected --reason "..."   a finding that is wrong (kept, shown to the next review)

The fingerprint covers the chapter's content and every source it was checked against: data.js WITHOUT layout-only bubble fields
(x, y, w, sx, notail), read.txt (sr.txt when read.txt is absent), tg.txt, keys.json, optional rubrics.json, scenes.tsv, work/characters.json, work/chNN/picfix.json, maps.json and maps.pins.json. Moving a bubble
does not invalidate a review; any content or source change does (then run again: reviews are always full).
Codex runs with stdin closed (it otherwise waits for input), `timeout 590`, sandbox read-only; one retry on timeout or unparseable
output. CODEX_BIN overrides the codex binary (tests use a fake)."""
import concurrent.futures as cf, hashlib, json, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path
from lesson_data import load_lesson

T = os.path.dirname(os.path.abspath(__file__)); PROMPT = os.path.join(os.path.dirname(T), 'references', 'review-prompt.md')
LAYOUT = {'x', 'y', 'w', 'sx', 'notail'}
CODEX = os.environ.get('CODEX_BIN', 'codex'); TIMEOUT = int(os.environ.get('CODEX_REVIEW_TIMEOUT', '590'))

def lesson(ch):
    return load_lesson(ch)

def chapter_files(ch):
    u = os.path.dirname(ch); nn = os.path.basename(ch)[:4]; w = os.path.join(u, 'work', nn)
    book = os.path.join(w, 'read.txt')
    if not os.path.isfile(book): book = os.path.join(w, 'sr.txt')
    files = {'data': os.path.join(ch, 'data.js'), 'book': book, 'tg': os.path.join(w, 'tg.txt'),
             'keys': os.path.join(w, 'keys.json'), 'scenes': os.path.join(w, 'scenes.tsv'),
             'characters': os.path.join(u, 'work', 'characters.json'), 'picfix': os.path.join(w, 'picfix.json'),
             'maps': os.path.join(w, 'maps.json'), 'mappins': os.path.join(w, 'maps.pins.json')}
    rubrics = os.path.join(w, 'rubrics.json')
    if os.path.isfile(rubrics): files['rubrics'] = rubrics
    return files, w

def fingerprint(ch):
    files, _ = chapter_files(ch); L = lesson(ch)
    for p in L.get('panels', []):
        p['bubbles'] = [{k: v for k, v in b.items() if k not in LAYOUT} for b in p.get('bubbles', [])]
    h = hashlib.sha256(json.dumps(L, sort_keys=True, ensure_ascii=False).encode())
    for k in ('book', 'tg', 'keys', 'scenes', 'characters', 'picfix', 'maps', 'mappins'):
        h.update(f'\0{k}\0'.encode()); f = files[k]
        if os.path.exists(f): h.update(Path(f).read_bytes())
    if 'rubrics' in files:
        h.update(b'\0rubrics\0'); h.update(Path(files['rubrics']).read_bytes())
    return h.hexdigest()

def unit_fingerprint(u):
    h = hashlib.sha256()
    for k in ('unit.json', 'README.md', 'sources.json'):
        f = os.path.join(u, k); h.update(f'\0{k}\0'.encode())
        if os.path.exists(f): h.update(Path(f).read_bytes())
    return h.hexdigest()

def parse(out):
    m = re.findall(r'BEGIN_FINDINGS\s*(.*?)\s*END_FINDINGS', out, re.S)
    if not m: return None
    try: v = json.loads(m[-1])
    except ValueError: return None
    if not isinstance(v, list) or not all(isinstance(x, dict) and {'severity', 'item', 'problem', 'fix'} <= set(x) and x['severity'] in ('high', 'medium', 'low') for x in v): return None
    return v

def run_codex(prompt, log):
    for attempt in (1, 2):
        try:
            r = subprocess.run([CODEX, 'exec', '--sandbox', 'read-only', '--skip-git-repo-check', prompt],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT)
            out = r.stdout; rc = r.returncode      # stdout = Codex's final answer; stderr = the transcript, which echoes the prompt's example block
            open(log, 'a').write(f'\n===== stderr (attempt {attempt})\n' + r.stderr[-20000:])
        except subprocess.TimeoutExpired as e:
            rc = -1
            out = (e.stdout or b'').decode(errors='replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
            out += f'\n[timeout after {TIMEOUT}s]'
        open(log, 'a').write(f'\n===== attempt {attempt} {datetime.now():%H:%M:%S}\n' + out)
        f = parse(out) if rc == 0 else None
        if f is not None: return f
    return None

def previous(path):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception: return {}

def rejected_text(prev):
    rj = [f for f in prev.get('findings', []) if f.get('status') == 'rejected']
    if not rj: return ''
    return '- Already reviewed and REJECTED as not real problems (do not report these again):\n' + ''.join(
        f'  - {f["item"]}: {f["problem"]} (reason: {f.get("reason", "")})\n' for f in rj)

def write(path, fp, findings, prev, scope):
    rj = {(f['item'], f['problem']): f for f in prev.get('findings', []) if f.get('status') == 'rejected'}
    out = []
    for i, f in enumerate(findings or [], 1):
        f = dict(f); f['id'] = f'F{i}'; f['status'] = 'open'; out.append(f)
    for k, f in rj.items():
        if not any((g['item'], g['problem']) == k for g in out): out.append(dict(f, id=f'R{len(out) + 1}'))
    rec = {'complete': findings is not None, 'scope': scope, 'fingerprint': fp, 'reviewed_at': datetime.now().isoformat(timespec='seconds'), 'findings': out}
    json.dump(rec, open(path, 'w'), ensure_ascii=False, indent=1)
    md = [f'# Codex review ({scope}) {rec["reviewed_at"]}', '', 'INCOMPLETE: no parseable findings (see the .log).' if findings is None else f'{len(out)} finding(s).', '']
    md += [f'- **{f["id"]} {f["severity"]}** `{f["item"]}` [{f["status"]}]: {f["problem"]} Book: "{f.get("quote", "")}" ({f.get("page", "")}). Fix: {f["fix"]}' for f in out]
    open(path[:-5] + '.md', 'w').write('\n'.join(md) + '\n')
    return rec

def review_chapter(ch):
    files, w = chapter_files(ch); path = os.path.join(w, 'review-codex.json'); prev = previous(path)
    if not os.path.isfile(files['book']):
        raise ValueError(f'{ch}: a new review needs read.txt or sr.txt')
    listed = '\n'.join(f'- {k}: {v}' for k, v in files.items() if os.path.exists(v))
    prompt = open(PROMPT).read().replace('{FILES}', listed).replace('{REJECTED}', rejected_text(prev))
    fp = fingerprint(ch); f = run_codex(prompt, os.path.join(w, 'review-codex.log'))
    rec = write(path, fp, f, prev, 'full')
    n = sum(1 for x in rec['findings'] if x['status'] == 'open' and x['severity'] in ('high', 'medium'))
    return f'{os.path.basename(ch)}: ' + ('INCOMPLETE' if not rec['complete'] else f'{len(rec["findings"])} finding(s), {n} open high/medium')

def review_unit(u):
    path = os.path.join(u, 'work', 'review-unit.json'); prev = previous(path)
    files = '\n'.join(f'- {k}: {os.path.join(u, k)}' for k in ('unit.json', 'README.md', 'sources.json') if os.path.exists(os.path.join(u, k)))
    prompt = ('Review these unit files of a grade-4 comic-lesson unit for false or unsupported claims: sources (a Teacher\'s Guide said to exist '
              'or not exist without evidence), license and credit wording, reading level, and anything README.md says the unit does that the files contradict. '
              'Read the files with cat/sed (allowed); do not run checkers.\n' + files + '\n' + rejected_text(prev) +
              'Output EXACTLY:\nBEGIN_FINDINGS\n[{"severity": "high|medium|low", "item": "file: field", "problem": "...", "quote": "", "page": "", "fix": "..."}]\nEND_FINDINGS')
    os.makedirs(os.path.join(u, 'work'), exist_ok=True)
    f = run_codex(prompt, os.path.join(u, 'work', 'review-unit.log'))
    rec = write(path, unit_fingerprint(u), f, prev, 'unit')
    return 'unit: ' + ('INCOMPLETE' if not rec['complete'] else f'{len(rec["findings"])} finding(s)')

def check(path, fp):
    rec = previous(path)
    if not rec: return 'no review yet'
    if not rec.get('complete'): return 'review incomplete'
    if rec.get('fingerprint') != fp: return 'review is stale (content or sources changed since it ran)'
    op = [f['id'] for f in rec['findings'] if f['status'] == 'open' and f['severity'] in ('high', 'medium')]
    return f'open high/medium findings: {", ".join(op)}' if op else None

def main(a):
    if not a: sys.exit(__doc__)
    if a[0] == 'run':
        u = os.path.abspath(a[1])
        if '--unit' in a: print(review_unit(u)); return
        chs = sorted(d for d in os.listdir(u) if re.match(r'ch\d\d-', d) and os.path.exists(os.path.join(u, d, 'data.js')))
        if '--chapters' in a: want = {int(x) for x in a[a.index('--chapters') + 1].split(',')}; chs = [d for d in chs if int(d[2:4]) in want]
        par = int(a[a.index('--parallel') + 1]) if '--parallel' in a else 5
        with cf.ThreadPoolExecutor(par) as ex:
            for line in ex.map(review_chapter, [os.path.join(u, d) for d in chs]): print(line)
        return
    if a[0] == 'check':
        if a[1] == '--unit':
            u = os.path.abspath(a[2]); why = check(os.path.join(u, 'work', 'review-unit.json'), unit_fingerprint(u))
        else:
            ch = os.path.abspath(a[1]); _, w = chapter_files(ch); why = check(os.path.join(w, 'review-codex.json'), fingerprint(ch))
        print('REVIEW OK' if not why else f'REVIEW NOT OK: {why}'); sys.exit(0 if not why else 1)
    if a[0] == 'resolve':
        ch = os.path.abspath(a[1]); fid, st = a[2], a[3]; reason = a[a.index('--reason') + 1] if '--reason' in a else ''
        if st != 'rejected' or not reason: sys.exit('usage: resolve <chapter-dir> <F-id> rejected --reason "why it is not a real problem"')
        _, w = chapter_files(ch); path = os.path.join(w, 'review-codex.json'); rec = previous(path)
        f = next((x for x in rec.get('findings', []) if x['id'] == fid), None)
        if not f: sys.exit(f'no finding {fid}')
        f['status'] = 'rejected'; f['reason'] = reason; json.dump(rec, open(path, 'w'), ensure_ascii=False, indent=1); print(f'{fid} rejected'); return
    sys.exit(__doc__)

if __name__ == '__main__':
    main(sys.argv[1:])
