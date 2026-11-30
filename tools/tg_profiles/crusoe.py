#!/usr/bin/env python3
"""tg_extract.py <unit-dir>
Teacher's Guide (Kathy Sublette, 2003) -> per chapter work/chNN/tg.txt (that chapter's study questions + answers, then the vocabulary
list definitions and exercises) and work/tg-vocab.json (lists 2-4: words, definitions, fill-in items with official answers, the Reader
page/chapter of each book-quotation item). Run AFTER extract.py (which writes whole-page tg.txt).
Answer keys are transcribed from TG pp. 92-95 (pdf pages); each book-quotation item is verified by filling its blank(s) with the key and
finding the result in the Reader.
Chapters 1-6 (added after Ch7-13 were built) also get Vocabulary List 1 (TG pp. 64-70, key p. 92) in tg.txt, and Ch4-6 List 2 as well;
work/tg-vocab-ch01-06.json holds List 1 and the List 2 items whose book sentence is in Ch1-6. tg-vocab.json and the Ch7-13 tg.txt files are
unchanged (tg-vocab.json still maps items only to Ch7-13)."""
import json, os, re, subprocess, sys, zipfile
U = sys.argv[1]; M = json.load(open(os.path.join(U, 'unit.json'))); W = os.path.join(U, 'work')
z = zipfile.ZipFile(os.path.join(U, M['zip'])); TGP = os.path.join(W, '.cache', 'tg-layout.pdf'); RDP = os.path.join(W, '.cache', 'reader-layout.pdf')
if not os.path.exists(TGP): open(TGP, 'wb').write(z.read(M['pdfs']['teacher']))
if not os.path.exists(RDP): open(RDP, 'wb').write(z.read(M['pdfs']['reader']))
def pages(pdf, a, b, raw=False): return subprocess.run(['pdftotext'] + (['-raw'] if raw else ['-layout']) + ['-f', str(a), '-l', str(b), pdf, '-'], capture_output=True, text=True).stdout
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower().replace('’', "'"))
# ---- study questions + answers, cut at 'Chapter N' heading lines ----
ans_all = pages(TGP, 33, 63)
def chapter_block(txt, n):
    m = re.search(rf'(?m)^\s*Chapter {n}\s*$', txt); e = re.search(rf'(?m)^\s*Chapter {n + 1}\s*$', txt[m.end():]) if m else None
    return txt[m.start(): m.end() + e.start()] if m and e else (txt[m.start():] if m else '')
qs_all = pages(TGP, 19, 32)
def q_block(n):
    m = re.search(rf'Study Questions\s*[–-]\s*Chapter {n}\b', qs_all); e = re.search(r'Study Questions\s*[–-]\s*Chapter \d+', qs_all[m.end():])
    return qs_all[m.start(): m.end() + e.start()] if e else qs_all[m.start():]
# ---- vocabulary lists 2-4 ----
LISTS = {2: dict(pages=(71, 77), words='anguish bower covet dejected fortify idle infinite ingratitude providence rational reckoning remedy secure sow subtle',
                 ex1='E C F M A I L G B D J N K H O',
                 ex2='fortify ingratitude infinite rational subtle remedy anguish secure reckoning bower dejected covet providence sow idle',
                 ex3='fortify secure subtle providence rational reckoning dejected bower sow infinite anguish idle remedy covet ingratitude'),
         3: dict(pages=(78, 84), words='bemoan bolt brutality cutlass delusion enterprise hanker humble inhuman precautions rack retreat submission terror venture',
                 ex1='H G B D C M N I A L O E K F J',
                 ex2='precautions delusion bolted venture cutlasses humble enterprise brutality retreat racked bemoaning submission inhuman hankered terror',
                 ex3='enterprise venture bemoaning terror racked delusion inhuman brutality cutlass retreat bolted humble submission hankered precautions'),
         4: dict(pages=(85, 91), words='ambush conspiracy deceit ebb gallows incorrigible muse mutiny nimble relics rogue stave villainous volley wariness',
                 ex1='J C A O G E L N F I M B D K H',
                 ex2='wariness mutiny mused conspiracy ebb rogue villainous incorrigible volley gallows relics nimble deceit ambush stave',
                 ex3='deceit wariness nimble mutinied gallows mused stave conspiracy volley ebb rogue incorrigible villainous relics')}
