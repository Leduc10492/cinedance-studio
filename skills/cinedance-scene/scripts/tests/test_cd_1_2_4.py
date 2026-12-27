#!/usr/bin/env python3
"""Regression tests for CineDance 1.2.4 (standard library only).

    python3 -I scripts/tests/test_cd_1_2_4.py

1.2.4 (the owner: "the plugin is too slow"; "an asset that exists is @-referenced only, a picture is attached only
when there is no asset"):
  - the report on screen lists only MUST FIX (ERROR, QUESTION, ASSET) in full; CHECKs and NOTES are one count line
    each; the full report always goes to out/<id>.report.txt; --verbose prints it;
  - `g40.py set FILE PATH VALUE` edits fields in place (a text field stays text; --unset; an index outside a list
    stops with exit 2);
  - `hf_request.py` binds each tag once: an asset by `<<<id>>>` with nothing attached, else its media as
    @ImageN / @VideoN in refs order; a tag with neither stops it (exit 2)."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.environ.get('SPW_SCRIPTS') or os.path.dirname(HERE)
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import g40 as G  # noqa: E402
import hf_request as H  # noqa: E402

FIX = 'fixture_cd_1_2_1_laundry'


def run(fn, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = fn(argv)
    return code, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for ext in ('.json', '.acting.json'):
            shutil.copy(os.path.join(HERE, FIX + ext), os.path.join(self.d, FIX + ext))
        self.spec = os.path.join(self.d, FIX + '.json')
        with open(self.spec, encoding='utf-8') as fh:
            self.sid = json.load(fh)['id']
        self.full = G.REPORT_FULL

    def tearDown(self):
        G.REPORT_FULL = self.full
        shutil.rmtree(self.d, ignore_errors=True)


class Report(Base):
    def test_brief_and_file(self):
        G.REPORT_FULL = False
        code, out = run(G.main, ['build', self.spec])
        self.assertEqual(code, 0, out)
        self.assertIn('MUST FIX (', out)
        self.assertNotIn('  CHECK ', out)
        self.assertNotIn('FIX BEFORE DELIVERING', out)
        rep = [f for f in os.listdir(os.path.join(self.d, 'out')) if f.endswith('.report.txt')]
        self.assertEqual(len(rep), 1)
        with open(os.path.join(self.d, 'out', rep[0]), encoding='utf-8') as fh:
            full = fh.read()
        self.assertIn('FIX BEFORE DELIVERING', full)
        n = full.count('\n  CHECK ')
        if n:
            self.assertIn('CHECKS (%d, advisory' % n, out)
            self.assertIn('full report:', out)

    def test_verbose(self):
        code, out = run(G.main, ['build', self.spec, '--verbose'])
        self.assertEqual(code, 0, out)
        self.assertIn('FIX BEFORE DELIVERING', out)


class SetField(Base):
    def test_set_keeps_text_and_unsets(self):
        code, out = run(G.main, ['set', self.spec, 'beats[0].force.view', '47', 'treatment.mood', '"雨后"'])
        self.assertEqual(code, 0, out)
        with open(self.spec, encoding='utf-8') as fh:
            s = json.load(fh)
        self.assertEqual(s['beats'][0]['force']['view'], 47)       # a new field takes the JSON value
        self.assertEqual(s['treatment']['mood'], '雨后')
        run(G.main, ['set', self.spec, 'beats[0].force.view', '"47"'])
        run(G.main, ['set', self.spec, 'beats[0].force.view', '29'])
        with open(self.spec, encoding='utf-8') as fh:
            self.assertEqual(json.load(fh)['beats'][0]['force']['view'], '29')   # a text field stays text
        code, out = run(G.main, ['set', self.spec, '--unset', 'beats[0].force.view'])
        self.assertEqual(code, 0, out)
        with open(self.spec, encoding='utf-8') as fh:
            self.assertNotIn('view', json.load(fh)['beats'][0]['force'])

    def test_outside_list(self):
        code, out = run(G.main, ['set', self.spec, 'beats[99].do', 'x'])
        self.assertEqual(code, 2)
        self.assertIn('outside the list', out)


class Binding(Base):
    def test_one_binding_per_tag(self):
        G.REPORT_FULL = False
        self.assertEqual(run(G.main, ['build', self.spec])[0], 0)
        name = H.latest_bundle(os.path.join(self.d, 'out'), self.sid)
        tags = H.ref_order(os.path.join(self.d, 'out', name + '.refs.txt'))
        self.assertTrue(tags)
        reg = {t: ({'asset': 'a-%d' % i} if i == 0 else {'media': 'm-%d' % i, 'kind': 'image'}) for i, t in enumerate(tags)}
        rp = os.path.join(self.d, 'assets.json')
        with open(rp, 'w', encoding='utf-8') as fh:
            json.dump(reg, fh)
        wp = os.path.join(self.d, 'req.json')
        code, out = run(H.main, [self.spec, '--assets', rp, '--write', wp])
        self.assertEqual(code, 0, out)
        with open(wp, encoding='utf-8') as fh:
            req = json.load(fh)
        vals = [m['value'] for m in req.get('medias', [])]
        self.assertNotIn('a-0', vals)                      # an asset is never attached as well
        self.assertIn('<<<a-0>>>', req['prompt'])
        self.assertNotIn(tags[0], req['prompt'])
        used = [t for t in tags[1:] if 'm-%d' % tags.index(t) in vals]
        for k, t in enumerate(used, 1):
            self.assertNotIn(t, req['prompt'])
        self.assertIn('@Image1', req['prompt'])

    def test_a_chinese_character_ends_a_tag(self):          # 1.2.5: "@tag的脸" is the tag and then the text
        G.REPORT_FULL = False
        self.assertEqual(run(G.main, ['build', self.spec])[0], 0)
        out = os.path.join(self.d, 'out')
        name = H.latest_bundle(out, self.sid)
        tags = H.ref_order(os.path.join(out, name + '.refs.txt'))
        pp = os.path.join(out, name + '.prompt.txt')
        with open(pp, encoding='utf-8') as fh:
            text = fh.read()
        with open(pp, 'w', encoding='utf-8') as fh:
            fh.write(text + '\n' + tags[0] + '的脸在画面左侧。')
        rp = os.path.join(self.d, 'assets.json')
        with open(rp, 'w', encoding='utf-8') as fh:
            json.dump({t: {'media': 'm-%d' % i, 'kind': 'image'} for i, t in enumerate(tags)}, fh)
        wp = os.path.join(self.d, 'req.json')
        code, out_ = run(H.main, [self.spec, '--assets', rp, '--write', wp])
        self.assertEqual(code, 0, out_)
        with open(wp, encoding='utf-8') as fh:
            self.assertIn('@Image1的脸在画面左侧。', json.load(fh)['prompt'])

    def test_missing(self):
        G.REPORT_FULL = False
        run(G.main, ['build', self.spec])
        rp = os.path.join(self.d, 'assets.json')
        with open(rp, 'w', encoding='utf-8') as fh:
            json.dump({}, fh)
        code, out = run(H.main, [self.spec, '--assets', rp])
        self.assertEqual(code, 2)
        self.assertIn('no asset and no picture', out)


if __name__ == '__main__':
    unittest.main()
