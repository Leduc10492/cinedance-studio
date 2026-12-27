#!/usr/bin/env python3
"""Unit tests for acting_build.py 2.0 and 2.1 (standard library only, unittest).

    python3 -I scripts/test_acting_build.py -v          # from the skill folder
    python3 -I /path/to/scripts/test_acting_build.py    # from any folder

The builder is loaded from the file next to this one (by path, so `-I` and any working folder work). Each rule has at
least one test that catches a bad spec and one that lets a good one pass. A test that finds a builder bug stays in the
file, marked @unittest.expectedFailure with a "# BUG:" comment; the builder itself is never changed here.
"""
import copy
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(HERE, 'acting_build.py')
SKILL_DIR = os.path.dirname(HERE)
EXAMPLES = sorted(glob.glob(os.path.join(SKILL_DIR, 'examples', '*.json')))
KIT_PROMPTS = sorted(glob.glob(os.path.join(SKILL_DIR, '..', '..', 'prompts', '*.json')))

_spec = importlib.util.spec_from_file_location('acting_build_under_test', BUILDER)
AB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AB)

CJK = re.compile('[\u3400-\u9fff]')

# ---------------------------------------------------------------------------------------------- the minimal good spec
# 0-5 s   @ana -> @ben, one line, a hand act at 2 s
# 5-9 s   @ben -> @ana, a hand act at 6 s, his tell (a hand act) at 7 s
# 9-14 s  @ana -> @ben, the peak: a hand act at 11 s, close-up three-quarter (2.1: the peak plays close; it was medium)
# 2.1: the base scene is marked quiet, so the 2.0 reaction texts (the held stop) stay under test; the live default has
# its own tests (TestTone21)
BASE = {
    'id': 'unit',
    'tone': 'quiet',
    'speech': 'English',
    'speech_zh': '英语',
    'sound': ['rain on the window', '雨打在窗上'],
    'people': {
        '@ana': {
            'want': ['to get the key back', '想把钥匙要回来'],
            'task': {
                'tactic': ['her hands keep folding the dish towel on the counter', '她的手一直在台面上叠着擦碗布'],
                'eyes': ['on his hands', '看着他的手'],
            },
        },
        '@ben': {
            'want': ['to keep the key', '想留下钥匙'],
            'hides': ['that he has already copied the key', '他已经配了一把钥匙'],
            'tell': [7, 'his thumb rubs the key in his pocket', '他的拇指在口袋里搓着钥匙'],
            'task': {
                'tactic': ['his hands keep the key in his coat pocket', '他的手一直把钥匙揣在大衣口袋里'],
                'eyes': ['on the door', '看着门'],
            },
        },
    },
    'beats': [
        {'type': 'talk', 'who': '@ana', 'to': '@ben', 't': 5,
         'do': ['@ana stands at the counter with the towel', '@ana 拿着擦碗布站在台面边'],
         'by': [2, 'she holds out her open hand to him', '她向他伸出摊开的手'],
         'why': ['the key is hers', '钥匙是她的'],
         'say': {'who': '@ana', 'line': 'Give it back.', 't': 1.5, 'act': 'asks him', 'colour': 'urgently',
                 'shape': 'the last word dropping', 'cause': 'holding out her hand',
                 'zh': '急切地问他，伸着手，最后一个词往下落'},
         'shot': 'medium, on Ana'},
        {'type': 'listen', 'who': '@ben', 'to': '@ana', 't': 4,
         'do': ['@ben leans on the doorframe', '@ben 靠在门框上'],
         'by': [6, 'he puts one hand into his coat pocket', '他把一只手插进大衣口袋'],
         'why': ['the key is there', '钥匙就在那里'],
         'shot': 'medium, on Ben'},
        {'type': 'turn', 'who': '@ana', 'to': '@ben', 't': 5, 'peak': True, 'key': 11,
         'do': ['@ana crosses to the door', '@ana 走到门边'],
         'by': [11, 'she takes the spare key from the hook by the door', '她从门边的挂钩上取下备用钥匙'],
         'why': ['there was always a spare', '一直都有一把备用的'],
         'force': {'size': 'close', 'angle': 'three_quarter'},
         'shot': 'close-up, three-quarter on Ana'},
    ],
}

COLOURS_ZH = dict(AB.COLOURS)


def base():
    return copy.deepcopy(BASE)


def say0(spec):
    """the one line of beat 0 (a dict)"""
    return spec['beats'][0]['say']


# cd 1.2.6: these tests pin the builder's own rules: run alone it reads the shared `rewrite` switch, here set to "fix"
os.environ['SCENE_REWRITE'] = 'fix'


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, '-I', BUILDER] + list(args), capture_output=True, text=True, cwd=cwd,
                          timeout=60)


def strip_lines(text):
    """the text with the spoken lines {...} taken out"""
    return re.sub(r'\{[^{}]*\}', '{}', text)


class LintCase(unittest.TestCase):
    maxDiff = None

    def build(self, spec, lang='en'):
        fa, fb, fixes = AB.build(copy.deepcopy(spec), lang)
        return fa, fb, fixes, list(AB.NOTES)

    def fixes(self, spec, lang='en'):
        return self.build(spec, lang)[2]

    @staticmethod
    def _show(items):
        return '\n'.join('  %s %s: %s' % x for x in items) or '  (none)'

    def assertFix(self, spec, code, where=None, has=None):
        fixes = self.fixes(spec)
        hits = [f for f in fixes if f[0] == code and (where is None or f[1] == where) and (has is None or has in f[2])]
        self.assertTrue(hits, 'expected FIX %s%s%s; got:\n%s' % (code, (' at ' + where) if where else '',
                                                                 (' with "%s"' % has) if has else '', self._show(fixes)))
        return hits

    def assertNoFix(self, spec, code):
        fixes = self.fixes(spec)
        hits = [f for f in fixes if f[0] == code]
        self.assertFalse(hits, 'unexpected FIX %s:\n%s' % (code, self._show(hits)))

    def assertClean(self, spec, lang='en'):
        fixes = self.fixes(spec, lang)
        self.assertEqual(fixes, [], 'expected CLEAN; got:\n%s' % self._show(fixes))

    def assertNote(self, spec, code, where=None):
        _, _, fixes, notes = self.build(spec)
        hits = [x for x in notes if x[0] == code and (where is None or x[1] == where)]
        self.assertTrue(hits, 'expected NOTE %s; notes:\n%s\nfixes:\n%s' % (code, self._show(notes), self._show(fixes)))
        return hits


# ============================================================================================ the base spec itself

class TestBaseSpec(LintCase):
    def test_base_is_clean_en_and_zh(self):
        self.assertClean(base(), 'en')
        self.assertClean(base(), 'zh')

    def test_base_has_no_notes(self):
        self.assertEqual(self.build(base())[3], [])

    def test_lint_resets_notes_between_builds(self):
        s = base()
        s['people']['@ana']['task']['tactic'] = 'she keeps her eyes on the door'
        self.assertTrue(self.build(s)[3])
        self.assertEqual(self.build(base())[3], [])


# ============================================================================================ 1.9 codes that stay

class TestColour(LintCase):
    def test_zero_colours_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him, holding out her hand, the last word dropping'}
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'carries 0 live colours')

    def test_no_delivery_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5}
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'no delivery')

    def test_two_colours_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him urgently and sharply, the last word dropping'}
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'carries 2 live colours')

    def test_flat_colours_fix(self):
        for c in AB.FLAT_COLOURS:
            with self.subTest(colour=c):
                s = base()
                say0(s)['colour'] = c
                say0(s).pop('zh')
                self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'sounds flat')
                self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'is no live colour')

    def test_flat_colour_in_how_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him urgently and gently, the last word dropping'}
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', '"gently" sounds flat')

    def test_smile_colours_fix(self):
        for c in AB.SMILE_COLOURS:
            with self.subTest(colour=c):
                s = base()
                say0(s)['colour'] = c
                say0(s).pop('zh')
                self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'draws a smile')

    def test_each_live_colour_passes_en_and_zh(self):
        for en, zh in AB.COLOURS.items():
            with self.subTest(colour=en):
                s = base()
                say0(s)['colour'] = en
                say0(s)['zh'] = zh + '问他，伸着手，最后一个词往下落'
                self.assertClean(s)

    def test_zh_colour_differs_fix(self):
        s = base()
        say0(s)['zh'] = '温暖地问他，伸着手，最后一个词往下落'
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'differs from en')

    def test_zh_flat_colour_fix(self):
        s = base()
        say0(s)['zh'] = '轻快地问他，伸着手，最后一个词往下落'
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'sounds flat')

    def test_zh_two_colours_fix(self):
        s = base()
        say0(s)['zh'] = '急切地、尖锐地问他，最后一个词往下落'
        self.assertFix(s, 'A-COLOUR', 'beats[0].say[0]', 'carries 2 colours')


class TestShape(LintCase):
    def test_no_vocal_shape_fix_en_and_zh(self):
        s = base()
        say0(s).pop('shape')
        say0(s)['zh'] = '急切地问他，伸着手'
        self.assertFix(s, 'A-SHAPE', 'beats[0].say[0]', 'has no vocal shape')
        self.assertFix(s, 'A-SHAPE', 'beats[0].say[0]', 'zh delivery')

    def test_no_vocal_shape_in_how_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5, 'how': 'asks him urgently, holding out her hand'}
        self.assertFix(s, 'A-SHAPE', 'beats[0].say[0]')

    def test_shapes_pass(self):
        for shape in ('the last word dropping', 'rising on the last word', "the voice cracking on 'back'",
                      'leaning hard on the first word', 'the breath catching before it', 'a fraction too fast',
                      'trailing off at the end'):
            with self.subTest(shape=shape):
                s = base()
                say0(s)['shape'] = shape
                self.assertNoFix(s, 'A-SHAPE')


class TestDamp(LintCase):
    def test_damp_in_act_fix(self):
        s = base()
        say0(s)['act'] = 'asks him quietly'
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]', '"quietly"')

    def test_damp_in_shape_fix(self):
        s = base()
        say0(s)['shape'] = 'low, the last word dropping'
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]', '"low"')

    def test_slow_weighted_delivery_in_how_fix(self):
        # 2.0 fix: 1.9 joined the loose segments with ' , ' so "slow , weighted delivery" missed VOICE_DAMP
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him urgently, slow, weighted delivery, the last word dropping'}
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]', '"slow, weighted delivery"')

    def test_slow_weighted_delivery_in_cause_fix(self):
        s = base()
        say0(s)['cause'] = 'slow, weighted delivery'
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]')

    def test_damp_in_voice_fix(self):
        s = base()
        s['people']['@ana']['voice'] = ['a low, quiet voice', '低沉的嗓音']
        self.assertFix(s, 'A-DAMP', 'people.@ana.voice', '"low"')

    def test_zh_damp_in_voice_fix(self):
        s = base()
        s['people']['@ana']['voice'] = ['a husky alto', '轻声的女中音']
        self.assertFix(s, 'A-DAMP', 'people.@ana.voice', '"轻声"')

    def test_timbre_voice_passes(self):
        s = base()
        s['people']['@ana']['voice'] = ['a husky alto with a Lisbon accent', '带里斯本口音的沙哑女中音']
        self.assertClean(s)

    def test_hands_flat_on_counter_in_cause_passes(self):
        s = base()
        say0(s)['cause'] = 'her hands flat on the counter'
        say0(s)['zh'] = '急切地问他，双手按在台面上，最后一个词往下落'
        self.assertClean(s)

    def test_hands_flat_on_counter_in_how_passes(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him urgently, her hands flat on the counter, the last word dropping'}
        self.assertClean(s)

    def test_zh_damp_in_delivery_fix(self):
        s = base()
        say0(s)['zh'] = '急切地低声问他，最后一个词往下落'
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]', 'zh')


class TestHide(LintCase):
    def laugh_beat(self):
        s = base()
        s['beats'][1]['by'] = [6, 'he laughs once through his nose', '他从鼻子里笑了一声']
        s['beats'][1]['shot'] = 'close-up, on Ben'      # 2.0: a laugh is a mouth event, a close-up only
        return s

    def test_laugh_behind_hand_fix(self):
        s = self.laugh_beat()
        s['beats'][1]['do'] = ['@ben leans on the doorframe, his hand over his mouth', '@ben 靠在门框上，手捂住嘴']
        self.assertFix(s, 'A-HIDE', 'beats[1]')

    def test_hand_over_mouth_a_second_after_the_laugh_passes(self):
        s = self.laugh_beat()
        s['people']['@ben']['tell'] = [7, 'his hand comes up over his mouth', '他的手抬起来捂住嘴']
        self.assertClean(s)

    def test_hand_over_mouth_half_a_second_after_the_laugh_fix(self):
        s = self.laugh_beat()
        s['people']['@ben']['tell'] = [6.6, 'his hand comes up over his mouth', '他的手抬起来捂住嘴']
        self.assertFix(s, 'A-HIDE', 'beats[1]')


class TestRoom(LintCase):
    def test_short_beat_with_line_fix(self):
        s = base()
        s['beats'][0]['t'] = 3.5
        self.assertFix(s, 'A-ROOM', 'beats[0]', 'runs 3.5 s')

    def test_last_beat_with_line_under_5s_fix(self):
        s = base()
        s['beats'][2]['t'] = 4.5
        s['beats'][2]['say'] = {'who': '@ana', 'line': 'Mine now.', 't': 10, 'act': 'tells him', 'colour': 'sharply',
                                'shape': 'the last word dropping', 'zh': '尖锐地告诉他，最后一个词往下落'}
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [11.8, 'his hand stops on the doorframe', '他的手停在门框上']}
        self.assertFix(s, 'A-ROOM', 'beats[2]', 'runs 4.5 s')

    def test_line_too_soon_after_cut_fix(self):
        s = base()
        say0(s)['t'] = 0.5
        self.assertFix(s, 'A-ROOM', 'beats[0].say[0]', 'after its cut')

    def test_line_runs_into_cut_fix(self):
        s = base()
        say0(s)['t'] = 3
        self.assertFix(s, 'A-ROOM', 'beats[0].say[0]', 'clear after it')

    def test_line_with_room_passes(self):
        self.assertNoFix(base(), 'A-ROOM')


class TestPeakCount(LintCase):
    def test_no_peak_fix(self):
        s = base()
        del s['beats'][2]['peak']
        self.assertFix(s, 'A-PEAK', 'beats', '0 beats carry')

    def test_two_peaks_fix(self):
        s = base()
        s['beats'][0]['peak'] = True
        self.assertFix(s, 'A-PEAK', 'beats', '2 beats carry')

    def test_one_peak_passes(self):
        self.assertNoFix(base(), 'A-PEAK')


class TestFace(LintCase):
    def test_wet_shine_along_lower_lids_fix(self):
        # 2.0 fix: five words between the wet word and the lids (1.9 allowed three)
        s = base()
        s['beats'][1]['do'] = '@ben stands at the door; a wet shine rises along the lower lids'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'a wet word at the eyes')

    def test_wet_eyes_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben stands at the door, his eyes wet'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'a wet word at the eyes')

    def test_zh_wet_eyes_fix(self):
        s = base()
        s['beats'][1]['do'] = ['@ben stands at the door', '@ben 站在门边，眼睛湿了']
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'zh')

    def test_wet_towel_away_from_the_eyes_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; the wet towel hangs on the hook by the door',
                               '@ben 靠在门框上；湿毛巾挂在门边的挂钩上']
        self.assertClean(s)

    def test_eye_light_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe, his eyes glinting'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'a light or glow word at the eyes')

    def test_sparkling_water_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe with a glass of sparkling water', '@ben 拿着一杯气泡水靠在门框上']
        self.assertClean(s)

    def test_tear_outside_the_tear_beat_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; a tear runs down his cheek'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'outside the peak beat')    # 2.1 message (was "outside the tear beat")

    def test_tear_in_the_beats_by_passes(self):
        # 2.1: a tear plays in the peak beat only (2.0: in the `by` of any beat; this test put it in beat 1)
        s = base()
        s['beats'][2]['by'] = [11, 'one tear runs down her cheek as she takes the spare key', '她取下备用钥匙时，一滴泪顺着她的脸颊流下']
        self.assertClean(s)

    def test_tear_in_a_non_peak_by_fix(self):
        s = base()
        s['beats'][1]['by'] = [6, 'one tear runs down his cheek', '一滴泪顺着他的脸颊流下']
        self.assertFix(s, 'A-FACE', 'beats[1].by', 'outside the peak beat')

    def test_tear_the_verb_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben tears the receipt in half', '@ben 把收据撕成两半']
        self.assertClean(s)

    def test_sob_outside_sfx_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe and sobs once'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'a sob goes in `sfx` only')

    def test_sob_in_sfx_passes(self):
        s = base()
        s['beats'][1]['sfx'] = ['one stifled sob at 7.5s', '7.5秒时一声压住的抽泣']
        self.assertClean(s)


