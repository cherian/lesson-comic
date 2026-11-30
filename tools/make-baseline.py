#!/usr/bin/env python3
"""Record current checks in <root>/ci-baseline.json before migrating content.

Usage: make-baseline.py [root] [--tools-dir DIR] [--jobs 2] [--details PATH]

Root defaults to LESSON_COMIC_ROOT or the current content git checkout.
--tools-dir can select a pre-change skill snapshot. Checks that fail are recorded,
not repaired, and do not make this command fail. Only `codex-review.py check`
runs; no new Codex review is requested. align.py and qa-check.py can refresh their
derived text reports.

Version 1 matches the content CI contract: each chapter has align, qa-check,
codex-review, qa and study booleans. Each science unit has teacher-smoke and a
teacher object with matches; false matches also records the committed sha256.
A grandfathered teacher must retain that exact hash until its inputs recover.
--details saves the timestamp, exit codes and sanitized checker output separately.
Teacher regeneration always runs in a temporary unit, including with older tools
that do not have an --out option; the original teacher.html is never a destination.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from school_root import resolve_root


CHECKERS = ('align.py', 'qa-check.py', 'codex-review.py', 'qa.js', 'study.js',
            'teacher-smoke.js', 'build-teacher.py')
CI_CHECKS = {'align': 'align.py', 'qa-check': 'qa-check',
             'codex-review': 'codex-review.py check', 'qa': 'qa.js', 'study': 'study.js'}


def output_tail(output, root, tools, temporary=None):
    """Keep useful diagnostics without publishing local checkout or home paths."""
    paths = [(str(root), '<root>'), (str(tools), '<tools>')]
    if temporary: paths.append((str(temporary), '<temporary-unit>'))
    for source, replacement in sorted(paths, key=lambda pair: len(pair[0]), reverse=True):
        output = output.replace(source, replacement)
    output = re.sub(r'/(?:Users|home)/[^/\s\'"<>]+', '<home>', output)
    output = re.sub(r'/(?:private/)?(?:tmp|var/folders)/[^\s\'"<>]+', '<temporary>', output)
    return output.strip()[-1600:]


def check(command, root, tools, temporary=None):
    env = os.environ.copy()
    env['LESSON_COMIC_ROOT'] = str(root)
    try:
        result = subprocess.run(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True)
        code, output = result.returncode, result.stdout + result.stderr
    except OSError as error:
        code, output = 127, str(error)
    return {'passed': code == 0, 'exit_code': code,
            'output_tail': output_tail(output, root, tools, temporary)}


def teacher_regeneration(unit, root, tools):
    committed = unit / 'teacher.html'
    original = committed.read_bytes() if committed.is_file() else None
    with tempfile.TemporaryDirectory(prefix='lesson-baseline-teacher-') as temporary:
        copy = Path(temporary) / unit.name
        copy.mkdir()
        shutil.copy2(unit / 'unit.json', copy / 'unit.json')
        for source in list(unit.glob('ch*/data.js')) + list(unit.glob('work/ch*/rubrics.json')):
            target = copy / source.relative_to(unit)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        result = check([sys.executable, str(tools / 'build-teacher.py'), str(copy)],
                       root, tools, Path(temporary))
        generated = copy / 'teacher.html'
        generated_bytes = generated.read_bytes() if generated.is_file() else None
        matches = original is not None and generated_bytes is not None and original == generated_bytes
        result['matches'] = matches
        result['regeneratedSha256'] = hashlib.sha256(generated_bytes).hexdigest() if generated_bytes is not None else None
        result['passed'] = result['passed'] and matches
        if not matches:
            reason = 'teacher.html is missing' if original is None else 'regeneration differs from committed teacher.html'
            result['output_tail'] = (result['output_tail'] + '\n' + reason).strip()
    return {'teacherRegeneration': result,
            'teacherSha256': hashlib.sha256(original).hexdigest() if original is not None else None,
            'grandfathered': original is not None and not result['passed']}


def chapter_checks(chapter, number, root, tools):
    unit = chapter.parent
    commands = {
        'align.py': [sys.executable, str(tools / 'align.py'), str(chapter)],
        'qa-check': [sys.executable, str(tools / 'qa-check.py'), str(unit), str(number)],
        'codex-review.py check': [sys.executable, str(tools / 'codex-review.py'), 'check', str(chapter)],
        'qa.js': ['node', str(tools / 'qa.js'), str(chapter)],
        'study.js': ['node', str(tools / 'study.js'), str(chapter)],
    }
    return {name: check(command, root, tools) for name, command in commands.items()}


def collect(root, tools, jobs):
    baseline = {'version': 1, 'generatedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'chapters': {}, 'units': {}}
    chapters, science_units = [], set()
    for manifest in sorted(root.glob('grade-*/*/*/unit.json')):
        unit = manifest.parent
        metadata = json.loads(manifest.read_text(encoding='utf-8'))
        numbers = {chapter['slug']: chapter['n'] for chapter in metadata['chapters']}
        if metadata.get('subject') == 'science' or (unit / 'teacher.html').is_file():
            science_units.add(unit)
            result = teacher_regeneration(unit, root, tools)
            baseline['units'][unit.relative_to(root).as_posix()] = result
            print(f'teacher regeneration {unit.relative_to(root)}: ' +
                  ('PASS' if result['teacherRegeneration']['passed'] else 'FAIL (recorded)'), flush=True)
        for data in sorted(unit.glob('ch*/data.js')):
            chapters.append((data.parent, numbers[data.parent.name]))
    if not chapters:
        raise ValueError('No chapter data.js files found under grade-*/*/*/.')

    teacher_results = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {}
        for unit in sorted(science_units):
            if (unit / 'teacher.html').is_file():
                future = pool.submit(check, ['node', str(tools / 'teacher-smoke.js'), str(unit)], root, tools)
                pending[future] = ('teacher', unit)
            else:
                teacher_results[unit] = {'passed': False, 'exit_code': None, 'applicable': False,
                                         'output_tail': 'teacher.html is missing'}
        for chapter, number in chapters:
            future = pool.submit(chapter_checks, chapter, number, root, tools)
            pending[future] = ('chapter', chapter)
        count = 0
        for future in as_completed(pending):
            kind, path = pending[future]
            result = future.result()
            if kind == 'teacher':
                teacher_results[path] = result
                print(f'teacher smoke {path.relative_to(root)}: ' +
                      ('PASS' if result['passed'] else 'FAIL (recorded)'), flush=True)
            else:
                relative = path.relative_to(root).as_posix()
                baseline['chapters'][relative] = {'checks': result}
                count += 1
                passed = sum(item['passed'] for item in result.values())
                print(f'[{count}/{len(chapters)}] {relative}: {passed}/{len(result)} checks passed', flush=True)
    for chapter, _ in chapters:
        teacher = teacher_results.get(chapter.parent, {'passed': True, 'exit_code': None, 'applicable': False,
                                                       'output_tail': 'not a science unit'})
        baseline['chapters'][chapter.relative_to(root).as_posix()]['checks']['teacher-smoke'] = teacher
    for unit in science_units:
        baseline['units'][unit.relative_to(root).as_posix()]['teacher-smoke'] = teacher_results[unit]
    return baseline


def ci_baseline(details):
    """Project measured results into the content repo's version-1 contract."""
    baseline = {'version': 1, 'chapters': {}, 'units': {}}
    for path, chapter in details['chapters'].items():
        baseline['chapters'][path] = {name: chapter['checks'][checker]['passed']
                                      for name, checker in CI_CHECKS.items()}
    for path, unit in details['units'].items():
        teacher = {'matches': unit['teacherRegeneration']['passed']}
        if not teacher['matches']:
            if unit['teacherSha256'] is None:
                raise ValueError(f'{path}/teacher.html is missing; cannot record a grandfathered teacher hash')
            teacher['sha256'] = unit['teacherSha256']
        baseline['units'][path] = {'teacher-smoke': unit['teacher-smoke']['passed'], 'teacher': teacher}
    return baseline


