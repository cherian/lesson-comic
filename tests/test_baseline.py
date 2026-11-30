#!/usr/bin/env python3
"""Exercise baseline collection with small deterministic checker subprocesses."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from fixtures.ci_baseline_contract import read_baseline


SCRIPT = Path(__file__).resolve().parents[1] / 'tools' / 'make-baseline.py'


class BaselineTests(unittest.TestCase):
    def test_checks_are_recorded_without_overwriting_teacher_pages(self):
        with tempfile.TemporaryDirectory(prefix='baseline-test-') as temporary:
            base = Path(temporary)
            root, tools = base / 'school', base / 'tools'
            root.mkdir(); tools.mkdir()
            fixtures = [
                ('science', 'mismatch', 2, b'COMMITTED TEACHER SENTINEL\n'),
                ('science', 'matching', 1, b'matching:official answer\n'),
                ('reading', 'story', 1, None),
            ]
            for subject, name, count, teacher in fixtures:
                unit = root / 'grade-4' / subject / name
                unit.mkdir(parents=True)
                chapters = []
                for number in range(1, count + 1):
                    slug = f'ch{number:02d}-chapter'
                    ch = unit / slug; ch.mkdir()
                    (ch / 'data.js').write_text('window.LESSON = {"panels": []};\n')
                    work = unit / 'work' / f'ch{number:02d}'; work.mkdir(parents=True)
                    (work / 'rubrics.json').write_text('{"answer": "official answer"}')
                    chapters.append({'n': number, 'slug': slug, 'status': 'ready'})
                (unit / 'unit.json').write_text(json.dumps({'subject': subject, 'chapters': chapters}))
                if teacher is not None: (unit / 'teacher.html').write_bytes(teacher)

            (tools / 'align.py').write_text('''import pathlib, sys
chapter = pathlib.Path(sys.argv[1])
print('checked ' + str(chapter))
sys.exit(3 if chapter.name.startswith('ch02') else 0)
''')
            (tools / 'qa-check.py').write_text('''import pathlib, sys
assert (pathlib.Path(sys.argv[1]) / 'unit.json').is_file()
assert sys.argv[2].isdigit()
print('evidence checked')
sys.exit(4 if sys.argv[2] == '2' else 0)
''')
            (tools / 'codex-review.py').write_text('''import sys
assert sys.argv[1] == 'check', 'baseline must never request a new Codex review'
print('review checked')
sys.exit(5 if 'ch02' in sys.argv[2] else 0)
''')
            for name, code in [('qa.js', 6), ('study.js', 7)]:
                (tools / name).write_text(f'''console.log('browser checked ' + process.argv[2]);
process.exit(process.argv[2].includes('ch02') ? {code} : 0);
''')
            (tools / 'teacher-smoke.js').write_text('''const fs = require('fs'), path = require('path');
const unit = process.argv[2];
fs.appendFileSync(path.join(unit, 'smoke-calls.txt'), 'called\\n');
console.log('teacher checked');
process.exit(path.basename(unit) === 'mismatch' ? 8 : 0);
''')
            # Simulate the original CLI: it writes teacher.html beside unit.json
            # and has no --out option. A baseline run must isolate this writer.
            (tools / 'build-teacher.py').write_text('''import json, pathlib, sys
unit = pathlib.Path(sys.argv[1])
manifest = json.loads((unit / 'unit.json').read_text())
chapter = manifest['chapters'][0]
assert (unit / chapter['slug'] / 'data.js').is_file()
rubric = json.loads((unit / 'work' / f'ch{chapter["n"]:02d}' / 'rubrics.json').read_text())
(unit / 'teacher.html').write_text(unit.name + ':' + rubric['answer'] + '\\n')
print('regenerated ' + str(unit / 'teacher.html'))
''')
            command = [sys.executable, str(SCRIPT), str(root), '--tools-dir', str(tools), '--jobs', '2']
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            serialized = (root / 'ci-baseline.json').read_text()
            try:
                baseline = read_baseline(root / 'ci-baseline.json')
            except ValueError as error:
                self.fail(f'content CI rejects the produced baseline: {error}')
            self.assertEqual(baseline['version'], 1)
            self.assertEqual(len(baseline['chapters']), 4)
            self.assertNotIn(str(base), serialized)
            self.assertEqual(set(baseline), {'version', 'chapters', 'units'})
            check_names = {'align', 'qa-check', 'codex-review', 'qa', 'study'}
            for checks in baseline['chapters'].values():
                self.assertEqual(set(checks), check_names)
            self.assertEqual(baseline['chapters']['grade-4/science/mismatch/ch02-chapter'],
                             {'align': False, 'qa-check': False, 'codex-review': False, 'qa': False, 'study': False})
            self.assertEqual(baseline['chapters']['grade-4/science/matching/ch01-chapter'],
                             {'align': True, 'qa-check': True, 'codex-review': True, 'qa': True, 'study': True})
            self.assertEqual(baseline['units'], {
                'grade-4/science/mismatch': {'teacher-smoke': False, 'teacher': {
                    'matches': False, 'sha256': hashlib.sha256(b'COMMITTED TEACHER SENTINEL\n').hexdigest()}},
                'grade-4/science/matching': {'teacher-smoke': True, 'teacher': {'matches': True}},
            })

            # Diagnostics are opt-in and never replace the compact CI payload.
            detail_path = base / 'details.json'
            result = subprocess.run(command + ['--details', str(detail_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(read_baseline(root / 'ci-baseline.json'), baseline)
            details = json.loads(detail_path.read_text())
            self.assertNotIn(str(base), detail_path.read_text())
            checks = details['chapters']['grade-4/science/mismatch/ch02-chapter']['checks']
            expected = {'align.py': 3, 'qa-check': 4, 'codex-review.py check': 5,
                        'qa.js': 6, 'study.js': 7, 'teacher-smoke': 8}
            for key, code in expected.items():
                self.assertFalse(checks[key]['passed'], key)
                self.assertEqual(checks[key]['exit_code'], code, key)
            good = details['chapters']['grade-4/science/matching/ch01-chapter']['checks']
            self.assertTrue(all(check['passed'] for check in good.values()))
            story = details['chapters']['grade-4/reading/story/ch01-chapter']['checks']['teacher-smoke']
            self.assertFalse(story['applicable'])
            self.assertIsNone(story['exit_code'])
            for subject, name, _, teacher in fixtures:
                unit = root / 'grade-4' / subject / name
                if teacher is None:
                    self.assertFalse((unit / 'smoke-calls.txt').exists())
                    continue
                self.assertEqual((unit / 'teacher.html').read_bytes(), teacher)
                self.assertEqual((unit / 'smoke-calls.txt').read_text(), 'called\ncalled\n')
                entry = details['units'][f'grade-4/{subject}/{name}']
                self.assertEqual(entry['teacherSha256'], hashlib.sha256(teacher).hexdigest())
                self.assertEqual(entry['grandfathered'], name == 'mismatch')
                self.assertEqual(entry['teacherRegeneration']['passed'], name == 'matching')
                self.assertEqual(entry['teacherRegeneration']['exit_code'], 0)

            result = subprocess.run(command + ['--details', str(root / 'ci-baseline.json')],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0, 'details must not overwrite the CI contract file')
            self.assertEqual((root / 'ci-baseline.json').read_text(), serialized)

            # A missing teacher has no committed hash to grandfather. Refuse to
            # publish an invalid contract or overwrite an existing measurement.
            teacher = root / 'grade-4/science/matching/teacher.html'
            teacher.unlink()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('teacher.html', result.stderr)
            self.assertFalse(teacher.exists())
            self.assertEqual((root / 'ci-baseline.json').read_text(), serialized)


if __name__ == '__main__':
    unittest.main()