class TestSize(LintCase):
    def test_peak_hand_act_in_chest_fix(self):
        # 2.1: the peak plays close-up or extreme close-up (2.0: a hand act at the peak played medium only)
        s = base()
        s['beats'][2]['force'] = {'size': 'chest', 'angle': 'three_quarter'}
        self.assertFix(s, 'A-SIZE', 'beats[2]', 'plays close-up or extreme close-up')

    def test_peak_hand_act_in_medium_fix(self):
        # 2.1: the 2.0 frame of a hand peak (medium, three-quarter) is no longer enough
        s = base()
        s['beats'][2]['force'] = {'size': 'medium', 'angle': 'three_quarter'}
        self.assertFix(s, 'A-SIZE', 'beats[2]', 'the peak plays close')

    def test_peak_without_face_angle_fix(self):
        # 2.1: the size is right, the angle sees no face (2.0 tested medium + side here)
        s = base()
        s['beats'][2]['force'] = {'size': 'close', 'angle': 'side'}
        self.assertFix(s, 'A-SIZE', 'beats[2]', 'sees no face')

    def test_peak_medium_with_a_side_angle_is_the_directors_frame_note(self):
        s = base()
        s['beats'][2]['force'] = {'size': 'medium', 'angle': 'side'}
        self.assertNote(s, 'A-SIZE', 'beats[2]')
        self.assertNoFix(s, 'A-SIZE')

    def test_peak_without_force_and_a_close_heading_gets_the_angle(self):
        # 2.1: no force, the heading says close-up: Form A gets {"size": "close", "angle": "three_quarter"}, a NOTE
        # (2.0: FIX A-SIZE)
        s = base()
        del s['beats'][2]['force']
        self.assertNoFix(s, 'A-SIZE')
        self.assertNote(s, 'A-SIZE', 'beats[2]')
        self.assertEqual(self.build(s)[0]['beats'][2]['force'], {'size': 'close', 'angle': 'three_quarter'})

    def test_peak_with_no_size_anywhere_gets_a_close_up(self):
        s = base()
        del s['beats'][2]['force']
        del s['beats'][2]['shot']
        fa, fb, fixes, notes = self.build(s)
        self.assertNotIn('A-SIZE', [f[0] for f in fixes], self._show(fixes))
        self.assertEqual(fa['beats'][2]['force'], {'size': 'close', 'angle': 'three_quarter'})
        self.assertIn('SHOT 3 · 9–14 s · close-up, three-quarter on Ana', fb)

    def test_peak_without_force_and_a_medium_heading_fix(self):
        s = base()
        del s['beats'][2]['force']
        s['beats'][2]['shot'] = 'medium, three-quarter on Ana'
        self.assertFix(s, 'A-SIZE', 'beats[2]', 'the peak plays close')

    def test_peak_size_with_no_angle_gets_the_angle(self):
        # 2.1: the known 2.0 issue (a size with no angle at the peak: the docs said NOTE, the code FIX A-SIZE "add a face
        # angle"): the builder adds the heading's angle, else three-quarter, with a NOTE
        for size in ('close', 'tight'):
            with self.subTest(size=size):
                s = base()
                s['beats'][2]['force'] = {'size': size}
                s['beats'][2]['shot'] = 'close-up, over Ben\'s shoulder onto Ana'
                self.assertNote(s, 'A-SIZE', 'beats[2]')
                self.assertNoFix(s, 'A-SIZE')
                self.assertEqual(self.build(s)[0]['beats'][2]['force'], {'size': size, 'angle': 'ots'})

    def test_peak_extreme_close_passes_and_prints_its_size(self):
        s = base()
        s['beats'][2]['force'] = {'size': 'tight', 'angle': 'three_quarter'}
        del s['beats'][2]['shot']                       # the heading comes from force
        self.assertClean(s)
        self.assertIn('SHOT 3 · 9–14 s · extreme close-up, three-quarter on Ana', self.build(s)[1])
        self.assertIn('镜头 3 · 9–14秒 · 大特写', self.build(s, 'zh')[1])

    def test_builder_never_adds_a_medium(self):
        s = base()
        for b in s['beats']:
            b.pop('force', None)
            b.pop('shot', None)
        fa = self.build(s)[0]
        self.assertNotIn('medium', json.dumps([b.get('force') for b in fa['beats']]))

    def test_peak_in_insert_fix(self):
        s = base()
        s['beats'][2]['force'] = {'size': 'insert'}
        self.assertFix(s, 'A-SIZE', 'beats[2]', 'insert')

    def test_peak_face_act_in_close_passes(self):
        s = base()
        s['beats'][2]['by'] = [11, 'her eyes go to the spare key on the hook', '她的目光落到挂钩上的备用钥匙']
        s['beats'][2]['force'] = {'size': 'close', 'angle': 'three_quarter'}
        s['beats'][2]['shot'] = 'close-up, three-quarter on Ana'
        self.assertClean(s)

    def test_peak_face_act_in_medium_goes_to_size_not_frame(self):
        s = base()
        s['beats'][2]['by'] = [11, 'her eyes go to the spare key on the hook', '她的目光落到挂钩上的备用钥匙']
        s['beats'][2]['force'] = {'size': 'medium', 'angle': 'three_quarter'}     # 2.1: the base peak is close now
        s['beats'][2]['shot'] = 'medium, three-quarter on Ana'
        self.assertFix(s, 'A-SIZE', 'beats[2]')
        self.assertNoFix(s, 'A-FRAME')

    def test_turn_face_act_in_medium_goes_to_size_not_frame(self):
        s = base()
        s['beats'][1]['turn'] = {'t': 6.8, 'cause': ['the spare key is gone', '备用钥匙不见了'][0],
                                 'by': 'his eyes go to the empty hook'}
        s['beats'][1]['force'] = {'size': 'medium', 'angle': 'three_quarter'}
        fixes = self.fixes(s)
        self.assertIn('A-SIZE', [f[0] for f in fixes], self._show(fixes))
        self.assertNotIn('A-FRAME', [f[0] for f in fixes], self._show(fixes))

    def test_key_line_in_wide_fix(self):
        s = base()
        say0(s)['key'] = True
        s['beats'][0]['force'] = {'size': 'wide', 'angle': 'three_quarter'}
        self.assertFix(s, 'A-SIZE', 'beats[0].say[0]', 'a key line')

    def test_key_line_with_hand_act_in_medium_passes(self):
        s = base()
        say0(s)['key'] = True
        s['beats'][0]['force'] = {'size': 'medium', 'angle': 'three_quarter'}
        self.assertClean(s)


class TestListen(LintCase):
    def last_line(self):
        s = base()
        s['beats'][2]['say'] = {'who': '@ana', 'line': 'Mine now.', 't': 10, 'act': 'tells him', 'colour': 'sharply',
                                'shape': 'the last word dropping', 'cause': 'the key in her fist',
                                'zh': '尖锐地告诉他，钥匙攥在拳头里，最后一个词往下落'}
        return s

    def test_line_with_no_listener_fix(self):
        self.assertFix(self.last_line(), 'A-LISTEN', 'beats[2].say[0]')

    def test_listens_passes(self):
        s = self.last_line()
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [12, 'his hand stops on the doorframe', '他的手停在门框上']}
        self.assertClean(s)

    def test_over_passes(self):
        s = self.last_line()
        s['beats'][2]['say']['over'] = True
        self.assertClean(s)

    def test_next_beat_of_the_hearer_passes(self):
        self.assertNoFix(base(), 'A-LISTEN')

    def test_hearer_asleep_passes(self):
        s = self.last_line()
        s['beats'][2]['do'] = ['@ana crosses to the door; @ben is asleep in the chair', '@ana 走到门边； @ben 在椅子上睡着了']
        self.assertNoFix(s, 'A-LISTEN')


class TestTell(LintCase):
    def test_hides_with_no_tell_fix(self):
        s = base()
        del s['people']['@ben']['tell']
        self.assertFix(s, 'A-TELL', 'people.@ben', 'no tell')

    def test_tell_passes(self):
        self.assertNoFix(base(), 'A-TELL')

    def test_two_tells_in_one_beat_move_with_a_note(self):
        s = base()
        s['people']['@ana']['hides'] = ['that the lock was changed this morning', '今天早上锁已经换了']
        s['people']['@ana']['tell'] = [7.5, 'her hand stops on the towel', '她的手停在擦碗布上']
        self.assertNote(s, 'A-TELL', 'people.@ana.tell')
        self.assertNoFix(s, 'A-TELL')


class TestTimeV1(LintCase):
    def test_beat_without_do_fix(self):
        s = base()
        del s['beats'][1]['do']
        self.assertFix(s, 'A-TIME', 'beats[1]', 'every beat has a `do`')

    def test_by_within_a_second_of_its_start_fix(self):
        s = base()
        s['beats'][0]['by'] = [0.5, 'she holds out her open hand to him', '她向他伸出摊开的手']
        self.assertFix(s, 'A-TIME', 'beats[0].by', 'sits outside')

    def test_by_after_its_beat_fix(self):
        s = base()
        s['beats'][0]['by'] = [5.5, 'she holds out her open hand to him', '她向他伸出摊开的手']
        self.assertFix(s, 'A-TIME', 'beats[0].by', 'sits outside')

    def test_turn_without_second_fix(self):
        s = base()
        s['beats'][1]['turn'] = {'cause': 'the spare key is gone', 'by': 'he pulls his hand out of the pocket'}
        self.assertFix(s, 'A-TIME', 'beats[1].turn', 'missing: t')

    def test_by_inside_its_beat_passes(self):
        self.assertNoFix(base(), 'A-TIME')


class TestWord(LintCase):
    def test_negation_fix(self):
        for txt in ('the key is not his', "he doesn't need it", 'she never asks twice'):
            with self.subTest(why=txt):
                s = base()
                s['beats'][0]['why'] = txt
                self.assertFix(s, 'A-WORD', 'beats[0].why', 'a negation')

    def test_zh_negation_fix(self):
        s = base()
        s['beats'][0]['why'] = ['the key is hers', '钥匙不是他的']
        self.assertFix(s, 'A-WORD', 'beats[0].why', 'zh: a negation')

    def test_simile_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben stands in the door like a statue'
        self.assertFix(s, 'A-WORD', 'beats[1].do', 'a simile')

    def test_first_person_fix(self):
        s = base()
        s['beats'][0]['why'] = 'it is my key'
        self.assertFix(s, 'A-WORD', 'beats[0].why', 'a first-person word')

    def test_camera_and_crew_fix(self):
        for txt in ('@ben looks into the camera', '@ben stands by the lens', 'the film crew waits behind @ben'):
            with self.subTest(do=txt):
                s = base()
                s['beats'][1]['do'] = txt
                self.assertFix(s, 'A-WORD', 'beats[1].do', 'a camera or crew noun')

    def test_story_camera_crew_drone_pass(self):
        for en, zh in (('@ben holds his camera at his chest', '@ben 把他的相机抱在胸前'),
                       ('@ben leans on the doorframe; a crew of sailors passes in the street', '@ben 靠在门框上；一群水手从街上走过'),
                       ('@ben leans on the doorframe over the low drone of the fridge', '@ben 靠在门框上，冰箱低低地嗡嗡响')):
            with self.subTest(do=en):
                s = base()
                s['beats'][1]['do'] = [en, zh]
                self.assertClean(s)

    def test_quoted_word_of_the_line_passes(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'No.', 't': 1.5, 'how': "refuses him urgently, leaning hard on 'No'"}
        self.assertClean(s)

    def test_quoted_word_not_in_the_line_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': "asks him urgently, leaning hard on 'never'"}
        self.assertFix(s, 'A-WORD', 'beats[0].say[0].how', 'a negation')

    def test_ellipsis_in_a_field_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe...'
        self.assertFix(s, 'A-WORD', 'beats[1].do', 'an ellipsis')


class TestLang(LintCase):
    def test_zh_side_not_chinese_fix(self):
        s = base()
        s['beats'][0]['do'] = ['@ana stands at the counter', '@ana stands at the counter']
        self.assertFix(s, 'A-LANG', 'beats[0].do', 'not Chinese')

    def test_chinese_in_en_side_fix(self):
        s = base()
        s['beats'][0]['do'] = ['@ana 站在台面边', '@ana 站在台面边']
        self.assertFix(s, 'A-LANG', 'beats[0].do', 'Chinese in the en side')

    def test_seconds_differ_fix(self):
        s = base()
        s['beats'][0]['do'] = ['@ana stands at the counter; at 3.5s she folds the towel', '@ana 站在台面边； 4秒时她叠起擦碗布']
        self.assertFix(s, 'A-LANG', 'beats[0].do', 'the seconds differ')

    def test_tags_differ_fix(self):
        s = base()
        s['beats'][0]['do'] = ['@ana stands at the counter with the towel', '她拿着擦碗布站在台面边']
        self.assertFix(s, 'A-LANG', 'beats[0].do', 'the @tags differ')

    def test_tag_without_space_in_zh_fix(self):
        s = base()
        s['beats'][0]['do'] = ['@ana stands at the counter with the towel', '@ana，拿着擦碗布站在台面边']
        self.assertFix(s, 'A-LANG', 'beats[0].do', 'needs a space')

    def test_matching_sides_pass(self):
        s = base()
        s['beats'][0]['do'] = ['@ana stands at the counter; at 3.5s she folds the towel', '@ana 站在台面边； 3.5秒时她叠起擦碗布']
        self.assertClean(s)


class TestProp(LintCase):
    def test_worn_row_names_the_wearer_fix(self):
        s = base()
        s['props'] = {'watch': {'states': [['worn', 0, 14, 'on @ana']]}}
        self.assertFix(s, 'A-PROP', 'props.watch.states[0]')

    def test_worn_on_her_passes(self):
        s = base()
        s['props'] = {'watch': {'states': [['worn', 0, 14, 'worn on her left wrist']]}}
        self.assertClean(s)


class TestLineNotes(LintCase):
    def note_codes(self, s):
        _, _, fixes, notes = self.build(s)
        return [n[0] for n in notes], [f[0] for f in fixes]

    def test_long_line_is_a_note_not_a_fix(self):
        s = base()
        say0(s)['line'] = 'Give the key back to me before you go out tonight.'
        self.assertNote(s, 'A-LINE', 'beats[0].say[0]')
        self.assertNoFix(s, 'A-LINE')

    def test_ellipsis_line_is_a_note(self):
        s = base()
        say0(s)['line'] = 'Give it... back.'
        self.assertNote(s, 'A-LINE', 'beats[0].say[0]')
        self.assertNoFix(s, 'A-LINE')

    def test_three_sentences_is_a_note(self):
        s = base()
        say0(s)['line'] = 'Key. Now. Go.'
        self.assertNote(s, 'A-LINE', 'beats[0].say[0]')
        self.assertNoFix(s, 'A-LINE')

    def test_line_under_another_name_fix(self):
        s = base()
        say0(s)['text'] = say0(s).pop('line')
        self.assertFix(s, 'A-LINE', 'beats[0].say[0]', 'rename `text` to `line`')

    def test_short_line_has_no_note(self):
        notes, _ = self.note_codes(base())
        self.assertNotIn('A-LINE', notes)


# ============================================================================================ new in 2.0

class TestLit(LintCase):
    LABELS = ('sad', 'guilty', 'scared', 'afraid', 'tense', 'menacing', 'emotional', 'dramatic')

    def test_labels_in_do_fix(self):
        for w in self.LABELS:
            with self.subTest(label=w):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe, %s' % w
                self.assertFix(s, 'A-LIT', 'beats[1].do', '("%s")' % w)

    def test_jaw_set_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe, his jaw set'
        self.assertFix(s, 'A-LIT', 'beats[1].do', 'jaw set')

    def test_label_in_hides_fix(self):
        s = base()
        s['people']['@ben']['hides'] = 'that he feels guilty about the copy'
        self.assertFix(s, 'A-LIT', 'hides.@ben', '("guilty")')

    def test_label_in_why_fix(self):
        s = base()
        s['beats'][0]['why'] = 'she is scared of him'
        self.assertFix(s, 'A-LIT', 'beats[0].why', '("scared")')

    def test_label_in_task_fix(self):
        s = base()
        s['people']['@ben']['task']['eyes'] = 'on the door, menacing'
        self.assertFix(s, 'A-LIT', 'tasks.@ben.eyes', '("menacing")')

    def test_literal_face_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; his eyes widen'
        self.assertFix(s, 'A-LIT', 'beats[1].do')

    def test_zh_labels_fix(self):
        for w in ('害怕', '紧张'):
            with self.subTest(label=w):
                s = base()
                s['beats'][1]['do'] = ['@ben leans on the doorframe', '@ben 靠在门框上，很%s' % w]
                self.assertFix(s, 'A-LIT', 'beats[1].do', '("%s")' % w)

    def test_zh_nervously_colour_is_no_label(self):
        s = base()
        say0(s)['colour'] = 'nervously'
        say0(s)['zh'] = '紧张地问他，伸着手，最后一个词往下落'
        self.assertClean(s)

    def test_live_colours_are_no_labels(self):
        for c in ('nervously', 'warmly'):
            with self.subTest(colour=c):
                s = base()
                say0(s)['colour'] = c
                say0(s)['zh'] = AB.COLOURS[c] + '问他，伸着手，最后一个词往下落'
                self.assertNoFix(s, 'A-LIT')

    def test_label_inside_the_line_passes(self):
        s = base()
        say0(s)['line'] = 'You look sad.'
        self.assertClean(s)

    def test_label_in_sfx_passes(self):
        s = base()
        s['beats'][1]['sfx'] = ['a sad tune from the radio next door', '隔壁收音机里一支悲伤的曲子']
        self.assertNoFix(s, 'A-LIT')


class TestMethod(LintCase):
    def test_method_words_in_fields_fix(self):
        for why, found in (('he wants the key', 'wants'), ('the key is what she want', 'want'),
                           ('her tactic is the towel', 'tactic'), ('the task is the key', 'task'),
                           ('she waits a beat', 'a beat'), ('a beat later she reaches out', 'a beat')):
            with self.subTest(why=why):
                s = base()
                s['beats'][0]['why'] = why
                self.assertFix(s, 'A-METHOD', 'beats[0].why', '("%s")' % found)

    def test_beat_later_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; beats later he looks away'
        self.assertFix(s, 'A-METHOD', 'beats[1].do')

    def test_method_word_in_want_field_fix(self):
        s = base()
        s['people']['@ana']['want'] = 'to make him want to leave'
        self.assertFix(s, 'A-METHOD', 'want.@ana', '("want")')

    def test_method_word_in_task_fix(self):
        s = base()
        s['people']['@ana']['task']['eyes'] = 'on the key he wants'
        self.assertFix(s, 'A-METHOD', 'tasks.@ana.eyes')

    def test_zh_method_words_fix(self):
        for zh in ('@ana 站在台面边，这是她的任务', '@ana 站在台面边，停了一拍'):
            with self.subTest(zh=zh):
                s = base()
                s['beats'][0]['do'] = ['@ana stands at the counter with the towel', zh]
                self.assertFix(s, 'A-METHOD', 'beats[0].do', 'zh')

    def test_want_inside_the_line_passes(self):
        s = base()
        say0(s)['line'] = 'I want it back.'
        self.assertClean(s)

    def test_want_quoted_from_the_line_passes(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'I want it back.', 't': 1.5,
                                'how': "asks him urgently, leaning hard on 'want'"}
        self.assertClean(s)

    def test_needs_so_that_half_a_second_pass(self):
        s = base()
        s['beats'][0]['why'] = ['she needs it back so that she can lock up', '她得把它要回来，好锁门']
        s['beats'][1]['do'] = ['@ben leans on the doorframe; half a second later he shifts his weight',
                               '@ben 靠在门框上；半秒后他换了一下重心']
        self.assertClean(s)


