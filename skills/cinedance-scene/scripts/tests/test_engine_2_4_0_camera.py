#!/usr/bin/env python3
"""Regression tests for engine 2.4.0, the camera move (standard library only; the builds run in memory).

    python3 -I scripts/tests/test_engine_2_4_0_camera.py

2.4.0 (22.11, the owner: "make the camera everywhere handheld, alive"): `camera_style` absent (or "live_handheld") is the
new default: every motivated move is kept (no budget) and a shot with no motivated move (an insert, a point of view, a
wide, a high or top-down set-up, the opener, a held reaction) gets a live handheld move instead of "the frame holds
still". A still frame only on request (`force.still: true` / `force.move: "locked"`); more than one is CHECK C-STILL.
`camera_style: "plan"` restores the 2.3.2 camera; "poetic_handheld" and `regime: "static"` keep theirs.
A2: the squeeze ladder cuts the camera words last (protected, at the end); repeated body mechanics (`mech_repeat`) and
the blocking stops and start positions (`blocking`) go first; `camera_style: "plan"` or `squeeze_ladder: "plan"` keep
the 2.3.2 ladder.

SPW_SCRIPTS=<a scripts folder> runs the same tests against another copy of the engine (2.3.2 fails them)."""
import copy
import json
import os
import sys
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402
import writer as WR  # noqa: E402

LOCKED_EN = 'the frame holds still while they play'
LOCKED_ZH = '画面稳住，让人去动'


