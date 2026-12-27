#!/usr/bin/env python3
"""Build clean packages and sync the signed-in user's local Antigravity installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
NAME='cinedance-studio'
AG=Path.home()/'.gemini/config/plugins'/NAME
CACHE=Path.home()/'.codex/plugins/cache/created-by-me-remote'/NAME
DATA=Path.home()/'Library/Application Support/CineDance Studio'
NATIVE='.antigravity-plugin/plugin.json'
PORTABLE=['plugin.json','.codex-plugin/plugin.json','.claude-plugin/plugin.json','.app.json','README.md']
FILES=PORTABLE+[NATIVE]


def load(f):
    return json.loads(f.read_text())


def filemap(folder):
    return {f.relative_to(folder).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(folder.rglob('*')) if f.is_file() and f.name!='.DS_Store'
            and '__pycache__' not in f.parts and not f.name.endswith('.pyc')}


def core(folder):
    h=hashlib.sha256()
    for sub in ['agents','skills']:
        for n,digest in filemap(folder/sub).items():
            h.update((sub+'/'+n+'\0'+digest+'\n').encode())
    return h.hexdigest()


def source():
    result={}
    names=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    for n in names:
        if n in FILES or n.startswith(('skills/','assets/','agents/')):
            f=ROOT/n
            if f.is_symlink() or not f.resolve().is_relative_to(ROOT) or f.name.startswith('.env'):
                raise ValueError('invalid package file: '+n)
            result[n]=f.read_bytes()
    if not set(FILES)<=result.keys():
        raise ValueError('missing manifest or documentation')
    for k,v in result.items():
        if k.endswith('.json'): json.loads(v)
        if k.endswith('.py'): compile(v,k,'exec')
    main=json.loads(result['plugin.json'])
    v=main['version']
    if not re.fullmatch(r'\d+\.\d+\.\d+',v):
        raise ValueError('bad version')
    for n in ['.claude-plugin/plugin.json','.codex-plugin/plugin.json',NATIVE,'plugin.json']:
        x=json.loads(result[n])
        if (x['name'],x['version'])!=(NAME,v): raise ValueError('mismatched manifest: '+n)
    ui=main['extensions']['com.openai']['interface']
    if ui!=json.loads(result['.codex-plugin/plugin.json'])['interface'] or len(ui['shortDescription'])>30:
        raise ValueError('inconsistent interface')
    skills=sorted(n.split('/')[1] for n in result if re.fullmatch('skills/[^/]+/SKILL.md',n))
    if not skills: raise ValueError('no skills')
    for name in skills:
        s=result['skills/'+name+'/SKILL.md'].decode()
        if not s.startswith('---\n') or not re.search(r'^name: '+re.escape(name)+'$',s,re.M) or 'description:' not in s.split('---',2)[1]:
            raise ValueError('invalid skill: '+name)
    return v,result,skills


def native(files):
    selected={k:v for k,v in files.items() if k.startswith(('skills/','assets/','agents/')) or k=='README.md'}
    selected['plugin.json']=files[NATIVE]
    return selected


def unpack(files,folder):
    for n,b in files.items():
        p=folder/n
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)


def validate(folder,skills):
    j=json.loads(subprocess.check_output(['agy','plugin','validate','--json',str(folder)],text=True))
    if j['name']!=NAME or j['components']['skills']!=len(skills) or any(f['severity']=='error' for f in j['findings']):
        raise RuntimeError(str(j))


def archive(files,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest,'w') as z:
        for k in sorted(files):
            info=zipfile.ZipInfo(k,(2020,1,1,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,files[k],compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(dest) as z:
        if z.testzip() or any(z.read(n)!=v for n,v in files.items()):
            raise RuntimeError('zip verification failed')
    print(dest,hashlib.sha256(dest.read_bytes()).hexdigest())


def install(files,skills,adopt=False):
    AG.parent.mkdir(parents=True,exist_ok=True)
    DATA.mkdir(parents=True,exist_ok=True)
    state=DATA/'managed.json'
    old=filemap(AG) if AG.exists() else {}
    if AG.is_symlink() or any(f.is_symlink() for f in AG.rglob('*')):
        raise ValueError('refusing linked install tree')
    if old and not adopt and (not state.exists() or load(state)!=old):
        raise ValueError('local edits or unmanaged install, compare before --adopt')
    with tempfile.TemporaryDirectory(prefix='cd-stage-',dir=AG.parent.parent) as d:
        staged=Path(d)/NAME
        unpack(files,staged)
        validate(staged,skills)
        new=filemap(staged)
        if old==new:
            print('already synced');return
        backup=DATA/'backups'/(time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000))
        backup.parent.mkdir(parents=True,exist_ok=True)
        if old:
            AG.rename(backup)
        try:
            staged.rename(AG)
            if filemap(AG)!=new: raise RuntimeError('post-install mismatch')
            tmp=state.with_suffix('.tmp')
            tmp.write_text(json.dumps(new,sort_keys=True,indent=2)+'\n')
            os.replace(tmp,state)
        except BaseException:
            if AG.exists(): AG.rename(staged)
            if old: backup.rename(AG)
            raise
        if old:print('backup',backup)
        print('installed',AG,load(AG/'plugin.json')['version'],core(AG))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('command',choices=['check','sync','package','status','restore','bump'])
    ap.add_argument('value',nargs='?')
    ap.add_argument('--adopt',action='store_true',help='back up and take over an existing Antigravity installation')
    a=ap.parse_args()
    if a.command=='bump':
        if not a.value or not re.fullmatch(r'\d+\.\d+\.\d+',a.value):ap.error('supply x.y.z')
        current=load(ROOT/'plugin.json')['version']
        if tuple(map(int,a.value.split('.')))<=tuple(map(int,current.split('.'))):ap.error('version must increase')
        for n in [NATIVE,'.claude-plugin/plugin.json','.codex-plugin/plugin.json','plugin.json']:
            f=ROOT/n
            d=load(f);d['version']=a.value;f.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
        return
    if a.command=='restore':
        if not a.value or not re.fullmatch('[0-9-]+',a.value):ap.error('supply backup name')
        b=DATA/'backups'/a.value
        restore={n:(b/n).read_bytes() for n in filemap(b)}
        return install(restore,list((b/'skills').glob('*/SKILL.md')))
    version,files,skills=source()
    if a.command=='status':
        key=core(ROOT)
        print('repo',version,key)
        clean=True
        for label,p in [('Antigravity',AG),('Codex',CACHE/version)]:
            if not (p/'plugin.json').is_file():
                print(label,'missing',version);clean=False;continue
            v=load(p/'plugin.json')['version']
            actual=core(p)
            print(label,v,actual)
            clean &= v==version and key==actual
        return 0 if clean else 1
    if a.command in ('sync','package'):
        if subprocess.check_output(['git','status','--porcelain','--untracked-files=normal'],cwd=ROOT).strip():
            raise ValueError('commit the working tree before distributing')
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)/NAME
        unpack(native(files),folder)
        validate(folder,skills)
        if core(folder)!=core(ROOT): raise ValueError('untracked runtime files')
        subprocess.run([sys.executable,'-I','-B',str(folder/'skills/cinedance-codex/tests/test_codex_handoff.py')],check=True)
    print('verified',version,len(skills),'skills',core(ROOT))
    if a.command=='sync':
        install(native(files),skills,a.adopt)
    if a.command=='package':
        d=ROOT/'dist'
        archive({k:v for k,v in files.items() if k!=NATIVE},d/('CineDance-Studio-'+version+'.zip'))
        archive(native(files),d/('CineDance-Antigravity-'+version+'.zip'))
        (d/'release.json').write_text(json.dumps(dict(version=version,core_sha256=core(ROOT),skills=skills,git_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()),indent=2)+'\n')


if __name__=='__main__':
    sys.exit(main())
