#!/usr/bin/env python3
"""cd 1.2.6: what hf_request.py sends is what the spec says and what was delivered (standard library only; the builds
run in a temporary folder).

    python3 -I scripts/tests/test_request_1_2_6.py

1. The spec's `resolution` is in the request; --resolution wins and the line says so; a spec that states none sends
   none and a line says the platform's default applies. --no-audio sets generate_audio to false.
2. When <id>.final.* (the delivery) is not the latest build, no request is written (exit 3) until the spec is
   delivered again; --latest uses the latest build and says so. With no delivery the request is made as before.
3. Called with an id, the spec the stamp names is looked up beside the build folder and checked; when it is not there
   the request is refused.
4. A bundle with no stamp is used, and the line says it was not checked (deliver says the same).
5. A rebuild that leaves the prompt and the call as they were writes the settings file and the shot list again when
   they differ, and nothing when they do not.
6. An assets file in another form, or one that cannot be read, is named in one line (exit 2)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)

CAT = '一只橘猫坐在窗边，看着窗外的雨。'
SNOW = '一只橘猫坐在窗边，看着窗外的雪。'


class Folder:
    def __init__(self, assets='{}'):
        self.d = tempfile.mkdtemp(prefix='req_')
        self.out = os.path.join(self.d, 'out')
        with open(os.path.join(self.d, 'assets.json'), 'w') as f:
            f.write(assets)

    def spec(self, **kw):
        s = {'id': 'a', 'mode': 'pass', 'aspect': '16:9', 'dur': 5, 'lang': 'zh', 'brief': CAT, 'elements': []}
        s.update(kw)
        with open(os.path.join(self.d, 'a.json'), 'w', encoding='utf-8') as f:
            f.write(json.dumps(s, ensure_ascii=False))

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

    def request(self, *args, target='a.json'):
        code, txt = self.run('hf_request.py', target, '--assets', 'assets.json', '--write', 'req.json', *args)
        params = None
        rp = os.path.join(self.d, 'req.json')
        if os.path.exists(rp):
            with open(rp, encoding='utf-8') as f:
                params = json.load(f)
            os.remove(rp)
        return code, txt, params

    def path(self, name):
        return os.path.join(self.out, name)

    def read(self, name):
        with open(self.path(name), encoding='utf-8') as f:
            return f.read()


class ResolutionAndAudio(unittest.TestCase):
    def test_the_specs_resolution_is_in_the_request(self):
        f = Folder()
        f.spec(resolution='720p')
        f.build()
        code, txt, p = f.request()
        self.assertEqual((code, p['resolution']), (0, '720p'))

    def test_the_flag_wins_and_says_so(self):
        f = Folder()
        f.spec(resolution='720p')
        f.build()
        code, txt, p = f.request('--resolution', '480p')
        self.assertEqual((code, p['resolution']), (0, '480p'))
        self.assertIn('the spec says 720p', txt)

    def test_a_spec_with_no_resolution_sends_none_and_says_so(self):
        f = Folder()
        f.spec()
        f.build()
        code, txt, p = f.request()
        self.assertEqual(code, 0)
        self.assertNotIn('resolution', p)
        self.assertIn('no resolution in the request', txt)

    def test_no_audio(self):
        f = Folder()
        f.spec()
        f.build()
        self.assertTrue(f.request()[2]['generate_audio'])
        self.assertFalse(f.request('--no-audio')[2]['generate_audio'])


class TheDeliveryIsWhatIsRequested(unittest.TestCase):
    def delivered_then_rebuilt(self):
        f = Folder()
        f.spec()
        f.build()
        self.assertEqual(f.deliver()[0], 0)
        f.spec(brief=SNOW)
        self.assertEqual(f.build()[0], 0)
        return f

    def test_a_build_after_the_delivery_is_not_requested(self):
        f = self.delivered_then_rebuilt()
        code, txt, p = f.request()
        self.assertEqual(code, 3)
        self.assertIsNone(p)
        self.assertIn('a.final.* (the delivery) and the latest build a_v2 differ in the prompt', txt)

    def test_deliver_again_then_request(self):
        f = self.delivered_then_rebuilt()
        self.assertEqual(f.deliver()[0], 0)
        code, txt, p = f.request()
        self.assertEqual((code, p['prompt'].strip()), (0, SNOW))

    def test_latest_uses_the_new_build_and_says_so(self):
        f = self.delivered_then_rebuilt()
        code, txt, p = f.request('--latest')
        self.assertEqual((code, p['prompt'].strip()), (0, SNOW))
        self.assertIn('a.final.* is an earlier build', txt)

    def test_a_delivery_with_other_settings(self):
        f = Folder()
        f.spec()
        f.build()
        f.deliver()
        f.spec(dur=8)
        f.build()
        code, txt, p = f.request()
        self.assertEqual(code, 3)
        self.assertIn('the settings of the call', txt)

    def test_no_delivery_yet(self):
        f = Folder()
        f.spec()
        f.build()
        self.assertEqual(f.request()[0], 0)


class CalledWithAnId(unittest.TestCase):
    def test_the_spec_is_found_and_checked(self):
        f = Folder()
        f.spec()
        f.build()
        code, txt, p = f.request(target='a')
        self.assertEqual((code, p['duration']), (0, 5))
        f.spec(dur=8)                                             # changed, not built again
        code, txt, p = f.request(target='a')
        self.assertEqual(code, 3)
        self.assertIsNone(p)
        self.assertIn('a.json changed after a.prompt.txt was built', txt)

    def test_a_spec_that_is_not_beside_the_build_folder(self):
        f = Folder()
        f.spec()
        f.build()
        os.rename(os.path.join(f.d, 'a.json'), os.path.join(f.d, 'moved.json'))
        code, txt, p = f.request(target='a')
        self.assertEqual(code, 3)
        self.assertIn('Pass the spec file', txt)
        self.assertEqual(f.request('--allow-stale', target='a')[0], 0)


class NoStamp(unittest.TestCase):
    def test_an_unstamped_bundle_is_used_and_named(self):
        f = Folder()
        f.spec()
        f.build()
        os.remove(f.path('a.spec.md5'))
        code, txt = f.deliver()
        self.assertEqual(code, 0)
        self.assertIn('has no stamp', txt)
        self.assertIn('NOT checked', txt)
        code, txt, p = f.request()
        self.assertEqual(code, 0)
        self.assertIn('has no stamp', txt)

    def test_a_stamped_bundle_says_nothing_about_it(self):
        f = Folder()
        f.spec()
        f.build()
        self.assertNotIn('stamp', f.deliver()[1])
        self.assertNotIn('stamp', f.request()[1])


class TheFilesBesideThePrompt(unittest.TestCase):
    def test_an_old_settings_file_is_written_again(self):
        f = Folder()
        f.spec()
        f.build()
        st = json.loads(f.read('a.settings.json'))
        want = dict(st)
        st['shots'] = 99                                          # as an earlier engine left it
        with open(f.path('a.settings.json'), 'w', encoding='utf-8') as fh:
            json.dump(st, fh)
        with open(f.path('a.shots.md'), 'w', encoding='utf-8') as fh:
            fh.write('old\n')
        code, txt = f.build()
        self.assertEqual(code, 0)
        self.assertIn('unchanged:', txt)
        self.assertFalse(os.path.exists(f.path('a_v2.prompt.txt')))
        self.assertEqual(json.loads(f.read('a.settings.json')), want)
        self.assertNotEqual(f.read('a.shots.md'), 'old\n')
        self.assertIn('written again from this build', f.read('a.report.txt'))

    def test_nothing_is_written_when_nothing_differs(self):
        f = Folder()
        f.spec()
        f.build()
        names = ('a.settings.json', 'a.shots.md', 'a.refs.txt', 'a.prompt.txt', 'a.spec.md5')
        before = {n: os.stat(f.path(n)).st_mtime_ns for n in names}
        f.build()
        self.assertEqual({n: os.stat(f.path(n)).st_mtime_ns for n in names}, before)
        self.assertNotIn('written again', f.read('a.report.txt'))


class TheAssetsFile(unittest.TestCase):
    def test_a_flat_map_is_named(self):
        f = Folder(assets='{"@cat": "11111111-aaaa"}')
        f.spec()
        f.build()
        code, txt, p = f.request()
        self.assertEqual(code, 2)
        self.assertIn('Each tag needs an object', txt)
        self.assertIn('@cat', txt)
        self.assertNotIn('Traceback', txt)

    def test_a_missing_file_is_named(self):
        f = Folder()
        f.spec()
        f.build()
        os.remove(os.path.join(f.d, 'assets.json'))
        code, txt, p = f.request()
        self.assertEqual(code, 2)
        self.assertIn('could not be read', txt)
        self.assertNotIn('Traceback', txt)


if __name__ == '__main__':
    unittest.main()
