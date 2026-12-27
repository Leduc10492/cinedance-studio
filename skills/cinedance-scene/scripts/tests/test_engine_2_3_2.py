#!/usr/bin/env python3
"""Regression tests for engine 2.3.2 (standard library only; nothing is written to disk, the builds run in memory).

    python3 -I scripts/tests/test_engine_2_3_2.py

1. ERROR A-UNREAD: a field of the acting skill (higgsfield-acting-director-skill) where this engine reads nothing was
   one more unknown field (CHECK F-SCHEMA) and its acting was dropped: the QUAY A/B (21.11) lost the reaction `react`
   ("her hands stop on the rope on the word 'sold'"). Now the build stops (exit 3) and names the path the engine reads
   it at; any other unknown field stays CHECK F-SCHEMA.
2. CHECK F-PLACE-THING: a place named after a thing ("the boot room", 靴子间) in the place's own words is drawn as that
   thing: the RADIO A/B door "to the boot room" (通向靴子间的门) drew boots.

Round 2 (the team review remarks of 21.11, items 9-14):
9.  a line with no `how` got a damping default ("quietly and level", 低声而平稳地, "dry and flat"); now the plain speech act
    toward the partner ("says it to @x", 对着 @x 说);
10. false ERROR B-TEXT on place words in `do` ("the stone steps", "the shoppers by the flower stall", "the family down
    the corridor", "toward the open desert" matching a spot the scene never uses);
11. a prop state row's look and place as ["en", "zh"] (the acting skill's compact form) stopped the build (exit 2);
13. CHECK B-PEAK-THING: the peak sets a body at a thing of the place the peak shot's set-up does not see;
14. CHECK C-WINDOW: a set-up at a window reads as outside, looking in.
+   a `turn`, `leak` or `lands` act whose things `do` names in other clauses was dropped as a repeat of `do` (the 2.3.1
    verb rule now holds for them too: only an act whose verb `do` writes is a repeat).
Round 3: the location card plan (higgsfield-location-skill) in `place`: its `line_side` is read as
`blocking.line_side` and `action_line` is a note (both were CHECK F-SCHEMA); its English text in a Chinese build is one
NOTE, not an F-LANG CHECK per field and per block (17 lines on the steamer passage plan).
Round 4 (21.11, one rule with higgsfield-acting-director-skill and higgsfield-fight-choreography-skill): CHECK F-SMILE
flags a smile word in any printed field, the act too (it was allowed when the act was a smile), and a laugh word
outside the laugh beat; CHECK S-DAMP runs with speech v1 too, with the acting skill's damping list; a person's `voice`
in the spec's `people` (the acting skill's Form A) wins over the bible's and prints; the stunt fight camera cuts after
an impact, on the stumble; the description names the fight skill and has Russian words.

SPW_SCRIPTS=<a scripts folder> runs the same tests against another copy of the engine (2.3.1 fails them)."""
import os; os.environ.setdefault('SCENE_ACTING', 'hand')   # CineDance 1.2.1: these fixtures carry hand-written acting
import contextlib
import copy
import io
import json
import os
import re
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
import acting as AC  # noqa: E402

# the QUAY reaction as it was pasted (the acting skill's compact form, never run through acting_build.py)
REACT = {'who': '@ines', 't': 11.2, 'cue': {'en': 'the word train', 'zh': '火车这个词'},
         'stops': {'en': 'her hands in the dough', 'zh': '她揉面的双手'},
         'eyes': {'en': 'her eyes go to the keys and stay there', 'zh': '她的眼睛移到钥匙上，就停在那里'}}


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
    """one in-memory build (show only: no file is written); returns the scene (text, checks, lint_errors)."""
    return G.build_one(prep(spec), EXAMPLES, lang=lang, out=None, quiet=True, show_only=True)


def shot(text, n, lang='en'):
    head = ('Shot %d ' % n) if lang == 'en' else ('镜头%d' % n)
    return next((l for l in text.splitlines() if l.startswith(head)), '')


def codes(sc):
    return [c[1] for c in sc.checks if len(c) > 1]


def errors(sc, code='A-UNREAD'):
    return [f for f in (getattr(sc, 'lint_errors', None) or []) if f.get('code') == code]


def checks(sc, code):
    return [c for c in sc.checks if len(c) > 2 and c[1] == code]


