"""Studio Quick. One host-authored draft, native builds and one chronological prompt."""
from collections import Counter
from copy import deepcopy
import importlib.util
from pathlib import Path
import math
import re
from types import SimpleNamespace

from routing import TAG, check_dialogue

RULES = Path(__file__).resolve().parents[2] / 'cinedance-scene/scripts/cd_rules.py'
STORY = ('setting', 'intent', 'stakes', 'direction', 'subtext', 'peak', 'mood', 'look', 'key_image')


def paragraph(text, name):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text.splitlines()) != 1
        or '\n' in text
        or '\r' in text
    ):
        raise ValueError(f'{name}: expected one nonempty paragraph')
    return text


def style_advice(prefix):
    # Run the bundled style checker without invoking the full scene pipeline.
    spec = importlib.util.spec_from_file_location('cd_rules', RULES)
    rules = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rules)
    scene = SimpleNamespace(spec={'style_prefix': prefix}, lang='zh')
    return [message for _, code, message in rules.style_findings(scene) if code == 'CD-STYLE']


def sec(t):
    return f'{round(t, 4):g}'


def sentence(text):
    text = text.strip()
    return text if re.search(r'[。！？.!?][”」]?$', text) else text + '。'


def interval(at, until=None):
    return sec(at) + ('–' + sec(until) if until is not None else '') + '秒'


def chinese(value):
    if isinstance(value, dict):
        return value['zh']
    return value[-1] if isinstance(value, list) else value


def cards(c):
    out = []
    for name, person in c['people'].items():
        text = name + '　' + sentence(person['look'])
        if person.get('voice'):
            text += '声线　' + sentence(chinese(person['voice']))
        if person.get('play'):
            text += sentence(person['play'])
        out.append(text)
    location = c['location']
    out.append('场地　' + sentence(location['place']) + sentence(location['light']))
    for name, prop in c['props'].items():
        out.append(name + '　' + sentence(prop['look']) + sentence(prop['states']))
    return '人物、场地与物件\n' + '\n'.join(out) if c['people'] or c['props'] else out[0]


def audio(c, lines):
    out = []
    if c.get('silent'):
        return '声音　'+sentence(c['mix'])
    if lines:
        out.extend(['对白与声音', '每句仅由标明的说话人用原语说一次。入画说话时，口型跟随起声与收音。'])
        group = None
        for start, word in lines:
            if group != word['group']:
                group = word['group']
                if len({v['group'] for _, v in lines}) > 1:
                    out.append('对话段 ' + str(group))
            who = word['who'] + (' 对 ' + word['to'] if word.get('to') else '')
            out.append(f'{interval(start, word["until"])}　{who}（{word["lang"]}）　“{word["line"]}”')
    else:
        out.append('声音')
    out.append(sentence(c['bed']) + sentence(c['mix']))
    return '\n'.join(out)


def shot_text(s, r, events):
    head = f'镜头{r["n"]}（{interval(r["start"], r["end"])}）　'
    body = ''.join(sentence(s[k]) for k in ('camera', 'position', 'focus'))
    # Print one clock for simultaneous cues. Do not erase a different end time.
    groups = {}
    for event in events:
        ranges = groups.setdefault(event['at'], {})
        texts = ranges.setdefault(event.get('until'), [])
        value = sentence(event['text'])
        if value not in texts:
            texts.append(value)
    for at, ranges in groups.items():
        if len(ranges) == 1:
            until, words = next(iter(ranges.items()))
            body += interval(at, until) + '，' + ''.join(words)
        else:
            body += interval(at) + '，'
            for until, words in sorted(ranges.items(), key=lambda item: item[0] or 0):
                body += ('持续至' + sec(until) + '秒，' if until is not None else '') + ''.join(words)
    return head + body + sentence(s['cut'])


def check(ok, why):
    if not ok:
        raise ValueError(why)


def pair(v, name):
    check(isinstance(v,list) and len(v)==2, name+' needs [English,中文]')
    for text in v:
        paragraph(text,name)


def exception(value, name, source):
    if not isinstance(value,dict):
        return None
    if set(value)=={'omit'}:
        return '',dict(origin='omit',reason=paragraph(value['omit'],name+'.omit'))
    if set(value)=={'verbatim','source'}:
        text=paragraph(value['verbatim'],name)
        where=paragraph(value['source'],name+'.source')
        if where in ('request','request.txt','原文'):
            check(text in source, name+' differs from request.txt')
        return text,dict(origin='verbatim',source=where)
    return None


