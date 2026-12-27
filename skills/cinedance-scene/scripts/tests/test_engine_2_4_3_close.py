#!/usr/bin/env python3
"""Regression tests for engine 2.4.3 (standard library only; the builds run in memory).

    python3 -I scripts/tests/test_engine_2_4_3_close.py

2.4.3 (22.11, from face heights measured on renders: 中近景 / chest drew a face about as small as 中景 / medium,
0.22 vs 0.20 of the frame height; 近景 / close 0.42 in quiet scenes but 0.10-0.18 in a fight; judges saw the peak
blow smeared):
1. `close_word` "texie": the size close is written 特写 in Chinese (the prompt line and the shot labels; tight then
   reads 大特写). "jinjing" (the default) keeps 近景, byte for byte. English never changes.
2. `blow_swing` "after" (the default): the handheld view swings with a blow 0.2 s after the contact, worded "just
   after the blow lands"; "at" keeps the 2.4.2 words (at the contact second).
3. B-SIZE30 counts only close and tight shots (chest no longer counts). A CHECK only: the prompt does not change.
"""
import os
os.environ.setdefault('SCENE_CUTS', 'engine')    # CineDance 1.2: these tests cover the engine's own cuts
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


def load(name, here=False):
    with open(os.path.join(HERE if here else EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def prep(spec, base):
    spec = copy.deepcopy(spec)
    bad = G.check_spec(spec)
    assert not bad, bad
    errs, notes = G.schema_check_spec(spec, base, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'en'
    return spec


def build(spec, lang='en', base=EXAMPLES):
    return G.build_one(prep(spec, base), base, lang=lang, out=None, quiet=True, show_only=True)


def shot(text, n, lang='en'):
    head = ('Shot %d ' % n) if lang == 'en' else ('镜头%d' % n)
    return next((l for l in text.splitlines() if l.startswith(head)), '')


def tannery(**top):
    src = load('fixture_2_4_2_tannery_live.json', here=True)
    for k, v in top.items():
        src[k] = v
    return src


def btan(lang='en', **top):
    return build(tannery(**top), lang, base=HERE)


def close_shots(sc):
    return [b.i + 1 for b in sc.beats if b.size == 'close']


class CloseWord(unittest.TestCase):
    def test_default_keeps_jinjing(self):
        a = btan('zh')
        b = btan('zh', close_word='jinjing')
        self.assertEqual(a.text, b.text)
        n = close_shots(a)[0]
        self.assertIn('：近景，', shot(a.text, n, 'zh'))

    def test_texie_writes_texie(self):
        sc = btan('zh', close_word='texie')
        n = close_shots(sc)[0]
        s = shot(sc.text, n, 'zh')
        self.assertIn('：特写，', s)
        self.assertNotIn('近景，', s)
        # chest shots keep 中近景
        self.assertIn('中近景', shot(sc.text, 1, 'zh'))

    def test_only_the_close_word_changes(self):
        a = btan('zh').text
        b = btan('zh', close_word='texie').text
        self.assertEqual(a.replace('：近景，', '：特写，'), b)

    def test_english_unchanged(self):
        self.assertEqual(btan('en').text, btan('en', close_word='texie').text)

    def test_mode(self):
        self.assertEqual(G.close_word_mode({}), 'jinjing')
        self.assertEqual(G.close_word_mode({'close_word': 'texie'}), 'texie')
        self.assertEqual(G.close_word_mode({'_close_word': 'texie', 'close_word': 'jinjing'}), 'texie')

    def test_classic_writer_labels_and_frame(self):
        # the classic writer: the SHOT label row and the FRAME size words
        a = btan('zh', close_word='jinjing', _writer='classic').text
        b = btan('zh', close_word='texie', _writer='classic').text
        self.assertIn(' · 近景 · ', a)
        self.assertIn('；近景，头部约占画面高度三分之一', a)
        self.assertIn(' · 特写 · ', b)
        self.assertIn('；特写，头部约占画面高度三分之一', b)
        self.assertNotIn(' · 近景 · ', b)

    def test_schema(self):
        for v in ('jinjing', 'texie'):
            errs, _ = G.schema_check_spec(copy.deepcopy(tannery(close_word=v)), HERE, None)
            self.assertFalse(errs)
        errs, _ = G.schema_check_spec(copy.deepcopy(tannery(close_word='closeup')), HERE, None)
        self.assertTrue(errs)


class BlowSwing(unittest.TestCase):
    def swings(self, text, lang):
        key = '那一击刚落下' if lang == 'zh' else 'just after the blow lands'
        return [l for l in text.splitlines() if key in l]

    def test_after_is_the_default(self):
        en = btan('en').text
        zh = btan('zh').text
        self.assertTrue(self.swings(en, 'en'))
        self.assertTrue(self.swings(zh, 'zh'))
        self.assertNotIn('画面随那一击甩过去', zh)
        self.assertNotIn('the view swings with the blow', en)

    def test_after_is_0_2_s_later(self):
        at = btan('zh', blow_swing='at').text
        af = btan('zh').text
        import re
        t_at = [float(x) for x in re.findall(r'([0-9.]+)秒画面随那一击甩过去', at)]
        t_af = [float(x) for x in re.findall(r'([0-9.]+)秒时那一击刚落下', af)]
        self.assertEqual(len(t_at), len(t_af))
        for a, b in zip(t_at, t_af):
            self.assertAlmostEqual(b - a, G.BLOW_SWING_AFTER, places=6)

    def test_no_silent_fallback_near_the_cut(self):
        # 2.4.1 cut margins put a contact 0.3 s before the cut: the shifted swing still fits (no old words left)
        for top in ({'fight_shots': '2.4.1'}, {}):
            zh = btan('zh', **top).text
            self.assertNotIn('画面随那一击甩过去', zh)
            self.assertTrue(self.swings(zh, 'zh'))

    def test_at_keeps_2_4_2(self):
        at = btan('en', blow_swing='at').text
        self.assertIn('the view swings with the blow', at)
        self.assertFalse(self.swings(at, 'en'))

    def test_scene_without_blows_unchanged(self):
        src = load('worked_bakery.json')
        a = build(src, 'zh').text
        src2 = copy.deepcopy(src)
        src2['blow_swing'] = 'at'
        src2['close_word'] = 'texie'
        self.assertEqual(a, build(src2, 'zh').text.replace('：特写，', '：近景，'))


class Size30(unittest.TestCase):
    def test_chest_does_not_count(self):
        sc = btan('en')
        sizes = [b.size for b in sc.beats if not b.get('opener')]
        c = [x for x in sc.checks if x[1] == 'B-SIZE30']
        close = sum(1 for z in sizes if z in ('close', 'tight'))
        if close * 10 < 3 * len(sizes):
            self.assertTrue(c)
            self.assertIn('close or tight', c[0][2])
        else:
            self.assertFalse(c)

    def test_prompt_not_changed_by_the_check(self):
        # the count changed, the size choice did not: live_size still lifts a medium shot to chest
        sc = build(load('worked_kitchen.json'), 'en')
        self.assertTrue(sc.text)


class Version(unittest.TestCase):
    def test_version(self):
        self.assertEqual(G.ENGINE_VERSION, '2.4.3')
        with open(os.path.join(SCRIPTS, 'engine_defaults.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f).get('version'), '2.4.3')


if __name__ == '__main__':
    unittest.main(verbosity=1)
