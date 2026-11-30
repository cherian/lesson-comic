#!/usr/bin/env python3
"""qa-check.py <unit-dir> <N> [--required]   (run after the chapter's data.js is built; exits 1 on any problem)
Proves Q&A sample answers (modelSrc "sample": written for this comic, not copied from a guide) against the book.
--required enforces evidence even for legacy units (use for changed chapters in CI).
Policy = unit.json "qaEvidence": "required" (new units; the template sets it) | "legacy" or absent (older units: skipped, exit 0).
  1. every SAMPLE Q&A item has supporting book sentences in work/chNN/qa-evidence.json  {qa-id: [[page, sentence], ...]}
     (a missing file or entry fails); Teacher's Guide model answers (modelSrc "tg") are checked only where evidence is given
  2. each sentence is in the book ON the printed page given (read.txt '[p. N]' blocks; a sentence may run onto the next page)
  3. every "double-quoted" phrase inside a model answer is in the book (words from the book, not invented quotes)
Only when everything passes, writes work/chNN/authoring-notes.md: the Q&A provenance table plus this chapter's align exceptions (what was written for this comic and why)."""
import argparse, json, os, re, sys
from lesson_data import load_lesson
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
parser.add_argument('unit_dir', metavar='UNIT_DIR', help='unit folder containing unit.json')
parser.add_argument('chapter_number', type=int, metavar='CHAPTER_NUMBER', help='chapter number from unit.json')
parser.add_argument('--required', action='store_true', help='enforce Q&A evidence checks even when qaEvidence is legacy (changed chapters in CI)')
args = parser.parse_args()
U, n = args.unit_dir, args.chapter_number; M = json.load(open(os.path.join(U, 'unit.json')))
if M.get('qaEvidence', 'legacy') == 'legacy' and not args.required: print('QA CHECK SKIPPED: unit.json qaEvidence is "legacy"'); sys.exit(0)
CIT = (M.get('teacherGuide') or {}).get('citation')
C = next(c for c in M['chapters'] if c['n'] == n); W = os.path.join(U, 'work', 'ch%02d' % n)
L = load_lesson(os.path.join(U, C['slug']))
if not (L.get('qa') or {}).get('items'): print('QA CHECK PASSED: this chapter has no Q&A items'); sys.exit(0)
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower().replace('’', "'"))
pages = {}
for blk in re.split(r'\n(?=\[p\. \d+\])', '\n' + open(os.path.join(W, 'read.txt')).read()):
    m = re.match(r'\s*\[p\. (\d+)\]', blk)
    if m: pages[int(m.group(1))] = norm(re.sub(r'(?m)^SIDEBAR: .*$', '', blk[m.end():]))   # sidebars sit between the halves of a sentence that crosses a page
book = ''.join(pages[p] for p in sorted(pages))
WORDS = ' '.join(re.findall(r"[a-z0-9']+", re.sub(r'(?m)^(SIDEBAR: |\[p\. \d+\])', ' ', open(os.path.join(W, 'read.txt')).read()).lower().replace('\u2019', "'")))   # word tokens: "Robin the Hood" must not match "Rob in the Hood"
EVF = os.path.join(W, 'qa-evidence.json')
need = [q['id'] for q in L.get('qa', {}).get('items', []) if q.get('modelSrc') == 'sample']
tg = sum(q.get('modelSrc') == 'tg' for q in L['qa']['items'])
if need and not os.path.exists(EVF): print(f'FAIL qa-evidence.json is missing (required for sample answers: {", ".join(need)})'); print('QA CHECK FAILED'); sys.exit(1)
ev = json.load(open(EVF)) if os.path.exists(EVF) else {}
fails = []; rows = []
QS = lambda q: '' if q.get('tgq') or not CIT else ' *(question written for this comic)*'
for q in L.get('qa', {}).get('items', []):
    qid = q['id']; items = ev.get(qid, [])
    label = qid + (' (core)' if q.get('core') else '') + ((' (TG model)' if q.get('modelSrc') == 'tg' else ' (sample)') if tg else '')
    if not items and q.get('modelSrc') == 'sample': fails.append(f'{qid}: no supporting book sentences in qa-evidence.json')
    if not items: rows.append(f'| {label} | {q["q"]}{QS(q)} | (Teacher\'s Guide model answer) |'); continue
    for pg, sent in items:
        a = int(str(pg).split('-')[0]); here = pages.get(a, '') + pages.get(a + 1, ''); ns = norm(sent)
        if len(ns) < 8: fails.append(f'{qid}: empty or too-short evidence on p. {pg}'); continue
        if ns in here and ns not in pages.get(a, '') and ns[:20] not in pages.get(a, ''): fails.append(f'{qid}: the sentence does not start on p. {pg} -> "{sent[:70]}"'); continue
        if ns not in here: fails.append(f'{qid}: not on p. {pg} of the book -> "{sent[:70]}"' + ('' if norm(sent) not in book else '  (it IS in the book, on another page)'))
    for quote in re.findall(r'["\u201c]([^"\u201d]+)["\u201d]', q['model']):
        if not re.search(r'(?<![a-z])' + re.escape(' '.join(re.findall(r"[a-z0-9']+", quote.lower().replace('\u2019', "'")))) + r'(?![a-z])', WORDS): fails.append(f'{qid}: the model answer quotes "{quote}", which is not in the book')
    rows.append(f'| {label} | {q["q"]}{QS(q)} | ' + '<br>'.join(f'p. {pg}: "{s}"' for pg, s in items) + ' |')
