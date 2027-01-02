"""The blue-grey set is an explicit, single-image option. Keep existing casting decisions."""
import json
from pathlib import Path
import re
import runpy
import unittest

root = Path(__file__).resolve().parents[1]
stage = runpy.run_path(str(root/'scripts/sheet_build.py'))['stage']


def examples(file):
    src = (root/'references'/file).read_text(encoding='utf-8')
    return [json.loads(block) for block in re.findall(r'~~~json\n(.*?)\n~~~', src, re.S)]


sample, = examples('studio-lighting.md')
neutral, film = examples('sheet-spec.md')
selected = examples('casting.md')[0]
design = examples('character-design.md')[0]
photo = (root/'references/studio-lighting.md').read_text(encoding='utf-8').split('~~~text\n')[1].split('\n~~~')[0]


class TestStudio(unittest.TestCase):
    def test_choice_and_reference_order(self):
        for mode in ('studio', '影棚布光', '摄影棚布光', '蓝灰棚', '蓝灰摄影棚'):
            data = dict(sample, mode=mode)
            result = stage(data)
            self.assertEqual(result['stage'], 'studio')
            self.assertFalse(result['waiting'])
            self.assertEqual(result['aspect_ratio'], '2:3')
            self.assertEqual(result['references'], [data['actor_image'], *data['wardrobe_refs']])
            text = result['prompt']
            self.assertEqual(text.count(photo), 1)
            for word in ('left portrait', 'middle figure', 'single standing performer', 'no panels',
                         'slate-blue seamless floor and wall', 'BOTH eyes', '65mm', 'waist height',
                         'both entire shoes', '90%', '7.5 heads', data['pose']):
                self.assertIn(word, text)
            for skip in ('18% neutral gray', 'Rembrandt', 'LEFT PANEL', 'mannequin', *result['references']):
                self.assertNotIn(skip, text)

    def test_castkit_and_single_photo_as_sources(self):
        s = dict(mode='studio', actor_image='chosen.png')
        a = stage(s)['prompt']
        for word in ('portrait and', 'middle figure', 'Reference 2', 'remaining references'):
            self.assertNotIn(word, a)
        b = stage(dict(s, actor_view='castkit'))['prompt']
        self.assertIn('right portrait', b)
        self.assertIn('left view', b)
        self.assertNotIn('left portrait', b)

    def test_new_text_and_reference_specific_proportions(self):
        a = stage(dict(film, mode='studio'))
        self.assertEqual(a['references'], [])
        self.assertNotIn('reference', a['prompt'].lower())
        for key in ('body', 'face', 'hair', 'outfit'):
            self.assertIn(film[key], a['prompt'])
        for key in ('rear', 'stance', 'gaze'):
            self.assertNotIn(film[key], a['prompt'])
        b = stage(dict(sample, preserve_proportions=True))['prompt']
        self.assertNotIn('7.5 heads', b)
        self.assertIn('65mm', b)

    def test_design_stays_visible_without_inheriting_action(self):
        text = stage(dict(sample, design=design, markers='stale detail'))['prompt']
        for cue in ('proportion', 'feature', 'marker', 'fit'):
            self.assertIn(design[cue], text)
        for cue in ('pressure', 'habit', 'back', 'rest'):
            self.assertNotIn(design[cue], text)
        self.assertNotIn('stale detail', text)

    def test_casting_and_change_respect_selection(self):
        spec = dict(mode='影棚布光', actor_view='seedcast')
        pending = {k:v for k,v in selected.items() if k != 'selection'}
        wait = stage(dict(spec, casting=pending))
        self.assertEqual(wait['stage'], 'await_selection')
        self.assertIsNone(wait['prompt'])
        result = stage(dict(spec, casting=selected))
        self.assertEqual(result['references'], [selected['image']])
        self.assertIn(photo, result['prompt'])
        change = dict(selected, wardrobe='change')
        self.assertEqual(stage(dict(spec, casting=change))['stage'], 'await_outfit')
        approved = dict(approved=True, actor_image=selected['image'], image='suit.png')
        data = dict(spec, casting=dict(change, outfit_image=approved), wardrobe_refs=['watch.png'])
        out = stage(data)
        self.assertEqual(out['references'], [selected['image'], 'suit.png', 'watch.png'])
        self.assertIn('replacement outfit', out['prompt'])
        self.assertNotIn('clothes and footwear of the middle', out['prompt'])
        with self.assertRaises(ValueError):
            stage(dict(spec, casting=dict(selected, role='other')))

    def test_explicit_only_and_old_modes(self):
        for data, name, word in ((dict(neutral, mode='标准中性灰底'), 'castkit', '18% neutral gray'),
                                (dict(film, mode='Joey Seedcast'), 'seedcast', 'Rembrandt')):
            got = stage(dict(data, note='影棚布光', scene_light='蓝灰棚'))
            self.assertEqual(got['stage'], name)
            self.assertIn(word, got['prompt'])
            self.assertNotIn('slate-blue seamless', got['prompt'])
            self.assertNotIn('aspect_ratio', got)
        self.assertEqual(stage(dict(film, mode='studio', casting={'project':'p','role':'r'}))['stage'], 'studio')

    def test_invalid_inputs(self):
        bad = [dict(sample, actor_image=''), dict(sample, wardrobe_refs=[sample['actor_image']]),
               dict(sample, casting=selected), dict(sample, medium='drawn'),
               dict(sample, wardrobe_refs='not-a-list'), dict(sample, actor_view='unknown'),
               dict(mode='studio', actor_view='seedcast'), dict(mode='studio', face_ref=True),
               dict(mode='studio', identity='generic', outfit='Coat.')]
        for s in bad:
            with self.subTest(s=s), self.assertRaises(ValueError):
                stage(s)


if __name__ == '__main__':
    unittest.main()
