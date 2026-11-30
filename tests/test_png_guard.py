#!/usr/bin/env python3
"""Unmigrated PNG panel names must never discard image review decisions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
DIAGNOSTIC = 'chapter still uses PNG panel names; run tools/migrate-webp.py <unit> first'


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None
            for p in root.rglob('*')}


class PngGuard(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.unit = self.root / 'unit'
        self.chapter = self.unit / 'ch01-demo'
        self.work = self.unit / 'work/ch01'
        self.chapter.mkdir(parents=True)
        (self.work / 'candidates').mkdir(parents=True)
        (self.unit / 'unit.json').write_text(json.dumps({'chapters': [
            {'n': 1, 'slug': self.chapter.name, 'status': 'todo', 'cover': '02-kept.webp'}
        ]}))
        self.write_panels(['02-kept.webp', '01-rejected.png', '03-map.svg'])
        Image.new('RGB', (100, 80), 'white').save(self.chapter / '01-rejected.png')
        Image.new('RGB', (100, 80), 'blue').save(self.chapter / '02-kept.webp')
        Image.new('RGB', (100, 80), 'white').save(self.work / 'candidates/01-rejected.png')
        (self.chapter / '03-map.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        # Deliberate formatting makes even a semantically identical rewrite visible.
        (self.work / 'images.json').write_bytes(
            b'{"01-rejected": {"status":"redo", "redo":true, "tries":3},\n'
            b' "02-kept": {"status":"accepted", "tries":1}}\n')
        (self.work / 'picfix.json').write_bytes(b'{"01-rejected": "Keep the rejection."}\n')
        (self.work / 'scenes.tsv').write_text('01-rejected\tA fresh picture.\n02-kept\tA kept picture.\n')
        for page in (self.root / 'index.html', self.unit / 'index.html', self.chapter / 'index.html'):
            page.write_text('Original page\n')

    def write_panels(self, images):
        (self.chapter / 'data.js').write_text('window.LESSON = ' + json.dumps({
            'panels': [{'img': image} for image in images]
        }) + ';\n')

    def invoke(self, tool, *arguments):
        return subprocess.run([sys.executable, str(TOOLS / tool), *map(str, arguments)],
                              capture_output=True, text=True, timeout=15)

    def assert_refused_without_changes(self, result, before):
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn(DIAGNOSTIC, output)
        self.assertNotIn('Traceback', output)
        self.assertEqual((self.work / 'images.json').read_bytes(),
                         before['unit/work/ch01/images.json'])
        self.assertEqual(snapshot(self.root), before,
                         'refusal must preserve state, candidates, fixes, pages and lock files')

    def test_every_images_command_refuses_mixed_png_panels_before_changes(self):
        commands = [
            ('init', []), ('status', []), ('queue', []),
            ('mark', ['01-rejected', 'generating']),
            ('sheet', ['--out', str(self.work / 'sheet.png')]), ('borders', []),
            ('accept', ['01-rejected']), ('deframe', ['01-rejected']),
            ('redo', ['01-rejected', '--fix', 'New correction.']), ('wait', ['--count', '1']),
        ]
        before = snapshot(self.root)
        for command, arguments in commands:
            with self.subTest(command=command):
                result = self.invoke('images.py', command, self.chapter, *arguments)
                self.assert_refused_without_changes(result, before)
            # Keep independent command fixtures even when testing the buggy implementation.
            for path in sorted(self.root.rglob('*'), reverse=True):
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    path.rmdir()
            for name, content in before.items():
                path = self.root / name
                if content is None:
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(content)

    def test_ready_refuses_png_panels_before_staging(self):
        for images in (['01-rejected.png'], ['02-kept.webp', '01-rejected.png', '03-map.svg']):
            with self.subTest(images=images):
                self.write_panels(images)
                before = snapshot(self.root)
                result = self.invoke('ready.py', self.chapter, '--root', self.root, '--skip-review')
                self.assert_refused_without_changes(result, before)
                self.assertNotIn('== STAGE', result.stdout)
                self.assertNotIn('ROLLED BACK', result.stdout)

    def test_images_refusal_does_not_create_work_directory(self):
        chapter = self.unit / 'ch02-unstarted'
        chapter.mkdir()
        (chapter / 'data.js').write_text('window.LESSON = {"panels":[{"img":"01-art.png"}]};\n')
        before = snapshot(self.root)
        result = self.invoke('images.py', 'status', chapter)
        self.assert_refused_without_changes(result, before)
        self.assertFalse((self.unit / 'work/ch02').exists())

    def test_webp_and_svg_preserve_redo_and_queue_behavior(self):
        self.write_panels(['02-kept.webp', '01-rejected.webp', '03-map.svg'])
        result = self.invoke('images.py', 'status', self.chapter)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('accepted=1 redo=1 (of 2)', result.stdout)
        state = json.loads((self.work / 'images.json').read_text())
        self.assertEqual(state['01-rejected'], {'status': 'redo', 'redo': True, 'tries': 3})
        self.assertEqual(set(state), {'01-rejected', '02-kept'})
        result = self.invoke('images.py', 'queue', self.chapter)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, '01-rejected\n')


if __name__ == '__main__':
    unittest.main()
