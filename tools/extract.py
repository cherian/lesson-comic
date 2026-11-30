#!/usr/bin/env python3
"""Pull one chapter's source text out of the unit's PDFs.

  extract.py <unit-dir> <N>             -> work/chNN/{sr.txt,tg.txt,report.txt,assessment.txt}; prints the report
  extract.py <unit-dir> --index         -> prints heading pages for EVERY chapter found in the Reader and Teacher Guide
  extract.py <unit-dir> --index --write -> also fills readerPages/tgPages in unit.json (convention: [own heading page, next chapter's heading page])
  extract.py <unit-dir> --find "Title"  -> candidate heading pages for one title

Pages are PDF page numbers (not the book's printed numbers). Text is cut at the chapter's own heading and at the next chapter's heading
(or an end marker for the last chapter), so neighbouring chapters never leak in. Headings are matched with unit.json "sectionWord"
("Chapter", "Lesson", ...), case-insensitively, as 'Word N' alone on a line or 'Word N: Title'. Missing items (no activity page, no
timeline card) are reported as such; repeated items (two timeline cards) are all listed.
Optional unit.json keys: "trim": false (hand-set INCLUSIVE page ranges, no heading cuts), "endMarkers": {"reader": "Glossary", "teacher": "TEACHER RESOURCES|Teacher Resources"}.
Reader-only units (no "teacher" in unit.json "pdfs"; e.g. Robin Hood, whose Teacher's Guide is not in the CKLA format and is read by the unit's own work/tg_extract.py): tgPages are not needed, tg.txt is written
empty (align.py still opens it), and the report says there are no official keys or assessment.
"""
import hashlib, json, os, re, subprocess, sys, zipfile

unit_dir = os.path.abspath(sys.argv[1]); U = json.load(open(os.path.join(unit_dir, 'unit.json')))
cache = os.path.join(unit_dir, 'work', '.cache'); os.makedirs(cache, exist_ok=True)
WORD = re.escape(U.get('sectionWord', 'Chapter'))
END = {'reader': 'Glossary', 'teacher': 'TEACHER RESOURCES|Teacher Resources'}; END.update(U.get('endMarkers', {}))
TEACH = 'teacher' in U['pdfs']
zpath = os.path.join(unit_dir, U['zip']); SIG = f'{os.path.getsize(zpath)}-{int(os.path.getmtime(zpath))}'   # a replaced zip never reuses old PDFs

def pdf_path(key):
    name = U['pdfs'][key]; dest = os.path.join(cache, f'{SIG}__' + name.replace('/', '__'))      # full inner path: reader/text.pdf != teacher/text.pdf
    if not os.path.exists(dest):
        with zipfile.ZipFile(zpath) as z: open(dest, 'wb').write(z.read(name))
    return dest

_full = {}
def full_pages(key):
    """Whole PDF as a list of page texts (pdftotext -raw separates pages with form feeds)."""
    if key not in _full:
        out = subprocess.run(['pdftotext', '-raw', pdf_path(key), '-'], capture_output=True, text=True, check=True).stdout
        _full[key] = out.split('\f')
        if _full[key] and not _full[key][-1].strip(): _full[key].pop()
    return _full[key]

def first_nonempty_after(lines, i):
    for j in range(i + 1, min(i + 4, len(lines))):
        if lines[j].strip(): return lines[j].strip()
    return ''

def hrx(n=None, key='reader'):
    """Heading line: 'Word N' alone, or 'Word N: Title' / 'Word N. Title' / 'Word N - Title'.
    The word is matched EXACTLY as the book prints it, because the Teacher Guide also reprints Reader pages and mixed-case
    cross-references. Default: Reader uses sectionWord as written ("Chapter"), Teacher Guide uses it upper-cased ("CHAPTER").
    Override with unit.json "headingWords": {"reader": "Lesson", "teacher": "LESSON"}."""
    base = U.get('sectionWord', 'Chapter')
    words = {'reader': base, 'teacher': base.upper()}; words.update(U.get('headingWords', {}))
    return re.compile(rf'{re.escape(words[key])}\s*({n if n is not None else r"\d+"})(?:\s*[:.\-\u2013\u2014]\s*(.*))?')

