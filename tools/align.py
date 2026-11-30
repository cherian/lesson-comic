#!/usr/bin/env python3
"""align.py <chapter-dir>  — does the page say only what the book says, and does it cover what the book tests?
FAILS (exit 1) on:
  - a panel with no 'book' field; a 'book' sentence (ANY length) not found in the Reader text (unless excepted by FULL-sentence hash)
  - a vocabulary definition that is not in the book text
  - a number in any page text (captions, dialogue, quiz, games, deep questions, alt text, legends...) that appears nowhere in the book
  - practice questions without `evidence`, or whose marked answer matches the evidence no better than a wrong option, or whose answer
    differs from the evidence by a negation ("not", "never"...)
  - picture questions whose correct panel's `book` does not contain the evidence, or whose wrong panels contain it too
  - games: order steps without evidence / year, in an order the years contradict; cause->effect pairs the evidence does not support;
    book quotes not in the Reader; comic-says with two names for one person
  - deep questions without enough levels, premises or checklist points, or citing pages outside the chapter
  - coverage gaps against work/chNN/keys.json (vocabulary, Big Question points, true/false count, timeline years)
  - science extras (all optional): traps (graded like quiz questions: evidence, marked answer, pg, panel), tryIt (evidence, pg), lab.says (verbatim evidence, no invented words),
    probes (grown-up page), panels with core:true (every section needs one); meta.requireRefs makes pg + panel mandatory on every quiz question and trap
  - reading extras (optional): fill (each blank's answer: book sentences must be in the Reader once filled; Teacher Guide items must match keys.json),
    qa (model answer source, checklist pages, 4 core questions)
  - the v2 STANDARD (set  meta.standard: 2): >=30 pictures, >=15 quiz questions, 4 deep-question levels, >=2 checkpoint questions per section,
    unless meta.countExceptions[<area>] gives a written reason. meta.targets {mc, tf, checkpoints} raises the minimums for a unit. Chapters without meta.standard get these as warnings only.
WRITES work/chNN/review.txt: every item, caption, dialogue line, explanation and checklist for the human sign-off.
Exceptions file (work/chNN/align-exceptions.txt), one per line:   kind|key|reason
  book|<printed key>|reason   num|<token>|reason   vocab|<word>|reason   evidence|<printed key>|reason   neg|<item id>|reason
"""
import hashlib, html, json, os, re, sys
from lesson_data import load_lesson
chapter_dir = os.path.abspath(sys.argv[1]); unit_dir = os.path.dirname(chapter_dir); nn = os.path.basename(chapter_dir)[:4]; work = os.path.join(unit_dir, 'work', nn)
L = load_lesson(chapter_dir)
sr = open(os.path.join(work, 'sr.txt'), encoding='utf-8').read(); tg = open(os.path.join(work, 'tg.txt'), encoding='utf-8').read()
keys = json.load(open(os.path.join(work, 'keys.json'))) if os.path.exists(os.path.join(work, 'keys.json')) else None
pins_f = os.path.join(work, 'maps.pins.json'); MAPS = json.load(open(pins_f)) if os.path.exists(pins_f) else {}
exc = {'book': {}, 'num': {}, 'vocab': {}, 'evidence': {}, 'neg': {}}
ef = os.path.join(work, 'align-exceptions.txt')
if os.path.exists(ef):
    for ln in open(ef, encoding='utf-8'):
        if ln.strip() and not ln.startswith('#'):
            k, key, why = [x.strip() for x in ln.split('|', 2)]; exc[k][key] = why
def plain(s): return html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))
def norm(s):
    """Letters+digits only, but numbers keep their shape so '1.5' != '15', '-10' != '10', '50%' != '50'."""
    s = plain(s).replace('’', "'").replace('‘', "'").replace('é', 'e').replace('ô', 'o')
    s = re.sub(r'(?<=\d)[.,](?=\d)', 'p', s)
    s = re.sub(r'(?<![\w])[-−–—](?=\d)', 'neg', s)
    s = re.sub(r'(?<=\d)/(?=\d)', 'over', s)
    for a, b in (('%', 'pct'), ('°', 'deg'), ('+', 'plus'), ('=', 'eq'), ('<', 'lt'), ('>', 'gt'), ('×', 'times'), ('÷', 'div')): s = s.replace(a, b)
    return re.sub(r'[^a-z0-9]', '', s.lower())
def key_of(s): n = norm(s); return n[:24] + '-' + hashlib.sha1(n.encode()).hexdigest()[:8]
SR, TG = norm(sr), norm(tg); BOOK = SR + ' ' + TG
fails = []; warns = []; used = []
def accept(kind, key):
    if key in exc[kind]: used.append(f'{kind} {key}: {exc[kind][key]}'); return True
    return False
def in_book(s, kind='evidence'):
    """True if s is verbatim in the Reader, or is an excepted split sentence."""
    return norm(s) in SR or accept(kind, key_of(s))
NUM = re.compile(r'\d[\d,.]*\d|\d')
def numtoks(t): return {x.rstrip('.,') for x in NUM.findall(plain(t)) if len(re.sub(r'\D', '', x)) >= 2 or re.search(r'[.,]', x.rstrip('.,'))}
STD = int((L.get('meta') or {}).get('standard', 1)); CX = (L.get('meta') or {}).get('countExceptions', {})
def rule(ok, area, msg):
    """A count/standard rule: fails (standard 2) unless a written reason exists; a warning for legacy chapters."""
    if ok: return
    if CX.get(area, '').strip(): used.append(f'count {area}: {CX[area]}'); return
    (fails if STD >= 2 else warns).append(msg + ('' if STD >= 2 else '   [warning only: chapter is not on standard 2]'))
# ---- 1-2: book sentences + vocabulary definitions ----
books = [(p.get('n', i + 1), p.get('book')) for i, p in enumerate(L['panels'])]
if not any(b for _, b in books): fails.append('no panel has a "book" field')
for n, b in books:
    if not b: fails.append(f'panel {n}: no "book" field'); continue
    for s in re.split(r'(?<=[.!?])\s+(?=[A-Z&"“])|(?<=”)\s+(?=[A-Z])', plain(b)):
        s = s.strip()
        if len(s) < 3 or norm(s) in SR: continue
        key = key_of(s)
        if accept('book', key): continue
        fails.append(f'panel {n}: book sentence not found in the Reader text -> "{s[:90]}"   (after reading it in sr.txt, accept with:  book|{key}|reason)')
