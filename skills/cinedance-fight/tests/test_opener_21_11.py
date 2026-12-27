#!/usr/bin/env python3
"""Regression tests for the opener fix of 21.11 (standard library only; the cards go to a temporary folder that is removed).

    python3 -I -B tests/test_opener_21_11.py

higgsfield-scene-prompt-skill builds with no service opener by default: the first story shot starts at 0 s. The lint
of fight_build.py kept beat 1's events 2 s after the clip's start (1 s opener + 1 s), so a fight could not attack in its
first two seconds. Now beat 1 keeps 1 s after the clip's start, like every other beat after its cut; a spec with the
opener on, read as the engine reads it (`opener` or `blocking.opener`: true or an object; false in either place wins),
keeps the old 2 s.

Each case is checked both ways: the fix acts where the bug was (FIRES) and leaves every other spec as it was (QUIET).
1.6.0 (22.11): a fight takes no opener (FIX K-CAMERA: the opener is a locked wide) and the first card is a 2 s shot, so the
early attack sits at +1.0 s; the opener cases now expect K-CAMERA instead of the old 2 s window.
FB_SCRIPTS=<a scripts folder> runs the same tests against another copy of the scripts (an older one fails the FIRES cases)."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ['SCENE_REWRITE'] = 'fix'     # 1.2.5: these suites check the rules as FIXes; test_advise_1_2_5.py checks ADVICE
SKILL = os.path.dirname(HERE)
SCRIPTS = os.environ.get('FB_SCRIPTS') or os.path.join(SKILL, 'scripts')
EXAMPLES = os.path.join(SKILL, 'examples')


def load(name):
    with open(os.path.join(EXAMPLES, name), encoding='utf-8') as f:
        return json.load(f)


class Opener(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='fight_opener_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_fb(self, spec, *args):
        p = os.path.join(self.tmp, 'cards.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, 'fight_build.py'), p] + list(args),
                           capture_output=True, text=True, cwd=SKILL)
        return r.returncode, r.stdout + r.stderr

    @staticmethod
    def early(spec, sec):
        """dock_fight with beat 1's read and contact moved to `sec`."""
        s = copy.deepcopy(spec)
        c = s['exchanges'][0]
        c['read'][0] = sec
        c['contact'] = sec
        return s

    def window_fix_on_beat1(self, out):
        return any('K-WINDOW' in ln and 'exchanges[0]' in ln for ln in out.splitlines())

    # FIRES: a first contact at 1.0 s passes with the opener off (the default; 1.6.0: the first card is a 2 s shot)
    def test_fires_early_attack_passes(self):
        code, out = self.run_fb(self.early(load('dock_fight.cards.json'), 1.0), '--check')
        self.assertFalse(self.window_fix_on_beat1(out), out)
        self.assertEqual(code, 0, out)

    # 1.6.0: with the opener on, the fight is refused (K-CAMERA) and beat 1 keeps the old 2 s window
    def test_quiet_opener_on_keeps_2s(self):
        for where, on in (('top', True), ('top', {'setup': 'A'}), ('top', {'pref': 'W'}), ('blocking', True),
                          ('blocking', {'setup': 'A'})):
            s = self.early(load('dock_fight.cards.json'), 1.4)
            if where == 'top':
                s['opener'] = on
            else:
                s.setdefault('blocking', {})['opener'] = on
            code, out = self.run_fb(s, '--check')
            self.assertTrue(self.window_fix_on_beat1(out), (where, on, out))
            self.assertIn('FIX K-CAMERA opener', out)
            self.assertEqual(code, 2, out)

    # FIRES: `false` in either place keeps the opener off, as in the engine (an older lint kept 2 s here too)
    def test_quiet_false_wins(self):
        s = self.early(load('dock_fight.cards.json'), 1.0)
        s['opener'] = True
        s.setdefault('blocking', {})['opener'] = False
        code, out = self.run_fb(s, '--check')
        self.assertFalse(self.window_fix_on_beat1(out), out)
        self.assertNotIn('K-CAMERA', out)
        self.assertEqual(code, 0, out)

    # QUIET: an event under 1 s after the clip's start still fails, opener or not
    def test_quiet_under_1s_fails(self):
        for on in (None, False):
            s = self.early(load('dock_fight.cards.json'), 0.8)
            if on is not None:
                s['opener'] = on
            code, out = self.run_fb(s, '--check')
            self.assertTrue(self.window_fix_on_beat1(out), (on, out))

    # QUIET: the worked examples build byte for byte as shipped
    def test_quiet_examples_unchanged(self):
        for n in ('dock_fight', 'garage_trap', 'courtyard_staff'):
            out = os.path.join(self.tmp, n + '.json')
            code, log = self.run_fb(load(n + '.cards.json'), '--out', out)
            self.assertEqual(code, 0, log)
            with open(out, encoding='utf-8') as a, open(os.path.join(EXAMPLES, n + '.json'), encoding='utf-8') as b:
                self.assertEqual(a.read(), b.read(), n)


if __name__ == '__main__':
    unittest.main(verbosity=2)
