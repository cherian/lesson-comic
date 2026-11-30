#!/usr/bin/env python3
"""images.py <command> <chapter-dir> [args]   The ONE writer of work/chNN/images.json (picture lifecycle), under a file lock.

The pictures a chapter needs come from data.js: every panel whose img ends in .webp (SVG maps and diagrams are never generated).
Statuses: queued -> generating -> candidate -> accepted | deframed | redo (redo re-queues even if an older picture is promoted).

  init                       (re)build state from disk: promoted WebP = accepted, png in candidates/ = candidate, else queued
  status                     counts and slugs per status
  queue                      slugs to generate (queued + redo), in panel order; exits 2 if any has no scene in scenes.tsv
  mark <slug> <status> [--note text] [--provider p]       (used by genall.sh)
  sheet [--status candidate] [--out file.png]             2-column contact sheet(s) with slug labels; prints the paths
  borders [--status candidate]                            flags white margins / drawn frame lines
  accept <slug>...           promote the candidate (promote.sh) -> accepted
  deframe <slug>...          crop a white margin / frame line off the candidate (original kept in rejected/), promote -> deframed
  redo <slug>... --fix "text"   -> redo; appends the text to work/chNN/picfix.json[slug] (style.py adds it to that prompt)
  wait [--count N]           blocks until N candidates are waiting for review, or no genall.sh run is active; prints status
"""
import contextlib, fcntl, json, os, subprocess, sys, time
from datetime import datetime
from lesson_data import load_lesson

T = os.path.dirname(os.path.abspath(__file__))
ACCEPTED = ('accepted', 'deframed')

def paths(ch):
    ch = os.path.abspath(ch); nn = os.path.basename(ch)[:4]; w = os.path.join(os.path.dirname(ch), 'work', nn)
    return ch, w, os.path.join(w, 'images.json'), os.path.join(w, 'images.lock')

def lesson(ch):
    return load_lesson(ch)

def needed(ch):
    return [os.path.splitext(p['img'])[0] for p in lesson(ch)['panels'] if p['img'].endswith('.webp')]

@contextlib.contextmanager
def locked(ch):
    _, w, sf, lf = paths(ch); os.makedirs(w, exist_ok=True)
    with open(lf, 'w') as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        st = json.load(open(sf)) if os.path.exists(sf) else None
        box = [st]
        yield box
        if box[0] is not None:
            tmp = sf + '.tmp'; json.dump(box[0], open(tmp, 'w'), indent=1, sort_keys=True); os.replace(tmp, sf)

def scan(ch, st):
    ch, w, _, _ = paths(ch); st = st or {}
    for slug in needed(ch):
        e = st.get(slug, {}); cur = e.get('status')
        if cur == 'generating' and not genall_active(ch): e['status'] = cur = ('redo' if e.get('redo') else 'queued')   # interrupted run
        if e.get('redo') and cur not in ('candidate', 'generating'): e['status'] = 'redo'; continue   # keep redo until a NEW picture is accepted
        if cur in ACCEPTED + ('redo', 'generating'): continue
        if os.path.exists(os.path.join(w, 'candidates', slug + '.png')): s = 'candidate'
        elif os.path.exists(os.path.join(ch, slug + '.webp')): s = 'accepted'
        else: s = 'queued'
        st.setdefault(slug, {'tries': 0})['status'] = s
    for slug in [k for k in st if k not in needed(ch)]: del st[slug]       # panel removed from data.js
    return st

def setstat(st, slug, status, **kw):
    e = st.setdefault(slug, {'tries': 0}); e['status'] = status; e['ts'] = datetime.now().isoformat(timespec='seconds')
    if status == 'generating': e['tries'] = e.get('tries', 0) + 1
    if status == 'redo': e['redo'] = True
    if status in ACCEPTED: e.pop('redo', None)
    e.update({k: v for k, v in kw.items() if v is not None})

def by_status(st):
    out = {}
    for slug, e in st.items(): out.setdefault(e['status'], []).append(slug)
    return {k: sorted(v) for k, v in out.items()}

