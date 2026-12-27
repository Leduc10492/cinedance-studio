#!/usr/bin/env python3
"""Check actual discovery and matching runtime files. Optional targeted desktop refresh."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import release as rel


def check(ok,message):
    if not ok:raise ValueError(message)


def desktop(refresh,version,skills):
    binary=os.environ.get('CINEDANCE_DESKTOP_CODEX','/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex')
    server=subprocess.Popen([binary,'app-server','--stdio'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,cwd=rel.ROOT)
    def rpc(method,params,i=None):
        data=dict(method=method,params=params)
        if i is not None:data['id']=i
        server.stdin.write(json.dumps(data)+'\n')
        server.stdin.flush()
        if i is None:return
        for line in server.stdout:
            res=json.loads(line)
            if res.get('id')==i:
                if 'error' in res:raise ValueError(method+' '+str(res['error'])[:320])
                return res['result']
        raise ValueError('no response from desktop Codex')
    def select(lst):
        matches=[a for m in lst['marketplaces'] if m['name']=='created-by-me-remote' for a in m['plugins'] if a['name']==rel.NAME]
        check(len(matches)==1,'expected one personal plugin named '+rel.NAME)
        return matches[0]
    def timedout(*args):raise TimeoutError('desktop RPC timed out')
    signal.signal(signal.SIGALRM,timedout)
    signal.alarm(110)
    try:
        rpc('initialize',dict(clientInfo=dict(name='cinedance_qa',title='CineDance QA',version='1.0.0'),capabilities=dict(experimentalApi=True)),1)
        rpc('initialized',{})
        installed=select(rpc('plugin/installed',dict(cwds=[str(rel.ROOT)]),2))
        check(installed.get('installed') and installed.get('enabled'),'expected enabled private plugin')
        ident=installed['remotePluginId']
        params=dict(remoteMarketplaceName='created-by-me-remote',pluginName=ident)
        live=select(rpc('plugin/list',dict(marketplaceKinds=['created-by-me-remote'],forceRefetch=True),3))
        print('Codex account',live['version'],'installed',live.get('localVersion'),'enabled',live['enabled'],flush=True)
        check(live['remotePluginId']==ident and live['version']==version,'private account differs from source release')
        if refresh and (live.get('localVersion')!=version or not (rel.CACHE/version).exists()):
            response=rpc('plugin/install',params,4)
            print('targeted refresh',list(response),flush=True)
        item=select(rpc('plugin/installed',dict(cwds=[str(rel.ROOT)]),5))
        print('Codex desktop',item.get('localVersion'),item['enabled'],flush=True)
        check(item['enabled'] and item.get('localVersion')==version,'desktop requires refresh')
        detail=rpc('plugin/read',params,6)['plugin']
        active=sorted(s['name'] for s in detail['skills'] if s.get('enabled'))
        print('Codex skills',len(active),'apps',[app.get('name') for app in detail.get('apps',[])])
        check(active==skills,'Codex skills mismatch')
    finally:
        signal.alarm(0)
        server.terminate()
        try:server.wait(timeout=3)
        except subprocess.TimeoutExpired:server.kill();server.wait()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--refresh-codex',action='store_true',help='refresh this installed plugin only if the account version matches')
    a=ap.parse_args()
    version,_,skills=rel.source()
    entries=json.loads(subprocess.check_output(['agy','plugin','list','--json'],text=True))
    matches=[x for x in entries if x['name']==rel.NAME]
    check(len(matches)==1,'expected one Antigravity install')
    item=matches[0]
    print('Antigravity',item['version'],item['enabled'],len(item['skills']),'skills')
    check(item['enabled'] and item['version']==version and sorted(item['skills'])==skills and Path(item['path']).resolve()==rel.AG.resolve(),'Antigravity mismatch')
    for x in entries:
        if x['name']==rel.NAME+'-v2':
            print('v2',x['version'],'enabled',x['enabled'])
            check(not x['enabled'],'v2 is active')
    desktop(a.refresh_codex,version,skills)
    expected=rel.core(rel.ROOT)
    for root in (rel.AG,rel.CACHE/version):
        check(rel.core(root)==expected,'core mismatch '+str(root))
    print('verified',version,expected)


if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError) as e:sys.exit('CineDance: '+str(e))
