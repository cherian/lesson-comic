#!/usr/bin/env python3
"""build-page.py <chapter-dir> [--allow-missing] [--name file.html]  — data.js + unit.json + template.html -> <chapter-dir>/index.html
--name file.html writes beside index.html without touching it (regression builds).
Fails (non-zero) if data.js is not valid, if any image named in data.js is missing (unless --allow-missing, for the one-panel pilot),
if a map panel has no real pins, or if a placeholder is left unfilled. Never use --allow-missing for the final build."""
import json, os, re, sys, html
from lesson_data import load_lesson
chapter_dir = os.path.abspath(sys.argv[1]); allow_missing = '--allow-missing' in sys.argv; out_name = sys.argv[sys.argv.index('--name') + 1] if '--name' in sys.argv else 'index.html'; unit_dir = os.path.dirname(chapter_dir); here = os.path.dirname(os.path.abspath(__file__))
nn = os.path.basename(chapter_dir)[:4]; n = int(nn[2:])
U = json.load(open(os.path.join(unit_dir, 'unit.json'))); C = next(c for c in U['chapters'] if c['n'] == n)
try: L = load_lesson(chapter_dir)
except Exception as e: sys.exit(f'data.js is not valid JSON-in-JS: {e}')
missing = sorted({p['img'] for p in L['panels'] if not os.path.exists(os.path.join(chapter_dir, p['img']))})
if missing and not allow_missing: sys.exit('missing images referenced by data.js: ' + ', '.join(missing) + '  (pilot builds: add --allow-missing)')
if missing: print('WARNING: building with missing images (pilot only): ' + ', '.join(missing))
pins_file = os.path.join(unit_dir, 'work', nn, 'maps.pins.json'); pins = json.load(open(pins_file)) if os.path.exists(pins_file) else {}
for p in L['panels']:
    if p.get('map'):
        if not pins.get(p['map'], {}).get('pins'): sys.exit('panel %s uses map "%s" but work/%s/maps.pins.json has no pins for it (run maps.mjs; every map needs at least one pin)' % (p.get('n'), p['map'], nn))
        if not p['img'].endswith('.svg') and not allow_missing: print('NOTE: panel %s has a map overlay on a non-SVG picture (%s). Maps should be built with maps.mjs, never drawn by AI.' % (p.get('n'), p['img']))
word = U.get('sectionWord', 'Chapter'); unit_no = (', Unit %s' % U['unitNumber']) if U.get('unitNumber') else ''
extra = L.get('meta', {}).get('creditExtra', '')
credits = ('<b>Credits and license.</b> This comic follows <i>%s</i>, Grade %s%s, %s %d, from the %s series. %s '
           'The comic is an adaptation. %s%s They are not the book\'s illustrations. '
           '%s%s.'
           % (html.escape(U['unit']), U['grade'], unit_no, word, n, html.escape(U['series']), U['license']['noticeHtml'] + ((' ' + U['license']['extraHtml']) if U['license'].get('extraHtml') else ''),
              ('It may be used for noncommercial purposes only, and anyone who shares or builds on it must share it under the same or a similar license (ShareAlike). ' if 'by-nc-sa' in U['license'].get('url', '') else ''),
              ('The scenes are AI-generated illustrations, and the diagrams were drawn for this comic.' if U.get('subject') == 'science' else 'The pictures are AI-generated illustrations made for this comic.'),
              U.get('speechNote') or ('The characters\' speech is written for this comic to explain the book\'s facts and is not quoted from the book' if U.get('subject') == 'science' else 'Characters\' speech is written for this comic to explain the book\'s facts and is not quoted from historical sources'), extra))
school = os.path.dirname(os.path.dirname(os.path.dirname(unit_dir)))
rel = lambda target: os.path.relpath(target, chapter_dir)
maps = ''
mp = os.path.join(unit_dir, 'work', nn, 'maps.pins.json')
if os.path.exists(mp): maps = '<script>window.LESSON.maps=%s;</script>' % json.dumps(json.load(open(mp)), ensure_ascii=False).replace('<', '\\u003c')
subj = U['subject'].lower(); subj_href = rel(os.path.join(school, 'index.html')) + '#' + subj          # same hash the kid home uses for its subject panes
nxt = next((c for c in sorted(U['chapters'], key=lambda c: c['n']) if c['n'] > n and c['status'] == 'ready'), None)   # static: rebuild this chapter when a later one turns ready
next_html = ('<p class="next" id="next"><a href="%s">Next: %s %d · %s</a></p>' % (html.escape(rel(os.path.join(unit_dir, nxt['slug'], 'index.html'))), word, nxt['n'], html.escape(nxt['title']))
             if nxt else '<p class="next" id="next"><a href="%s">Back to %s</a></p>' % (html.escape(subj_href), html.escape(U['subject'].title())))
t = open(os.path.join(here, 'template.html'), encoding='utf-8').read()
subs = {'{{TITLE}}': html.escape(f'{word} {n}: {C["title"]} (Comic)'), '{{READER}}': html.escape(U.get('readerName', 'Reader')),
        '{{HOME_HREF}}': rel(os.path.join(school, 'index.html')), '{{UNIT_HREF}}': rel(os.path.join(unit_dir, 'index.html')),
        '{{UKEY}}': html.escape(os.path.basename(unit_dir) + '/' + os.path.basename(chapter_dir)), '{{UNIT_NAME}}': html.escape(U['unit']), '{{EYEBROW}}': html.escape(f'{word} {n}'), '{{SUBJ_HREF}}': html.escape(subj_href), '{{SUBJECT}}': html.escape(U['subject'].title()), '{{NEXT}}': next_html, '{{H1}}': html.escape(C['title']),
        '{{CREDITS}}': credits, '<!--MAPS-->': maps}
for k, v in subs.items(): t = t.replace(k, v)
left = re.findall(r'\{\{[A-Z0-9_]+\}\}', t)
if left: sys.exit('unfilled placeholders: ' + ', '.join(sorted(set(left))))
open(os.path.join(chapter_dir, out_name), 'w', encoding='utf-8').write(t)
print('built', os.path.join(chapter_dir, out_name))
