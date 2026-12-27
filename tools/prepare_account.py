#!/usr/bin/env python3
"""Create a private overlay for Plugin Creator. No direct account or network writes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import release as rel


def encode(d):
    return (json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode()


def private_manifest(path,new,previous):
    new=json.loads(new)
    old=json.loads(previous)
    if new['name']!=old['name']:
        raise ValueError('unexpected plugin identity')
    new['author']=old['author']
    if path=='plugin.json':
        ui=new['extensions']['com.openai']['interface']
        before=old['extensions']['com.openai']['interface']
    else:
        ui=new['interface']
        before=old['interface']
        if 'skills' in old:new['skills']=old['skills']
    ui['developerName']=before['developerName']
    return encode(new)


def prepare(current,base):
    version,source,skills=rel.source()
    if not re.fullmatch(r'\d+\.\d+\.\d+',current) or tuple(map(int,current.split('.')))>=tuple(map(int,version.split('.'))):
        raise ValueError('specify a previous x.y.z release')
    if rel.load(base/'plugin.json')['version']!=current:
        raise ValueError('wrong installed version')
    if subprocess.check_output(['git','status','--porcelain'],cwd=rel.ROOT).strip():
        raise ValueError('working tree changed')
    dest=rel.ROOT/'dist'
    portable={k:v for k,v in source.items() if k!=rel.NATIVE}
    with zipfile.ZipFile(dest/('CineDance-Studio-'+version+'.zip')) as z:
        if {k:z.read(k) for k in z.namelist()}!=portable:raise ValueError('run package again')
    old=rel.filemap(base)
    if old.keys()-portable.keys():
        raise ValueError('explicit account deletion review required: '+str(old.keys()-portable.keys()))
    tag='v'+current
    manifests=['plugin.json','.codex-plugin/plugin.json']
    original=subprocess.check_output(['git','archive','--format=tar',tag],cwd=rel.ROOT)
    import io,tarfile
    with tarfile.open(fileobj=io.BytesIO(original)) as tf:
        prior={m.name:tf.extractfile(m).read() for m in tf if m.isfile() and (m.name in rel.PORTABLE or m.name.startswith(('agents/','skills/','assets/')))}
    if prior.keys()!=old.keys(): raise ValueError('cache and release tag have different paths')
    for k,value in prior.items():
        installed=(base/k).read_bytes()
        if k in manifests:
            if json.loads(private_manifest(k,value,installed))!=json.loads(installed):
                raise ValueError('unexpected account manifest changes: '+k)
            portable[k]=private_manifest(k,portable[k],installed)
        elif installed!=value: raise ValueError('unexpected account changes: '+k)
    if portable['.app.json']!=prior.get('.app.json'):raise ValueError('app binding changed')
    delta={k:v for k,v in portable.items() if k not in old or (base/k).read_bytes()!=v}
    os.umask(0o077)
    path=dest/('account-private-'+version+'.zip')
    rel.archive(delta,path)
    path.chmod(0o600)
    print('changed',len(delta),*sorted(delta),sep='\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('current',help='currently installed private release, e.g. 1.2.7')
    ap.add_argument('--installed',type=Path)
    args=ap.parse_args()
    prepare(args.current,args.installed or rel.CACHE/args.current)
