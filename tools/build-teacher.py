#!/usr/bin/env python3
"""build-teacher.py <unit-dir> [--include chNN ...] [--out PATH]   -> <unit-dir>/teacher.html

The grown-up quiz page: an oral quiz deck, "say it out loud" probes and a progress view. It is GENERATED from each chapter's data.js
(+ work/chNN/rubrics.json), so a question here can never drift from the verified question bank on the child's page. Only quizzes: no lesson text.
By default only chapters with status "ready" are included; --include chNN builds a candidate chapter too (so the page can be tested BEFORE a chapter is ready).
--out writes a regeneration to a temporary path without changing the committed teacher.html.
Card = {key "<unit>/<chNN>/<id>", ch, sec, type, q, opts?, answer, note?, evidence, pg, panel, ref?}. Picture-choice questions are left out (an oral deck cannot show them)."""
import html, json, os, re, sys
from lesson_data import load_lesson

unit_dir = os.path.abspath(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__))
output_path = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(unit_dir, 'teacher.html')
include = {sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--include' and i + 1 < len(sys.argv)}
U = json.load(open(os.path.join(unit_dir, 'unit.json'))); ukey = os.path.basename(unit_dir)
def plain(s): return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', str(s or ''))).split())
chapters, cards, probes = [], [], []
for C in U['chapters']:
    nn = f'ch{C["n"]:02d}'; cdir = os.path.join(unit_dir, C['slug'])
    if not (C.get('status') == 'ready' or nn in include or C['slug'] in include) or not os.path.exists(os.path.join(cdir, 'data.js')): continue
    L = load_lesson(cdir); secs = L.get('sections', {}); panels = L['panels']; href = f'{C["slug"]}/index.html'
    chapters.append(dict(n=C['n'], nn=nn, title=C['title'], href=href, sections={k: plain(v) for k, v in secs.items()}))
    key = lambda i: f'{ukey}/{nn}/{i}'
    def add(i, typ, q, answer, ev, pg, panel, sec, **kw):
        cards.append(dict(key=key(i), ch=C['n'], sec=sec or '', type=typ, q=plain(q), answer=plain(answer), evidence=plain(ev), pg=pg, panel=panel, **kw))
    for q in L.get('mc', {}).get('items', []):
        if any(isinstance(o, dict) for o in q['o']): continue
        a = q['a'] if isinstance(q['a'], list) else [q['a']]
        add(q['id'], 'question', q['q'], '; '.join(plain(q['o'][j]) for j in a) + ('  (both are right)' if len(a) > 1 else ''), q.get('evidence', ''), q.get('pg'), q.get('panel'), q.get('sec') or next((p.get('sec') for p in panels if p.get('n') == q.get('panel')), ''),
            opts=[plain(o) for o in q['o']], note=plain(q.get('why', '')))
    for i, t in enumerate(L.get('tf', {}).get('items', [])):
        m = t[3] if len(t) > 3 else {}; pn = next((p['n'] for p in panels if m.get('evidence') and re.sub(r'\W', '', plain(m['evidence']).lower())[:40] in re.sub(r'\W', '', plain(p.get('book', '')).lower())), None)
        pg = next((p['pg'] for p in panels if p.get('n') == pn), None) or (int(re.search(r'p\. (\d+)', t[2]).group(1)) if re.search(r'p\. (\d+)', t[2]) else None)
        add(m.get('id', f'tf-{i + 1}'), 'factfib', 'Fact or fib? ' + t[0], ('Fact. ' if t[1] else 'Fib. ') + t[2], m.get('evidence', ''), pg, pn, m.get('sec') or next((p.get('sec') for p in panels if p.get('n') == pn), ''))
    for t in L.get('traps', []):
        add(t['id'], 'trap', t['q'], '; '.join(plain(t['o'][j]) for j in (t['a'] if isinstance(t['a'], list) else [t['a']])), t.get('evidence', ''), t.get('pg'), t.get('panel'),
            next((p.get('sec') for p in panels if p.get('n') == t.get('panel')), ''), opts=[plain(o) for o in t['o']], note=plain(t.get('why', '')), myth=plain(t.get('myth', '')))
    for k in L.get('cards', []):
        v = L.get('vocab', {}).get(k)
        if not v: continue
        pn = next((p['n'] for p in panels if k in (p.get('vocab') or [])), None); pp = next((p for p in panels if p.get('n') == pn), {})
        add('word-' + k, 'word', f'What does the word "{plain(v["w"])}" mean?', v['d'], v['d'], pp.get('pg'), pn, pp.get('sec'))
    rf = os.path.join(unit_dir, 'work', nn, 'rubrics.json')
    if os.path.exists(rf):
        for r in json.load(open(rf)).get('items', []):
            add(r['id'], 'official', r['q'], r['answer'], '', r.get('pg'), r.get('panel'), next((p.get('sec') for p in panels if p.get('n') == r.get('panel')), ''), ref=r.get('ref', ''), note=plain(r.get('note', '')))
    for pr in L.get('probes', []):
        probes.append(dict(key=key(pr['id']), ch=C['n'], ask=plain(pr['ask']), listenFor=plain(pr['listenFor']), commonWrong=plain(pr['commonWrong']), fix=plain(pr['fix']), evidence=plain(pr['evidence']), pg=pr['pg'], panel=pr['panel'],
                          sec=next((p.get('sec') for p in panels if p.get('n') == pr['panel']), '')))
if not chapters: sys.exit('no ready chapters (pass --include chNN to build a candidate)')
word = U.get('sectionWord', 'Chapter')
credits = (f'<b>Credits and license.</b> These quiz cards follow <i>{html.escape(U["unit"])}</i>, Grade {U["grade"]}, from the {html.escape(U["series"])} series. {U["license"]["noticeHtml"]}'
           f'{(" " + U["license"]["extraHtml"]) if U["license"].get("extraHtml") else ""} '
           + ('This is an adaptation for noncommercial use; anyone who shares or builds on it must share it under the same or a similar license (ShareAlike). ' if 'by-nc-sa' in U['license'].get('url', '') else 'This is an adaptation. ') +
           'Official Unit Assessment items are quoted from the Teacher Guide and marked as such.')
data = dict(unit=ukey, title=U['unit'], word=word, chapters=chapters, cards=cards, probes=probes, home='../../../index.html', unitHref='index.html')
tpl = open(os.path.join(here, 'teacher.template.html'), encoding='utf-8').read()
out = tpl.replace('{{TITLE}}', html.escape(f'For the grown-up: {U["unit"]} quiz page')).replace('{{UNIT_NAME}}', html.escape(U['unit'])).replace('{{CREDITS}}', credits).replace('{{DATA}}', json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))
assert '{{' not in out
open(output_path, 'w', encoding='utf-8').write(out)
print(f'built {output_path}: {len(chapters)} chapter(s), {len(cards)} cards, {len(probes)} probes')