def headings(key):
    """[(pdf_page, n, title)]. Table-of-contents entries are skipped (dot leaders or a trailing page number)."""
    found = []; rx = hrx(None, key)
    for pno, text in enumerate(full_pages(key), 1):
        lines = text.split('\n')
        for i, ln in enumerate(lines):
            m = rx.fullmatch(ln.strip())
            if not m: continue
            title = (m.group(2) or '').strip() or first_nonempty_after(lines, i)
            if '. .' in title or re.search(r'\.\s*\d+$', title) or len(title) > 60 or not title: continue
            found.append((pno, int(m.group(1)), title))
    return found

def index():
    return ({n: (p, t) for p, n, t in headings('reader')}, {n: (p, t) for p, n, t in headings('teacher')} if TEACH else {})

def trim(text, n, end_extra, key):
    lines = text.split('\n'); a, b = 0, len(lines); start, nxt = hrx(n, key), hrx(n + 1, key); extra = re.compile(end_extra)
    for i, ln in enumerate(lines):
        if start.fullmatch(ln.strip()): a = i; break
    for i in range(a + 1, len(lines)):
        if nxt.fullmatch(lines[i].strip()) or extra.fullmatch(lines[i].strip()): b = i; break
    return '\n'.join(lines[a:b])

def pages_text(key, a, b): return '\n'.join(full_pages(key)[a - 1:b])
ASSESS_Q = re.compile(r'^(\d{1,2})\.\s+(\S.*)')

if len(sys.argv) >= 3 and sys.argv[2] in ('--index', '--find'):
    sr, tg = index()
    if sys.argv[2] == '--find':
        t = sys.argv[3].lower()
        for n in sorted(set(sr) | set(tg)):
            if t in (sr.get(n, (0, ''))[1] + ' ' + tg.get(n, (0, ''))[1]).lower():
                print(f'{n}: reader heading pdf p{sr.get(n, ("?",))[0]}, teacher heading pdf p{tg.get(n, ("?",))[0]}  ("{sr.get(n, tg.get(n))[1]}")')
        sys.exit(0)
    print('n  title                         reader  teacher')
    for n in sorted(c['n'] for c in U['chapters']):
        print(f'{n:<2} {sr.get(n, ("?", ""))[1][:28]:<28}  {sr.get(n, ("?",))[0]!s:<6}  {tg.get(n, ("?",))[0]!s}')
    if '--write' in sys.argv:
        for c in U['chapters']:
            n = c['n']
            if n in sr and n + 1 in sr: c['readerPages'] = [sr[n][0], sr[n + 1][0]]
            if n in tg and n + 1 in tg: c['tgPages'] = [tg[n][0], tg[n + 1][0]]
        json.dump(U, open(os.path.join(unit_dir, 'unit.json'), 'w'), indent=1, ensure_ascii=False)
        print('unit.json updated. The LAST chapter needs its end page set by hand (the last page that is still the chapter, i.e. the page BEFORE the glossary / teacher resources start).')
    sys.exit(0)

n = int(sys.argv[2]); nn = f'ch{n:02d}'
C = next(c for c in U['chapters'] if c['n'] == n); work = os.path.join(unit_dir, 'work', nn); os.makedirs(work, exist_ok=True)
if not C.get('readerPages') or (TEACH and not C.get('tgPages')):
    sys.exit(f'chapter {n}: readerPages/tgPages missing in unit.json. Run: extract.py {unit_dir} --index --write')
if U.get('trim', True):
    sr = trim(pages_text('reader', *C['readerPages']), n, END['reader'], 'reader'); tg = trim(pages_text('teacher', *C['tgPages']), n, END['teacher'], 'teacher') if TEACH else ''
