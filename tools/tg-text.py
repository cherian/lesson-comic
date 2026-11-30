#!/usr/bin/env python3
"""tg-text.py <unit-dir>   (run AFTER extract.py)   Writes each chapter's work/chNN/tg.txt (and any extra files a profile makes) from the
unit's Teacher's Guide. Teacher's Guides differ too much between books for one parser, so each book has a PROFILE in tg_profiles/
(a port of that unit's own extraction script, byte-identical in output):
  "teacherGuide": {"profile": "crusoe"}      Kathy Sublette's Robinson Crusoe guide: study questions + answers + vocabulary lists 2-4,
                                              and work/tg-vocab.json (answer keys transcribed from the guide; edition overrides inside the profile)
  "teacherGuide": {"profile": "robinhood"}   Judy Gardner's Robin Hood guide (pdfs.teacherGuide): study questions + Vocabulary List 1 and its key;
                                              Chapters 8-21 also get Vocabulary List 2 and its key; Chapters 11-21 also List 3 and its key
A new book = a new profile file, copied from the closest one and golden-tested against hand-checked tg.txt files."""
import json, os, runpy, subprocess, sys
if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
U = sys.argv[1]; M = json.load(open(os.path.join(U, 'unit.json')))
prof = (M.get('teacherGuide') or {}).get('profile')
if not prof: sys.exit('unit.json has no "teacherGuide": {"profile": ...}; see tg-text.py --help')
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tg_profiles', prof + '.py')
if not os.path.exists(path): sys.exit(f'no profile {prof} (tg_profiles/{prof}.py)')
sys.argv = [path, U]; profile = runpy.run_path(path, run_name='__main__')
if prof == 'robinhood' and any(c['n'] >= 8 for c in M['chapters']):
    # Match the reviewed Ch8-10 supplement, including PDF page numbers and whitespace.
    pages = subprocess.run(['pdftotext', '-layout', profile['pdf'], '-'], capture_output=True, text=True, check=True).stdout.split('\f')
    vocab = ('=== VERIFIED TEACHER GUIDE VOCABULARY LIST 2 (PDF pp. 46–49) ===\n' + ''.join(pages[45:49]) +
             '\n=== OFFICIAL LIST II ANSWER KEY (PDF p. 60) ===\n' + pages[59].split('LIST II', 1)[1])
    # List 3 is printed twice (PDF pp. 50-54 and 55-59); use the first copy. Its key is PDF p. 61.
    vocab3 = ('=== VERIFIED TEACHER GUIDE VOCABULARY LIST 3 (PDF pp. 50–54) ===\n' + ''.join(pages[49:54]) +
              '\n=== OFFICIAL LIST 3 ANSWER KEY (PDF p. 61) ===\n' + pages[60].split('LIST 3', 1)[1])
    for c in M['chapters']:
        if c['n'] >= 8: open(os.path.join(U, 'work', 'ch%02d' % c['n'], 'tg.txt'), 'a').write('\n' + vocab + ('\n' + vocab3 if c['n'] >= 11 else ''))
