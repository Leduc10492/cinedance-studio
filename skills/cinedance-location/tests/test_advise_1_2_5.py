#!/usr/bin/env python3
"""Tests of 1.2.5 (intent first; standard library only).

    python3 -I -B tests/test_advise_1_2_5.py

Under "advise" a rule of taste (a spec check or a lint line) prints as advice and the card passes; the card's
structure, a brand and a medium the builder cannot write still stop; "fix" is the builder as shipped."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, 'scripts')


def kitchen():
    with open(os.path.join(SKILL, 'references', 'specs.json'), encoding='utf-8') as fh:
        return copy.deepcopy([s for s in json.load(fh) if s['id'] == 'back_kitchen_dawn'][0])


class Advise(unittest.TestCase):
    def run_cb(self, spec, mode):
        d = tempfile.mkdtemp(prefix='loc_advise_')
        p = os.path.join(d, 'spec.json')
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(spec, fh, ensure_ascii=False)
        e = dict(os.environ, SCENE_REWRITE=mode)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, 'card_build.py'), p, '--out', os.path.join(d, 'cards')],
                           capture_output=True, text=True, env=e)
        f = os.path.join(d, 'cards', '%s.txt' % spec['id'])
        text = None
        if os.path.exists(f):
            with open(f, encoding='utf-8') as fh:
                text = fh.read()
        return r.returncode, r.stdout + r.stderr, text

    def test_a_spec_rule_of_taste(self):
        s = kitchen()
        s['palette'] = s['palette'][:2]
        code, out, text = self.run_cb(s, 'advise')
        self.assertEqual(code, 0, out)
        self.assertIn('advice: palette', out)
        self.assertTrue(text and s['palette'][1] in text)
        code, out, text = self.run_cb(s, 'fix')
        self.assertEqual(code, 2, out)
        self.assertIsNone(text)

    def test_a_lint_rule_of_taste(self):
        s = kitchen()
        s['right'] = s['right'] + ', a grey cat asleep on the lino beside it'
        code, out, text = self.run_cb(s, 'advise')
        self.assertEqual(code, 0, out)
        self.assertIn('OK  ', out)
        self.assertIn('advice: an animal', out)
        self.assertIn('a grey cat asleep', text)
        code, out, text = self.run_cb(s, 'fix')
        self.assertEqual(code, 1, out)
        self.assertIn('FAIL', out)

    def test_the_specs_field_wins(self):
        s = kitchen()
        s['palette'] = s['palette'][:2]
        s['rewrite'] = 'advise'
        self.assertEqual(self.run_cb(s, 'fix')[0], 0)

    def test_a_brand_still_fails(self):
        s = kitchen()
        s['right'] = 'the old white gas cooker with a steel kettle and a Coca-Cola crate'
        code, out, _ = self.run_cb(s, 'advise')
        self.assertEqual(code, 1, out)

    def test_a_missing_field_still_stops(self):
        s = kitchen()
        del s['light']
        self.assertEqual(self.run_cb(s, 'advise')[0], 2)

    def test_a_drawn_medium_is_named_and_sent_to_the_hand_route(self):
        s = kitchen()
        s['medium'] = 'drawn'
        code, out, text = self.run_cb(s, 'advise')
        self.assertEqual(code, 2, out)
        self.assertIn('written by hand', out)
        self.assertIsNone(text)

    def test_a_clean_card_is_the_same_in_both_modes(self):
        a, b = self.run_cb(kitchen(), 'advise'), self.run_cb(kitchen(), 'fix')
        self.assertEqual(a[2], b[2])
        self.assertEqual((a[0], b[0]), (0, 0))
        self.assertNotIn('advice:', a[1])


if __name__ == '__main__':
    unittest.main()
