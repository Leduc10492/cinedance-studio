#!/usr/bin/env python3
"""2.4.0 (C) the shot layout: density cuts (1-2 events per shot, an action shot 3 s or less, the spectacular moment its
own shot), a cut per 3 s of story, and the CHECKs B-DENSE, B-ACTLONG, B-CUTS, B-SIZE30, B-PEAKSIZE, B-SAMESETUP;
`shot_layout: "plan"` restores the 2.3.2 layout.   python3 -I scripts/tests/test_engine_2_4_0_layout.py"""
import os
os.environ.setdefault('SCENE_CUTS', 'engine')    # CineDance 1.2: these tests cover the engine's own cuts
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_engine_2_3_2 as H  # noqa: E402  (the in-memory build helpers)

G = H.G


def kitchen():
    return H.load('worked_kitchen.json')


def spaced(action=True):
    """the kitchen with a wordless last beat of 5 s whose two events sit 2.6 s apart (a cut fits between them)."""
    s = kitchen()
    b = s['beats'][-1]
    for k in ('say', 'turn', 'by', 'leak', 'lands', 'peak', 'key', 'say_t'):
        b.pop(k, None)
    b['type'] = 'alone'
    b['do'] = {'en': '@abel stands at the sink with the cup; at 11 s @abel sets the cup down in the sink; at 13.6 s he turns off the tap',
               'zh': '@abel 拿着杯子站在水槽前；11秒时 @abel 把杯子放进水槽；13.6秒时他关上水龙头'}
    if action:
        s['genre'] = 'action'
    return s


class Splits(unittest.TestCase):
    def test_action_beat_is_cut(self):
        sc = H.build(spaced())
        self.assertEqual(len(sc.beats), 5)     # 4 beats (no opener in the kitchen), one more from the cut
        self.assertTrue(any(b.get('_dense') for b in sc.beats))

    def test_no_cut_with_plan(self):
        s = spaced()
        s['shot_layout'] = 'plan'
        sc = H.build(s)
        self.assertFalse(any(b.get('_dense') for b in sc.beats))

    def test_no_cut_when_margins_break(self):
        sc = H.build(kitchen())          # the kitchen's events sit under 1.5 s apart: no density cut
        self.assertFalse(any(b.get('_dense') for b in sc.beats))


class HalfSecond(unittest.TestCase):
    """C2: a density cut sits on a half second, 0.4 s after the event before it, 0.6 s before the event after it."""
    def test_half_second_cut(self):
        s = spaced()
        s['beats'][-1]['do'] = {'en': '@abel stands at the sink with the cup; at 11 s @abel sets the cup down in the sink; '
                                      'at 12.4 s he turns off the tap',
                                'zh': '@abel 拿着杯子站在水槽前；11秒时 @abel 把杯子放进水槽；12.4秒时他关上水龙头'}
        sc = H.build(s)
        self.assertEqual([(b.ts, b.te) for b in sc.beats][-2:], [(10, 11.5), (11.5, 15)])
        self.assertIn('11.5', H.shot(sc.text, 5))
        self.assertFalse([c for c in sc.checks if c[1] == 'F-CUT'])

    def test_shift_fires_and_is_named(self):
        """C3: the later event moves (11.8 s -> 12.1 s) so a cut fits at 11.5 s; NOTE F-SHIFT names it."""
        s = spaced()
        s['beats'][-1]['do'] = {'en': '@abel stands at the sink with the cup; at 11 s @abel sets the cup down in the sink; '
                                      'at 11.8 s he turns off the tap',
                                'zh': '@abel 拿着杯子站在水槽前；11秒时 @abel 把杯子放进水槽；11.8秒时他关上水龙头'}
        sc = H.build(s)
        self.assertEqual([(b.ts, b.te) for b in sc.beats][-2:], [(10, 11.5), (11.5, 15)])
        self.assertIn('12.1', H.shot(sc.text, 5))
        self.assertNotIn('11.8', sc.text)
        self.assertTrue([t for t in sc.tips if t.startswith('F-SHIFT') and '11.8 s → 12.1 s' in t])
        sz = H.build(s, lang='zh')
        self.assertIn('12.1秒', H.shot(sz.text, 5, 'zh'))

    def test_no_shift_over_06(self):
        """the key event needs 1.0 s after the cut: 11.5 s -> 12.5 s is a 1.0 s shift, over 0.6 s: no cut, no shift."""
        s = spaced()
        s['beats'][-1]['do'] = {'en': '@abel stands at the sink with the cup; at 11 s @abel sets the cup down in the sink; '
                                      'at 11.5 s he turns off the tap',
                                'zh': '@abel 拿着杯子站在水槽前；11秒时 @abel 把杯子放进水槽；11.5秒时他关上水龙头'}
        s['beats'][-1]['key'] = 11.5
        sc = H.build(s)
        self.assertFalse(any(b.get('_dense') for b in sc.beats))
        self.assertFalse([t for t in sc.tips if t.startswith('F-SHIFT')])

    def test_plan_never_shifts(self):
        s = spaced()
        s['shot_layout'] = 'plan'
        s['beats'][-1]['do'] = {'en': '@abel stands at the sink with the cup; at 11 s @abel sets the cup down in the sink; '
                                      'at 11.8 s he turns off the tap',
                                'zh': '@abel 拿着杯子站在水槽前；11秒时 @abel 把杯子放进水槽；11.8秒时他关上水龙头'}
        sc = H.build(s)
        self.assertFalse([t for t in sc.tips if t.startswith('F-SHIFT')])


