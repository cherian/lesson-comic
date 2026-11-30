"""Version-1 schema checks copied from Picture Scholars publish/ci_checks.py.

Source revision: f89534e17b03c4ae050a9ad0d55bd2e46c971bb7.
read_baseline validates chapters; make_plan validates each science unit's teacher.
This fixture keeps the skill tests independent of an installed content checkout.
"""
import json
import re

CHECKS = ('align', 'qa-check', 'codex-review', 'qa', 'study')


def read_baseline(path):
    baseline = json.loads(path.read_text())
    if not isinstance(baseline, dict) or baseline.get('version') != 1:
        raise ValueError('unsupported ci-baseline.json schema')
    if not isinstance(baseline.get('chapters'), dict) or not isinstance(baseline.get('units'), dict):
        raise ValueError('ci-baseline.json must contain chapters and units objects')
    for path, checks in baseline['chapters'].items():
        if not isinstance(checks, dict) or any(type(checks.get(name)) is not bool for name in CHECKS):
            raise ValueError(f'baseline chapter {path} must record a boolean for every check')
    for unit, record in baseline['units'].items():
        if not isinstance(record, dict) or type(record.get('teacher-smoke')) is not bool:
            raise ValueError(f'base baseline is missing science unit {unit}')
        teacher = record.get('teacher')
        if not isinstance(teacher, dict) or type(teacher.get('matches')) is not bool:
            raise ValueError(f'baseline needs teacher.matches for {unit}')
        if not teacher['matches'] and not re.fullmatch(r'[0-9a-f]{64}', teacher.get('sha256', '')):
            raise ValueError(f'grandfathered teacher.html needs its baseline sha256 for {unit}')
    return baseline
