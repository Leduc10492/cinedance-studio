#!/usr/bin/env python3
"""Regression tests for the CineDance rules on the scene engine (cd_rules.py, lib_cd.json; standard library only).

    python3 -I scripts/tests/test_cd_1_2_0.py

1.2.0 (the owner: "bring back the style prefix, the lens library, the weak position words and the line timing; put a
style anchor in front of the prompt, leave the rest of the format as it is"):
  - the style anchor prints first, verbatim, from `style_prefix` (spec, then bible) or the bible's `style`; the story
    paragraph's own look sentence goes; CHECK CD-STYLE on its words, or on its absence;
  - the field-of-view block of the camera-optics library prints on the first shot and on every view change, and is
    never squeezed; 1.2.1: the reading window is the engine's 2000 + 400 (a spec's `budget` wins);
  - CHECK CD-WEAK on weak position words in the spec;
  - the LINES part gets the clean-voice sentence (and the one-second quiet with two lines or more); CHECK CD-LINE-*;
  - `cd_rules: false` turns all of it off, `cd_lens: false` the lens blocks alone."""
import os; os.environ.setdefault('SCENE_ACTING', 'hand')   # 1.2.3: these fixtures carry hand-written acting
import copy
import json
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402
import writer as WR  # noqa: E402
import cd_rules as CD  # noqa: E402

PREFIX = ('Style：写实真人实拍，锐度适中，暗部有细微噪点，快速移动的东西带自然的运动模糊。'
          'Lighting：反差中等偏高；亮部柔和滚降，暗部压成深褐色仍能看清轮廓。')