class Checks(unittest.TestCase):
    def test_dense_advice_names_seconds(self):
        sc = H.build(kitchen())
        self.assertTrue(any('fits if the events from' in c[2] for c in H.checks(sc, 'B-DENSE')))

    def test_cuts_dense_fire(self):
        sc = H.build(kitchen())
        self.assertTrue(H.checks(sc, 'B-CUTS'))
        self.assertTrue(H.checks(sc, 'B-DENSE'))

    def test_plan_silent(self):
        s = kitchen()
        s['shot_layout'] = 'plan'
        sc = H.build(s)
        for c in ('B-CUTS', 'B-DENSE', 'B-ACTLONG', 'B-SIZE30', 'B-PEAKSIZE', 'B-SAMESETUP'):
            self.assertFalse(H.checks(sc, c), c)

    def test_actlong_fires_and_not(self):
        s = kitchen()
        s['genre'] = 'action'
        self.assertTrue(H.checks(H.build(s), 'B-ACTLONG'))
        self.assertFalse(H.checks(H.build(kitchen()), 'B-ACTLONG'))

    def test_sizes_and_setups(self):
        sc = H.build(kitchen())
        story = [b for b in sc.beats if not b.get('opener_shot')]
        rep = any(a.setup == b.setup for a, b in zip(story, story[1:]))
        self.assertEqual(bool(H.checks(sc, 'B-SAMESETUP')), rep)
        close = sum(1 for b in story if b.size in ('chest', 'close', 'tight'))
        self.assertEqual(bool(H.checks(sc, 'B-SIZE30')), close * 10 < 3 * len(story))


class FightFallShot(unittest.TestCase):
    """2.4.0: in the 02 fight (fixture) the last hit beat is cut after the jaw hook: the fall into the vat gets its own
    shot, framed on the one who falls, with no second contact; the contact and its body words stay with the hook."""
    def fight(self):
        import json
        with open(os.path.join(HERE, 'fixture_2_4_0_tannery_fight.json'), encoding='utf-8') as f:
            return json.load(f)

    def test_fall_shot_is_its_own(self):
        for lang in ('zh', 'en'):
            sc = H.build(self.fight(), lang)
            last = sc.beats[-1]
            self.assertEqual(last.who, '@hamid', lang)
            self.assertNotEqual(last.type, 'hit', lang)
            self.assertNotIn('contact', last, lang)
        zh = H.build(self.fight(), 'zh').text
        last_shot = [l for l in zh.splitlines() if l.startswith('镜头')][-1]
        self.assertIn('栽进靛蓝染池', last_shot)
        self.assertNotIn('接触落在', last_shot)

    def test_plan_keeps_four_story_shots(self):
        s = self.fight()
        s['shot_layout'] = 'plan'
        sc = H.build(s, 'zh')
        self.assertEqual(len([b for b in sc.beats if b.angle != 'opener']), 4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
