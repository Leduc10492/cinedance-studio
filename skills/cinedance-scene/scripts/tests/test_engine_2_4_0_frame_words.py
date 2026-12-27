#!/usr/bin/env python3
"""Tests for engine 2.4.0, area B: what the prompt text says (standard library only, builds in memory).

    python3 -I scripts/tests/test_engine_2_4_0_frame_words.py

Default (no `frame_words`): no face third, no frame side, no held side; no stop, posture or turn at a second (a move
with its own `how` stays as a plain act, in its time order); the hit mechanics once (the closing line's fight physics);
no sun ahead in the classic LIGHT line. `frame_words: "full"` prints the 2.3.2 words. CHECKs: F-FRAME3, F-BLOCKSEC,
F-MECH, F-SUN (only from the spec's own words; the engine prints none of them by default).
The switch, like `geometry`: the --frame-words flag, else the spec's `frame_words`, else SCENE_FRAME_WORDS, else
`frame_words` in engine_defaults.json ("plain"), else plain.
fixture_2_4_0_tannery_fight.json is the 02 fight spec (TANNERY3, 22.11)."""
import contextlib
import copy
import io
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402


def load(name):
    with open(os.path.join(EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def fight():
    with open(os.path.join(HERE, 'fixture_2_4_0_tannery_fight.json'), encoding='utf-8') as f:
        return json.load(f)


def build(spec, lang='en', full=False):
    spec = copy.deepcopy(spec)
    if full:
        spec['frame_words'] = 'full'
        spec['squeeze_ladder'] = 'plan'     # 2.4.0 merge: the 2.3.2 words need the 2.3.2 squeeze order too
    bad = G.check_spec(spec)
    assert not bad, bad
    errs, notes = G.schema_check_spec(spec, EXAMPLES, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'en'
    return G.build_one(spec, EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)


def shots(text):
    return '\n'.join(l for l in text.splitlines() if l.startswith(('Shot ', '镜头')) and not l.startswith('镜头：'))


def checks(sc, code):
    return [c for c in sc.checks if len(c) > 2 and c[1] == code]


THIRD = {'zh': r'三分之一处|(?:清楚|虚着)地?在画面[左右]边|占住另一侧|虚在另一侧',
         'en': r'\b(?:left|right) third\b|\b(?:sharp|soft) on the (?:left|right)\b|\bfilling the other side\b|\bsoft on the other side\b'}
STOPSEC = {'zh': r'\d+(?:\.\d+)?秒(?:时)?[，,]?\s*@\w+\s*[^。；{}]*?停在|；\d+(?:\.\d+)?秒时在那里',
           'en': r'\bAt \d+(?:\.\d+)? s @\w+[^.;{}]*?\b(?:stopping|stops)\b'}


class FrameWords(unittest.TestCase):
    """rule 1: no frame geometry printed."""

    def test_default_has_no_thirds(self):
        for lang in ('zh', 'en'):
            sc = build(load('worked_kitchen.json'), lang)
            self.assertIsNone(re.search(THIRD[lang], shots(sc.text)), lang)
            self.assertFalse(checks(sc, 'F-FRAME3'))

    def test_full_restores_thirds(self):
        for lang in ('zh', 'en'):
            sc = build(load('worked_kitchen.json'), lang, full=True)
            self.assertIsNotNone(re.search(THIRD[lang], shots(sc.text)), lang)

    def test_centre_request_keeps_its_words(self):
        sp = load('worked_kitchen.json')
        sp['beats'][2].setdefault('force', {})['third'] = 'centre'
        sc = build(sp, 'zh')
        self.assertIn('居中，左右对称', shots(sc.text))

    def test_user_third_words_fire(self):
        sp = load('worked_kitchen.json')
        b = sp['beats'][1]
        b['do'] = {'en': (b['do']['en'] if isinstance(b['do'], dict) else b['do']) + '; her face on the left third',
                   'zh': (b['do']['zh'] if isinstance(b['do'], dict) else b['do']) + '；她的脸落在画面左三分之一处'}
        for lang in ('zh', 'en'):
            self.assertTrue(checks(build(sp, lang), 'F-FRAME3'), lang)
            self.assertFalse(checks(build(sp, lang, full=True), 'F-FRAME3'), lang)


class BlockingSeconds(unittest.TestCase):
    """rule 2: no stop, posture or turn at a second; a move with its own how stays as a plain act."""

    def test_fight_moves_plain(self):
        sc = build(fight(), 'zh')
        s = shots(sc.text)
        self.assertIsNone(re.search(STOPSEC['zh'], s))
        self.assertIsNotNone(re.search(r'(?:^|[。；])\s*(?:然后)?\s*@hamid\s*侧着跌撞过去。', s, re.M))
        self.assertNotIn('停在挂着的生皮跟前', s)

    def test_full_restores_stops(self):
        for lang in ('zh', 'en'):
            s = shots(build(fight(), lang, full=True).text)
            self.assertIsNotNone(re.search(STOPSEC[lang], s), lang)
            self.assertIsNone(re.search(STOPSEC[lang], shots(build(fight(), lang).text)), lang)

    def test_plain_move_keeps_time_order(self):
        s = shots(build(fight(), 'zh').text)
        line4 = next(l for l in s.splitlines() if l.startswith('镜头4'))
        self.assertLess(line4.index('短勾拳狠狠打进'), line4.index('侧着跌撞过去'))
        self.assertLess(line4.index('侧着跌撞过去'), line4.index('8.9秒时'))

    def test_user_stop_at_a_second_fires(self):
        sp = load('worked_kitchen.json')
        b = sp['beats'][3]
        b['do'] = {'en': (b['do']['en'] if isinstance(b['do'], dict) else b['do']) + '; at 9 s @marta stops at the sink',
                   'zh': (b['do']['zh'] if isinstance(b['do'], dict) else b['do']) + '；9秒时 @marta 停在水槽边'}
        for lang in ('zh', 'en'):
            self.assertTrue(checks(build(sp, lang), 'F-BLOCKSEC'), lang)
        self.assertFalse(checks(build(load('worked_kitchen.json'), 'zh'), 'F-BLOCKSEC'))


class MechanicsOnce(unittest.TestCase):
    """rule 3: the hit chain once (the closing line), each hit shot keeps its own end."""

    def test_chain_once(self):
        for lang, chain, law in (('zh', '头先顺着力偏开', '打击：每一击都打动整个身体'),
                                 ('en', 'head gives way with the force first', 'Hits: every blow moves the whole body')):
            sc = build(fight(), lang)
            self.assertEqual(sc.text.count(chain), 0, lang)
            self.assertEqual(sc.text.count(law), 1, lang)
            self.assertFalse(checks(sc, 'F-MECH'), lang)
            full = build(fight(), lang, full=True)
            self.assertEqual(full.text.count(chain), 3, lang)

    def test_each_hit_keeps_its_end(self):
        s = shots(build(fight(), 'zh').text)
        self.assertEqual(len(re.findall(r'身体：[^。]*结束时', s)), 3)

    def test_repeated_user_mechanics_fire(self):
        sp = fight()
        mech = {'en': 'his hips turn through and his feet stumble a step on the wet stone and plant again',
                'zh': '他的胯拧过去，双脚在湿石头上跌撞一步再重新踩稳'}
        for i in (1, 3):
            b = sp['beats'][i]
            b['do'] = {lg: b['do'][lg] + ('; ' if lg == 'en' else '；') + mech[lg] for lg in ('en', 'zh')}
        for lang in ('zh', 'en'):
            self.assertTrue(checks(build(sp, lang), 'F-MECH'), lang)


class SunOutOfFrame(unittest.TestCase):
    """rule 4: the classic LIGHT line never puts the sun in frame or the faces against it; the card's own sun words
    print as written (the card owns the light) and get a CHECK F-SUN."""
    PLACE = {'light': {'key': {'type': 'sun_low', 'az': 0, 'el': 'low'}}, 'setups': {'A': {'facing': 0}}, 'ground': None,
             'cold': False}

    def test_classic_line(self):
        for size in ('medium', 'wide'):
            shot = {'who': '@x', 'size': size, 'angle': 'three_quarter', 'setup': 'A', 'third': 'L'}
            old = G.lightgen(self.PLACE, dict(shot), 'zh')['line']
            new = G.lightgen(self.PLACE, dict(shot, no_sun_ahead=True), 'zh')['line']
            self.assertIn('日轮', old)
            self.assertNotIn('日轮', new)
            self.assertNotIn('星芒', new)
            self.assertNotIn('暗色身影', new)
            en = G.lightgen(self.PLACE, dict(shot, no_sun_ahead=True), 'en')['line']
            self.assertNotIn('its disc', en)

    def test_card_sun_words_fire(self):
        sp = fight()
        sp['place']['light']['key']['what'] = {'en': 'the low sun straight into the lens, a lens flare, the yard backlit',
                                               'zh': '傍晚低低的太阳，逆光，镜头光斑'}
        for lang in ('zh', 'en'):
            self.assertTrue(checks(build(sp, lang), 'F-SUN'), lang)
            self.assertFalse(checks(build(sp, lang, full=True), 'F-SUN'), lang)
        self.assertFalse(checks(build(fight(), 'zh'), 'F-SUN'))


class Switch(unittest.TestCase):
    """the switch: flag > spec > env > engine_defaults.json > plain."""

    def test_spec_key(self):
        self.assertEqual(G.frame_words_mode({}), 'plain')
        self.assertEqual(G.frame_words_mode({'frame_words': 'full'}), 'full')
        self.assertEqual(G.frame_words_mode({'frame_words': 'plain'}), 'plain')
        self.assertEqual(G.frame_words_mode({'frame_words': 'plain', '_frame_words': 'full'}), 'full')     # the flag wins
        self.assertEqual(G.frame_words_mode({'frame_words': 'full', '_frame_words': 'plain'}), 'plain')

    def test_env(self):
        with mock.patch.dict(os.environ, {'SCENE_FRAME_WORDS': 'full'}):
            self.assertEqual(G.frame_words_mode({}), 'full')
            self.assertEqual(G.frame_words_mode({'frame_words': 'plain'}), 'plain')      # the spec wins over the env
            sc = build(load('worked_kitchen.json'), 'zh')
            self.assertIsNotNone(re.search(THIRD['zh'], shots(sc.text)))
        with mock.patch.dict(os.environ, {'SCENE_FRAME_WORDS': 'plain'}):
            self.assertEqual(G.frame_words_mode({}), 'plain')

    def test_engine_defaults(self):
        with open(os.path.join(SCRIPTS, 'engine_defaults.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f).get('frame_words'), 'plain')
        env = {k: v for k, v in os.environ.items() if k not in ('SCENE_FRAME_WORDS', 'GK_FRAME_WORDS')}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(G.r6_default('frame_words'), 'plain')
            with mock.patch.object(G, 'r6_default', lambda k: 'full' if k == 'frame_words' else ''):
                self.assertEqual(G.frame_words_mode({}), 'full')

    def test_cli_flag(self):
        src = os.path.join(EXAMPLES, 'worked_kitchen.json')
        got = {}
        for flag in ('full', 'plain'):
            with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                G.main(['build', src, '--frame-words', flag, '--out', d])
                f = [x for x in os.listdir(d) if x.endswith('.prompt.txt')][0]
                with open(os.path.join(d, f), encoding='utf-8') as fh:
                    got[flag] = fh.read()
        self.assertIsNotNone(re.search(THIRD['zh'], shots(got['full'])))
        self.assertIsNone(re.search(THIRD['zh'], shots(got['plain'])))


class Opener(unittest.TestCase):
    """the service opener: no third or side words with plain; its spots stay as words of the place."""

    def test_opener_plain(self):
        for lang in ('zh', 'en'):
            first = shots(build(fight(), lang).text).splitlines()[0]
            self.assertIsNone(re.search(THIRD[lang], first), lang)
            self.assertIsNone(re.search(r'画面[左右]边|on the (?:left|right) of the frame|left to right|从左到右', first), lang)
            self.assertIn('@hamid', first)
            full = shots(build(fight(), lang, full=True).text).splitlines()[0]
            self.assertIsNotNone(re.search(THIRD[lang], full), lang)


class OrderInWords(unittest.TestCase):
    """a plain blocking act keeps the order in words (then / at the same time)."""

    def test_connectives(self):
        line4 = next(l for l in shots(build(fight(), 'zh').text).splitlines() if l.startswith('镜头4'))
        self.assertRegex(line4, r'然后\s*@hamid\s*侧着跌撞过去。')
        self.assertRegex(line4, r'同时，\s*@driss')
        line4 = next(l for l in shots(build(fight(), 'en').text).splitlines() if l.startswith('Shot 4'))
        self.assertRegex(line4, r'Then @hamid stumbles sideways\.')


class PoeticKept(unittest.TestCase):
    """`camera_style: "poetic_handheld"` keeps its own camera words in both modes."""

    def test_poetic(self):
        sp = load('worked_kitchen.json')
        sp['camera_style'] = 'poetic_handheld'
        for lang in ('zh', 'en'):
            reg = G.WR.W('poetic.regime', lang)
            self.assertIn(reg, build(sp, lang).text, lang)
            self.assertIn(reg, build(sp, lang, full=True).text, lang)


if __name__ == '__main__':
    unittest.main(verbosity=2)
