#!/usr/bin/env python3
"""cd 1.2.5: a request and a delivery are made only from the build of the spec as it is now (standard library only; the
builds run in a temporary folder).

    python3 -I scripts/tests/test_stale_1_2_5.py

1. The same prompt text with another length or aspect is a new version: its settings and payload carry the new values,
   and hf_request.py exports them. A rebuild with nothing changed writes nothing.
2. A spec that changed and whose build was blocked: `deliver` copies nothing and hf_request.py writes no params (exit 3);
   the earlier <id>.final.* is named as the earlier delivery. --allow-stale gives the latest bundle as it was built.
3. A spec (or its acting file) that changed and was not built again is refused the same way.
4. A build that passes removes <id>.blocked.*, and a change that leaves the prompt and the call as they were (a key
   order, a space) needs one rebuild, which writes no new version, before it delivers.
5. A bundle with no stamp (built by an earlier engine) is delivered as before."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)

CAT = '一只橘猫坐在窗边，看着窗外的雨。'
TRAIN = '一列火车从窗外开过。'


class Folder:
    def __init__(self):
        self.d = tempfile.mkdtemp(prefix='stale_')
        self.out = os.path.join(self.d, 'out')
        with open(os.path.join(self.d, 'assets.json'), 'w') as f:
            f.write('{}')

    def spec(self, text=None, **kw):
        s = {'id': 'a', 'mode': 'pass', 'aspect': '16:9', 'dur': 5, 'lang': 'zh', 'brief': CAT, 'elements': []}
        s.update(kw)
        with open(os.path.join(self.d, 'a.json'), 'w', encoding='utf-8') as f:
            f.write(text if text is not None else json.dumps(s, ensure_ascii=False))

    def run(self, script, *args):
        env = dict(os.environ)
        env.pop('SCENE_REWRITE', None)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(SCRIPTS, script)] + list(args), cwd=self.d, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode('utf-8')

    def build(self, *args):
        return self.run('g40.py', 'build', 'a.json', *args)

    def deliver(self, *args):
        return self.run('g40.py', 'deliver', 'a.json', *args)

    def request(self, *args):
        code, txt = self.run('hf_request.py', 'a.json', '--assets', 'assets.json', '--write', 'req.json', *args)
        params = None
        if code == 0:
            with open(os.path.join(self.d, 'req.json'), encoding='utf-8') as f:
                params = json.load(f)
            os.remove(os.path.join(self.d, 'req.json'))
        return code, txt, params

    def read(self, name):
        with open(os.path.join(self.out, name), encoding='utf-8') as f:
            return f.read()

    def has(self, name):
        return os.path.exists(os.path.join(self.out, name))


class SettingsFollowTheSpec(unittest.TestCase):
    def test_length_and_aspect_change_with_the_same_text(self):
        f = Folder()
        f.spec()
        self.assertEqual(f.build('--fresh')[0], 0)
        self.assertEqual(f.request()[2]['duration'], 5)
        f.spec(dur=8, aspect='9:16')
        code, txt = f.build('--fresh')
        self.assertEqual(code, 0)
        self.assertIn('a_v2.prompt.txt', txt)
        st = json.loads(f.read('a_v2.settings.json'))
        self.assertEqual((st['duration'], st['aspect']), (8, '9:16'))
        pl = json.loads(f.read('a_v2.payload.json'))
        self.assertEqual((pl['duration'], pl['aspect_ratio']), (8, '9:16'))
        self.assertEqual(f.read('a_v2.prompt.txt'), f.read('a.prompt.txt'))
        self.assertIn('duration 5 → 8', f.read('a_v2.report.txt'))
        code, _, params = f.request()
        self.assertEqual((code, params['duration'], params['aspect_ratio']), (0, 8, '9:16'))
        # the first version keeps the call it was built for
        self.assertEqual(json.loads(f.read('a.settings.json'))['duration'], 5)

    def test_a_rebuild_with_nothing_changed_writes_nothing(self):
        f = Folder()
        f.spec()
        f.build()
        code, txt = f.build()
        self.assertEqual(code, 0)
        self.assertIn('unchanged:', txt)
        self.assertFalse(f.has('a_v2.prompt.txt'))


class OnlyTheBuildOfThisSpec(unittest.TestCase):
    def cat_then_blocked_train(self):
        f = Folder()
        f.spec()
        self.assertEqual(f.build()[0], 0)
        self.assertEqual(f.deliver()[0], 0)
        f.spec(brief=TRAIN, acting='missing.acting.json')
        self.assertEqual(f.build()[0], 3)
        self.assertTrue(f.has('a.blocked.prompt.txt'))
        return f

    def test_a_blocked_build_is_not_delivered(self):
        f = self.cat_then_blocked_train()
        code, txt = f.deliver()
        self.assertEqual(code, 3)
        self.assertIn('NOT delivered', txt)
        self.assertIn('blocked', txt)
        self.assertIn('earlier delivery', txt)
        self.assertEqual(f.read('a.final.prompt.txt').strip(), CAT)       # untouched, and named as the earlier one
        code, txt, params = f.request()
        self.assertEqual(code, 3)
        self.assertIn('NO request written', txt)
        self.assertIsNone(params)
        self.assertFalse(os.path.exists(os.path.join(f.d, 'req.json')))

    def test_allow_stale_gives_the_latest_bundle_and_says_so(self):
        f = self.cat_then_blocked_train()
        code, txt = f.deliver('--allow-stale')
        self.assertEqual(code, 0)
        self.assertIn('--allow-stale', txt)
        code, txt, params = f.request('--allow-stale')
        self.assertEqual((code, params['prompt'].strip()), (0, CAT))
        self.assertIn('as it was built', txt)

    def test_a_changed_spec_that_was_not_built_again(self):
        f = Folder()
        f.spec()
        f.build()
        f.spec(brief=TRAIN)
        code, txt = f.deliver()
        self.assertEqual(code, 3)
        self.assertIn('a.json changed after a.prompt.txt was built', txt)
        self.assertFalse(f.has('a.final.prompt.txt'))
        self.assertEqual(f.request()[0], 3)

    def test_a_spec_the_schema_refuses_is_not_delivered_from_the_old_build(self):
        f = Folder()
        f.spec()
        f.build()
        f.spec(text=json.dumps({'id': 'a', 'mode': 'pass', 'aspect': '16:9', 'dur': 5, 'lang': 'zh', 'brief': TRAIN,
                                'elements': {}}, ensure_ascii=False))
        self.assertEqual(f.build()[0], 2)                         # the schema: nothing is written, not even a blocked file
        self.assertNotEqual(f.deliver()[0], 0)
        code, txt, params = f.request()
        self.assertEqual(code, 3)
        self.assertIsNone(params)

    def test_a_changed_acting_file(self):
        f = Folder()
        f.spec()
        f.build()
        # the stamp names the acting file once the spec does; a spec that starts to name one has changed
        f.spec(acting='a.acting.json')
        code, txt = f.deliver()
        self.assertEqual(code, 3)
        self.assertIn('a.acting.json (missing)', txt)

    def test_the_fixed_spec_builds_and_delivers(self):
        f = self.cat_then_blocked_train()
        f.spec(brief=TRAIN)
        code, txt = f.build()
        self.assertEqual(code, 0)
        self.assertFalse(f.has('a.blocked.prompt.txt'))           # a build that passed removes the blocked files
        self.assertFalse(f.has('a.blocked.settings.json'))
        self.assertEqual(f.deliver()[0], 0)
        self.assertEqual(f.read('a.final.prompt.txt').strip(), TRAIN)
        self.assertEqual(f.request()[2]['prompt'].strip(), TRAIN)

    def test_back_to_the_text_of_the_earlier_build(self):
        f = self.cat_then_blocked_train()
        f.spec()                                                  # the cat again: the same text as the first build
        code, txt = f.build()
        self.assertEqual(code, 0)
        self.assertIn('unchanged:', txt)
        self.assertFalse(f.has('a.blocked.prompt.txt'))
        self.assertEqual(f.deliver()[0], 0)

    def test_spaces_and_key_order_do_not_count(self):
        f = Folder()
        f.spec()
        f.build()
        s = {'elements': [], 'brief': CAT, 'lang': 'zh', 'dur': 5, 'aspect': '16:9', 'mode': 'pass', 'id': 'a'}
        f.spec(text=json.dumps(s, ensure_ascii=False, indent=4))
        self.assertEqual(f.deliver()[0], 0)

    def test_a_change_outside_the_prompt_needs_one_rebuild(self):
        f = Folder()
        f.spec()
        f.build()
        f.spec(rewrite='advise')                                  # the default, written out: the same prompt and call
        self.assertEqual(f.deliver()[0], 3)
        code, txt = f.build()
        self.assertIn('unchanged:', txt)
        self.assertFalse(f.has('a_v2.prompt.txt'))
        self.assertEqual(f.deliver()[0], 0)

    def test_a_bundle_with_no_stamp_is_delivered_as_before(self):
        f = Folder()
        f.spec()
        f.build()
        os.remove(os.path.join(f.out, 'a.spec.md5'))
        f.spec(brief=TRAIN)
        self.assertEqual(f.deliver()[0], 0)
        self.assertEqual(f.request()[0], 0)


if __name__ == '__main__':
    unittest.main()
