#!/usr/bin/env python3
"""Build a native scene with g40 + writer v2. Old shot drafts are explicit replay inputs."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
SKILLS=HERE.parents[1]
sys.path.insert(0,str(HERE))
from routing import plan, quotes, route_fields, split, RANGE, TAG


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()


def load_builder(name):
    path=SKILLS/('cinedance-'+name)/'scripts'/(name+'_build.py')
    module=importlib.util.spec_from_file_location('cd_'+name,path)
    implementation=importlib.util.module_from_spec(module)
    module.loader.exec_module(implementation)
    return implementation,path


def pair(value, field):
    require(isinstance(value,list) and len(value)==2 and
            all(isinstance(t,str) and t.strip() for t in value),
            field+' needs [English,中文]')
    return value


def zh(value):
    return value['zh'] if isinstance(value,dict) else value


def num(value):
    return f'{value:g}'


def moment(s,key,default,start):
    offset=float(s.get(key,default))
    require(0<=offset<float(s['t']),key+' must fall inside this shot (relative seconds)')
    return round(start+offset,4)


def lines(s):
    say=s.get('say',[])
    return [say] if isinstance(say,dict) else say


def check_source(source,doc,workflow):
    official=split(source)
    shots=doc['shots']
    require(isinstance(shots,list) and shots,'expected nonempty shots')
    if official:
        require(workflow=='compiler','numbered design requires Compiler')
        require(len(official)==len(shots),'original shot count changed')
    locked=official or [s.get('source','') for s in shots]
    if workflow=='compiler' and not official:
        if len(shots)==1:locked=[source]
        pos=0
        for raw in locked:
            i=source.find(raw,pos)
            require(raw.strip() and i>=pos,'supply verbatim shot sources in order')
            pos=i+len(raw)
    cursor=0
    rows=[]
    excluded=doc.get("_unspoken",[])
    for n,(s,raw) in enumerate(zip(shots,locked),1):
        duration=float(s['t'])
        require(math.isfinite(duration) and duration>0,'invalid duration')
        end=round(cursor+duration,4)
        if workflow=='compiler':
            match=RANGE.match(raw.strip(' \t（([【'))
            if match:
                require((cursor,end)==tuple(map(float,match.groups())),f'shot {n} changed time window')
            spoken=[v for v in quotes(raw) if v not in excluded]
            if spoken:
                require(spoken==[l['line'] for l in lines(s)],f'shot {n} quoted lines changed')
        action=s['do'][1] if isinstance(s['do'],list) else s['do']
        need=route_fields(s, raw, action, source if len(shots)==1 else '')
        if doc.get('_studio'):
            if s.get('insert') and 'fight' not in need and not any(s.get(k) for k in ('face','say','listen','fight')):
                # A prop insert may show a word or a face in a still photograph.
                need=[]
            elif s.get('who') and not need:
                need=['acting']
        if 'fight' in need:
            require(s.get('fight') in ('grab','hit'),f'shot {n} needs a fight card (grab or hit)')
        if 'acting' in need:
            require(s.get('face') or s.get('listen') or s.get('say'),f'shot {n} missing performance')
        rows.append(dict(n=n,source=raw,start=cursor,end=end,required=need,executed=[]))
        cursor=end
    if doc.get('dur') is not None:require(float(doc['dur'])==cursor,'duration mismatch')
    return rows


def specs(doc,rows):
    cast=doc.get('cast',{})
    ids={k:'@p'+str(i) for i,k in enumerate(cast,1)}
    def actor(name):
        require(name in ids,'undeclared performer '+str(name))
        return ids[name]
    actors={v:{} for v in ids.values()}
    for name,card in (doc.get('people',{}) if doc.get('_studio') else {}).items():
        person=actors[actor(name)]
        person.update({k:card[k] for k in ('want','hides','voice') if k in card})
        person['task']={k:card[k] for k in ('tactic','eyes','against','inner') if k in card}
    beats=[]
    cards=[]
    fighters=set()
    for idx,(s,r) in enumerate(zip(doc['shots'],rows)):
        t=r['end']-r['start']
        start=r['start']
        fight='fight' in r['required']
        if 'acting' not in r['required']:
            plain=dict(t=t,type='action')
            if s.get('frame'):plain['shot']=s['frame']
            if s.get('peak'):plain['peak']=True
            beats.append(plain)
            cards.append(dict(t=t,acting=idx))
            continue
        a=actor(s['who'])
        b=actor(s['to']) if s.get('to') else None
        action=pair(s['do'],'do')
        beat=dict(t=t,type='confront' if fight else ('talk' if s.get('say') else 'action'),who=a,do=action)
        if s.get('frame'):beat['shot']=s['frame']
        if b:beat['to']=b
        if s.get('face'):beat['face']=pair(s['face'],'face')
        if s.get('peak'):beat['peak']=True
        for line in lines(s):
            speaker=actor(line.get('who',s['who']))
            other=(actor(line['to']) if line.get('to') else None) if doc.get('_studio') else (b if speaker==a else a)
            utterance=dict(who=speaker,line=line['line'],how=pair(line['how'],'how'),
                           t=moment(dict(line,t=t),'at',t*.3,start))
            if other:utterance['to']=other
            beat.setdefault('say',[]).append(utterance)
        if s.get('say') and b and not doc.get('_studio'):
            require(s.get('listen'),'supply the visible listener reaction')
        if s.get('listen'):
            listener=actor(s['listener']) if s.get('listener') else b
            require(listener,'missing listener')
            require(not beat.get('say') or listener!=beat['say'][0]['who'],'listener must be the other speaker')
            beat['listens']=dict(who=listener,by=[moment(s,'listen_at',t*.65,start),*pair(s['listen'],'listen')])
        beats.append(beat)
        card=dict(t=t,acting=idx)
        if fight:
            require(a!=b and b,'fight requires two distinct people')
            fighters.update([s['who'],s['to']])
            card.update(attacker=a,receiver=b)
            contact=moment(s,'at',t/2,start)
            if s['fight']=='grab':
                card['grab']=[[contact,*action]]
                if s.get('grip'):card['grip']=s['grip']
            else:
                card['blows']=[dict(t=contact,do=action,on=pair(s['target'],'target'),
                                    reaction=pair(s['reaction'],'reaction'))]
        cards.append(card)
    acting=dict(id='take',speech=doc.get('speech','Mandarin'),people=actors,beats=beats,rewrite='advise')
    people={}
    for name in sorted(fighters):
        age=cast[name]
        if age=='animal':people[ids[name]]=dict(kind='animal')
        else:
            require(type(age)==int and age>=18,'supply adult age for '+name)
            people[ids[name]]=dict(age='about '+str(age))
    fight=dict(id='take',dur=rows[-1]['end'],cast=list(people),people=people,exchanges=cards,stunt=False,rewrite='advise')
    return acting,fight,{v:k for k,v in ids.items()}


def execute(doc,rows):
    artifacts={}
    calls=[]
    if not any(r['required'] for r in rows):return [None]*len(rows),{},calls,artifacts
    acting,fight,names=specs(doc,rows)
    fa=None
    for key,src in [('acting',acting),('fight',fight)]:
        indices=[r['n'] for r in rows if key in r['required']]
        if not indices:continue
        start=time.perf_counter()
        mod,path=load_builder(key)
        if key=='acting':
            raw,_,issues=mod.build(acting,'zh')
            hard=[x for x in issues if x[0] in ('A-LANG','A-LINE')]
            require(not hard,'acting_build rejected '+str(hard[:2]))
            fa=mod.form_a_out(raw)
            output=fa
            notices=list(issues)+mod.NOTES
        else:
            output,errors,notices=mod.build(fight,acting=fa)
            require(not errors,'fight_build rejected '+str(errors[:3]))
        elapsed=round((time.perf_counter()-start)*1000,3)
        require(len(output['beats'])==len(rows),key+' changed shot count')
        artifacts[key+'.input.json']=dump(src)
        artifacts[key+'.result.json']=dump(output)
        artifacts[key+'.notes.json']=dump(notices)
        for n in indices:
            beat=output['beats'][n-1]
            require(bool(beat.get('do')) and beat.get('say',[])==fa['beats'][n-1].get('say',[]),'missing beat or speech')
            if key=='fight':
                require(beat['type'] in ('hit','confront') and beat.get('force'),'no contact result')
                require(beat.get('listens')==fa['beats'][n-1].get('listens'),'listener lost')
            rows[n-1]['executed'].append(key)
        calls.append(dict(skill='cinedance-'+key,builder=str(path.relative_to(SKILLS.parent)),
                          function='build',shots=indices,elapsed_ms=elapsed,
                          builder_sha256=digest(path.read_bytes()),input_sha256=digest(artifacts[key+'.input.json']),
                          result_sha256=digest(artifacts[key+'.result.json']),notes=len(notices)))
        if key=='fight':calls[-1]['acting_sha256']=digest(artifacts['acting.result.json'])
    require(all(r['executed']==r['required'] for r in rows),'incomplete specialist coverage')
    return output['beats'],names,calls,artifacts


def sentence(parts):
    result=''
    for item in parts:
        if item and item.strip():
            txt=item.strip()
            result+=txt if re.search('[。！？.!?]”?$' ,txt) else txt+'。'
    return result


def render(doc,source,rows,beats,names):
    refs=doc.get('references',{})
    sections=[]
    style=doc.get('style_prefix',doc.get('style'))
    require('style' not in doc or doc['style']==style,'conflicting style and style_prefix')
    if style:sections.append(style)
    if doc['overview']:sections.append('场景　'+doc['overview'])
    if refs:sections.append('参考素材\n'+'\n'.join(k+' '+v for k,v in refs.items()))
    for s,r,b in zip(doc['shots'],rows,beats):
        components=[s['camera'],s.get('position','')]
        if not r['required']:
            components.append(s['do'][1] if isinstance(s['do'],list) else s['do'])
        else:
            move=zh(b['do'])
            if s.get('fight')=='grab':
                # Retain the authored movement. Stock grip weight may imply an extra step.
                move=move.split('；',1)[0] if '；' not in s['do'][1] else move[:move.index(s['do'][1])+len(s['do'][1])]
            components.append(re.sub(r'^(\d+)\.0秒时',r'\1秒时',move))
            impact=zh(b['contact']['end']) if b.get('contact') else ''
            if b.get('face'):components.append(zh(b['face']))
            require([l['line'] for l in lines(s)]==[l['line'] for l in b.get('say',[])],'dialogue lost')
            speech=[]
            for line in b.get('say',[]):
                speech.append((line['t'],num(line['t'])+'秒，'+names[line['who']]+zh(line['how'])+'“'+line['line']+'”'))
            if impact:
                speech.append((moment(s,'at',float(s['t'])/2,r['start']),impact))
            if b.get('listens'):
                item=b['listens']
                speech.append((moment(s,'listen_at',float(s['t'])*.65,r['start']),zh(item['by'])))
            components.extend(txt for _,txt in sorted(speech,key=lambda x:x[0]))
        if s.get('sound'):components.append(s['sound'])
        if r is rows[-1]:components.append(doc.get('end',''))
        para=sentence(components)
        for key in lines(s):
            require(para.count('“'+key['line']+'”')==sum(l['line']==key['line'] for l in lines(s)),'duplicate dialogue')
        for keep in s.get('keep',[]):require(keep in para,'missing locked phrase '+keep)
        for tag in TAG.findall(r['source']):require(tag in para,'missing shot tag '+tag)
        sections.append('镜头%d（%s–%s秒）　%s'%(r['n'],num(r['start']),num(r['end']),para))
    sections.append('连续性　'+sentence([doc['aspect'],num(rows[-1]['end'])+'秒，'+str(len(rows))+'镜',doc['continuity']]))
    prompt='\n\n'.join(sections)+'\n'
    require(set(TAG.findall(prompt))==set(TAG.findall(source)),'reference tags changed')
    for keep in doc.get('keep',[]):require(keep in prompt,'missing locked phrase '+keep)
    return prompt


def run(source,doc,out,workflow='auto',full=False,*,legacy=None,project=None,originals=None):
    if 'beats' in doc:
        require(not full and not legacy, 'use the normal Quick entry with a native scene')
        from native import run as native_build
        return native_build(source, doc, out, workflow, project=project, originals=originals)
    tick=time.perf_counter()
    selected=plan(source,workflow)['workflow']
    original=doc
    require(not any(k.startswith('_') for k in doc),'reserved internal key')
    # Historical Python clients and full pass mode can replay 1.7.2 documents.
    # New CLI drafts use native beats. Shot drafts enter here only for replay or full pass.
    old=not isinstance(doc.get('overview'),dict) and not any(k in doc for k in ('people','location','end_at','bed','mix','props'))
    if legacy is None or full:legacy=old
    if legacy:require(old,'cannot replay a studio draft with the legacy renderer')
    if not legacy:
        from studio import prepare, deliver
        doc,review=prepare(source,doc,selected)
    rows=check_source(source,doc,selected)
    beats,names,calls,artifacts=execute(doc,rows)
    if legacy:
        prompt=render(doc,source,rows,beats,names)
    else:
        prompt=deliver(doc,source,rows,beats,names,review)
    artifacts.update({'prompt.txt':prompt.encode(),'request.txt':source.encode(),'shots.json':dump(original)})
    out=Path(out)
    require(not out.exists() and not out.is_symlink(),'pick a new output directory')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root=Path(tmp)/'result'
        root.mkdir()
        for name,data in artifacts.items():(root/name).write_bytes(data)
        if full:
            require(selected=='compiler','use the scene specification workflow for full Director mode')
            spec=dict(id='take',mode='pass',brief=prompt.rstrip('\n'),dur=rows[-1]['end'],
                      aspect=doc['aspect'],lang='zh',rewrite='advise',keep=['F-DRAW'],elements=doc.get('elements',[]))
            (root/'take.json').write_bytes(dump(spec))
            f=SKILLS/'cinedance-scene/scripts/g40.py'
            p=subprocess.run([sys.executable,'-IB',str(f),'build','take.json'],cwd=root,capture_output=True,text=True)
            require(p.returncode==0,'pass mode failed: '+(p.stdout+p.stderr)[-650:])
            require((root/'out/take.prompt.txt').read_text().rstrip('\n')==spec['brief'],'pass changed the prompt')
            settings=json.loads((root/'out/take.settings.json').read_text())
            require(settings['shots']==len(rows),'pass changed the shot count')
        receipt=dict(version=json.loads((SKILLS.parent/'plugin.json').read_text())['version'],
                     workflow=selected,mode='full' if full else 'quick',shots=rows,calls=calls,
                     files={n:digest(data) for n,data in artifacts.items()},
                     local_ms=round((time.perf_counter()-tick)*1000,3))
        if full and 'asset_snapshot' in settings:
            receipt['asset_snapshot'] = settings['asset_snapshot']
        receipt['build']='quick-single'
        receipt['draft_format']='1.7.2-replay' if legacy else 'studio'
        if not legacy:receipt.update(review)
        (root/'receipt.json').write_bytes(dump(receipt))
        root.rename(out)
    return receipt


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('request',type=Path,help='original shot list or story, UTF-8')
    ap.add_argument('draft',type=Path,nargs='?',help='single native scene JSON')
    ap.add_argument('--request-sha256', help='pin the original request digest returned by the planning command')
    ap.add_argument('--original',type=Path,action='append',default=[],
                    help='trusted UTF-8 source for locked text, bind by filename (repeatable)')
    ap.add_argument('--workflow',choices=['auto','direct','compiler'],default='auto')
    ap.add_argument('--out',type=Path)
    ap.add_argument('--project',type=Path,help='managed project for a new Quick scene (auto from the draft)')
    ap.add_argument('--replay',action='store_true',help='replay a previous studio shot draft')
    ap.add_argument('--legacy',action='store_true',help='Replay an existing 1.7.2 short draft only')
    ap.add_argument('--full',action='store_true',help='Compiler only: local g40 pass')
    a=ap.parse_args()
    text=a.request.read_text(encoding='utf-8-sig')
    fingerprint = hashlib.sha256(text.encode('utf-8')).hexdigest()
    if a.request_sha256 and a.request_sha256 != fingerprint:
        ap.error('request.txt changed since planning')
    if not a.draft:
        print(json.dumps(dict(plan(text,a.workflow), request_sha256=fingerprint),ensure_ascii=False,indent=2))
        return
    if not a.out:ap.error('use --out NEW_DIRECTORY')
    doc=json.loads(a.draft.read_text(encoding='utf-8-sig'))
    if 'beats' not in doc and not (a.full or a.replay or a.legacy):
        ap.error('new Quick requires spec.json with beats. Use --replay or --legacy for old shots.json only')
    if a.replay and (a.legacy or a.full or 'beats' in doc):
        ap.error('--replay selects a previous studio draft only')
    if a.project and 'beats' not in doc:
        ap.error('place a pass draft inside its project, --project is for native Quick')
    project = None
    if 'beats' in doc:
        sys.path.insert(0,str(SKILLS/'cinedance-scene/scripts'))
        from asset_registry import locate
        draft_project = locate(a.draft.parent)
        project = locate(a.project,required=True) if a.project else draft_project
        if draft_project and draft_project.root != project.root:
            ap.error('draft and --project belong to different projects')
    originals = {}
    for path in a.original:
        if ('beats' not in doc or not path.is_file() or path.name in originals
                or path.name == 'request.txt' or path.samefile(a.request) or path.samefile(a.draft)):
            ap.error('--original needs a distinct, uniquely named native Quick source')
        originals[path.name] = path.read_text(encoding='utf-8-sig')
    data=run(text,doc,a.out,a.workflow,a.full,legacy=a.legacy,project=project,originals=originals)
    summary=dict(workflow=data['workflow'],mode=data['mode'],draft_format=data['draft_format'],local_ms=data['local_ms'],
                 calls=[(r['skill'],r['shots']) for r in data['calls']],out=str(a.out))
    if data.get('writer')=='v2':
        summary.update(writer='v2',opening=data['opening'],blocks=list(data['blocks']),cuts=[r['end'] for r in data['shots'][:-1]],
                       light_holds=[r['n'] for r in data['shots'] if r.get('light_hold')],
                       shot_lights=[r['n'] for r in data['shots'] if r.get('light')],
                       timing=data['timing'],checks=sorted({s.split()[0] for s in data['checks']}),
                       review={r['n']:r['review'] for r in data['shots'] if r.get('review')})
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    try:main()
    except (KeyError,ValueError,IndexError,TypeError,OSError,RuntimeError) as e:sys.exit('CineDance: '+str(e))
