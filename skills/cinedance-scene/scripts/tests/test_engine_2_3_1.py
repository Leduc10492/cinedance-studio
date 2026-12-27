#!/usr/bin/env python3
"""Regression tests for engine 2.3.1 (standard library only; nothing is written to disk, the builds run in memory).

    python3 -I scripts/tests/test_engine_2_3_1.py

1. A-DUP ate the act: an act (`by`) whose things `do` names in its other clauses ("the white pigeon", "the lane", "open
   hands") was called a repeat and never printed, though `do` never writes its verb ("tosses"). The same overlap at
   do's own second dropped "at 5s raises the white pigeon to his cheek" from the English build only.
2. F-SQUEEZE cut a picture row mid-phrase: the squeeze step `anchor` cut a look at its first comma, inside a run of
   adjectives ("Rustam, a short, dark brown eyes").
3. F-AGAINST: a task's `against` written as a sentence printed "with the sun is going down ... in the way".

SPW_SCRIPTS=<a scripts folder> runs the same tests against another copy of the engine (an older one fails 1 and 2)."""
import copy
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
EXAMPLES = os.path.join(os.path.dirname(SCRIPTS), 'examples')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402
import acting as AC  # noqa: E402
import writer as WR  # noqa: E402

NAMES = ['Rustam', 'Aziz', 'Ines', 'Teo', 'Lena', 'Oleg']

# the texts of the learning post 07 builds (rooftops, 14.11) where the bugs showed
TOSS = "at 12.2s tosses the white pigeon up over the lane toward @aziz's open hands"
DO_V7 = ("@rustam stands a step from the lane edge of his roof, the white pigeon in both hands; across the dark gap of the "
         "lane @aziz stands upright at the edge of his roof, both open hands held out over the low parapet; at 12.4s the "
         "pigeon opens its wings over the lane and flies straight across; at 12.9s it lands in @aziz's open hands and he "
         "presses it to his chest")
RAISE = "at 5s raises the white pigeon to his cheek, his eyes on the old man"
DO_SHOT2 = ("across the lane, at 5s @rustam backs away from the edge of his roof onto the open clay toward the washing line, "
            "the white pigeon held close against his chest")
RUSTAM = ("a short, stocky, very strong young man of about twenty, a broad square face, short black hair, a red-and-dark-"
          "green checked flannel shirt with the sleeves rolled to the elbows over a yellow T-shirt, green work trousers "
          "rolled at the hems")


