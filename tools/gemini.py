#!/usr/bin/env python3
"""Run and verify an explicitly requested Gemini -> Codex D3/D4 on this Mac."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'skills/cinedance-codex/scripts')]
import release
import codex_handoff as h

SCRIPT='skills/cinedance-codex/scripts/codex_handoff.py'


def command(phase,clip,root=release.AG,worker=None):
    if not h.ID.fullmatch(clip) or phase not in ('compile','review'): raise ValueError('invalid command')
    if worker and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',worker):raise ValueError('invalid worker')
    args=['python3','-I',str(root/SCRIPT),phase,'.']+(['--clips'] if phase=='review' else [])+[clip]
    return shlex.join(args+(['--model',worker] if worker else []))


def receipt(project,phase,clip):
    return project/'out'/('codex-review.json' if phase=='review' else clip+'.codex-compile.json')


def verify(log,project,phase,clip,model,root=release.AG,worker=None):
    events=[json.loads(line) for line in log.splitlines() if line.strip()]
    start=events[0]
    if start['init']['model']!=model or Path(start['init']['cwd']).resolve()!=project:
        raise ValueError('wrong Gemini model or workspace')
    if events[-1].get('result',{}).get('status')!='SUCCESS': raise ValueError('Gemini did not finish')
    trace=[ev['step_update'] for ev in events if 'step_update' in ev]
    runs=[s['tool_info'] for s in trace if s.get('tool_name')=='run_command' and s['state']=='DONE']
    if len(runs)!=1 or runs[0]['parameters']['CommandLine']!=command(phase,clip,root,worker):
        raise ValueError('expected exactly one completed invocation of the approved command')
    output=runs[0].get('output','')
    if 'Command exited with code 0.' not in output:
        raise ValueError('Gemini command failed: '+output[:450])
    doc=h.read(receipt(project,phase,clip))
    if doc.get('requested_model')!=worker:raise ValueError('different Codex model requested')
    if not doc['thread_id'] or doc['thread_id'] not in output or doc['phase']!=phase:
        raise ValueError('command output and receipt disagree')
    runtime=h.manifest(root)
    if any(doc[k]!=v for k,v in runtime.items()) or doc['brief_sha256']!=h.digest(project/'00-project.md'):
        raise ValueError('project or plugin changed')
    built=h.bundles(project,root,clip)
    if doc['bundles']!=built: raise ValueError('reviewed files changed')
    if phase=='review':
        if doc['status'] not in ('PASS','REVISE','NEEDS-USER') or (project/'review.md').read_bytes()!=(project/'out/codex-review.txt').read_bytes():
            raise ValueError('missing review')
        if any(h.digest(project/n)!=v for n,v in doc['snapshot'].items()):raise ValueError('stale review')
    elif doc['status']!='COMPILED':raise ValueError('no compile result')
    return dict(gemini_model=model,gemini_conversation=start['conversation_id'],phase=phase,command=command(phase,clip,root,worker),exit_code=0,
                codex_thread=doc['thread_id'],status=doc['status'],command_count=doc['command_count'],seconds=doc['elapsed_seconds'],
                brief_sha256=doc['brief_sha256'],**runtime)


def launch(project,phase,clip,model,root=release.AG,worker=None):
    cmd=command(phase,clip,root,worker)
    settings=json.dumps({'permissions':{'allow':['command('+cmd+')']}})
    prompt=f"""你是本机 CineDance Studio 的 Gemini 主持端。当前项目 {project}，本次只授权在当前目录调用一次交接命令，完成 {phase}。
请通过终端的 run_command 实际执行唯一的命令 {cmd} 。本次会话只给这条命令精确许可。Codex 需要自身登录配置，请向终端工具为这一条命令直接申请在默认终端隔离之外执行，不读取配置内容。等命令退出，预留 900 秒。不要修改命令或自行代做，不重试，不读其他项目、不生成视频、不上传。仅报告退出码、status、thread_id、version 和 core_sha256。"""
    before=receipt(project,phase,clip)
    old=h.read(before)['thread_id'] if before.is_file() else None
    print('Gemini',model,'→',cmd,flush=True)
    r=subprocess.run(['agy','--settings',settings,'--mode','auto','--model',model,'--output-format','stream-json','--print-timeout','1100s','--print',prompt],cwd=project,text=True,capture_output=True,timeout=1150)
    if os.getenv('CINEDANCE_TRACE_DIR'):
        h.write(Path(os.environ['CINEDANCE_TRACE_DIR'])/(clip+'.'+phase+'.jsonl'),r.stdout)
    if r.returncode:raise ValueError('agy failed: '+r.stderr[-480:])
    result=verify(r.stdout,project,phase,clip,model,root,worker)
    if result['codex_thread']==old:raise ValueError('stale receipt')
    return result


def record(project,clip,steps):
    if len(steps)==2:
        d3,d4=steps
        if d3['codex_thread']==d4['codex_thread'] or d3['gemini_conversation']==d4['gemini_conversation']:
            raise ValueError('expected separate sessions')
        if any(d3[k]!=d4[k] for k in ('version','core_sha256','brief_sha256')) or h.read(receipt(project,'compile',clip))['bundles']!=h.read(receipt(project,'review',clip))['bundles']:
            raise ValueError('mismatched handoff')
    h.write(project/'out'/(clip+'.gemini-'+('both' if len(steps)==2 else steps[0]['phase'])+'.json'),json.dumps(steps,ensure_ascii=False,indent=2)+'\n')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('clip')
    ap.add_argument('--phase',choices=['compile','review','both'],default='both')
    ap.add_argument('--worker',help='explicit Codex CLI model')
    ap.add_argument('--model',default='gemini-4-neon-high')
    args=ap.parse_args()
    p=args.project.resolve()
    if not (p/'00-project.md').is_file() or (p/'00-project.md').is_symlink() or (p/'out').is_symlink() or p==release.ROOT or release.ROOT in p.parents:
        ap.error('use a separate trusted project with 00-project.md')
    if not h.ID.fullmatch(args.clip) or not re.fullmatch('gemini-[a-zA-Z0-9.-]+',args.model):ap.error('invalid clip or model')
    h.manifest(release.AG)
    if release.filemap(release.AG)!=release.load(release.DATA/'managed.json'):ap.error('unexpected installed edits')
    phases=['compile','review'] if args.phase=='both' else [args.phase]
    results=[]
    for phase in phases:
        result=launch(p,phase,args.clip,args.model,worker=args.worker)
        print(result['phase'],result['status'],result['codex_thread'],flush=True)
        results.append(result)
    record(p,args.clip,results)


if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,IndexError,subprocess.TimeoutExpired) as e:sys.exit('CineDance: '+str(e))
