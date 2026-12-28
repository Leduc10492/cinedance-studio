"""Offline timed action boards. Geometry is measured separately from illustrative art."""
import base64
import hashlib
import html
import json
import math
from pathlib import Path
import re

E = html.escape
COLORS = ['#62cce5','#e9aa55','#ec8272','#c297f6','#9dd897','#d5c899']


def text(v):
    if isinstance(v,dict):
        return str(v.get('zh') or v.get('en') or '')
    return str(v or '')


def cross(a,b,rect):
    """Open interior only. A boundary touch alone is not a crossing."""
    left,right=0.,1.
    for j in (0,1):
        d=b[j]-a[j]
        low,high=sorted(pt[j] for pt in rect)
        if abs(d)<1e-10:
            if not low<a[j]<high:return False
        else:
            lo,hi=sorted(((low-a[j])/d,(high-a[j])/d))
            left,right=max(left,lo),min(right,hi)
            if left>=right-1e-10:return False
    return True


def tracks(spec,res):
    plan=res.get('plan') or {}
    marks=plan.get('marks') or {}
    spots=plan.get('spots') or {}
    boxes={k:v['pts'] for k,v in marks.items() if v.get('kind')=='box' and len(v.get('pts',[]))==2}
    start=plan.get('start') or {}
    def xy(k):
        if not isinstance(k,str):return None
        pt=spots.get(k,{}).get('at')
        if pt:return pt
        pts=marks.get(k,{}).get('pts',[])
        if pts:return [sum(col)/len(pts) for col in zip(*pts)]
    actors={}
    for tag in dict.fromkeys(list(spec.get('cast') or [])+list(start)):
        src=start.get(tag,{})
        initial=src.get('xy') if src.get('present',True) else None
        actors[tag]=dict(start=initial,segments=[])
    unknown=[]
    for m in sorted((spec.get('blocking') or {}).get('moves',[]),key=lambda x:x.get('t0',x.get('t',0))):
        tag=m.get('who')
        if tag not in actors:continue
        track=actors[tag]
        prev=track['segments'][-1] if track['segments'] else None
        a=xy(m.get('enter')) if m.get('enter') else (prev['b'] if prev else track['start'])
        b=xy(m.get('to')) or xy(m.get('exit'))
        if not b and not m.get('to'):b=a
        if not a or not b:
            unknown.append(str(tag))
            continue
        t0=float(m.get('t0',m.get('t',0)))
        t1=float(m.get('t1',t0))
        if t1<t0:raise ValueError('reversed movement interval')
        track['segments'].append(dict(a=a,b=b,t0=t0,t1=t1,exit=bool(m.get('exit')),
            hits=[k for k,rect in boxes.items() if a!=b and cross(a,b,rect)],action=text(m.get('how'))))
    return dict(actors=actors,marks=marks,unknown=unknown,duration=res['dur'],version=res.get('bundle',1))


def frames(shots,sheet,columns,folder):
    def load(p):
        if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=24*1024**2:
            raise ValueError('expected local artwork up to 24 MiB: '+str(p))
        raw=p.read_bytes()
        if raw.startswith(b'\x89PNG\r\n\x1a\n'):typ='png'
        elif raw.startswith(b'\xff\xd8\xff'):typ='jpeg'
        elif raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':typ='webp'
        else:raise ValueError('expected PNG/JPEG/WebP')
        return 'data:image/'+typ+';base64,'+base64.b64encode(raw).decode()
    if sheet:
        if columns<1 or columns>len(shots):raise ValueError('invalid sheet columns')
        return [load(Path(sheet))],columns,math.ceil(len(shots)/columns)
    if folder:
        images=[]
        for sh in shots:
            found=[p for p in Path(folder).glob('shot%02d.*'%sh['n']) if p.suffix.lower() in ('.png','.jpg','.jpeg','.webp')]
            if len(found)!=1:raise ValueError('expected exactly one shot%02d image'%sh['n'])
            images.append(load(found[0]))
        return images,1,1
    return [],1,1


def diagram(sh,colors):
    # Silhouette profiles encode facing. Scale encodes shot size, never a metric projection.
    parts=['<rect width="800" height="450" fill="#142328"/>']
    for k in [150,300]:
        parts.append(f'<path d="M0 {k}H800M{k*16/9} 0V450" stroke="#304145"/>')
    order=[p for p in sh.get('order') or sh.get('present') or [] if (sh.get('in_frame') or {}).get(p)!='out']
    parts.append('<path d="M0 366L800 305V450H0Z" fill="#223338"/>')
    for i,tag in enumerate(order):
        face=(sh.get('sees') or {}).get(tag,'unknown')
        role=(sh.get('in_frame') or {}).get(tag,'subject')
        active=role=='subject'
        x=800*(i+1)/(len(order)+1)
        if len(order)==1:x={'left':265,'right':535}.get(sh.get('third'),400)
        scale={'wide':.6,'full':.69,'medium':1.04,'chest':1.39,'close':1.85,'tight':2}.get(sh.get('size'),1)
        scale*=1 if active else .74
        flip=-1 if x>400 else 1
        fill=colors.get(tag,'#d7d5c9')
        parts.append(f'<g transform="translate({x} {165 if active else 195}) scale({scale*flip} {scale})" opacity="{1 if active else .55}">')
        parts.append(f'<path fill="{fill}" d="M-92 310L-85 118Q-82 96 -23 76L-22 48H19L24 79Q78 99 81 125L92 310Z"/>')
        profile=face in ('profile','three_quarter','lost_profile')
        nose='L48 16L38 21' if profile else 'L39 19'
        parts.append(f'<path fill="{fill}" d="M-36 8Q-47 -55 2 -54Q42 -55 38 -3{nose}L31 47Q13 62 -13 47Z"/>')
        parts.append('<path fill="#142328" opacity=".55" d="M-40 12Q-54 -53 -8 -57Q41 -63 42 -24L9 -30L-16 -9L-25 21Z"/>')
        if face in ('three_quarter','profile','front'):
            parts.append('<path fill="#122328" d="M14 0L34 -4L25 4ZM14 31H32L27 34Z"/>')
            if face!='profile':parts.append('<path fill="#122328" d="M-14 -4L3 -1L-5 3Z"/>')
        else:parts.append('<path fill="#17292c" opacity=".68" d="M-38 -28H37L32 39L-23 45Z"/>')
        parts.append('<path d="M-55 128L-41 210L53 184" fill="none" stroke="#15252a" opacity=".57" stroke-linecap="round" stroke-width="15"/></g>')
        parts.append(f'<text x="{x}" y="410" font-size="17" text-anchor="middle" fill="white">{E(tag)} · {E(str(face))}</text>')
    return ''.join(parts)


