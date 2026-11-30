#!/usr/bin/env python3
"""Review input provenance must invalidate content reviews without migrating absent inputs."""
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location('review', TOOLS / 'codex-review.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReviewInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.chapter = pathlib.Path(self.tmp.name) / 'ch01-demo'
        self.chapter.mkdir()
        (self.chapter / 'data.js').write_text('window.LESSON = {"panels": []};\n')
        self.work = self.chapter.parent / 'work/ch01'
        self.work.mkdir(parents=True)
        (self.work / 'read.txt').write_text('A boat crossed the lake.\n')

    def test_absent_rubrics_keep_original_fingerprint(self):
        self.assertEqual(review.fingerprint(str(self.chapter)), '63047460f11d1f2b7730eb49b8531b4357933f4e1275fe7fa25771f4cacb2662')

    def test_rubric_edit_invalidates_review(self):
        (self.work / 'rubrics.json').write_text('{"q1": ["The water moved."]}')
        before = review.fingerprint(str(self.chapter))
        files, _ = review.chapter_files(str(self.chapter))
        self.assertEqual(files.get('rubrics'), str(self.work / 'rubrics.json'))
        (self.work / 'rubrics.json').write_text('{"q1": ["The water stopped."]}')
        self.assertNotEqual(before, review.fingerprint(str(self.chapter)))

    def test_sr_fallback_is_provided_and_hashed(self):
        (self.work / 'read.txt').unlink()
        (self.work / 'sr.txt').write_text('The wave travels.')
        files, _ = review.chapter_files(str(self.chapter))
        self.assertEqual(files['book'], str(self.work / 'sr.txt'))
        before = review.fingerprint(str(self.chapter))
        (self.work / 'sr.txt').write_text('The wave reflects.')
        self.assertNotEqual(before, review.fingerprint(str(self.chapter)))

    def test_missing_reader_refuses_review_before_codex(self):
        (self.work / 'read.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'read.txt.*sr.txt'):
            review.review_chapter(str(self.chapter))
        self.assertFalse((self.work / 'review-codex.json').exists())

    def test_executable_data_is_rejected_without_execution(self):
        marker = self.chapter / 'executed'
        (self.chapter / 'data.js').write_text('window.LESSON = {"panels": []}; require("fs").writeFileSync(' + json.dumps(str(marker)) + ', "bad");')
        with self.assertRaises(ValueError):
            review.lesson(str(self.chapter))
        self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()
