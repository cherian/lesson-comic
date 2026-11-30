#!/usr/bin/env python3
"""Migration preserves provenance, originals, page patches, and future generator output."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image

TOOLS=Path(__file__).resolve().parents[1]/'tools'
sys.path.insert(0,str(TOOLS))

def module(name):
    spec=importlib.util.spec_from_file_location(name.replace('-','_'), TOOLS/(name+'.py'))
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

class WebPMigration(unittest.TestCase):
    def test_rewrites_dynamic_panel_keyword_used_by_existing_generators(self):
        migrate=module('migrate-webp')
        source='n=1\nslug="panel"\npanel=dict(img=f"{n:02d}-{slug}.png")\nscene=panel["img"][:-4]\nscreenshot=f"overview-{n}.png"\n'
        changed=migrate.rewrite_generator(source,set())
        scope={}; exec(changed,scope)
        self.assertEqual(scope['panel']['img'],'01-panel.webp')
        self.assertEqual(scope['scene'],'01-panel')
        self.assertEqual(scope['screenshot'],'overview-1.png')

    def test_rewrites_concatenated_and_conditional_panels_but_keeps_svg(self):
        migrate=module('migrate-webp')
        source='stem="01-panel"\npanel=dict(img=stem+".png")\nmap_panel=dict(img=stem+(".svg" if True else ".png"))\nart_panel=dict(img=stem+(".svg" if False else ".png"))\n'
        changed=migrate.rewrite_generator(source,set())
        scope={}; exec(changed,scope)
        self.assertEqual(scope['panel']['img'],'01-panel.webp')
        self.assertEqual(scope['map_panel']['img'],'01-panel.svg')
        self.assertEqual(scope['art_panel']['img'],'01-panel.webp')

    def test_preserves_review_states_masters_and_generator_stems(self):
        tool=TOOLS/'migrate-webp.py'
        self.assertTrue(tool.exists(), 'WebP migration tool is missing')
        migrate=module('migrate-webp'); review=module('codex-review')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); unit=root/'grade-4/reading/demo'; unit.mkdir(parents=True)
            chapters=[]; old_records={}; masters={}
            for n,state in enumerate(('fresh','stale','missing'),1):
                ch=unit/f'ch{n:02d}-demo'; ch.mkdir(); work=unit/'work'/f'ch{n:02d}'; work.mkdir(parents=True)
                image='01-panel.png'; Image.new('RGB',(32,18),(n*60,30,10)).save(ch/image); masters[n]=(ch/image).read_bytes()
                (ch/'data.js').write_text('window.LESSON = '+json.dumps({'panels':[{'n':1,'img':image,'bubbles':[]}]})+';\n')
                (ch/'index.html').write_text('<html><!-- Keep custom patch --><img src="01-panel.png"><script>const panel="01-panel.png";</script></html>')
                (work/'read.txt').write_text('A boat crossed the lake.')
                (work/'build_data.py').write_text('import json\nfrom pathlib import Path\nimg=f"{1:02d}-panel.png"\np={"img":img}\nPath(__file__).with_name("generated.json").write_text(json.dumps({"img":img,"scene":p["img"][:-4]}))\nscreenshot="overview.png"\n')
                if state!='missing':
                    rec={'complete':True,'fingerprint': review.fingerprint(str(ch)) if state=='fresh' else 'old-content-hash','findings':[],'reviewed_at':'2026-01-01'}
                    old_records[n]=rec.copy(); (work/'review-codex.json').write_text(json.dumps(rec))
                # Legacy chapters can carry authoring comments before the wrapper.
                prefix=('/* Chapter content.\nEdit here, then build. */\n',
                        '// Chapter content.\n',
                        ' \n/* First note. */\n // Second note.\r\n/* Last note. */ ')[n-1]
                data=ch/'data.js'; data.write_text(prefix+data.read_text())
                chapters.append({'n':n,'slug':ch.name,'title':'Demo','status':'ready','cover':image})
            manifest={'unit':'Demo','series':'Synthetic','grade':4,'subject':'reading','license':{'noticeHtml':'Synthetic CC0.'},'style':{'references':['ch01-demo/01-panel.png']},'chapters':chapters}
            (unit/'unit.json').write_text(json.dumps(manifest))
            report=migrate.migrate_unit(unit,root=root,run_checks=False)
            self.assertEqual([c['before'] for c in report['chapters'].values()],['fresh','stale','missing'])
            self.assertTrue(all(c['before']==c['after'] for c in report['chapters'].values()))
            for n,c in enumerate(chapters,1):
                ch=unit/c['slug']; work=unit/'work'/f'ch{n:02d}'
                self.assertFalse((ch/'01-panel.png').exists())
                self.assertEqual((work/'masters/01-panel.png').read_bytes(),masters[n])
                with Image.open(ch/'01-panel.webp') as im: self.assertEqual(im.format,'WEBP')
                self.assertIn('Keep custom patch',(ch/'index.html').read_text())
                self.assertNotIn('.png',(ch/'data.js').read_text()+(ch/'index.html').read_text())
                self.assertTrue((ch/'data.js').read_text().startswith('window.LESSON = '))
                self.assertEqual(module('lesson_data').load_lesson(ch)['panels'][0]['img'],'01-panel.webp')
                subprocess.run([sys.executable,str(work/'build_data.py')],check=True)
                self.assertEqual(json.loads((work/'generated.json').read_text()),{'img':'01-panel.webp','scene':'01-panel'})
                self.assertIn('overview.png',(work/'build_data.py').read_text())
                recpath=work/'review-codex.json'
                if n==1:
                    rec=json.loads(recpath.read_text()); self.assertEqual(rec['fingerprint'],review.fingerprint(str(ch)))
                    self.assertEqual(rec['reviewed_at'],old_records[n]['reviewed_at'])
                elif n==2: self.assertEqual(json.loads(recpath.read_text()),old_records[n])
                else: self.assertFalse(recpath.exists())
            self.assertNotIn('.png',(unit/'unit.json').read_text()+(unit/'index.html').read_text()+(root/'index.html').read_text())
            # Re-running must retain the exact master bytes and review states.
            again=migrate.migrate_unit(unit,root=root,run_checks=False)
            self.assertTrue(all(c['before']==c['after'] for c in again['chapters'].values()))

    def test_comment_normalization_rejects_executable_or_malformed_data_without_mutation(self):
        migrate=module('migrate-webp')
        for source in (
            '/* Legacy note. */\nwindow.LESSON = {}; globalThis.pwned = true;',
            '// Legacy note.\nwindow.LESSON = (() => ({}))();',
            '/* Legacy note. */\nwindow.LESSON = {"panels": /* inline */ []};',
            '/* Unterminated note.\nwindow.LESSON = {};',
        ):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as td:
                root=Path(td); unit=root/'grade-4/reading/demo'; ch=unit/'ch01-demo'
                ch.mkdir(parents=True); (unit/'unit.json').write_text('{}')
                data=ch/'data.js'; data.write_text(source)
                panel=ch/'01-panel.png'; Image.new('RGB',(8,8),'red').save(panel)
                original=panel.read_bytes()
                with self.assertRaises(ValueError):
                    migrate.migrate_unit(unit,root=root,run_checks=False)
                self.assertEqual(data.read_text(),source)
                self.assertEqual(panel.read_bytes(),original)
                self.assertFalse(panel.with_suffix('.webp').exists())

    def test_failed_chapter_conversion_can_be_retried_without_missing_refs(self):
        migrate=module('migrate-webp')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); unit=root/'grade-4/reading/demo'; ch=unit/'ch01-demo'
            ch.mkdir(parents=True); work=unit/'work/ch01'; work.mkdir(parents=True)
            for name in ('01-ok.png','02-conflict.png'):
                Image.new('RGB',(32,18),'blue').save(ch/name)
            (work/'masters').mkdir(); (work/'masters/02-conflict.png').write_bytes(b'older master')
            (work/'read.txt').write_text('A boat crossed the lake.')
            lesson={'panels':[{'img':'01-ok.png','bubbles':[]},{'img':'02-conflict.png','bubbles':[]}]}
            original='window.LESSON = '+json.dumps(lesson)+';'
            (ch/'data.js').write_text(original); (ch/'index.html').write_text('<img src="01-ok.png"><img src="02-conflict.png">')
            (unit/'unit.json').write_text(json.dumps({'unit':'Demo','series':'Synthetic','grade':4,'subject':'reading','license':{'noticeHtml':'CC0'},'chapters':[{'n':1,'slug':ch.name,'title':'Demo','status':'ready','cover':'01-ok.png'}]}))
            with self.assertRaisesRegex(ValueError,'master'):
                migrate.migrate_unit(unit,root=root,run_checks=False)
            self.assertTrue((ch/'01-ok.png').exists(), 'a failed batch removed a still-referenced PNG')
            self.assertEqual((ch/'data.js').read_text(),original)
            (work/'masters/02-conflict.png').unlink()
            migrate.migrate_unit(unit,root=root,run_checks=False)
            self.assertNotIn('.png',(ch/'data.js').read_text()+(ch/'index.html').read_text()+(unit/'unit.json').read_text())
            self.assertTrue((ch/'01-ok.webp').is_file())

    def test_conflicting_master_does_not_delete_original(self):
        self.assertTrue((TOOLS/'migrate-webp.py').exists(), 'WebP migration tool is missing')
        migrate=module('migrate-webp')
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/'panel.png'; dst=Path(td)/'masters'; dst.mkdir()
            Image.new('RGB',(8,8),'red').save(src); original=src.read_bytes()
            (dst/src.name).write_bytes(b'different original')
            with self.assertRaisesRegex(ValueError,'master'):
                migrate.convert_png(src,dst)
            self.assertEqual(src.read_bytes(),original)
            self.assertEqual((dst/src.name).read_bytes(),b'different original')

if __name__=='__main__': unittest.main()
