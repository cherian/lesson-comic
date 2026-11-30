#!/usr/bin/env python3
"""Resolve the content root from an argument, LESSON_COMIC_ROOT, or the current git checkout."""
import os
from pathlib import Path
import subprocess
import sys


def resolve_root(explicit=None, cwd=None):
    selected = explicit or os.environ.get('LESSON_COMIC_ROOT')
    if selected:
        root = Path(selected).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f'content root is not a directory: {root}')
        return str(root)
    result = subprocess.run(['git', '-C', str(cwd or Path.cwd()), 'rev-parse', '--show-toplevel'],
                            capture_output=True, text=True)
    if result.returncode == 0:
        root = Path(result.stdout.strip()).resolve()
        if any(path.is_dir() for path in root.glob('grade-*')):
            return str(root)
    raise ValueError('Set LESSON_COMIC_ROOT to the content checkout, or run from its git checkout containing grade-*/.')


if __name__ == '__main__':
    try:
        print(resolve_root(sys.argv[1] if len(sys.argv) > 1 else None))
    except ValueError as exc:
        sys.exit(str(exc))