for k, v in L.get('vocab', {}).items():
    for sent in [x.strip() for x in re.split(r'(?<=[.!?])\s+', plain(v['d'])) if len(x.strip()) > 2]:
        if norm(sent) not in BOOK and not accept('vocab', k): fails.append(f'vocabulary "{k}": the definition sentence "{sent[:70]}" is not in the book text   (accept the whole entry with  vocab|{k}|reason)'); break
# ---- items: gather, ids, sections ----
SEC = set((L.get('sections') or {}).keys()); SECP = {p.get('sec') for p in L['panels'] if p.get('sec')}
mc = (L.get('mc') or {}).get('items', []); tfs = (L.get('tf') or {}).get('items', []); traps = L.get('traps', [])
answers = (keys or {}).get('answers', {}); ids = {}
def reg(i, where):
    if not i: fails.append(f'{where}: missing "id"'); return
    if i in ids: fails.append(f'{where}: id "{i}" is already used by {ids[i]}')
    ids[i] = where
V2 = STD >= 2 or (L.get('mc') or {}).get('mode') == 'boss' or (L.get('tf') or {}).get('mode') == 'fib'
for i, q in enumerate(mc):
    if q.get('id') or V2: reg(q.get('id'), f'quiz {i + 1}')
    if q.get('sec') and q['sec'] not in SEC: fails.append(f'quiz {i + 1}: sec "{q["sec"]}" is not one of the chapter sections')
for i, t in enumerate(traps): reg(t.get('id'), f'trap {i + 1}')
for i, t in enumerate(L.get('tryIt', [])): reg(t.get('id'), f'try-it {i + 1}')
for i, t in enumerate(L.get('probes', [])): reg(t.get('id'), f'probe {i + 1}')
for i, t in enumerate(tfs):
    m = t[3] if len(t) > 3 else {}
    if m.get('id') or V2: reg(m.get('id'), f'true/false {i + 1}')
    if m.get('sec') and m['sec'] not in SEC: fails.append(f'true/false {i + 1}: sec "{m["sec"]}" is not one of the chapter sections')
def panel_book(n):
    p = next((p for p in L['panels'] if p.get('n') == n), None); return norm(p.get('book', '')) if p else None
# generated game ids share the same storage namespace as questions
_O, _C, _S = L.get('order'), L.get('cause'), L.get('comicSays')
if _O and len(_O.get('steps', [])) >= 3: reg('order-1', 'the order game')
if L.get('matchWords') is True and len(L.get('cards', [])) >= 3: reg('match-words', 'the word-match game')
if _C and len(_C) >= 3: reg('match-cause', 'the cause-and-effect game')
for _x in (_S or {}).get('panels', []): reg(f'says-{_x[0] if isinstance(_x, list) else _x}-{(_x[1] if isinstance(_x, list) else 0) + 1}', 'a who-says-it question')
# ---- 3b: quiz answers must be provable from the Reader ----
NEG = {'not', 'never', 'no', 'none', 'nobody', 'nothing', 'neither', 'nor', 'cannot', 'without'}
def negs(s): return sum(1 for w in re.findall(r"[a-z']+", plain(s).lower().replace('\u2019', "'")) if w in NEG or w.endswith("n't"))
STOP = set('the and was were for with from that this his her they their are not but who what which when where how did does into about than then them have has had its our your you can all any one out'.split())
tok = lambda s: {w for w in re.findall(r"[a-z0-9']+", plain(s).lower()) if (len(w) >= 3 or w.isdigit()) and w not in STOP}
BOOKWORDS = set(re.findall(r"[a-z]{3,}", plain(sr + ' ' + tg).lower()))
EXPLAIN_OK = set('because means mean therefore answer answers correct true false reason sentence sentences book reader reads says said tells told states state example also both only each every again looks look page pages chapter tell show shows showed shown assessment unit question questions practice activity never always puts put just still even much many more most less some takes took gave given'.split())
COMMON = set()
if (json.load(open(os.path.join(os.path.dirname(chapter_dir), 'unit.json'))) or {}).get('alignCommonWords') is True:      # opt-in: exact matches only, never used for prefixes
    COMMON = {w for ln in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'references', 'common-words.txt')) if not ln.startswith('#') for w in ln.split()}
def unknown_words(txt, context=''):
    """Substantive words in txt that appear nowhere in the book, the question or the options: possible invented content."""
    known = BOOKWORDS | EXPLAIN_OK | set(re.findall(r"[a-z]{3,}", plain(context).lower()))
    out = set()
    for w in re.findall(r"[a-z]{4,}", plain(txt).lower()):
        if w in COMMON: continue
        if w in known or any(b.startswith(w[:max(4, len(w) - 3)]) for b in known): continue
        out.add(w)
    return sorted(out)
def soft(msg): (fails if STD >= 2 else warns).append(msg + ('' if STD >= 2 else '   [warning only: chapter is not on standard 2]'))
def is_pic(o): return isinstance(o, dict) and 'panel' in o
for i, q in enumerate(mc + traps):
    qid = q.get('id', f'quiz {i + 1}')
    right = q['a'] if isinstance(q['a'], list) else [q['a']]
    _u = unknown_words(q.get('why', ''), q['q'] + ' ' + ' '.join(o for o in q['o'] if isinstance(o, str)))
    if _u: soft(f'{qid}: the explanation shown to the child uses words found nowhere in the book, the question or the options: {_u} (invented content? accept by rewording)')
    if q.get('src') == 'Unit test':
        if answers and qid in answers and answers[qid] != q['a']: fails.append(f'{qid}: data.js answer {q["a"]} differs from the official key {answers[qid]}')
        continue
    ev = q.get('evidence')
    if not ev: fails.append(f'{qid}: practice question has no "evidence" (a sentence from the Reader that proves the right answer)'); continue
    if not in_book(ev): fails.append(f'{qid}: evidence sentence is not in the Reader -> "{plain(ev)[:80]}"   (accept with  evidence|{key_of(ev)}|reason)'); continue
    pics = [is_pic(o) for o in q['o']]
    if any(pics):
        if not all(pics): fails.append(f'{qid}: picture options cannot be mixed with text options'); continue
        for j, o in enumerate(q['o']):
            pb = panel_book(o['panel'])
            if pb is None: fails.append(f'{qid}: option {j + 1} points at panel {o["panel"]}, which does not exist'); continue
            has = norm(ev) in pb or accept('evidence', key_of(ev)) and norm(ev)[:30] in pb
            if j in right and not has: fails.append(f'{qid}: the marked panel {o["panel"]} does not contain the evidence sentence in its "book" quote (pictures may only be asked about what the BOOK says)')
            if j not in right and norm(ev) in pb: fails.append(f'{qid}: wrong option panel {o["panel"]} ALSO contains the evidence sentence, so the question is ambiguous')
        continue
    et = tok(ev); score = lambda o: len(tok(o) & et) / max(1, len(tok(o)))
    best_wrong = max([score(o) for j, o in enumerate(q['o']) if j not in right] or [0])
    for j in right:
        if score(q['o'][j]) <= best_wrong: fails.append(f'{qid}: the marked answer "{plain(q["o"][j])[:50]}" does not match the Reader evidence better than a wrong option does ({score(q["o"][j]):.2f} vs {best_wrong:.2f}); is the answer key wrong?')
        if not numtoks(q['o'][j]) <= numtoks(ev): fails.append(f'{qid}: the marked answer has the number(s) {sorted(numtoks(q["o"][j]) - numtoks(ev))} that its evidence does not')
        if negs(q['o'][j]) != negs(ev) and not accept('neg', qid): fails.append(f'{qid}: the marked answer "{plain(q["o"][j])[:50]}" and the evidence differ by a negation (not/never/no); check the meaning by hand   (accept with  neg|{qid}|reason)')