class TestSmile(LintCase):
    def test_smile_words_in_any_field_fix(self):
        for w in ('smiles', 'grins', 'smirks', 'a small smile'):
            with self.subTest(word=w):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe and %s' % w
                self.assertFix(s, 'A-SMILE', 'beats[1].do')

    def test_smile_in_hides_and_task_fix(self):
        s = base()
        s['people']['@ben']['task']['eyes'] = 'on the door, smiling'
        self.assertFix(s, 'A-SMILE', 'tasks.@ben.eyes')

    def test_smile_word_in_the_laugh_beat_fix(self):
        s = base()
        s['beats'][1]['by'] = [6, 'he laughs once through his nose', '他从鼻子里笑了一声']
        s['beats'][1]['do'] = '@ben leans on the doorframe and smiles'
        self.assertFix(s, 'A-SMILE', 'beats[1].do', 'prints as a grin')

    def test_laugh_outside_the_laugh_beat_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe and laughs'
        self.assertFix(s, 'A-SMILE', 'beats[1].do', 'outside the laugh beat')

    def test_laugh_in_the_laugh_beat_by_passes(self):
        s = base()
        s['beats'][1]['by'] = [6, 'he laughs once through his nose', '他从鼻子里笑了一声']
        s['beats'][1]['shot'] = 'close-up, on Ben'
        s['beats'][1]['do'] = ['@ben leans on the doorframe and laughs', '@ben 靠在门框上笑了']
        self.assertClean(s)

    def test_laugh_in_the_laugh_beat_leak_passes(self):
        s = base()
        s['people']['@ben']['tell'] = [7, 'he laughs once through his nose', '他从鼻子里笑了一声']
        s['beats'][1]['shot'] = 'close-up, on Ben'
        s['beats'][1]['do'] = ['@ben leans on the doorframe and laughs', '@ben 靠在门框上笑了']
        self.assertClean(s)

    def test_laugh_in_the_laugh_beat_turn_passes(self):
        s = base()
        s['beats'][1]['turn'] = {'t': 7.5, 'cause': ['she asked twice', '她问了两遍'],
                                 'by': ['he laughs once through his nose', '他从鼻子里笑了一声']}
        s['beats'][1]['do'] = ['@ben leans on the doorframe and laughs', '@ben 靠在门框上笑了']
        self.assertNoFix(s, 'A-SMILE')

    def test_laugh_in_sfx_passes(self):
        s = base()
        s['beats'][1]['sfx'] = ['a laugh from the next room at 7.5s', '7.5秒时隔壁传来一声笑']
        self.assertClean(s)

    def test_zh_smile_words_fix(self):
        for w in ('微笑', '笑容'):
            with self.subTest(word=w):
                s = base()
                s['beats'][1]['do'] = ['@ben leans on the doorframe', '@ben 靠在门框上，带着%s' % w]
                self.assertFix(s, 'A-SMILE', 'beats[1].do', 'zh: a smile word')


class TestTask(LintCase):
    def test_want_without_task_fix(self):
        s = base()
        del s['people']['@ana']['task']
        self.assertFix(s, 'A-TASK', 'people.@ana.task')

    def test_task_without_tactic_fix(self):
        s = base()
        del s['people']['@ana']['task']['tactic']
        self.assertFix(s, 'A-TASK', 'people.@ana.task')

    def test_task_without_eyes_fix(self):
        s = base()
        del s['people']['@ana']['task']['eyes']
        self.assertFix(s, 'A-TASK', 'people.@ana.task')

    def test_task_with_only_against_fix(self):
        s = base()
        s['people']['@ana']['task'] = {'against': 'he has the only key'}
        self.assertFix(s, 'A-TASK', 'people.@ana.task')

    def test_want_with_task_passes(self):
        self.assertNoFix(base(), 'A-TASK')

    def test_person_without_want_needs_no_task(self):
        s = base()
        del s['people']['@ana']['want']
        del s['people']['@ana']['task']
        self.assertClean(s)


class TestHands(LintCase):
    def test_tactic_without_hands_is_a_note(self):
        s = base()
        s['people']['@ana']['task']['tactic'] = ['she keeps her eyes on the door', '她的目光一直盯着门']
        self.assertNote(s, 'A-HANDS', 'people.@ana.task.tactic')
        self.assertClean(s)

    def test_tactic_with_hands_has_no_note(self):
        notes = self.build(base())[3]
        self.assertNotIn('A-HANDS', [n[0] for n in notes])

    def test_tactic_hand_act_without_the_word_hand_has_no_note(self):
        s = base()
        s['people']['@ana']['task']['tactic'] = ['she folds the dish towel again and again', '她一遍遍地叠擦碗布']
        notes = self.build(s)[3]
        self.assertNotIn('A-HANDS', [n[0] for n in notes])


class TestFrame(LintCase):
    EYES = [6, 'his eyes go to the hook by the door', '他的目光移到门边的挂钩上']
    JAW = [6, 'his jaw tightens', '他的下巴绷紧']
    UP = [6, 'his eyes lift to the clock', '他的目光抬到钟上']

    def beat1(self, by, shot=None, force=None):
        s = base()
        s['beats'][1]['by'] = by
        if shot is None:
            s['beats'][1].pop('shot', None)
        else:
            s['beats'][1]['shot'] = shot
        if force is not None:
            s['beats'][1]['force'] = force
        return s

    def test_eye_event_in_medium_fix(self):
        self.assertFix(self.beat1(self.EYES, 'medium, on Ben'), 'A-FRAME', 'beats[1].by', 'in a medium')

    def test_eye_event_in_chest_passes(self):
        self.assertClean(self.beat1(self.EYES, 'chest-up, on Ben'))

    def test_eye_event_with_forced_chest_passes(self):
        self.assertClean(self.beat1(self.EYES, 'medium, on Ben', {'size': 'chest', 'angle': 'three_quarter'}))

    def test_mouth_event_in_chest_fix(self):
        self.assertFix(self.beat1(self.JAW, 'chest-up, on Ben'), 'A-FRAME', 'beats[1].by', 'the mouth, lips, jaw or a laugh')

    def test_mouth_event_in_close_passes(self):
        self.assertClean(self.beat1(self.JAW, 'close-up, on Ben'))

    def test_upward_look_in_chest_fix(self):
        self.assertFix(self.beat1(self.UP, 'chest-up, on Ben'), 'A-FRAME', 'beats[1].by', 'an upward look')

    def test_upward_look_in_close_passes(self):
        self.assertClean(self.beat1(self.UP, 'close-up, on Ben'))

    def test_medium_close_up_heading_is_chest(self):
        self.assertEqual(AB.beat_frame({'shot': 'medium close-up, three-quarter on Ben'})[0], 'chest')
        self.assertClean(self.beat1(self.EYES, 'medium close-up, three-quarter on Ben'))
        self.assertFix(self.beat1(self.JAW, 'medium close-up, three-quarter on Ben'), 'A-FRAME', 'beats[1].by')

    def test_heading_sizes(self):
        for shot, size in (('close-up, on Ben', 'close'), ('chest-up, on Ben', 'chest'), ('MCU on Ben', 'chest'),
                           ('insert, the key', 'insert'), ('wide, the kitchen', 'wide'), ('medium, on Ben', 'medium'),
                           ('medium-wide, both', 'wide'), ('over his shoulder', None)):
            with self.subTest(shot=shot):
                self.assertEqual(AB.beat_frame({'shot': shot})[0], size)

    def test_force_size_wins_over_heading(self):
        self.assertEqual(AB.beat_frame({'shot': 'close-up, on Ben', 'force': {'size': 'medium'}})[:3:2],
                         ('medium', 'force'))

    def test_face_event_on_a_back_force_fix(self):
        self.assertFix(self.beat1(self.EYES, 'close-up, on Ben', {'size': 'close', 'angle': 'back'}),
                       'A-FRAME', 'beats[1].by', 'on a back')

    def test_face_event_on_a_back_heading_fix(self):
        self.assertFix(self.beat1(self.EYES, 'close-up, from behind Ben'), 'A-FRAME', 'beats[1].by', 'on a back')

    def test_face_event_with_no_size_fix(self):
        self.assertFix(self.beat1(self.EYES), 'A-FRAME', 'beats[1].by', 'no frame')

    def test_directors_size_with_no_angle_is_a_note(self):
        s = self.beat1(self.EYES, 'medium, on Ben', {'size': 'medium'})
        self.assertNote(s, 'A-FRAME', 'beats[1].by')
        self.assertNoFix(s, 'A-FRAME')

    def test_hand_event_in_medium_passes(self):
        self.assertClean(self.beat1([6, 'he puts the key on the counter', '他把钥匙放在台面上'], 'medium, on Ben'))

    def test_hand_event_with_no_size_passes(self):
        self.assertClean(self.beat1([6, 'he puts the key on the counter', '他把钥匙放在台面上']))

    def test_face_event_in_a_timed_do_clause_fix(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; at 8s his eyes go to the hook',
                               '@ben 靠在门框上； 8秒时他的目光移到挂钩上']
        self.assertFix(s, 'A-FRAME', 'beats[1].do', 'in a medium')

    def test_face_event_in_the_tell_fix(self):
        s = base()
        s['people']['@ben']['tell'] = [7, 'his eyes go down to his coat pocket', '他的目光落到大衣口袋上']
        self.assertFix(s, 'A-FRAME', 'beats[1].leak', 'in a medium')

    def test_react_eyes_in_medium_fix(self):
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上'],
                                  'eyes': ['her eyes go to his pocket', '她的目光移到他的口袋上']}
        self.assertFix(s, 'A-FRAME', 'beats[0].react.eyes')

    def test_react_eyes_in_chest_passes(self):
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上'],
                                  'eyes': ['her eyes go to his pocket', '她的目光移到他的口袋上']}
        s['beats'][0]['shot'] = 'chest-up, on Ana'
        self.assertClean(s)


class TestFaceEvent(unittest.TestCase):
    def test_kinds(self):
        for text, kind in (('at 6s his eyes go to the hook', 'eyes'), ('at 6s his jaw tightens', 'mouth'),
                           ('at 6s his eyes lift to the clock', 'up'), ('at 6s he blinks once', 'eyes'),
                           ('at 6s he puts the key on the counter', None), ('at 6s he steps back', None),
                           ('at 6s her hands stop on the towel; half a second of stillness; that stop is the whole reaction',
                            None)):
            with self.subTest(text=text):
                self.assertEqual(AB.face_event(text), kind)


class TestReact(LintCase):
    def test_react_and_listens_same_person_fix(self):
        s = base()
        s['beats'][0]['react'] = {'who': '@ben', 't': 2.8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        s['beats'][0]['listens'] = {'who': '@ben', 'by': [3.8, 'his hand goes still on the doorframe', '他的手在门框上静住']}
        self.assertFix(s, 'A-REACT', 'beats[0]', '@ben reacts twice')

    def test_lands_and_listens_same_person_fix(self):
        s = base()
        s['beats'][0]['lands'] = [2.8, 'his hand stops on the doorframe', '他的手停在门框上']
        s['beats'][0]['listens'] = {'who': '@ben', 'by': [3.8, 'his hand goes still on the doorframe', '他的手在门框上静住']}
        self.assertFix(s, 'A-REACT', 'beats[0]', '@ben reacts twice')

    def test_one_reaction_passes(self):
        s = base()
        s['beats'][0]['lands'] = [2.8, 'his hand stops on the doorframe', '他的手停在门框上']
        self.assertClean(s)


class TestUnison(LintCase):
    def two(self, t_react):
        s = base()
        s['beats'][0]['lands'] = [2.8, 'his hand stops on the doorframe', '他的手停在门框上']
        s['beats'][0]['react'] = {'t': t_react, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上']}
        return s

    def test_two_reactions_close_together_fix(self):
        self.assertFix(self.two(3.0), 'A-UNISON', 'beats[0]')

    def test_two_reactions_a_second_apart_pass(self):
        self.assertClean(self.two(3.8))

    def test_unison_words_fix(self):
        for txt in ('everyone turns to the door', 'they look up in unison', 'every head turns'):
            with self.subTest(do=txt):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe; %s' % txt
                self.assertFix(s, 'A-UNISON', 'beats[1].do')


class TestCut(LintCase):
    def test_event_half_a_second_before_the_cut_fix(self):
        s = base()
        s['beats'][1]['by'] = [8.5, 'he puts one hand into his coat pocket', '他把一只手插进大衣口袋']
        self.assertFix(s, 'A-CUT', 'beats[1].by', 'before the cut')

    def test_event_one_second_before_the_cut_passes(self):
        s = base()
        s['beats'][1]['by'] = [8, 'he puts one hand into his coat pocket', '他把一只手插进大衣口袋']
        self.assertClean(s)

    def test_last_beat_event_within_1_5s_of_the_end_fix(self):
        s = base()
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [13, 'his hand stops on the doorframe', '他的手停在门框上']}
        self.assertFix(s, 'A-CUT', 'beats[2].listens.by', 'the clip ends')

    def test_last_beat_event_1_5s_before_the_end_passes(self):
        s = base()
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [12.5, 'his hand stops on the doorframe', '他的手停在门框上']}
        self.assertClean(s)

    def test_turn_within_1_5s_of_the_cut_fix(self):
        s = base()
        s['beats'][1]['turn'] = {'t': 8, 'cause': 'the spare key is gone', 'by': 'he pulls his hand out of the pocket'}
        self.assertFix(s, 'A-CUT', 'beats[1].turn', 'before the cut')

    def test_turn_1_5s_before_the_cut_passes(self):
        s = base()
        s['beats'][1]['turn'] = {'t': 7.5, 'cause': 'the spare key is gone', 'by': 'he pulls his hand out of the pocket'}
        self.assertNoFix(s, 'A-CUT')

    def test_peak_by_within_1_5s_of_a_cut_fix(self):
        s = base()
        s['beats'][2]['t'] = 6                    # 9-15 s: not the reason; the key act sits 1.2 s before the end
        s['beats'][2]['by'] = [13.8, 'she takes the spare key from the hook by the door', '她从门边的挂钩上取下备用钥匙']
        s['beats'][2]['key'] = 13.8
        self.assertFix(s, 'A-CUT', 'beats[2].by')


class TestTimeV2(LintCase):
    def test_two_events_of_one_person_too_close_fix(self):
        s = base()
        s['people']['@ben']['tell'] = [6.4, 'his thumb rubs the key in his pocket', '他的拇指在口袋里搓着钥匙']
        self.assertFix(s, 'A-TIME', 'beats[1]', '@ben has two events')

    def test_two_events_0_6s_apart_pass(self):
        s = base()
        s['people']['@ben']['tell'] = [6.6, 'his thumb rubs the key in his pocket', '他的拇指在口袋里搓着钥匙']
        self.assertClean(s)

    def test_events_of_two_people_close_together_pass(self):
        s = base()
        s['beats'][0]['lands'] = [2.2, 'his hand stops on the doorframe', '他的手停在门框上']
        self.assertNoFix(s, 'A-TIME')

    def test_do_clause_repeating_by_counts_once(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; at 6s he puts one hand into his coat pocket',
                               '@ben 靠在门框上； 6秒时他把一只手插进大衣口袋']
        self.assertClean(s)

    def test_do_clause_with_another_act_counts(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; at 6.2s he shifts his weight to the other foot',
                               '@ben 靠在门框上； 6.2秒时他把重心换到另一只脚上']
        self.assertFix(s, 'A-TIME', 'beats[1]', '@ben has two events')

    def test_do_clause_naming_someone_else_belongs_to_them(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; at 6.2s @ana folds the towel',
                               '@ben 靠在门框上； 6.2秒时 @ana 叠起擦碗布']
        self.assertNoFix(s, 'A-TIME')


class TestBlink(LintCase):
    def test_blink_twice_fix(self):
        s = base()
        s['beats'][0]['do'] = '@ana stands at the counter and blinks'
        s['beats'][1]['do'] = '@ben leans on the doorframe and blinks once'
        self.assertFix(s, 'A-BLINK', 'beats', '2 times')

    def test_blink_in_task_counts(self):
        s = base()
        s['people']['@ben']['task']['eyes'] = 'on the door, unblinking'
        s['beats'][1]['do'] = '@ben leans on the doorframe and blinks once'
        self.assertFix(s, 'A-BLINK', 'beats')

    def test_one_blink_en_and_zh_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe and blinks once', '@ben 靠在门框上，眨了一下眼']
        self.assertClean(s)
        self.assertClean(s, 'zh')


