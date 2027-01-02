"""Joey visual design and continuity, using the bundled examples."""
import json
from pathlib import Path
import re
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
mod=runpy.run_path(str(ROOT/'scripts/sheet_build.py'))
build=mod['build']
handoff=mod['design'].handoff


def examples(file):
    src=(ROOT/'references'/file).read_text(encoding='utf-8')
    return [json.loads(m) for m in re.findall(r'~~~json\n(.*?)\n~~~',src,re.S)]


brief=examples('character-design.md')[0]
cast,film=examples('sheet-spec.md')
outfit='A black cotton top, a twill apron and dark shoes.'
look=dict(cast,identity='Brown eyes and a dark bob.',outfit=outfit,collar='black crew neck',
          bottom='the shoes',rear='The dark bob clears the collar.',portrait_edge='Black binding at the edge.',design=brief)
face=dict(mode='face',body='Compact build.',skin='Neutral complexion.',face='Narrow chin.',
          eyes='Dark brown eyes.',hair='A short, dark bob.',design=brief)
filmlook=dict(film,subject='woman',body=face['body'],face=face['face'],hair=face['hair'],outfit=outfit,
              design=brief,stance='Her weight settles on one foot.',rear='The bob clears the collar.')
filmlook.pop('markers')


class TestDesign(unittest.TestCase):
    def test_generic_input(self):
        for x in (dict(cast,identity='A pretty woman.'),dict(cast,identity='纤瘦漂亮的女性'),
                  dict(film,body='Slim.',face='Pretty.'),dict(film,markers='distinctive features')):
            with self.assertRaises(ValueError):
                build(x)

    def test_same_person_across_assets(self):
        for x in (look,face,filmlook):
            text=build(x)
            for k in ('proportion','marker','feature'):
                self.assertIn(brief[k],text)
            for k in ('function','pressure','habit','rest'):
                self.assertNotIn(brief[k],text)
        self.assertNotIn(brief['wear'],build(face))
        self.assertNotIn(brief['gesture'],build(look))
        self.assertIn(brief['gesture'],build(filmlook))
        self.assertNotIn('apron',build(face))

    def test_handoff(self):
        self.assertEqual(handoff(look)['identity'],handoff(filmlook)['identity'])
        self.assertEqual(handoff(look)['acting']['rest'],brief['rest'])
        self.assertNotIn('lighting',handoff(look))

    def test_construction(self):
        for k in ['fit','separation','back','wear']:
            self.assertIn(brief[k],build(look))
        for k in ['back','fit','separation','rest','feature','marker','proportion']:
            bad=brief.copy()
            del bad[k]
            with self.assertRaises(ValueError):
                build(dict(look,design=bad))
        for k,v in (('proportion','Slim.'),('feature','Pretty eyes.'),('marker','A small spot.')):
            with self.assertRaises(ValueError):
                build(dict(look,design={**brief,k:v}))

    def test_drawing_and_edit(self):
        for spec in (face,look):
            t=build(dict(spec,medium='drawn',style='Ink contours and vermilion.'))
            self.assertIn('Ink contours and vermilion.',t)
            self.assertNotIn('peach fuzz',t)
        with self.assertRaises(ValueError):
            build(dict(face,outfit_approved=True))
        with self.assertRaises(ValueError):
            build(dict(filmlook,face_ref=True))


if __name__=='__main__':
    unittest.main()
