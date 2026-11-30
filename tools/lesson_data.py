"""Read the data-only JavaScript wrapper used by lesson chapters; never execute it."""
import json
from pathlib import Path
import re

_ASSIGNMENT = re.compile(r'\s*window\.LESSON\s*=\s*(.*?)\s*;\s*', re.DOTALL)


def _invalid_constant(value):
    raise ValueError(f'{value} is not valid JSON')


def parse_lesson(source):
    """Return the object in exactly ``window.LESSON = <JSON>;``."""
    match = _ASSIGNMENT.fullmatch(source)
    if not match:
        raise ValueError('data.js must contain only window.LESSON = <JSON>;')
    lesson = json.loads(match.group(1), parse_constant=_invalid_constant)
    if not isinstance(lesson, dict):
        raise ValueError('window.LESSON must be a JSON object')
    return lesson


def load_lesson(path):
    """Load a data.js path or chapter directory as strict JSON."""
    path = Path(path)
    if path.is_dir():
        path = path / 'data.js'
    try:
        return parse_lesson(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        raise ValueError(f'{path}: {exc}') from exc
