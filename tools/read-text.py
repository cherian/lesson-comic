#!/usr/bin/env python3
"""read-text.py <unit-dir>   (run AFTER extract.py)   Rebuilds each chapter's book text with spaces intact.
  work/chNN/read.txt = '[p. N]' (printed page) + paragraphs (for reading and copying quotes; bbox mode adds 'SIDEBAR: WORD: definition' lines)
  work/chNN/sr.txt   = the text align.py checks: page furniture removed, hyphenated line breaks re-joined, then 'Printed pages: ...'
                       (so page citations pass align.py's number check). extract.py's own text is kept once as sr.raw.txt.
Configured by unit.json "readText":
  {"mode": "layout", "offset": 14, "runningHeads": ["BOOK TITLE IN CAPS"], "footerRegex": "RobinsCRUSOE"}
      pdftotext -layout per page (Robinson Crusoe). Lines that are a footer, a page number, a running head (or a chapter title in caps)
      or 'C H A P T E R N' are dropped; ALL-CAPS illustration captions are kept (book text; a sentence split by one needs an align exception).
  {"mode": "bbox", "offset": 14, "bbox": {...}}
      pdftotext -bbox word boxes classified by word HEIGHT (Robin Hood: glossary sidebars sit beside the story text and -layout mixes them in).
      Defaults (override in "bbox"): body 13.5-16.4 pt (16.5 = chapter heading, excluded), sidebar 10.2-10.5 pt below y 45 (above = running head),
      drop cap > 60 pt (joined to the next story word), sidebar columns split at x 180, paragraph indent 25 pt.
offset = pdf page - printed page. The PDF is cached under work/.cache keyed to the zip's size and mtime (a replaced zip is re-read)."""
import html, json, os, re, subprocess, sys, zipfile

def setup(U):
    M = json.load(open(os.path.join(U, 'unit.json'))); R = M.get('readText')
    if not R: sys.exit('unit.json has no "readText" block (see read-text.py --help)')
    zp = os.path.join(U, M['zip']); sig = f'{os.path.getsize(zp)}-{int(os.path.getmtime(zp))}'
    os.makedirs(os.path.join(U, 'work', '.cache'), exist_ok=True)
    pdf = os.path.join(U, 'work', '.cache', f'{sig}__reader-{R["mode"]}.pdf')
    if not os.path.exists(pdf): open(pdf, 'wb').write(zipfile.ZipFile(zp).read(M['pdfs']['reader']))
    return M, R, pdf

def keep_raw(wdir):
    raw = os.path.join(wdir, 'sr.txt')
    if os.path.exists(raw) and not os.path.exists(os.path.join(wdir, 'sr.raw.txt')): os.rename(raw, os.path.join(wdir, 'sr.raw.txt'))
    return raw

def layout(U, M, R, pdf):
    OFF = R.get('offset', 0)
    HEADS = '|'.join(re.escape(h) for h in R.get('runningHeads', []) + [c['title'].upper() for c in M['chapters']])
    FOOT = R.get('footerRegex')
    for c in M['chapters']:
        if not c.get('readerPages'): continue
        a, b = c['readerPages']; out = []; srl = []
        wdir = os.path.join(U, 'work', 'ch%02d' % c['n']); os.makedirs(wdir, exist_ok=True); raw = keep_raw(wdir)
        for p in range(a, b + 1):
            t = subprocess.run(['pdftotext', '-layout', '-f', str(p), '-l', str(p), pdf, '-'], capture_output=True, text=True).stdout
            out.append(f'\n[p. {p - OFF}]\n')
            lines = []
            for ln in t.split('\n'):
                s = ln.strip()
                if (FOOT and re.match(FOOT, s)) or re.fullmatch(r'\d+', s) or re.fullmatch(r'(\d+\s+)?(' + HEADS + r')(\s+\d+)?', s) or re.fullmatch(r'C\s*H\s*A\s*P\s*T\s*E\s*R\s*\d+', s):
                    lines.append(''); continue
                lines.append(re.sub(r'\s{2,}', ' ', s))
            txt = '\n'.join(lines); srl.append(re.sub(r'(\w)-\n(\w)', r'\1\2', '\n'.join(x for x in lines if x)))
            txt = re.sub(r'(\w)-\n(\w)', r'\1\2', txt)
            paras = [re.sub(r'\s+', ' ', x).strip() for x in re.split(r'\n\s*\n', txt)]
            out.append('\n'.join(x for x in paras if x))
        open(os.path.join(wdir, 'read.txt'), 'w').write('\n'.join(out).strip() + '\n')
        open(raw, 'w').write('\n'.join(srl).strip() + '\n' + 'Printed pages: ' + ' '.join(str(p - OFF) for p in range(a, b + 1)) + '\n')
        print(c['n'], 'ok')

