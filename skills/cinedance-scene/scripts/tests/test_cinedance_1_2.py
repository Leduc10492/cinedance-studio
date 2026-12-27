"""CineDance 1.2 (5.12.2026, from the laundry probes: 15 Seedance 2.5 takes, 66 of 66 planned cuts rendered):
1. `cuts: "authored"` (the default): the engine adds no shots of its own; a shot count it would have filled is
   CHECK B-COUNT. `cuts: "engine"` keeps the 2.4.0 layout.
2. A listener's reaction is never a point of view (it rendered as the listener staring into the lens).
3. A thing no one holds is inserted alone: no hands invented for it, no hand-chasing move.
4. A prop a shot is about needs its prop sheet (FIX P-SHEET; the paper bag drew as a box).
5. No guessing: no camera_style is a QUESTION; a key light type its own words contradict is CHECK L-TYPE; a framing
   foreground (a window, a doorway) is CHECK C-FRAME.

    python3 -I scripts/tests/test_cinedance_1_2.py
"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402


def laundry(**top):
    with open(os.path.join(HERE, 'fixture_cd_1_2_laundry.json'), encoding='utf-8') as f:
        src = json.load(f)
    src.update(top)
    return src


def build(spec, lang='zh'):
    spec = copy.deepcopy(spec)
    assert not G.check_spec(spec)
    errs, notes = G.schema_check_spec(spec, EXAMPLES, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'zh'
    saved = os.environ.pop('SCENE_CUTS', None)     # the 2.4.x tests set it for the whole run
    try:
        return G.build_one(spec, EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)
    finally:
        if saved is not None:
            os.environ['SCENE_CUTS'] = saved


def codes(sc, kind):
    return [c[1] for c in getattr(sc, kind)]


class Authored(unittest.TestCase):
    def test_no_filler_shots(self):
        sc = build(laundry())             # min_shots 8, five beats
        self.assertEqual(len(sc.beats), 5)
        self.assertNotIn('第二个视点', sc.text)
        self.assertIn('B-COUNT', codes(sc, 'checks'))
        self.assertNotIn('B-CUTS', codes(sc, 'checks'))

    def test_engine_cuts_on_request(self):
        sc = build(laundry(cuts='engine'))
        self.assertGreater(len(sc.beats), 5)


class Reaction(unittest.TestCase):
    def test_listen_is_no_point_of_view(self):
        self.assertNotIn('pov', G.lib()['beats']['listen']['angles'])


class FreeInsert(unittest.TestCase):
    def test_unheld_thing_alone(self):
        sc = build(laundry())
        line = next(l for l in sc.text.splitlines() if '钥匙扣' in l and '特写' in l)
        self.assertNotIn('双手', line)
        self.assertNotIn('追着手上的动作', line)


class NoGuess(unittest.TestCase):
    def test_prop_sheet_and_style_question(self):
        sc = build(laundry())
        self.assertIn('P-SHEET', [f[1] for f in sc.fixes])
        self.assertTrue(any('camera_style' in a[0] for a in sc.asks))

    def test_light_type_and_framing(self):
        src = laundry()
        src['place']['light']['key'].pop('colour', None)
        sc = build(src)
        self.assertIn('L-TYPE', codes(sc, 'checks'))     # type lamp, words "fluorescent tubes"
        self.assertIn('C-FRAME', codes(sc, 'checks'))    # "the round glass window of a dryer"
        src['place']['light']['key']['type'] = 'fluorescent'
        self.assertNotIn('L-TYPE', codes(build(src), 'checks'))


if __name__ == '__main__':
    unittest.main()