def items(txt):
    """numbered items '1. ...' up to the next number; joins wrapped lines; drops page numbers."""
    txt = re.sub(r'(?m)^\s*\d+\s*$', '', txt); out = {}; cur = None
    for ln in txt.split('\n'):
        m = re.match(r'\s*(\d+)\.\s+(.*)', ln)
        m2 = re.match(r'\s*(\d+)\.\s+AND\s+(\d+)\.\s+(.*)', ln)
        if m2: cur = int(m2.group(2)); out[int(m2.group(1))] = m2.group(3).strip(); out[cur] = None; continue      # '7. AND 8.' = one sentence, two blanks
        if m and (cur is None or int(m.group(1)) == cur + 1): cur = int(m.group(1)); out[cur] = m.group(2).strip()
        elif cur is not None and ln.strip() and out.get(cur) is None: out[cur - 1] += ' ' + ln.strip()
        elif cur is not None and ln.strip(): out[cur] += ' ' + ln.strip()
    return {k: re.sub(r'\s+', ' ', v) for k, v in out.items() if v is not None}
def _clean(pg_txt):
    keep = []
    for ln in pg_txt.split('\n'):
        t = ln.strip()
        if re.match(r'RobinsCRUSOE', t) or re.fullmatch(r'\d+', t) or re.fullmatch(r'(\d+\s+)?[A-Z][A-Z ,.’\'-]+(\s+\d+)?', t): continue   # footer, page number, running head, CAPTION lines
        keep.append(t)
    return ' '.join(keep)
reader = pages(RDP, 15, 194, raw=True).split('\f'); CL = [norm(_clean(p)) for p in reader]      # index i -> pdf page 15+i
JOIN = ''; START = []
for i, c in enumerate(CL): START.append(len(JOIN)); JOIN += c
def find_page(s):
    """printed page where the (normalized) sentence starts; spans page breaks, captions and running heads."""
    k = norm(s); j = JOIN.find(k) if k else -1
    if j < 0: return None
    i = max(x for x in range(len(START)) if START[x] <= j); return 15 + i - 14
chap_in = lambda chs: (lambda pg: next((c['n'] for c in chs if pg is not None and c['readerPages'][0] - 14 <= pg <= c['readerPages'][1] - 14), None))
chap_of = chap_in([c for c in M['chapters'] if c['n'] >= 7])    # tg-vocab.json maps items to Ch7-13 only (as first built); Ch1-6: tg-vocab-ch01-06.json
chap_all = chap_in(M['chapters'])
# items whose TG quotation differs from this edition (checked by hand in read.txt, 2026-10-12): id -> printed page of the BOOK sentence
OVR = {'l2e3-9': 76, 'l2e3-10': 81, 'l3e3-1': 96, 'l3e3-4': 106, 'l3e3-15': 135, 'l4e3-8': 169, 'l4e3-13': 176}
def vocab_list(ln, d, chap_of, OVR=OVR):
    txt = pages(TGP, *d['pages']); words = d['words'].split()
    e1 = txt[txt.index('Exercise 1'): txt.index('Exercise 2')]; e2 = txt[txt.index('Exercise 2'): txt.index('Exercise 3')]; e3 = txt[txt.index('Exercise 3'):]
    defs = {}
    for m in re.finditer(r'(?m)^\s*_+\d+\.\s+\S+\s+([A-O])\.\s+(.*)$|^\s{20,}([a-z].*)$', e1):
        if m.group(1): last = m.group(1); defs[last] = m.group(2).strip()
        elif m.group(3) and defs: defs[last] += ' ' + m.group(3).strip()
    letters = d['ex1'].split(); L = {'words': [], 'ex2': [], 'ex3': []}
    for i, w in enumerate(words): L['words'].append({'w': w, 'def': defs.get(letters[i], '?')})
    I2 = items(e2.split('\n', 2)[2]); I3 = items(e3.split('\n', 2)[2])
    for i, a in enumerate(d['ex2'].split(), 1): L['ex2'].append({'id': f'l{ln}e2-{i}', 's': I2.get(i, '?'), 'a': [a]})
    keys3 = d['ex3'].split(); i = 0; num = 1
    while num <= len(keys3):
        s = I3.get(num, '?'); nb = len(re.findall(r'_{3,}', s))
        ans = keys3[num - 1: num - 1 + max(1, nb)]
        q = re.findall(r'"([^"]*)"|“([^”]*)”', s); quote = ' '.join(a or b for a, b in q)
        filled = quote; 
        for a in ans: filled = re.sub(r'_{3,}', a, filled, count=1)
        pg = find_page(filled) if filled else None
        if pg is None and f'l{ln}e3-{num}' in OVR: pg = OVR[f'l{ln}e3-{num}']; problems.append(f'list {ln} ex3 item {num}: TG wording differs from this edition; page set by hand ({pg}); use the BOOK sentence on the page')
        elif pg is None: problems.append(f'list {ln} ex3 item {num}: filled quotation not found in the Reader -> {filled[:90]}')
        L['ex3'].append({'id': f'l{ln}e3-{num}', 's': s, 'a': ans, 'quote': quote, 'pg': pg, 'ch': chap_of(pg)}); num += max(1, nb)
    return L