def opening(d, source, drama, acting, peak):
    value=d.get('style_prefix',d.get('style'))
    check('style' not in d or d['style']==value,'conflicting style and style_prefix')
    style=exception(value,'style',source)
    if not style:
        text=paragraph(value,'style_prefix')
        check(text.startswith('Style：') and text.endswith('。'),'write Style：…。 or mark a verbatim lock')
        labels=re.findall(r'(?:^|。)\s*([a-zA-Z ]+)：',text)
        check(len(set(labels))>1 or '，' in text,'expand the style brief into visible results')
        check(all(v.strip() for v in re.findall(r'[a-zA-Z ]+：([^。]*)',text)),'empty style clause')
        check(text[6:-1].strip() not in source,'expand the direction or mark a verbatim prefix')
        style=text,dict(origin='authored',clauses=labels,advice=style_advice(text))
    v=d.get('overview')
    scene=exception(v,'overview',source)
    if not scene:
        fields={'setting','intent','mood','look','key_image'}
        if acting:fields.add('direction')
        if drama:fields.update(('stakes','subtext'))
        if drama or peak:fields.add('peak')
        check(isinstance(v,dict),'overview must be a treatment or an explicit lock')
        check(not (set(v)-set(STORY)),'unknown overview fields '+str(sorted(set(v)-set(STORY))))
        check(fields<=v.keys(),'overview missing '+str(sorted(fields-v.keys())))
        order=[k for k in STORY if k in v]
        parts=[sentence(paragraph(v[k],'overview.'+k)) for k in order]
        check(len(set(parts))==len(parts),'repeated overview clauses')
        scene=''.join(parts),dict(origin='treatment',fields=order)
    d['style'],d['overview']=style[0],scene[0]
    return dict(style=style[1],overview=scene[1])


def absolute(start,length,offset,where,edge=False):
    check(type(offset) in (float,int) and 0<=offset<=length and (edge or offset<length),
          where+' must be relative to this shot, within '+str(length)+'s')
    return round(start+offset,4)


