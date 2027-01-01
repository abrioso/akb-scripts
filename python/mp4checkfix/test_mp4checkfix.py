import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('mp4checkfix.py')


@unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg required')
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

    def test_failed_remux_preserves_original(self):
        self.src.write_bytes(b'invalid MP4')
        self.assertNotEqual(self.cli('--remux', '--in-place').returncode, 0)
        self.assertEqual(self.src.read_bytes(), b'invalid MP4')
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])