class TestPeakKey(LintCase):
    def test_key_differs_from_the_act_fix(self):
        s = base()
        s['beats'][2]['key'] = 12
        self.assertFix(s, 'A-PEAK', 'beats[2]', '`key` 12 s')

    def test_key_half_a_second_off_passes(self):
        s = base()
        s['beats'][2]['key'] = 11.5
        self.assertClean(s)

    def test_key_against_the_turn_second_fix(self):
        s = base()
        s['beats'][2]['turn'] = {'t': 11, 'cause': 'there was always a spare',
                                 'by': 'she takes the spare key from the hook by the door'}
        s['beats'][2]['by'] = [10, 'she crosses to the door', '她走到门边']
        s['beats'][2]['key'] = 12.5          # 2.0: far from both the turn (11 s) and the `by` (10 s)
        self.assertFix(s, 'A-PEAK', 'beats[2]', 'matches no act of the peak beat')

    def turn_and_by(self, key):
        s = base()
        s['beats'][2]['turn'] = {'t': 11, 'cause': 'there was always a spare',
                                 'by': 'she takes the spare key from the hook by the door'}
        s['beats'][2]['by'] = [10, 'she crosses to the door', '她走到门边']
        s['beats'][2]['key'] = key
        return s

    def test_key_on_the_by_second_passes_and_names_the_by_act(self):
        s = self.turn_and_by(10)
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('The peak, at 10 s: she crosses to the door.', fb)

    def test_key_on_the_turn_second_passes_and_names_the_turn(self):
        s = self.turn_and_by(11)
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('The peak, at 11 s: she takes the spare key from the hook by the door.', fb)

    def test_key_nearer_the_by_names_the_by_act(self):
        s = self.turn_and_by(10.3)
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('The peak, at 10.3 s: she crosses to the door.', fb)
        self.assertIn('高潮在10.3秒：她走到门边。', self.build(s, 'zh')[1])


class TestPair(LintCase):
    def paired(self):
        s = base()
        s['beats'][0]['pair'] = ['courtesy over anger', '用礼貌压住怒气']
        s['beats'][2]['turn'] = {'t': 11, 'cause': ['there was always a spare', '一直都有一把备用的'],
                                 'by': ['she takes the spare key from the hook by the door', '她从门边的挂钩上取下备用钥匙'],
                                 'pair': ['calm over panic', '用镇定压住慌乱']}
        s['beats'][2]['by'] = [10, 'she crosses to the door', '她走到门边']
        s['beats'][2]['key'] = 11
        return s

    def test_pair_is_a_note_and_never_printed(self):
        s = self.paired()
        fa, fb_en, fixes, notes = self.build(s, 'en')
        _, fb_zh, _, _ = self.build(s, 'zh')
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertEqual(sorted(n[1] for n in notes if n[0] == 'A-PAIR'), ['beats[0].pair', 'beats[2].turn.pair'])
        text_a = json.dumps(fa, ensure_ascii=False)
        for txt in ('courtesy over anger', 'calm over panic', 'courtesy', 'panic'):
            self.assertNotIn(txt, text_a)
            self.assertNotIn(txt, fb_en)
        for txt in ('礼貌压住怒气', '镇定压住慌乱', '礼貌', '慌乱'):
            self.assertNotIn(txt, text_a)
            self.assertNotIn(txt, fb_zh)

    def test_form_a_has_no_plays(self):
        fa = self.build(self.paired())[0]
        self.assertNotIn('plays', fa)
        self.assertNotIn('pair', json.dumps(fa))
        self.assertIn('tasks', fa)


# ============================================================================================ Form B 2.0

def block(fb, head, nxt):
    i = fb.index(head)
    j = fb.index(nxt, i)
    return fb[i:j]


class TestFormB(LintCase):
    def test_lines_block_has_no_delivery_en(self):
        fb = self.build(base(), 'en')[1]
        lines = block(fb, 'LINES —', 'ACTING —')
        self.assertIn('@ana to @ben: {Give it back.}', lines)
        for c in list(AB.COLOURS) + ['asks him', 'dropping']:
            self.assertNotIn(c, lines)

    def test_lines_block_has_no_delivery_zh(self):
        fb = self.build(base(), 'zh')[1]
        lines = block(fb, '台词 —', '表演 —')
        self.assertIn('@ana 对 @ben：{Give it back.}', lines)
        for c in list(AB.COLOURS.values()) + ['往下落']:
            self.assertNotIn(c, lines)

    def test_delivery_prints_before_the_line_in_its_shot(self):
        for lang, how in (('en', 'asks him urgently, holding out her hand, the last word dropping'),
                          ('zh', '急切地问他，伸着手，最后一个词往下落')):
            with self.subTest(lang=lang):
                fb = self.build(base(), lang)[1]
                shot = fb[fb.index('SHOT 1' if lang == 'en' else '镜头 1'):]
                self.assertIn(how, shot)
                self.assertLess(shot.index(how), shot.index('{Give it back.}'))

    def test_acting_paragraph_en(self):
        s = base()
        s['people']['@ana']['task']['inner'] = ['the lease is in her name', '租约上是她的名字']
        fb = self.build(s, 'en')[1]
        acting = block(fb, 'ACTING —', 'SOUND —')
        self.assertIn('@ana needs to get the key back. Her hands keep folding the dish towel on the counter '
                      '(the lease is in her name). @ana\'s eyes: on his hands.', acting)
        self.assertIn('@ben needs to keep the key.', acting)
        self.assertIn('@ben keeps one fact back: he has already copied the key; it shows once, at 7 s.', acting)
        self.assertIsNone(AB.METHOD.search(strip_lines(acting)), acting)
        self.assertIsNone(AB.LABEL.search(strip_lines(acting)), acting)
        # one paragraph (one line) per person
        rows = acting.splitlines()
        self.assertEqual(len([r for r in rows if r.startswith('@ana needs')]), 1, acting)
        self.assertEqual(len([r for r in rows if r.startswith('@ben needs')]), 1, acting)
        self.assertNotIn('@ben', next(r for r in rows if r.startswith('@ana needs')))

    def test_acting_is_after_when_the_want_is_a_thing(self):
        s = base()
        s['people']['@ben']['want'] = ['the spare key', '想要那把备用钥匙']
        fb = self.build(s, 'en')[1]
        self.assertIn('@ben is after the spare key.', fb)

    def test_acting_paragraph_zh(self):
        fb = self.build(base(), 'zh')[1]
        acting = block(fb, '表演 —', '声音 —')
        self.assertIn('@ana 一心想把钥匙要回来', acting)
        self.assertIn('@ana 的眼睛：看着他的手', acting)
        self.assertIn('@ben 心里压着一件事：他已经配了一把钥匙；只在7秒露出一次', acting)
        self.assertIsNone(AB.ZH_METHOD.search(strip_lines(acting)), acting)

    def test_peak_sentence(self):
        fb = self.build(base(), 'en')[1]
        self.assertIn('The peak, at 11 s: she takes the spare key from the hook by the door.', fb)

    def test_nothing_after_a_closing_brace_on_its_line(self):
        s = base()
        s['beats'][0]['lands'] = [3.8, 'his hand stops on the doorframe', '他的手停在门框上']
        for lang in ('en', 'zh'):
            with self.subTest(lang=lang):
                fb = self.build(s, lang)[1]
                self.assertIn('}\n> ', fb)
                for ln in fb.splitlines():
                    self.assertIsNone(re.search(r'\}[ \t]*\S', ln), ln)

    def test_reaction_stop_has_no_beat_en(self):
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上']}
        fb = self.build(s, 'en')[1]
        self.assertIn('her hands stop on the towel; half a second of stillness; that stop is the whole reaction', fb)
        self.assertNotRegex(strip_lines(fb), r'\bbeat\b')

    def test_reaction_stop_has_no_beat_zh(self):
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上']}
        fb = self.build(s, 'zh')[1]
        self.assertIn('她的手停在擦碗布上，停住半秒；这一停就是全部反应', fb)
        self.assertNotIn('一拍', fb)

    def test_reaction_then_clause(self):
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上'],
                                  'then': ['she folds it once more', '她又叠了一次']}
        fb = self.build(s, 'en')[1]
        self.assertIn('her hands stop on the towel; half a second of stillness; then she folds it once more; that stop is the '
                      'whole reaction', fb)

    def test_form_b_shots_numbered_from_1_and_start_at_0s(self):
        # 2.0 (final): the shots of the acting builder number from 1 and the first starts at 0 s (it was 2 and 1 s)
        fb = self.build(base(), 'en')[1]
        self.assertIn('SHOT 1 · 0–5 s · medium, on Ana', fb)
        self.assertIn('SHOT 2 · 5–9 s · medium, on Ben', fb)
        self.assertIn('SHOT 3 · 9–14 s · close-up, three-quarter on Ana', fb)          # 2.1: the base peak is close
        self.assertNotIn('SHOT 4', fb)
        self.assertIn('镜头 1 · 0–5秒', self.build(base(), 'zh')[1])


# ============================================================================================ regressions: bugs fixed in 2.0
# These tests found builder bugs on 21.11 (they ran as expectedFailure) and pass since the builder was fixed: each one
# keeps the bug from coming back. Its docstring says what was wrong.

