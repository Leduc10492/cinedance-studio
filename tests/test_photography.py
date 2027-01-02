"""Exercise the same source, lighting and delivery contract on both native entry points."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT/'skills/cinedance-scene'
sys.path[:0] = [str(ROOT/'tests'), str(ROOT/'skills/cinedance-direct/scripts'), str(SCENE/'scripts')]
import audit
import g40
import native
import photography
from native_samples import talk, request


OLD = ('Style：写实真人实拍，锐度适中。Lighting：中等反差。Color：灰蓝。'
       'Surface realism：焦内发丝与绒毛分得开，织物的线股随受力改变方向，玻璃上的窄亮边跟随视角移动。')
NEW = 'Style：写实真人电影，低饱和的灰蓝底色里留着一点暖意。反差适中，亮部过渡柔和，深灰里仍有层次，暗部带细微颗粒。'
INITIAL = '客厅电视开着，厨房吊柜下和楼上裁缝间各亮着一盏灯。'
CHANGE = '电视蓝光转到吊柜下的暖光，冰箱开合一次，楼上门下暖线贴住拖鞋。'


class Photography(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.d = talk()
        self.d.update(style_prefix=OLD, delivery={'style_source': 'request.txt'})
        self.raw = OLD + '\n' + request

    def test_origin_does_not_lock(self):
        for flag in ({}, {'style_verbatim': False}):
            self.d['delivery'].update(flag)
            for mode in ('compiler', 'direct'):
                with self.assertRaisesRegex(ValueError, 'Lighting / Color'):
                    native.prepare(self.raw, self.d, mode)
        self.d.update(style_prefix=NEW)
        result = native.run(self.raw, self.d, self.root/'new')
        self.assertEqual(result['opening']['style'], 'inherited')
        self.assertEqual((self.root/'new/prompt.txt').read_text().split('\n\n')[0], NEW)

    def test_explicit_lock_needs_evidence_but_preserves_columns(self):
        for opts in [dict(style_verbatim=True), dict(style_verbatim='false',style_source='request.txt'),
                     dict(style_verbatim=True,style_source='unknown.txt'),
                     dict(style_verbatim=True,style_source='request.txt')]:
            self.d['delivery'] = opts
            with self.assertRaisesRegex(ValueError, 'style'):
                native.prepare(request, self.d, 'compiler')
        result = native.run(self.raw, self.d, self.root/'result')
        self.assertEqual(result['opening']['style'], 'verbatim')
        self.assertEqual((self.root/'result/prompt.txt').read_text().split('\n\n')[0], OLD)
        path = self.root/'result/spec.json'
        legacy = json.loads(path.read_text())
        del legacy['delivery']['style_verbatim']
        path.write_text(json.dumps(legacy))
        flags = audit.audit([path.parent])['results'][0]['checks']
        self.assertTrue(any(c.startswith('CD-STYLE-ORIGIN') for c in flags))
        self.assertTrue(any(c.startswith('CD-PHOTOGRAPHY') for c in flags))

    def test_change_is_local_even_under_lock(self):
        self.d['delivery']['style_verbatim'] = True
        self.d['place']['light'] = CHANGE
        with self.assertRaisesRegex(ValueError, r'place.light.*beats\[i\].do'):
            native.prepare(self.raw, self.d, 'compiler')
        self.d['place']['light'] = {'key': {'what': {'zh': CHANGE}}}
        with self.assertRaisesRegex(ValueError, 'place.light'):
            native.prepare(self.raw, self.d, 'compiler')
        self.d['place']['light'] = INITIAL
        self.d['beats'][0]['do'] += '冰箱开合一次，亮光从桌角收回。'
        native.prepare(self.raw, self.d, 'compiler')
        self.d['beats'][0].pop('light')
        self.d['beats'][0]['light_hold'] = '无变化'
        with self.assertRaisesRegex(ValueError, r'beats\[0\].light_hold'):
            native.prepare(self.raw, self.d, 'compiler')

    def test_technical_literals_do_not_hide_other_clauses(self):
        control = 'Color: ACEScg'
        self.d['delivery'].update(keep=[control])
        self.d.update(style_prefix=NEW + control + '。')
        raw = OLD + control + '。\n' + request
        native.run(raw, self.d, self.root/'literal')
        self.d['style_prefix'] += 'Lighting：左窗逆光。'
        with self.assertRaisesRegex(ValueError, 'Lighting'):
            native.prepare(raw, self.d, 'compiler')
        self.d.update(style_prefix=NEW)
        self.d['delivery'].pop('keep')
        for clause in ['LUT：Cool.cube', 'Audio: room only']:
            with self.assertRaisesRegex(ValueError, 'preserve inherited control'):
                native.prepare(OLD + clause + '。\n' + request, self.d, 'compiler')

    def test_local_action_without_labels_and_neutral_words(self):
        for phrase in ['织物的线股随受力改变方向。','玻璃上的窄亮边跟随视角移动。','特写里焦内发丝分得开。']:
            with self.assertRaisesRegex(ValueError, 'style_prefix'):
                photography.check(self.d, NEW+phrase, self.d['place'], quick=True)
        photography.check(self.d, NEW+'电影镜头的柔和高光过渡，色调不随视角改变。', {'light': '门没有打开，窗外是天光。'}, quick=True)

    def test_missing_and_repeated_shot_detail(self):
        self.d.update(style_prefix=NEW)
        self.d['beats'][1]['light'] = '同上。'
        with self.assertRaisesRegex(ValueError, r'beats\[1\].light'):
            native.prepare(self.raw, self.d, 'compiler')
        self.d['beats'][1]['light'] = self.d['beats'][0]['light']
        result = native.run(self.raw, self.d, self.root/'repeated')
        self.assertTrue(any(c.startswith('CD-LIGHT-REPEAT') for c in result['checks']))

    def test_full_writer_uses_resolved_style_and_each_shot(self):
        scene = json.loads((SCENE/'examples/worked_kitchen.json').read_text())
        def build():
            return g40.build_one(scene, str(self.root), lang='zh', quiet=True, show_only=True)
        scene.update(bible={'style_prefix': OLD})
        with self.assertRaisesRegex(ValueError, 'style_prefix'):
            build()
        scene['delivery'] = dict(style_verbatim=True,style_source='bible.json#style_prefix')
        scene['style_prefix'] = OLD.split('Lighting')[0]
        with self.assertRaisesRegex(ValueError, 'exact text'):
            build()
        scene.update(delivery={},style_prefix=NEW)
        for i, beat in enumerate(scene['beats']):
            beat['light'] = '桌沿反光比木纹亮%d档。' % (i+1)
        sc = build()
        self.assertTrue(sc.text.startswith(NEW))
        for i, line in enumerate(dict(sc.blocks)['SHOTS'].splitlines()[1:]):
            self.assertIn(scene['beats'][i]['light'], line)
        scene['beats'][0].pop('light')
        with self.assertRaisesRegex(ValueError, r'beats\[0\].light'):
            build()