class Unread(unittest.TestCase):
    """1: an acting-skill field read by nothing blocks the build and names the path to move it to."""

    def test_react_blocks(self):
        # the QUAY pattern: the reaction of the beat's own person, the beat with no `by`
        src = load('worked_bakery.json')
        del src['beats'][2]['by']
        src['beats'][2]['react'] = REACT
        sc = build(src)
        e = errors(sc)
        self.assertEqual(len(e), 1, sc.lint_errors)
        self.assertEqual(e[0]['severity'], 'error')
        self.assertEqual(e[0]['msg'], 'beats[2].react: acting-skill field read by nothing here, lost from the prompt; this '
                                      'engine reads it at beats[2].by, the stop as one timed act: move it there')
        self.assertLessEqual(len(e[0]['msg']), 200)          # the report prints the first 200 characters
        self.assertFalse([c for c in checks(sc, 'F-SCHEMA') if 'react' in c[2]])     # no longer a mere CHECK

    def test_react_slots(self):
        # placed as acting_build.py --form a places it: the partner -> lands; the beat's own person with a `by` -> leak
        src = load('worked_bakery.json')
        src['beats'][2]['react'] = dict(REACT, who='@teo')
        self.assertIn('reads it at beats[2].lands', errors(build(src))[0]['msg'])
        src = load('worked_bakery.json')
        src['beats'][2]['react'] = REACT
        self.assertIn('reads it at beats[2].leak', errors(build(src))[0]['msg'])
        # an empty `who` is the beat's own person, as in acting_build.py (`r.get('who') or b.get('who')`)
        src = load('worked_bakery.json')
        del src['beats'][2]['by']
        src['beats'][2]['react'] = dict(REACT, who='')
        self.assertIn('reads it at beats[2].by', errors(build(src))[0]['msg'])

    def test_delivery_person_task(self):
        # a line's compact delivery, a person's want in `people`, a task's `want`: each its own error and target
        src = load('worked_bakery.json')
        say = src['beats'][1]['say']
        del say['how']
        say.update({'act': 'tells her', 'colour': 'warmly', 'cause': 'eyes on her hands'})
        src['people']['@ines']['want'] = 'to keep him one more night'
        src['tasks'] = {'@teo': {'want': 'to leave with her blessing', 'tactic': 'tells her straight, then waits'}}
        sc = build(src, 'zh')
        got = {f['hint']['field']: f['msg'] for f in errors(sc)}
        self.assertEqual(sorted(got), ['beats[1].say.act', 'beats[1].say.cause', 'beats[1].say.colour',
                                       'people.@ines.want', 'tasks.@teo.want'])
        self.assertIn('reads it at beats[1].say.how, one delivery (act, colour, cause, shape)', got['beats[1].say.colour'])
        self.assertIn('reads it at want.@ines', got['people.@ines.want'])
        self.assertIn('reads it at tasks.@teo.wants', got['tasks.@teo.want'])

    def test_bible_and_tell(self):
        # a bible record's acting field: the spec's path; a tell goes to the beat that holds its second
        src = load('worked_bakery.json')
        src['bible'] = {'people': {'@ines': {'hides': 'that she knew he would go'}}}
        got = errors(build(src))
        self.assertEqual([f['hint']['field'] for f in got], ['bible.people.@ines.hides'])
        self.assertIn("reads it at the spec's hides.@ines", got[0]['msg'])
        spec = {'beats': [{'who': '@a', 'to': '@b', 't': 4}, {'who': '@b', 'to': '@a', 't': 5}],
                'people': {'@a': {'tell': [6.5, 'her eyes go to the door and come back']}}}
        self.assertEqual(G.acting_unread(spec, 'people.@a.tell'),
                         ('tell', 'beats[1].leak {"who": "@a", …}', ', one timed tell'))
        for tell in (['6.5', 'her eyes go to the door'], 'at 6.5s her eyes go to the door'):
            spec['people']['@a']['tell'] = tell
            self.assertEqual(G.acting_unread(spec, 'people.@a.tell')[1], 'beats[1].leak {"who": "@a", …}', tell)
        spec['beats'][1]['leak'] = 'at 7s his hand stops'      # that beat holds a tell already
        self.assertEqual(G.acting_unread(spec, 'people.@a.tell')[1], "a free beat's leak (beats[1] holds one)")

    def test_exit_3(self):
        # the command's exit code and report, in memory (`show`: no file is written)
        src = load('worked_bakery.json')
        src['beats'][2]['react'] = REACT
        spec = prep(src)
        a = types.SimpleNamespace(spec=os.path.join(EXAMPLES, 'worked_bakery.json'), out=None, lang='en', have=None,
                                  user_lang='en', layout=None, writer=None, geometry=None, fresh=False)
        with mock.patch.object(G, 'read_spec', return_value=(spec, None)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(G.cmd_build(a, show_only=True), 3)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            G.build_one(prep(src), EXAMPLES, lang='en', out=None, show_only=False)   # no `out`: nothing is written
        rep = buf.getvalue()
        self.assertIn('ERROR A-UNREAD', rep)
        self.assertIn('BLOCKED', rep)


class UnreadSilent(unittest.TestCase):
    """1: what the engine reads where it stands, and every other unknown field, never blocks."""

    def test_examples_clean(self):
        for name in ('worked_bakery.json', 'worked_kitchen.json'):
            for lang in ('en', 'zh'):
                sc = build(load(name), lang)
                self.assertEqual(errors(sc), [], (name, lang))
                self.assertEqual(sc.lint_errors, [], (name, lang))

    def test_read_where_it_stands(self):
        # the same acting where this engine reads it (the stop in `by`, the task's `wants`, the delivery in `how`)
        src = load('worked_bakery.json')
        src['beats'][2]['by'] = {'en': 'at 10s her hands stop in the dough, her eyes on the keys',
                                 'zh': '10秒时她揉面的双手停住，眼睛看着钥匙'}
        src['tasks'] = {'@teo': {'wants': 'to leave with her blessing', 'tactic': 'tells her straight, then waits',
                                 'eyes': 'her hands, then her face'}}
        src['direction'] = 'the ovens tick; the night is nearly over'
        sc = build(src)
        self.assertEqual(sc.lint_errors, [])
        self.assertNotIn('F-SCHEMA', codes(sc))

    def test_other_unknown_fields_stay_checks(self):
        # a typo, the acting skill's own notes (`pair`, a line's `to`), a line's own Chinese side: CHECK F-SCHEMA only
        src = load('worked_bakery.json')
        src['beats'][0]['bye'] = 'at 2s she looks up'
        src['beats'][2]['pair'] = 'courtesy over hurt'
        src['beats'][1]['say']['to'] = '@ines'
        src['beats'][3]['say']['zh'] = '那你今晚就揉面。'
        sc = build(src)
        self.assertEqual(errors(sc), [])
        self.assertEqual(sc.lint_errors, [])
        sch = checks(sc, 'F-SCHEMA')
        self.assertEqual(len(sch), 1, sch)
        for p in ('beats[0].bye (did you mean "by"?)', 'beats[2].pair', 'beats[1].say.to', 'beats[3].say.zh'):
            self.assertIn(p, sch[0][2])
        for p in ('beats[0].bye', 'beats[2].pair', 'beats[1].say.to', 'beats[3].say.zh', 'beats[1].say.shot',
                  'treatment.hides', 'place.want'):
            self.assertIsNone(G.acting_unread(src, p), p)

    def test_read_by_type(self):
        # a background person's text `task` (the engine prints it as their work), a person's `plays` (read where it
        # stands), a top-level text `peak` (the treatment's): never A-UNREAD; the acting task as an object is
        src = load('worked_bakery.json')
        src['extras'] = ['@boy']
        src['people']['@boy'] = {'name': 'the baker\'s boy', 'kind': 'stranger', 'task': 'stacking the cooling trays'}
        src['people']['@ines']['plays'] = 'with patience over hurt'
        src['peak'] = 'at 14s she pushes half the dough across the steel to him'
        sc = build(src)
        self.assertEqual(errors(sc), [])
        self.assertIn('people.@boy.task', ' '.join(c[2] for c in checks(sc, 'F-SCHEMA')))
        self.assertIsNone(G.acting_unread(src, 'people.@ines.plays'))
        src['people']['@boy']['task'] = {'tactic': 'stacks the trays louder each time she speaks'}
        self.assertEqual(G.acting_unread(src, 'people.@boy.task'), ('task', 'tasks.@boy', ''))
        src['peak'] = True
        self.assertEqual(G.acting_unread(src, 'peak'), ('peak', 'beats[N].peak', ''))


class PlaceThing(unittest.TestCase):
    """2: a place word the model draws as a thing is a CHECK F-PLACE-THING; ordinary place words are not."""

    def test_words(self):
        rows = G.place_thing_rows()

        def hit(t):
            return [w for rx, w, _ in rows if rx.search(t)]
        for t, w in (('the door to the boot room', 'boot room'), ('the boot-room door', 'boot room'),
                     ('the old bookshop', 'book shop'), ("the florist's on the corner", "florist's"),
                     ('the wine cellars', 'wine cellar'), ('the Tool Shed', 'tool shed'), ('通向靴子间的门', '靴子间'),
                     ('街角的花店', '花店'), ('地下的酒窖', '酒窖'), ('the boot  room', 'boot room'),
                     ('通向boot room的门', 'boot room')):
            self.assertEqual(hit(t), [w], t)
        for t in ('the kitchen', 'the bakery', 'the back room', 'the station', 'the tearoom', 'the bootroomy hall',
                  'the florist herself', 'a reading room', '厨房', '面包房', '车站', '茶馆', '里屋'):
            self.assertEqual(hit(t), [], t)

    def test_mark_fires(self):
        # the mark's name prints in the opener ("@teo stands at the back door to the yard")
        src = load('worked_bakery.json')
        src['place']['plan']['marks']['back_door']['en'] = 'the back door to the boot room'
        src['beats'][0]['do'] = src['beats'][0]['do']['en'] + '; the boot room door stands open'   # the user's words too
        c = checks(build(src), 'F-PLACE-THING')
        self.assertEqual(len(c), 1, c)
        self.assertIn('"boot room" names a place after a thing (boots)', c[0][2])
        self.assertIn('(place: plan.marks.back_door)', c[0][2])
        self.assertIn('Name the place without the thing ("the insulated outer door")', c[0][2])
        self.assertIn('add "F-PLACE-THING" to the spec\'s `keep`', c[0][2])
        src['place']['plan']['marks']['back_door']['zh'] = '通往靴子间的后门'
        c = checks(build(src, 'zh'), 'F-PLACE-THING')
        self.assertEqual(len(c), 1, c)
        self.assertIn('"靴子间" names a place after a thing (boots)', c[0][2])

    def test_bible_place_and_name(self):
        # a bible place (the spec names its key) and the place's own name
        src = load('worked_bakery.json')
        pl = src.pop('place')
        pl['name'] = {'en': 'the flower shop', 'zh': '花店的后间'}
        src['bible'] = {'places': {'shop': pl}}
        src['place'] = 'shop'
        for lang, word in (('en', 'flower shop'), ('zh', '花店')):
            c = checks(build(src, lang), 'F-PLACE-THING')
            self.assertEqual(len(c), 1, (lang, c))
            self.assertIn('"%s" names a place after a thing (flowers)' % word, c[0][2])
            self.assertIn('(bible.places.shop: name)', c[0][2])

    def test_silent(self):
        # the examples (a kitchen, a bakery), plain place words, `keep`, the word only in `do` or only in the map
        for name in ('worked_bakery.json', 'worked_kitchen.json'):
            for lang in ('en', 'zh'):
                self.assertNotIn('F-PLACE-THING', codes(build(load(name), lang)), (name, lang))
        src = load('worked_bakery.json')
        src['place']['name'] = {'en': 'the back room of the station tearoom', 'zh': '车站茶馆的里屋'}
        src['place']['plan']['marks']['back_door']['en'] = 'the back door to the back room'
        self.assertNotIn('F-PLACE-THING', codes(build(src)))
        src = load('worked_bakery.json')
        src['place']['plan']['marks']['back_door']['en'] = 'the back door to the boot room'
        src['keep'] = ['F-PLACE-THING']
        self.assertNotIn('F-PLACE-THING', codes(build(src)))
        src = load('worked_bakery.json')
        src['beats'][0]['do'] = src['beats'][0]['do']['en'] + '; the boot room door stands open'
        src['place']['map']['en'] += ', the tool shed beyond the yard'
        sc = build(src)
        self.assertIn('boot room', sc.text)                  # the user's own `do` prints as written
        self.assertNotIn('F-PLACE-THING', codes(sc))
        # the same word in the place's map (not printed) and in `do` (printed): the `do` is the user's, still silent
        src['place']['map']['en'] += ', the boot room beyond it'
        self.assertNotIn('F-PLACE-THING', codes(build(src)))


DAMP_EN = r'\b(?:quiet\w*|level|even|flat|monotone|low|soft\w*|calm\w*|slow\w*|dry|cold\w*|unhurried|under the breath|word by word|each word placed|barely)\b'
DAMP_ZH = r'低声|平稳|一字一顿|干巴巴|平平|轻声|很低|很慢|气声|压低'


def line_row(text, who, lang='en'):
    return [l for l in text.splitlines() if (('Shot ' if lang == 'en' else '镜头') in l[:4] and who in l)]


class DefaultDelivery(unittest.TestCase):
    """9: a line with no `how` is said plainly toward the partner, never with a damping default."""

    def test_no_how_says_it_to_the_partner(self):
        src = load('worked_bakery.json')
        del src['beats'][1]['say']['how']
        en = build(src, 'en').text
        self.assertIn("@teo says it to @ines: {I'm taking the morning train.}", en)
        self.assertFalse(re.search(DAMP_EN, en.split('{I\'m taking')[0].rsplit('.', 1)[-1], re.I))
        zh = build(src, 'zh').text
        self.assertIn('对着 @ines 说', zh)
        self.assertFalse(re.search(DAMP_ZH, zh))

    def test_lib_defaults_have_no_damper(self):
        D = G.lib()['delivery']
        for k in ('default', 'talk', 'listen', 'confront', 'reveal', 'comic', 'intimate', 'exit', 'alone', 'hold'):
            self.assertFalse(re.search(DAMP_EN, D[k]['en'], re.I), k)
            self.assertFalse(re.search(DAMP_ZH, D[k]['zh']), k)

    def test_own_how_and_action_defaults_stay(self):
        en = build(load('worked_bakery.json'), 'en').text
        self.assertIn('tells her warmly, eyes on her hands', en)
        self.assertNotIn('says it to', en)
        D = G.lib()['delivery']
        self.assertEqual((D['walk_talk']['en'], D['hit']['en'], D['chase']['en'], D['establish']['en']),
                         ('easy, in step with the walk', 'short of breath, between hard breaths', 'breathless, in bursts',
                          'in passing'))


class PropRows(unittest.TestCase):
    """11: a prop state row's look and place as ["en", "zh"] build the same prompt as {"en", "zh"}."""

    def _lists(self, src):
        src = copy.deepcopy(src)
        for p in src['props'].values():
            p['states'] = [[[r[0]['en'], r[0]['zh']], r[1], r[2], [r[3]['en'], r[3]['zh']]] for r in p['states']]
        return src

    def test_list_rows_build_the_same(self):
        src = load('worked_kitchen.json')
        for lang in ('en', 'zh'):
            self.assertEqual(build(self._lists(src), lang).text, build(src, lang).text, lang)
        errs, notes = G.schema_check_spec(self._lists(src), EXAMPLES, None)
        self.assertEqual(errs, [])
        self.assertIn(('props.letter.states[0][0]', 'a text given as ["en", "zh"] (the acting skill\'s compact form): read as '
                       '{"en": …, "zh": …}'), notes)

    def test_dict_rows_and_bad_lists(self):
        errs, notes = G.schema_check_spec(load('worked_kitchen.json'), EXAMPLES, None)
        self.assertEqual(errs, [])
        self.assertFalse([n for n in notes if 'acting skill' in n[1]])
        src = load('worked_kitchen.json')
        src['props']['letter']['states'][0][0] = ['folded', 'held', 'in her hand']     # three texts: no pair
        errs, _ = G.schema_check_spec(src, EXAMPLES, None)
        self.assertTrue(errs and 'props.letter.states[0][0]' in errs[0], errs)


class TextMoves(unittest.TestCase):
    """10: place words in `do` that send nobody anywhere raise no B-TEXT; a real contradiction still does."""

    def _do(self, text, extra_spots=None):
        src = load('worked_bakery.json')
        src['beats'][0]['do'] = text
        src['place']['plan']['spots'].update(extra_spots or {})
        sc = build(src)
        return [f for f in (sc.lint_findings or []) if f.get('code') == 'B-TEXT']

    def test_place_words_are_no_move(self):
        base = load('worked_bakery.json')['beats'][0]['do']['en']
        for t in (base + '; at 2s @teo waits by the stone steps to the back door',          # "steps" the noun
                  base + '; at 2s @teo walks to his mother by the back door',                # a destination placed "by" a thing
                  base + '; at 2s @teo walks into the warmth away from the back door'):
            self.assertEqual(self._do(t), [], t)
        # a spot this scene never uses ("heading for …") read in place of the thing ahead of the move
        spot = {'deck_side': {'at': [-2.6, 2.2], 'en': 'beside the black deck ovens, at the yard end'}}
        self.assertEqual(self._do(base + '; at 2s @teo walks toward the black deck', spot), [])

    def test_real_contradiction_still_blocks(self):
        base = load('worked_bakery.json')['beats'][0]['do']['en']
        f = self._do(base + '; at 2s @teo walks to the ovens')
        self.assertTrue(f and f[0]['severity'] == 'error', f)
        self.assertIn('sends @teo to ovens', f[0]['msg'])
        f = self._do(base + '; at 2s @teo walks over to the shelves')
        self.assertTrue(f and f[0]['severity'] == 'error', f)


class PeakThing(unittest.TestCase):
    """13: the peak sets a body at a thing of the place that the peak shot's set-up does not see."""

    def _peak(self, add, keep=None):
        src = load('worked_bakery.json')
        d = src['beats'][3]['do']
        src['beats'][3]['do'] = {'en': d['en'] + '; ' + add[0], 'zh': d['zh'] + '；' + add[1]}
        if keep:
            src['keep'] = keep
        return checks(build(src), 'B-PEAK-THING')

    def test_fires(self):
        # the peak (shot 4) is shot from set-up D, which does not see the back door
        c = self._peak(('she stands with her back against the back door', '她背靠着通往后院的后门站着'))
        self.assertEqual(len(c), 1, c)
        self.assertIn('the peak (shot 4) names back_door, which set-up D does not see', c[0][2])
        self.assertIn('Force a set-up that sees it (', c[0][2])
        src = load('worked_bakery.json')
        src['beats'][3]['do'] = {'zh': src['beats'][3]['do']['zh'] + '；她背靠着通往后院的后门站着'}
        self.assertTrue(checks(build(src, 'zh'), 'B-PEAK-THING'))

    def test_silent(self):
        for name in ('worked_bakery.json', 'worked_kitchen.json'):
            self.assertNotIn('B-PEAK-THING', codes(build(load(name))), name)
        self.assertEqual(self._peak(('she leans her back against the shelves', '她背靠着架子')), [])     # D sees them
        self.assertEqual(self._peak(('her eyes go to the back door', '她的眼睛看向后门')), [])              # only a look
        self.assertEqual(self._peak(('she stands with her back against the back door', '她背靠着后门'),
                                    keep=['B-PEAK-THING']), [])


class WindowSetup(unittest.TestCase):
    """14: a set-up a shot uses whose words put the camera at a window is a CHECK C-WINDOW."""

    def _su(self, key, en, zh, keep=None):
        src = load('worked_bakery.json')
        src['place']['setups'][key]['en'], src['place']['setups'][key]['zh'] = en, zh
        if keep:
            src['keep'] = keep
        return src

    def test_fires(self):
        src = self._su('D', 'at the dark window, looking along the table to the ovens', '在黑窗边，顺着台面望向烤炉')
        c = checks(build(src), 'C-WINDOW')
        self.assertEqual(len(c), 1, c)
        self.assertIn('the words of set-up D ("at the dark window", place.setups.D) put the camera at a window', c[0][2])
        c = checks(build(src, 'zh'), 'C-WINDOW')
        self.assertEqual(len(c), 1, c)
        self.assertIn('("在黑窗边"', c[0][2])

    def test_silent(self):
        for name in ('worked_bakery.json', 'worked_kitchen.json'):
            self.assertNotIn('C-WINDOW', codes(build(load(name))), name)
        # the room side said; outside on purpose; a set-up no shot uses (A, the card's); `keep`
        for key, en, zh in (('D', 'inside the bakery, by the dark window, looking along the table', '屋里，黑窗边，顺着台面看'),
                            ('D', 'outside the window, through the glass toward the ovens', '窗外，隔着玻璃望向烤炉'),
                            ('A', 'at the dark window, toward the ovens', '在黑窗边，望向烤炉')):
            self.assertNotIn('C-WINDOW', codes(build(self._su(key, en, zh))), en)
        src = self._su('D', 'at the dark window, looking along the table', '在黑窗边，顺着台面望', keep=['C-WINDOW'])
        self.assertNotIn('C-WINDOW', codes(build(src)))


# the minimal repro (sc23/a1/minrepro/min_drop.json): `do` names the shirt and the hands, never the verb "puts"
MIN_DROP = {'id': 'min_drop', 'dur': 5, 'cast': ['@mira', '@dan'],
            'people': {'@mira': {'name': 'Mira', 'pronoun': 'she'}, '@dan': {'name': 'Dan', 'pronoun': 'he'}},
            'beats': [{'t': 5, 'type': 'talk', 'who': '@mira', 'to': '@dan',
                       'do': '@mira stands across the counter from @dan, the folded white shirt in both hands',
                       'turn': {'t': 2, 'cause': 'she wants her brother at her side',
                                'by': 'at 3s she puts the folded shirt into his hands'}}]}


class TimedActs(unittest.TestCase):
    """the turn, the leak and the lands act print unless `do` writes their verb too (the 2.3.1 rule of `by`)."""

    def test_new_act_prints(self):
        for lang in ('en', 'zh'):
            self.assertIn('puts the folded shirt into his hands', shot(build(MIN_DROP, lang).text, 1, lang), lang)
        src = copy.deepcopy(MIN_DROP)
        src['beats'][0]['leak'] = src['beats'][0].pop('turn')['by']
        self.assertIn('puts the folded shirt into his hands', shot(build(src).text, 1))
        src = copy.deepcopy(MIN_DROP)
        del src['beats'][0]['turn']
        src['beats'][0]['lands'] = 'at 3s he takes the folded shirt in both hands'
        self.assertIn('takes the folded shirt in both hands', shot(build(src).text, 1))

    def test_true_repeat_prints_once(self):
        src = copy.deepcopy(MIN_DROP)
        src['beats'][0]['do'] = ('@mira stands across the counter from @dan, the folded white shirt in both hands; at 2s '
                                 'she puts the folded white shirt into his hands')
        self.assertEqual(shot(build(src).text, 1).count('puts the folded'), 1)
        names = ['Mira', 'Dan']
        self.assertTrue(AC._dup_of('at 3s she puts the folded shirt into his hands',
                                   {'do': src['beats'][0]['do'], 'names': names}))
        self.assertFalse(AC._dup_of('at 3s she puts the folded shirt into his hands',
                                    {'do': MIN_DROP['beats'][0]['do'], 'names': names}))


def english_place(src):
    """the bakery's place as the location card plan writes it: English only (name, map, set-ups, marks, spots)."""
    pl = src['place']
    for k in ('name', 'map', 'ground'):
        if isinstance(pl.get(k), dict):
            pl[k] = pl[k]['en']
    for grp in (pl['setups'], pl['plan']['marks'], pl['plan']['spots']):
        for v in grp.values():
            v.pop('zh', None)
            for x in ('behind',):
                if isinstance(v.get(x), dict):
                    v[x] = v[x]['en']
            if isinstance(v.get('near'), list):
                v['near'] = [n['en'] if isinstance(n, dict) else n for n in v['near']]
    return src


class PlacePlan(unittest.TestCase):
    """round 3: the location card plan's `line_side` and `action_line` in `place`; its English text in a zh build."""

    def test_line_side_read(self):
        src = load('worked_bakery.json')
        src['place']['line_side'] = 'shelves'
        src['place']['action_line'] = {'from': [0, 3], 'to': [0, 7], 'en': 'the action runs along the table'}
        sc = build(src)
        self.assertFalse(checks(sc, 'F-SCHEMA'))
        self.assertEqual(sc.blk.sb.get('line_side'), 'shelves')
        fx = [f for f in sc.fixes if f[1] == 'F-SCHEMA']
        self.assertIn(('place.line_side', 'F-SCHEMA', 'the location card plan\'s line_side "shelves"', 'read as blocking.line_side'), fx)
        self.assertTrue([f for f in fx if f[0] == 'place.action_line'])
        src['blocking']['line_side'] = 'back_door'          # both, and different: the spec's wins, a CHECK names both
        c = checks(build(src), 'F-SCHEMA')
        self.assertEqual(len(c), 1, c)
        self.assertIn('blocking.line_side "back_door" and place.line_side "shelves"', c[0][2])

    def test_line_side_silent(self):
        src = load('worked_bakery.json')
        src['place']['line_side'] = 'shelves'
        src['blocking']['line_side'] = 'shelves'            # both, the same: nothing to say
        sc = build(src)
        self.assertFalse(checks(sc, 'F-SCHEMA'))
        self.assertFalse([f for f in sc.fixes if f[0] == 'place.line_side'])
        sc = build(load('worked_bakery.json'))
        self.assertFalse([f for f in sc.fixes if 'line_side' in f[0] or 'action_line' in f[0]])

    def test_english_plan_one_note(self):
        sc = build(english_place(load('worked_bakery.json')), 'zh')
        self.assertEqual(checks(sc, 'F-LANG'), [])
        tips = [t for t in sc.tips if str(t).startswith('F-LANG: the place plan is in English only')]
        self.assertEqual(len(tips), 1, sc.tips)
        self.assertIn('place.name', tips[0])
        self.assertIn('the far side of the place' if False else 'place.setups.B', tips[0])

    def test_user_text_keeps_its_check(self):
        src = english_place(load('worked_bakery.json'))
        src['beats'][0]['do'] = src['beats'][0]['do']['en']          # the user's own `do`, English only
        c = checks(build(src, 'zh'), 'F-LANG')
        self.assertTrue([x for x in c if x[0] == 'beat 1 do'], c)
        self.assertFalse([x for x in c if x[0].startswith('place')], c)
        self.assertEqual(checks(build(load('worked_bakery.json'), 'zh'), 'F-LANG'), [])     # all Chinese: nothing


# ---------------------------------------------------------------- round 4 (21.11): FIXES rows 43-48

def _with_laugh_beat(src):
    """the bakery with a laugh in beat 3's `by`: the laugh beat."""
    b = src['beats'][2]
    b['by'] = {'en': 'at 11s one short laugh of breath through her nose', 'zh': '11秒时她从鼻子里短短地笑出一口气'}
    return src


class SmileRule(unittest.TestCase):
    """F-SMILE = the acting skill's A-SMILE: smile words never, laugh words only in the laugh beat."""

    def test_smile_in_the_act_fires(self):
        src = load('worked_bakery.json')
        src['beats'][2]['leak'] = {'en': 'at 11s a small smile crosses her face', 'zh': '11秒时她脸上掠过一丝微笑'}
        c = checks(build(src), 'F-SMILE')
        self.assertTrue([x for x in c if '`leak` has a smile word' in x[2]], c)

    def test_laugh_outside_the_laugh_beat_fires(self):
        src = load('worked_bakery.json')
        src['beats'][1]['why'] = {'en': 'he laughs it off before she looks up', 'zh': '他在她抬头之前把这事笑过去'}
        c = checks(build(src), 'F-SMILE')
        self.assertTrue([x for x in c if '`why` has a laugh word' in x[2]], c)

    def test_laugh_beat_and_lines_pass(self):
        src = _with_laugh_beat(load('worked_bakery.json'))
        src['beats'][2]['lands'] = {'en': 'at 13s @teo laughs once with her', 'zh': '13秒时 @teo 跟着她笑了一下'}
        self.assertEqual(checks(build(src), 'F-SMILE'), [])
        src = load('worked_bakery.json')
        src['beats'][1]['say']['line'] = "Smile, Ma. I'm taking the train."          # a spoken line is never read
        self.assertEqual(checks(build(src), 'F-SMILE'), [])
        self.assertEqual(checks(build(load('worked_bakery.json')), 'F-SMILE'), [])
        self.assertEqual(checks(build(load('worked_kitchen.json')), 'F-SMILE'), [])

    def test_helpers(self):
        self.assertEqual(AC.smile_only('she grins; he grinds the beans'), ['grins'])
        self.assertEqual(AC.laugh_only('她微笑了一下'), [])
        self.assertEqual(AC.laugh_only('她笑出了声'), ['笑'])
        self.assertEqual(AC.laugh_only('想把这话当成玩笑，一个笑话'), [])          # a joke is no laugh
        self.assertEqual(AC.smile_only({'en': 'a smirk', 'zh': '冷笑'}), ['smirk', '冷笑'])
        self.assertEqual(AC.smile_only('句末一个逗号'), [])

    def test_fields_outside_the_beat(self):
        src = load('worked_bakery.json')
        src['want']['@teo'] = {'en': 'to leave with her smile behind him', 'zh': '想带着她的微笑离开'}
        src['beats'][1]['say']['how'] = {'en': 'tells her warmly, laughing', 'zh': '温暖地告诉她，笑着'}
        src['beats'][3]['end'] = {'en': 'her grin over the dough', 'zh': '她对着面团咧嘴'}
        c = checks(build(src), 'F-SMILE')
        where = sorted(x[0] for x in c)
        self.assertIn('want.@teo', where)
        self.assertIn('beats[1].say.how', where)
        self.assertIn('beats[3].end', where)

    def test_smile_after_the_line_once(self):
        src = load('worked_bakery.json')
        src['beats'][1]['do'] = {'en': "@teo stops across the table from her, says it and smiles",
                                 'zh': '@teo 在桌子对面停下，说完微笑'}
        c = [x for x in checks(build(src), 'F-SMILE') if x[0].startswith('shot')]
        self.assertEqual(len(c), 1, c)
        src['beats'][1]['do'] = {'en': '@teo stops across the table from her, says it and laughs once',
                                 'zh': '@teo 在桌子对面停下，说完笑了一声'}
        c = [x for x in checks(build(src), 'F-SMILE') if x[0].startswith('shot')]
        self.assertTrue([x for x in c if 'after the line' in x[2]], c)


class DeliveryDamp(unittest.TestCase):
    """S-DAMP with speech v1 (the default): the acting skill's damping list in a delivery; the delivery prints as written."""

    def _how(self, how, lang='en'):
        src = load('worked_bakery.json')
        src['beats'][1]['say']['how'] = how
        return build(src, lang)

    def test_fires(self):
        for how in ('tells her coldly, eyes on her hands', 'tells her in a low voice, eyes on her hands',
                    'tells her, his voice flat, eyes on her hands', 'tells her word by word, eyes on her hands',
                    {'en': 'tells her dryly, eyes on her hands', 'zh': '干巴巴地告诉她，看着她的手'}):
            sc = self._how(how)
            c = checks(sc, 'S-DAMP')
            self.assertEqual(len(c), 1, (how, c))
            self.assertEqual(c[0][0], 'beats[1].say.how')
        sc = self._how({'zh': '冷冷地告诉她，看着她的手'}, 'zh')
        self.assertEqual(len(checks(sc, 'S-DAMP')), 1)
        sc = self._how('tells her coldly, eyes on her hands')
        self.assertIn('@teo tells her coldly, eyes on her hands: {', sc.text)        # printed as written

    def test_more_forms(self):
        for how in ('tells her, slow and low', 'asks her, low', 'says it low', 'tells her in a slow, weighted delivery',
                    'tells her at an even pace', 'tells her, every word clear'):
            self.assertEqual(len(checks(self._how(how), 'S-DAMP')), 1, how)
        both = {'en': 'tells her sharply, eyes on her hands', 'zh': '冷冷地告诉她，看着她的手'}
        self.assertEqual(checks(self._how(both), 'S-DAMP'), [])                # the en side prints in en
        self.assertEqual(len(checks(self._how(both, 'zh'), 'S-DAMP')), 1)     # the zh side prints in zh

    def test_silent(self):
        for how in ('tells her warmly, eyes on her hands', 'tells her warmly, her hands flat on the counter',
                    'tells her urgently over the cold coffee', 'tells her sharply, even now',
                    'tells her briskly across a low table', 'tells her warmly in the softly lit room',
                    'tells her urgently over the evenly spaced cups'):
            self.assertEqual(checks(self._how(how), 'S-DAMP'), [], how)
        self.assertEqual(checks(build(load('worked_bakery.json')), 'S-DAMP'), [])
        self.assertEqual(checks(build(load('worked_kitchen.json'), 'zh'), 'S-DAMP'), [])


class SpecVoice(unittest.TestCase):
    """The acting skill's Form A `people.<tag>.voice` goes into the spec's `people` record by record and wins over the
    bible's voice for this clip; a damping word in it is CHECK S-VOICE."""

    VOICE = {'en': "English with a Lisbon accent, rolled R's, about thirty, a little husky",
             'zh': '带里斯本口音的英语，卷舌的R，三十岁上下，略带沙哑'}

    def test_spec_voice_prints(self):
        src = load('worked_bakery.json')
        src['people']['@teo']['voice'] = self.VOICE
        sc = build(src)
        self.assertIn("English with a Lisbon accent, rolled R's, about thirty, a little husky", sc.text)
        self.assertNotIn('a light, slightly husky thirty-year-old voice', sc.text)
        self.assertFalse(checks(sc, 'F-SCHEMA') + checks(sc, 'S-VOICE'))
        self.assertFalse(errors(sc))
        self.assertIn('带里斯本口音的英语', build(src, 'zh').text)

    def test_spec_voice_over_bible(self):
        src = load('worked_bakery.json')
        bible = {'people': {'@teo': dict(src['people']['@teo'])}}
        src['people'] = {'@ines': src['people']['@ines'], '@teo': {'voice': self.VOICE}}    # Form A's record: voice only
        src['bible'] = bible
        sc = build(src)
        self.assertIn('rolled R', sc.text)
        self.assertNotIn('slightly husky thirty-year-old', sc.text)

    def test_damping_voice_checks(self):
        src = load('worked_bakery.json')
        src['people']['@teo']['voice'] = {'en': 'a low, dry voice, about thirty', 'zh': '低沉干涩的嗓音，三十岁上下'}
        c = checks(build(src), 'S-VOICE')
        self.assertTrue(c and 'low' in c[0][2] and 'dry' in c[0][2], c)


class StuntCut(unittest.TestCase):
    """The stunt fight camera cuts after an impact, on the stumble (the key event keeps 1.5 s before its cut; the fight
    skill cuts on the stumble), never on the impact."""

    def _spec(self):
        src = load('worked_bakery.json')
        src['fight'] = 'stunt'
        b = src['beats'][2]
        b['type'] = 'hit'
        b['contacts'] = 2
        b['contact'] = {'t': 11, 'on': '@ines', 'part': 'shoulder', 'cause': 'he will not hear it',
                        'end': 'she stumbles back a step'}
        b['do'] = {'en': '@teo shoves @ines hard in the shoulder at 11s, then again at 12.5s',
                   'zh': '11秒时 @teo 狠狠推了 @ines 的肩膀一下，12.5秒时又推了一下'}
        return src

    def test_lines(self):
        D = G.lib()['stunt']['dose']
        self.assertIn('each cut comes after an impact, on the stumble', D['en'])
        self.assertNotIn('comes on an impact', D['en'])
        self.assertIn('落在一次撞击之后', D['zh'])

    def test_prompt(self):
        en = build(self._spec()).text
        self.assertIn('each cut comes after an impact, on the stumble', en)
        zh = build(self._spec(), 'zh').text
        self.assertIn('每一次剪切都落在一次撞击之后', zh)
        self.assertNotIn('each cut comes after an impact', build(load('worked_bakery.json')).text)


class Description(unittest.TestCase):
    """the description: one clip, the neighbours by their exact name, Russian words, the validator's limits."""

    def test_description(self):
        with open(os.path.join(os.path.dirname(SCRIPTS), 'SKILL.md'), encoding='utf-8') as f:
            head = f.read().split('---')[1]
        d = re.search(r'^description: "(.*)"$', head, re.M).group(1)
        self.assertLessEqual(len(d), 1024)
        self.assertFalse(set('<>') & set(d))
        for name in ('cinedance-fight', 'cinedance-acting',
                     'cinedance-longtake', 'cinedance-character', 'cinedance-location'):
            self.assertIn(name, d)
        # local patch if1c: the Russian trigger words are no longer required in the description
        self.assertIn('NOT for fixing only the acting of a finished prompt', d)


if __name__ == '__main__':
    unittest.main(verbosity=2)