if fails:
    for x in fails: print('FAIL', x)
    print('QA CHECK FAILED (authoring-notes.md not written)'); sys.exit(1)
exc = [ln.strip() for ln in open(os.path.join(W, 'align-exceptions.txt')) if ln.strip() and not ln.startswith('#')] if os.path.exists(os.path.join(W, 'align-exceptions.txt')) else []
ntgq = sum(1 for q in L['qa']['items'] if q.get('tgq')); nq = len(L['qa']['items'])
if CIT and ntgq == nq: intro = f'The Q&A questions are the Teacher\'s Guide study questions ({CIT}), word for word. '
elif CIT and ntgq: intro = f'{ntgq} of the {nq} Q&A questions are Teacher\'s Guide study questions ({CIT}), word for word; the other {nq - ntgq} were written for this comic from the book. '
else: intro = 'The Q&A questions were written for this comic from the book' + (' (the Teacher\'s Guide has no study questions for this chapter). ' if CIT else '. ')
if tg:
    intro += (f'The answers include {tg} Teacher\'s Guide model answer{"s" if tg != 1 else ""}, word for word, and {len(need)} sample answer{"s" if len(need) != 1 else ""} written for this comic; '
              if need else 'The answers are the Teacher\'s Guide model answers, word for word; ')
    intro += ('each is checked against the book sentences below on the printed page. ' if all(ev.get(q['id']) for q in L['qa']['items'])
              else 'book sentences supplied below are checked against the printed page. ')
else:
    intro += ('The guide has no answers, so the sample answers were written for this comic (`modelSrc: "sample"`), '
              if CIT else 'The sample answers were written for this comic (`modelSrc: "sample"`), ')
    intro += 'and every sample answer rests on the book sentences below, checked against the printed page. '
with open(os.path.join(W, 'authoring-notes.md'), 'w') as f:
    f.write(f'# Chapter {n}: {C["title"]}: authoring notes\n\nGenerated by `qa-check.py`. Do not edit by hand.\n\n' + intro +
            'Quoted phrases inside a model answer are checked word for word.\n\n'
            f'## Q&A: the book sentences behind each {"answer" if tg else "sample answer"}\n\n| Item | Question | Book sentences |\n|---|---|---|\n' + '\n'.join(rows) + '\n\n'
            '## Written for this comic (align exceptions, each read by eye)\n\n' + '\n'.join(f'- `{e.split("|")[0]}|{e.split("|")[1]}`: {e.split("|", 2)[2]}' for e in exc) + '\n')
print(f'QA CHECK {"FAILED" if fails else "PASSED"}: {len(rows)} Q&A items, {sum(len(v) for v in ev.values())} book sentences; notes: {os.path.relpath(os.path.join(W, "authoring-notes.md"), U)}')
sys.exit(1 if fails else 0)
