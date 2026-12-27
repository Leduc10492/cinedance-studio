#!/usr/bin/env python3
"""Regression tests for engine 2.4.1, the camera of an insert (standard library only; the builds run in memory).

    python3 -I scripts/tests/test_engine_2_4_1_insert.py

2.4.1 (22.11, found by the team on a render: in an insert of hands at a bolt the model drew a face drifting by):
`insert_move` absent (or "hands") is the new default: an insert, a top-down detail and a point of view never get a
drift in on a face. live_handheld: an insert is never the held reaction ("handheld, drifting slowly in on X's face")
even as a listening beat in close-up; it chases the hands (or hovers over the thing). poetic_handheld: an unmoved insert
"drifts down to the hands" (or "hovers close over" the thing it frames), a point of view "breathes with the act"; the
"sharpness wandering from X's face" is not added to an insert. `insert_move: "face"` keeps the 2.4.0 words.
"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402

FACE_EN = "in on @"
FACE_ZH = '漂近'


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


def bakery(**top):
    """the bakery example: beat 1 an insert on the hands, beat 2 a point of view."""
    src = load('worked_bakery.json')
    src['beats'][0]['force'] = {'angle': 'insert', 'size': 'insert'}
    src['beats'][1]['force'] = {'angle': 'pov'}
    for k, v in top.items():
        src[k] = v
    return src


def held_insert(**top):
    """beat 1 as a listening beat framed as an insert in close-up: 2.4.0 made it the held reaction (a face)."""
    src = bakery(**top)
    b = src['beats'][0]
    b['type'] = 'listen'
    b['force'] = {'angle': 'insert', 'size': 'close'}
    b.pop('lines', None)
    b.pop('peak', None)
    return src


class Live(unittest.TestCase):
    def test_held_insert_chases_the_hands(self):
        sc = build(held_insert())
        c = sc.beats[0].cam2
        self.assertEqual(c['kind'], 'live')
        self.assertNotEqual(c.get('var'), 'held')
        self.assertNotIn(FACE_EN, shot(sc.text, 1))
        self.assertNotIn(FACE_ZH, shot(build(held_insert(), 'zh').text, 1, 'zh'))

    def test_face_key_keeps_2_4_0(self):
        sc = build(held_insert(insert_move='face'))
        self.assertEqual(sc.beats[0].cam2.get('var'), 'held')
        self.assertIn('drifting slowly in on', shot(sc.text, 1))

    def test_plain_insert_unchanged(self):
        a = build(bakery())
        b = build(bakery(insert_move='face'))
        self.assertEqual(a.text, b.text)      # an insert that was never a held reaction prints the same words
        self.assertIn('handheld, chasing what the hands do', shot(a.text, 1))

    def test_held_reaction_still_drifts_on_a_face(self):
        # a listening close-up that is not an insert keeps the 2.4.0 held drift in on the face
        src = bakery()
        src['beats'][2]['type'] = 'listen'
        src['beats'][2]['force'] = {'size': 'close', 'angle': 'three_quarter'}
        sc = build(src)
        self.assertEqual(sc.beats[2].cam2.get('var'), 'held')


class Poetic(unittest.TestCase):
    def test_insert_on_a_thing_hovers_over_it(self):
        # the insert frames the dough (the beat names a thing): the drift goes to what is in frame
        sc = build(bakery(camera_style='poetic_handheld'))
        s1 = shot(sc.text, 1)
        self.assertIn('an insert on the dough', s1)
        self.assertIn('hovers close over the dough', s1)
        self.assertNotIn(FACE_EN, s1)
        self.assertNotIn("face to", s1)        # no sharpness wandering from a face
        z1 = shot(build(bakery(camera_style='poetic_handheld'), 'zh').text, 1, 'zh')
        self.assertIn('随着呼吸贴近', z1)
        self.assertNotIn(FACE_ZH, z1)

    def test_detail_insert_drifts_to_the_hands(self):
        # a detail beat of a person is framed as their hands at work: the drift goes down to the hands
        src = bakery(camera_style='poetic_handheld')
        src['beats'][0]['type'] = 'detail'
        sc = build(src)
        s1 = shot(sc.text, 1)
        self.assertIn('drifts down to the hands', s1)
        self.assertNotIn(FACE_EN, s1)
        z1 = shot(build(src, 'zh').text, 1, 'zh')
        self.assertIn('往下漂到手上', z1)
        self.assertNotIn(FACE_ZH, z1)

    def test_pov_breathes(self):
        sc = build(bakery(camera_style='poetic_handheld'))
        s2 = shot(sc.text, 2)
        self.assertIn('breathing with the act', s2)
        self.assertNotIn(FACE_EN, s2)

    def test_held_insert_drifts_to_the_hands(self):
        sc = build(held_insert(camera_style='poetic_handheld'))
        self.assertNotIn(FACE_EN, shot(sc.text, 1))

    def test_face_key_keeps_2_4_0(self):
        sc = build(bakery(camera_style='poetic_handheld', insert_move='face'))
        self.assertIn('drifts slowly in on', shot(sc.text, 1))

    def test_schema(self):
        errs, _ = G.schema_check_spec(copy.deepcopy(bakery(insert_move='hands')), EXAMPLES, None)
        self.assertFalse(errs)
        errs, _ = G.schema_check_spec(copy.deepcopy(bakery(insert_move='face')), EXAMPLES, None)
        self.assertFalse(errs)


class Version(unittest.TestCase):
    def test_version(self):
        # 2.4.2: the insert rules hold from 2.4.1 on (the exact version is pinned in test_engine_2_4_2_fight.py)
        self.assertGreaterEqual(tuple(int(x) for x in G.ENGINE_VERSION.split('.')), (2, 4, 1))


if __name__ == '__main__':
    unittest.main(verbosity=1)