def bbox(U, M, R, pdf):
    OFF = R.get('offset', 0)
    B = {'body': [13.5, 16.4], 'exclude': [16.5], 'sidebar': [10.2, 10.5], 'sidebarMinY': 45, 'dropCap': 60, 'columnX': 180, 'indent': 25}
    B.update(R.get('bbox', {}))
    WRX = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
    def page_words(p):
        x = subprocess.run(['pdftotext', '-bbox', '-f', str(p), '-l', str(p), pdf, '-'], capture_output=True, text=True, check=True).stdout
        return [(float(a), float(b), float(c), float(d), html.unescape(w)) for a, b, c, d, w in WRX.findall(x)]
    def lines_of(words):
        rows = []
        for w in sorted(words, key=lambda w: (round(w[1]), w[0])):
            if rows and abs(rows[-1][0] - w[1]) < 3: rows[-1][1].append(w)
            else: rows.append([w[1], [w]])
        return [(min(x[0] for x in ws), ' '.join(x[4] for x in sorted(ws, key=lambda x: x[0]))) for _, ws in rows]
    def dehyphen(t): return re.sub(r'(\w)-\n(\w)', r'\1\2', re.sub('­\\s*', '', t))
    for c in M['chapters']:
        if not c.get('readerPages'): continue
        a, b = c['readerPages']; wdir = os.path.join(U, 'work', 'ch%02d' % c['n']); os.makedirs(wdir, exist_ok=True); raw = keep_raw(wdir)
        read, story, sides = [], [], []
        for p in range(a, b + 1):
            ws = page_words(p); h = lambda w: round(w[3] - w[1], 1)
            cap = [w for w in ws if h(w) > B['dropCap']]
            body = [w for w in ws if B['body'][0] <= h(w) <= B['body'][1] and h(w) not in B['exclude']]
            side = [w for w in ws if B['sidebar'][0] <= h(w) <= B['sidebar'][1] and w[1] > B['sidebarMinY']]
            if cap:
                d = cap[0]; nxt = min((w for w in body if w[0] > d[0] and w[1] >= d[1] - 2 and h(w) < 15), key=lambda w: (round(w[1]), w[0]), default=None)
                if nxt: body[body.index(nxt)] = (d[0], nxt[1], nxt[2], nxt[3], d[4] + nxt[4])
            ls = lines_of(body); left = min((x for x, _ in ls), default=0)
            story.append('\n'.join(t for _, t in ls))
            paras, cur = [], []
            for i, (x, t) in enumerate(ls):
                prev = ls[i - 1][1] if i else ''
                if cur and x - left > B['indent'] and re.search(r'[.!?”’:]$', prev): paras.append(' '.join(cur)); cur = []
                cur.append(t)
            if cur: paras.append(' '.join(cur))
            paras = [re.sub('­\\s*', '', q) for q in paras]
            paras = [re.sub(r'(\w)- (\w)', lambda m: m.group(1) + m.group(2) if m.group(2).islower() else m.group(0), q) for q in paras]
            sblock = []
            for col in ([w for w in side if w[0] < B['columnX']], [w for w in side if w[0] >= B['columnX']]):
                head = False
                for _, t in lines_of(col):
                    if re.fullmatch(r"[A-Z][A-Z' -]+", t):
                        if head: sblock[-1] = sblock[-1][:-1] + ('' if sblock[-1].endswith('-:') else ' ') + t + ':'
                        else: sblock.append(t + ':')
                        head = True
                    elif sblock: sblock[-1] += ' ' + t; head = False
            sblock = [re.sub(r'(\w)- (\w)', r'\1\2', re.sub(r'(\w)-: (\w)', r'\1\2:', s)) for s in sblock]
            sides += sblock
            read.append(f'\n[p. {p - OFF}]\n' + '\n'.join(paras) + ''.join(f'\nSIDEBAR: {s}' for s in sblock))
        open(os.path.join(wdir, 'read.txt'), 'w').write('\n'.join(read).strip() + '\n')
        open(raw, 'w').write(dehyphen('\n'.join(story)).strip() + '\n\n' + '\n'.join(sides) + '\nPrinted pages: ' + ' '.join(str(p - OFF) for p in range(a, b + 1)) + '\n')
        print(c['n'], 'ok', len(sides), 'sidebars')

if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
    U = sys.argv[1]; M, R, pdf = setup(U)
    {'layout': layout, 'bbox': bbox}[R['mode']](U, M, R, pdf)
