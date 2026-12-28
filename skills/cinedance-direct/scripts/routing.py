"""Offline shot routing. No access to a model, terminal, project state or network."""
import re

NUMBER = r'(?:\d{1,3}|[零〇一二两三四五六七八九十百]+)'
HEADER = re.compile(
    rf'(?im)(?:^\s*(?:[-*]+\s*)?|(?<=[。；;，,])\s*|[ \t]+(?=(?:分镜|镜头|shot\s*\d)))'
    rf'(?:\*\*)?(?:(?:(?:分镜|镜头|shot|镜|S)\s*(?:第\s*)?({NUMBER})(?:镜|号)?|第\s*({NUMBER})\s*(?:个)?(?:分镜|镜头|镜))'
    rf'|([0-9]{{1,3}})(?=[.、)）:：](?!\d)))\s*(?:\*\*)?[.、)）:：]?\s*')
QUOTES = re.compile(r'“([^”\n]+)”|「([^」\n]+)」|"([^"\n]+)"|『([^』\n]+)』')
RANGE = re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:s|秒)?\s*[-–—~～至到]\s*(\d+(?:\.\d+)?)\s*(?:s|秒)',re.I)
FIGHT = re.compile(r'边打边|一边打|打着打着|搏击|互殴|打斗|打戏|打架|打起来|交手|出拳|拳击|挥拳|一拳|刺拳|重拳|回拳|打中|挥掌|抡拳|抡起拳|肘击|扇了|拳头.{0,10}(?:命中|砸|撞|落在)|侧踢|踢向|飞踢|踢中|踢了|格挡|还击|还手|反击|掐住|袭击|扑倒|扭打|缠斗|厮打|搏斗|对打|过招|对练|摔倒对方|摔打|摔跤|撂倒|拦腰|掌掴|耳光|巴掌|撞向|撞上(?:他|她|对方)|推搡|推开(?:他|她|对方)|推了.+一把|猛推|推向|撞开|压制|擒拿|锁喉|招架|架住|挥刀|夺刀|夺枪|缴械|挥剑|刀剑|追上.+(?:摁|按|扑|拽)|(?:抓|拉|拽|按|扣|扯|钳|攥|捏|推|扭|反剪|甩开|扳|扼|挡).{0,10}(?:衣领|领口|袖[口子]?|手腕|腕|胳膊|肩|前臂|拳|对方|他|她)|\b(?:fight|punch|kick|shove|grapple|wrestl|disarm|brawl|tackle|slap|parr)\w*\b|\bgrab\w*\b.{0,22}\b(?:wrist|arm|collar|him|her)\b',re.I)
ACT = re.compile(r'说[话道出着完我你他她]|[说问答喊道][:：，]|对白|台词|对话|质问|反问|低语|低声|耳语|开口|追问|回应|回答|喊|吼|说服|听见|听到|倾听|聆听|听着|听完|沉默|哽咽|反应|眼神|目光|视线|神情|情绪|表情|愣住|停顿|迟疑|犹豫|气愤|生气|愤怒|激动|微笑|落泪|泪|哭|笑|看向|望向|盯|凝视|对视|放下拳套|看.{0,4}一眼|停在原地|回头|咬唇|忍住|颤抖|紧张|害怕|惊讶|惊恐|皱眉|点头|摇头|垂眼|抬眼|喘息|\b(?:say|ask|tell|repl|listen|whisper|react|speak|shout|argu|hesitat|stare|flinch|cry|smil|dialog|glance)\w*\b',re.I)
NOT_FIGHT = re.compile(r'(?:没有|没有发生|不再|不要|无|避免|禁止|并未|未曾|no |without )(?:任何|发生|实际)?(?:身体接触|边打边|一边打|打着打着|搏击|互殴|打斗|打戏|打架|交手|动手|出拳|还手|还击|反击|fight\w*|punch\w*)',re.I)
TAG = re.compile(r'@[\w-]+',re.ASCII)


def quotes(s):
    return [next(v for v in match.groups() if v is not None) for match in QUOTES.finditer(s)]


def split(s):
    marks=list(HEADER.finditer(s))
    return [(s[m.end():marks[i+1].start()] if i+1<len(marks) else s[m.end():]).strip()
            for i,m in enumerate(marks)]


def route(text, shot=None):
    shot=shot or {}
    body=NOT_FIGHT.sub('',QUOTES.sub('',text))
    fight=bool(shot.get('fight') or FIGHT.search(body))
    acting=bool(fight or shot.get('say') or shot.get('face') or shot.get('listen')
                or quotes(text) or ACT.search(body))
    return [name for name,on in [('acting',acting),('fight',fight)] if on]


def plan(text, workflow='auto'):
    shots=split(text)
    if workflow=='auto':
        workflow='compiler' if shots or re.search(r'(?i)\bcompiler\b|逐镜细化|按(?:我的|原)?分镜|按镜头表|保留镜次|照原镜头',text) else 'direct'
    return dict(workflow=workflow,shots=[dict(n=i,source=s,required=route(s))
                for i,s in enumerate(shots or [text],1)])
