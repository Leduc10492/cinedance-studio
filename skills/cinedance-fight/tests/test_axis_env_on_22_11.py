#!/usr/bin/env python3
"""Tests of the 1.6.1 rules (22.11: the line between the fighters, a fall into the place, the face that takes the blow;
standard library only).

    python3 -I -B tests/test_axis_env_on_22_11.py

On copies of examples/garage_trap.cards.json (clean under 1.6.1; @mei and @tomas stand still between the two cars, the
line between them runs across the card's view at y 5.6 m; the set-ups A, B, C stand on the card's side of it). The test
adds two set-ups on the far side, F and G. Each rule is checked both ways: it acts where it should (FIRES) and stays
quiet where it should not (QUIET).
FB_SCRIPTS=<a scripts folder> runs the same tests against another copy of the scripts (1.6.0 fails the FIRES cases and
the pinned side of test_quiet_same_side)."""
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
LINE_Y = 5.6            # the line between @mei and @tomas; the card's camera at y 0
PEAK, CRASH = 5, 6      # garage_trap: the peak (a palm heel under the chin) and the crash into the van (`env` only)


def base(far=True):
    with open(os.path.join(EX, 'garage_trap.cards.json'), encoding='utf-8') as f:
        s = json.load(f)
    if far:
        s['place']['setups']['F'] = {'en': 'by the concrete pillar, back toward the cars', 'zh': '水泥柱旁，回望两辆车',
                                     'at': [-0.8, 8.6], 'facing': 165}
        s['place']['setups']['G'] = {'en': 'by the stair door, back toward the cars', 'zh': '楼梯门旁，回望两辆车',
                                     'at': [0.8, 8.6], 'facing': -165}
    return s


