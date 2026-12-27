#!/usr/bin/env python3
"""Tests of 1.2.5 (intent first; standard library only).

    python3 -I -B scripts/test_advise_1_2_5.py

Under "advise" a rule of taste prints as ADVICE and the prompts are built as the card says; a card the builder cannot
read and a real person's face still stop; "fix" is the builder as shipped."""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import creature_build as C  # noqa: E402


def card(stem):
    with open(os.path.join(HERE, '..', 'examples', 'cards', stem), encoding='utf-8') as fh:
        return json.load(fh)


class Advise(unittest.TestCase):
    def test_taste_is_advice_and_the_prompts_are_built(self):
        for name, stem, change, code in C._mutations():
            if not C.TASTE.match(code):
                continue
            c = copy.deepcopy(card({'A': 'A_sturgeon_dowager.json', 'B': 'B_saiga_warden.json'}[stem]))
            change(c)
            p, errs, warns = C.run_checks(c, mode='advise')
            self.assertIsNotNone(p, '%s: %s' % (name, errs))
            self.assertEqual(errs, [], name)
            self.assertTrue(any(w.startswith('ADVICE ' + code) for w in warns), '%s: %s' % (name, warns))
            p2, errs2, _ = C.run_checks(c, mode='fix')
            self.assertTrue(any(e.startswith(code) for e in errs2), name)

    def test_the_rest_still_stops(self):
        for name, stem, change, code in C._mutations():
            if C.TASTE.match(code):
                continue
            c = copy.deepcopy(card({'A': 'A_sturgeon_dowager.json', 'B': 'B_saiga_warden.json'}[stem]))
            change(c)
            _, errs, _ = C.run_checks(c, mode='advise')
            self.assertTrue(any(e.startswith(code) for e in errs), '%s: %s' % (name, errs))

    def test_the_cards_field_sets_the_mode(self):
        c = card('B_saiga_warden.json')
        c['wear'] = c['wear'][:1]
        c['rewrite'] = 'advise'
        self.assertEqual(C.run_checks(c)[1], [])
        c['rewrite'] = 'fix'
        self.assertTrue(C.run_checks(c)[1])

    def test_no_hands_is_a_count(self):
        c = card('B_saiga_warden.json')
        c['hands'] = 'none: the forelimbs end in hooves'
        self.assertFalse(any(e.startswith('HANDS_COUNT') for e in C.run_checks(c, mode='fix')[1]))

    def test_a_clean_card_is_the_same_in_both_modes(self):
        c = card('A_sturgeon_dowager.json')
        a, b = C.run_checks(c, mode='advise'), C.run_checks(c, mode='fix')
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1], [])


if __name__ == '__main__':
    unittest.main()