def genall_active(ch):
    pf = os.path.join(paths(ch)[1], 'logs', 'genall.pid')
    try: os.kill(int(open(pf).read().split()[0]), 0); return True
    except Exception: return False

def opt(args, name, default=None):
    if name in args:
        i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
    return default

def sheet(files, out):
    from PIL import Image, ImageDraw
    W = 640; ims = []
    for p in files:
        im = Image.open(p).convert('RGB'); im = im.resize((W, int(im.height * W / im.width))); ims.append((os.path.basename(p), im))
    H = max(i.height for _, i in ims) + 22; rows = (len(ims) + 1) // 2
    sh = Image.new('RGB', (W * 2, H * rows), 'white'); d = ImageDraw.Draw(sh)
    for k, (n, im) in enumerate(ims):
        x, y = (k % 2) * W, (k // 2) * H; sh.paste(im, (x, y + 22)); d.text((x + 6, y + 4), n, fill='black')
    sh.save(out)

def border_flags(p):
    from PIL import Image, ImageStat
    im = Image.open(p).convert('L'); w, h = im.size; flags = []
    for side, box in (('top', (0, 0, w, 4)), ('bottom', (0, h - 4, w, h)), ('left', (0, 0, 4, h)), ('right', (w - 4, 0, w, h))):
        st = ImageStat.Stat(im.crop(box))
        if st.mean[0] > 225 and st.stddev[0] < 25: flags.append(f'{side}:white')
    for side in ('top', 'bottom', 'left', 'right'):
        for d in range(6, 45):          # a drawn frame line 6-45px in; 3-5px hits are dark tree trunks at the edge (false positives)
            box = {'top': (int(w * .1), d, int(w * .9), d + 1), 'bottom': (int(w * .1), h - d - 1, int(w * .9), h - d),
                   'left': (d, int(h * .1), d + 1, int(h * .9)), 'right': (w - d - 1, int(h * .1), w - d, int(h * .9))}[side]
            st = ImageStat.Stat(im.crop(box))
            if st.mean[0] < 70 and st.stddev[0] < 22: flags.append(f'{side}:line@{d}'); break
    return flags

def deframe_file(p, rejdir):
    from PIL import Image, ImageStat
    im = Image.open(p).convert('RGB'); g = im.convert('L'); w, h = im.size; cut = {}
    for side in ('top', 'bottom', 'left', 'right'):
        lim = int((h if side in ('top', 'bottom') else w) * 0.08); d = 0
        while d < lim:
            box = {'top': (0, d, w, d + 1), 'bottom': (0, h - d - 1, w, h - d), 'left': (d, 0, d + 1, h), 'right': (w - d - 1, 0, w - d, h)}[side]
            st = ImageStat.Stat(g.crop(box)); m, sd = st.mean[0], st.stddev[0]
            if (m > 215 and sd < 30) or (m < 110 and sd < 40): d += 1
            else: break
        cut[side] = d + 3 if d else 0
    if not any(cut.values()): return None
    os.makedirs(rejdir, exist_ok=True)
    original = os.path.join(rejdir, os.path.splitext(os.path.basename(p))[0] + f'.{time.time_ns()}.framed-original.png')
    os.replace(p, original)
    im.crop((cut['left'], cut['top'], w - cut['right'], h - cut['bottom'])).resize((w, h), Image.LANCZOS).save(p)
    return cut

def main(argv):
    if len(argv) < 2: sys.exit(__doc__)
    cmd, ch, args = argv[0], argv[1], argv[2:]
    if any(p['img'].endswith('.png') for p in lesson(ch)['panels']):
        sys.exit('chapter still uses PNG panel names; run tools/migrate-webp.py <unit> first')
    ch, w, sf, _ = paths(ch); cand = os.path.join(w, 'candidates')
    if cmd in ('init', 'status', 'queue'):
        with locked(ch) as box:
            box[0] = scan(ch, box[0] if cmd != 'init' else None); st = box[0]
        if cmd == 'status':
            bs = by_status(st); print(' '.join(f'{k}={len(v)}' for k, v in sorted(bs.items())), f'(of {len(st)})')
            for k in ('candidate', 'redo', 'queued', 'generating'):
                if bs.get(k): print(f'  {k}: ' + ' '.join(bs[k]))
        elif cmd == 'queue':
            scenes = {l.split('\t', 1)[0] for l in open(os.path.join(w, 'scenes.tsv'), encoding='utf-8') if '\t' in l} if os.path.exists(os.path.join(w, 'scenes.tsv')) else set()
            q = [s for s in needed(ch) if st[s]['status'] in ('queued', 'redo')]
            missing = [s for s in q if s not in scenes]
            if missing: print('NO SCENE in scenes.tsv for: ' + ' '.join(missing), file=sys.stderr); sys.exit(2)
            print('\n'.join(q))
        return
    if cmd == 'mark':
        slug, status = args[0], args[1]; note = opt(args, '--note'); prov = opt(args, '--provider')
        with locked(ch) as box:
            box[0] = scan(ch, box[0]); setstat(box[0], slug, status, note=note, provider=prov)
        return
    if cmd in ('accept', 'deframe'):
        failed = False
        with locked(ch) as box:
            st = box[0] = scan(ch, box[0])
            for slug in args:
                p = os.path.join(cand, slug + '.png')
                if not os.path.exists(p): print(f'no candidate {slug}'); failed = True; continue
                status = 'accepted'
                if cmd == 'deframe':
                    cut = deframe_file(p, os.path.join(w, 'rejected')); status = 'deframed' if cut else 'accepted'
                    print(f'{slug}: ' + (f'cropped {cut}' if cut else 'nothing to crop'))
                r = subprocess.run([os.path.join(T, 'promote.sh'), ch, slug], capture_output=True, text=True)
                if r.returncode: print(r.stdout + r.stderr); failed = True; continue
                setstat(st, slug, status); print(f'{status} {slug}')
        if failed: raise SystemExit(1)
        return
    if cmd == 'redo':
        fix = opt(args, '--fix')
        with locked(ch) as box:
            st = box[0] = scan(ch, box[0])
            pf = os.path.join(w, 'picfix.json'); fixes = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else {}
            for slug in args:
                c = os.path.join(cand, slug + '.png')
                if os.path.exists(c):
                    os.makedirs(os.path.join(w, 'rejected'), exist_ok=True)
                    os.replace(c, os.path.join(w, 'rejected', f'{slug}.{datetime.now():%Y%m%d-%H%M%S}.png'))
                if fix and fix not in fixes.get(slug, ''): fixes[slug] = (fixes.get(slug, '') + ' ' + fix).strip()
                setstat(st, slug, 'redo', note=fix); print(f'redo {slug}')
            if fix: json.dump(fixes, open(pf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return
    if cmd in ('sheet', 'borders'):
        status = opt(args, '--status', 'candidate'); out = opt(args, '--out')
        with locked(ch) as box:
            st = box[0] = scan(ch, box[0])
        slugs = [s for s in needed(ch) if st[s]['status'] == status]
        files = [os.path.join(cand if status == 'candidate' else ch, s + ('.png' if status == 'candidate' else '.webp')) for s in slugs]
        files = [f for f in files if os.path.exists(f)]
        if not files: print(f'no {status} pictures'); return
        if cmd == 'borders':
            for f in files: fl = border_flags(f); print(('FRAME ' if fl else 'ok    ') + os.path.basename(f), ' '.join(fl))
            return
        out = out or os.path.join(w, 'review-sheet.png'); base = os.path.splitext(out)[0]; outs = []
        for i in range(0, len(files), 8):
            o = out if len(files) <= 8 else f'{base}-{i // 8 + 1}.png'; sheet(files[i:i + 8], o); outs.append(o)
        print('\n'.join(outs)); return
    if cmd == 'wait':
        n = int(opt(args, '--count', '1'))
        while True:
            with locked(ch) as box:
                st = box[0] = scan(ch, box[0])
            c = len(by_status(st).get('candidate', []))
            if c >= n or not genall_active(ch): break
            time.sleep(15)
        return main(['status', ch])
    sys.exit(f'unknown command {cmd}\n' + __doc__)

if __name__ == '__main__':
    main(sys.argv[1:])
