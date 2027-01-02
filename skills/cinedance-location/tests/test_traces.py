from pathlib import Path
import json
import subprocess
import sys
import unittest
import tempfile

ROOT=Path(__file__).resolve().parents[1]
specs=json.loads((ROOT/'references/specs.json').read_text(encoding='utf-8'))
kitchen=next(x for x in specs if x['id']=='back_kitchen_dawn')
passage=next(x for x in specs if x['kind']=='passage')


def render(spec):
    with tempfile.TemporaryDirectory() as t:
        file=Path(t)/'spec.json'
        file.write_text(json.dumps(spec),encoding='utf-8')
        r=subprocess.run([sys.executable,'-IB',str(ROOT/'scripts/card_build.py'),str(file),'--out',t,'--plan'],
                         text=True,capture_output=True)
        files={f.name:f.read_text(encoding='utf-8') for f in Path(t).glob('*') if f!=file}
        return r.returncode,r.stdout+r.stderr,files


class TestTraces(unittest.TestCase):
    def test_marks_only_touch_geography(self):
        x,y,f=render(kitchen)
        self.assertEqual(x,0,y)
        x,y,g=render(dict(kitchen,traces=['the red tabletop has faded at the edge nearest the two chairs',
                                         'a narrow chalky line follows the lower rim of the sink']))
        self.assertEqual(x,0,y)
        a,b=(files['back_kitchen_dawn.txt'].split('\n\n') for files in (f,g))
        self.assertEqual(len(b),7)
        self.assertEqual([i for i in range(7) if a[i]!=b[i]],[2])
        self.assertIn('The red tabletop has faded',b[2])
        self.assertIn('A narrow chalky line',b[2])

    def test_passage_plan(self):
        a,b,f=render(passage)
        self.assertEqual(a,0,b)
        a,b,g=render(dict(passage,traces=['the steel sill has worn smooth in the middle']))
        self.assertEqual(a,0,b)
        name=passage['id']+'.plan.json'
        self.assertEqual(f[name],g[name])

    def test_invalid_details(self):
        for v in ('scratches',['','',''],[1],['aa']*4,None):
            x,y,f=render(dict(kitchen,traces=v))
            self.assertEqual(x,2,y)
            self.assertIn('traces',y)
            self.assertFalse(f)


if __name__=='__main__':
    unittest.main()
