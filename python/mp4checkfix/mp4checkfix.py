#!/usr/bin/env python3
"""Check MP4 files and optionally remux them with FFmpeg."""

import argparse
import errno
import json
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


def packet_counts(path):
    result = subprocess.run([
        'ffprobe', '-v', 'error', '-count_packets', '-show_entries',
        'stream=index,codec_type,nb_frames,nb_read_packets', '-of', 'json', str(path),
    ], capture_output=True, text=True, errors='replace', check=True)
    counts = []
    for stream in json.loads(result.stdout).get('streams', []):
        if stream['codec_type'] not in ('audio', 'video'):
            continue
        indexed = int(stream.get('nb_frames', 'N/A').replace('N/A', '0'))
        read = int(stream.get('nb_read_packets', 'N/A').replace('N/A', '0'))
        if indexed and indexed != read:
            raise ValueError(f"Stream {stream['index']}: {indexed} indexed samples, read {read} packets")
        counts.append((stream['codec_type'], read))
    if result.stderr.strip():
        raise ValueError(result.stderr.strip())
    return counts


def check(path):
    counts = packet_counts(path)
    ffmpeg('-xerror', '-i', str(path), '-map', '0:v?', '-map', '0:a?',
           '-f', 'null', '-')
    return counts


def publish_new(candidate, target):
    try:
        os.link(candidate, target)
    except OSError as error:
        if error.errno not in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.EOPNOTSUPP):
            raise
        # Android shared storage may not support hardlinks. Never replace or unlink
        # the destination by name in this fallback: it may have changed owners.
        with candidate.open('rb') as src, target.open('xb') as dst:
            try:
                shutil.copyfileobj(src, dst)
                dst.flush()
            except OSError as copy_error:
                raise OSError(f'Copy failed; output may be incomplete: {copy_error}') from copy_error


def remux(source, in_place):
    if in_place and source.is_symlink():
        raise ValueError('In-place replacement of a symlink is not supported')
    target = source if in_place else source.with_name(f'fixed_{source.name}')
    original = source.stat()
    with tempfile.TemporaryDirectory(prefix='.mp4checkfix-', dir=source.parent) as tmp:
        candidate = Path(tmp) / 'output.mp4'
        source_counts = packet_counts(source) if in_place else None
        ffmpeg('-i', str(source), '-map', '0', '-c', 'copy',
               '-movflags', '+faststart+use_metadata_tags', '-f', 'mp4', str(candidate))
        candidate_counts = check(candidate)
        if in_place:
            if source_counts != candidate_counts:
                raise ValueError('Audio/video packet counts changed during remux; not replacing the source')
            current = source.stat()
            if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns) != (
                    original.st_dev, original.st_ino, original.st_size, original.st_mtime_ns):
                raise ValueError('Source changed during remux; not replacing it')
            candidate.chmod(stat.S_IMODE(original.st_mode))
            os.replace(candidate, target)
        else:
            publish_new(candidate, target)
    print(f'{target}: Verified remux saved.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--remux', action='store_true', help='Remux even if the input passes validation')
    parser.add_argument('--in-place', action='store_true', help='Replace the source after validating the remux')
    parser.add_argument('files', nargs='*', type=Path, help='MP4 files (default: MP4 files in the current directory)')
    args = parser.parse_args()
    if not all(shutil.which(tool) for tool in ('ffmpeg', 'ffprobe')):
        parser.exit(1, 'ffmpeg and ffprobe are required on PATH.\n')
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
                except (subprocess.CalledProcessError, ValueError) as error:
                    detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else str(error)
                    print(f'{path}: Integrity check failed: {detail}', file=sys.stderr)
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