V = {'source': 'TG pp. 71-95 (pdf); keys transcribed from the Answers to Vocabulary Exercises', 'lists': {}}; problems = []
for ln, d in LISTS.items(): V['lists'][str(ln)] = vocab_list(ln, d, chap_of)
json.dump(V, open(os.path.join(W, 'tg-vocab.json'), 'w'), indent=1, ensure_ascii=False)
# ---- Chapters 1-6 (built after Ch7-13): Vocabulary List 1 (TG pp. 64-70, key p. 92) + the List 2 items that fall in Ch4-6 ----
LIST1 = dict(pages=(64, 70), words='calling cargo dismal embark integrity melancholy misery moderation prospect reflect repentance reproach salvage stow temperance',
             ex1='L C H K F B I A N E G O J D M',
             ex2='melancholy calling misery stow reflected cargo dismal salvage moderation integrity prospect embarked temperance repentance reproached',
             ex3='misery moderation temperance reflect reproached repentance melancholy calling integrity embarked cargo dismal prospect salvaging stow')
# List 1 items whose TG quotation cannot be matched automatically (unbalanced quote marks, the chapter title): printed page checked by hand in read.txt
# (List 2 items 2, 3, 5 are set here only, so tg-vocab.json keeps its original pg: null for them)
OVR16 = dict(OVR, **{'l1e3-1': 3, 'l1e3-3': 4, 'l1e3-4': 6, 'l1e3-7': 9, 'l1e3-8': 9, 'l1e3-9': 12, 'l1e3-14': 29, 'l2e3-2': 42, 'l2e3-3': 46, 'l2e3-5': 48})
early = [c for c in M['chapters'] if c['n'] <= 6]
if early:
    V1 = {'source': 'TG pp. 64-70 (List 1) and 71-77 (List 2, items in Ch1-6) (pdf); keys transcribed from the Answers to Vocabulary Exercises (TG p. 92-93). '
                    'tg-vocab.json keeps its Ch7-13 chapter mapping; this file maps the Ch1-6 items.', 'lists': {'1': vocab_list(1, LIST1, chap_all, OVR16)}}
    L2 = vocab_list(2, LISTS[2], chap_all, OVR16); V1['lists']['2'] = {'ex3': [it for it in L2['ex3'] if it['ch'] is not None and it['ch'] <= 6]}
    json.dump(V1, open(os.path.join(W, 'tg-vocab-ch01-06.json'), 'w'), indent=1, ensure_ascii=False)
vt = pages(TGP, 71, 95)                                                 # the lists, their exercises, and the answer key (TG pp. 92-95)
vkey = pages(TGP, 92, 95)
for c in M['chapters']:
    n = c['n']; d = os.path.join(W, 'ch%02d' % n); os.makedirs(d, exist_ok=True)
    if n >= 7: voc = '\n\n=== VOCABULARY LISTS 2-4 ===\n' + vt
    elif any(it['ch'] == n for it in V1['lists']['2']['ex3']): voc = '\n\n=== VOCABULARY LISTS 1-2 ===\n' + pages(TGP, 64, 77) + '\n=== ANSWERS TO VOCABULARY EXERCISES ===\n' + vkey
    else: voc = '\n\n=== VOCABULARY LIST 1 ===\n' + pages(TGP, 64, 70) + '\n=== ANSWERS TO VOCABULARY EXERCISES ===\n' + vkey
    open(os.path.join(d, 'tg.txt'), 'w').write(q_block(n) + '\n\n=== ANSWERS ===\n' + chapter_block(ans_all, n) + voc + '\n')
for p in dict.fromkeys(problems): print('PROBLEM', p)
if early:
    for ln, L in V1['lists'].items():
        for it in L['ex3']: print(f"ch1-6 list {ln} {it['id']:<10} ch{it['ch']} p.{it['pg']}  {it['a']}")
for ln, L in V['lists'].items():
    for it in L['ex3']: print(f"list {ln} {it['id']:<10} ch{it['ch']} p.{it['pg']}  {it['a']}")
print('wrote tg-vocab.json' + (', tg-vocab-ch01-06.json' if early else '') + ' and', len(M['chapters']), 'tg.txt files;', len(problems), 'problem(s)')
