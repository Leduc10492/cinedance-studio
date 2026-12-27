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
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'skills/cinedance-codex/scripts')]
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
