#!/usr/bin/env python3
"""ready.py <chapter-dir> --root <school-root> [--cover NN-slug] [--skip-review]     the ONLY way to set a chapter "ready".

STAGE (nothing in unit.json changes; a failure stops here):
  build-page  -> align.py -> qa-check.py (unit qaEvidence policy) -> codex-review.py check (complete, current fingerprint, no open
  high/medium) -> every .webp panel accepted (images.py: none queued/redo/candidate, all files present) -> qa.js -> study.js
  science units (meta.science or a teacher.html): build-teacher.py --include chNN, then teacher-smoke.js on that page
COMMIT (everything it touches is backed up first and restored on any failure):
  unit.json status=ready (+ cover) -> rebuild the previous READY chapter's page (its "Next" link is static) -> its qa.js + study.js
  -> build-teacher.py (science) -> build-index.py <root> (unit page + home page)
--root is required so a scratch copy never writes into the live school tree. --skip-review is for units built before codex-review
existed (it prints a warning and is recorded in unit.json as readyNote)."""
import json, os, shutil, subprocess, sys, tempfile
from lesson_data import load_lesson

T = os.path.dirname(os.path.abspath(__file__))

def run(label, cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    last = (r.stdout.strip().splitlines() or [''])[-1] if r.returncode == 0 else (r.stdout + r.stderr).strip()[-1500:]
    print(f'{"ok  " if r.returncode == 0 else "FAIL"} {label}: {last[:200] if r.returncode == 0 else ""}')
    if r.returncode: print(last); raise SystemExit(1)

def lesson(ch):
    return load_lesson(ch)

def main(a):
    if not a or a[0] in ('-h', '--help') or '--root' not in a: sys.exit(__doc__)
    ch = os.path.abspath(a[0]); root = os.path.abspath(a[a.index('--root') + 1])
    if not ch.startswith(root + os.sep): sys.exit(f'{ch} is not inside --root {root}')
    cover = a[a.index('--cover') + 1] if '--cover' in a else None
    U = os.path.dirname(ch); uj = os.path.join(U, 'unit.json'); M = json.load(open(uj)); n = int(os.path.basename(ch)[2:4]); nn = f'ch{n:02d}'
    C = next(c for c in M['chapters'] if c['n'] == n); L = lesson(ch)
    if any(p['img'].endswith('.png') for p in L['panels']):
        sys.exit('chapter still uses PNG panel names; run tools/migrate-webp.py <unit> first')
    science = bool((L.get('meta') or {}).get('science')) or os.path.exists(os.path.join(U, 'teacher.html'))
    cover = cover or C.get('cover') or next((p['img'] for p in L['panels'] if p['img'].endswith('.webp')), None)
    if not cover: sys.exit('no cover supplied and no WebP panel is available')
    if not os.path.splitext(cover)[1]: cover += '.webp'
    if not os.path.exists(os.path.join(ch, cover)): sys.exit(f'cover {cover} is not in {ch}')
    import glob
    ready = [c for c in M['chapters'] if c.get('status') == 'ready' and c['n'] < n]
    prev = os.path.join(U, ready[-1]['slug']) if ready else None
    write_set = [uj, os.path.join(ch, 'index.html'), os.path.join(U, 'teacher.html'), os.path.join(root, 'index.html')] + \
                glob.glob(os.path.join(root, 'grade-*', '*', '*', 'index.html')) + ([os.path.join(prev, 'index.html')] if prev else [])
    backup = tempfile.mkdtemp(prefix='ready-backup-'); saved = {}
    for i, f in enumerate(dict.fromkeys(write_set)):
        if os.path.exists(f): shutil.copy2(f, os.path.join(backup, str(i))); saved[f] = os.path.join(backup, str(i))
        else: saved[f] = None
    try:
        stage_and_commit(a, ch, root, U, uj, M, n, nn, C, L, science, cover, prev)
    except BaseException:
        for f, b in saved.items():
            if b: shutil.copy2(b, f)
            elif os.path.exists(f): os.remove(f)
        print('ROLLED BACK: unit.json and every page this run touched are restored'); raise SystemExit(1)

def stage_and_commit(a, ch, root, U, uj, M, n, nn, C, L, science, cover, prev):
    print(f'== STAGE {os.path.relpath(ch, root)}')
    run('build-page', ['python3', f'{T}/build-page.py', ch])
    run('align', ['python3', f'{T}/align.py', ch])
    run('qa-check', ['python3', f'{T}/qa-check.py', U, str(n)])
    if '--skip-review' in a: print('WARN codex-review: skipped (--skip-review); recorded in unit.json readyNote')
    else: run('codex-review', ['python3', f'{T}/codex-review.py', 'check', ch])
    r = subprocess.run(['python3', f'{T}/images.py', 'status', ch], capture_output=True, text=True)
    if r.returncode: print('FAIL images: images.py status failed\n' + (r.stdout + r.stderr)[-800:]); raise SystemExit(1)
    stj = json.load(open(os.path.join(U, 'work', nn, 'images.json')))
    bad = [f'{os.path.splitext(p["img"])[0]}={stj.get(os.path.splitext(p["img"])[0], {}).get("status", "none")}' for p in L['panels'] if p['img'].endswith('.webp') and stj.get(os.path.splitext(p['img'])[0], {}).get('status') not in ('accepted', 'deframed')]
    missing = [p['img'] for p in L['panels'] if not os.path.exists(os.path.join(ch, p['img']))]
    if bad or missing: print(f'FAIL images: not accepted: {" ".join(bad)} {("missing: " + " ".join(missing)) if missing else ""}'); raise SystemExit(1)
    print(f'ok   images: {r.stdout.splitlines()[0]}')
    run('qa.js', ['node', f'{T}/qa.js', ch])
    run('study.js', ['node', f'{T}/study.js', ch])
    if science:
        tdir = tempfile.mkdtemp(prefix='ready-teacher-'); tp = os.path.join(U, 'teacher.html')
        if os.path.exists(tp): shutil.copy2(tp, os.path.join(tdir, 'teacher.html'))
        try:
            run('build-teacher (staged)', ['python3', f'{T}/build-teacher.py', U, '--include', nn])
            run('teacher-smoke', ['node', f'{T}/teacher-smoke.js', U])
        finally:
            if os.path.exists(os.path.join(tdir, 'teacher.html')): shutil.copy2(os.path.join(tdir, 'teacher.html'), tp)
            elif os.path.exists(tp): os.remove(tp)
    print('== COMMIT')
    if True:
        C['status'] = 'ready'; C['cover'] = cover
        if '--skip-review' in a: C['readyNote'] = 'made ready with --skip-review (built before codex-review existed)'
        json.dump(M, open(uj, 'w'), indent=1, ensure_ascii=False)
        if prev:
            run(f'rebuild previous {os.path.basename(prev)}', ['python3', f'{T}/build-page.py', prev])
            run('previous qa.js', ['node', f'{T}/qa.js', prev]); run('previous study.js', ['node', f'{T}/study.js', prev])
        run('rebuild this page (status ready)', ['python3', f'{T}/build-page.py', ch])
        if science: run('build-teacher', ['python3', f'{T}/build-teacher.py', U]); run('teacher-smoke', ['node', f'{T}/teacher-smoke.js', U])
        run('build-index', ['python3', f'{T}/build-index.py', root])
    print(f'READY: {os.path.relpath(ch, root)} (cover {cover})')

if __name__ == '__main__':
    main(sys.argv[1:])