for i, t in enumerate(tfs):
    m = t[3] if len(t) > 3 else {}; tid = m.get('id', f'true/false {i + 1}'); official = tid in answers
    _u = unknown_words(t[2], t[0])
    if _u: soft(f'{tid}: the explanation shown to the child uses words found nowhere in the book or the statement: {_u}')
    if official and answers[tid] != t[1]: fails.append(f'{tid}: data.js says {t[1]} but the official key says {answers[tid]}')
    if (L.get('tf') or {}).get('mode') == 'fib' and not re.search(r'\bpp?\.\s*\d', t[2]): fails.append(f'{tid}: the explanation must cite a Reader page, like "(p. 38)"')
    if not official and (L.get('tf') or {}).get('mode') == 'fib':
        ev = m.get('evidence')
        if not ev: fails.append(f'{tid}: extra Fact-or-Fib item needs "evidence" (a Reader sentence); only official activity-page items may omit it'); continue
        if not in_book(ev): fails.append(f'{tid}: evidence is not in the Reader -> "{plain(ev)[:80]}"   (accept with  evidence|{key_of(ev)}|reason)'); continue
        if t[1] is True and not numtoks(t[0]) <= numtoks(ev): fails.append(f'{tid}: a TRUE statement has the number(s) {sorted(numtoks(t[0]) - numtoks(ev))} that its evidence does not (is the answer wrong?)')
        if t[1] is True and negs(t[0]) != negs(ev) and not accept('neg', tid): fails.append(f'{tid}: a TRUE statement and its evidence differ by a negation; check by hand   (accept with  neg|{tid}|reason)')
pg0, pg1 = [int(x) for x in re.findall(r'\d+', (L.get('meta') or {}).get('pages', '0 0'))[:2]] if re.findall(r'\d+', (L.get('meta') or {}).get('pages', '')) else (0, 10 ** 6)
PG0, PG1 = pg0, pg1

# ---- science extras: references, trap cards, try-it, lab readouts, probes, quick-path panels ----
PGS = [int(x) for x in re.findall(r'\d+', (L.get('meta') or {}).get('pages', ''))[:2]] or [0, 10 ** 6]
def pg_ok(v): 
    nums = [int(x) for x in re.findall(r'\d+', str(v))]
    return bool(nums) and all(PGS[0] <= x <= PGS[-1] for x in nums)
NP = len(L['panels'])
if (L.get('meta') or {}).get('requireRefs'):
    for q in mc + traps:
        if not pg_ok(q.get('pg')): fails.append(f'{q.get("id")}: needs "pg" inside the chapter pages (meta.requireRefs) -> {q.get("pg")!r}')
        if not isinstance(q.get('panel'), int) or not 1 <= q['panel'] <= NP: fails.append(f'{q.get("id")}: needs "panel" (the comic panel that teaches it, 1-{NP}) -> {q.get("panel")!r}')
for t in traps:
    if not t.get('myth'): fails.append(f'{t.get("id")}: a trap needs "myth" (the common wrong idea, in the child\'s words)')
    if t.get('sec'): fails.append(f'{t.get("id")}: traps do not take "sec" (they are not checkpoint questions)')
for t in L.get('tryIt', []):
    tid = t.get('id')
    if not t.get('steps') or not t.get('look') or not t.get('title'): fails.append(f'{tid}: try-it needs title, steps and look')
    if t.get('sec') and t['sec'] not in SEC: fails.append(f'{tid}: sec "{t["sec"]}" is not a chapter section')
    if not t.get('evidence') or not in_book(t['evidence']): fails.append(f'{tid}: evidence missing or not in the Reader (the result she should notice must be a Reader sentence) -> "{plain(t.get("evidence", ""))[:70]}"')
    if not pg_ok(t.get('pg')): fails.append(f'{tid}: pg outside the chapter')
    _u = unknown_words(t.get('look', ''), t.get('evidence', ''))
    if _u: soft(f'{tid}: try-it text uses words found nowhere in the book: {_u}')
    if negs(t.get('look', '')) != negs(t.get('evidence', '')) and not accept('neg', tid): fails.append(f'{tid}: the "look" text and its evidence differ by a negation (not/never/no); a paraphrase must not flip the meaning   (accept with  neg|{tid}|reason after reading both)')
MS = (L.get('matchSound') or {}).get('items', [])                     # "match the sound": the marked wave line must BE the sound that plays
for m in MS:
    mid_ = m.get('id', '?'); o_ = m.get('o', []); a_ = m.get('a'); reg(m.get('id'), f'match the sound {mid_}')
    if not isinstance(a_, int) or not 0 <= a_ < len(o_): fails.append(f'{mid_}: answer index {a_!r} is not an option'); continue
    snd_ = m.get('sound') or {}
    for d_ in [snd_] + list(o_):
        if not (isinstance(d_, dict) and isinstance(d_.get('n'), int) and 2 <= d_['n'] <= 8 and isinstance(d_.get('vol'), (int, float)) and 0 <= d_['vol'] <= 100): fails.append(f'{mid_}: a sound must be {{n: whole number 2-8 (crests = n x 100 Hz), vol: 0-100}}, got {d_!r}')
    if not m.get('q') or not m.get('why'): fails.append(f'{mid_}: question or explanation missing')
    if (o_[a_].get('n'), o_[a_].get('vol')) != (snd_.get('n'), snd_.get('vol')): fails.append(f'{mid_}: the marked wave line {o_[a_]} is not the sound that plays {snd_}')
    if any((x.get('n'), x.get('vol')) == (snd_.get('n'), snd_.get('vol')) for i, x in enumerate(o_) if i != a_): fails.append(f'{mid_}: a wrong option is the same wave line as the sound')
    if not m.get('evidence') or not in_book(m['evidence']): fails.append(f'{mid_}: evidence missing or not in the Reader -> "{plain(m.get("evidence", ""))[:70]}"')
    if not pg_ok(m.get('pg')): fails.append(f'{mid_}: pg outside the chapter')