def make_board(rows,art,colors):
    images,cols,nrows=art
    defs=''.join(f'<image id="pic{i}" width="{800*cols}" height="{450*nrows}" preserveAspectRatio="xMidYMid slice" xlink:href="{uri}"/>' for i,uri in enumerate(images))
    ncol=min(len(rows),2)
    root=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {840*ncol+20} {math.ceil(len(rows)/ncol)*598+18}" font-family="sans-serif"><defs>{defs}</defs><rect width="100%" height="100%" fill="#f4f0e6"/>'
    panels=[]
    for i,row in enumerate(rows):
        sh=row['shot']
        if images:
            frame=f'<use xlink:href="#pic{0 if len(images)==1 else i}" x="{-800*(i%cols)}" y="{-450*((i//cols)%nrows)}"/>'
        else:frame=diagram(sh,colors)
        body=f'<svg x="0" y="0" width="800" height="450" viewBox="0 0 800 450" overflow="hidden">{frame}</svg>'
        title='Shot %s  /  %g – %g s     %s  ·  %s'%(sh['n'],sh['start'],sh['end'],sh.get('setup',''),sh.get('size',''))
        sub=(row['line']+'   '+row['action']).strip()
        sub=sub[:36]+'…' if len(sub)>37 else sub
        panels.append(f'<g transform="translate({30+(i%ncol)*840} {26+i//ncol*598})">{body}<text y="496" fill="#183534" font-size="25" font-weight="bold">{E(title)}</text><text y="540" font-size="19" fill="#385652">{E(sub)}</text></g>')
    return root+''.join(panels)+'</svg>'


def render(spec,res,previous,art,blender):
    plans=[tracks(*previous)] if previous else []
    plans.append(tracks(spec,res))
    tags=list(dict.fromkeys(t for plan in plans for t in plan['actors']))
    colors={t:COLORS[i%len(COLORS)] for i,t in enumerate(tags)}
    rows=[]
    for i,sh in enumerate(res['shots']):
        beat=spec['beats'][i] if len(spec.get('beats',[]))==len(res['shots']) else {}
        action=text(sh.get('do_final')) or text(beat.get('do'))
        lines=[f"{l.get('a','')}s {l.get('who','')} “{l.get('words','')}”" for l in sh.get('lines') or []]
        move=text((beat.get('force') or {}).get('move')) or str(sh.get('move',''))
        fields=['by','leak','listens','turn','sfx']
        detail=[]
        for k in fields:
            v=beat.get(k)
            if k in ('listens','turn') and isinstance(v,dict):v=v.get('by')
            phrase=text(v)
            if phrase and phrase not in detail:detail.append(phrase)
        if i==len(res['shots'])-1 and text(spec.get('end')):detail.append(text(spec['end']))
        cues={float(t) for line in [action,move]+detail
              for t in re.findall(r'(?<![0-9.])([0-9]+(?:[.][0-9]+)?)\s*(?:秒|s\b)',line)
              if sh['start']<=float(t)<=sh['end']}
        rows.append(dict(cues=sorted(cues),shot={k:sh.get(k) for k in ('n','start','end','setup','size','angle','view','move','order','present','sees','third','in_frame','lines')},
                         action=action,line=' / '.join(lines),movement=move,details=detail))
    if not rows:raise ValueError('no resolved shots')
    board=make_board(rows,art,colors)
    images,cols,nrows=art
    frames_inline=[] if images else [diagram(row['shot'],colors) for row in rows]
    data=dict(sid=spec['id'],duration=res['dur'],version=res.get('bundle',1),aspect=res['aspect'],colors=colors,
        rows=rows,plans=plans,images=images,columns=cols,gridRows=nrows,schemas=frames_inline,blender=blender)
    template=Path(__file__).with_name('action.html').read_text()
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    page=template.replace('@@SID@@',E(spec['id'])).replace('@@PAYLOAD@@',payload)
    manifest=dict(clip=spec['id'],version=res.get('bundle',1),shots=len(rows),art='local' if images else 'diagram',
        layers=plans,timing=[(x['shot']['start'],x['shot']['end']) for x in rows],
        board_sha256=hashlib.sha256(board.encode()).hexdigest())
    return board,page,manifest