def prepare(source, original, workflow):
    """Normalize only in memory. Preserve the exact authored values in shots.json."""
    d=deepcopy(original)
    d['_studio']=True
    check(d.get('shots') and isinstance(d['shots'],list),'expected nonempty shots')
    for k in ('aspect','end','continuity','mix'):
        paragraph(d.get(k),k)
    if not d.get('silent'):paragraph(d.get('bed'),'bed')
    for k in ('place','light'):
        paragraph(d.get('location',{}).get(k),'location.'+k)
    people=d.setdefault('people',{})
    cast=d.setdefault('cast',{n:v.get('age') for n,v in people.items()})
    check(set(cast)==set(people),'cast and people must use the same names')
    for name,v in people.items():
        paragraph(v.get('look'),name+'.look')
        for key in ('want','against','tactic','eyes','hides','inner','voice'):
            if key in v:pair(v[key],name+'.'+key)
        if 'age' in v:check(cast[name]==v['age'],'conflicting cast age')
    for name,prop in d.setdefault('props',{}).items():
        for k in ('look','states'):paragraph(prop.get(k),name+'.'+k)
    ignored=[]
    for item in d.get('non_dialogue',[]):
        paragraph(item.get('reason'),'non_dialogue.reason')
        text=paragraph(item.get('text'),'non_dialogue.text')
        check(text in source,'non_dialogue text absent from source')
        ignored.append(text)
    d['_unspoken']=ignored
    refs=d.get('references',{})
    check(set(refs)==set(TAG.findall(source)),'declare all and only supplied tags')
    for k,v in refs.items():paragraph(v,k)
    clock=last=group=0
    lines=[]
    groups=[]
    peak=None
    for i,s in enumerate(d['shots'],1):
        where='shot '+str(i)+' '
        t=s['t']
        check(type(t) in (int,float) and math.isfinite(t) and t>0 and t==round(t,4),where+'invalid duration')
        for k in ('camera','position','focus','cut'):
            paragraph(s.get(k),where+k)
        if s.get('fight'):
            check(float(t).is_integer(),where+'K-WINDOW needs whole seconds. Preserve user locks, report conflicts')
            check('at' in s,where+'supply the contact time')
        if s.get('peak'):
            check(peak is None,'choose one peak shot')
            peak=i
        if s.get('insert'):
            check(not any(s.get(k) for k in ('who','to','face','say','listen','fight')),where+'insert with acting')
        if s.get('who'):
            check(s['who'] in people,where+'unknown performer')
            paragraph(s.get('frame'),where+'frame')
            pair(s.get('do'),where+'do')
            pair(s.get('face'),where+'face')
            check(not s.get('to') or (s['to'] in people and s['to']!=s['who']),where+'unknown partner')
        else:
            check(s.get('insert') or not people,where+'specify who or mark insert')
            if isinstance(s.get('do'),list):pair(s['do'],where+'do')
            else:paragraph(s.get('do'),where+'do')
        s.setdefault('at',0)
        if s.get('face'):s.setdefault('face_at',s['at'])
        if d.get('silent'):
            check(not any(s.get(k) for k in ('say','sound','sounds')),where+'sound in silent prompt')
        if s.get('say'):
            check(s.get('who'),where+'speech needs a performer')
            paragraph(d.get('speech'),where+'speech')
            if isinstance(s['say'],dict):s['say']=[s['say']]
            for j,line in enumerate(s['say']):
                a=line.setdefault('who',s['who'])
                b=line.setdefault('to',s.get('to') if a==s['who'] else s['who'])
                check(a in people and (not b or (b in people and a!=b)),where+'invalid speaker or addressee')
                check(people[a].get('voice'),a+' needs voice')
                pair(line.get('how'),where+'how')
                line.setdefault('lang',d['speech'])
                paragraph(line['lang'],where+'lang')
                start=absolute(clock,t,line.get('at'),where+'say.at')
                stop=absolute(clock,t,line.get('until'),where+'say.until',True)
                check(last<=start<stop,where+'overlapping, reversed or cut-off speech')
                last=stop
                g=line.setdefault('group',1)
                check(type(g)==int and g>0 and group<=g<=group+1,where+'invalid dialogue group')
                if group!=g:
                    groups.append(dict(group=g,at=start,until=stop,turns=[]))
                else:
                    groups[-1]['turns'].append(round(start-groups[-1]['until'],4))
                    groups[-1]['until']=stop
                group=g
                if j==0 and s.get('listen'):
                    for k in ('listen','listen_at','listener'):
                        if k in s:check(line.setdefault(k,s[k])==s[k],where+'conflicting '+k)
                if b or line.get('listen'):
                    listener=line.setdefault('listener',b)
                    check(listener in people and listener!=a,where+'invalid listener')
                    pair(line.get('listen'),where+'listen')
                    at=absolute(clock,t,line.get('listen_at'),where+'listen_at')
                    check(at>=start,where+'listener reacts before speech, put preparation in events')
                    if j==0:
                        for k in ('listener','listen','listen_at'):s[k]=line[k]
                line['_start'],line['_stop']=start,stop
                lines.append(line)
        clock=round(clock+t,4)
    check_dialogue(source,lines,ignored,cast)
    for i,g in enumerate(groups):
        g['before']=round(g['at']-(groups[i-1]['until'] if i else 0),4)
        g['after']=round((groups[i+1]['at'] if i+1<len(groups) else clock)-g['until'],4)
    acting=any(s.get('who') for s in d['shots'])
    drama=d.get('drama',bool(lines or (acting and peak)))
    if drama:check(peak,'mark the turning shot peak:true')
    check(not lines or acting,'speech requires performance')
    check(not d.get('silent') or not d.get('bed'),'silent prompt cannot have a sound bed')
    for name,v in people.items():
        if acting:
            paragraph(v.get('play'),name+'.play')
            for k in ('want','against','tactic','eyes'):pair(v.get(k),name+'.'+k)
    treatment=opening(d,source,drama,acting,peak)
    t=d['shots'][-1]['t']
    end=absolute(clock-t,t,d.get('end_at'),'end_at',bool(d.get('cut_on_action')))
    check(not d.get('cut_on_action') or end==clock,'cut_on_action must fall at the cut')
    return d,dict(opening=treatment,timing=dict(duration=clock,peak=peak,ending_at=end,hold=round(clock-end,4),
                  dialogue_groups=groups),timeline=[],reference_order=[])


