#!/usr/bin/env python3
"""Regression tests for the fixes of 21.11 (standard library only; nothing is written to disk, the cards build in memory).

    python3 -I -B tests/test_fixes_21_11.py

5. Metres: the lint counted only "metres" ("2 m tall" did not count) and its fix line did not say what it wanted. It now
   counts "2 m" and "4.5m" as sizes too, and the line says how many it found and how to write one.
6. Article: a place that starts with "the", "a" or "an" read "a real the ..." (and "a real 1950s the ...").
7. "nothing": the lint failed "nothing" as a negation even where it says the place is empty or still ("nothing moves",
   "nothing but dunes and sky", "shelves that hold nothing", "a table with nothing on it"). Any other "nothing" still fails.
20. Animal words: a place named after an animal ("the fish warehouses", "two cattle barns", "the fish markets") failed as
    an animal ("a fish market" and "the horse stables" passed before and still do); an animal itself ("a fish on the slab",
    "gulls over the yard", "a horse yards from the gate") still fails. Known limit: "yards" before above / behind / beyond
    is read as a place ("cattle yards behind a fence"), so "gulls yards above the roof" passes.
21. "back wall": the rule (a wall facing the camera) is for the inside of a place (a room or a hall in the corner form, a
    passage, a vehicle, a cave); outdoors ("the rear wall of the restaurant" on a car park) it failed too.
22. "room" in a hall: a hall whose place says "reading room" was linted as a room card and failed for the room's opening;
    the opening check now yields to the hall form card_build.py writes ("looking diagonally across the hall into its far
    corner"); the corner picture and the corner closing are still checked.

Each case is checked both ways: the fix acts where the bug was (FIRES) and leaves every other card as it was (QUIET).
LC_SCRIPTS=<a scripts folder> runs the same tests against another copy of the scripts (an older one fails the FIRES cases)."""
import copy
import json
import os
import re
import sys
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.environ.get('LC_SCRIPTS') or os.path.join(SKILL, 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import card_build as B  # noqa: E402
import card_lint as L  # noqa: E402

with open(os.path.join(SKILL, 'references', 'specs.json'), encoding='utf-8') as fh:
    SPECS = {s['id']: s for s in json.load(fh)}


def spec(sid='farmyard_day', **kw):
    s = copy.deepcopy(SPECS[sid])
    s.update(kw)
    return s


def fails(s):
    return L.lint(B.build(s), 'seedream')[1]


def first_sentence(s):
    return B.build(s).split('\n')[0]


class Metres(unittest.TestCase):
    # farmyard_day with every size of its map in "m": the card keeps "metres" only for the camera height and the clear floor
    CENTRE_M = ('15 m away, the barn of rust-brown corrugated iron, 6 m tall at the ridge, its sliding door half open on a '
                'black doorway 3 m wide with straw bales inside')

    def test_fires_sizes_in_m_count(self):
        s = spec(centre=self.CENTRE_M)
        s.pop('clear_m', None)
        text = B.build(s)
        self.assertEqual(len(re.findall(r'\bmetres\b', text)), 2)
        self.assertEqual(L.lint(text, 'seedream')[1], [])

    def test_fires_height_in_m_counts(self):
        card = B.build(spec())
        text = re.sub(r'\b(\d+(?:\.\d+)?) metres above\b', r'\1 m above', card)
        self.assertNotEqual(text, card)
        self.assertEqual(L.lint(text, 'seedream')[1], [])

    def test_fires_the_fix_line_says_what_it_wants(self):
        text = re.sub(r'\b\w+ metres\b(?! above)', 'some way', B.build(spec()))     # only the camera height is left
        msg = [f for f in L.lint(text, 'seedream')[1] if f.startswith('fewer than three sizes')]
        self.assertEqual(len(msg), 1)
        self.assertIn('1 found', msg[0])
        self.assertIn('"metres" or "m"', msg[0])

    def test_quiet_film_time_and_lens_numbers_are_not_sizes(self):
        one = re.sub(r'\b\w+ metres\b(?! above)', 'some way', B.build(spec()))     # the camera height and the 35mm film
        def found(text):
            msg = [f for f in L.lint(text, 'seedream')[1] if f.startswith('fewer than three sizes')]
            return re.search(r'(\d+) found', msg[0]).group(1) if msg else None
        self.assertEqual(found(one), '1')
        noise = one.replace('Heat haze softens', 'At 11 pm, for 5 min, a 35 mm frame: heat haze softens', 1)
        noise = noise.replace('Photographed on 35mm', "I'm photographed on 35mm", 1)
        self.assertEqual(found(noise), '1')
        self.assertEqual(found(one.replace('In the centre,', 'In the centre, 2 m from a 4.5m post,', 1)), None)

    def test_quiet_too_few_sizes_still_fail(self):
        s = spec(centre='the barn of rust-brown corrugated iron, its sliding door half open on a black doorway')
        s.pop('clear_m', None)
        self.assertTrue(any(f.startswith('fewer than three sizes in metres') for f in fails(s)))


class Article(unittest.TestCase):
    def test_fires_on_a_leading_article(self):
        for place in ('the working farmyard in dry hill country', 'The working farmyard in dry hill country',
                      'a working farmyard in dry hill country', 'an old working farmyard in dry hill country'):
            head = first_sentence(spec(place=place))
            self.assertNotRegex(head, r'\ba real,? (?:the|a|an)\b', place)
            self.assertIn('of a real ' + re.sub(r'^(?:the|a|an) ', '', place, flags=re.I), head)
        head = first_sentence(spec(place='the working farmyard in dry hill country', era='1950s'))
        self.assertIn('of a real 1950s working farmyard in dry hill country,', head)
        room = first_sentence(spec('back_kitchen_dawn', place='the lived-in narrow kitchen at the back of a brick terraced house'))
        self.assertIn('of a real 1930s lived-in narrow kitchen at the back of a brick terraced house', room)

    def test_quiet_on_words_that_only_start_like_an_article(self):
        for place in ('theatre yard behind the opera house', 'anchorage for river barges', 'attic workshop',
                      'The Hague tram depot', 'A Coruña harbour front'):
            self.assertIn('of a real ' + place, first_sentence(spec(place=place)), place)
        for sid, s in SPECS.items():
            self.assertNotRegex(B.build(s).split('\n')[0], r'\ba real,? (?:the|a|an)\b', sid)


class Nothing(unittest.TestCase):
    def test_fires_nothing_that_says_the_place_is_empty(self):
        for air in ('still, dry air: nothing moves and nothing stirs in the yard',
                    'still air, nothing but dust hanging in the sun',
                    'dry air over a trough that holds nothing',
                    'still air over a cart with nothing on it',
                    'still air; nothing else stands in the yard'):
            self.assertEqual(fails(spec(air=air)), [], air)

    def test_quiet_any_other_nothing_and_other_negations_still_fail(self):
        for air in ('there is nothing to see in the yard', 'still air, nothing of the old signs is left',
                    'still air, nothing remains of the roof', 'still air, nothing is left of the old signs',
                    'still air and no people'):
            self.assertTrue(any(f.startswith('negative words') for f in fails(spec(air=air))), air)


class AnimalNamedPlace(unittest.TestCase):
    def test_fires_a_place_named_after_an_animal(self):
        for left in ('a row of old fish warehouses in dark stone, 6 metres tall', 'two cattle barns of red timber, 7 metres tall',
                     'the shuttered fish markets, 5 metres tall', 'the fish wharf of black timber, 2 metres above the water',
                     'the empty cattle yards behind a rail fence, 1.5 metres tall'):
            with self.subTest(left=left):
                self.assertEqual(fails(spec(left=left)), [])

    def test_quiet_animals_and_the_places_that_passed_before(self):
        for left in ('the covered fish market, 5 metres tall', 'the long horse stables of grey stone, 4 metres tall'):
            with self.subTest(left=left):
                self.assertEqual(fails(spec(left=left)), [])
        for left in ('a fish on the slab of the trough', 'gulls over the yard by the gate post', 'two horses in the yard',
                     'a dog asleep by the gate post', 'a horse yards from the gate post', 'a fox a few yards away'):
            with self.subTest(left=left):
                self.assertTrue(any(f.startswith('an animal before the last paragraph') for f in fails(spec(left=left))))


class BackWallOutdoors(unittest.TestCase):
    def test_fires_outdoors(self):
        for s in (spec(left="the barn's back wall of corrugated iron, 6 metres tall"),
                  spec(place='pithead yard of an old coal mine', left="the engine house's back wall of red brick"),
                  spec('crossroads_night', place='side-street crossroads by an old railway tunnel',
                       left='the back wall of a grey five-storey block'),
                  spec(left="the farmhouse's rear wall of white stone"),
                  spec('crossroads_night', left='the rear wall of a grey five-storey block, its plain grey metal shutter closed')):
            with self.subTest(sid=s['id'], left=s['left']):
                self.assertEqual(fails(s), [])

    def test_quiet_inside_a_place_the_rule_stays(self):
        cases = [(spec('back_kitchen_dawn', right='the old white gas cooker against the back wall'), 'back wall'),
                 (spec('station_hall_dawn', right='a row of heavy wooden benches along the far wall'), 'far wall'),
                 (spec('steamer_passage_night', right='a steel locker against the rear wall of a cabin, 2 metres tall'),
                  'rear wall'),
                 (spec('lisbon_taxi', place='wheelhouse of a small fishing boat', short='wheelhouse',
                       right='the chart table by the rear wall, 1 metre wide'), 'rear wall'),
                 (spec('two_suns_shore', place='deep cave', what='a deep cave in red rock',
                       centre='the back wall of the cave, 9 metres high'), 'back wall')]
        for s, word in cases:
            with self.subTest(sid=s['id'], place=s['place']):
                self.assertTrue(any(f.startswith('"%s" is drawn facing the camera' % word) for f in fails(s)))


class RoomWordInAHall(unittest.TestCase):
    def test_fires_a_hall_named_a_room(self):
        for place, hour in (('reading room of an old public library under a glass roof', None),
                            ("reading room of St. Mary's library", None),
                            ('reading room of an old public library', 'at 6 a.m. in winter')):
            s = spec('station_hall_dawn', place=place, **({'hour': hour} if hour else {}))
            text = B.build(s)
            with self.subTest(place=place, hour=hour):
                self.assertIn('looking diagonally across the hall into its far corner', text.split('\n')[0])   # the hall form
                self.assertEqual(L.lint(text, 'seedream')[1], [])

    def test_quiet_room_checks_stay(self):
        text = B.build(spec('back_kitchen_dawn'))
        self.assertEqual(L.lint(text, 'seedream')[1], [])
        broken = text.replace('taken from one corner of the room diagonally across into the opposite corner', 'taken from the door')
        self.assertTrue(any(f.startswith('a room card opens on the corner view') for f in L.lint(broken, 'seedream')[1]))
        # a hall-form card named a room still needs the corner picture and the corner closing of card_build.py
        hall = B.build(spec('station_hall_dawn', place='reading room of an old public library'))
        broken = hall.replace('Both walls run away from the corner at an angle; ', '')
        self.assertTrue(any(f.startswith('a room card closes with') for f in L.lint(broken, 'seedream')[1]))


if __name__ == '__main__':
    unittest.main(verbosity=2)
