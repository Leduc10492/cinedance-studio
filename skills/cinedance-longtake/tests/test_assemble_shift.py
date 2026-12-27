#!/usr/bin/env python3
"""cd 1.2.5: `assemble` applies the measured scale and shift to the second clip at every scale, a pure shift included.

Two clips show the same white box on grey; the second is drawn displaced by a known scale and shift. After `assemble` with that
correction the box sits in the same place before and after the blend. Needs ffmpeg and ffprobe only (no numpy, no
opencv): the test is skipped without them.

    python3 -I -B tests/test_assemble_shift.py
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import lt_tools  # noqa: E402

W, H, FPS = 320, 240, 24
BOX = (100, 60, 40, 80)            # x, y, w, h of the box in clip 1


def clip(path, box, seconds):
    x, y, w, h = box
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'color=c=gray:s=%dx%d:r=%d:d=%s,drawbox=x=%d:y=%d:w=%d:h=%d:color=white:t=fill' % (W, H, FPS, seconds, x, y, w, h),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '10', '-pix_fmt', 'yuv420p', path], check=True)


def box_at(film, t):
    """(left, right, top, bottom) of the white box in the frame at t seconds."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', film, '-frames:v', '1', '-vf', 'format=gray',
                          '-f', 'rawvideo', '-'], check=True, capture_output=True).stdout
    assert len(raw) == W * H, len(raw)
    cols = [x for x in range(W) if max(raw[y * W + x] for y in range(0, H, 4)) > 200]
    rows = [y for y in range(H) if max(raw[y * W + x] for x in range(0, W, 4)) > 200]
    edge = min(min(raw[y * W + x] for y in range(H) for x in (0, 1, W - 2, W - 1)),
               min(raw[y * W + x] for x in range(W) for y in (0, 1, H - 2, H - 1)))
    return (cols[0], cols[-1], rows[0], rows[-1]), edge


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg and ffprobe are needed')
class AssembleShift(unittest.TestCase):
    def case(self, s, dx, dy):
        cx, cy = W / 2, H / 2
        x, y, w, h = BOX
        # where the box is in clip 2, so that  s * (p - centre) + centre + shift  puts it back on clip 1's box
        b2 = (round((x - dx - cx) / s + cx), round((y - dy - cy) / s + cy), round(w / s), round(h / s))
        d = tempfile.mkdtemp()
        try:
            c1, c2, film = (os.path.join(d, n) for n in ('c1.mp4', 'c2.mp4', 'film.mp4'))
            clip(c1, BOX, 4)
            clip(c2, b2, 4)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(lt_tools.cmd_assemble(c1, c2, 1.0, 2.0, 1.0, s, dx, dy, film), 0)
            (before, _), (after, edge) = box_at(film, 1.0), box_at(film, 4.0)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        for name, a, b in zip(('left', 'right', 'top', 'bottom'), before, after):
            self.assertLessEqual(abs(a - b), 2, 'scale %s shift %s, %s: the %s edge of the box is at %d before the blend '
                                 'and at %d after it' % (s, dx, dy, name, a, b))
        # the background is grey: a black margin left in the frame after the blend would show at an edge
        self.assertGreater(edge, 80, 'scale %s shift %s, %s: a black margin of the corrected clip shows at the edge' % (s, dx, dy))

    def test_a_pure_shift_right(self):
        self.case(1.0, 12, 0)

    def test_a_pure_shift_left_and_down(self):
        self.case(1.0, -12, 8)

    def test_an_odd_shift(self):
        self.case(1.0, 7, -5)

    def test_larger_with_a_shift_past_its_margin(self):
        self.case(1.02, 12, -6)

    def test_larger_with_a_small_shift(self):
        self.case(1.05, 3, -2)

    def test_smaller_with_a_shift(self):
        self.case(0.96, -9, 4)

    def test_no_correction(self):
        self.case(1.0, 0, 0)


if __name__ == '__main__':
    unittest.main()
