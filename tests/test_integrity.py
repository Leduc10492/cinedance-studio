"""Quick regressions. Standalone fragments only, no project or media dependency."""
from pathlib import Path
import json
import sys
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'skills/cinedance-direct/scripts'
sys.path[:0] = [str(HERE), str(SCRIPTS)]
import audit
import native
import routing
from native_samples import talk, empty, request


class Integrity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def build(self, doc, raw=request, **kw):
        result = self.root / 'result'
        receipt = native.run(raw, doc, result, **kw)
        return receipt, (result / 'prompt.txt').read_text()

    def test_contact_boundaries(self):
        for raw, action in [
            ('她独自按一次热黑咖啡键。', '蓝袖手指按一次热黑咖啡键。'),
            ('围巾钩住筐角。', '线就被拉直。她立刻俯回挑开。'),
            ('她攥马尾的手跟着抬高。', '两人各抓手中白床单一边。'),
            ('按下按键', '蓝袖手指抬起。'),
            ('他按下开关，袖口擦过桌面。', '她拉上拉链。'),
            ('她捏住自己的袖口。', '他拉起自己右侧衣领。'),
            ('她按键时蓝袖擦过柜台。', '她把被拉到耳边，从灰袖口探出手指。'),
        ]:
            with self.subTest(raw=raw):
                d = talk()
                d['beats'][0]['do'] = action
                source = request.replace('甲抬眼，乙在原地。', raw)
                self.assertEqual(native.prepare(source, d, 'compiler')[1][0]['required'], ['acting'])
        for line in ['她抓住对方的手腕。', '他拉住她的袖口。', '甲一把抓住乙左腕。', '他一拳打中对方。',
                     '她握住自己的袖口，随即按住他的肩膀。', '甲把手伸出去，扣住乙的前臂。',
                     '甲抓住乙的手腕后，乙挡住他的拳。', 'He grabs her wrist.']:
            with self.subTest(line=line):
                self.assertIn('fight', routing.route(line))
        self.assertNotIn('fight', routing.route('他抓住雨伞。她正拉直棉线。'))

    def test_appended_summary_is_not_a_lock(self):
        d = talk()
        s = d['treatment']['stakes'] + d['treatment']['peak']
        d['delivery'] = dict(story_verbatim=s, story_source='request.txt')
        with self.assertRaisesRegex(ValueError, 'story'):
            native.prepare(request + '\n' + s, d, 'compiler')
        d['delivery']['story_source'] = 'unverified.txt'
        with self.assertRaisesRegex(ValueError, 'source'):
            native.prepare(request, d, 'compiler')

    def test_locked_story_trace(self):
        d = talk()
        s = '两人隔着一道线。'
        d['delivery'] = dict(story_verbatim=s, story_source='request.txt')
        r,p = self.build(d, '场景原文：' + s + '\n' + request)
        self.assertEqual(p.split('\n\n')[1], s)
        self.assertEqual(r['opening']['treatment'], [])
        self.assertIn('direction', r['opening']['skipped'])
        self.assertEqual(r['opening']['sources']['story']['source'], 'request.txt')

    def test_external_original(self):
        d = talk()
        s = '两人隔着一道线。'
        del d['direction'], d['treatment']
        d['delivery'] = dict(story_verbatim=s, story_source='approved.txt')
        with self.assertRaisesRegex(ValueError, 'source'):
            native.prepare(request,d,'compiler', originals={'approved.txt':'别的段落。'})
        r,p = self.build(d, originals={'approved.txt':s})
        self.assertEqual(p.split('\n\n')[1], s)
        self.assertEqual(r['opening']['story'], 'verbatim')

    def test_authored_empty(self):
        d = empty()
        d['style_prefix'] = 'Style：平涂动画，颗粒细腻。'
        d['beats'][0]['light'] = '旗杆投下一条短影。'
        r,p = self.build(d, '清晨，空无一人的海堤。')
        self.assertEqual(r['calls'], [])
        self.assertNotIn('LINES', r['blocks'])
        self.assertEqual(set(r['opening']['treatment']),set(d['treatment']))
        self.assertEqual(p.count(d['place']['light']),1)

    def test_copied_fields_and_stakes(self):
        d = talk()
        d['direction'] = d['beats'][0]['composition']
        d['treatment']['key_image'] = d['beats'][-1]['composition']
        d['place']['map'] = d['treatment']['subtext']
        for person in d['acting']['people'].values():
            person['task']['against'][1] = d['treatment']['stakes'].rstrip('。')
        r,p = self.build(d)
        self.assertEqual(p.count(d['treatment']['stakes']),1)
        for code in ['CD-DIRECTION','CD-KEY-IMAGE','CD-MAP','CD-AGAINST']:
            self.assertTrue(any(row.startswith(code) for row in r['checks']),code)

    def test_voice_only(self):
        d = talk()
        d['delivery'] = dict(voice_only=['@b'])
        d['acting']['beats'][1]['say'][1]['vo'] = True
        d['beats'][1]['force']['angle'] = 'three_quarter'
        d['beats'][1]['composition'] = '画面里只有甲。'
        r,p = self.build(d)
        self.assertTrue(all(row['in_frame'].get('@b','out')=='out' for row in r['shots']))
        self.assertIn('明天走。',p)
        self.assertIn('画外音',p)
        self.assertNotIn('乙的目光',p)
        self.assertIn('@b.eyes', r['opening']['suppressed'])

    def test_sourced_beats_select_compiler(self):
        d = talk()
        for b, raw in zip(d['beats'],routing.split(request)):
            b['source'] = raw
        r,_ = self.build(d,'\n'.join(routing.split(request)))
        self.assertEqual(r['workflow'],'compiler')

    def test_numbered_conflicting_source(self):
        d = talk()
        d['beats'][0]['source'] = '乙先开口。'
        with self.assertRaisesRegex(ValueError, 'source differs'):
            native.prepare(request,d,'compiler')

    def test_ambiguous_voice_with_visible_hands(self):
        d = talk()
        d['people']['@a']['design'] = '仅有画外声，画面不出现本人'
        d['acting']['beats'][1]['say'][0]['vo'] = True
        self.assertEqual(native.prepare(request, d, 'compiler')[2]['voice_only'], [])
        d['delivery'] = dict(voice_only=['@a'])
        with self.assertRaisesRegex(ValueError, 'voice_only'):
            native.prepare(request,d,'compiler')

    def test_explicit_voice_reference(self):
        d = talk()
        d['refs'] = [dict(tag='@Audio1', role='voice', what='仅取乙的音色。')]
        r,p = self.build(d, '@Audio1\n' + request)
        self.assertEqual(r['reference_order'], ['@Audio1'])
        self.assertIn('仅取乙的音色', p)
        refs = (self.root / 'result/out/ring.refs.txt').read_text()
        self.assertIn('voice', next(row for row in refs.splitlines() if '@Audio1' in row))

    def test_verbatim_light_and_no_authored_fields(self):
        d = empty()
        s = d['place']['light']
        d.pop('treatment')
        d['delivery'] = dict(story_verbatim=s,story_source='request.txt')
        r,p = self.build(d, '请逐字保留整场原文：「' + s + '」')
        self.assertEqual(p.count(s), 1)
        self.assertEqual(r['opening']['light'], 'STORY')
        self.assertEqual(r['opening']['used'], [])
        self.assertFalse(r['calls'])

    def test_batch_review_includes_drift(self):
        d = talk()
        self.build(d)
        d['id'] = 'second'
        native.run(request,d,self.root/'other')
        check = [sys.executable, '-IB', SCRIPTS/'audit.py', self.root/'result', self.root/'other']
        self.assertEqual(subprocess.run(check, capture_output=True).returncode, 0)
        wrong = subprocess.run(check + ['--expect-workflow', 'direct'], capture_output=True)
        self.assertEqual(wrong.returncode,1)
        self.assertIn('CD-WORKFLOW', wrong.stdout.decode())
        (self.root/'other/request.txt').write_text('modified')
        report = audit.audit([self.root/'result',self.root/'other'])
        self.assertEqual([v['field'] for v in report['repeated']], ['mood', 'look'])
        self.assertIn('CD-DRIFT request.txt', report['results'][1]['checks'])

    def test_cli_pin_and_external_original(self):
        req = self.root / 'request.txt'
        req.write_text(request)
        source = self.root / 'confirmed.txt'
        source.write_text('清晨的训练场。')
        spec = self.root / 'spec.json'
        d = talk()
        d['delivery'] = dict(story_verbatim=source.read_text(),story_source=source.name)
        spec.write_text(json.dumps(d))
        command = [sys.executable, '-IB', SCRIPTS/'quick.py', req]
        plan = json.loads(subprocess.check_output(command))
        command += [spec, '--out', self.root/'result', '--original', source,
                    '--request-sha256', plan['request_sha256']]
        req.write_text(request + '\n' + source.read_text())
        rejected = subprocess.run(command,capture_output=True,text=True)
        self.assertNotEqual(rejected.returncode,0)
        self.assertIn('changed since planning',rejected.stderr)
        req.write_text(request)
        summary = json.loads(subprocess.check_output(command))
        self.assertEqual(summary['opening']['story'], 'verbatim')
        self.assertEqual(summary['opening']['request_sha256'],plan['request_sha256'])


if __name__ == '__main__':
    unittest.main()
