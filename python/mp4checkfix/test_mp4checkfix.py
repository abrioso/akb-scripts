import errno
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import mp4checkfix

SCRIPT = Path(__file__).with_name('mp4checkfix.py')


class PublishTests(unittest.TestCase):
    def test_exclusive_copy_when_hardlinks_are_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'candidate.mp4'
            target = source.with_name('output.mp4')
            source.write_bytes(b'candidate')
            with mock.patch.object(mp4checkfix.os, 'link', side_effect=OSError(errno.EPERM, 'unsupported')):
                mp4checkfix.publish_new(source, target)
                self.assertEqual(target.read_bytes(), b'candidate')
                source.write_bytes(b'other')
                with self.assertRaises(FileExistsError):
                    mp4checkfix.publish_new(source, target)
                self.assertEqual(target.read_bytes(), b'candidate')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg tools required')
class Mp4CheckFixTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / 'a clip.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                        'color=size=64x64:duration=0.25', '-c:v', 'mpeg4', str(self.src)], check=True)
        self.original = self.src.read_bytes()
        self.dst = self.src.with_name('fixed_a clip.mp4')

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args, str(self.src)],
                              capture_output=True, text=True)

    def assert_faststart(self, path):
        data = path.read_bytes()
        self.assertGreaterEqual(data.find(b'moov'), 0)
        self.assertLess(data.find(b'moov'), data.find(b'mdat'))

    def test_remux_keeps_source(self):
        result = self.cli('--remux')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.src.read_bytes(), self.original)
        self.assert_faststart(self.dst)

    def test_explicit_in_place(self):
        result = self.cli('--remux', '--in-place')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_faststart(self.src)
        self.assertFalse(self.dst.exists())

    def test_existing_output_is_not_overwritten(self):
        self.dst.write_bytes(b'existing')
        self.assertNotEqual(self.cli('--remux').returncode, 0)
        self.assertEqual(self.dst.read_bytes(), b'existing')
        self.assertEqual(self.src.read_bytes(), self.original)

    def probe(self, path, *args):
        return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-of', 'json',
                                                    *args, str(path)]))

    def test_truncated_indexed_video_is_not_replaced(self):
        self.assertEqual(self.cli('--remux', '--in-place').returncode, 0)
        packets = self.probe(self.src, '-show_packets')['packets']
        truncated = self.src.read_bytes()[:int(packets[len(packets) // 2]['pos'])]
        self.src.write_bytes(truncated)
        for args in ((), ('--remux', '--in-place')):
            result = self.cli(*args)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn('indexed samples', result.stderr)
            self.assertEqual(self.src.read_bytes(), truncated)

    def test_remux_preserves_camera_metadata(self):
        tagged = self.src.with_name('tagged.mp4')
        gps = '+38.7000-009.1000/'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.src), '-c', 'copy',
                        '-movflags', '+use_metadata_tags', '-metadata',
                        f'com.apple.quicktime.location.ISO6709={gps}', '-metadata',
                        'com.apple.quicktime.make=Example Camera', str(tagged)], check=True)
        tagged.replace(self.src)
        result = self.cli('--remux', '--in-place')
        self.assertEqual(result.returncode, 0, result.stderr)
        tags = self.probe(self.src, '-show_format')['format']['tags']
        self.assertEqual(tags['com.apple.quicktime.location.ISO6709'], gps)
        self.assertEqual(tags['com.apple.quicktime.make'], 'Example Camera')

    def test_failed_remux_preserves_original(self):
        self.src.write_bytes(b'invalid MP4')
        self.assertNotEqual(self.cli('--remux', '--in-place').returncode, 0)
        self.assertEqual(self.src.read_bytes(), b'invalid MP4')
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])
