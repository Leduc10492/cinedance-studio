"""Local template and layout checks. Run with python3 -IB tests/test_sheet.py."""
from pathlib import Path
import json
import unittest
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
build = runpy.run_path(str(ROOT / 'scripts' / 'sheet_build.py'))['build']
base, film = [json.loads(x) for x in re.findall(r'~~~json\n(.*?)\n~~~', (ROOT/'references/sheet-spec.md').read_text(encoding='utf-8'), re.S)]


class TestSheet(unittest.TestCase):
    def test_front_rear_face(self):
        text=build(base)
        self.assertTrue(text.index('full body front view')<text.index('full body rear')<text.index('tight chest-up face lock'))
        self.assertIn('18% neutral gray',text)
        self.assertIn('cream ribbed crew neck',text)
        self.assertIn('no neck',text)
        self.assertIn('feet on one baseline',text)
        self.assertNotIn('[',text)
        self.assertNotIn('Rembrandt',text)

    def test_open(self):
        text=build(dict(base,neckline='open',face_ref=True))
        self.assertIn('dress-form mannequin',text)
        self.assertNotIn('empty dark hollow',text)
        self.assertIn('second reference controls face',text)
        self.assertNotIn('[',text)

    def test_drawn(self):
        text=build(dict(base,medium='drawn',style='Flat black ink, oxblood accents.'))
        self.assertIn('Flat black ink, oxblood accents.',text)
        self.assertNotIn('peach fuzz',text)
        self.assertNotIn('50mm',text)
        self.assertNotIn('[',text)

    def test_film(self):
        text=build(film)
        self.assertTrue(text.index('Crown to waist')<text.index('Full body from the front')<text.index('Full body from the back'))
        self.assertIn('Rembrandt',text)
        self.assertIn('Fine, natural film grain',text)
        self.assertNotIn('18%',text)
        self.assertNotIn('[',text)
        self.assertNotIn('Fine, natural film grain',build(dict(film,grain=False)))

    def test_missing_or_conflicting_input(self):
        for x in [dict(base,outfit_approved=False),dict(base,neckline='unknown'),dict(base,medium='drawn'),
                  dict(film,face_ref=True),dict(film,medium='drawn'),dict(film,body='[TBD]')]:
            with self.assertRaises(ValueError):
                build(x)


if __name__=='__main__':
    unittest.main()
