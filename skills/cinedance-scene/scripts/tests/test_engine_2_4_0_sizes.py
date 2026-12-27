#!/usr/bin/env python3
"""2.4.0 the engine's own size choice leans closer (`shot_layout` live, the default): the peak plays close (else tight)
when its angle allows it; while under 30 % of the story shots so far are chest or closer, a medium or full face shot
goes to chest (NOTES B-PEAKSIZE / B-SIZE30). A forced size wins; `shot_layout: "plan"` keeps the 2.3.2 sizes.
    python3 -I scripts/tests/test_engine_2_4_0_sizes.py"""
import os
os.environ.setdefault('SCENE_CUTS', 'engine')    # CineDance 1.2: these tests cover the engine's own cuts
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_engine_2_3_2 as H  # noqa: E402  (the in-memory build helpers)

EX = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'examples')


def bakery():
    return H.load('worked_bakery.json')


def peak_shot(sc):
    return next(b for b in sc.beats if b.get('peak'))


def notes(sc, code):
    return [f for f in sc.fixes if f[1] == code]


class PeakSize(unittest.TestCase):
    def test_unforced_peak_plays_close(self):
        sc = H.build(bakery())
        self.assertIn(peak_shot(sc).size, ('close', 'tight'))
        self.assertTrue(notes(sc, 'B-PEAKSIZE'))
        self.assertFalse([c for c in sc.checks if c[1] == 'B-PEAKSIZE'])

    def test_plan_keeps_the_old_size(self):
        s = bakery()
        s['shot_layout'] = 'plan'
        sc = H.build(s)
        self.assertEqual(peak_shot(sc).size, 'medium')
        self.assertFalse(notes(sc, 'B-PEAKSIZE'))

    def test_forced_size_wins(self):
        s = bakery()
        b = next(x for x in s['beats'] if x.get('peak'))
        b.setdefault('force', {})['size'] = 'medium'
        sc = H.build(s)
        self.assertEqual(peak_shot(sc).size, 'medium')
        self.assertTrue([c for c in sc.checks if c[1] == 'B-PEAKSIZE'])     # the forced choice is named


class CloserShare(unittest.TestCase):
    def test_first_face_shot_goes_chest(self):
        sc = H.build(bakery())
        story = [b for b in sc.beats if b.angle != 'opener']
        closer = sum(1 for b in story if b.size in ('chest', 'close', 'tight'))
        self.assertGreaterEqual(closer, 0.3 * len(story))
        self.assertTrue(notes(sc, 'B-SIZE30'))

    def test_plan_share_unchanged(self):
        s = bakery()
        s['shot_layout'] = 'plan'
        sc = H.build(s)
        self.assertFalse(notes(sc, 'B-SIZE30'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
