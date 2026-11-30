#!/usr/bin/env python3
"""build-index.py [school-root]   (default LESSON_COMIC_ROOT, else the current content git checkout)
Scans <root>/grade-*/<subject>/<unit>/unit.json and writes:
  <unit>/index.html   the unit page (chapters, ready ones with cover thumbnails)
  <root>/index.html   ONE home page: grade > subject > unit > chapter, with a filter box
If <unit>/teacher.html exists (build-teacher.py) the unit page and the home page link to it, so a rebuild never drops the link.
Chapters whose status is "ready" must have <slug>/index.html on disk; otherwise this exits 1."""
import glob, html, json, os, sys
from school_root import resolve_root
try: root = resolve_root(sys.argv[1] if len(sys.argv) > 1 else None)
except ValueError as exc: sys.exit(str(exc))
esc = html.escape
CSS = """:root{--bg:#f8f3e8;--paper:#fffdf8;--ink:#2a2520;--muted:#6b6358;--line:#e3d9c6;--red:#8c2f1f;--gold:#a97c1f;--blue:#2f4f6f;--shadow:0 6px 24px rgba(60,40,10,.12)}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#1c1915;--paper:#26221c;--ink:#efe8da;--muted:#b4aa97;--line:#3b352b;--red:#e08a76;--gold:#d9a846;--blue:#8fb2d6;--shadow:0 6px 24px rgba(0,0,0,.4)}}
:root[data-theme="dark"]{--bg:#1c1915;--paper:#26221c;--ink:#efe8da;--muted:#b4aa97;--line:#3b352b;--red:#e08a76;--gold:#d9a846;--blue:#8fb2d6;--shadow:0 6px 24px rgba(0,0,0,.4)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;font-size:19px;line-height:1.6}
.wrap{max-width:900px;margin:0 auto;padding:0 16px}header{padding:44px 0 14px;text-align:center}
.crumbs{font:600 13px/1 system-ui,sans-serif;margin-bottom:14px}.crumbs a{color:var(--blue);text-decoration:none}.crumbs span{color:var(--muted);padding:0 4px}.crumbs a{display:inline-block;padding:15.5px 4px;margin:-15.5px 0}
h1{font-size:clamp(30px,6vw,48px);line-height:1.1;margin:10px 0}.sub{color:var(--muted);max-width:640px;margin:0 auto}.src{font:600 14px/1.4 system-ui,sans-serif;color:var(--muted);margin:0 0 6px}
h2.g{font:700 13px/1 system-ui,sans-serif;letter-spacing:.16em;text-transform:uppercase;color:var(--red);margin:38px 0 6px;padding-bottom:8px;border-bottom:2px solid var(--line)}
.s{font:700 13px/1 system-ui,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:22px 0 10px}
.unit{background:var(--paper);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);margin-bottom:14px;overflow:hidden}
.unit>summary{cursor:pointer;list-style:none;padding:14px 20px;display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}.unit>summary::-webkit-details-marker{display:none}
.unit>summary b{font-size:22px}.unit>summary .n{color:var(--muted);font:600 14px system-ui,sans-serif}.unit>summary a{margin-left:auto;padding:13.5px 0;margin-top:-13.5px;margin-bottom:-13.5px;font:600 14px system-ui,sans-serif;color:var(--blue)}.unit>summary a+a{margin-left:12px}
.grownup{padding:14px 20px;font-size:17px;max-width:70ch}.grownup b{display:block;font:700 12px/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--red);margin-bottom:6px}.grownup a{color:var(--blue);font-weight:700}
ol.ch{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}ol.ch li{display:flex;gap:12px;align-items:center;padding:8px 20px;border-top:1px solid var(--line);font-size:17.5px;color:var(--muted)}ol.ch li:first-child{border-top:0}
ol.ch .no{flex:0 0 34px;font:700 14px system-ui,sans-serif}ol.ch li.ready{color:var(--ink)}ol.ch li.ready a{flex:1;padding:8px 0;margin:-8px 0;color:var(--red);font-weight:700;text-decoration:none}ol.ch li img{width:56px;height:32px;object-fit:cover;border-radius:7px}
.empty{color:var(--muted);font-style:italic;padding:6px 2px}
.tools{display:flex;gap:10px;align-items:center;margin:22px 0 4px;flex-wrap:wrap}.tools input[type=search]{flex:1;min-width:200px;font:inherit;font-size:17px;padding:10px 14px;border:1.5px solid var(--line);border-radius:10px;background:var(--paper);color:var(--ink)}
.tools label{display:inline-flex;align-items:center;gap:8px;min-height:44px;font:600 14px system-ui,sans-serif;color:var(--muted)}.tools input[type=checkbox]{width:24px;height:24px;margin:0;accent-color:var(--red);outline-color:var(--gold)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px;margin:18px 0}
:where(a,button,input,summary,[tabindex]):focus-visible{outline:3px solid var(--gold);outline-offset:2px}
::placeholder{color:var(--muted);opacity:1}h1,h2,h3,h4{text-wrap:balance}p,li{text-wrap:pretty}
.card{display:block;text-decoration:none;color:inherit;background:var(--paper);border:2px solid var(--gold);border-radius:14px;overflow:hidden;box-shadow:var(--shadow)}
.card img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}.card div{padding:10px 16px 14px}.card b{font:700 12px/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--red)}.card h2{margin:4px 0 0;font-size:21px}
.credit{max-width:70ch;font-size:15px;color:var(--muted);line-height:1.55;margin:34px 0 70px}.credit a{color:var(--blue)}
@media (max-width:560px){body{font-size:18px}.unit>summary a{margin-left:0}.tools input[type=search]{flex-basis:100%}}"""
def page(title, body, extra_js=''):
    return f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head><body>{body}{extra_js}</body></html>\n'
