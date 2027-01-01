#!/usr/bin/env python3
"""Check MP4 files and optionally remux them with FFmpeg."""

import argparse
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


def ffmpeg(*args):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin',
                    *args], check=True, stderr=subprocess.PIPE, text=True,
                   errors='replace')


def check(path):
    ffmpeg('-xerror', '-i', str(path), '-map', '0:v?', '-map', '0:a?',
           '-f', 'null', '-')


def remux(source, in_place):
    if in_place and source.is_symlink():
        raise ValueError('In-place replacement of a symlink is not supported')
    target = source if in_place else source.with_name(f'fixed_{source.name}')
    original = source.stat()
    with tempfile.TemporaryDirectory(prefix='.mp4checkfix-', dir=source.parent) as tmp:
        candidate = Path(tmp) / 'output.mp4'
        ffmpeg('-i', str(source), '-map', '0', '-c', 'copy', '-movflags', '+faststart',
               '-f', 'mp4', str(candidate))
        check(candidate)
        if in_place:
            current = source.stat()
            if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns) != (
                    original.st_dev, original.st_ino, original.st_size, original.st_mtime_ns):
                raise ValueError('Source changed during remux; not replacing it')
            candidate.chmod(stat.S_IMODE(original.st_mode))
            os.replace(candidate, target)
        else:
            # Reserve the destination without clobbering an existing path.
            with target.open('xb'):
                pass
            try:
                os.replace(candidate, target)
            except OSError:
                target.unlink()
                raise
    print(f'{target}: Verified remux saved.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--remux', action='store_true', help='Remux even if the input passes validation')
    parser.add_argument('--in-place', action='store_true', help='Replace the source after validating the remux')
    parser.add_argument('files', nargs='*', type=Path, help='MP4 files (default: MP4 files in the current directory)')
    args = parser.parse_args()
    if not shutil.which('ffmpeg'):
        parser.exit(1, 'FFmpeg not found on PATH.\n')
    files = args.files or sorted(p for p in Path.cwd().iterdir()
                                 if p.is_file() and p.suffix.lower() == '.mp4')
    failed = False
    for path in files:
        path = path.absolute()
        try:
            if not path.is_file():
                raise ValueError('Not a regular file')
            if not args.remux:
                try:
                    check(path)
                except subprocess.CalledProcessError as error:
                    print(f'{path}: Integrity check failed: {error.stderr.strip()}', file=sys.stderr)
                    if not sys.stdin.isatty() or input('Attempt remux? [y/N] ').strip().lower() != 'y':
                        failed = True
                        continue
                else:
                    print(f'{path}: No integrity issues found.')
                    continue
            remux(path, args.in_place)
        except subprocess.CalledProcessError as error:
            print(f'{path}: Remux failed: {error.stderr.strip()}', file=sys.stderr)
            failed = True
        except (OSError, ValueError, EOFError) as error:
            print(f'{path}: {error}', file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