def load(name):
    with open(os.path.join(EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


def build(spec, lang='en'):
    """one in-memory build (show only: no file is written); returns the scene (text, checks, fixes, writer_info)."""
    spec = copy.deepcopy(spec)
    bad = G.check_spec(spec)
    assert not bad, bad
    errs, notes = G.schema_check_spec(spec, EXAMPLES, None)
    assert not errs, errs
    spec['_schema_notes'] = notes
    spec['_user_lang'] = 'en'
    return G.build_one(spec, EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)


def shot(text, n, lang='en'):
    head = ('Shot %d ' % n) if lang == 'en' else ('镜头%d' % n)
    return next((l for l in text.splitlines() if l.startswith(head)), '')


def codes(sc):
    return [c[1] for c in sc.checks if len(c) > 1]


def adup(sc):
    return [f for f in (sc.fixes or []) if len(f) > 1 and f[1] == 'A-DUP']


class ActHead(unittest.TestCase):
    """the helpers on the very texts of the rooftops builds."""

    def test_toss_is_not_a_repeat(self):
        self.assertGreaterEqual(AC._overlap(TOSS, DO_V7, NAMES), AC.DUP)     # the shared things alone reach DUP
        self.assertEqual(AC._act_lead(TOSS, NAMES), 'tosses')
        self.assertFalse(AC._writes_act(TOSS, DO_V7, NAMES))
        for by in ('at 12.2s, slowly, tosses the pigeon', 'at 12.2s with both hands tosses the pigeon'):
            self.assertEqual(AC._act_lead(by, NAMES), 'tosses', by)
        # the act on its own subject: the verb after the subject, whatever else `do` shares
        for by in ('at 12.2s his hands toss the white pigeon up over the lane',
                   "at 12.2s @rustam's hands toss the white pigeon up over the lane"):
            self.assertEqual(AC._act_lead(by, NAMES), 'toss', by)
            self.assertFalse(AC._writes_act(by, DO_V7, NAMES), by)

    def test_raise_is_not_do_s_act(self):
        self.assertFalse(AC._writes_act(RAISE, DO_SHOT2, NAMES))

    def test_real_repeat_stays_a_repeat(self):
        by = 'at 12.4s closes her hand on the handle above his'
        do = ('at 12s @lena steps back in under the umbrella and her hand closes on the curved wooden handle above his; '
              'he lets go')
        self.assertTrue(AC._writes_act(by, do, NAMES))
        self.assertTrue(AC._writes_act('at 3s takes off her coat', 'at 3s she takes off her camel coat', NAMES))
        # another form of the same verb, one more word on the act's own subject
        self.assertTrue(AC._writes_act('at 10s takes her floury hands off the dough',
                                       'at 10s she starts to take her floury hands off the dough', NAMES))
        self.assertTrue(AC._writes_act('at 10s her floury hands come off the dough',
                                       'at 10s her hands come off the dough and rest flat on the steel', NAMES))
        for a, b in (('takes', 'take'), ('closes', 'close'), ('presses', 'press'), ('carries', 'carry'),
                     ('stopping', 'stops'), ('tosses', 'toss')):
            self.assertEqual(AC._stem(a), AC._stem(b), (a, b))

    def test_act_on_its_own_subject(self):
        by = 'at 2s her hands slow on the dough, still folding it'
        do = ('@ines kneads a big pale dough on the steel table, folding and pushing it with the heels of both hands; '
              '@teo stands just inside the back door, watching her')
        self.assertEqual(AC._act_lead(by, NAMES), 'slow')
        self.assertEqual(AC._act_lead('at 9.8s his open fingers curl once', NAMES), 'curl')
        self.assertFalse(AC._writes_act(by, do, NAMES))
        self.assertFalse(AC._writes_act("at 2s @ines's hands slow on the dough, still folding it", do, NAMES))

    def test_no_english_keeps_the_overlap(self):
        self.assertTrue(AC._writes_act('12.2秒时把白鸽抛向巷子上空', '双手捧着白鸽', NAMES))


class ActPrints(unittest.TestCase):
    """bug 1 in a build: the act prints once, in its shot, in both languages."""

    def test_bakery_shot1_act(self):
        src = load('worked_bakery.json')
        sc = build(src, 'en')
        self.assertIn('At 2 s her hands slow on the dough', shot(sc.text, 1))
        self.assertFalse([f for f in adup(sc) if f[0] == 'beats[0].by'])
        sc = build(src, 'zh')
        self.assertIn('2秒时她揉面的手慢下来', shot(sc.text, 1, 'zh'))

    def test_shared_things_in_do(self):
        # the rooftops pattern: `do` names the act's things in its other clauses, never its verb ("sets")
        src = load('worked_bakery.json')
        src['beats'][1]['do'] = ('@teo stops across the table from her, the ring of shop keys in his fist; the flour lies '
                                 'thick on the steel beside her hands, the dough going down under them')
        self.assertGreaterEqual(AC._overlap(src['beats'][1]['by'], src['beats'][1]['do'], NAMES), AC.DUP)
        sc = build(src, 'en')
        self.assertIn('sets the ring of shop keys down on the flour beside her hands', shot(sc.text, 2))
        self.assertFalse([f for f in adup(sc) if f[0] == 'beats[1].by'])

    def test_same_second_in_do(self):
        # the English shot 2 pattern: `do` at the act's own second, a few shared things, another verb
        src = load('worked_bakery.json')
        src['beats'][1]['do'] = '@teo stops across the table from her hands at 5s, the ring of shop keys in his fist'
        ov = AC._overlap(src['beats'][1]['by'], src['beats'][1]['do'], NAMES)
        self.assertTrue(0.4 <= ov < AC.DUP, ov)
        sc = build(src, 'en')
        self.assertIn('sets the ring of shop keys down on the flour', shot(sc.text, 2))

    def test_same_second_both_languages(self):
        # the mirror of the English-only drop: the Chinese build decides on the spec's English act too
        src = load('worked_bakery.json')
        src['beats'][1]['do'] = {'en': '@teo stops across the table from her hands at 5s, the ring of shop keys in his fist',
                                 'zh': '5秒时 @teo 在她手边的钢台对面站定，手里攥着那串店铺钥匙'}
        src['beats'][1]['by'] = {'en': 'at 5s sets the ring of shop keys down on the flour beside her hands',
                                 'zh': '5秒时把那串店铺钥匙放在她手边的面粉上'}
        self.assertIn('sets the ring of shop keys down on the flour', shot(build(src, 'en').text, 2))
        self.assertIn('把那串店铺钥匙放在她手边的面粉上', shot(build(src, 'zh').text, 2, 'zh'))

    def test_real_repeat_prints_once(self):
        src = load('worked_bakery.json')
        src['beats'][2]['do'] = 'at 10s she lifts her floury hands off the dough and rests them flat on the steel'
        sc = build(src, 'en')
        self.assertEqual(shot(sc.text, 3).count('lifts her floury hands off the dough'), 1)
        self.assertTrue([f for f in adup(sc) if f[0] == 'beats[2].by'])

    def test_subject_act_not_in_do(self):
        # an act on its own subject whose verb `do` lacks, its other words all in `do`
        src = load('worked_bakery.json')
        src['beats'][1]['do'] = ('@teo stops across the table from her, the ring of shop keys in his fist; the flour lies '
                                 'thick on the steel beside her hands')
        src['beats'][1]['by'] = 'at 5s his fist sets the ring of shop keys down on the flour beside her hands'
        self.assertIn('sets the ring of shop keys down on the flour', shot(build(src, 'en').text, 2))


class PictureRow(unittest.TestCase):
    """bug 2: the squeezed picture row keeps a whole phrase; with no room, F-BUDGET says so."""

    def test_anchor_head(self):
        self.assertEqual(WR._anchor_head(RUSTAM), 'a short, stocky, very strong young man of about twenty')
        self.assertEqual(WR._anchor_head('a tall lean man of about sixty-three, a thick grey moustache'),
                         'a tall lean man of about sixty-three')
        self.assertEqual(WR._anchor_head('a woman, grey hair pinned up'), 'a woman')
        self.assertEqual(WR._anchor_head('a teenager, thin, pale, a scar on the chin'), 'a teenager')
        for adj in ('hulking', 'quiet', 'elegant', 'tough', 'well-built', 'towering', 'gentle', 'poor'):
            a = 'a %s, thin man of about forty, a grey coat' % adj
            self.assertEqual(WR._anchor_head(a), 'a %s, thin man of about forty' % adj, a)
        for noun in ('fisherman', 'cowboy', 'doctor', 'woman'):
            self.assertEqual(WR._anchor_head('a %s, thin, a grey coat' % noun), 'a ' + noun)
        self.assertEqual(WR._anchor_head('a slender, pale woman of about forty, a grey coat'),
                         'a slender, pale woman of about forty')
        self.assertEqual(WR._anchor_head('a short, stocky'), 'a short, stocky')        # no whole phrase: nothing cut
        self.assertEqual(WR._anchor_head('一个二十岁上下、矮壮、非常结实的年轻人，宽宽的方脸'), '一个二十岁上下、矮壮、非常结实的年轻人')
        self.assertEqual(WR._anchor_head('一个矮壮的，结实的年轻人，短发'), '一个矮壮的，结实的年轻人')

    def _spec(self, n, anchor):
        src = load('worked_bakery.json')
        src['budget'] = 2400
        src['people']['@teo']['anchor'] = {'en': anchor, 'zh': src['people']['@teo']['anchor']['zh']}
        src['treatment'] = {'intent': n * ('Night bakery: @teo has come to tell his mother @ines that he is taking the '
                                           'morning train, and she keeps kneading the dough on the steel table while the '
                                           'ovens tick behind her. ')}
        return src

    def _row(self, sc):
        return next(l for l in sc.text.splitlines() if l.startswith('@teo:'))

    def test_squeezed_row_is_whole(self):
        sc = build(self._spec(20, 'a lean, wiry, quick man of about thirty, dark curly hair, an ochre canvas work jacket'))
        self.assertIn('anchor', sc.writer_info['cuts'])
        self.assertIn('F-SQUEEZE', codes(sc))
        row = self._row(sc)
        self.assertIn('Teo, a lean, wiry, quick man of about thirty, dark brown eyes', row)
        self.assertNotIn('dark curly hair', row)

    def test_no_room_is_a_check(self):
        sc = build(self._spec(40, 'a lean, wiry, quick'))
        self.assertIn('F-BUDGET', codes(sc))
        self.assertIn('Teo, a lean, wiry, quick, dark brown eyes', self._row(sc))


class Against(unittest.TestCase):
    """3: `against` is a noun phrase; a sentence is a CHECK F-AGAINST in an English build."""

    def _spec(self, against):
        src = load('worked_bakery.json')
        src['tasks'] = {'@teo': {'wants': 'to leave with her blessing', 'against': against,
                                 'tactic': 'tells her straight, then waits'}}
        return src

    def test_sentence(self):
        for a in ('the sun is going down and the old man is worried', 'the young man enjoys holding it',
                  'she wants to keep him here', "they're watching"):
            self.assertTrue(WR.AGAINST_CLAUSE_EN.search(a), a)
        sc = build(self._spec('his mother is still kneading'), 'en')
        self.assertIn('F-AGAINST', codes(sc))
        sc = build(self._spec({'en': 'his mother is still kneading', 'zh': '母亲还在揉面'}), 'zh')
        self.assertNotIn('F-AGAINST', codes(sc))

    def test_noun_phrase(self):
        for a in ('the setting sun and the old man\'s worry', 'the young man\'s delight in holding it',
                  'his back and his busy hands', 'the key lying by his hands', 'the might of the river',
                  'the hopes riding on him', 'the have-nots of the quarter', 'the does at the edge of the wood'):
            self.assertFalse(WR.AGAINST_CLAUSE_EN.search(a), a)
        for a in ('the brother who has never forgiven him', 'the fear that he could lose her'):
            self.assertFalse(WR.AGAINST_CLAUSE_EN.search(WR.AGAINST_REL_EN.split(a, 1)[0]), a)
        sc = build(self._spec('his mother\'s silence over the dough'), 'en')
        self.assertNotIn('F-AGAINST', codes(sc))
        self.assertIn("with his mother's silence over the dough in the way", sc.text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
