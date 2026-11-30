#!/usr/bin/env python3
"""tg_extract.py <unit-dir>  (run AFTER extract.py, which writes tg.txt empty for this unit because unit.json has no "teacher" pdf)
Writes work/chNN/tg.txt from the Teacher's Guide (Judy Gardner, 2003; zip member pdfs.teacherGuide): that chapter's STUDY QUESTIONS and
QUESTIONS FOR FURTHER DISCUSSION, then Vocabulary List 1 (the list, its exercises and its answer key). align.py checks Q&A question text
(tgq) and "tg" fill sentences against this file. The guide has no answers to the study questions."""
import json, os, re, subprocess, sys, zipfile
U = sys.argv[1]; M = json.load(open(os.path.join(U, 'unit.json')))
zp = os.path.join(U, M['zip']); SIG = f'{os.path.getsize(zp)}-{int(os.path.getmtime(zp))}'
pdf = os.path.join(U, 'work', '.cache', f'{SIG}__tg.pdf')
if not os.path.exists(pdf): open(pdf, 'wb').write(zipfile.ZipFile(zp).read(M['pdfs']['teacherGuide']))
t = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True, check=True).stdout
t = re.sub(r'\n\s*\d{1,2}\s*\n', '\n', t.replace('\f', '\n'))                      # page numbers
def between(a, b):
    i = t.index(a); j = t.index(b, i + len(a)); return t[i:j]
vocab = '=== VOCABULARY LIST 1 ===\n' + between('VOCABULARY LIST 1 - Look up', 'VOCABULARY LIST 2 - Look up') + '\n' + re.split(r'\n\s*LIST (?:2|II)\b', t[t.index('VOCABULARY ANSWER KEYS'):])[0]
for c in M['chapters']:
    n = c['n']; q = between(f'STUDY QUESTIONS FOR CHAPTER {n}\n', f'STUDY QUESTIONS FOR CHAPTER {n + 1}\n' if n < 21 else '\nVOCABULARY\n')  # Ch21 is the last
    open(os.path.join(U, 'work', 'ch%02d' % n, 'tg.txt'), 'w').write(q.strip() + '\n\n' + vocab.strip() + '\n')
    print(n, len(q.splitlines()), 'lines of questions')