LAB = L.get('lab')
WHENS = {'water': {'height-high', 'height-low', 'wl-long', 'wl-short', 'tall-short', 'speed-fast', 'speed-slow'}, 'sound': {'loud', 'quiet', 'pitch-high', 'pitch-low'}, 'light': {'transparent', 'translucent', 'opaque', 'bright', 'dim'}}
if LAB:
    if LAB.get('sec') not in SEC: fails.append(f'lab: sec "{LAB.get("sec")}" is not a chapter section')
    seenw = set()
    for sy in LAB.get('says', []):
        if sy.get('when') not in WHENS.get(LAB.get('type'), set()): fails.append(f'lab says: unknown "when" {sy.get("when")!r} for a {LAB.get("type")!r} lab')
        seenw.add(sy.get('when'))
        if not sy.get('evidence') or not in_book(sy['evidence']): fails.append(f'lab says "{sy.get("when")}": evidence missing or not in the Reader -> "{plain(sy.get("evidence", ""))[:70]}"')
        if not pg_ok(sy.get('pg')): fails.append(f'lab says "{sy.get("when")}": pg outside the chapter')
        if not norm(sy.get('text', '')): fails.append(f'lab says "{sy.get("when")}": the readout text is empty')
        elif not in_book(sy.get('text', '')): fails.append(f'lab says "{sy.get("when")}": the readout shown to the child must be a sentence copied from the Reader (it is not) -> "{plain(sy.get("text", ""))[:70]}"')
        _u = unknown_words(sy.get('text', ''), sy.get('evidence', ''))
        if _u: fails.append(f'lab says "{sy.get("when")}": the readout uses words found nowhere in the book or its evidence: {_u}')
    need = WHENS.get(LAB.get('type'), set())
    if need - seenw: fails.append(f'lab is missing readouts for: {sorted(need - seenw)}')
for pr in L.get('probes', []):
    pid = pr.get('id')
    for f_ in ('ask', 'listenFor', 'commonWrong', 'fix', 'evidence'):
        if not pr.get(f_): fails.append(f'{pid}: probe needs "{f_}"')
    if pr.get('evidence') and not in_book(pr['evidence']): fails.append(f'{pid}: probe evidence not in the Reader -> "{plain(pr["evidence"])[:70]}"')
    if not isinstance(pr.get('panel'), int) or not 1 <= pr['panel'] <= NP: fails.append(f'{pid}: probe needs "panel" 1-{NP}')
    if not pg_ok(pr.get('pg')): fails.append(f'{pid}: probe pg outside the chapter')
core_secs = {p.get('sec') for p in L['panels'] if p.get('core')}
if core_secs:
    miss = sorted(s_ for s_ in SECP if s_ not in core_secs)
    if miss: fails.append(f'quick path: sections without a core panel: {miss}')
    if not 8 <= sum(1 for p in L['panels'] if p.get('core')) <= 16: warns.append(f'quick path has {sum(1 for p in L["panels"] if p.get("core"))} core panels; about 8 to 16 reads best')
# ---- games ----
O = L.get('order')
if O:
    st = O.get('steps', []); sids = set()
    if len(st) < 3: fails.append('order game needs at least 3 steps')
    for i, s in enumerate(st):
        if s.get('id') in sids: fails.append(f'order step {i + 1}: duplicate id'); 
        sids.add(s.get('id'))
        if not s.get('evidence') or not in_book(s['evidence']): fails.append(f'order step {i + 1} ("{s.get("text", "")[:40]}"): evidence missing or not in the Reader' + (f'   (accept with  evidence|{key_of(s["evidence"])}|reason)' if s.get('evidence') else ''))
        elif s.get('year') and str(s['year']) not in re.sub(r'\D+', ' ', plain(s['evidence'])).split() and str(s['year']) not in plain(s['evidence']): fails.append(f'order step {i + 1}: the year {s["year"]} does not appear in its evidence sentence')
        if i > 0:
            a, b = st[i - 1], s
            if a.get('year') and b.get('year'):
                if not a['year'] < b['year']: fails.append(f'order steps {i} and {i + 1}: the years contradict the order ({a["year"]} is not before {b["year"]}). "after" cannot override years. Page order is NOT time order.')
            elif b.get('after') != a.get('id'): fails.append(f'order steps {i} and {i + 1}: a step without a year needs "after":"{a.get("id")}" with evidence stating the order.')
C = L.get('cause')
if C:
    if len(C) < 3: fails.append('cause-and-effect game needs at least 3 pairs')
    for i, c in enumerate(C):
        if not c.get('evidence') or not in_book(c['evidence']): fails.append(f'cause {i + 1}: evidence missing or not in the Reader' + (f'   (accept with  evidence|{key_of(c["evidence"])}|reason)' if c.get('evidence') else '')); continue
        e = tok(c['evidence']); sc = lambda txt, cc: len(tok(txt) & tok(cc['evidence'])) / max(1, len(tok(txt)))
        for part in ('cause', 'effect'):
            mine = sc(c[part], c); other = max([sc(c[part], d) for j, d in enumerate(C) if j != i and d.get('evidence')] or [0])
            if mine <= 0 or mine < other: fails.append(f'cause {i + 1}: its {part} "{plain(c[part])[:50]}" matches another pair\'s evidence as well or better ({mine:.2f} vs {other:.2f}); mispaired?')
    for i, c in enumerate(C):
        if not c.get('evidence'): continue
        words = re.findall(r"[a-z0-9']+", plain(c['evidence']).lower()); ct, et = tok(c['cause']) - tok(c['effect']), tok(c['effect']) - tok(c['cause'])
        pc = min([k for k, w in enumerate(words) if w in ct] or [None], key=lambda v: 10 ** 9 if v is None else v); pe = min([k for k, w in enumerate(words) if w in et] or [None], key=lambda v: 10 ** 9 if v is None else v)
        if pc is None or pe is None: used.append(f'cause {i + 1}: direction not machine-checkable; confirm by reading ({plain(c["cause"])} => {plain(c["effect"])})'); continue
        if (pc < pe) == bool(c.get('effectFirst')): fails.append(f'cause {i + 1}: in the evidence the {"effect" if pc < pe else "cause"} comes first; ' + ('remove "effectFirst"' if c.get('effectFirst') else 'is the pair reversed? If the book states the effect first, set "effectFirst": true') + f' ("{plain(c["cause"])[:40]}" => "{plain(c["effect"])[:40]}")')
    if len({c['effect'] for c in C}) != len(C): fails.append('cause-and-effect game: two pairs share the same effect')
