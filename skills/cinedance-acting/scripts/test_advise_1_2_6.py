#!/usr/bin/env python3
"""cd 1.2.6: run alone, the acting builder reads the shared `rewrite` switch (standard library only).

    python3 -I -B scripts/test_advise_1_2_6.py

Under "advise" a rule of craft is an ADVICE line on stderr and Form A is written; under "fix" it is a FIX and nothing
is written (the shipped behaviour). The file's own `rewrite` wins over the environment. A spec the builder cannot
read stops in every mode."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(HERE, 'acting_build.py')

# a want with no task: A-TASK, a rule of craft
SPEC = {'id': 'adv', 'people': {'@a': {'want': 'to get the letter back from @b'}, '@b': {}},
        'beats': [{'type': 'talk', 'who': '@a', 'to': '@b', 't': 4, 'do': '@a holds the door with one hand'}]}


def run(spec, env_mode=None, *args):
    d = tempfile.mkdtemp(prefix='actadv_')
    p = os.path.join(d, 'adv.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(spec, f, ensure_ascii=False)
    env = dict(os.environ)
    env.pop('SCENE_REWRITE', None)
    if env_mode:
        env['SCENE_REWRITE'] = env_mode
    r = subprocess.run([sys.executable, '-I', '-B', BUILDER, p, '--form', 'a', '--out', os.path.join(d, 'o')] + list(args),
                       capture_output=True, text=True, env=env, timeout=60)
    return r, os.path.join(d, 'o', 'adv.form_a.json')


class Alone(unittest.TestCase):
    def test_fix_is_as_shipped(self):
        r, fa = run(SPEC, 'fix')
        self.assertEqual(r.returncode, 2)
        self.assertIn('FIX A-', r.stdout)
        self.assertFalse(os.path.exists(fa))

    def test_advise_writes_form_a(self):
        r, fa = run(SPEC, 'advise')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('ADVICE A-', r.stderr)
        self.assertNotIn('FIX A-', r.stdout)
        self.assertTrue(os.path.exists(fa))
        with open(fa, encoding='utf-8') as f:
            json.load(f)

    def test_the_default_is_the_engines(self):
        with open(os.path.join(HERE, '..', '..', 'cinedance-scene', 'scripts', 'engine_defaults.json'), encoding='utf-8') as f:
            mode = json.load(f).get('rewrite')
        r, fa = run(SPEC)
        self.assertEqual(r.returncode, 0 if mode == 'advise' else 2)

    def test_the_files_own_field_wins(self):
        r, fa = run(dict(SPEC, rewrite='fix'), 'advise')
        self.assertEqual(r.returncode, 2)
        r, fa = run(dict(SPEC, rewrite='advise'), 'fix')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_spec_that_cannot_be_read_stops(self):
        r, fa = run(dict(SPEC, nosuchfield=1), 'advise')
        self.assertEqual(r.returncode, 2)
        self.assertIn('unknown top-level field', r.stderr)

    def test_every_fix_is_one_advice(self):
        fix, _ = run(SPEC, 'fix')
        adv, _ = run(SPEC, 'advise')
        fixes = sorted(ln[4:] for ln in fix.stdout.splitlines() if ln.startswith('FIX '))
        advice = sorted(ln[7:] for ln in adv.stderr.splitlines() if ln.startswith('ADVICE A-'))
        self.assertTrue(fixes)
        self.assertEqual(fixes, advice)


if __name__ == '__main__':
    unittest.main()