def write_json(destination, data):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', prefix='.ci-baseline-',
                                     dir=destination.parent, delete=False) as output:
        json.dump(data, output, indent=2, sort_keys=True, ensure_ascii=False)
        output.write('\n')
    os.replace(output.name, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?')
    parser.add_argument('--tools-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--details', type=Path, help='write detailed check results to a separate JSON file')
    args = parser.parse_args()
    if args.jobs < 1: parser.error('--jobs must be at least 1')
    try:
        root = Path(resolve_root(args.root))
        destination = root / 'ci-baseline.json'
        detail_path = args.details.expanduser().resolve() if args.details else None
        if detail_path == destination.resolve():
            raise ValueError('--details must be separate from ci-baseline.json')
        tools = args.tools_dir.expanduser().resolve()
        missing = [name for name in CHECKERS if not (tools / name).is_file()]
        if missing: raise ValueError('Missing checker tools: ' + ', '.join(missing))
        details = collect(root, tools, args.jobs)
        baseline = ci_baseline(details)
        if detail_path:
            write_json(detail_path, details)
        write_json(destination, baseline)
        print(f'Wrote ci-baseline.json: {len(baseline["chapters"])} chapters, '
              f'{len(baseline["units"])} science units. Existing failures are recorded.', flush=True)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f'make-baseline: {error}\n')


if __name__ == '__main__':
    main()