S_ = L.get('comicSays')
if S_:
    alias = S_.get('alias', {}); canon = lambda w: alias.get(w, w); whos = set()
    for x in S_.get('panels', []):
        n, k = (x if isinstance(x, list) else [x, 0]); p = next((p for p in L['panels'] if p.get('n') == n), None)
        if not p or k >= len(p['bubbles']): fails.append(f'comicSays: panel {n} bubble {k} does not exist'); continue
        whos.add(canon(p['bubbles'][k]['who']))
    if len(whos) < 2: fails.append('comicSays needs at least two different speakers')
    stem = lambda w: re.sub(r'[^a-z]', '', (w.split(',')[0].split() or [''])[0].lower())
    for a in sorted(whos):
        for b in sorted(whos):
            sa, sb = stem(a), stem(b)
            if a < b and sa and sb and (sa.startswith(sb) or sb.startswith(sa) or (len(sa) >= 5 and len(sb) >= 5 and sa[:5] == sb[:5])): fails.append(f'comicSays: "{a}" and "{b}" look like two names for one person (e.g. Charles / Charlemagne); add an alias')
    used.append('comicSays speakers (confirm each is one person): ' + ', '.join(sorted(whos)))
for i, bq in enumerate(L.get('bookQuotes', [])):
    reg(bq.get('id'), f'book quote {i + 1}')
    if not in_book(bq.get('quote', '')): fails.append(f'book quote {i + 1}: not found in the Reader -> "{plain(bq.get("quote", ""))[:70]}"   (accept with  evidence|{key_of(bq.get("quote", ""))}|reason)')
    if bq.get('who') not in bq.get('options', []) or len(set(bq.get('options', []))) < 2: fails.append(f'book quote {i + 1}: "who" must be one of at least 2 distinct options')
    at = bq.get('attribution', '')
    if not at or not in_book(at): fails.append(f'book quote {i + 1}: needs "attribution": a sentence copied from the Reader that names who said it')
    elif not (tok(bq.get('who', '')) & tok(at)): fails.append(f'book quote {i + 1}: the attribution sentence does not mention the speaker "{bq.get("who")}"')
    qn = [int(v) for v in re.findall(r'\d+', str(bq.get('pg', '')))]
    if not qn or any(v < PG0 or v > PG1 for v in qn): fails.append(f'book quote {i + 1}: page "{bq.get("pg")}" is outside the chapter (pp. {PG0}-{PG1})')
# ---- deep questions ----
LEVELS = {'why', 'compare', 'whatif', 'judge'}; seen_levels = set()
for i, d in enumerate(L.get('deep', [])):
    reg(d.get('id'), f'deep question {i + 1}'); seen_levels.add(d.get('level'))
    if d.get('level') not in LEVELS: fails.append(f'deep {d.get("id")}: level must be one of {sorted(LEVELS)}')
    if not d.get('starter') or not d.get('talk'): fails.append(f'deep {d.get("id")}: needs a sentence starter and a "talk about it" prompt')
    if not d.get('premises'): fails.append(f'deep {d.get("id")}: needs premises from the book')
    for x in d.get('premises', []):
        _u = unknown_words(x['text'])
        if _u: soft(f'deep {d.get("id")}: a "FROM THE BOOK" premise uses words found nowhere in the book: {_u}  -> "{plain(x["text"])[:60]}"')
    if len(d.get('look', [])) < 2: fails.append(f'deep {d.get("id")}: the "strong answer includes" checklist needs at least 2 points')
    for part, lst in (('premise', d.get('premises', [])), ('checklist point', d.get('look', []))):
        for x in lst:
            nums = [int(v) for v in re.findall(r'\d+', str(x.get('pg', '')))]
            if not nums or any(v < pg0 or v > pg1 for v in nums): fails.append(f'deep {d.get("id")}: a {part} cites page "{x.get("pg")}", outside the chapter (pp. {pg0}-{pg1})')
# ---- reading extras: word-bank fill-ins and Q&A paragraphs (optional) ----
FB = (L.get('fill') or {}).get('banks', []); FILLED = []
TGN = norm(tg)
for bk in FB:
    if not bk.get('id'): fails.append('fill: a word bank needs an "id"')
    answers_in_bank = []
    for it in bk.get('items', []):
        iid = it.get('id'); a_ = it.get('a') or []
        if not isinstance(a_, list) or not a_: fails.append(f'fill {iid}: "a" must be a list of the answer word(s), one per blank'); continue
        nb = len(re.findall(r'_{3,}', it.get('s', '')))
        if nb != len(a_): fails.append(f'fill {iid}: the sentence has {nb} blank(s) but {len(a_)} answer(s)')
        for k, w in enumerate(a_): reg(iid if len(a_) == 1 else f'{iid}-{k + 1}', f'fill blank {iid}'); answers_in_bank.append(w)
        filled = it.get('s', '')
        for w in a_: filled = re.sub(r'_{3,}', w, filled, count=1)
        FILLED.append((iid, filled, it))
        if it.get('src') == 'book':
            if not in_book(filled): fails.append(f'fill {iid}: with the answer(s) filled in, the sentence is not in the Reader -> "{plain(filled)[:80]}"   (accept with  evidence|{key_of(filled)}|reason)')
        elif it.get('src') == 'tg':
            if norm(re.sub(r'_{3,}', ' ', it.get('s', ''))) not in TGN and not all(norm(x) in TGN for x in re.split(r'_{3,}', it.get('s', '')) if norm(x)): fails.append(f'fill {iid}: src "tg" but the sentence is not in the Teacher Guide text -> "{plain(it.get("s", ""))[:80]}"')
        else: fails.append(f'fill {iid}: src must be "book" (the book\'s own sentence) or "tg" (a Teacher Guide exercise sentence)')
        if it.get('tg') or it.get('src') == 'tg':                     # every Teacher Guide item is checked against keys.json, label or not
            for k, w in enumerate(a_):
                bid = iid if len(a_) == 1 else f'{iid}-{k + 1}'
                if bid not in answers: fails.append(f'fill {bid}: refers to Teacher Guide item {it.get("tg", "(no tg label)")} but keys.json answers has no "{bid}"')
                elif answers[bid] != w: fails.append(f'fill {bid}: answer "{w}" differs from the Teacher Guide key "{answers[bid]}"')
        if not pg_ok(it.get('pg')): fails.append(f'fill {iid}: pg {it.get("pg")!r} is outside the chapter')
    if len(set(answers_in_bank)) != len(answers_in_bank): fails.append(f'fill bank {bk.get("id")}: the same answer word is used for two blanks; each word should fit one blank')
    for x in bk.get('extra', []):
        if x in answers_in_bank: fails.append(f'fill bank {bk.get("id")}: extra word "{x}" is also an answer')
