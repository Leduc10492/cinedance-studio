"""Offline shot routing. No access to a model, terminal, project state or network."""
import re

NUMBER = r'(?:\d{1,3}|[零〇一二两三四五六七八九十百]+)'
HEADER = re.compile(
    rf'(?im)(?:^\s*(?:[-*]+\s*)?|(?<=[。；;，,])\s*|[ \t]+(?=(?:分镜|镜头|shot\s*\d)))'
    rf'(?:\*\*)?(?:(?:(?:分镜|镜头|shot|镜|S)\s*(?:第\s*)?({NUMBER})(?:镜|号)?|第\s*({NUMBER})\s*(?:个)?(?:分镜|镜头|镜))'
    rf'|([0-9]{{1,3}})(?=[.、)）:：](?!\d)))\s*(?:\*\*)?[.、)）:：]?\s*')
QUOTES = re.compile(r'“([^”\n]+)”|「([^」\n]+)」|"([^"\n]+)"|『([^』\n]+)』')
# A labelled, quoted opening block is metadata. Keep all other quoted lines,
# even if somebody speaks exactly the same words later in the same shot.
_START = r'(?:^|[。；;\n])\s*'
_STORY = (r'(?:请|严格|已有|保留|沿用|锁定|原样保留|逐字保留)*'
          r'(?:场景(?:段|概述|原文)|整场(?:段|叙述|原文)|故事原文|story\b)')
_SUFFIX = r'\s*(?:严格|请|需)?\s*(?:原样使用|原样保留|逐字保留|沿用|锁定|使用|为|是)?\s*[：:]?\s*'
STORY_LABEL = re.compile(_START + _STORY + _SUFFIX, re.I)
OPENING_LABEL = re.compile(
    _START + r'(?:画面风格|风格(?:前缀|要求)?|Style(?:[ _]+Prefix)?|' + _STORY + ')' + _SUFFIX + r'\Z', re.I)
RANGE = re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:s|秒)?\s*[-–—~～至到]\s*(\d+(?:\.\d+)?)\s*(?:s|秒)',re.I)
# A weak verb requires a local object. Never bridge instructions, clauses,
# removed quotes or a second action to manufacture contact.
FIGHT = re.compile(
    r'边打边|一边打|打着打着|搏击|互殴|打斗|打戏|打架|打起来|交手|出拳|拳击|挥拳|一拳|刺拳|重拳|回拳|打中|挥掌|抡拳|抡起拳|肘击|扇了'
    r'|拳头\w{0,10}(?:命中|砸|撞|落在)|侧踢|踢向|飞踢|踢中|踢了|格挡|还击|还手|反击|掐住|袭击|扑倒|扭打|缠斗|厮打|搏斗|对打|过招'
    r'|对练|摔倒对方|摔打|摔跤|撂倒|拦腰|掌掴|耳光|巴掌|撞向|撞上(?:他|她|对方)|推搡|推开(?:他|她|对方)|推了\w{1,10}一把'
    r'|猛推|推向|撞开|压制|擒拿|锁喉|招架|架住|挥刀|夺刀|夺枪|缴械|挥剑|刀剑|追上\w{1,10}(?:摁|按|扑|拽)'
    r'|\b(?:fight|punch|kick|shove|grapple|wrestl|disarm|brawl|tackle|slap|parr)\w*\b'
    r'|\bgrab\w*\b(?:[ \t]+\w+){0,4}[ \t]+(?:wrist|arm|collar|him|her)\b', re.I)