def centre(place, key):
    plan = place['plan']
    if key in plan['spots']:
        return plan['spots'][key]['at']
    m = plan['marks'][key]
    if 'at' in m:
        return m['at']
    a, b = m.get('line') or m['box']
    return [(a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0]


class AxisEnvOn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='fight_axis_')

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
            return json.load(f), log

    # ---------------------------------------------------------------- B-AXIS / B-SIDE: one side of the line

    # QUIET: no forced set-up, no `cross`: the builder leaves the line to the engine
    def test_quiet_no_setup(self):
        b, log = self.built(base())
        self.assertNotIn('K-AXIS', log)
        self.assertNotIn('line_side', b.get('blocking') or {})
        self.assertNotIn('cross', b.get('blocking') or {})

    # QUIET: forced set-ups on one side stay as written; the side is pinned with a key on that side of the line
    def test_quiet_same_side(self):
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][1]['setup'] = 'C'
        b, log = self.built(s)
        self.assertEqual([x['force'].get('setup') for x in b['beats'][:2]], ['B', 'C'])
        self.assertNotIn('cross', b['blocking'])
        self.assertNotIn('dropped', log)
        ls = b['blocking'].get('line_side')
        self.assertTrue(ls, log)
        self.assertLess(centre(s['place'], ls)[1], LINE_Y, ls)      # the card's side, where B and C stand

    # QUIET: the spec's own line_side is kept as written
    def test_quiet_own_line_side(self):
        s = base()
        s['exchanges'][0]['setup'] = 'F'
        s['blocking']['line_side'] = 'pillar'
        b, log = self.built(s)
        self.assertEqual(b['blocking']['line_side'], 'pillar')
        self.assertEqual(b['beats'][0]['force'].get('setup'), 'F')

    # FIRES: a forced set-up across the line from the shot before, with no motive, is dropped (the engine picks one on
    # the kept side), and no cross is written
    def test_fires_unmotivated_dropped(self):
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][1]['setup'] = 'F'
        b, log = self.built(s)
        self.assertEqual(b['beats'][0]['force'].get('setup'), 'B')
        self.assertNotIn('setup', b['beats'][1]['force'])
        self.assertIn('NOTE K-AXIS exchanges[1]: set-up F stands across the line', log)
        self.assertIn('dropped', log)
        self.assertNotIn('cross', b['blocking'])
        self.assertLess(centre(s['place'], b['blocking']['line_side'])[1], LINE_Y)

    # FIRES: across the line on the peak: a motivated cross, written as the engine's blocking.cross; the side flips after
    # it, so the crash from the new side stays as forced
    def test_fires_peak_cross(self):
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][PEAK]['setup'] = 'F'
        s['exchanges'][CRASH]['setup'] = 'G'
        b, log = self.built(s)
        self.assertEqual(b['blocking'].get('cross'), [PEAK], log)
        self.assertEqual(b['beats'][PEAK]['force'].get('setup'), 'F')
        self.assertEqual(b['beats'][CRASH]['force'].get('setup'), 'G')
        self.assertIn('the peak crosses it', log)

    # FIRES: a whip round or a body driven into the place motivates the cross too (the same shot with neither is dropped)
    def test_fires_turn_motive(self):
        for end, why in ((["@tomas's head snaps back and he spins round with it", '@tomas 的头往后一仰，整个人跟着转了一圈'],
                          'the turn crosses it'),
                         (["@tomas's head snaps back and he stumbles back into the grey van", '@tomas 的头往后一仰，往后跌撞，撞上灰色面包车'],
                          'the body driven into the place crosses it')):
            s = base()
            s['exchanges'][0]['setup'] = 'B'
            s['exchanges'][1]['setup'] = 'F'
            s['exchanges'][1]['reaction'] = end
            b, log = self.built(s)
            self.assertEqual(b['blocking'].get('cross'), [1], log)
            self.assertIn(why, log)

    # FIRES: one deliberate cross per 15 s: back over the line on the crash is a second cross in 16 s, so it is dropped
    def test_fires_budget(self):
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][PEAK]['setup'] = 'F'
        s['exchanges'][CRASH]['setup'] = 'C'
        b, log = self.built(s)
        self.assertEqual(b['blocking'].get('cross'), [PEAK], log)
        self.assertNotIn('setup', b['beats'][CRASH]['force'])
        self.assertIn('the crossings of this clip are spent', log)
        # a card that asks takes the clip's one crossing: the peak's own crossing is then spent
        s['exchanges'][CRASH]['cross'] = True
        b, log = self.built(s)
        self.assertEqual(b['blocking'].get('cross'), [CRASH], log)
        self.assertNotIn('setup', b['beats'][PEAK]['force'])
        # cards that ask cross beyond it: `cross: true` on both
        s['exchanges'][PEAK]['cross'] = True
        b, log = self.built(s)
        self.assertEqual(b['blocking'].get('cross'), [PEAK, CRASH], log)
        self.assertEqual([b['beats'][PEAK]['force'].get('setup'), b['beats'][CRASH]['force'].get('setup')], ['F', 'C'])

    # FIRES: `cross: true` on an unmotivated shot crosses there; QUIET: `cross: false` on the peak keeps the side
    def test_card_cross_flag(self):
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][1]['setup'] = 'F'
        s['exchanges'][1]['cross'] = True
        b, log = self.built(s)
        self.assertEqual(b['blocking'].get('cross'), [1], log)
        self.assertEqual(b['beats'][1]['force'].get('setup'), 'F')
        s = base()
        s['exchanges'][0]['setup'] = 'B'
        s['exchanges'][PEAK]['setup'] = 'F'
        s['exchanges'][PEAK]['cross'] = False
        b, log = self.built(s)
        self.assertNotIn('cross', b['blocking'])
        self.assertNotIn('setup', b['beats'][PEAK]['force'])
        s['exchanges'][PEAK]['cross'] = 'yes'
        code, out = self.run_fb(s, '--check')
        self.assertEqual(code, 2, out)
        self.assertIn('cross: true', out)

    # ---------------------------------------------------------------- K-ENV: a fall into the place is a hit on it

    # FIRES: a card that is only a hit on the place, with no `type`, builds as `confront` (1.6.0: FIX K-CONTACTS, a hit
    # beat with no blow) and counts as a hit on the place
    def test_fires_env_only_card(self):
        s = base()
        del s['exchanges'][CRASH]['type']
        b, log = self.built(s)
        self.assertEqual(b['beats'][CRASH]['type'], 'confront')
        self.assertEqual(b['beats'][CRASH]['force'].get('size'), 'full')
        self.assertNotIn('K-CONTACTS', log)
        self.assertNotIn('K-ENV', log)          # two hits on the place in 16 s (the car door, the van)

    # FIRES: a fall or a drive into a thing of the place counts with no `env` (the receiver's answer, a `detail` beat);
    # QUIET: a stumble across the floor is no hit on the place
    def test_fires_into_place_counts(self):
        s = base()
        s['exchanges'][3].pop('env')            # one hit on the place left: the van; 16 s needs two
        code, out = self.run_fb(s, '--check')
        self.assertIn('FIX K-ENV', out)
        q = copy.deepcopy(s)
        q['exchanges'][1]['reaction'] = ["@tomas's head snaps back and he stumbles back into the grey van",
                                         '@tomas 的头往后一仰，往后跌撞，撞上灰色面包车']
        code, out = self.run_fb(q, '--check')
        self.assertEqual(code, 0, out)
        self.assertIn('counted as hits on the place', out)
        self.assertIn('exchanges[1] (van)', out)
        q = copy.deepcopy(s)
        q['exchanges'][CRASH] = {'type': 'detail', 'attacker': '@tomas', 't': 2, 'frame': 'full',
                                 'do': ['@tomas falls back against the side of the grey van and slides down it',
                                        '@tomas 往后倒在灰色面包车的侧面，顺着车身滑下去']}
        q['exchanges'][3]['env'] = s['exchanges'][3].get('env') or base()['exchanges'][3]['env']
        code, out = self.run_fb(q, '--check')
        self.assertEqual(code, 0, out)
        self.assertIn('exchanges[6] (van)', out)
        q = copy.deepcopy(s)
        q['exchanges'][1]['reaction'] = ["@tomas's head snaps back and he stumbles back across the concrete floor",
                                         '@tomas 的头往后一仰，往后跌撞着退过水泥地']
        code, out = self.run_fb(q, '--check')
        self.assertIn('FIX K-ENV', out)
        self.assertNotIn('counted as hits on the place', out)

    # ---------------------------------------------------------------- force.on: the face that takes the blow

    # FIRES: the peak and a close / tight hit frame the receiver; QUIET: a chest hit (the engine's call), a grab, a
    # confront and a medium hit get no `on`
    def test_force_on(self):
        b, log = self.built(base())
        for x in b['beats']:
            fo = x['force']
            if x['type'] == 'hit' and (x.get('peak') or fo.get('size') in ('close', 'tight')):
                self.assertEqual(fo.get('on'), x['to'], x)
            else:
                self.assertNotIn('on', fo, x)
        self.assertEqual(b['beats'][PEAK]['force'].get('on'), '@tomas')
        s = base()
        s['exchanges'][0]['frame'] = 'medium'
        b, _ = self.built(s)
        self.assertNotIn('on', b['beats'][0]['force'])

    # QUIET: no `on` where the receiver is unclear (a counted blow by the partner), in pad work, or over the card's own
    def test_force_on_quiet(self):
        s = base()
        c = s['exchanges'][1]
        c['blows'][0]['by'] = '@tomas'
        c['blows'][0]['contact'] = True
        c['blows'][0]['on'] = ['face', '脸']
        c['blows'][0]['reaction'] = ["@mei's head turns with it", '@mei 的头跟着一偏']
        b, log = self.built(s)
        self.assertNotIn('on', b['beats'][1]['force'], log)
        s = base()
        s['pads'] = True
        s.pop('stunt', None)
        b, _ = self.built(s)
        self.assertEqual(b.get('fight'), 'pads')
        self.assertFalse([x for x in b['beats'] if 'on' in x['force']])
        s = base()
        s['exchanges'][PEAK]['force'] = {'on': '@mei'}
        b, _ = self.built(s)
        self.assertEqual(b['beats'][PEAK]['force'].get('on'), '@mei')


if __name__ == '__main__':
    unittest.main(verbosity=2)
