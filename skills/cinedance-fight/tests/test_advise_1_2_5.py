#!/usr/bin/env python3
"""Tests of 1.2.5 (intent first; standard library only).

    python3 -I -B tests/test_advise_1_2_5.py

Under `rewrite: "advise"` a rule of taste prints as ADVICE and the spec is written with the design as it stands; a
field the builder cannot read and the stage-combat rules still stop the build; `rewrite: "fix"` is the builder as
shipped."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.environ.get('FB_SCRIPTS') or os.path.join(SKILL, 'scripts')
EX = os.path.join(SKILL, 'examples')


def base():
    with open(os.path.join(EX, 'garage_trap.cards.json'), encoding='utf-8') as f:
        return json.load(f)


def long_still_shot(mode):
    """the user's design: the first two cards as one shot, held on a still camera"""
    s = base()
    s['exchanges'] = [c for c in s['exchanges'] if c.get('type') != 'listen']
    a, b = s['exchanges'][0], s['exchanges'][1]
    a['t'] = a['t'] + b['t']
    a['force'] = dict(a.get('force') or {}, still=True)
    del s['exchanges'][1]
    s['dur'] = sum(c['t'] for c in s['exchanges'])
    s['rewrite'] = mode
    return s


class Advise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='fight_advise_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_fb(self, spec, *args, env=None):
        p = os.path.join(self.tmp, 'cards.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False)
        e = dict(os.environ)
        e.pop('SCENE_REWRITE', None)
        e.update(env or {})
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, 'fight_build.py'), p] + list(args),
                           capture_output=True, text=True, cwd=SKILL, env=e)
        return r.returncode, r.stdout + r.stderr

    def test_taste_is_advice_and_the_spec_is_written(self):
        out = os.path.join(self.tmp, 'out.json')
        code, log = self.run_fb(long_still_shot('advise'), '--out', out)
        self.assertEqual(code, 0, log)
        self.assertIn('ADVICE K-SHOT exchanges[0]', log)
        self.assertIn('ADVICE K-CUTS', log)
        self.assertIn('ADVICE K-CAMERA exchanges[0]', log)
        self.assertTrue(log.count('ADVICE (') == 1, log)
        self.assertNotIn('FIX ', log)
        with open(out, encoding='utf-8') as f:
            built = json.load(f)
        self.assertEqual(len(built['beats']), len(long_still_shot('advise')['exchanges']))
        self.assertEqual(built['beats'][0]['t'], long_still_shot('advise')['exchanges'][0]['t'])
        self.assertTrue(built['beats'][0]['force'].get('still'))

    def test_fix_mode_is_the_builder_as_shipped(self):
        code, log = self.run_fb(long_still_shot('fix'), '--check')
        self.assertEqual(code, 2, log)
        self.assertIn('FIX K-SHOT exchanges[0]', log)
        self.assertNotIn('ADVICE', log)

    def test_the_cards_field_wins_over_the_environment(self):
        code, log = self.run_fb(long_still_shot('advise'), '--check', env={'SCENE_REWRITE': 'fix'})
        self.assertEqual(code, 0, log)
        code, log = self.run_fb(long_still_shot('fix'), '--check', env={'SCENE_REWRITE': 'advise'})
        self.assertEqual(code, 2, log)

    def test_the_environment_sets_the_mode(self):
        s = long_still_shot('advise')
        del s['rewrite']
        self.assertEqual(self.run_fb(s, '--check', env={'SCENE_REWRITE': 'fix'})[0], 2)
        self.assertEqual(self.run_fb(s, '--check', env={'SCENE_REWRITE': 'advise'})[0], 0)

    def test_an_unknown_code_still_stops(self):
        s = base()
        s['rewrite'] = 'advise'
        s['exchanges'][0]['code'] = 'NOSUCH-99'
        code, log = self.run_fb(s, '--check')
        self.assertEqual(code, 2, log)
        self.assertIn('FIX K-CODE', log)

    def test_a_minor_still_stops(self):
        s = base()
        s['rewrite'] = 'advise'
        who = sorted(s['people'])[0]
        s['people'][who]['age'] = 'about 15'
        code, log = self.run_fb(s, '--check')
        self.assertEqual(code, 2, log)
        self.assertIn('FIX K-ADULT people.%s' % who, log)

    def test_an_animal_has_no_age_rule(self):
        s = base()
        s['rewrite'] = 'advise'
        who = sorted(s['people'])[0]
        s['people'][who].pop('age', None)
        s['people'][who]['kind'] = 'animal'
        code, log = self.run_fb(s, '--check')
        self.assertNotIn('K-ADULT', log)

    def test_the_clean_example_has_no_advice(self):
        s = base()
        s['rewrite'] = 'advise'
        code, log = self.run_fb(s, '--check')
        self.assertEqual(code, 0, log)
        self.assertNotIn('ADVICE', log)


if __name__ == '__main__':
    unittest.main()
