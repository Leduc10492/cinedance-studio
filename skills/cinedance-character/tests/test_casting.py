"""Local casting, deliberate pauses and the selected-image handoff."""
from pathlib import Path
import copy
import json
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

root=Path(__file__).resolve().parents[1]
script=root/'scripts/sheet_build.py'
mod=runpy.run_path(str(script))
stage,build=mod['stage'],mod['build']


def samples(name):
    t=(root/'references'/name).read_text(encoding='utf-8')
    return [json.loads(x) for x in re.findall(r'~~~json\n(.*?)\n~~~',t,re.S)]


old,actor=samples('sheet-spec.md')
actor.pop('mode')
actor.update(neckline='collar',collar='indigo work coat collar',portrait_edge='The work coat enters at the lower edge.')
chosen=samples('casting.md')[0]
candidate={k:v for k,v in chosen.items() if k!='selection'}
start={k:v for k,v in candidate.items() if k!='image'}


class TestCasting(unittest.TestCase):
    def test_fresh_realistic_default(self):
        for data in [actor,dict(actor,casting=start)]:
            result=stage(data)
            self.assertEqual(result['stage'],'seedcast')
            self.assertFalse(result['waiting'])
            self.assertEqual(result['references'],[])
            self.assertIn('Rembrandt',result['prompt'])
            self.assertNotIn('18% neutral gray',result['prompt'])

    def test_wait_is_a_real_stop(self):
        for sel in [None, candidate, dict(candidate,confirmed_by_user='true'),dict(candidate,confirmed_by_user=False)]:
            data=dict(actor,casting=dict(candidate,selection=sel))
            result=stage(data)
            self.assertTrue(result['waiting'])
            self.assertEqual(result['stage'],'await_selection')
            self.assertIsNone(result['prompt'])
            with self.assertRaisesRegex(ValueError,'await_selection'):
                build(data)

    def test_premature_or_misdirected_approval(self):
        for data in [dict(start,selection=chosen['selection']),dict(candidate,selection=True),
                     dict(chosen,image='other.jpg'),dict(chosen,role='another'),dict(chosen,project='elsewhere'),
                     dict(chosen,image=''),dict(start,approved=True)]:
            with self.assertRaises(ValueError):
                stage(dict(actor,casting=data))
        with self.assertRaises(ValueError):
            build(dict(old,casting=candidate))

    def test_identical_selected_actor_one_reference(self):
        data=dict(actor,casting=chosen)
        snapshot=copy.deepcopy(data)
        s=stage(data)
        self.assertEqual(data,snapshot)
        self.assertEqual(s['stage'],'castkit')
        self.assertEqual(s['references'],[chosen['image']])
        self.assertFalse(s['waiting'])
        text=s['prompt']
        for cue in ('body','hair','markers','face','outfit','rear'):
            self.assertIn(actor[cue],text)
        for cue in ('18% neutral gray','full body front view','full body rear','tight chest-up face lock'):
            self.assertIn(cue,text)
        for skip in (actor['gaze'],actor['stance'],'Rembrandt','FILM LOOK',chosen['image'],chosen['project']):
            self.assertNotIn(skip,text)
        self.assertEqual(build(dict(data,mode='seedcast')),text)

    def test_same_design_across_both_steps(self):
        shared=runpy.run_path(str(root/'tests/test_design.py'))
        data=dict(shared['filmlook'],neckline='open',portrait_edge='The collarbones are visible.')
        a,b=[stage(dict(data,casting=t))['prompt'] for t in (start,chosen)]
        for key in ('proportion','feature','marker','fit','back','wear'):
            self.assertIn(data['design'][key],a)
            self.assertIn(data['design'][key],b)
        self.assertNotIn(data['design']['gesture'],b)
        self.assertIn('dress-form mannequin',b)

    def test_same_actor_different_outfit(self):
        change=dict(chosen,wardrobe='change')
        self.assertEqual(stage(dict(actor,casting=change))['stage'],'await_outfit')
        outfit=dict(actor_image=chosen['image'],approved=False,image='new-look.jpg')
        data=dict(change,outfit_image=outfit)
        self.assertIsNone(stage(dict(actor,casting=data))['prompt'])
        outfit['approved']=True
        result=stage(dict(actor,casting=data))
        self.assertEqual(result['references'],[outfit['image'],chosen['image']])
        self.assertIn('second image fixes the selected actor',result['prompt'])
        outfit['actor_image']='somebody-else.jpg'
        with self.assertRaises(ValueError):
            stage(dict(actor,casting=data))

    def test_previous_cast_and_drawn_unchanged(self):
        approved={k:v for k,v in old.items() if k!='mode'}
        self.assertEqual(build(approved),build(old))
        drawing=dict(approved,medium='drawn',style='Ink washes.')
        self.assertEqual(stage(drawing)['stage'],'castkit')
        self.assertIn('Ink washes.',build(drawing))
        self.assertNotIn('Rembrandt',build(drawing))

    def test_pending_cli_cannot_emit_prompt_or_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'spec.json'
            file.write_text(json.dumps(dict(actor,casting=candidate)),encoding='utf-8')
            for flags in ([],['--stage'],['--handoff']):
                r=subprocess.run([sys.executable,'-IB',str(script),str(file),*flags],capture_output=True,text=True)
                if flags==['--stage']:
                    self.assertEqual(r.returncode,0,r.stderr)
                    self.assertIsNone(json.loads(r.stdout)['prompt'])
                else:
                    self.assertNotEqual(r.returncode,0)
                    self.assertEqual(r.stdout,'')


if __name__=='__main__':
    unittest.main()
