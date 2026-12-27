#!/usr/bin/env python3
"""Tests of the 1.6.0 rules (22.11, the live handheld fight camera; standard library only).

    python3 -I -B tests/test_live_camera_22_11.py

Each rule is checked both ways on a copy of examples/garage_trap.cards.json (clean under 1.6.0): the FIX fires on a
card that breaks it (FIRES) and stays quiet on the clean cards (QUIET)."""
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
EX = os.path.join(SKILL, 'examples')


def base():
    with open(os.path.join(EX, 'garage_trap.cards.json'), encoding='utf-8') as f:
        return json.load(f)


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='fight_live_')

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

    def built(self, spec):
        out = os.path.join(self.tmp, 'out.json')
        code, log = self.run_fb(spec, '--out', out)
        self.assertEqual(code, 0, log)
        with open(out, encoding='utf-8') as f:
            return json.load(f)

    # QUIET: the clean example passes every 1.6.0 rule
    def test_quiet_clean(self):
        code, out = self.run_fb(base(), '--check')
        self.assertEqual(code, 0, out)
        for k in ('K-SHOT', 'K-EVENTS', 'K-CUTS', 'K-SIZE', 'K-PEAK', 'K-ANGLE', 'K-CAMERA'):
            self.assertNotIn('FIX ' + k, out)

    # FIRES: a shot of 5 s (K-SHOT) and fewer than 10 cuts per 30 s (K-CUTS)
    def test_fires_long_shot_and_cuts(self):
        s = base()
        # 1.6.2: the example gained a 2 s `listen` card (8 shots in 18 s); without it, 6 shots in 16 s as before
        s['exchanges'] = [c for c in s['exchanges'] if c.get('type') != 'listen']
        s['dur'] = sum(c['t'] for c in s['exchanges'])
        a, b = s['exchanges'][0], s['exchanges'][1]
        a['t'] = a['t'] + b['t']
        del s['exchanges'][1]
        code, out = self.run_fb(s, '--check')
        self.assertEqual(code, 2, out)
        self.assertIn('FIX K-SHOT exchanges[0]', out)
        self.assertIn('FIX K-CUTS', out)

    # FIRES: three events in one shot (K-EVENTS)
    def test_fires_three_events(self):
        s = base()
        c = next(x for x in s['exchanges'] if x.get('blows') and len(x['blows']) == 2)
        c['env'] = [c['blows'][-1]['t'], 'the van door bangs in its frame', '面包车的门在门框里哐地一震']
        c['blows'][-1]['t'] = c['blows'][-1]['t']
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-EVENTS', out)

    # FIRES: every shot medium (K-SIZE); QUIET: the default sizes give 30 % close or tight (1.6.2; 1.6.0: chest or closer)
    def test_size(self):
        s = base()
        for c in s['exchanges']:
            c['frame'] = 'medium'
            c.pop('force', None)
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-SIZE', out)
        sizes = [b['force'].get('size') for b in self.built(base())['beats']]
        self.assertNotIn('wide', sizes)
        self.assertGreaterEqual(sum(x in ('close', 'tight') for x in sizes), 0.3 * len(sizes))

    # FIRES: two profile shots (K-ANGLE); QUIET: one is allowed
    def test_angle(self):
        s = base()
        hits = [c for c in s['exchanges'] if c.get('code') or c.get('blows')]
        hits[0]['angle'] = 'two_profile'
        code, out = self.run_fb(s, '--check')
        self.assertNotIn('FIX K-ANGLE', out)
        hits[1]['angle'] = 'profile'
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-ANGLE', out)

    # FIRES: a peak in medium, and a peak card that also holds the crash (K-PEAK)
    def test_peak(self):
        s = base()
        pk = next(c for c in s['exchanges'] if c.get('peak'))
        pk['frame'] = 'medium'
        code, out = self.run_fb(s, '--check')
        self.assertIn('the peak blow plays close or tight', out)
        s = base()
        pk = next(c for c in s['exchanges'] if c.get('peak'))
        pk['env'] = [pk.get('contact') or pk['blows'][-1]['t'], 'his back thuds into the white car', '他的后背砸在白色的车上']
        code, out = self.run_fb(s, '--check')
        self.assertIn('gets its own shot', out)

    # FIRES: a still shot, a static regime, the opener (K-CAMERA); QUIET: the built spec is handheld
    def test_camera(self):
        for mod in (lambda s: s['exchanges'][0].__setitem__('force', {'still': True}),
                    lambda s: s['exchanges'][0].__setitem__('force', {'move': 'locked'}),
                    lambda s: s.__setitem__('regime', 'static'),
                    lambda s: s.__setitem__('opener', True)):
            s = base()
            mod(s)
            code, out = self.run_fb(s, '--check')
            self.assertIn('FIX K-CAMERA', out)
        self.assertEqual(self.built(base()).get('regime'), 'handheld')

    # FIRES: anchor seconds (one "at Ns" per do, the rest "then"); QUIET: `seconds: "all"` keeps every second
    def test_seconds(self):
        two = lambda b: [x for x in b['beats'] if x.get('contacts', 0) == 2]
        with open(os.path.join(EX, 'dock_fight.cards.json'), encoding='utf-8') as f:
            dock = json.load(f)
        b = self.built(dock)
        self.assertTrue(two(b), 'dock_fight has a shot of two contacts')
        for x in two(b):
            self.assertEqual(x['do']['en'].count('at '), 1, x['do'])
            self.assertIn('then ', x['do']['en'])
            self.assertIn('紧接着', x['do']['zh'])
        s = copy.deepcopy(dock)
        s['seconds'] = 'all'
        for x in two(self.built(s)):
            self.assertNotIn('then ', x['do']['en'])

    # QUIET: the default angle of a hand blow is three-quarter, never a profile
    def test_default_angle(self):
        s = base()
        for c in s['exchanges']:
            c.pop('angle', None)
        for x in self.built(s)['beats']:
            if x.get('contacts') and x['force'].get('size') != 'full':
                self.assertEqual(x['force'].get('angle'), 'three_quarter', x)


if __name__ == '__main__':
    unittest.main(verbosity=2)