else:   # "trim": false in unit.json: the books have no 'Chapter N' heading lines to cut at (e.g. CKSci). Page ranges are INCLUSIVE and set by hand.
    sr = pages_text('reader', *C['readerPages']); tg = pages_text('teacher', *C['tgPages']) if TEACH else ''
open(os.path.join(work, 'sr.txt'), 'w').write(sr + '\n'); open(os.path.join(work, 'tg.txt'), 'w').write(tg + '\n')
word = U.get('sectionWord', 'Chapter'); rep = []
def add(s=''): rep.append(s)
head = ' '.join(sr.split('\n')[:4]).lower()
title_ok = (not U.get('trim', True)) or any(w.lower() in head for w in re.findall(r'[A-Za-z]{4,}', C['title']))
add(f'== {U["unit"]}, {word} {n}: {C["title"]} ==')
add(f'Reader text: {len(sr.splitlines())} lines (pdf p{C["readerPages"][0]}-{C["readerPages"][1]}); heading check: {"OK" if title_ok else "TITLE NOT FOUND AT START - CHECK PAGE RANGE"}')
if not TEACH:
    if U['pdfs'].get('teacherGuide'): add("\nTeacher's Guide (pdfs.teacherGuide) is not in the CKLA format: tg.txt is written empty here; run tg-text.py next.")
    else: add("\nNO TEACHER'S GUIDE configured (pdfs.teacher / pdfs.teacherGuide): no official keys or assessment. tg.txt is empty. Run find-sources.py: a guide may exist even if it is not listed.")
    open(os.path.join(work, 'assessment.txt'), 'w').write("No Teacher's Guide for this unit: no Unit Assessment.\n")
    out = '\n'.join(rep); open(os.path.join(work, 'report.txt'), 'w').write(out + '\n'); print(out); sys.exit(0)
add(f'Teacher text: {len(tg.splitlines())} lines (pdf p{C["tgPages"][0]}-{C["tgPages"][1]})')
m = re.search(r'The\s*Big\s*Question\s*:\s*(.*?)\s*Primary\s*Focus', tg, re.S | re.I)
add('\nBIG QUESTION: ' + (' '.join(m.group(1).split()) if m else '(none found: build NO Big Question box unless the book has one)'))
m = re.search(r'Primary\s*Focus\s*Objectives\s*(.*?)\s*What\s*Teachers', tg, re.S | re.I)
add('OBJECTIVES: ' + (' '.join(m.group(1).split()) if m else '(none found)'))
# vocabulary: entries start 'word, n.' (spaces may be collapsed) and run until 'Example'/'Variation'
m = re.search(r'Core\s*Vocabulary\s*\((.*?)The\s*Core\s*Lesson', tg, re.S | re.I)
add('\nCORE VOCABULARY (definitions may have lost their spaces in the PDF; check each against the Reader before using):')
if m:
    ent = re.compile(r'^[\u201c"]?([A-Za-z][A-Za-z\' -]{0,40}?),[\u201d"]?,?\s*\(?(n|v|adj|adv|phrase)\)?[.,]\s*(.*)')
    entries = []; cur = None
    for ln in m.group(1).split('\n'):
        s = ln.strip(); e = ent.match(s)
        if e: cur = [e.group(1), e.group(2), e.group(3)]; entries.append(cur)
        elif re.match(r'(?i)(example|variation)', s): cur = None
        elif cur and s: cur[2] += ' ' + s
    for w, pos, d in entries: add(f'  {w} ({pos}.): ' + re.sub(r'\s*\(\d+\)\s*$', '', d.strip()))
    nex = len(re.findall(r'(?im)^\s*example', m.group(1))); headw = sum(1 for e in entries if re.search(r'\(\d+\)\s*$', e[2]))
    add(f'  [{len(entries)} entries parsed, {headw} with a Reader page number, {nex} "Example" lines in the book: ' + ('match]' if nex == headw else 'MISMATCH - some entries were missed or merged, read tg.txt]'))
