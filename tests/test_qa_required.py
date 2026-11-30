#!/usr/bin/env python3
"""Changed legacy chapters must supply their own Q&A evidence in CI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'tools/qa-check.py'

class RequiredEvidence(unittest.TestCase):
    def test_help_advertises_required_mode_without_a_unit(self):
        result = subprocess.run([sys.executable, str(TOOL), '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--required', result.stdout)
        self.assertIn('UNIT_DIR', result.stdout)
        self.assertIn('CHAPTER_NUMBER', result.stdout)
        self.assertIn('legacy', result.stdout)
        self.assertEqual(result.stderr, '')

    def test_invalid_arguments_fail_with_usage(self):
        for arguments in ([], ['unit'], ['unit', 'not-a-number'], ['unit', '1', '--require']):
            with self.subTest(arguments=arguments):
                result = subprocess.run([sys.executable, str(TOOL), *arguments], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('usage:', result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_required_mode_checks_legacy_unit(self):
        with tempfile.TemporaryDirectory() as td:
            unit = Path(td); chapter = unit / 'ch01-demo'; chapter.mkdir()
            (unit / 'unit.json').write_text(json.dumps({'qaEvidence':'legacy','chapters':[{'n':1,'slug':chapter.name,'title':'Demo'}]}))
            (chapter / 'data.js').write_text('window.LESSON = '+json.dumps({'qa':{'items':[{'id':'sample1','modelSrc':'sample','q':'What moved?','model':'The boat moved.'}]}})+';')
            work = unit / 'work/ch01'; work.mkdir(parents=True)
            (work / 'read.txt').write_text('[p. 1]\nThe boat moved across the lake.\n')
            cmd=[sys.executable,str(TOOL),str(unit),'1']
            notes = work / 'authoring-notes.md'
            default = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(default.returncode, 0, default.stdout + default.stderr)
            self.assertIn('QA CHECK SKIPPED', default.stdout)
            self.assertFalse(notes.exists())
            required=subprocess.run(cmd+['--required'],capture_output=True,text=True)
            self.assertEqual(required.returncode, 1, required.stdout + required.stderr)
            self.assertIn('qa-evidence.json is missing', required.stdout)
            self.assertIn('QA CHECK FAILED', required.stdout)
            self.assertNotIn('SKIPPED', required.stdout)
            self.assertFalse(notes.exists())
            (work/'qa-evidence.json').write_text('{}')
            required = subprocess.run(cmd + ['--required'], capture_output=True, text=True)
            self.assertEqual(required.returncode, 1, required.stdout + required.stderr)
            self.assertIn('sample1: no supporting book sentences', required.stdout)
            self.assertFalse(notes.exists())
            (work/'qa-evidence.json').write_text('{"sample1": [[1, "The boat moved across the lake."]]}')
            required = subprocess.run(cmd + ['--required'], capture_output=True, text=True)
            self.assertEqual(required.returncode, 0, required.stdout + required.stderr)
            self.assertIn('QA CHECK PASSED', required.stdout)
            self.assertNotIn('SKIPPED', required.stdout)
            self.assertIn('The boat moved across the lake.', notes.read_text())

if __name__ == '__main__': unittest.main()
