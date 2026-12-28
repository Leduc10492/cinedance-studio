import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'skills/cinedance-previz/scripts'),str(ROOT/'skills/cinedance-codex/scripts')]
import release
import codex_handoff as handoff


class SafetyChecks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.proj=self.root/'project'
        self.proj.mkdir()
        (self.proj/'00-project.md').write_text('Regression')
        self.spec=self.proj/'clip01.json'
        self.out=self.proj/'out'

    def build(self):
        j=release.load(ROOT/'skills/cinedance-scene/examples/worked_kitchen.json')
        j['id']='clip01'
        self.spec.write_text(json.dumps(j))
        subprocess.run([sys.executable,'-I','-B',str(ROOT/'skills/cinedance-scene/scripts/g40.py'),'build',str(self.spec)],check=True,capture_output=True,cwd=self.proj)
        return handoff.bundles(self.proj,ROOT,'clip01')

    def rebuild(self):
        self.build()
        spec=release.load(self.spec)
        spec['beats'][-1]['say']['line']='Since winter.'
        self.spec.write_text(json.dumps(spec))
        subprocess.run([sys.executable,'-IB',str(ROOT/'skills/cinedance-scene/scripts/g40.py'),'build',str(self.spec)],
                       check=True,capture_output=True,cwd=self.proj)
        return handoff.bundles(self.proj,ROOT,'clip01')

    def test_latest_report_only(self):
        built=self.rebuild()
        self.assertEqual(built['clip01']['bundle'],'clip01_v2')
        files=handoff.review_copy(self.proj,self.root/'snapshot',built)
        self.assertEqual([n for n in files if n.endswith('.report.txt')],['out/clip01_v2.report.txt'])
        self.assertEqual(len(files),9)

    def test_missing_swapped_or_linked_report_blocked(self):
        self.rebuild()
        new=self.out/'clip01_v2.report.txt'
        old=self.out/'clip01.report.txt'
        new.write_bytes(old.read_bytes())
        with self.assertRaisesRegex(ValueError,'report does not match'):
            handoff.bundles(self.proj,ROOT,'clip01')
        new.unlink()
        with self.assertRaisesRegex(ValueError,'missing or linked'):
            handoff.bundles(self.proj,ROOT,'clip01')
        new.symlink_to(old)
        with self.assertRaisesRegex(ValueError,'missing or linked'):
            handoff.bundles(self.proj,ROOT,'clip01')

    def test_mismatched_resolved_version_blocked(self):
        self.rebuild()
        p=self.out/'clip01_v2.resolved.json'
        p.write_bytes((self.out/'clip01.resolved.json').read_bytes())
        with self.assertRaisesRegex(ValueError,'resolved version mismatch'):
            handoff.bundles(self.proj,ROOT,'clip01')

    def test_performance_guide_is_recorded_only_when_used(self):
        import iterate
        guide=ROOT/'skills/cinedance-acting/SKILL.md'
        data=dict(brief='Scene',acting_review='Shot 1: look up as the glass stops moving.')
        self.assertEqual(iterate.reviewed_brief(data,None),('Scene',{}))
        brief,record=iterate.reviewed_brief(data,guide)
        self.assertIn('cinedance-acting',brief)
        self.assertIn(data['acting_review'],brief)
        self.assertEqual(record['sha256'],handoff.digest(guide))
        with self.assertRaises(ValueError):iterate.reviewed_brief(dict(data,acting_review=' '),guide)

    def test_props_revisions_keep_timing_and_counts(self):
        import iterate
        spec={'props':{'letter':{'states':[[{},4.2,15,{'zh':'table'}]]}},'things':{'cup':{'scale':{'zh':'cup'},'count':1}}}
        iterate.update(spec,[dict(path='props.letter.states.0.3.zh',value='edge'),dict(path='things.cup.scale.zh',value='size')])
        self.assertEqual(spec['props']['letter']['states'][0][1:],[4.2,15,{'zh':'edge'}])
        self.assertEqual(spec['things']['cup']['scale']['zh'],'size')
        for path in ['things.cup.count','props.letter.states.0.1']:
            with self.assertRaises(ValueError):iterate.update(spec,[dict(path=path,value='2')])

    def test_gemini_structured_response_takes_precedence(self):
        import iterate
        data={'brief':'director','edits':[{'path':'beats.0.force.move','value':'push'}]}
        encoded=json.dumps(data)
        self.assertEqual(iterate.structured(dict(response=encoded+encoded,structured_output=data)),data)
        self.assertEqual(iterate.structured(dict(response=encoded)),data)
        with self.assertRaises(ValueError):iterate.structured(dict(response=encoded+encoded))

    def test_colliding_sessions_and_wrong_worker_rejected(self):
        import gemini
        step=dict(gemini_conversation='g1',codex_thread='d1')
        with self.assertRaisesRegex(ValueError,'separate sessions'):
            gemini.record(self.proj,'clip01',[step,dict(step,gemini_conversation='g2')])
        with self.assertRaisesRegex(ValueError,'separate sessions'):
            gemini.record(self.proj,'clip01',[step,dict(step,codex_thread='d2')])
        self.out.mkdir()
        (self.out/'clip01.codex-compile.json').write_text('{"requested_model":"model-a"}')
        cmd=gemini.command('compile','clip01',ROOT,'model-b')
        entries=[dict(init=dict(model='gemini-test',cwd=str(self.proj))),
                 dict(step_update=dict(tool_name='run_command',state='DONE',
                      tool_info=dict(parameters=dict(CommandLine=cmd),output='Command exited with code 0.'))),
                 dict(result=dict(status='SUCCESS'))]
        with self.assertRaisesRegex(ValueError,'different Codex model'):
            gemini.verify('\n'.join(map(json.dumps,entries)),self.proj,'compile','clip01','gemini-test',ROOT,'model-b')

    def test_director_edit_boundaries(self):
        import iterate
        spec={'beats':[{'force':{'move':'a'},'say':{'line':'How long?'}}]}
        iterate.update(spec,[dict(path='beats.0.force.move',value='b')])
        self.assertEqual(spec['beats'][0]['force']['move'],'b')
        for path in ('beats.0.say.line','acting','elements','beats.0.force.setup','blocking.moves.0.to','id'):
            with self.assertRaises(ValueError):iterate.update(spec,[dict(path=path,value='overwrite')])

    def test_cli_worker(self):
        import gemini
        cmd=gemini.command('review','clip01',ROOT,'test-model')
        self.assertIn('--clips clip01 --model test-model',cmd)
        with self.assertRaises(ValueError):gemini.command('compile','clip01',ROOT,'x; rm')

    def test_plan_intersection(self):
        from action_preview import cross
        box=[[0,0],[1,1]]
        self.assertTrue(cross([-2,.5],[2,.5],box))
        self.assertTrue(cross([.5,.5],[0,0],box))
        self.assertFalse(cross([0,0],[0,1],box))
        self.assertFalse(cross([2,0],[0,2],box))
        self.assertFalse(cross([-1,-1],[0,0],box))

    def test_previous_and_local_sheet(self):
        import shutil
        import xml.etree.ElementTree as ET
        self.build()
        before=self.root/'previous'
        shutil.copytree(self.proj,before)
        self.rebuild()
        path=ROOT/'skills/cinedance-previz/scripts/previz_build.py'
        cmd=[sys.executable,'-IB',str(path),str(self.spec),'--previous',str(before/self.spec.name)]
        subprocess.run(cmd+['--sheet',str(ROOT/'assets/cinedance.png')],check=True,capture_output=True)
        dest=self.out/'previz'
        data=release.load(dest/'clip01.action.json')
        self.assertEqual([layer['version'] for layer in data['layers']],[1,2])
        self.assertEqual(data['art'],'local')
        self.assertEqual(data['board_sha256'],handoff.digest(dest/'clip01.board.svg'))
        svg=(dest/'clip01.board.svg').read_text()
        ET.fromstring(svg)
        self.assertEqual(svg.count('data:image/png;base64,'),1)
        html=(dest/'clip01.previz.html').read_text()
        self.assertIn('Since winter.',html)
        self.assertIn('id="scrub"',html)
        self.assertNotIn('@@PAYLOAD@@',html)
        subprocess.run(cmd,check=True,capture_output=True)
        self.assertEqual(release.load(dest/'clip01.action.json')['art'],'diagram')
        self.assertNotIn('data:image/png;base64,',(dest/'clip01.board.svg').read_text())
        self.assertNotEqual(subprocess.run(cmd+['--frames',str(before)],capture_output=True).returncode,0)

    def test_snapshot_has_no_prior_verdict_or_asset_ids(self):
        built=self.build()
        for rel in ('review.md','out/clip01.codex-compile.json','assets.json','private.txt','out/codex-review.json'):
            (self.proj/rel).write_text('{}')
        dst=self.root/'snapshot'
        files=handoff.review_copy(self.proj,dst,built)
        self.assertIn('00-project.md',files)
        self.assertIn('clip01.json',files)
        self.assertTrue(any(n.endswith('prompt.txt') for n in files))
        self.assertEqual(set(files),set(built['clip01']['files'])|{'00-project.md'})

    def test_stale_build(self):
        self.build()
        j=release.load(self.spec)
        j['dur']=14
        self.spec.write_text(json.dumps(j))
        with self.assertRaises(ValueError):handoff.bundles(self.proj,ROOT,'all')

    def test_bad_id(self):
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
            handoff.parse(['compile',str(self.proj),'../clip01'])

    def test_untrusted_project_link(self):
        (self.proj/'out').symlink_to(self.root)
        with self.assertRaises(ValueError):
            handoff.run(handoff.parse(['review',str(self.proj),'--dry-run']))

    def test_manifests_and_identity(self):
        v,files,skills=release.source()
        self.assertEqual(v,handoff.manifest(ROOT)['version'])
        self.assertEqual(release.core(ROOT),handoff.fingerprint(ROOT))
        self.assertTrue('cinedance-codex' in skills)
        self.assertNotIn('.app.json',release.native(files))
        (self.root/'plugin.json').write_text('{"name":"cinedance-studio","version":"0.0.0"}')
        with self.assertRaises(ValueError):handoff.manifest(self.root)

    def test_local_edits_survive_sync_and_backup_restores(self):
        ag=self.root/'config/plugins/cinedance-studio'
        data=self.root/'app'
        with patch.object(release,'AG',ag),patch.object(release,'DATA',data),patch.object(release,'validate'),contextlib.redirect_stdout(io.StringIO()):
            before={'plugin.json':b'{"version":"1.2.6"}','custom':b'keep'}
            after={'plugin.json':b'{"version":"1.3.0"}','custom':b'main'}
            release.unpack(before,ag)
            with self.assertRaises(ValueError):release.install(after,[])
            release.install(after,[],adopt=True)
            backup=next((data/'backups').iterdir())
            self.assertEqual((backup/'custom').read_bytes(),b'keep')
            (ag/'custom').write_bytes(b'edit')
            with self.assertRaises(ValueError):release.install(after,[])
            self.assertEqual((ag/'custom').read_bytes(),b'edit')
            (ag/'custom').write_bytes(b'main')
            release.install({k:(backup/k).read_bytes() for k in release.filemap(backup)},[])
            self.assertEqual((ag/'custom').read_bytes(),b'keep')


if __name__=='__main__':unittest.main()