for a_ in L.get('asides', []):                                        # "What Crusoe thinks, and what we know" notes: our framing, recorded in tg-edits.md
    reg('aside-' + str(a_.get('id')), 'an aside')
    if not any(p.get('n') == a_.get('after') for p in L['panels']): fails.append(f'aside {a_.get("id")}: "after" must be a panel number, got {a_.get("after")!r}')
    if not a_.get('title') or not a_.get('text'): fails.append(f'aside {a_.get("id")}: needs a title and text')
QA = (L.get('qa') or {}).get('items', [])
for q in QA:
    qid = q.get('id'); reg(qid, f'Q&A {qid}')
    if not q.get('q') or not q.get('model'): fails.append(f'qa {qid}: needs "q" and "model"')
    if q.get('modelSrc') not in ('tg', 'sample'): fails.append(f'qa {qid}: modelSrc must be "tg" (the Teacher Guide answer, edited only as recorded in tg-edits.md) or "sample" (written for this page when the guide says answers will vary)')
    if q.get('tgq') and norm(q.get('q', '')) not in TGN: fails.append(f'qa {qid}: says it is Teacher Guide question {q["tgq"]} but the question text is not in the Teacher Guide')
    if len(q.get('look', [])) < 2: fails.append(f'qa {qid}: the "Did you mention" checklist needs at least 2 points')
    for x in q.get('look', []):
        if not str(x.get('point') or '').strip(): fails.append(f'qa {qid}: a checklist point has no text')
        if not pg_ok(x.get('pg')): fails.append(f'qa {qid}: a checklist point cites page {x.get("pg")!r}, outside the chapter')
    _u = unknown_words(q.get('model', '') + ' ' + ' '.join(x.get('point', '') for x in q.get('look', [])), q.get('q', ''))
    if _u: soft(f'qa {qid}: the model answer or checklist uses words found nowhere in the book, the Teacher Guide or the question: {_u}')
if QA: rule(sum(1 for q in QA if q.get('core')) == 4, 'qa', f'{sum(1 for q in QA if q.get("core"))} core Q&A questions; the reading standard is 4 per chapter (the rest go under "More questions")')
# ---- coverage vs the official key file ----
if keys:
    have = set(L.get('vocab', {}))
    for w in keys.get('vocab', []):
        if w not in have: fails.append(f'vocabulary word "{w}" (required by the Teacher Guide) is not in data.js vocab')
        if w not in set(L.get('cards', [])): fails.append(f'vocabulary word "{w}" has no flip card')
        if not any(w in (p.get('vocab') or []) for p in L['panels']): fails.append(f'vocabulary word "{w}" is not taught on any panel')
    if 'bqPoints' in keys and len(L.get('bq', {}).get('reasons', [])) != keys['bqPoints']: fails.append(f'Big Question has {len(L.get("bq", {}).get("reasons", []))} reasons; the Teacher Guide lists {keys["bqPoints"]}')
    if 'tf' in keys:
        official_n = sum(1 for i, t in enumerate(tfs) if (t[3] if len(t) > 3 else {}).get('id') in answers) if answers else len(tfs)
        if official_n != len(keys['tf']) and not (answers and official_n == 0): fails.append(f'true/false has {official_n} official items; the activity page has {len(keys["tf"])}')
        if not answers and len(tfs) != len(keys['tf']): fails.append(f'true/false has {len(tfs)} items; the activity page has {len(keys["tf"])}')
    for y in keys.get('timelineYears', []):
        if not any(y in t['year'] for t in L.get('timeline', [])): fails.append(f'timeline year {y} from the Timeline card is missing')
    for i in keys.get('mc', {}):
        if (mc[int(i)] if int(i) < len(mc) else {}).get('src') != 'Unit test': fails.append(f'quiz item {int(i) + 1} has an official key but is not labeled "Unit test"')
    for aid in answers:
        if aid not in ids and aid not in [q.get('id') for q in mc] and not any((t[3] if len(t) > 3 else {}).get('id') == aid for t in tfs): fails.append(f'keys.json answers has "{aid}" but no item in data.js has that id')
else: fails.append('work/%s/keys.json is missing (official keys, vocabulary and Big Question count must be written down)' % nn)
# ---- the standard: counts ----
cps = {}
for q in mc: 
    if q.get('sec'): cps[q['sec']] = cps.get(q['sec'], 0) + 1
for t in tfs:
    s_ = (t[3] if len(t) > 3 else {}).get('sec')
    if s_: cps[s_] = cps.get(s_, 0) + 1
rule(len(L['panels']) >= 30, 'pictures', f'{len(L["panels"])} pictures; the standard is at least 30 (more is fine). Add section openers, zoom-ins on details the book names, or split dense pages; or record meta.countExceptions.pictures')
rule(len(mc) >= 15, 'mc', f'{len(mc)} quiz questions; the standard is at least 15')
rule(len(seen_levels & LEVELS) >= 4, 'deep', f'deep questions cover {len(seen_levels & LEVELS)} level(s); the standard is all 4 (why, compare, whatif, judge)')
rule(all(cps.get(s, 0) >= 2 for s in SECP), 'checkpoints', 'sections without 2+ checkpoint questions: ' + ', '.join(s for s in sorted(SECP) if cps.get(s, 0) < 2))
TG_ = (L.get('meta') or {}).get('targets') or {}                      # optional per-unit house targets (higher than the standard)
if 'mc' in TG_: rule(len(mc) >= TG_['mc'], 'mc', f'{len(mc)} quiz questions; this unit targets {TG_["mc"]} (record meta.countExceptions.mc if the book has no more distinct facts)')
if 'tf' in TG_: rule(len(tfs) >= TG_['tf'], 'tf', f'{len(tfs)} Fact or Fib items; this unit targets {TG_["tf"]} (or record meta.countExceptions.tf)')
if 'checkpoints' in TG_: rule(all(cps.get(s, 0) >= TG_['checkpoints'] for s in SECP), 'checkpoints', f'sections below {TG_["checkpoints"]} checkpoint questions: ' + ', '.join(f'{s} ({cps.get(s, 0)})' for s in sorted(SECP) if cps.get(s, 0) < TG_['checkpoints']))
# ---- numbers in ALL page text ----
texts = []
for p in L['panels']:
    n = p.get('n'); texts += [(f'panel {n} caption', p['caption']), (f'panel {n} test note', p.get('test', '')), (f'panel {n} alt text', p.get('alt', ''))] + [(f'panel {n} bubble', b['text']) for b in p['bubbles']]