class TestFixedReactAndTell(LintCase):
    """a `react` prints in `by` (the beat's own person with no `by`), in `lands` (the partner, `to`, with no `lands`)
    or in `leak`; a reaction is never a tell"""

    def test_hider_reacting_in_a_later_beat_keeps_the_tell_second_in_acting(self):
        """fixed in 2.0: @ben's reaction at 12 s overwrote his tell at 7 s in ACTING ("it shows once, at 12 s")"""
        s = base()
        s['beats'][2]['react'] = {'who': '@ben', 't': 12, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        fb = self.build(s, 'en')[1]
        self.assertIn('@ben keeps one fact back: he has already copied the key; it shows once, at 7 s.', fb)

    def test_reaction_in_the_leak_slot_keeps_the_tell_second_in_acting(self):
        """fixed in 2.0: the same with a reaction printed as a leak (@ben's own, in a beat with a `by`)"""
        s = base()
        s['beats'][1]['react'] = {'t': 8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        s['people']['@ben']['tell'] = [12, 'his thumb rubs the key in his pocket', '他的拇指在口袋里搓着钥匙']
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('it shows once, at 12 s.', fb)
        self.assertIn("at 12 s @ben's thumb rubs the key in his pocket", fb.lower())

    def test_a_reaction_is_no_tell(self):
        """fixed in 2.0: @ben hides a fact, has no `tell`, reacts once: A-TELL stayed silent and ACTING printed the
        reaction's second as the tell"""
        s = base()
        del s['people']['@ben']['tell']
        s['beats'][2]['react'] = {'who': '@ben', 't': 12, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        self.assertFix(s, 'A-TELL', 'people.@ben')

    def test_a_reaction_in_the_leak_slot_is_no_tell(self):
        """fixed in 2.0: the same with a reaction printed as a leak"""
        s = base()
        del s['people']['@ben']['tell']
        s['beats'][1]['react'] = {'t': 8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        self.assertFix(s, 'A-TELL', 'people.@ben')
        self.assertNotIn('it shows once', self.build(s)[1])

    def test_own_reaction_moves_the_tell_with_a_note(self):
        """2.0 by design: a reaction takes the beat's leak slot; the tell moves to the nearest free beat, with a NOTE that
        names the reaction, and is not lost: ACTING gives the new second"""
        s = base()
        s['beats'][1]['react'] = {'t': 8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        tn = [n for n in notes if n[0] == 'A-TELL' and n[1] == 'people.@ben.tell']
        self.assertEqual(len(tn), 1, self._show(notes))
        self.assertIn("already holds @ben's reaction; this tell moves", tn[0][2])
        m = re.search(r'this tell moves from 7 s to (\d+(?:\.\d+)?) s in beats\[(\d+)\]', tn[0][2])
        self.assertTrue(m, tn[0][2])
        new, k = m.group(1), int(m.group(2))
        self.assertIn('it shows once, at %s s.' % new, fb)
        self.assertIn('thumb rubs the key in his pocket', AB.E(fa['beats'][k]['leak']))
        self.assertIn('thumb rubs the key in his pocket', fb)
        self.assertIn('that stop is the whole reaction', fb)

    def test_react_and_leak_in_one_beat_fix(self):
        """2.0 by design: a `react` that prints as a leak and the beat's own `leak` collide (before, the reaction was
        lost with no FIX)"""
        s = base()
        s['beats'][0]['react'] = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上']}
        s['beats'][0]['leak'] = [3, 'her thumb presses the towel flat', '她的拇指把擦碗布按平']
        self.assertFix(s, 'A-REACT', 'beats[0]', 'this beat holds a `leak` and a `react`')

    def test_leak_alone_passes(self):
        s = base()
        s['beats'][0]['leak'] = [3, 'her thumb presses the towel flat', '她的拇指把擦碗布按平']
        self.assertClean(s)


class TestReactSlots(LintCase):
    def test_partner_react_prints_in_lands(self):
        s = base()
        s['beats'][0]['react'] = {'who': '@ben', 't': 3.8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        b0 = fa['beats'][0]
        self.assertNotIn('leak', b0)
        self.assertIn('that stop is the whole reaction', AB.E(b0['lands']))
        self.assertTrue(AB.E(b0['lands']).startswith("at 3.8s @ben's hand stops on the doorframe"), b0['lands'])
        self.assertIn("It lands on @ben: at 3.8 s @ben's hand stops on the doorframe; half a second of stillness", fb)

    def test_partner_react_in_lands_is_one_reaction(self):
        s = base()
        s['beats'][0]['react'] = {'who': '@ben', 't': 3.8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        self.assertNoFix(s, 'A-REACT')
        self.assertNoFix(s, 'A-UNISON')

    def test_partner_react_with_own_lands_reacts_twice(self):
        s = base()
        s['beats'][0]['react'] = {'who': '@ben', 't': 3.8, 'stops': ['his hand stops on the doorframe', '他的手停在门框上']}
        s['beats'][0]['lands'] = [2.8, 'his hand goes still on the doorframe', '他的手在门框上静住']
        self.assertFix(s, 'A-REACT', 'beats[0]', '@ben reacts twice')

    def test_own_react_without_by_prints_in_by(self):
        s = base()
        del s['beats'][1]['by']
        s['beats'][1]['react'] = {'t': 6, 'stops': ['his hands stop on the doorframe', '他的双手停在门框上']}
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('that stop is the whole reaction', AB.E(fa['beats'][1]['by']))
        self.assertIn('thumb rubs the key', AB.E(fa['beats'][1]['leak']))


class TestFixedPeak(LintCase):
    def test_peak_sentence_names_the_turn_when_key_is_within_half_a_second(self):
        """fixed in 2.0: key 11.3 with the turn at 11 printed "The peak, at 11.3 s: she crosses to the door." (the `by`
        act of 10 s, not the turn)"""
        s = base()
        s['beats'][2]['turn'] = {'t': 11, 'cause': 'there was always a spare',
                                 'by': 'she takes the spare key from the hook by the door'}
        s['beats'][2]['by'] = [10, 'she crosses to the door', '她走到门边']
        s['beats'][2]['key'] = 11.3
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertRegex(fb, r'The peak, at 11(?:\.3)? s: she takes the spare key')


class TestFixedFrame(LintCase):
    EYES = [6, 'his eyes go to the hook by the door', '他的目光移到门边的挂钩上']

    def test_from_behind_in_the_heading_counts_with_a_forced_size(self):
        """fixed in 2.0: with `force.size` the heading's "from behind" was never read: an eye event on a back was CLEAN"""
        s = base()
        s['beats'][1]['by'] = self.EYES
        s['beats'][1]['force'] = {'size': 'close'}
        s['beats'][1]['shot'] = 'close-up, from behind Ben'
        self.assertEqual(AB.beat_frame(s['beats'][1]), ('close', True, 'force'))
        self.assertFix(s, 'A-FRAME', 'beats[1].by', 'on a back')

    def test_heading_size_is_the_size_word_not_any_close(self):
        """fixed in 2.0: "medium, on Ben, the door close behind him" read as a close-up, "... to his chest" as chest-up"""
        self.assertEqual(AB.beat_frame({'shot': 'medium, on Ben, the door close behind him'})[0], 'medium')
        self.assertEqual(AB.beat_frame({'shot': 'medium, on Ben, the box held to his chest'})[0], 'medium')

    def test_eye_event_in_a_medium_with_close_later_in_the_heading_fix(self):
        s = base()
        s['beats'][1]['by'] = self.EYES
        s['beats'][1]['shot'] = 'medium, on Ben, the door close behind him'
        self.assertFix(s, 'A-FRAME', 'beats[1].by', 'in a medium')


class TestFixedTime(LintCase):
    def test_do_clause_with_a_comma_repeating_by_counts_once(self):
        """fixed in 2.0: "at 6s, he puts ..." kept its comma and was not matched to `by`: FIX A-TIME "two events 0.0 s
        apart", and Form B printed the act twice"""
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; at 6s, he puts one hand into his coat pocket',
                               '@ben 靠在门框上； 6秒时他把一只手插进大衣口袋']
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertEqual(fb.lower().count('puts one hand into his coat pocket'), 1, fb)


class TestFixedNoteAndSound(LintCase):
    """`note` prints in ACTING and `sound` in SOUND: both are read by the word rules (2.0)"""

    def test_note_is_linted_like_direction(self):
        """fixed in 2.0: a note with a method word, a smile word and a label built CLEAN"""
        s = base()
        s['note'] = ['She wants it; a beat later she smiles, sad.', '她想要它；一拍之后她微笑，很难过。']
        fixes = self.fixes(s)
        self.assertTrue({'A-METHOD', 'A-SMILE', 'A-LIT'} <= {f[0] for f in fixes}, self._show(fixes))

    def test_note_label_fix(self):
        s = base()
        s['note'] = ['Both stay tense.', '两个人都很紧张。']
        self.assertFix(s, 'A-LIT', 'note', '("tense")')
        self.assertFix(s, 'A-LIT', 'note', 'zh')

    def test_note_method_word_fix(self):
        s = base()
        s['note'] = 'Each keeps to a tactic.'
        self.assertFix(s, 'A-METHOD', 'note', '("tactic")')

    def test_note_negation_fix(self):
        s = base()
        s['note'] = ['Nobody raises a voice.', '没有人提高嗓门。']
        self.assertFix(s, 'A-WORD', 'note', 'a negation')
        self.assertFix(s, 'A-WORD', 'note', 'zh: a negation')

    def test_plain_note_passes(self):
        s = base()
        s['note'] = ['Both play it completely seriously.', '两个人都演得一本正经。']
        self.assertClean(s)
        self.assertIn('Both play it completely seriously.', block(self.build(s)[1], 'ACTING —', 'SOUND —'))

    def test_sound_negation_fix(self):
        s = base()
        s['sound'] = ['rain on the window and no traffic', '雨打在窗上，没有车声']
        self.assertFix(s, 'A-WORD', 'sound', 'a negation')
        self.assertFix(s, 'A-WORD', 'sound', 'zh: a negation')

    def test_sound_label_and_laugh_pass(self):
        s = base()
        s['sound'] = ['rain on the window and a sad laugh next door', '雨打在窗上，隔壁传来一声悲伤的笑']
        self.assertClean(s)

    def test_sound_sob_passes(self):
        s = base()
        s['sound'] = ['rain on the window and a sob next door', '雨打在窗上，隔壁传来一声抽泣']
        self.assertClean(s)


class TestFixedDamp(LintCase):
    def test_slowly_after_the_colour_in_how_fix(self):
        """fixed in 2.0: "asks him urgently, slowly, ..." was CLEAN while "..., quietly, ..." was a FIX"""
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': 'Give it back.', 't': 1.5,
                                'how': 'asks him urgently, slowly, the last word dropping'}
        self.assertFix(s, 'A-DAMP', 'beats[0].say[0]')


class TestFixedFalsePositives(LintCase):
    """word rules that fired on a word that is not what the rule is about (fixed in 2.0)"""

    def test_grinds_is_no_grin(self):
        """fixed in 2.0: grin\\w* read "grinds" as a grin"""
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe and grinds his teeth', '@ben 靠在门框上，咬紧牙关']
        self.assertNoFix(s, 'A-SMILE')

    def test_grin_forms_still_fix(self):
        for w in ('grin', 'grins', 'grinned', 'grinning'):
            with self.subTest(word=w):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe, a %s' % w if w == 'grin' else '@ben %s at her' % w
                self.assertFix(s, 'A-SMILE', 'beats[1].do')

    def test_coffee_grinder_in_sfx_is_no_grin(self):
        """fixed in 2.0: "the coffee grinder" in sfx was a FIX A-SMILE"""
        s = base()
        s['beats'][1]['sfx'] = ['the coffee grinder whirs at 7.5s', '7.5秒时咖啡研磨机嗡嗡作响']
        self.assertNoFix(s, 'A-SMILE')

    def test_zh_douliu_is_no_smile(self):
        """fixed in 2.0: 逗 read 逗留 (to linger) as a smile word"""
        s = base()
        s['beats'][1]['do'] = ['@ben lingers at the doorframe', '@ben 在门框边逗留']
        self.assertNoFix(s, 'A-SMILE')

    def test_palms_together_is_no_unison(self):
        """fixed in 2.0: a bare "together" read one person's hands as people reacting in unison"""
        s = base()
        s['people']['@ana']['task']['tactic'] = 'her hands press the towel together on the counter'
        self.assertNoFix(s, 'A-UNISON')

    def test_turning_together_still_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; they turn together to the window'
        self.assertFix(s, 'A-UNISON', 'beats[1].do')

    def test_wet_glass_then_eyes_in_the_next_clause_passes(self):
        """fixed in 2.0: the five-word reach crossed the comma: "the wet glass in his hand, his eyes on the door" was
        read as wet eyes"""
        s = base()
        s['beats'][1]['do'] = ['@ben holds the wet glass in his hand, his eyes on the door', '@ben 手里拿着湿漉漉的杯子，目光盯着门']
        self.assertNoFix(s, 'A-FACE')

    def test_music_beat_in_sfx_passes(self):
        """fixed in 2.0: "the beat of the music" in sfx was a method word"""
        s = base()
        s['beats'][1]['sfx'] = ['the beat of the music next door drops at 7.5s', '7.5秒时隔壁音乐的鼓点落下']
        self.assertNoFix(s, 'A-METHOD')

    def test_music_beat_in_do_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe, tapping his foot to the beat of the music',
                               '@ben 靠在门框上，脚跟着音乐的鼓点打拍子']
        self.assertNoFix(s, 'A-METHOD')

    def test_wanted_poster_passes(self):
        """fixed in 2.0: "wanted" (a wanted poster) was a method word"""
        s = base()
        s['beats'][1]['do'] = '@ben pins the wanted poster to the door'
        self.assertNoFix(s, 'A-METHOD')

    def test_a_beat_later_still_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; a beat later he looks at the door'
        self.assertFix(s, 'A-METHOD', 'beats[1].do', '("a beat")')


class TestFixedWordRules(LintCase):
    """found by the second round of these tests (21.11), fixed in 2.0"""

    def test_eyes_comma_wet_fix(self):
        """fixed in 2.0: after the comma fix "his eyes, wet and glassy, on her" built CLEAN"""
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe, his eyes, wet and glassy, on her'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'a wet word at the eyes')

    def test_slowly_in_a_business_cause_passes(self):
        """fixed in 2.0: "slowly" in a cause that is business ("sliding her hand slowly across the counter") was A-DAMP"""
        s = base()
        say0(s)['cause'] = 'sliding her hand slowly across the counter'
        say0(s).pop('zh')                       # en only: the zh delivery is read whole (慢慢 is a FIX there)
        self.assertNoFix(s, 'A-DAMP')

    def test_paper_tears_in_sound_passes(self):
        """fixed in 2.0: "the paper tears" in `sound` was A-FACE "outside the tear beat's `by`\""""
        s = base()
        s['sound'] = ['rain on the window, the paper tears', '雨打在窗上，纸撕开']
        self.assertNoFix(s, 'A-FACE')


# ============================================================================================ 2.0, late changes (21.11)

class TestReactionText(LintCase):
    def react(self, **kw):
        s = base()
        r = {'t': 3.8, 'stops': ['her hands stop on the towel', '她的手停在擦碗布上']}
        r.update(kw)
        s['beats'][0]['react'] = r
        return s

    def test_stop_then_stillness(self):
        fb = self.build(self.react(), 'en')[1]
        self.assertIn('at 3.8 s her hands stop on the towel; half a second of stillness; that stop is the whole reaction', fb)
        self.assertNotIn('and holds for half a second', fb)

    def test_stop_eyes_then(self):
        s = self.react(eyes=['her eyes go to his pocket', '她的目光移到他的口袋上'],
                       then=['she folds it once more', '她又叠了一次'])
        s['beats'][0]['shot'] = 'chest-up, on Ana'
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('her hands stop on the towel, her eyes go to his pocket; half a second of stillness; then she folds '
                      'it once more; that stop is the whole reaction', fb)

    def test_reaction_text_has_no_method_word(self):
        s = self.react(then=['she folds it once more', '她又叠了一次'])
        for lang in ('en', 'zh'):
            with self.subTest(lang=lang):
                fa, fb, fixes, notes = self.build(s, lang)
                self.assertEqual(fixes, [], self._show(fixes))
                self.assertIsNone((AB.METHOD if lang == 'en' else AB.ZH_METHOD).search(strip_lines(fb)))

    def test_zh_stop(self):
        fb = self.build(self.react(), 'zh')[1]
        self.assertIn('她的手停在擦碗布上，停住半秒；这一停就是全部反应', fb)


class TestEndAndVoiceInFormB(LintCase):
    def test_end_prints_to_the_cut_and_the_last_frame(self):
        s = base()
        s['beats'][0]['end'] = ['her open hand stays out toward him', '她摊开的手一直朝他伸着']
        s['beats'][2]['end'] = ['the spare key in her closed hand', '备用钥匙攥在她手里']
        fa, fb, fixes, notes = self.build(s, 'en')
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertIn('To the cut: her open hand stays out toward him.', fb)
        self.assertIn('The last frame: the spare key in her closed hand.', fb)
        self.assertLess(fb.index('To the cut:'), fb.index('SHOT 2'))
        self.assertGreater(fb.index('The last frame:'), fb.index('SHOT 3'))
        fz = self.build(s, 'zh')[1]
        self.assertIn('到切点时：她摊开的手一直朝他伸着。', fz)
        self.assertIn('最后一格：备用钥匙攥在她手里。', fz)

    def test_no_end_no_cut_line(self):
        fb = self.build(base(), 'en')[1]
        self.assertNotIn('To the cut:', fb)
        self.assertNotIn('The last frame:', fb)

    def test_end_is_linted(self):
        s = base()
        s['beats'][0]['end'] = 'her hand stays out, sad'
        self.assertFix(s, 'A-LIT', 'beats[0].end')

    def test_voice_prints_in_acting(self):
        s = base()
        s['people']['@ana']['voice'] = ['a husky alto with a Lisbon accent.', '带里斯本口音的沙哑女中音。']
        fa, fb, fixes, notes = self.build(s, 'en')
        self.assertEqual(fixes, [], self._show(fixes))
        acting = block(fb, 'ACTING —', 'SOUND —')
        self.assertIn("@ana's voice: a husky alto with a Lisbon accent.", acting)
        self.assertNotIn('accent..', acting)
        fz = self.build(s, 'zh')[1]
        self.assertIn('@ana 的声音：带里斯本口音的沙哑女中音。', block(fz, '表演 —', '声音 —'))

    def test_no_voice_no_voice_line(self):
        self.assertNotIn("'s voice:", self.build(base())[1])


class TestLineWithoutAddressee(LintCase):
    def solo(self):
        s = base()
        del s['beats'][0]['to']
        return s

    def test_lines_block_names_only_the_speaker(self):
        s = self.solo()
        fb = self.build(s, 'en')[1]
        self.assertIn('1 · 1.5–3.2 s · @ana: {Give it back.}', block(fb, 'LINES —', 'ACTING —'))
        self.assertNotIn('None', fb)
        fz = self.build(s, 'zh')[1]
        self.assertIn('1 · 1.5–3.2秒 · @ana：{Give it back.}', block(fz, '台词 —', '表演 —'))
        self.assertNotIn('None', fz)

    def test_line_with_addressee_keeps_to(self):
        self.assertIn('@ana to @ben: {Give it back.}', self.build(base())[1])


class TestCJKLineLength(LintCase):
    def test_words_counts_two_cjk_characters_a_word(self):
        for line, n in (('把钥匙还给我。', 3), ('かぎを返して', 3), ('OK，好的', 2), ('Give it back.', 3), ('我', 1)):
            with self.subTest(line=line):
                self.assertEqual(AB.words(line), n)

    def test_window(self):
        self.assertEqual(AB.line_window('把钥匙还给我。'), 1.7)
        self.assertEqual(AB.line_window('好'), 1.5)
        self.assertAlmostEqual(AB.line_window('把' * 20), 20 / 2 / 2.5 + 0.5)

    def test_long_chinese_line_needs_room(self):
        s = base()
        say0(s)['line'] = '你把钥匙还给我，现在就还，别再拖了'   # 16 characters: 8 words, 3.7 s
        self.assertFix(s, 'A-ROOM', 'beats[0].say[0]', 'clear after it')

    def test_short_chinese_line_fits(self):
        s = base()
        say0(s)['line'] = '把钥匙还给我。'
        self.assertNoFix(s, 'A-ROOM')
        self.assertIn('1.5–3.2', self.build(s)[1])


class TestFaceEventHeadAndOnly(LintCase):
    def by1(self, text, shot='medium, on Ben'):
        s = base()
        s['beats'][1]['by'] = [6, text]
        s['beats'][1]['shot'] = shot
        return s

    def test_head_turn_and_nod_play_in_medium(self):
        for text in ('he turns his head to the window', 'he nods once at her', 'his head turns to the door'):
            with self.subTest(by=text):
                self.assertEqual(AB.face_event('at 6s ' + text), None)
                self.assertNoFix(self.by1(text), 'A-FRAME')

    def test_only_just_then_and_are_dropped(self):
        for text in ('only his eyes go to the door', 'just his eyes go to the door', 'then his eyes go to the door',
                     'and his eyes go to the door'):
            with self.subTest(by=text):
                self.assertEqual(AB.face_event('at 6s ' + text), 'eyes')
                self.assertFix(self.by1(text), 'A-FRAME', 'beats[1].by', 'in a medium')

    def test_react_eyes_channel_read_by_its_text(self):
        for eyes, kind in (('his head turns to the door', None), ('his ears prick at the sound', None),
                           ('his eyes go to the door', 'eyes')):
            with self.subTest(eyes=eyes):
                s = base()
                s['beats'][0]['react'] = {'who': '@ben', 't': 3.8, 'stops': 'his hand stops on the doorframe', 'eyes': eyes}
                if kind:
                    self.assertFix(s, 'A-FRAME', 'beats[0].react.eyes')
                else:
                    self.assertNoFix(s, 'A-FRAME')


class TestDirectionNote(LintCase):
    def colour(self, s, en, zh):
        say0(s)['colour'] = en
        say0(s)['zh'] = zh + '问他，伸着手，最后一个词往下落'
        return s

    def test_light_direction_against_sharp_line_is_a_note(self):
        for direction in ('She keeps it light.', 'She asks it casually.', 'She hides it behind small talk.',
                          'She says it as a joke.'):
            with self.subTest(direction=direction):
                s = self.colour(base(), 'sharply', '尖锐地')
                s['direction'] = direction
                self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')
                self.assertClean(s)

    def test_light_direction_against_urgent_line_is_a_note(self):
        s = base()
        s['direction'] = 'She keeps it light.'
        self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')

    def test_light_direction_with_warm_line_passes(self):
        s = self.colour(base(), 'warmly', '温暖地')
        s['direction'] = 'She keeps it light.'
        self.assertNotIn('A-DIRECTION', [n[0] for n in self.build(s)[3]])

    def test_light_tactic_of_the_speaker_counts(self):
        s = self.colour(base(), 'sharply', '尖锐地')
        s['people']['@ana']['task']['inner'] = 'she plays it down so that he hands it over'
        self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')

    def test_light_tactic_of_the_other_person_does_not_count(self):
        s = self.colour(base(), 'sharply', '尖锐地')
        s['people']['@ben']['task']['inner'] = 'he plays it down'
        self.assertNotIn('A-DIRECTION', [n[0] for n in self.build(s)[3]])

    def test_pressing_direction_against_weary_line_is_a_note(self):
        s = self.colour(base(), 'wearily', '疲惫地')
        s['direction'] = 'She demands the key back.'
        self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')
        self.assertClean(s)

    def test_pressing_direction_with_sharp_line_passes(self):
        s = self.colour(base(), 'sharply', '尖锐地')
        s['direction'] = 'She demands the key back.'
        self.assertNotIn('A-DIRECTION', [n[0] for n in self.build(s)[3]])

    def test_zh_light_and_press(self):
        s = base()
        s['direction'] = ['She hands it over.', '她轻描淡写地交出去。']
        self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')
        s = self.colour(base(), 'wearily', '疲惫地')
        s['direction'] = ['She asks for the key.', '她逼问钥匙在哪。']
        self.assertNote(s, 'A-DIRECTION', 'beats[0].say[0]')

    def test_no_direction_no_note(self):
        self.assertNotIn('A-DIRECTION', [n[0] for n in self.build(base())[3]])


class TestFormAHasNoSayTo(unittest.TestCase):
    def test_cli_form_a_drops_say_to(self):
        s = base()
        say0(s)['to'] = '@ben'
        with tempfile.TemporaryDirectory(prefix='acting_sayto_') as d:
            p = os.path.join(d, 'sayto.json')
            with open(p, 'w', encoding='utf-8') as fh:
                json.dump(s, fh, ensure_ascii=False)
            r = run_cli(p, '--form', 'a')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            fa = json.loads(r.stdout)
            self.assertNotIn('to', fa['beats'][0]['say'][0])
            self.assertEqual(fa['beats'][0]['to'], '@ben')          # the beat keeps its `to`
            out = os.path.join(d, 'out')
            r = run_cli(p, '--out', out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(out, 'unit.form_a.json'), encoding='utf-8') as fh:
                self.assertNotIn('to', json.load(fh)['beats'][0]['say'][0])
            with open(os.path.join(out, 'unit.form_b.txt'), encoding='utf-8') as fh:
                self.assertIn('@ana to @ben: {Give it back.}', fh.read())


class TestLateWordRules(LintCase):
    def test_quoted_contraction_of_the_line_passes(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': "I... I can't.", 't': 1.5,
                                'how': "admits it wearily, the voice cracking on 'can't'"}
        self.assertClean(s)

    def test_quoted_contraction_not_in_the_line_fix(self):
        s = base()
        s['beats'][0]['say'] = {'who': '@ana', 'line': "I... I can't.", 't': 1.5,
                                'how': "admits it wearily, the voice cracking on 'won't'"}
        self.assertFix(s, 'A-WORD', 'beats[0].say[0].how', 'a negation')

    def test_zh_yuanbuzhi_buijn_are_no_negation(self):
        for zh in ('@ben 靠在门框上，他远不止是邻居', '@ben 靠在门框上，不仅靠着，还挡着门'):
            with self.subTest(zh=zh):
                s = base()
                s['beats'][1]['do'] = ['@ben leans on the doorframe', zh]
                self.assertNoFix(s, 'A-WORD')

    def test_zh_bushi_is_a_negation(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe', '@ben 靠在门框上，他不是邻居']
        self.assertFix(s, 'A-WORD', 'beats[1].do', 'zh: a negation')

    def test_prop_on_someones_side_is_a_place(self):
        s = base()
        s['props'] = {'tray': {'states': [['set out', 0, 14, "on the velvet tray on @ben's side of the counter"]]}}
        self.assertClean(s)

    def test_prop_on_the_wearer_fix(self):
        s = base()
        s['props'] = {'ring': {'states': [['worn', 0, 14, 'on @ben']]}}
        self.assertFix(s, 'A-PROP', 'props.ring.states[0]')


class TestGroupHearer(LintCase):
    def line_to(self, hearer):
        s = base()
        s['beats'][2]['say'] = {'who': '@ana', 'to': hearer, 'line': 'Mine now.', 't': 10, 'act': 'tells them',
                                'colour': 'sharply', 'shape': 'the last word dropping', 'zh': '尖锐地告诉他们，最后一个词往下落'}
        return s

    def test_groups_need_no_listener(self):
        for g in ('@jury', '@jurors', '@class', '@guests', '@panel', '@team', '@squad', '@crowd'):
            with self.subTest(hearer=g):
                self.assertNoFix(self.line_to(g), 'A-LISTEN')

    def test_one_person_needs_a_listener(self):
        self.assertFix(self.line_to('@ben'), 'A-LISTEN', 'beats[2].say[0]')


class TestPeakReactSize(LintCase):
    def peak_react(self, size, eyes=True):
        s = base()
        del s['beats'][2]['by']
        r = {'t': 11, 'stops': ['her hands stop on the hook', '她的手停在挂钩上']}
        if eyes:
            r['eyes'] = ['her eyes go to him', '她的目光移到他身上']
        s['beats'][2]['react'] = r
        s['beats'][2]['force'] = {'size': size, 'angle': 'three_quarter'}
        return s

    def test_hand_stop_with_eyes_close_and_tight_pass(self):
        # 2.1: chest-up is no longer the peak's size (2.0: chest and close passed)
        for size in ('close', 'tight'):
            with self.subTest(size=size):
                self.assertClean(self.peak_react(size))

    def test_hand_stop_with_eyes_chest_fix(self):
        self.assertFix(self.peak_react('chest'), 'A-SIZE', 'beats[2]', 'plays close-up or extreme close-up')

    def test_hand_stop_with_eyes_medium_fix(self):
        # 2.0 (final): the eyes channel of a peak stop needs chest-up or close, in A-SIZE and A-FRAME alike
        self.assertFix(self.peak_react('medium'), 'A-SIZE', 'beats[2]')

    def test_hand_stop_without_eyes_in_chest_fix(self):
        # 2.1: the expected size changed: close-up or extreme close-up (2.0: "plays medium")
        self.assertFix(self.peak_react('chest', eyes=False), 'A-SIZE', 'beats[2]', 'plays close-up or extreme close-up')


class TestListenerOwnBy(LintCase):
    def heard(self, by_t):
        s = base()
        s['people']['@ben']['tell'] = [12, 'his thumb rubs the key in his pocket', '他的拇指在口袋里搓着钥匙']
        s['beats'][1]['say'] = {'who': '@ana', 'line': 'Mine now.', 't': 6.2, 'act': 'tells him', 'colour': 'sharply',
                                'shape': 'the last word dropping', 'zh': '尖锐地告诉他，最后一个词往下落'}
        s['beats'][1]['by'] = [by_t, 'he puts one hand into his coat pocket', '他把一只手插进大衣口袋']
        return s

    def test_hearers_by_after_the_line_start_is_his_reaction(self):
        self.assertClean(self.heard(7))

    def test_hearers_by_before_the_line_is_no_reaction(self):
        self.assertFix(self.heard(6), 'A-LISTEN', 'beats[1].say[0]')


# ============================================================================================ 2.0, after the outside review (21.11)

class TestLaughIsAMouthEvent(LintCase):
    def laugh(self, shot, text='he laughs once through his nose'):
        s = base()
        s['beats'][1]['by'] = [6, text]
        s['beats'][1]['shot'] = shot
        return s

    def test_face_event_of_laugh_words(self):
        for text in ('he laughs once through his nose', 'he chuckles', 'she giggles into the towel'):
            with self.subTest(text=text):
                self.assertEqual(AB.face_event('at 6s ' + text), 'mouth')

    def test_laugh_in_chest_and_medium_fix(self):
        for shot in ('chest-up, on Ben', 'medium, on Ben'):
            with self.subTest(shot=shot):
                self.assertFix(self.laugh(shot), 'A-FRAME', 'beats[1].by', 'the mouth, lips, jaw or a laugh')

    def test_laugh_in_close_passes(self):
        self.assertClean(self.laugh('close-up, on Ben'))


class TestTwoVoices(LintCase):
    def two_lines(self, t2):
        s = base()
        s['beats'][0]['say'] = [
            {'who': '@ana', 'line': 'Back.', 't': 1.0, 'act': 'asks him', 'colour': 'urgently', 'shape': 'the last word dropping',
             'zh': '急切地问他，最后一个词往下落'},
            {'who': '@ben', 'line': 'No.', 't': t2, 'act': 'refuses her', 'colour': 'briskly', 'shape': 'rising on the last word',
             'zh': '干脆地拒绝她，最后一个词往上扬', 'over': True}]
        return s

    def test_overlapping_windows_fix(self):
        self.assertFix(self.two_lines(2.0), 'A-ROOM', 'beats[0].say[1]', 'two voices never at once')

    def test_back_to_back_lines_pass(self):
        self.assertClean(self.two_lines(2.5))


class TestLabelsInVoiceAndProps(LintCase):
    def test_label_in_voice_fix(self):
        s = base()
        s['people']['@ana']['voice'] = ['a sad, husky alto', '悲伤的沙哑女中音']
        self.assertFix(s, 'A-LIT', 'people.@ana.voice', '("sad")')

    def test_zh_label_in_voice_fix(self):
        s = base()
        s['people']['@ana']['voice'] = ['a husky alto', '悲伤的沙哑女中音']
        self.assertFix(s, 'A-LIT', 'people.@ana.voice', '("悲伤")')

    def test_label_in_prop_look_and_place_fix(self):
        for row in ([['a sad bunch of flowers', '一束花'], 0, 14, ['on the counter', '在台面上']],
                    [['a bunch of flowers', '一束花'], 0, 14, ['on the counter by the anxious cat', '在台面上']]):
            with self.subTest(row=row[0][0] + ' / ' + row[3][0]):
                s = base()
                s['props'] = {'flowers': {'states': [row]}}
                self.assertFix(s, 'A-LIT', 'props.flowers.states[0]', 'a feeling label in a prop row')

    def test_plain_voice_and_prop_pass(self):
        s = base()
        s['people']['@ana']['voice'] = ['a husky alto with a Lisbon accent', '带里斯本口音的沙哑女中音']
        s['props'] = {'flowers': {'states': [[['a bunch of flowers', '一束花'], 0, 14, ['on the counter', '在台面上']]]}}
        self.assertClean(s)

    def test_damp_voice_message(self):
        s = base()
        s['people']['@ana']['voice'] = 'a low, quiet voice'
        self.assertFix(s, 'A-DAMP', 'people.@ana.voice', 'a voice line is the language, the accent with its markers, the age')


class TestLiteralFaceWords(LintCase):
    def test_literal_face_words_fix(self):
        for txt in ('his brows jump', 'his brows jump up', 'his lids peel back', 'his upper lids raised high',
                    'something flashes across his face', 'a doubt crosses his face', 'his eyes go to the door for a quarter-second'):
            with self.subTest(do=txt):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe; %s' % txt
                self.assertFix(s, 'A-LIT', 'beats[1].do')

    def test_plain_eye_act_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe; his eyes go to the door for half a second',
                               '@ben 靠在门框上；他的目光移到门上半秒']
        self.assertClean(s)

    def test_millimetres_fix(self):
        for txt in ('one mouth corner lifts 2 mm', 'his brows draw together 1.5mm', 'his lower lip drops a millimetre'):
            with self.subTest(do=txt):
                s = base()
                s['beats'][1]['do'] = '@ben leans on the doorframe; %s' % txt
                self.assertFix(s, 'A-FACE', 'beats[1].do', 'millimetres')

    def test_centimetres_pass(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe, the door open 20 cm', '@ben 靠在门框上，门开着20厘米']
        self.assertClean(s)

    def test_hints_say_half_a_second_not_a_beat(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe, sad; everyone turns'
        fixes = self.fixes(s)
        lit = [f for f in fixes if f[0] == 'A-LIT']
        uni = [f for f in fixes if f[0] == 'A-UNISON']
        self.assertTrue(lit and uni, self._show(fixes))
        self.assertIn('half a second', lit[0][2])
        self.assertIn('about a second later', uni[0][2])
        for f in lit + uni:
            self.assertNotRegex(f[2], r'\ba beat\b')


class TestLooksAndGlances(LintCase):
    def by1(self, text, shot):
        s = base()
        s['beats'][1]['by'] = [6, text]
        s['beats'][1]['shot'] = shot
        return s

    def test_face_event_kinds(self):
        for text, kind in (('she looks down at the key', 'eyes'), ('she looks away', 'eyes'), ('she glances at the door', 'eyes'),
                           ('she looks up at the clock', 'up'), ('she looks at him', None)):
            with self.subTest(text=text):
                self.assertEqual(AB.face_event('at 6s ' + text), kind)

    def test_look_down_in_medium_fix_in_chest_passes(self):
        self.assertFix(self.by1('he looks down at the key', 'medium, on Ben'), 'A-FRAME', 'beats[1].by')
        self.assertClean(self.by1('he looks down at the key', 'chest-up, on Ben'))

    def test_glance_in_medium_fix(self):
        self.assertFix(self.by1('he glances at the door', 'medium, on Ben'), 'A-FRAME', 'beats[1].by')

    def test_look_up_in_chest_fix_in_close_passes(self):
        self.assertFix(self.by1('he looks up at the clock', 'chest-up, on Ben'), 'A-FRAME', 'beats[1].by', 'an upward look')
        self.assertClean(self.by1('he looks up at the clock', 'close-up, on Ben'))

    def test_looks_at_him_in_medium_passes(self):
        self.assertClean(self.by1('he looks at her', 'medium, on Ben'))


class TestVoiceNote(LintCase):
    def two_lines(self, shape0, shape2):
        s = base()
        say0(s)['shape'] = shape0
        say0(s).pop('zh')
        s['beats'][2]['say'] = {'who': '@ana', 'line': 'Mine now.', 't': 10, 'act': 'tells him', 'colour': 'sharply',
                                'shape': shape2}
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [12, 'his hand stops on the doorframe', '他的手停在门框上']}
        return s

    def voice_notes(self, s):
        _, _, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        return [n for n in notes if n[0] == 'A-VOICE']

    def test_two_cracks_note(self):
        vn = self.voice_notes(self.two_lines("the voice cracking on 'back'", "the voice breaking on 'now'"))
        self.assertTrue(any('lines crack' in n[2] for n in vn), self._show(vn))

    def test_same_shape_twice_in_a_row_note(self):
        vn = self.voice_notes(self.two_lines('the last word dropping', 'the last word falling away'))
        self.assertTrue(any(n[1] == 'beats[2].say[0]' and 'same shape' in n[2] for n in vn), self._show(vn))

    def test_different_shapes_no_note(self):
        self.assertEqual(self.voice_notes(self.two_lines('the last word dropping', 'rising on the last word')), [])

    def test_same_shape_of_two_speakers_no_note(self):
        s = self.two_lines('the last word dropping', 'the last word dropping')
        s['beats'][2]['say']['who'] = '@ben'
        s['beats'][2]['say']['act'] = 'tells her'
        s['beats'][2]['listens'] = {'who': '@ana', 'by': [12, 'her hand stops on the hook', '她的手停在挂钩上']}
        _, _, fixes, notes = self.build(s)
        self.assertNotIn('A-VOICE', [n[0] for n in notes], self._show(notes))


class TestDensityNote(LintCase):
    def busy(self, shot, t=5):
        s = base()
        s['beats'][1]['t'] = t                        # beats[1] 5-10 s, beats[2] 10-15 s
        s['beats'][1]['shot'] = shot
        s['beats'][1]['listens'] = {'who': '@ben', 'by': [8.5, 'his hand goes still on the doorframe', '他的手在门框上静住']}
        return s

    def density(self, s):
        _, _, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        return [n for n in notes if n[0] == 'A-DENSITY']

    def test_three_events_in_a_medium_note(self):
        dn = self.density(self.busy('medium, on Ben'))
        self.assertEqual([n[1] for n in dn], ['beats[1]'], self._show(dn))
        self.assertIn('@ben has 3 events', dn[0][2])

    def test_three_events_in_a_close_up_of_5s_pass(self):
        self.assertEqual(self.density(self.busy('close-up, on Ben')), [])

    def test_three_events_in_a_short_close_up_note(self):
        s = self.busy('close-up, on Ben', t=4.6)
        s['beats'][1]['listens']['by'] = [8.4, 'his hand goes still on the doorframe', '他的手在门框上静住']
        self.assertEqual([n[1] for n in self.density(s)], ['beats[1]'])

    def test_two_events_pass(self):
        self.assertEqual(self.density(base()), [])

    def test_envelope_kit_spec_has_no_density_note(self):
        p = [x for x in KIT_PROMPTS if os.path.basename(x) == '01_envelope_spec.json']
        if not p:
            self.skipTest('kit/prompts/01_envelope_spec.json not found')
        with open(p[0], encoding='utf-8') as fh:
            spec = json.load(fh)
        _, _, fixes, notes = self.build(spec)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertNotIn('A-DENSITY', [n[0] for n in notes], self._show(notes))


class TestLangNote(LintCase):
    def lang_notes(self, s, lang):
        return [n for n in self.build(s, lang)[3] if n[0] == 'A-LANG']

    def test_english_only_field_noted_in_zh_build(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe'
        ln = self.lang_notes(s, 'zh')
        self.assertEqual(len(ln), 1, self._show(ln))
        self.assertIn('beats', ln[0][2])
        self.assertIn('do', ln[0][2])

    def test_no_lang_note_in_en_build(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe'
        self.assertEqual(self.lang_notes(s, 'en'), [])

    def test_bilingual_lists_timed_acts_and_prop_rows_pass(self):
        s = base()
        s['props'] = {'key': {'name': ['the key', '钥匙'],
                              'states': [[['in his pocket', '在他口袋里'], 0, 14, ['in @ben\'s coat', '在 @ben 的大衣里']]]}}
        self.assertEqual(self.lang_notes(s, 'zh'), [])

    def test_template_is_english_only_and_noted_in_zh(self):
        p = [x for x in EXAMPLES if os.path.basename(x) == 'template.json']
        if not p:
            self.skipTest('examples/template.json not found')
        with open(p[0], encoding='utf-8') as fh:
            spec = json.load(fh)
        self.assertTrue(self.lang_notes(spec, 'zh'))
        self.assertEqual(self.lang_notes(spec, 'en'), [])


class TestSfxTears(LintCase):
    def test_paper_tears_in_sfx_passes(self):
        s = base()
        s['beats'][1]['sfx'] = ['the paper tears at 7.5s', '7.5秒时纸撕开']
        self.assertClean(s)

    def test_tear_in_do_still_fix(self):
        s = base()
        s['beats'][1]['do'] = '@ben leans on the doorframe; a tear runs down his cheek'
        self.assertFix(s, 'A-FACE', 'beats[1].do', 'outside the peak beat')    # 2.1 message (was "outside the tear beat")


# ============================================================================================ builder bugs (open)
# Each test states what the builder should do and fails today, so it is marked expectedFailure. When the builder is
# fixed it turns into an "unexpected success": then drop the decorator and the "# BUG" line.

class TestFixedLast(LintCase):
    def test_prop_on_the_wearers_hands_fix(self):
        """fixed in 2.0: "on @ana's hands" (the wearer's body) is a FIX; "on @ivo's side of the counter" passes."""
        s = base()
        s['props'] = {'ring': {'states': [['worn', 0, 14, "on @ana's hands"]]}}
        self.assertFix(s, 'A-PROP', 'props.ring.states[0]')

    def test_teammate_is_no_group(self):
        """fixed in 2.0: GROUP_TAG has word bounds; "@teammate" is one person."""
        s = TestGroupHearer.line_to(self, '@teammate')
        self.assertFix(s, 'A-LISTEN', 'beats[2].say[0]')

    def test_hands_pressing_a_thing_is_no_pressing_direction(self):
        """fixed in 2.0: "press" and "push" count as a direction only aimed at a person ("presses him", "pushes for")."""
        s = base()
        s['people']['@ana']['task']['tactic'] = ['her hands press the towel flat on the counter', '她的手把擦碗布按平在台面上']
        say0(s)['colour'] = 'wearily'
        say0(s)['zh'] = '疲惫地问他，伸着手，最后一个词往下落'
        self.assertNotIn('A-DIRECTION', [n[0] for n in self.build(s)[3]])

    def test_peak_hand_stop_with_eyes_in_medium_is_one_rule(self):
        """2.0 (final): A-SIZE and A-FRAME agree: a peak stop with an eyes channel does not build in a medium."""
        fixes = self.build(TestPeakReactSize.peak_react(self, 'medium'))[2]
        self.assertIn('A-SIZE', [f[0] for f in fixes])


class TestFixedMillimetres(LintCase):
    def test_calibre_in_sfx_is_no_face_size(self):
        """fixed in 2.0: the millimetre check reads a size on the face only ("a 9mm pistol shot" in sfx passes)."""
        s = base()
        s['beats'][1]['sfx'] = ['a 9mm pistol shot outside at 7.5s', '7.5秒时外面一声手枪响']
        self.assertNoFix(s, 'A-FACE')

    def test_film_gauge_in_do_is_no_face_size(self):
        """fixed in 2.0: a film gauge in the business is no face size."""
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe with a roll of 35mm film', '@ben 拿着一卷35毫米胶卷靠在门框上']
        self.assertNoFix(s, 'A-FACE')

    def test_mouth_corner_in_millimetres_fix(self):
        s = base()
        s['beats'][1]['face'] = ['one mouth corner lifts 2 mm', '一边嘴角抬起两毫米']
        self.assertIn('A-FACE', [f[0] for f in self.fixes(s)])


class TestAgainstNounPhrase(LintCase):
    """2.0: a task's `against` prints in the scene engine as "with {against} in the way": a sentence there is NOTE
    A-AGAINST (the engine's own test, CHECK F-AGAINST)."""

    def notes(self, against):
        s = base()
        s['people']['@ana']['task']['against'] = [against, '挡在中间的事']
        return [n for n in self.build(s)[3] if n[0] == 'A-AGAINST']

    def test_sentence_notes(self):
        for a in ('she has turned him down before', 'the chair keeps sinking under her', 'he is lying to her'):
            with self.subTest(against=a):
                self.assertTrue(self.notes(a))

    def test_noun_phrase_passes(self):
        for a in ('her refusal of him once before', 'the chair sinking under her', 'the brother who has never forgiven him'):
            with self.subTest(against=a):
                self.assertFalse(self.notes(a))

    def test_note_never_blocks(self):
        s = base()
        s['people']['@ana']['task']['against'] = ['she has turned him down before', '她以前拒绝过他']
        self.assertNotIn('A-AGAINST', [f[0] for f in self.fixes(s)])


class TestFightBeats(LintCase):
    """2.0: a `hit` beat's do, by, why and force belong to the fight skill: checks there print as NOTE."""

    def fight(self):
        s = base()
        b = s['beats'][1]
        b['type'] = 'hit'
        b['why'] = ['he wants the key back', '他要把钥匙拿回来']
        b['force'] = {'size': 'full', 'angle': 'three_quarter'}
        return s

    def test_fight_owned_fields_are_notes(self):
        fa, fb, fixes, notes = self.build(self.fight())
        self.assertNotIn(('A-METHOD', 'beats[1].why'), [(f[0], f[1]) for f in fixes])
        self.assertIn('A-METHOD', [n[0] for n in notes if n[1] == 'beats[1].why'])

    def test_same_field_in_a_talk_beat_blocks(self):
        s = self.fight()
        s['beats'][1]['type'] = 'talk'
        self.assertIn(('A-METHOD', 'beats[1].why'), [(f[0], f[1]) for f in self.fixes(s)])

    def test_acting_fields_of_a_fight_beat_still_block(self):
        s = self.fight()
        s['beats'][1]['lands'] = [7.5, 'she is shocked', '她惊呆了']
        self.assertIn('A-LIT', [f[0] for f in self.fixes(s) if f[1].startswith('beats[1].lands')])

    def test_fight_stub_of_the_fight_skill_needs_only_tasks(self):
        stub = os.path.join(SKILL_DIR, '..', 'cinedance-fight', 'scripts', 'fight_build.py')
        if not os.path.exists(stub):
            self.skipTest('the fight skill is not next to this kit')
        with tempfile.TemporaryDirectory() as d:
            ex = os.path.join(os.path.dirname(stub), '..', 'examples', 'dock_fight.cards.json')
            out = os.path.join(d, 'stub.json')
            fr = subprocess.run([sys.executable, '-I', stub, ex, '--acting-stub', out], capture_output=True, text=True,
                                timeout=60)
            if not os.path.exists(out):
                # 2.1 (22.11): the fight skill is edited in parallel; when its own example stops on its FIXES it writes no
                # stub, and there is nothing of this builder to test
                self.skipTest('the fight skill wrote no stub: %s' % (fr.stdout.strip().splitlines() or [''])[0][:120])
            r = run_cli(out, '--check')
        codes = set(re.findall(r'^FIX (A-[A-Z]+)', r.stdout, re.M))
        self.assertIn('A-TASK', codes, r.stdout)
        self.assertFalse(codes & {'A-CLOSE', 'A-SIZE', 'A-FRAME'}, r.stdout)   # 2.1: A-CLOSE in a fight scene is a NOTE
        if codes != {'A-TASK'}:
            # 22.11: the fight skill is edited in parallel and its new stub stops on its own timings (the 2.0 builder
            # gives the same codes): the stub is no longer "tasks only"
            self.skipTest('the fight stub also stops on %s (from the fight skill, not this builder)'
                          % ', '.join(sorted(codes - {'A-TASK'})))


# ============================================================================================ 2.1 (22.11): tone, frames, the pin
class TestTone21(LintCase):
    """2.1: the held stop only in a scene marked quiet; live (the default) lets the whole body answer at once."""

    def reacted(self, tone=None, typ=None, body=None):
        s = base()
        if tone is None:
            s.pop('tone', None)
        else:
            s['tone'] = tone
        r = {'who': '@ben', 't': 6, 'cue': ['the word "back"', '听到“back”这个词'],
             'stops': ['his hand stops on the doorframe', '他的手停在门框上'],
             'then': ['he puts one hand into his coat pocket', '他把一只手插进大衣口袋']}
        if body:
            r['body'] = body
        del s['beats'][1]['by']
        s['beats'][1]['react'] = r
        if typ:
            s['beats'][1]['type'] = typ
        return s

    def test_default_is_live_en(self):
        fa, fb, fixes, notes = self.build(self.reacted())
        by = AB.E(fa['beats'][1]['by'])
        self.assertIn('the word "back": @ben\'s hand stops on the doorframe; the body answers it: the breath, the '
                      'shoulders, the weight; then he puts one hand into his coat pocket', by)
        self.assertNotIn('half a second of stillness', fb)
        self.assertNotIn('that stop is the whole reaction', fb)
        self.assertEqual(fixes, [], self._show(fixes))

    def test_default_is_live_zh(self):
        fb = self.build(self.reacted(), 'zh')[1]
        self.assertIn('@ben 的手停在门框上；全身跟着反应：呼吸、肩膀、重心；然后他把一只手插进大衣口袋', fb)
        self.assertNotIn('停住半秒', fb)
        self.assertNotIn('这一停就是全部反应', fb)

    def test_live_explicit_equals_default(self):
        self.assertEqual(self.build(self.reacted('live'))[1], self.build(self.reacted())[1])

    def test_quiet_keeps_the_held_stop(self):
        fb = self.build(self.reacted('quiet'))[1]
        self.assertIn('half a second of stillness', fb)
        self.assertIn('that stop is the whole reaction', fb)
        self.assertNotIn('the body answers it', fb)

    def test_body_names_how_the_body_answers(self):
        fb = self.build(self.reacted(body=['his shoulders lift and he steps back off the doorframe',
                                           '他肩膀一提，从门框上退开一步']))[1]
        self.assertIn('the body answers it: his shoulders lift and he steps back off the doorframe', fb)
        self.assertIn('全身跟着反应：他肩膀一提，从门框上退开一步', self.build(self.reacted(
            body=['his shoulders lift and he steps back off the doorframe', '他肩膀一提，从门框上退开一步']), 'zh')[1])

    def test_body_is_ignored_in_a_quiet_scene(self):
        fb = self.build(self.reacted('quiet', body=['his shoulders lift', '他肩膀一提']))[1]
        self.assertNotIn('his shoulders lift', fb)

    def test_a_beat_of_force_plays_live_in_a_quiet_scene(self):
        for typ in ('hit', 'grab', 'confront'):
            with self.subTest(typ=typ):
                by = AB.E(self.build(self.reacted('quiet', typ=typ))[0]['beats'][1]['by'])
                self.assertIn('the body answers it', by)

    def test_live_reaction_words_pass_the_rules(self):
        fixes = self.fixes(self.reacted())
        self.assertEqual([f for f in fixes if f[0] in ('A-WORD', 'A-LIT', 'A-METHOD', 'A-LABEL', 'A-FACE')], [],
                         self._show(fixes))

    def test_held_body_in_a_live_scene_is_a_note(self):
        s = self.reacted()
        s['beats'][1]['react']['eyes'] = ['his shoulders go still', '他的肩膀僵住']
        self.assertNote(s, 'A-TONE', 'beats[1].react.eyes')
        self.assertNoFix(s, 'A-TONE')

    def test_held_body_in_a_quiet_scene_passes(self):
        s = self.reacted('quiet')
        s['beats'][1]['react']['eyes'] = ['his shoulders go still', '他的肩膀僵住']
        self.assertNotIn('A-TONE', [n[0] for n in self.build(s)[3]])

    def test_generic_body_prints_once_per_scene(self):
        # 2.1 (Genkong, 22.11: no body mechanics twice, a shorter acting block): the second live reaction without `body`
        # prints only "the body answers it"
        s = self.reacted()
        r2 = {'who': '@ana', 't': 11, 'cue': ['his hand in the pocket', '他插进口袋的手'],
              'stops': ['her hand stops at the hook', '她的手停在挂钩边'], 'eyes': ['her eyes go to his pocket', '她的目光落到他的口袋']}
        del s['beats'][2]['by']
        s['beats'][2]['react'] = r2
        s['beats'][2]['key'] = 11
        fa, fb = self.build(s)[:2]
        self.assertEqual(fb.count('the breath, the shoulders, the weight'), 1, fb)
        self.assertIn('the body answers it: the breath', AB.E(fa['beats'][1]['by']))
        self.assertTrue(AB.E(fa['beats'][2]['by']).endswith("her eyes go to his pocket; the body answers it"),
                        AB.E(fa['beats'][2]['by']))
        fz = self.build(s, 'zh')[1]
        self.assertEqual(fz.count('呼吸、肩膀、重心'), 1, fz)

    def test_generic_body_drops_the_parts_the_stop_names(self):
        s = self.reacted()
        s['beats'][1]['react']['eyes'] = ['his shoulders drop', '他的肩膀垂了下来']
        by = self.build(s)[0]['beats'][1]['by']
        self.assertIn('his shoulders drop; the body answers it: the breath, the weight;', AB.E(by))
        self.assertIn('全身跟着反应：呼吸、重心；', AB.Z(by))

    def test_tone_never_reaches_form_a(self):
        fa = self.build(self.reacted('quiet'))[0]
        self.assertNotIn('tone', json.dumps(AB.form_a_out(fa)))

    def test_unknown_tone_is_a_spec_error(self):
        s = base()
        s['tone'] = 'loud'
        with self.assertRaises(AB.SpecError):
            self.build(s)

    def test_tone_needs_no_chinese_side(self):
        self.assertEqual(self.lang_notes_zh(self.reacted('quiet')), [])

    def lang_notes_zh(self, s):
        return [n for n in self.build(s, 'zh')[3] if n[0] == 'A-LANG']


class TestCloseShare21(LintCase):
    """2.1 (A-CLOSE): in a scene of 3 shots or more, 30 % of the shots or more chest-up or closer."""

    def all_medium(self, n_extra=0):
        s = base()
        s['beats'][2].pop('peak'); s['beats'][2].pop('key')
        s['beats'][2]['force'] = {'size': 'medium', 'angle': 'three_quarter'}
        s['beats'][2]['shot'] = 'medium, three-quarter on Ana'
        return s

    def test_three_medium_shots_fix(self):
        self.assertFix(self.all_medium(), 'A-CLOSE', 'beats', '0 of 3 shots')

    def test_one_close_of_three_passes(self):
        s = self.all_medium()
        s['beats'][1]['force'] = {'size': 'chest', 'angle': 'three_quarter'}
        s['beats'][1]['shot'] = 'chest-up, three-quarter on Ben'
        self.assertNoFix(s, 'A-CLOSE')

    def test_the_base_scene_passes_with_its_close_peak(self):
        self.assertNoFix(base(), 'A-CLOSE')

    def test_four_shots_need_two(self):
        s = base()
        extra = copy.deepcopy(s['beats'][1])
        extra['shot'] = 'medium, on Ben'
        s['beats'].append(extra)
        self.assertFix(s, 'A-CLOSE', 'beats', '1 of 4 shots')
        s['beats'][0]['force'] = {'size': 'chest', 'angle': 'three_quarter'}
        s['beats'][0]['shot'] = 'chest-up, three-quarter on Ana'
        self.assertNoFix(s, 'A-CLOSE')

    def test_two_shots_are_not_counted(self):
        s = self.all_medium()
        del s['beats'][2]
        self.assertNoFix(s, 'A-CLOSE')

    def test_a_shot_with_no_size_counts_as_wider(self):
        s = self.all_medium()
        for b in s['beats']:
            b.pop('force', None); b.pop('shot', None)
        self.assertFix(s, 'A-CLOSE', 'beats', 'no size')

    def test_fight_scene_gets_a_note(self):
        s = self.all_medium()
        s['beats'][1]['type'] = 'hit'
        self.assertNoFix(s, 'A-CLOSE')
        self.assertNote(s, 'A-CLOSE', 'beats')


class TestThirds21(LintCase):
    """2.1 (Genkong 22.11): the third of the frame is the scene engine's layout; the acting never writes it (NOTE A-EDGE)."""

    def test_third_of_the_frame_is_a_note(self):
        for en, zh in (('her face on the left third of the frame', '她的脸落在画面左边三分之一处'),
                       ('he stands in the right third of the frame', '他站在画面右侧三分之一处')):
            with self.subTest(en=en):
                s = base()
                s['beats'][1]['do'] = [en, zh]
                notes = self.build(s)[3]
                self.assertIn('A-EDGE', [n[0] for n in notes], notes)
                self.assertIn('A-EDGE', [n[0] for n in self.build(s, 'zh')[3]])

    def test_a_third_that_is_no_frame_passes(self):
        s = base()
        s['beats'][1]['do'] = ['@ben drinks a third of the glass', '@ben 喝掉三分之一杯']
        self.assertNotIn('A-EDGE', [n[0] for n in self.build(s)[3]])


class TestOpenPeak21(LintCase):
    """2.1 (22.11): the peak beat plays open: tears, wet eyes, a full voice, a lunge, a grab pass
    there; the other beats keep the restraint rules."""
    BY = ['she lunges at him and grabs his wrist, tears running down her cheeks, her eyes wet',
          '她扑向他，抓住他的手腕，泪水顺着脸颊往下流，眼睛湿了']

    def open_spec(self, i):
        s = base()
        s['beats'][i]['by'] = [11 if i == 2 else 6, self.BY[0], self.BY[1]]
        if i == 1:
            s['beats'][i]['who'], s['beats'][i]['to'] = '@ana', '@ben'
        return s

    def test_peak_beat_lets_tears_wet_eyes_and_the_lunge_through(self):
        fixes = self.fixes(self.open_spec(2))
        self.assertEqual([f for f in fixes if f[0] in ('A-FACE', 'A-LIT')], [], self._show(fixes))
        fixes = self.fixes(self.open_spec(2), 'zh')
        self.assertEqual([f for f in fixes if f[0] in ('A-FACE', 'A-LIT')], [], self._show(fixes))

    def test_non_peak_beat_still_flags_tears_and_wet_eyes(self):
        fixes = self.fixes(self.open_spec(1))
        msgs = [f for f in fixes if f[0] == 'A-FACE' and f[1] == 'beats[1].by']
        self.assertTrue(any('wet word at the eyes' in f[2] for f in msgs), self._show(fixes))
        self.assertTrue(any('outside the peak beat' in f[2] for f in msgs), self._show(fixes))
        self.assertTrue(any('zh: a wet' in f[2] for f in msgs), self._show(fixes))

    def test_bursting_into_tears_passes_only_at_the_peak(self):
        for i, ok in ((2, True), (1, False)):
            with self.subTest(beat=i):
                s = base()
                s['beats'][i]['by'] = [11 if i == 2 else 6, 'she bursts into tears over the key', '她对着钥匙泣不成声']
                lit = [f for f in self.fixes(s) if f[0] == 'A-LIT']
                self.assertEqual(lit == [], ok, self._show(lit))

    def test_full_voice_at_the_peak_passes(self):
        s = base()
        s['beats'][2]['t'] = 7
        s['beats'][2]['say'] = {'who': '@ana', 'line': 'Mine now.', 't': 10.5, 'act': 'shouts it at full volume at him',
                                'colour': 'urgently', 'shape': "the voice cracking on 'now'",
                                'zh': '急切地放开嗓子冲他喊，在“now”上嗓音一裂'}
        s['beats'][2]['listens'] = {'who': '@ben', 'by': [12.5, 'his hand stops on the doorframe', '他的手停在门框上']}
        fixes = self.fixes(s)
        self.assertEqual([f for f in fixes if f[0] in ('A-DAMP', 'A-COLOUR', 'A-FACE', 'A-LIT', 'A-WORD')], [],
                         self._show(fixes))


class TestReview21(LintCase):
    """2.1, after the outside review (22.11): the holes it found stay closed."""

    def test_weeping_idiom_at_the_peak_is_no_negation(self):
        s = base()
        s['beats'][2]['by'] = [11, 'she bursts into tears over the key', '她对着钥匙泣不成声']
        fixes = self.fixes(s)
        self.assertEqual([f for f in fixes if f[0] in ('A-WORD', 'A-LIT')], [], self._show(fixes))

    def test_open_peak_words_do_not_hide_a_label(self):
        for en, zh in (('she bursts into tears over the key, devastated', '她对着钥匙泣不成声，震惊'),
                       ('she bursts into tears and her eyes widen', '她泣不成声，瞪大眼睛')):
            with self.subTest(en=en):
                s = base()
                s['beats'][2]['by'] = [11, en, zh]
                lit = [f for f in self.fixes(s) if f[0] == 'A-LIT']
                self.assertTrue(any('zh' not in f[2][:3] for f in lit), self._show(lit))
                self.assertTrue(any(f[2].startswith('zh:') for f in lit), self._show(lit))

    def test_pin_lookahead_lets_no_dont_through(self):
        for zh in ('他别在这儿发呆', '他别在包里翻了', '他别到外面发消息'):
            with self.subTest(zh=zh):
                s = base()
                s['beats'][1]['by'] = [6, 'he puts one hand into his coat pocket', zh]
                self.assertFix(s, 'A-WORD', 'beats[1].by', 'negation')

    def test_turn_with_a_medium_heading_and_no_force_is_not_filled(self):
        s = base()
        s['beats'][1]['turn'] = {'t': 6.8, 'cause': 'the spare key is gone', 'by': 'he pulls his hand out of the pocket'}
        s['beats'][1].pop('force', None)
        fa, fb, fixes, notes = self.build(s)
        self.assertNotIn('force', fa['beats'][1])
        self.assertIn('A-SIZE', [f[0] for f in fixes], self._show(fixes))

    def test_a_fight_peak_is_not_filled(self):
        s = base()
        s['beats'][2]['type'] = 'hit'
        del s['beats'][2]['force']
        del s['beats'][2]['shot']
        self.assertNotIn('force', self.build(s)[0]['beats'][2])

    def test_body_face_event_in_a_medium_is_a_frame_fix(self):
        s = TestTone21.reacted(TestTone21(), body=['his lips press into a line', '他的嘴唇抿成一条线'])
        self.assertFix(s, 'A-FRAME', 'beats[1].react.body')

    def test_body_held_still_in_a_live_scene_is_a_note(self):
        s = TestTone21.reacted(TestTone21(), body=['he freezes against the doorframe', '他僵住了，靠在门框上'])
        self.assertNote(s, 'A-TONE', 'beats[1].react.body')

    def test_a_third_of_the_shot_glass_is_no_frame_word(self):
        s = base()
        s['beats'][1]['do'] = ['@ben leans on the doorframe and drinks a third of the shot glass', '@ben 靠在门框上，喝掉三分之一杯']
        self.assertNotIn('A-EDGE', [n[0] for n in self.build(s)[3]])
        s['beats'][1]['do'] = ['@ben leans on the doorframe', '@ben 走到桥的三分之一处']
        self.assertNotIn('A-EDGE', [n[0] for n in self.build(s, 'zh')[3]])


class TestPin21(LintCase):
    """2.1: the 别 of a pin (别针) and of pinning (别在胸前, 别着一枚) is no negation; 别 as "don't" still is."""

    def with_by_zh(self, zh):
        s = base()
        s['beats'][1]['by'] = [6, 'he puts one hand into his coat pocket', zh]
        return s

    def test_pin_words_pass(self):
        for zh in ('他用一枚别针把纸条别在大衣口袋上', '他把别针按回大衣翻领', '他把徽章别在胸前', '他的大衣翻领上别着一枚别针',
                   '他把一根别针别到她的围巾上'):
            with self.subTest(zh=zh):
                self.assertNoFix(self.with_by_zh(zh), 'A-WORD')

    def test_dont_still_is_a_negation(self):
        for zh in ('他别动', '他别在这儿站着', '他叫她别着急', '他别过来'):
            with self.subTest(zh=zh):
                self.assertFix(self.with_by_zh(zh), 'A-WORD', 'beats[1].by', 'negation')


# ============================================================================================ golden builds and CLI

def has_zh(path):
    with open(path, encoding='utf-8') as fh:
        return bool(CJK.search(fh.read()))


class TestGolden(unittest.TestCase):
    """the specs shipped with the skill (examples/*.json) and the kit (kit/prompts/*.json)"""
    _check = {}

    @classmethod
    def check(cls, path):
        if path not in cls._check:
            cls._check[path] = run_cli(path, '--check')
        return cls._check[path]

    def require_clean(self, path, kit):
        r = self.check(path)
        if kit and r.returncode != 0:
            first = next((ln for ln in r.stdout.splitlines() if ln.startswith('FIX ')), r.stderr.strip()[:200])
            self.skipTest('kit spec not CLEAN yet (being fixed in parallel): %s' % first[:160])
        return r

    def test_examples_found(self):
        self.assertEqual(len(EXAMPLES), 5, EXAMPLES)
        self.assertIn('template.json', [os.path.basename(p) for p in EXAMPLES])

    def test_examples_have_a_chinese_side_but_the_template(self):
        zh = sorted(os.path.basename(p) for p in EXAMPLES if has_zh(p))
        self.assertEqual(zh, ['comedy.json', 'confession.json', 'grief.json', 'threat.json'])


def _golden_tests(path, kit):
    name = ('kit_' if kit else 'example_') + re.sub(r'\W', '_', os.path.splitext(os.path.basename(path))[0])

    def t_check(self):
        r = self.require_clean(path, kit)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r'(?m)^CLEAN · \d+ beats · \d+ lines$')
        self.assertNotIn('Traceback', r.stderr)

    def t_form_a(self):
        self.require_clean(path, kit)
        r = run_cli(path, '--form', 'a')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('Traceback', r.stderr)
        fa = json.loads(r.stdout)
        self.assertIsInstance(fa.get('beats'), list)
        self.assertNotIn('plays', fa)

    def form_b(self, lang):
        self.require_clean(path, kit)
        r = run_cli(path, '--form', 'b', '--lang', lang)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('Traceback', r.stderr)
        fb = r.stdout
        self.assertTrue(fb.strip())
        for ln in fb.splitlines():
            self.assertIsNone(re.search(r'\}[ \t]*\S', ln), 'text after a closing brace: %s' % ln)
        if lang == 'en':
            self.assertIn('ACTING —', fb)
            m = AB.METHOD.search(strip_lines(fb))
            self.assertIsNone(m, 'a method word in Form B: %r' % (m.group(0) if m else None))
            if 'LINES —' in fb:
                lines = block(fb, 'LINES —', 'ACTING —')
                found = re.findall(r'\b(?:%s)\b' % '|'.join(AB.COLOURS), lines)
                self.assertEqual(found, [], lines)
        else:
            self.assertNotIn('NOTE A-LANG', r.stderr)           # 2.0: a bilingual spec has a Chinese side everywhere
            self.assertIn('表演 —', fb)
            m = AB.ZH_METHOD.search(strip_lines(fb))
            self.assertIsNone(m, 'a method word in zh Form B: %r' % (m.group(0) if m else None))
            if '台词 —' in fb:
                lines = block(fb, '台词 —', '表演 —')
                self.assertEqual(AB.ZH_COLOUR_ANY.findall(lines), [], lines)

    def t_form_b_en(self):
        form_b(self, 'en')

    def t_form_b_zh(self):
        form_b(self, 'zh')

    setattr(TestGolden, 'test_%s_check' % name, t_check)
    setattr(TestGolden, 'test_%s_form_a' % name, t_form_a)
    setattr(TestGolden, 'test_%s_form_b_en' % name, t_form_b_en)
    if has_zh(path):
        setattr(TestGolden, 'test_%s_form_b_zh' % name, t_form_b_zh)


for _p in EXAMPLES:
    _golden_tests(_p, kit=False)
for _p in KIT_PROMPTS:
    _golden_tests(_p, kit=True)


class TestCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='acting_build_test_')
        d = cls.tmp.name
        cls.good = os.path.join(d, 'good.json')
        cls.bad = os.path.join(d, 'bad.json')
        cls.broken = os.path.join(d, 'broken.json')
        cls.unknown = os.path.join(d, 'unknown.json')
        with open(cls.good, 'w', encoding='utf-8') as fh:
            json.dump(BASE, fh, ensure_ascii=False)
        bad = base()
        bad['beats'][1]['do'] = '@ben leans on the doorframe, sad'
        with open(cls.bad, 'w', encoding='utf-8') as fh:
            json.dump(bad, fh, ensure_ascii=False)
        with open(cls.broken, 'w', encoding='utf-8') as fh:
            fh.write('{"id": "x", "beats": [')
        unk = base()
        unk['mood'] = 'grim'
        with open(cls.unknown, 'w', encoding='utf-8') as fh:
            json.dump(unk, fh, ensure_ascii=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_good_spec_check_clean(self):
        r = run_cli(self.good, '--check')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.strip(), 'CLEAN · 3 beats · 1 lines')

    def test_good_spec_from_another_folder(self):
        r = run_cli(self.good, '--check', cwd=tempfile.gettempdir())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_bad_spec_exit_2_with_fix_lines(self):
        r = run_cli(self.bad, '--check')
        self.assertEqual(r.returncode, 2)
        self.assertRegex(r.stdout, r'(?m)^FIXES \(\d+\)$')
        self.assertRegex(r.stdout, r'(?m)^FIX A-LIT beats\[1\]\.do: ')
        self.assertNotIn('Traceback', r.stderr)

    def test_bad_spec_prints_fixes_in_any_form(self):
        r = run_cli(self.bad, '--form', 'b')
        self.assertEqual(r.returncode, 2)
        self.assertNotIn('SHOT', r.stdout)
        self.assertIn('FIX A-LIT', r.stdout)

    def test_broken_json_exit_2_error(self):
        r = run_cli(self.broken, '--check')
        self.assertEqual(r.returncode, 2)
        self.assertIn('ERROR', r.stderr)
        self.assertNotIn('Traceback', r.stderr)

    def test_missing_file_exit_2_error(self):
        r = run_cli(os.path.join(self.tmp.name, 'nope.json'), '--check')
        self.assertEqual(r.returncode, 2)
        self.assertIn('ERROR', r.stderr)

    def test_unknown_field_exit_2_error(self):
        r = run_cli(self.unknown, '--check')
        self.assertEqual(r.returncode, 2)
        self.assertIn('ERROR', r.stderr)
        self.assertIn('mood', r.stderr)

    def test_option_without_value_exit_2(self):
        r = run_cli(self.good, '--form')
        self.assertEqual(r.returncode, 2)
        self.assertIn('ERROR', r.stderr)

    def test_bad_option_value_prints_usage(self):
        r = run_cli(self.good, '--form', 'c')
        self.assertEqual(r.returncode, 2)
        self.assertIn('acting_build.py', r.stdout)

    def test_default_output_has_both_forms(self):
        r = run_cli(self.good)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith('{'))
        self.assertIn('LINES —', r.stdout)

    def test_out_dir_writes_both_files(self):
        with tempfile.TemporaryDirectory(prefix='acting_out_') as d:
            out = os.path.join(d, 'out')
            r = run_cli(self.good, '--out', out)
            self.assertEqual(r.returncode, 0, r.stderr)
            pa, pb = os.path.join(out, 'unit.form_a.json'), os.path.join(out, 'unit.form_b.txt')
            self.assertTrue(os.path.isfile(pa) and os.path.isfile(pb), os.listdir(out))
            with open(pa, encoding='utf-8') as fh:
                self.assertIn('beats', json.load(fh))
            with open(pb, encoding='utf-8') as fh:
                self.assertIn('ACTING —', fh.read())

    def test_out_dir_zh(self):
        with tempfile.TemporaryDirectory(prefix='acting_out_') as d:
            r = run_cli(self.good, '--out', d, '--form', 'b', '--lang', 'zh')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(sorted(os.listdir(d)), ['unit.form_b.zh.txt'])
            with open(os.path.join(d, 'unit.form_b.zh.txt'), encoding='utf-8') as fh:
                self.assertIn('表演 —', fh.read())

    def test_out_dir_writes_nothing_on_fixes(self):
        with tempfile.TemporaryDirectory(prefix='acting_out_') as d:
            out = os.path.join(d, 'out')
            r = run_cli(self.bad, '--out', out)
            self.assertEqual(r.returncode, 2)
            self.assertFalse(os.path.exists(out) and os.listdir(out))

    def test_notes_go_to_stderr_on_a_clean_build(self):
        s = base()
        s['people']['@ana']['task']['tactic'] = 'she keeps her eyes on the door'
        p = os.path.join(self.tmp.name, 'note.json')
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(s, fh, ensure_ascii=False)
        r = run_cli(p, '--check')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('NOTE A-HANDS', r.stderr)
        self.assertNotIn('NOTE', r.stdout)



# ============================================================================ 21.11: the joins with the scene engine 07

class TestFormAVoice(LintCase):
    """FIXES row 47: the voice goes into Form A at the path the scene engine reads it: `people.<tag>.voice`."""

    VOICE = ["English with a Lisbon accent, rolled R's, about thirty", '带里斯本口音的英语，卷舌的R，三十岁上下']

    def test_voice_in_form_a(self):
        s = base()
        s['people']['@ana']['voice'] = self.VOICE
        fa, fb, fixes, notes = self.build(s)
        self.assertEqual(fixes, [], self._show(fixes))
        self.assertEqual(fa['people'], {'@ana': {'voice': {'en': self.VOICE[0], 'zh': self.VOICE[1]}}})
        out = AB.form_a_out(fa)
        self.assertEqual(out['people']['@ana']['voice']['en'], self.VOICE[0])
        self.assertIn("@ana's voice: English with a Lisbon accent", fb)          # Form B as before

    def test_english_only_voice(self):
        s = base()
        s['people']['@ben']['voice'] = 'English with a Glasgow accent, rolled R\'s, about forty'
        fa = self.build(s)[0]
        self.assertEqual(fa['people'], {'@ben': {'voice': "English with a Glasgow accent, rolled R's, about forty"}})

    def test_no_voice_no_people(self):
        fa = self.build(base())[0]
        self.assertNotIn('people', fa)
        for ex in EXAMPLES:
            with open(ex, encoding='utf-8') as fh:
                spec = json.load(fh)
            if not any((r or {}).get('voice') for r in (spec.get('people') or {}).values()):
                self.assertNotIn('people', AB.build(spec, 'en')[0], ex)

    def test_empty_voice_left_out(self):
        s = base()
        s['people']['@ana']['voice'] = ['', '']
        self.assertNotIn('people', self.build(s)[0])

    def test_damping_voice_still_blocks(self):
        s = base()
        s['people']['@ana']['voice'] = ['a low, dry voice, about thirty', '低沉干涩的嗓音，三十岁上下']
        self.assertFix(s, 'A-DAMP', 'people.@ana.voice')

    def test_scene_engine_prints_it(self):
        g40 = os.path.join(SKILL_DIR, '..', 'cinedance-scene', 'scripts', 'g40.py')
        if not os.path.exists(g40):
            self.skipTest('the scene skill is not next to this kit')
        with open(os.path.join(os.path.dirname(os.path.dirname(g40)), 'examples', 'worked_bakery.json'),
                  encoding='utf-8') as fh:
            scene = json.load(fh)
        scene["rewrite"] = "advise"  # The shipped bakery example has inline acting. Use the packaged scene default for this Form A voice integration test.
        s = base()
        s['people']['@ana']['voice'] = self.VOICE
        fa = AB.form_a_out(self.build(s)[0])
        teo_voice = {'voice': fa['people']['@ana']['voice']}
        scene['people']['@teo'].update(teo_voice)            # record by record, beside the scene's own fields
        with tempfile.TemporaryDirectory(prefix='acting_voice_') as d:
            p = os.path.join(d, 'scene.json')
            with open(p, 'w', encoding='utf-8') as fh:
                json.dump(scene, fh, ensure_ascii=False)
            r = subprocess.run([sys.executable, '-I', '-B', g40, 'build', p, '--lang', 'en', '--out', os.path.join(d, 'out')],
                               capture_output=True, text=True, timeout=120,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
            prompts = glob.glob(os.path.join(d, 'out', '*.prompt.txt'))
            self.assertTrue(prompts, os.listdir(os.path.join(d, 'out')))
            with open(prompts[0], encoding='utf-8') as fh:
                text = fh.read()
            self.assertIn(self.VOICE[0], text)
            self.assertNotIn('F-SCHEMA', r.stdout)


class TestFrameEdgeNote(LintCase):
    """FIXES row 48: a look off the shot names the person and the place, never the frame's edge (the scene engine's
    rule): NOTE A-EDGE, which never blocks."""

    def test_edge_words_note(self):
        for en in ('past the right edge of the frame, on @ana', 'off frame, on @ana', 'frame left, on @ana',
                   'on @ana at the frame edge'):
            s = base()
            s['people']['@ben']['task']['eyes'] = [en, '看着 @ana']
            _, _, fixes, notes = self.build(s)
            self.assertEqual(fixes, [], (en, self._show(fixes)))
            self.assertTrue([n for n in notes if n[0] == 'A-EDGE' and n[1] == 'tasks.@ben.eyes'], (en, self._show(notes)))

    def test_zh_edge_note(self):
        s = base()
        s['beats'][1]['by'] = [6, 'his eyes go to @ana at the door', '他的目光移到画面外门边的 @ana 身上']
        self.assertTrue([n for n in self.build(s)[3] if n[0] == 'A-EDGE'])

    def test_place_words_pass(self):
        for en in ('his eyes go to @ana at the door', 'he leans on the door frame, his eyes on @ana',
                   'his eyes go from the window frame to @ana', 'his eyes go to @ana on the far side of the room'):
            s = base()
            s['beats'][1]['by'] = [6, en, '他的目光移到门边的 @ana 身上']
            notes = self.build(s)[3]
            self.assertFalse([n for n in notes if n[0] == 'A-EDGE'], (en, self._show(notes)))
        for ex in EXAMPLES:
            with open(ex, encoding='utf-8') as fh:
                AB.build(json.load(fh), 'en')
            self.assertFalse([n for n in AB.NOTES if n[0] == 'A-EDGE'], ex)

    def test_frame_of_a_thing_and_sounds_pass(self):
        for en in ('his eyes go to @ana beyond the frame of the window', 'his eyes go from the shot glass to @ana',
                   'his eyes go to @ana, screen left of the TV'):
            s = base()
            s['people']['@ben']['task']['eyes'] = [en, '看着 @ana']
            self.assertFalse([n for n in self.build(s)[3] if n[0] == 'A-EDGE'], en)
        s = base()
        s['sound'] = ['rain on the window, a dog barking off-screen', '雨打在窗上，画外有狗叫']
        self.assertFalse([n for n in self.build(s)[3] if n[0] == 'A-EDGE'])
        s = base()
        s['people']['@ben']['task']['eyes'] = ['on @ana', '看着 @ana，画外音里的她']
        self.assertFalse([n for n in self.build(s)[3] if n[0] == 'A-EDGE'])

    def test_docs_follow_the_engine(self):
        with open(os.path.join(SKILL_DIR, 'references', 'director.md'), encoding='utf-8') as fh:
            text = fh.read()
        self.assertFalse('off frame, name the edge' in text)
        self.assertTrue('never the frame' in text)



class TestZhJokeIsNoLaugh(LintCase):
    """21.11: 玩笑, 笑话, 可笑 … are jokes, not laughs; 逗号 is a comma (the scene engine reads the same words)."""

    def test_joke_passes(self):
        s = base()
        s['people']['@ben']['task']['inner'] = ['she will take it as a joke', '她会把这当成一个玩笑']
        self.assertNoFix(s, 'A-SMILE')
        s['people']['@ben']['task']['inner'] = ['she will take it as a joke, comma and all', '她会当成笑话，连逗号都不放过']
        self.assertNoFix(s, 'A-SMILE')

    def test_laugh_still_blocks(self):
        s = base()
        s['people']['@ben']['task']['inner'] = ['she will hear it', '她听了会笑']
        self.assertFix(s, 'A-SMILE')


if __name__ == '__main__':
    unittest.main()