# The patient is either a person, or a body part with an optional owner.
# Match a direct object, not an arbitrary span ending in a pronoun.
CONTACT = re.compile(
    r'(?:抓|拉|拽|按|扣|扯|钳|攥|捏|推|扭|反剪|甩开|扳|扼|挡|摁)'
    r'(?!\w{0,4}(?:自己|自身|本人|自个儿))'
    r'(?:住了?|紧了?|向|到|起|着|了|下|过|开|回|牢)?[ \t]*'
    r'(?:(?:对方|他|她)(?:(?:们?的)?(?:左|右|双)?手(?![\u3400-\u9fff])|(?!的|们的))'
    r'|(?:@[\w-]+[ \t]*的?|[\u3400-\u9fff]{1,4}的|[甲乙丙丁])?(?:左|右|两只|双|一侧|另一只)?'
    r'(?:衣领|领口|袖[口子]?|手腕|腕|胳膊|肩|前臂|拳|手臂|脖子|喉咙))')
ACT = re.compile(r'说[话道出着完我你他她]|[说问答喊道][:：，]|对白|台词|对话|质问|反问|低语|低声|耳语|开口|追问|回应|回答|喊|吼|说服|听见|听到|倾听|聆听|听着|听完|沉默|哽咽|反应|眼神|目光|视线|神情|情绪|表情|愣住|停顿|迟疑|犹豫|气愤|生气|愤怒|激动|微笑|落泪|泪|哭|笑|看向|望向|盯|凝视|对视|放下拳套|看.{0,4}一眼|停在原地|回头|咬唇|忍住|颤抖|紧张|害怕|惊讶|惊恐|皱眉|点头|摇头|垂眼|抬眼|喘息|\b(?:say|ask|tell|repl|listen|whisper|react|speak|shout|argu|hesitat|stare|flinch|cry|smil|dialog|glance)\w*\b',re.I)
NOT_FIGHT = re.compile(r'(?:没有|没有发生|不再|不要|无|避免|禁止|并未|未曾|no |without )(?:任何|发生|实际)?(?:身体接触|边打边|一边打|打着打着|搏击|互殴|打斗|打戏|打架|交手|动手|出拳|还手|还击|反击|fight\w*|punch\w*)',re.I)
TAG = re.compile(r'@[\w-]+',re.ASCII)
# Unquoted screenplay cues. Keep the colon separate from technical labels,
# aspect ratios and clock values. Semantic attribution is reviewed by the author.
CUE = re.compile(r'(?m)(?:^|(?<=[.!?。！？；;]))[ \t]*(?P<name>@?[A-Z][\w.-]*(?:[ \t]+[A-Z][\w.-]*){0,2}|[\u3400-\u9fff]{1,8})[：:][ \t]*'
                 r'(?P<text>(?![ \t“「『"])[^。\n.!?！？]+(?:[。.!?！？]+|(?=\n|$)))')
META_CUE = re.compile(r'(?i)^(?:style|color|camera|lighting|style prefix|time|duration|scene|shot|int|ext|prompt|sound|sfx|setting|'
                      r'风格|画面风格|风格前缀|场景|场地|道具|字幕|环境声|音效|时间|时长|原文|画幅|动作|标题|画面|要求|剧情|设定|灯光|镜头|分镜|背景|招牌|提示词)$')


def story_in_request(request, value):
    # A verbatim request or an explicitly introduced passage. Mere occurrence
    # elsewhere in the story (e.g. a summary appended after the draft) is not a lock.
    if request.strip() == value:
        return True
    for mark in STORY_LABEL.finditer(request):
        tail = request[mark.end():]
        for left, right in [('',''), ('「','」'), ('“','”'), ('『','』'), ('"','"')]:
            quoted = left + value + right
            if tail.startswith(quoted) and (right or not tail[len(quoted):].split('\n',1)[0].strip()):
                return True
    return False


def quotes(s):
    return [next(v for v in match.groups() if v is not None) for match in QUOTES.finditer(s)
            if not OPENING_LABEL.search(s,0,match.start())]


def cues(text):
    for match in CUE.finditer(text):
        if (not META_CUE.fullmatch(match['name']) and not HEADER.fullmatch(match['name'])
                and not OPENING_LABEL.search(text, 0, match.start('text'))):
            yield match


