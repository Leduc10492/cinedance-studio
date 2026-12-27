"""CineDance 1.2.1 (6.12.2026): the acting always goes through cinedance-acting's builder (acting_pass.py).
The laundry take showed why: the acting written by hand in the spec printed a feeling label ("用手上的活压住难过") and a
loose breath act ("停了一口气") that played as a heavy sigh; the builder finds 28 FIXes in that hand-written acting.

    python3 -I scripts/tests/test_cinedance_1_2_1.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import acting_pass as AP  # noqa: E402
import g40 as G  # noqa: E402


def load(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f:
        return json.load(f)


class ActingPass(unittest.TestCase):
    def setUp(self):
        self.env = os.environ.pop('SCENE_ACTING', None)
        self.dir = tempfile.mkdtemp()
        self.spec = load('fixture_cd_1_2_1_laundry.json')
        self.acting = load('fixture_cd_1_2_1_laundry.acting.json')
        with open(os.path.join(self.dir, self.spec['acting']), 'w', encoding='utf-8') as f:
            json.dump(self.acting, f, ensure_ascii=False)

    def tearDown(self):
        if self.env is not None:
            os.environ['SCENE_ACTING'] = self.env
        shutil.rmtree(self.dir, ignore_errors=True)

    def codes(self, errs):
        return [e['code'] for e in errs]

    def test_clean_acting_merges_form_a(self):
        out, errs, _ = AP.run(self.spec, self.dir, 'zh')
        self.assertEqual(errs, [])
        self.assertNotIn('acting', out)
        self.assertNotIn('plays', out)
        self.assertIn('tactic', out['tasks']['@xiaoman'])
        self.assertTrue(out['beats'][2].get('say'))
        self.assertNotIn('act', out['beats'][2]['say'][0])          # compact-only fields never reach the engine
        self.assertEqual(out['beats'][2]['do'], self.spec['beats'][2]['do'])   # the scene keeps its skeleton

    def test_hand_acting_blocks_and_writes_stub(self):
        hand = copy.deepcopy(self.spec)
        hand.pop('acting')
        hand['want'] = {'@xiaoman': {'en': 'to end it cleanly', 'zh': '想干干净净地了结'}}
        hand['plays'] = {'@xiaoman': {'en': 'with chores over hurt', 'zh': '用手上的活压住难过'}}
        hand['beats'][2]['leak'] = {'en': 'at 8.6s her hands stop on the shirt collar for a breath',
                                    'zh': '8.6秒时她的手在衬衫领口上停了一口气'}
        _, errs, _ = AP.run(hand, self.dir, 'zh')
        self.assertEqual(errs[0]['code'], 'A-HAND')
        self.assertTrue(os.path.exists(os.path.join(self.dir, 'laundry_B12.acting.json')))
        self.assertIn('A-BUILD', self.codes(errs))                 # the builder's FIXes come with it (A-TASK here)

    def test_stub_never_overwrites(self):
        p = os.path.join(self.dir, 'laundry_B12.acting.json')
        with open(p, 'w') as f:
            f.write('{"mine": true}')
        hand = copy.deepcopy(self.spec)
        hand.pop('acting')
        hand['want'] = {'@xiaoman': {'en': 'to end it cleanly', 'zh': '想干干净净地了结'}}
        AP.run(hand, self.dir, 'zh')
        with open(p) as f:
            self.assertEqual(f.read(), '{"mine": true}')

    def test_builder_fix_blocks(self):
        bad = copy.deepcopy(self.acting)
        bad['beats'][2]['say']['zh'] = '对着衬衫平平地应了一句，最后一个词往下落'     # a damping word, no colour
        with open(os.path.join(self.dir, self.spec['acting']), 'w', encoding='utf-8') as f:
            json.dump(bad, f, ensure_ascii=False)
        _, errs, _ = AP.run(self.spec, self.dir, 'zh')
        self.assertTrue(errs)
        self.assertTrue(all(c == 'A-BUILD' for c in self.codes(errs)))

    def test_acting_and_hand_fields_together_block(self):
        both = copy.deepcopy(self.spec)
        both['beats'][1]['by'] = {'en': 'at 3s sets the bag down', 'zh': '3秒时放下纸袋'}
        _, errs, _ = AP.run(both, self.dir, 'zh')
        self.assertEqual(self.codes(errs), ['A-BUILD'])
        self.assertIn('beats[1].by', errs[0]['msg'])

    def test_skeleton_in_acting_file_blocks(self):
        bad = copy.deepcopy(self.acting)
        bad['beats'][1]['t'] = 6
        with open(os.path.join(self.dir, self.spec['acting']), 'w', encoding='utf-8') as f:
            json.dump(bad, f, ensure_ascii=False)
        _, errs, _ = AP.run(self.spec, self.dir, 'zh')
        self.assertIn('belong', errs[0]['msg'])

    def test_scene_without_acting_passes(self):
        bare = copy.deepcopy(self.spec)
        bare.pop('acting')
        out, errs, _ = AP.run(bare, self.dir, 'zh')
        self.assertEqual(errs, [])
        self.assertIs(out, bare)

    def test_build_prints_no_feeling_label(self):
        sc = G.build_one(self.spec, self.dir, lang='zh', out=os.path.join(self.dir, 'out'), dry=True, quiet=True)
        self.assertFalse(sc.lint_errors)
        for word in ('难过', '压住', '一口气'):
            self.assertNotIn(word, sc.text)


if __name__ == '__main__':
    unittest.main()