def load(name):
    with open(os.path.join(EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def build(spec, lang='zh'):
    spec = copy.deepcopy(spec)
    assert not G.check_spec(spec)
    errs, notes = G.schema_check_spec(spec, EXAMPLES, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'zh'
    return G.build_one(spec, EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)


def codes(sc, code):
    return [c for c in sc.checks if len(c) > 1 and c[1] == code]


def shots(text, lang='zh'):
    head = '镜头' if lang == 'zh' else 'Shot '
    return [l for l in text.splitlines() if re.match(re.escape(head) + r'\d', l)]


class Style(unittest.TestCase):
    def test_first_and_verbatim(self):
        with self.assertRaisesRegex(ValueError, 'CD-PHOTOGRAPHY'):
            build(dict(load('worked_kitchen.json'), style_prefix=PREFIX))
        sc = build(dict(load('worked_kitchen.json'), bible={'style': PREFIX},
                        delivery={'style_source': 'bible.json#style', 'style_verbatim': True}))
        self.assertTrue(sc.text.startswith(PREFIX))
        self.assertEqual(sc.text.count(PREFIX), 1)
        self.assertNotIn('画面质感：', sc.text)       # the anchor is the only home of style
        self.assertFalse(codes(sc, 'CD-STYLE'))

    def test_label_added(self):
        sc = build(dict(load('worked_kitchen.json'), style_prefix='写实真人实拍，锐度适中'))
        self.assertTrue(sc.text.startswith('风格：写实真人实拍，锐度适中。'))

    def test_missing_is_a_check(self):
        sc = build(load('worked_kitchen.json'))
        self.assertTrue(codes(sc, 'CD-STYLE'))
        self.assertIn('画面质感：', sc.text)

    def test_words_checked(self):
        sc = build(dict(load('worked_kitchen.json'), style_prefix='Style：电影感，克制，8K，台灯照亮桌面，不要过曝。'))
        msg = ' '.join(c[2] for c in codes(sc, 'CD-STYLE'))
        for w in ('电影感', '8K', '台灯', '不要'):
            self.assertIn(w, msg)


class Lens(unittest.TestCase):
    def test_on_view_change_only(self):
        sc = build(load('worked_kitchen.json'))
        views = [b.view for b in sc.beats]
        ss = shots(sc.text)
        for i, v in enumerate(views):
            has = '对角视场' in ss[i]
            want = v in CD.lib()['lens']['blocks'] and (i == 0 or views[i - 1] != v) and v not in CD.lib()['lens']['skip']
            self.assertEqual(has, want, (i, v))

    def test_never_squeezed(self):
        full = build(load('worked_kitchen.json'))
        sc = build(dict(load('worked_kitchen.json'), budget=600))
        n = full.text.count('对角视场')
        self.assertTrue(n)
        self.assertEqual(sc.text.count('对角视场'), n)        # the lens blocks stay whole, however tight the window

    def test_window_over_2000(self):
        sc = build(load('worked_kitchen.json'))
        self.assertIsNone(CD.budget(sc, 2000))                # default: no hard token cap
        self.assertEqual(CD.budget(build(dict(load('worked_kitchen.json'), budget=3000)), 2000), 3000)
        self.assertIsNone(CD.budget(build(dict(load('worked_kitchen.json'), budget=0)), 2000))
        self.assertIsNone(CD.budget(build(dict(load('worked_kitchen.json'), budget='none')), 2000))
        self.assertEqual(CD.budget(build(dict(load('worked_kitchen.json'), cd_rules=False)), 2000), 2000)
        big = load('worked_kitchen.json')
        big['treatment'] = dict(big.get('treatment') or {}, intent='Night kitchen scene. ' * 400)
        sc_big = build(big)
        self.assertGreater(sc_big.writer_info['tokens'], 3000)
        self.assertEqual(sc_big.writer_info['level'], 0)      # never squeezed under default
        self.assertEqual(sc_big.writer_info['cuts'], {})
        codes = {c[1] for c in sc_big.checks if len(c) > 1}
        self.assertNotIn('F-SQUEEZE', codes)
        self.assertNotIn('F-BUDGET', codes)
        keys = [k for k, _, _ in WR.SQUEEZE_LIVE]
        self.assertEqual(keys[:2], ['mech_repeat', 'blocking'])     # repeated body mechanics still go first
        self.assertFalse([k for k in keys if k.startswith('cd_')])

    def test_switch(self):
        sc = build(dict(load('worked_kitchen.json'), cd_lens=False))
        self.assertNotIn('对角视场', sc.text)


class Weak(unittest.TestCase):
    def test_spec_words(self):
        sc = build(load('worked_kitchen.json'))
        msg = ' '.join(c[2] for c in codes(sc, 'CD-WEAK'))
        self.assertIn('旁边', msg)
        self.assertNotIn('"near"', msg)      # a Chinese build reads only the Chinese words


class Lines(unittest.TestCase):
    def test_sentences(self):
        sc = build(load('worked_kitchen.json'))
        self.assertIn(CD.lib()['lines']['clean']['zh'], sc.text)
        self.assertIn(CD.lib()['lines']['gap']['zh'].replace(' ', '')[:8], sc.text.replace(' ', ''))

    def test_estimate(self):
        self.assertGreater(CD._say_secs('星って毎日、四分ずつ早く昇るんでしょ。'), 3.0)
        self.assertLess(CD._say_secs('How long?'), 1.5)

    def test_overlap_fires(self):
        sp = load('worked_kitchen.json')
        sc = build(sp)
        rows = CD._lines(sc)
        self.assertTrue(rows)
        sc.dur = rows[-1]['a'] + 0.5        # the last line cannot finish inside the clip
        self.assertTrue([f for f in CD.line_findings(sc) if f[1] == 'CD-LINE-FIT'])


class Off(unittest.TestCase):
    def test_all_off(self):
        sc = build(dict(load('worked_kitchen.json'), cd_rules=False, style_prefix=PREFIX))
        self.assertFalse(sc.text.startswith('Style'))
        self.assertNotIn('对角视场', sc.text)
        self.assertNotIn(CD.lib()['lines']['clean']['zh'], sc.text)
        self.assertFalse([c for c in sc.checks if len(c) > 1 and str(c[1]).startswith('CD-')])


if __name__ == '__main__':
    unittest.main(verbosity=1)