def load(name):
    with open(os.path.join(EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def prep(spec):
    spec = copy.deepcopy(spec)
    bad = G.check_spec(spec)
    assert not bad, bad
    errs, notes = G.schema_check_spec(spec, EXAMPLES, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'en'
    return spec


def build(spec, lang='en'):
    return G.build_one(prep(spec), EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)


def shot(text, n, lang='en'):
    head = ('Shot %d ' % n) if lang == 'en' else ('镜头%d' % n)
    return next((l for l in text.splitlines() if l.startswith(head)), '')


def checks(sc, code):
    return [c for c in sc.checks if len(c) > 2 and c[1] == code]


def kinds(sc):
    return [(getattr(b, 'cam2', None) or {}).get('kind') for b in sc.beats]


def bakery(**top):
    """the bakery example with its first beat an insert on the hands and its second a point of view."""
    src = load('worked_bakery.json')
    src['beats'][0]['force'] = {'angle': 'insert', 'size': 'insert'}
    src['beats'][1]['force'] = {'angle': 'pov'}
    for k, v in top.items():
        src[k] = v
    return src


def still(src, *idx, how='still'):
    for i in idx:
        f = src['beats'][i].setdefault('force', {})
        if how == 'still':
            f['still'] = True
        else:
            f['move'] = 'locked'
    return src


class LiveDefault(unittest.TestCase):
    """the default: no shot holds still unless asked; an insert and a point of view are handheld."""

    def test_insert_and_pov_handheld_en(self):
        sc = build(bakery())
        c0, c1 = sc.beats[0].cam2, sc.beats[1].cam2
        self.assertEqual((c0['kind'], c0['var']), ('live', 'hands'))
        self.assertEqual((c1['kind'], c1['var']), ('live', 'pov'))
        self.assertIn('handheld, chasing what the hands do', shot(sc.text, 1))
        self.assertIn('a handheld point of view, breathing with the act', shot(sc.text, 2))
        self.assertNotIn(LOCKED_EN, sc.text)
        self.assertNotIn('holds still', sc.text)
        self.assertFalse(checks(sc, 'C-STILL'))

    def test_insert_handheld_zh(self):
        sc = build(bakery(), 'zh')
        self.assertIn('手持，追着手上的动作', shot(sc.text, 1, 'zh'))
        self.assertIn('手持的主观视角，随呼吸起伏', shot(sc.text, 2, 'zh'))
        self.assertNotIn(LOCKED_ZH, sc.text)

    def test_explicit_live_key_same_as_default(self):
        a = build(bakery())
        b = build(bakery(camera_style='live_handheld'))
        self.assertEqual(a.text, b.text)
        self.assertFalse([c for c in checks(b, 'F-SCHEMA') if 'camera_style' in c[2]])

    def test_every_shot_moves(self):
        sc = build(bakery())
        self.assertTrue(all(k not in (None, 'hold') for k in kinds(sc)), kinds(sc))

    def test_held_reaction_drifts(self):
        # a listening beat with no line, close: 2.3.2 held it still ("the frame holds still on X's face")
        src = bakery()
        src['beats'][2]['type'] = 'listen'
        src['beats'][2]['force'] = {'size': 'close', 'angle': 'three_quarter'}
        sc = build(src)
        c = sc.beats[2].cam2
        self.assertEqual((c['kind'], c['var'], c['who']), ('live', 'held', '@ines'))
        self.assertIn("handheld, drifting slowly in on @ines's face:", shot(sc.text, 3).lower())
        self.assertNotIn('breath quicker', shot(sc.text, 3))       # the slow drift-in stays slow
        self.assertNotIn("holds still on", sc.text)
        self.assertIn('手持，慢慢漂近 @ines 的脸', shot(build(src, 'zh').text, 3, 'zh'))
        sc = build(dict(src, camera_style='plan'))          # 2.3.2: the one held reaction locks
        self.assertEqual(sc.beats[2].cam2['kind'], 'hold')
        self.assertIn("The frame holds still on @ines's face", shot(sc.text, 3))

    def test_classic_writer_live(self):
        src = bakery()
        src['_writer'] = 'classic'
        sc = build(src)
        cams = [l for l in sc.text.splitlines() if l.startswith('CAMERA')]
        self.assertTrue(cams)
        self.assertFalse([l for l in cams if 'locked on' in l], cams)
        self.assertTrue([l for l in cams if "handheld on @" in l and "hands" in l], cams)


class ExplicitStill(unittest.TestCase):
    """CHECK C-STILL: more than one still frame on request in a scene."""

    def test_one_still_is_kept_and_silent(self):
        sc = build(still(bakery(), 0))
        self.assertIn(LOCKED_EN, shot(sc.text, 1))
        self.assertIsNone(sc.beats[0].cam2)
        self.assertFalse(checks(sc, 'C-STILL'))

    def test_two_stills_fire(self):
        sc = build(still(bakery(), 0, 3))
        ck = checks(sc, 'C-STILL')
        self.assertEqual(len(ck), 1, sc.checks)
        self.assertEqual(ck[0][0], 'shots 1, 4')
        self.assertIn('Advice: keep at most one still insert per scene', ck[0][2])
        self.assertIn(LOCKED_EN, shot(sc.text, 1))
        self.assertIn(LOCKED_EN, shot(sc.text, 4))

    def test_locked_move_counts(self):
        sc = build(still(still(bakery(), 0), 3, how='locked'))
        self.assertEqual(len(checks(sc, 'C-STILL')), 1)

    def test_plan_never_fires(self):
        sc = build(still(bakery(camera_style='plan'), 0, 3))
        self.assertFalse(checks(sc, 'C-STILL'))


class Restore(unittest.TestCase):
    """`camera_style: "plan"` = the 2.3.2 camera (the rest locked); poetic and static keep their words."""

    def test_plan_locks_the_insert(self):
        sc = build(bakery(camera_style='plan'))
        self.assertIn(LOCKED_EN, shot(sc.text, 1))
        self.assertIn(LOCKED_EN, shot(sc.text, 2))
        self.assertNotIn('live', kinds(sc))
        sc = build(bakery(camera_style='plan'), 'zh')
        self.assertIn(LOCKED_ZH, shot(sc.text, 1, 'zh'))

    def test_plan_keeps_the_motivated_moves(self):
        a = build(bakery())
        b = build(bakery(camera_style='plan'))
        for i in range(2, len(a.beats)):
            self.assertEqual(a.beats[i].cam2, b.beats[i].cam2)

    def test_poetic_untouched(self):
        sc = build(bakery(camera_style='poetic_handheld'))
        self.assertNotIn('live', kinds(sc))
        self.assertNotIn('chasing what the hands do', sc.text)
        self.assertNotIn(LOCKED_EN, sc.text)        # poetic prints its own drift for the unmoved shots

    def test_static_regime_untouched(self):
        sc = build(still(bakery(regime='static'), 0, 3))
        self.assertNotIn('live', kinds(sc))
        self.assertFalse(checks(sc, 'C-STILL'))
        self.assertNotIn('handheld, chasing', sc.text)

    def test_schema_enum(self):
        enum = G.SCHEMA['properties']['camera_style']['enum'] if hasattr(G, 'SCHEMA') else None
        if enum is not None:
            self.assertIn('live_handheld', enum)
            self.assertIn('plan', enum)
        for v in ('live_handheld', 'plan', 'poetic_handheld'):
            sc = build(bakery(camera_style=v))
            self.assertFalse([c for c in checks(sc, 'F-SCHEMA') if 'camera_style' in c[2]], v)


def squeeze_msg(sc):
    return next((c[2] for c in sc.checks if len(c) > 2 and c[1] == 'F-SQUEEZE'), '')


def stub(lang='zh'):
    return types.SimpleNamespace(lang=lang, spec={})


class Ladder(unittest.TestCase):
    """A2: the camera words are cut last; mechanics and blocking first; the 2.3.2 ladder on request."""

    def test_order(self):
        keys = WR.ladder_keys(types.SimpleNamespace(spec={}))
        self.assertEqual(keys[:2], ('mech_repeat', 'blocking'))
        self.assertEqual(keys[-3:], ('tense', 'setup_short', 'setup_drop'))
        self.assertNotIn('start', keys)
        prot = {k: p for k, p, _ in WR.SQUEEZE_LIVE}
        self.assertTrue(all(prot[k] for k in WR.CAMERA_STEPS))
        self.assertEqual(sorted(keys), sorted(['mech_repeat', 'blocking'] + [k for k in WR.SQUEEZE_KEYS if k != 'start']))

    def test_plan_keeps_the_old_ladder(self):
        for sp in ({'camera_style': 'plan'}, {'squeeze_ladder': 'plan'},
                   {'camera_style': 'poetic_handheld', 'squeeze_ladder': 'plan'}):
            self.assertIs(WR.ladder(types.SimpleNamespace(spec=sp)), WR.SQUEEZE)
        self.assertIs(WR.ladder(types.SimpleNamespace(spec={'camera_style': 'poetic_handheld'})), WR.SQUEEZE_LIVE)

    def test_camera_kept_over_budget(self):
        # the bakery runs about 1390 est. tokens (+ ~400 for lens blocks): a window of 1700 squeezes it without cutting camera
        live = build(dict(load('worked_bakery.json'), frame_words='full', budget=1700))     # 2.4.0 merge: the stops printed, so the blocking step has work
        plan = build(dict(load('worked_bakery.json'), camera_style='plan', frame_words='full', budget=1700))
        self.assertIn('the handheld breath quicker', live.text)
        self.assertNotIn('quicker handheld words dropped', squeeze_msg(live))
        self.assertIn("the blocking's start positions and per-second stops dropped", squeeze_msg(live))
        self.assertIn('the quicker handheld words dropped (shots 3, 4, 5)', squeeze_msg(plan))      # 2.3.2
        self.assertNotIn('the handheld breath quicker', plan.text)
        self.assertNotIn('blocking', squeeze_msg(plan))

    def test_camera_cut_last_is_named(self):
        msg = squeeze_msg(build(dict(load('worked_bakery.json'), budget=900)))
        self.assertIn('The camera words were cut last, after everything else: the quicker handheld words dropped', msg)
        self.assertLess(msg.index('The acting and the life were shortened'), msg.index('The camera words were cut last'))

    def test_under_budget_silent(self):
        self.assertEqual(squeeze_msg(build(load('worked_bakery.json'))), '')

    def test_schema(self):
        for v in ('camera_last', 'plan'):
            sc = build(dict(load('worked_bakery.json'), squeeze_ladder=v))
            self.assertFalse([c for c in checks(sc, 'F-SCHEMA') if 'squeeze_ladder' in c[2]], v)


class MechRepeat(unittest.TestCase):
    """A2 step `mech_repeat`: a body-mechanics clause said again word for word in a later shot."""

    def test_fires(self):
        sc = stub('zh')
        shots = ['镜头1（0–3秒）：中景；画面慢慢推近。2秒时他扑上去；推的一方双腿蹬地，退的一方脚下打滑；',
                 '镜头2（3–6秒）：中景；画面慢慢推近。4秒时他又推；推的一方双腿蹬地，退的一方脚下打滑；最后两人分开。']
        out = WR._mech_dedupe(sc, shots, 'zh')
        self.assertEqual(out[0], shots[0])
        self.assertEqual(out[1], '镜头2（3–6秒）：中景；画面慢慢推近。4秒时他又推；最后两人分开。')
        self.assertEqual(sc._w_cuts, {'mech_repeat': ['shot 2']})

    def test_fires_en(self):
        sc = stub('en')
        shots = ['Shot 1 (0–3 s). Medium; the view eases in. He shoves; the pusher drives with his legs, the one pushed slides.',
                 'Shot 2 (3–6 s). Medium; the view eases in. He shoves again; the pusher drives with his legs, the one pushed slides.']
        out = WR._mech_dedupe(sc, shots, 'en')
        self.assertEqual(out[1], 'Shot 2 (3–6 s). Medium; the view eases in. He shoves again;')
        self.assertIn('mech_repeat', sc._w_cuts)

    def test_silent(self):
        sc = stub('zh')
        shots = ['镜头1：中景；画面慢慢推近到胸口以上。他点头。', '镜头2：中景；画面慢慢推近到胸口以上。他摇头。',
                 '镜头3：2秒时他双腿蹬地。', '镜头4：2秒时他双腿蹬地。']     # the camera words and a timed act stay
        self.assertEqual(WR._mech_dedupe(sc, shots, 'zh'), shots)
        self.assertFalse(getattr(sc, '_w_cuts', {}))


class BlockingStops(unittest.TestCase):
    """A2 step `blocking`: the per-second stops go, the move and its pose stay."""

    def test_fires(self):
        b = types.SimpleNamespace(i=1)
        sc = stub('zh')
        items = ['1.7秒， @jo 提着风炮冲过碎石地，停在赛车前轮旁边；3.1秒时在那里跪下。', '8.3秒时 @hamid 停在生皮跟前。']
        self.assertEqual(WR._drop_stops(sc, b, items, 'zh', frozenset(['blocking'])),
                         ['1.7秒， @jo 提着风炮冲过碎石地；3.1秒时在那里跪下。'])
        sc = stub('en')
        items = ['At 1.7 s @jo dashes across the gravel, stopping at the front wheel; at 3.1 s she kneels there.',
                 'At 8 s @hamid stops at the hides.']
        self.assertEqual(WR._drop_stops(sc, b, items, 'en', frozenset(['blocking'])),
                         ['At 1.7 s @jo dashes across the gravel; at 3.1 s she kneels there.'])
        self.assertEqual(sc._w_cuts, {'blocking': ['shot 2']})

    def test_silent(self):
        sc = stub('zh')
        items = ['1.7秒， @jo 提着风炮冲过碎石地，停在赛车前轮旁边。']
        self.assertEqual(WR._drop_stops(sc, types.SimpleNamespace(i=0), items, 'zh', frozenset()), items)
        self.assertEqual(WR._drop_stops(sc, types.SimpleNamespace(i=0), items, 'zh', frozenset(['tense'])), items)
        self.assertFalse(getattr(sc, '_w_cuts', {}))


if __name__ == '__main__':
    unittest.main(verbosity=2)