for k, v in L.get('vocab', {}).items(): texts.append((f'vocabulary {k}', v['d']))
for mk, m in MAPS.items(): texts += [(f'map {mk} title', m['title'])] + [(f'map {mk} pin {pn[0]}', pn[3]) for pn in m['pins']]
for i, x in enumerate(tfs): texts.append((f'true/false {i + 1}', x[0] + ' ' + x[2]))
for i, t in enumerate(traps): texts.append((f'trap {i + 1}', t['q'] + ' ' + ' '.join(o for o in t['o'] if isinstance(o, str)) + ' ' + t['why'] + ' ' + t.get('myth', '')))
for i, t in enumerate(L.get('tryIt', [])): texts.append((f'try-it {i + 1}', ' '.join(t.get('steps', [])) + ' ' + t.get('look', '')))
for sy in (L.get('lab') or {}).get('says', []): texts.append((f'lab says {sy.get("when")}', sy.get('text', '')))
for m in MS: texts.append((f'match the sound {m.get("id")}', m.get('q', '') + ' ' + m.get('why', '')))
if MS: texts.append(('match the sound title/intro', (L.get('matchSound') or {}).get('title', '') + ' ' + (L.get('matchSound') or {}).get('intro', '')))
if L.get('lab'): texts.append(('lab text', ' '.join(L['lab'].get('tasks', [])) + ' ' + ' '.join((L['lab'].get('prompts') or {}).values())))
for i, t in enumerate(L.get('probes', [])): texts.append((f'probe {i + 1}', ' '.join(str(t.get(k, '')) for k in ('ask', 'listenFor', 'commonWrong', 'fix'))))
for i, q in enumerate(mc): texts.append((f'quiz {i + 1}', q['q'] + ' ' + ' '.join(o for o in q['o'] if isinstance(o, str)) + ' ' + q['why']))
if L.get('bq'): texts += [('big question', L['bq']['summary'])] + [('big question reason', ' '.join(map(str, r[:2]))) for r in L['bq']['reasons']]
if L.get('think'): texts += [('think', ' '.join(L['think']['clues']) + ' ' + L['think'].get('challenge', '') + ' ' + L['think'].get('hint', ''))]
if L.get('timeline'): texts += [('timeline', t['year'] + ' ' + t['text']) for t in L['timeline']]
if O: texts += [(f'order step {i + 1}', s['text'] + ' ' + s.get('yearText', '')) for i, s in enumerate(O['steps'])]
if C: texts += [(f'cause {i + 1}', c['cause'] + ' ' + c['effect']) for i, c in enumerate(C)]
for iid, filled, it in FILLED: texts.append((f'fill {iid}', filled))
for a_ in L.get('asides', []): texts.append((f'aside {a_.get("id")}', a_.get('title', '') + ' ' + a_.get('text', '')))
for q in QA: texts.append((f'qa {q.get("id")}', q.get('q', '') + ' ' + q.get('model', '') + ' ' + ' '.join(x.get('point', '') for x in q.get('look', []))))
for d in L.get('deep', []): texts.append((f'deep {d["id"]}', d['q'] + ' ' + d.get('starter', '') + ' ' + d.get('talk', '') + ' ' + ' '.join(x['text'] for x in d['premises']) + ' ' + ' '.join(x['point'] for x in d['look'])))
book_nums = numtoks(sr + ' ' + tg)
for where, t in texts:
    for num in sorted(numtoks(t)):
        if num in book_nums or accept('num', num): continue
        fails.append(f'{where}: the number {num} does not appear in the Reader or Teacher Guide   (add  num|{num}|reason  if it is a deliberate quiz distractor)')
# ---- review file for the human sign-off ----
vocab_words = set(re.findall(r"[a-z']+", plain(sr + ' ' + tg).lower())); unfamiliar = set()
for where, t in texts:
    if 'caption' in where or 'bubble' in where:
        for s in re.split(r'(?<=[.!?])\s+', plain(t)):
            for w in re.findall(r"\b[A-Z][a-z]{3,}\b", ' '.join(s.split()[1:])):
                if w.lower() not in vocab_words: unfamiliar.add(w)
