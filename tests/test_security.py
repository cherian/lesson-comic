#!/usr/bin/env python3
"""Content trust-boundary tests: contributed data must never be executed."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
VALIDATOR = TOOLS / 'validate-content.py'


def module_at(name, path):
    if not path.is_file():
        raise AssertionError(f'{path.name} has not been implemented')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(TOOLS))
    spec.loader.exec_module(module)
    return module


class StrictLessonTests(unittest.TestCase):
    def test_only_json_assignment_is_accepted(self):
        loader = module_at('lesson_data', TOOLS / 'lesson_data.py')
        self.assertEqual(loader.parse_lesson(' \nwindow.LESSON = {"title": "A & B"};\n'), {'title': 'A & B'})
        invalid = [
            '// comment\nwindow.LESSON = {};',
            'window.LESSON = {"x": 1}; globalThis.pwned = true;',
            'window.LESSON = (() => ({}))();',
            'window.LESSON = {"x": NaN};',
            'window.LESSON = {"x": 1,};',
            'window.LESSON = [];',
            'window.LESSON = {}',
        ]
        for source in invalid:
            with self.subTest(source=source), self.assertRaises(ValueError):
                loader.parse_lesson(source)

    def test_reference_example_is_strict_json_with_final_art_names(self):
        loader = module_at('lesson_data', TOOLS / 'lesson_data.py')
        lesson = loader.load_lesson(TOOLS.parent / 'references/example-v2-data.js')
        self.assertGreater(len(lesson['panels']), 0)
        self.assertTrue(all(p['img'].endswith(('.webp', '.svg')) for p in lesson['panels']))


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='lesson-security-')
        self.addCleanup(self.tmp.cleanup)
        self.unit = Path(self.tmp.name) / 'grade-4' / 'reading' / 'synthetic'
        self.chapter = self.unit / 'ch01-test'
        self.chapter.mkdir(parents=True)
        self.work = self.unit / 'work' / 'ch01'
        self.work.mkdir(parents=True)
        (self.unit / 'unit.json').write_text(json.dumps({'unit': 'A synthetic unit', 'chapters': [{'n': 1, 'slug': 'ch01-test'}]}))
        self.write_lesson({'meta': {'creditExtra': 'It&rsquo;s <b>safe</b> &amp; sound.'}, 'panels': []})

    def write_lesson(self, lesson):
        (self.chapter / 'data.js').write_text('window.LESSON = ' + json.dumps(lesson) + ';\n')

    def validate(self, target=None):
        self.assertTrue(VALIDATOR.is_file(), 'validate-content.py has not been implemented')
        return subprocess.run([sys.executable, str(VALIDATOR), str(target or self.unit)], capture_output=True, text=True)

    def test_safe_entities_and_existing_inline_elements_pass(self):
        self.write_lesson({'meta': {'creditExtra': 'It&rsquo;s <b>safe</b> &amp; 4 < 5 and <a href="https://example.com/?a=1&amp;b=2">sound</a>.<br><span class="pg">4 &lt; 5</span>'}, 'panels': []})
        result = self.validate(Path(self.tmp.name))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unsafe_fragments_fail_with_the_field_path(self):
        for fragment in [
            '<script>alert(1)</script>',
            '<a href="java&#x73;cript:alert(1)">click</a>',
            '<svg onload=alert(1)',
            '<span class="x" onfocus="alert(1)">bad</span>',
            '<span class="x" class="y">duplicate</span>',
            '<!-- hidden markup -->',
        ]:
            with self.subTest(fragment=fragment):
                self.write_lesson({'meta': {'creditExtra': fragment}, 'panels': []})
                result = self.validate(self.chapter)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('creditExtra', result.stdout + result.stderr)

    def test_manifest_and_map_strings_are_validated(self):
        for path in [self.unit / 'unit.json', self.work / 'maps.pins.json']:
            original = path.read_text() if path.exists() else None
            with self.subTest(file=path.name):
                payload = json.loads(original) if original else {}
                payload['unit' if path.name == 'unit.json' else 'title'] = '<script>alert(1)</script>'
                path.write_text(json.dumps(payload))
                result = self.validate(self.chapter)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(path.name, result.stdout + result.stderr)
            if original is None:
                path.unlink()
            else:
                path.write_text(original)

    def test_manifest_extraction_metadata_is_not_html(self):
        manifest = self.unit / 'unit.json'
        data = json.loads(manifest.read_text())
        data['readText'] = {'repairNote': 'Repair with python3 <unit>/work/repair.py'}
        manifest.write_text(json.dumps(data))
        result = self.validate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_manifest_rendered_fields_reject_unsafe_html(self):
        manifest = self.unit / 'unit.json'
        original = manifest.read_text()
        fields = [
            ('unit',), ('series',), ('grade',), ('unitNumber',), ('subject',),
            ('sectionWord',), ('readerName',), ('speechNote',),
            ('license', 'noticeHtml'), ('license', 'extraHtml'),
            ('chapters', 0, 'n'), ('chapters', 0, 'title'), ('chapters', 0, 'cover'),
        ]
        for field in fields:
            with self.subTest(field=field):
                data = json.loads(original)
                target = data
                for key in field[:-1]:
                    target = target[key] if isinstance(key, int) else target.setdefault(key, {})
                target[field[-1]] = '<script>alert(1)</script>'
                manifest.write_text(json.dumps(data))
                result = self.validate()
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(str(field[-1]), result.stdout + result.stderr)

    def test_manifest_chapter_slugs_are_local_directory_names(self):
        manifest = self.unit / 'unit.json'
        data = json.loads(manifest.read_text())
        exploit_dir = self.unit / 'javascript:window.__injected=true;'
        exploit_dir.mkdir()
        (exploit_dir / 'index.html').write_text('A page exists at the crafted path.')
        for slug in [
            'javascript:window.__injected=true;//',
            '../ch01-test', '/ch01-test', 'ch01-test/../escape',
            r'ch01-test\escape', 'ch01-test?x=1', 'ch01-', 'ch1-test',
        ]:
            with self.subTest(slug=slug):
                data['chapters'][0]['slug'] = slug
                manifest.write_text(json.dumps(data))
                result = self.validate()
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('chapters[0].slug', result.stdout + result.stderr)
        for slug in ['ch01-test', 'ch99-a-new-chapter']:
            with self.subTest(slug=slug):
                data['chapters'][0]['slug'] = slug
                manifest.write_text(json.dumps(data))
                result = self.validate()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_svg_namespaces_and_embedded_images(self):
        svg = self.chapter / 'map.svg'
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="clip"><circle r="2"/></clipPath></defs><image href="data:image/png;base64,aGVsbG8="/><image href="data:image/webp;base64,aGVsbG8="/><use href="#clip"/></svg>')
        result = self.validate(self.chapter)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for body in [
            '<s:script xmlns:s="http://www.w3.org/2000/svg">alert(1)</s:script>',
            '<g onload="alert(1)"/>',
            '<use href="javascript:alert(1)"/>',
            '<image href="data:image/svg+xml;base64,PHN2Zz4="/>',
            '<foreignObject><p>bad</p></foreignObject>',
            '<style>@import "https://example.com/x.css";</style>',
            '<rect fill="url(https://example.com/x.svg#x)"/>',
            r'<rect fill="u\72l(https://example.com/x.svg#x)"/>',
            '<?xml-stylesheet href="https://example.com/x.css"?>',
        ]:
            with self.subTest(body=body):
                svg.write_text('<svg xmlns="http://www.w3.org/2000/svg">' + body + '</svg>')
                result = self.validate(self.chapter)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('map.svg', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