def deliver(d,source,rows,beats,names,review):
    """Use the original builders as the source of every authored performance cue."""
    paragraphs=[]
    lines=[]
    for s,r,beat in zip(d['shots'],rows,beats):
        start,t=r['start'],s['t']
        events=[]
        def put(key,at,text,until=None,*,edge=False):
            lo=absolute(start,t,at,key,edge)
            hi=None if until is None else absolute(start,t,until,key+'.until',True)
            check(hi is None or hi>lo,'invalid '+key+' interval')
            events.append(dict(at=lo,until=hi,track=key,text=paragraph(text,key)))
        if not r['required']:
            put('action',s['at'],chinese(s['do']),s.get('until'))
        else:
            move=chinese(beat['do'])
            if s.get('fight'):
                move=chinese(s['do'])
                if s.get('fight')=='hit' and s.get('target'):
                    target=chinese(beat['contact']['part'])
                    if target not in move:move=sentence(move)+'接触点在'+target
            put('contact' if s.get('fight') else 'action',s['at'],move,s.get('until'))
            if beat.get('contact'):put('impact',s['at'],chinese(beat['contact']['end']))
            check(s.get('face') and beat.get('face'),'missing performance result')
            put('face',s['face_at'],chinese(beat['face']))
            check(len(s.get('say',[]))==len(beat.get('say',[])),'acting dropped speech')
            for j,(line,spoken) in enumerate(zip(s.get('say',[]),beat.get('say',[]))):
                check((line['who'],line['line'],line['_start'])==(names[spoken['who']],spoken['line'],spoken['t']),
                      'acting changed speaker, text or onset')
                lines.append((line['_start'],dict(line,until=line['_stop'])))
                put('voice',line['at'],line['who']+' '+chinese(spoken['how']),line['until'])
                if line.get('listen'):
                    by=chinese(line['listen'])
                    if j==0:
                        verified=beat.get('listens',{})
                        check(names.get(verified.get('who'))==line['listener'] and by in chinese(verified['by']),
                              'listener changed in acting')
                    put('listener',line['listen_at'],by)
            if s.get('listen') and not s.get('say'):
                check(beat.get('listens') and chinese(s['listen']) in chinese(beat['listens']['by']),'listener lost')
                put('listener',s['listen_at'],chinese(s['listen']))
        for track in ('events','moves','sounds'):
            for cue in s.get(track,[]):
                put(track,cue['at'],cue['text'],cue.get('until'))
        if s.get('sound'):put('sound',s.get('sound_at',0),s['sound'])
        if r is rows[-1]:
            put('ending',d['end_at'],d['end'],None if d.get('cut_on_action') else t,edge=True)
        events.sort(key=lambda event:event['at'])
        para=shot_text(s,r,events)
        for phrase in s.get('keep',[]):check(phrase in para,'missing shot lock '+phrase)
        if r['source']!=source:
            for tag in TAG.findall(r['source']):check(tag in para,'missing shot tag '+tag)
        paragraphs.append(para)
        review['timeline'].append(dict(n=r['n'],sound='silent' if d.get('silent') else ('cues+bed' if s.get('sounds') or s.get('sound') else 'bed'),events=[{k:v for k,v in e.items() if k!='text'} for e in events]))
    first=[]
    if d['style']:first.append(d['style'])
    if d['overview']:first.append('场景　'+d['overview'])
    tail='连续性　'+d['aspect']+'。'+sec(rows[-1]['end'])+'秒，'+str(len(rows))+'镜。'+sentence(d['continuity'])
    pages=[cards(d),audio(d,lines),*paragraphs,tail]
    refs=d.get('references',{})
    tags=list(dict.fromkeys(TAG.findall('\n'.join(first+pages))+list(refs)))
    check(set(tags)==set(TAG.findall(source))==set(refs),'reference tags changed')
    if tags:first.append('参考素材\n'+'\n'.join(k+'　'+refs[k] for k in tags))
    review['reference_order']=tags
    prompt='\n\n'.join(first+pages)+'\n'
    check(set(TAG.findall(prompt))==set(tags),'unexpected tag in reference description')
    for phrase in d.get('keep',[]):check(phrase in prompt,'missing locked phrase '+phrase)
    for word,count in Counter(v['line'] for _,v in lines).items():
        check(prompt.count('“'+word+'”')==count,'duplicate or missing dialogue '+word)
    return prompt