def quoted_speaker(before, cast):
    """Bind explicit speaker labels and unambiguous attribution. Leave pronouns to the author."""
    for name in sorted(cast,key=len,reverse=True):
        noun=re.escape(name)
        if re.search(r'(?:^|[\s。！？.!?，,：:])'+noun+r'(?:\s*[：:]|(?:低声|轻声|大声|小声|接着)?(?:喊道|问道|说道|说|问|回答|答|喊|道)[，,：:]?)\s*$',before):
            return name
        # Subject + a gaze at a partner + a speaking verb. The gaze target is not the speaker.
        if re.search(r'(?:^|[\s。！？.!?，,：:])'+noun+r'(?:看向|望向|盯着|望着|看着|转向)[^。！？.!?，,：:]{1,12}[，,]\s*(?:低声|轻声|大声|小声)?(?:说|问|答|喊|道)[：:]?\s*$',before):
            return name
    return None


def check_dialogue(source, utterances, non_dialogue=(), cast=()):
    """Bind each spoken line to a verbatim occurrence, in order. Quoted/labelled
    source lines cannot be silently dropped. The caller owns semantic attribution."""
    ignored=list(non_dialogue)
    markers=[]
    for match in QUOTES.finditer(source):
        if OPENING_LABEL.search(source,0,match.start()):
            continue
        speaker=quoted_speaker(source[:match.start()],cast)
        markers.append((match.start()+1,match.end()-1,speaker,'quote'))
    for m in cues(source):
        start=m.start('text')
        markers.append((start,start+len(m['text'].rstrip()),m['name'],'dialogue cue'))
    active=[]
    for a,b,name,kind in sorted(markers):
        word=source[a:b]
        if word in ignored:
            ignored.remove(word)
        else:
            active.append((a,b,name,kind))
    cursor=0
    spans=[]
    for item in utterances:
        word=item['line']
        if not isinstance(word,str) or not word.strip():
            raise ValueError('empty dialogue')
        # Prefer an actual cue over a homograph in narration or a locked title.
        at=next((a for a,b,_,_ in active if a>=cursor and source[a:b]==word),-1)
        if at<0:
            at=source.find(word,cursor)
        if at<0:
            raise ValueError('dialogue changed, invented or out of order: '+word)
        cursor=at+len(word)
        spans.append((at,cursor,item.get('who')))
    for a,b,name,kind in active:
        matches=[who for i,j,who in spans if i==a and (j==b or (kind!='quote' and j>b))]
        if not matches:
            raise ValueError('unaccounted '+kind+': register line or non_dialogue: '+source[a:b])
        if name in cast and name not in matches:
            raise ValueError('speaker changed for '+source[a:b])


def split(s):
    marks=list(HEADER.finditer(s))
    return [(s[m.end():marks[i+1].start()] if i+1<len(marks) else s[m.end():]).strip()
            for i,m in enumerate(marks)]


def route(text, shot=None):
    shot=shot or {}
    spoken=list(cues(text))
    body=text
    for m in reversed(spoken):
        body=body[:m.start('text')]+'\n'+body[m.end('text'):]
    body=NOT_FIGHT.sub('\n',QUOTES.sub('\n',body))
    fight=bool(shot.get('fight') or FIGHT.search(body) or CONTACT.search(body))
    acting=bool(fight or shot.get('say') or shot.get('face') or shot.get('listen')
                or quotes(text) or spoken or ACT.search(body))
    return [name for name,on in [('acting',acting),('fight',fight)] if on]


def route_fields(shot, *fields):
    required = set()
    for field in fields:
        required.update(route(field, shot))
    return [k for k in ('acting', 'fight') if k in required]


def plan(text, workflow='auto'):
    shots=split(text)
    if workflow=='auto':
        workflow='compiler' if shots or re.search(r'(?i)\bcompiler\b|逐镜细化|按(?:我的|原|已有)?分镜|按(?:原|已有)?镜头表|保留(?:原有|原)?镜次|照原镜头',text) else 'direct'
    return dict(workflow=workflow,shots=[dict(n=i,source=s,required=route(s))
                for i,s in enumerate(shots or [text],1)])
