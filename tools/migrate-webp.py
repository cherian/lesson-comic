#!/usr/bin/env python3
"""Migrate one unit's accepted PNG art to WebP without rebuilding chapter pages.

Usage: migrate-webp.py <unit> [--root SCHOOL] [--check-chapters 1,2]
Run make-baseline.py first. PNG masters remain in work/chNN/masters. The report
at work/migrate-webp.json records each review's original and final state; stale
or missing reviews are preserved, never turned into approvals. qa.js/study.js
run after migration (all chapters by default). Indexes alone are regenerated.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from lesson_data import parse_lesson

TOOLS = Path(__file__).resolve().parent
QUALITY, METHOD = 80, 6
_spec = importlib.util.spec_from_file_location('codex_review', TOOLS / 'codex-review.py')
review = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(review)


def write_atomic(path, text):
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(text)
    try:
        if path.exists(): os.chmod(tmp, path.stat().st_mode)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def normalize_lesson(chapter):
    """Remove legacy leading comments without evaluating any JavaScript."""
    path = chapter / 'data.js'
    source = path.read_text(encoding='utf-8')
    normalized = re.sub(r'\A(?:\s*(?:/\*.*?\*/|//[^\r\n]*))+\s*', '', source, flags=re.DOTALL)
    try:
        lesson = parse_lesson(normalized)
    except ValueError as exc:
        raise ValueError(f'{path}: {exc}') from exc
    # Validate before writing; review fingerprints use the same strict loader.
    if normalized != source:
        write_atomic(path, normalized)
    return lesson


def convert_png(source, masters):
    """Encode and keep a byte-identical master; the caller removes PNGs after patching."""
    source, masters = Path(source), Path(masters)
    masters.mkdir(parents=True, exist_ok=True)
    master, target = masters / source.name, source.with_suffix('.webp')
    if master.exists() and master.read_bytes() != source.read_bytes():
        raise ValueError(f'conflicting master: {master}; original left in place')
    with tempfile.NamedTemporaryFile(suffix='.webp', dir=source.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        subprocess.run(['cwebp', '-quiet', '-q', str(QUALITY), '-m', str(METHOD), str(source), '-o', str(tmp)], check=True)
        if target.exists() and target.read_bytes() != tmp.read_bytes():
            raise ValueError(f'conflicting WebP: {target}; original left in place')
        if not master.exists(): shutil.copy2(source, master)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def review_state(chapter):
    files, work = review.chapter_files(str(chapter))
    record = Path(work) / 'review-codex.json'
    if not record.exists(): return 'missing'
    return 'fresh' if review.check(str(record), review.fingerprint(str(chapter))) is None else 'stale'


def rewrite_refs(text, names):
    # Rewrite known accepted panel names wherever they occur in a path/HTML/JSON
    # string. Candidate and screenshot names are deliberately absent from names.
    if not names: return text
    pattern = r'(?<![\w.-])(' + '|'.join(re.escape(x) for x in sorted(names, key=len, reverse=True)) + r')(?![\w.-])'
    return re.sub(pattern, lambda m: os.path.splitext(m[0])[0] + '.webp', text)


def rewrite_generator(text, names):
    text = rewrite_refs(text, names)
    tree = ast.parse(text)
    data = text.encode('utf-8')
    lines = data.splitlines(keepends=True)
    offsets = [0]
    for line in lines: offsets.append(offsets[-1] + len(line))
    def bounds(node):
        return offsets[node.lineno - 1] + node.col_offset, offsets[node.end_lineno - 1] + node.end_col_offset
    edits = []
    needs_os = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            sl = node.slice
            if sl.lower is None and sl.step is None and isinstance(sl.upper, ast.UnaryOp) and isinstance(sl.upper.op, ast.USub) and isinstance(sl.upper.operand, ast.Constant) and sl.upper.operand.value == 4:
                a, b = bounds(node); x, y = bounds(node.value)
                edits.append((a, b, b'os.path.splitext(' + data[x:y] + b')[0]')); needs_os = True
        # Existing generators use assignments or dict(img=...) with f-strings,
        # concatenation and conditional SVG/PNG suffixes. Screenshots stay PNG.
        panel_value = None
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id in ('img', 'image') for t in targets):
                panel_value = node.value
        elif isinstance(node, ast.keyword) and node.arg in ('img', 'image'):
            panel_value = node.value
        if panel_value is not None:
            a, b = bounds(panel_value)
            changed = re.sub(rb'\.png(?=[\x22\x27])', b'.webp', data[a:b])
            if changed != data[a:b]: edits.append((a, b, changed))
    for a, b, value in sorted(edits, reverse=True): data = data[:a] + value + data[b:]
    text = data.decode('utf-8')
    if needs_os and not any(isinstance(n, ast.Import) and any(a.name == 'os' and a.asname in (None, 'os') for a in n.names) for n in tree.body):
        # Preserve shebang, module docstring and future imports.
        parsed = ast.parse(text); after = 1 if text.startswith('#!') else 0
        for n in parsed.body:
            if (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)) or (isinstance(n, ast.ImportFrom) and n.module == '__future__'):
                after = n.end_lineno
            else: break
        lines = text.splitlines(keepends=True); lines.insert(after, 'import os\n'); text = ''.join(lines)
    ast.parse(text)
    return text


def migrate_unit(unit, root=None, run_checks=True, check_chapters=None):
    unit = Path(unit).resolve()
    root = Path(root).resolve() if root else unit.parents[2]
    if not (unit / 'unit.json').is_file(): raise ValueError(f'unit.json not found: {unit}')
    if not unit.is_relative_to(root): raise ValueError('unit must be inside school root')
    chapters = sorted(p.parent for p in unit.glob('ch*/data.js'))
    report_path = unit / 'work/migrate-webp.json'; report_path.parent.mkdir(exist_ok=True)
    report = {'version': 1, 'unit': unit.relative_to(root).as_posix(), 'chapters': {}, 'checks': {}}
    names = set()
    for chapter in chapters:
        lesson = normalize_lesson(chapter)  # Refuse malformed data before changing any images.
        state = review_state(chapter)
        report['chapters'][chapter.name] = {'before': state, 'after': None, 'converted': 0}
        names.update(p.name for p in chapter.glob('*.png'))
        # A retry also updates generators/manifest refs for chapters already
        # completed before a later chapter failed.
        names.update(Path(p['img']).with_suffix('.png').name for p in lesson.get('panels', [])
                     if p.get('img', '').endswith('.webp'))
    write_atomic(report_path, json.dumps(report, indent=2) + '\n')
    # Compile generator edits before mutation so unsupported Python cannot leave
    # partially rewritten chapter data or a newly stale approval.
    changes = {}
    for f in (unit / 'work').rglob('*'):
        if not f.is_file() or any(p in ('.git', '.cache', 'candidates', 'rejected', 'masters') for p in f.relative_to(unit / 'work').parts): continue
        if f.suffix in ('.py', '.js', '.mjs', '.sh'):
            old = f.read_text(encoding='utf-8')
            new = rewrite_generator(old, names) if f.suffix == '.py' else rewrite_refs(old, names)
            if new != old: changes[f] = new
    for chapter in chapters:
        work = unit / 'work' / chapter.name[:4]
        files = sorted(chapter.glob('*.png'))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda p: convert_png(p, work / 'masters'), files))
        for filename in ('data.js', 'index.html'):
            f = chapter / filename
            if f.exists(): write_atomic(f, rewrite_refs(f.read_text(encoding='utf-8'), names))
        # Keep all originals until the complete chapter encodes and both page
        # references are patched. Failed encoding batches can safely be retried.
        for source in files: source.unlink()
        entry = report['chapters'][chapter.name]; entry['converted'] = len(files)
        if entry['before'] == 'fresh':
            record_path = work / 'review-codex.json'; record = json.loads(record_path.read_text())
            record['fingerprint'] = review.fingerprint(str(chapter))
            write_atomic(record_path, json.dumps(record, ensure_ascii=False, indent=1) + '\n')
        entry['after'] = review_state(chapter)
        if entry['after'] != entry['before']: raise ValueError(f'{chapter.name}: review state changed unexpectedly')
        write_atomic(report_path, json.dumps(report, indent=2) + '\n')
        print(f'{chapter.name}: {len(files)} PNGs -> WebP; review {entry["before"]} -> {entry["after"]}', flush=True)
    for f, text in changes.items(): write_atomic(f, text)
    manifest = unit / 'unit.json'
    write_atomic(manifest, rewrite_refs(manifest.read_text(encoding='utf-8'), names))
    subprocess.run([sys.executable, str(TOOLS / 'build-index.py'), str(root)], check=True)
    if run_checks:
        for chapter in chapters:
            if check_chapters is not None and int(chapter.name[2:4]) not in check_chapters: continue
            results = {}
            for name in ('qa.js', 'study.js'):
                result = subprocess.run(['node', str(TOOLS / name), str(chapter)], capture_output=True, text=True)
                results[name] = {'passed': result.returncode == 0, 'exit_code': result.returncode,
                                 'output': (result.stdout + result.stderr)[-4000:].replace(str(root), '<root>').replace(str(TOOLS), '<tools>')}
                print(f'{chapter.name}: {name} {"PASS" if result.returncode == 0 else "FAIL"}', flush=True)
            report['checks'][chapter.name] = results
            write_atomic(report_path, json.dumps(report, indent=2) + '\n')
    report['complete'] = True
    write_atomic(report_path, json.dumps(report, indent=2) + '\n')
    for state in ('stale', 'missing'):
        print(f'{state} reviews (preserved): ' + ', '.join(k for k, v in report['chapters'].items() if v['after'] == state))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unit', type=Path)
    parser.add_argument('--root', type=Path)
    parser.add_argument('--check-chapters', help='comma-separated chapter numbers; default: all')
    args = parser.parse_args()
    selected = {int(n) for n in args.check_chapters.split(',')} if args.check_chapters else None
    try: report = migrate_unit(args.unit, args.root, check_chapters=selected)
    except (ValueError, OSError, subprocess.CalledProcessError) as e: parser.exit(1, f'migration failed: {e}\n')
    return 0 if all(r['passed'] for c in report['checks'].values() for r in c.values()) else 1

if __name__ == '__main__': sys.exit(main())