units = []
for uj in sorted(glob.glob(os.path.join(root, 'grade-*', '*', '*', 'unit.json'))):
    U = json.load(open(uj)); d = os.path.dirname(uj); U['_dir'] = d; U['_rel'] = os.path.relpath(d, root); units.append(U)
problems = []
for U in units:
    for c in U['chapters']:
        if c['status'] == 'ready' and not os.path.exists(os.path.join(U['_dir'], c['slug'], 'index.html')): problems.append(f'{U["_rel"]}: chapter {c["n"]} is "ready" but {c["slug"]}/index.html does not exist')
if problems: print('\n'.join('FAIL ' + p for p in problems)); sys.exit(1)
word = lambda U: U.get('sectionWord', 'Chapter')
# ---- unit pages ----
for U in units:
    d = U['_dir']; ready = [c for c in U['chapters'] if c['status'] == 'ready']
    home = os.path.relpath(os.path.join(root, 'index.html'), d)
    cards = ''.join(f'<a class="card" href="{esc(c["slug"])}/index.html"><img src="{esc(c["slug"])}/{esc(c.get("cover", ""))}" alt="" loading="lazy"><div><b>{word(U)} {c["n"]}</b><h2>{esc(c["title"])}</h2></div></a>' for c in ready if c.get('cover'))
    rows = ''.join((f'<li class="ready"><span class="no">{c["n"]}</span><a href="{esc(c["slug"])}/index.html">{esc(c["title"])}</a></li>' if c['status'] == 'ready' else f'<li><span class="no">{c["n"]}</span>{esc(c["title"])} <span style="font-size:14px">(coming)</span></li>') for c in U['chapters'])
    tp = os.path.exists(os.path.join(d, 'teacher.html'))
    gbox = ('<h2 class="s">For the grown-up</h2><div class="unit"><div class="grownup"><b>Quiz page</b>Quiz cards to read aloud, questions to ask her to say out loud, and a progress tracker. Everything comes from her book, with the page. <a href="teacher.html">Open the quiz page</a></div></div>' if tp else '')
    body = (f'<header><div class="wrap"><nav class="crumbs" aria-label="Where this unit is"><a href="{home}">My School</a><span aria-hidden="true">›</span><a href="{home}#{esc(U["subject"].lower())}">{esc(U["subject"].title())}</a></nav>'
            f'<h1>{esc(U["unit"])}, as Comics</h1><p class="src">{esc(U["series"])} · Grade {U["grade"]}' + (f' · Unit {U["unitNumber"]}' if U.get('unitNumber') else '') + '</p>'
            f'<p class="sub">{len(ready)} of {len(U["chapters"])} {word(U).lower()}s ready. Each is an illustrated comic with speech bubbles, followed by practice questions from the unit\'s own materials.</p></div></header>'
            f'<main class="wrap">' + (f'<div class="cards">{cards}</div>' if cards else '') + f'<h2 class="s">All {word(U).lower()}s</h2><div class="unit"><ol class="ch">{rows}</ol></div>' + gbox +
            f'<p class="credit"><b>Credits and license.</b> {U["license"]["noticeHtml"]}{(" " + U["license"]["extraHtml"]) if U["license"].get("extraHtml") else ""}</p></main>')
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page(f'{U["unit"]} Comics', body)); print('wrote', os.path.relpath(os.path.join(d, 'index.html'), root))
# ---- home ----
by = {}
for U in units: by.setdefault(U['grade'], {}).setdefault(U['subject'], []).append(U)
for gd in sorted(glob.glob(os.path.join(root, 'grade-*'))):                      # subjects with no units yet still show up
    g = int(os.path.basename(gd).split('-')[1])
    for sd in sorted(glob.glob(os.path.join(gd, '*'))):
        if os.path.isdir(sd): by.setdefault(g, {}).setdefault(os.path.basename(sd), [])
