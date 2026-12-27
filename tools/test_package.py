#!/usr/bin/env python3
"""Offline regression of the portable archive. Python with numpy is needed for LogC4."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

repo=Path(__file__).resolve().parents[1]
v=json.loads((repo/'plugin.json').read_text())['version']
dest=repo/'dist'
logs=dest/'test-logs'
logs.mkdir(parents=True,exist_ok=True)
log_python=os.environ.get('CINEDANCE_NUMPY_PYTHON',sys.executable)
with tempfile.TemporaryDirectory(prefix='cinedance-tests-') as tmp:
    work=Path(tmp).resolve()
    build=work/'package'/'skills'
    with zipfile.ZipFile(dest/('CineDance-Studio-'+v+'.zip')) as archive:
        archive.extractall(build.parent)
    jobs=[(p,'default',[]) for p in sorted(build.rglob('test_*.py'))]
    jobs.extend((p,'fix',[]) for p in sorted((build/'cinedance-scene/scripts/tests').glob('test_*.py')))
    jobs.extend([(build/'cinedance-creature/scripts/creature_build.py','default',['--self-test']),
                 (build/'cinedance-log/scripts/arri_verify.py','default',[])])
    def check(job):
        file,mode,flags=job
        name=file.relative_to(build).parts[0].split('-',1)[-1]+'.'+file.stem+'.'+mode
        folder=work/name
        folder.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith(('SCENE_','GK_','SPW_','FB_','LC_'))}
        env.update(HOME=str(folder),TMPDIR=str(folder))
        if mode=='fix':env['SCENE_REWRITE']='fix'
        exe=log_python if name.startswith('log.') else sys.executable
        try:
            r=subprocess.run([exe,'-I','-B',str(file)]+flags,cwd=folder,env=env,capture_output=True,timeout=240)
            content=(r.stdout+r.stderr).decode('utf-8','replace')
            code=r.returncode
        except Exception as err:
            content=str(err)
            code=-1
        (logs/(name+'.log')).write_text(content)
        n=re.search(r'Ran (\d+) tests?',content)
        s=re.search(r'skipped=(\d+)',content)
        if code or s: print(name,code,content[-260:],flush=True)
        return dict(suite=name,code=code,total=int(n[1]) if n else 0,skipped=int(s[1]) if s else 0)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results=list(pool.map(check,jobs))
    (dest/'tests.json').write_text(json.dumps(results,indent=2)+'\n')
    print('suites',len(results),'unit runs',sum(x['total'] for x in results),'skipped',sum(x['skipped'] for x in results))
    sys.exit(int(any(x['code'] for x in results)))