else: add('  (none found)')
tgpages = full_pages('teacher'); tgall = '\n'.join(tgpages)
aps = sorted(set(re.findall(rf'Activity Page {n}\.\d+', tgall)))
add('\nACTIVITY PAGES: ' + (', '.join(aps) if aps else 'none for this chapter'))
for ap in aps:
    code = ap.replace('Activity Page ', 'AP ')
    got = False
    for mm in re.finditer(r'\(' + re.escape(code) + r'\)\s*\n\s*1\.', tgall):
        blk = tgall[mm.start():mm.start() + 900].split('\n')[1:]; out = []
        for ln in blk:
            if re.search(r'\(AP \d+\.\d+\)', ln) or re.search(r'MEDIEVAL EUROPE|Fiction Excerpts|^\s*Unit Assessment', ln): break
            if ln.strip(): out.append(ln.strip())
        add(f'  OFFICIAL ANSWER KEY for {code}: ' + ' | '.join(out)); got = True
    if not got: add(f'  (no answer key found for {code}: read the Teacher Guide answer-key page)')
tl = '\n'.join(full_pages('timeline')) if 'timeline' in U['pdfs'] else ''
cards = re.findall(rf'(?:{WORD}|{WORD.upper()})\s*{n}: [^\n]*\n(.*?)(?=\n(?:{WORD}|{WORD.upper()})\s*\d+:|\Z)', tl, re.S)
add(f'\nTIMELINE CARDS: {len(cards)}' + (' (none for this chapter)' if not cards else ''))
for c in cards: add('  - ' + ' '.join(re.sub(r'(?i)medieval\s*europe', ' ', c).split()))
# unit assessment: list EVERY question with its official answer; chapter mapping is a human decision
keypg = next((pg for pg in tgpages if re.search(r'Answer\s*Key', pg) and len(re.findall(r'\b\d{1,2}\.\s*[a-j](?:,\s*[a-j])*(?=\s|$)', pg)) >= 10), '')
ukey = {int(a): b for a, b in re.findall(r'(\d{1,2})\.\s*([a-j](?:,\s*[a-j])*)(?=\s|$)', re.split(r'Activity\s*Pages', keypg)[0])}
alo = next((i for i, pg in enumerate(tgpages, 1) if 'Circle the letter' in pg), None); aq = []
if alo:
    for pno in range(alo, min(alo + 10, len(tgpages) + 1)):
        for ln in tgpages[pno - 1].split('\n'):
            q = ASSESS_Q.match(ln.strip())
            if q and int(q.group(1)) <= 60: aq.append((int(q.group(1)), pno, q.group(2)))
title_words = [w.lower() for w in re.findall(r'[A-Za-z]{4,}', C['title'])]
with open(os.path.join(work, 'assessment.txt'), 'w') as f:
    f.write('Every Unit Assessment question (first line only) with the OFFICIAL answer. Decide by reading which ones test this chapter.\n')
    for qn, pno, stem in aq: f.write(f'Q{qn} (pdf p{pno}) [official: {ukey.get(qn, "?")}]  {stem[:140]}\n')
add(f'\nUNIT ASSESSMENT: {len(aq)} questions listed in work/{nn}/assessment.txt, {len(ukey)} official answers found. Likely about this chapter (title words in the question):')
likely = [(qn, p, s) for qn, p, s in aq if any(w in s.lower() for w in title_words)]
for qn, p, s in likely: add(f'  Q{qn} [OFFICIAL ANSWER: {ukey.get(qn, "?")}] {s[:120]}')
if not likely: add('  (none by title words; read assessment.txt and the Big Question)')
out = '\n'.join(rep); open(os.path.join(work, 'report.txt'), 'w').write(out + '\n'); print(out)
