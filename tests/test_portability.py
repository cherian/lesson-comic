#!/usr/bin/env python3
"""Synthetic tests for standalone installation, root discovery, and manifest licenses."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))


class PortabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'school'
        self.root.mkdir()

    def run_tool(self, name, *args, cwd=None, env=None):
        return subprocess.run([sys.executable, str(TOOLS / name), *map(str, args)],
                              cwd=cwd, env=env, capture_output=True, text=True)

    def test_root_uses_environment_then_git_toplevel(self):
        env = dict(os.environ, LESSON_COMIC_ROOT=str(self.root))
        result = self.run_tool('school_root.py', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), self.root.resolve())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        chapter = self.root / 'grade-5/science/garden/ch01-seeds'
        chapter.mkdir(parents=True)
        env.pop('LESSON_COMIC_ROOT')
        result = self.run_tool('school_root.py', cwd=chapter, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), self.root.resolve())
        result = self.run_tool('school_root.py', cwd=self.tmp.name, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('LESSON_COMIC_ROOT', result.stderr)

    def test_generators_use_manifest_license_and_webp_stems(self):
        unit = self.root / 'grade-5/science/garden'
        chapter = unit / 'ch01-seeds'
        chapter.mkdir(parents=True)
        (unit / 'work').mkdir()
        manifest = {'unit': 'Garden', 'grade': 5, 'subject': 'science', 'series': 'Synthetic Lessons',
                    'license': {'name': 'CC0', 'url': 'https://creativecommons.org/publicdomain/zero/1.0/',
                                'noticeHtml': 'Synthetic Press permits commercial reuse under CC0.',
                                'extraHtml': 'The sample guide is separately credited.'},
                    'chapters': [{'n': 1, 'slug': chapter.name, 'title': 'Seeds', 'status': 'ready',
                                  'cover': '01-seed.webp', 'readerPages': [1, 1]}]}
        lesson = {'meta': {'pages': '1 to 1'}, 'sections': {'a': 'Seeds'},
                  'panels': [{'n': 1, 'sec': 'a', 'pg': '1', 'img': '01-seed.webp', 'book': 'A seed grows.'}]}
        (unit / 'unit.json').write_text(json.dumps(manifest))
        (chapter / 'data.js').write_text('window.LESSON = ' + json.dumps(lesson) + ';\n')
        (chapter / '01-seed.webp').write_bytes(b'fixture')
        (unit / 'work/readme-sources.md').write_text('## Sources\n\nSynthetic test material.\n')
        for tool, arg in [('build-page.py', chapter), ('build-teacher.py', unit),
                          ('build-index.py', self.root), ('build-readme.py', unit)]:
            result = self.run_tool(tool, arg)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for path in [chapter / 'index.html', unit / 'teacher.html', unit / 'index.html', self.root / 'index.html']:
            output = path.read_text()
            self.assertIn(manifest['license']['noticeHtml'], output, path)
            self.assertIn(manifest['license']['extraHtml'], output, path)
            self.assertNotIn('noncommercial', output.lower(), path)
            self.assertNotIn('ShareAlike', output, path)
        self.assertIn('| 1 seed |', (unit / 'README.md').read_text())
        teacher = (unit / 'teacher.html').read_text()
        (unit / 'teacher.html').write_text('preserve committed teacher page')
        out = self.root / 'regenerated-teacher.html'
        result = self.run_tool('build-teacher.py', unit, '--out', out)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(out.exists(), 'build-teacher --out must write to the requested temporary path')
        self.assertEqual(out.read_text(), teacher)
        self.assertEqual((unit / 'teacher.html').read_text(), 'preserve committed teacher page')

    def test_learning_fingerprint_ignores_git_metadata(self):
        spec = importlib.util.spec_from_file_location('skill_learn', TOOLS / 'skill-learn.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        (self.root / 'SKILL.md').write_text('Synthetic skill.\n')
        before = module.tree_fp(module.manifest(self.root))
        (self.root / '.git/objects').mkdir(parents=True)
        (self.root / '.git/config').write_text('Synthetic git state.\n')
        self.assertEqual(before, module.tree_fp(module.manifest(self.root)))

    def test_synthetic_list2_supplement_preserves_format_and_chapter_scope(self):
        unit = self.root / 'unit'
        (unit / 'source').mkdir(parents=True)
        numbers = [1, 8, 9, 10, 11]
        for number in numbers:
            (unit / f'work/ch{number:02d}').mkdir(parents=True)
        manifest = {'zip': 'source/guide.zip', 'pdfs': {'teacherGuide': 'guide.pdf'},
                    'teacherGuide': {'profile': 'robinhood'}, 'chapters': [{'n': n} for n in numbers]}
        (unit / 'unit.json').write_text(json.dumps(manifest))
        (unit / 'work/.cache').mkdir()
        with zipfile.ZipFile(unit / 'source/guide.zip', 'w') as archive:
            archive.writestr('guide.pdf', b'synthetic PDF fixture adapter')
        fixture = (Path(__file__).parent / 'fixtures/robinhood-list2.txt').read_text()
        body, key = fixture.split('\n', 1)[1].split('\n=== OFFICIAL LIST II ANSWER KEY (PDF p. 60) ===\n')
        pages = [''] * 61
        pages[0] = ''.join(f'STUDY QUESTIONS FOR CHAPTER {n}\n{n}. What grows in plot {n}?\n' for n in range(1, 23))
        pages[44] = 'VOCABULARY LIST 1 - Look up these synthetic words.\nseed\n'
        pages[45] = body
        pages[49] = 'VOCABULARY LIST 3 - Look up these synthetic words.\nroot\n'
        pages[58] = 'VOCABULARY ANSWER KEYS\nLIST I\n1. seed\n'
        pages[59] = 'LIST II' + key
        pages[60] = 'LIST 3\n1. root\n'
        executable = self.root / 'bin/pdftotext'
        executable.parent.mkdir()
        executable.write_text('#!' + sys.executable + '\nimport sys\nsys.stdout.write(' + repr('\f'.join(pages)) + ')\n')
        executable.chmod(0o755)
        env = dict(os.environ, PATH=str(executable.parent) + os.pathsep + os.environ['PATH'])
        result = self.run_tool('tg-text.py', unit, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('VERIFIED TEACHER GUIDE VOCABULARY LIST 2', (unit / 'work/ch01/tg.txt').read_text())
        for number in [8, 9, 10]:
            actual = (unit / f'work/ch{number:02d}/tg.txt').read_text()
            self.assertTrue(actual.endswith(fixture), f'chapter {number} preserves List 2 whitespace and key')
            self.assertNotIn('VERIFIED TEACHER GUIDE VOCABULARY LIST 3', actual)
        self.assertIn(fixture, (unit / 'work/ch11/tg.txt').read_text())
        self.assertIn('VERIFIED TEACHER GUIDE VOCABULARY LIST 3', (unit / 'work/ch11/tg.txt').read_text())


if __name__ == '__main__':
    unittest.main()
