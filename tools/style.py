#!/usr/bin/env python3
"""Prints the image-prompt style prefix for a chapter: base + unit/chapter era + bans + recurring character.
  style.py <chapter-dir>                 -> the prefix only (unchanged behaviour)
  style.py <chapter-dir> --config        -> image provider (line 1) and style-reference paths (style.imageProvider / style.refs)
  style.py <chapter-dir> --prompt <slug> -> the full prompt run1.sh sends: prefix + " Scene: " + the scene from scenes.tsv,
                                            with {KEY} tokens expanded from <unit>/work/characters.json (unknown token = error)
                                            and work/chNN/picfix.json[slug] appended (picture-review fixes)."""
import json, os, re, sys
chapter_dir = os.path.abspath(sys.argv[1]); unit_dir = os.path.dirname(chapter_dir)
nn = os.path.basename(chapter_dir)[:4]; n = int(nn[2:])
unit = json.load(open(os.path.join(unit_dir, 'unit.json')))
ch = next((c for c in unit['chapters'] if c['n'] == n), {})
st = dict(unit.get('style', {})); st.update(ch.get('style', {}))      # chapter style overrides unit style key by key
base = open(os.path.join(os.path.dirname(__file__), 'style.base.txt')).read().strip()
look = st.get('look', 'Serious illustration for a children\'s textbook, rich muted colors, ink linework, dignified and not cartoonish')
if st.get('composition'):                                            # a unit/chapter may replace the base COMPOSITION RULE (the model sometimes draws it as a blank band)
    base = re.sub(r'COMPOSITION RULE:.*$', st['composition'], base, flags=re.S)
parts = [base.replace('{LOOK}', look)]
bans = st.get('bans', [])
if st.get('era'):
    parts.append('Historically accurate to %s%s.' % (st['era'], (': ' + ', '.join('no ' + b for b in bans)) if bans else ''))
elif bans:
    parts.append('Do not include: ' + ', '.join(bans) + '.')
chf = os.path.join(unit_dir, 'work', nn, 'character.txt')
if os.path.exists(chf):
    parts.append('Recurring character: ' + open(chf).read().strip())
prefix = ' '.join(parts)
if len(sys.argv) >= 3 and sys.argv[2] == '--config':      # for run1.sh: line 1 = image provider, then one style-reference path per line
    print(st.get('imageProvider', 'gemini'))
    for r in st.get('refs', []): print(os.path.join(unit_dir, r))
elif len(sys.argv) >= 4 and sys.argv[2] == '--prompt':
    slug = sys.argv[3]; work = os.path.join(unit_dir, 'work', nn)
    scenes = dict(l.rstrip('\n').split('\t', 1) for l in open(os.path.join(work, 'scenes.tsv'), encoding='utf-8') if '\t' in l)
    if slug not in scenes: sys.exit(f'no scene for {slug} in {work}/scenes.tsv')
    sc = scenes[slug]; cf = os.path.join(unit_dir, 'work', 'characters.json')
    chars = json.load(open(cf, encoding='utf-8')) if os.path.exists(cf) else {}
    def sub(m):
        if m.group(1) not in chars: sys.exit(f'{slug}: unknown character token {{{m.group(1)}}} (not in work/characters.json)')
        return chars[m.group(1)]
    sc = re.sub(r'\{([A-Z][A-Z0-9_]*)\}', sub, sc)
    pf = os.path.join(work, 'picfix.json'); fix = (json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else {}).get(slug, '')
    print(prefix + ' Scene: ' + sc + (' ' + fix if fix else ''))
else:
    print(prefix)