with open(os.path.join(work, 'review.txt'), 'w', encoding='utf-8') as f:
    f.write('READ THESE. Machine checks prove where each item came from; only a human can confirm the marked answer is RIGHT.\n\n== QUIZ ITEMS (confirm every marked answer against the evidence) ==\n')
    for q in mc:
        f.write(f'[{q.get("id")}] {plain(q["q"])}\n'); a = q['a'] if isinstance(q['a'], list) else [q['a']]
        for j, o in enumerate(q['o']): f.write(f'   {"*" if j in a else " "} {plain(o) if isinstance(o, str) else "(picture: panel " + str(o["panel"]) + ")"}\n')
        f.write(f'   evidence: {plain(q.get("evidence", "(official item)"))}\n   explanation shown to the child: {plain(q.get("why", ""))}\n')
    for name_, items_ in (('TRAPS', traps),):
        if items_:
            f.write('\n== TRAPS ("Wait, is that true?"; confirm every marked answer) ==\n')
            for q in items_:
                f.write(f'[{q.get("id")}] myth: {plain(q.get("myth", ""))}\n   {plain(q["q"])}\n'); a = q['a'] if isinstance(q['a'], list) else [q['a']]
                for j, o in enumerate(q['o']): f.write(f'   {"*" if j in a else " "} {plain(o)}\n')
                f.write(f'   evidence: {plain(q.get("evidence", ""))} (p. {q.get("pg")}, panel {q.get("panel")})\n   explanation shown to the child: {plain(q.get("why", ""))}\n')
    if L.get('tryIt'):
        f.write('\n== TRY IT YOURSELF (safe to do alone? does the result match the Reader sentence?) ==\n')
        for t in L['tryIt']: f.write(f'[{t["id"]}] {plain(t["title"])}\n' + ''.join(f'   {i_ + 1}. {plain(x)}\n' for i_, x in enumerate(t['steps'])) + f'   notice: {plain(t["look"])}\n   evidence: {plain(t["evidence"])} (p. {t["pg"]})\n')
    if (L.get('lab') or {}).get('says'):
        f.write('\n== LAB READOUTS (shown when a slider reaches the condition) ==\n')
        for sy in L['lab']['says']: f.write(f'  [{sy["when"]}] {plain(sy["text"])} (p. {sy["pg"]})\n     evidence: {plain(sy["evidence"])}\n')
    if MS:
        f.write('\n== MATCH THE SOUND (the marked wave line must be the sound that plays) ==\n')
        f.write(f'title: {plain((L.get("matchSound") or {}).get("title", ""))}\nintro: {plain((L.get("matchSound") or {}).get("intro", ""))}\n')
        for m in MS: f.write(f'[{m.get("id")}] {plain(m.get("q", ""))}\n   plays: {m.get("sound")}  options: {m.get("o")}  marked: {m.get("a")}\n   explanation shown to the child: {plain(m.get("why", ""))}\n   evidence: {plain(m.get("evidence", ""))} (p. {m.get("pg")})\n')
    if L.get('probes'):
        f.write('\n== PROBES (grown-up page) ==\n')
        for pr in L['probes']: f.write(f'[{pr["id"]}] ask: {plain(pr["ask"])}\n   listen for: {plain(pr["listenFor"])}\n   common wrong: {plain(pr["commonWrong"])}\n   fix: {plain(pr["fix"])}\n   evidence: {plain(pr["evidence"])} (p. {pr["pg"]}, panel {pr["panel"]})\n')
    f.write('\n== FACT OR FIB ==\n')
    for t in tfs: f.write(f'[{(t[3] if len(t) > 3 else {}).get("id")}] {plain(t[0])}  -> {t[1]}   evidence: {plain((t[3] if len(t) > 3 else {}).get("evidence", "(official item)"))}\n')
    for name, items in (('ORDER', [(s['text'], s['evidence']) for s in (O or {}).get('steps', [])]), ('CAUSE -> EFFECT', [(c['cause'] + '  =>  ' + c['effect'], c['evidence']) for c in (C or [])])):
        if items:
            f.write(f'\n== {name} ==\n'); [f.write(f'  {plain(a)}\n     evidence: {plain(b)}\n') for a, b in items]
    if L.get('bookQuotes'):
        f.write('\n== BOOK QUOTES ("real words") ==\n'); [f.write(f'[{b["id"]}] "{plain(b["quote"])}" said by {b["who"]} (p. {b["pg"]})\n   attribution sentence: {plain(b.get("attribution", ""))}\n') for b in L['bookQuotes']]
    if FILLED:
        f.write('\n== FILL IN THE BLANKS (does each word fit ONLY its own blank? could another bank word fit too?) ==\n')
        for bk in FB: f.write(f'bank {bk.get("id")}: words = {sorted(set(sum([it["a"] for it in bk.get("items", [])], [])) | set(bk.get("extra", [])))}\n')
        for iid, filled, it in FILLED: f.write(f'[{iid}] ({it.get("src")}{", TG " + it["tg"] if it.get("tg") else ""}, p. {it.get("pg")}) {plain(it.get("s", ""))}\n   -> {it.get("a")}\n')
    if L.get('asides'):
        f.write('\n== ASIDES (our framing, not the book: is it fair, short, attributed to Crusoe, and recorded in tg-edits.md?) ==\n')
        for a_ in L['asides']: f.write(f'[{a_.get("id")}] after panel {a_.get("after")}: {plain(a_.get("title", ""))}: {plain(a_.get("text", ""))}\n')
    if QA:
        f.write('\n== Q&A PARAGRAPHS (is the model answer true to the BOOK? compare with the Teacher Guide original below) ==\n')
        for q in QA:
            f.write(f'[{q.get("id")}]{" CORE" if q.get("core") else ""} ({q.get("modelSrc")}) {plain(q.get("q", ""))}\n   model: {plain(q.get("model", ""))}\n' + ''.join(f'   mention: {plain(x["point"])} (p. {x["pg"]})\n' for x in q.get('look', [])))
            m_ = re.search(rf'(?ms)^\s*{q.get("tgq")}\.\s.*?(?=^\s*{(q.get("tgq") or 0) + 1}\.\s|=== VOCAB)', tg.split('=== ANSWERS ===')[-1]) if q.get('tgq') else None
            if m_: f.write('   TEACHER GUIDE ORIGINAL: ' + ' '.join(m_.group(0).split()) + '\n')
    f.write('\n== DEEP QUESTIONS ==\n'); [f.write(f'[{d["level"]}] {plain(d["q"])}\n' + ''.join(f'   premise: {plain(x["text"])} (p. {x["pg"]})\n' for x in d['premises']) + f'   starter: {plain(d.get("starter", ""))}\n' + ''.join(f'   checklist: {plain(x["point"])} (p. {x["pg"]})\n' for x in d['look']) + f'   talk: {plain(d.get("talk", ""))}\n') for d in L.get('deep', [])]
    f.write('\n== PANELS ==\n')
    for p in L['panels']:
        f.write(f'--- panel {p.get("n")} (Reader p. {p["pg"]})\n  caption: {plain(p["caption"])}\n  alt text: {plain(p.get("alt", ""))}\n')
        for b in p['bubbles']: f.write(f'  {b["who"]}: {plain(b["text"])}\n')
        if p.get('test'): f.write(f'  test note: {plain(p["test"])}\n')
    for where, t in texts:
        if where.startswith(('true/false', 'think', 'big question', 'vocabulary', 'map', 'timeline')): f.write(f'--- {where}: {plain(t)}\n')
    f.write('\nCapitalized words in captions/dialogue that appear nowhere in the book text (likely fine, e.g. "Sire", but confirm no invented facts):\n  ' + ', '.join(sorted(unfamiliar)) + '\n')
    f.write('\nExceptions applied / notes:\n' + ''.join('  ' + u + '\n' for u in used))
print(f'standard {STD}: checked {sum(1 for _, b in books if b)} book fields, {len(texts)} text blocks, {len(mc)} quiz + {len(tfs)} true/false + {len(traps)} trap items, {len(L.get("deep", []))} deep; exceptions used: {len(used)}; review: {os.path.relpath(os.path.join(work, "review.txt"))}')
for x in warns: print('WARN', x)
for x in fails: print('FAIL', x)
print('ALIGN PASSED' if not fails else f'ALIGN FAILED: {len(fails)} problem(s)'); sys.exit(1 if fails else 0)