tot = sum(1 for U in units for c in U['chapters'] if c['status'] == 'ready'); all_ = sum(len(U['chapters']) for U in units)
sections = ''; ids = set()
for g in sorted(by):
    sections += f'<h2 class="g">Grade {g}</h2>'
    for subj in sorted(by[g]):
        sid = subj.lower(); sections += f'<h3 class="s"' + (f' id="{esc(sid)}"' if sid not in ids else '') + f'>{esc(subj.title())}</h3>'; ids.add(sid)   # chapter pages link here as home#subject; ids stay unique across grades
        if not by[g][subj]: sections += '<div class="empty">No units yet.</div>'
        for U in by[g][subj]:
            nready = sum(1 for c in U['chapters'] if c['status'] == 'ready')
            rows = ''.join((f'<li class="ready" data-t="{esc((U["unit"] + " " + c["title"]).lower())}"><span class="no">{c["n"]}</span>' + (f'<img src="{esc(U["_rel"])}/{esc(c["slug"])}/{esc(c["cover"])}" alt="" loading="lazy">' if c.get('cover') else '') + f'<a href="{esc(U["_rel"])}/{esc(c["slug"])}/index.html">{esc(c["title"])}</a></li>'
                            if c['status'] == 'ready' else f'<li data-t="{esc((U["unit"] + " " + c["title"]).lower())}"><span class="no">{c["n"]}</span>{esc(c["title"])} <span style="font-size:14px">(coming)</span></li>') for c in U['chapters'])
            sections += (f'<details class="unit" {"open" if nready else ""}><summary><b>{esc(U["unit"])}</b><span class="n">{nready} of {len(U["chapters"])} ready</span><a href="{esc(U["_rel"])}/index.html">Unit page</a>' + (f'<a href="{esc(U["_rel"])}/teacher.html">Grown-up quiz page</a>' if os.path.exists(os.path.join(U['_dir'], 'teacher.html')) else '') + f'</summary><ol class="ch">{rows}</ol></details>')
credits = ''.join(f'<p class="credit"><b>{esc(U["unit"])} (Grade {U["grade"]}, {esc(U["subject"])}).</b> {U["license"]["noticeHtml"]}{(" " + U["license"]["extraHtml"]) if U["license"].get("extraHtml") else ""}</p>' for U in units)
body = (f'<header><div class="wrap"><h1>School</h1><p class="sub">Comic lessons: {tot} of {all_} chapters ready across {len(units)} unit(s). Pick a chapter, or type to filter.</p></div></header>'
        f'<main class="wrap"><div class="tools"><input id="q" type="search" placeholder="Filter chapters (e.g. castle, magna, joan)" aria-label="Filter chapters"><label><input type="checkbox" id="ro"> Ready only</label></div>{sections}<h2 class="g">Credits and licenses</h2>{credits}</main>')
js = """<script>
const q=document.getElementById('q'),ro=document.getElementById('ro');
function f(){const t=q.value.trim().toLowerCase();document.querySelectorAll('ol.ch li').forEach(li=>{const hit=(!t||li.dataset.t.includes(t))&&(!ro.checked||li.classList.contains('ready'));li.style.display=hit?'':'none';});
document.querySelectorAll('details.unit').forEach(d=>{if(t||ro.checked){d.open=[...d.querySelectorAll('li')].some(l=>l.style.display!=='none');}});}
q.addEventListener('input',f);ro.addEventListener('change',f);</script>"""
open(os.path.join(root, 'index.html'), 'w', encoding='utf-8').write(page('School: comic lessons', body, js)); print('wrote index.html (home)')
