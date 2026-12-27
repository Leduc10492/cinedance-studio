#!/usr/bin/env python3
"""The Chinese grammar lint, the safe repairs of template fills, the whole-word rare-word swaps
and the Chinese measure words, species and colour names.

    import zhgrammar as ZG
    hits = ZG.lint(text)                      # [(rule id, severity, start, end, snippet)] on the masked text
    text2, done = ZG.repair(text)             # the 'fix' rules applied outside the protected spans; done = [(id, before, after)]
    text2, changed, reverted = ZG.swap(text, protect=[...])
    ZG.count_phrase('那本绿色布面账本', 1)    # -> '一本'
    ZG.species_zh('goat') -> '山羊';  ZG.colour_zh('dark brown') -> '深棕色';  ZG.animal_mw('海福特母牛') -> '头'

Reads lib_zh.json only; never imports g40.py. Standard library only. Every text is linted with the spoken lines {...},
the quoted spans (“…”, "…", 「…」, 『…』) masked; a hit inside them is never reported and never repaired.

CLI:
    python3 scripts/zhgrammar.py lint PROMPT.txt [...]      per-rule counts and the first examples
    python3 scripts/zhgrammar.py repair PROMPT.txt           the repaired text on stdout
    python3 scripts/zhgrammar.py harvest DIR [...] --out POOLS.json   real slot values from scene folders
    python3 scripts/zhgrammar.py selftest POOLS.json        fill every Chinese template with them and lint (exit 1 on a fault)
"""
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_L = None
_C = {}
HAN = re.compile(r'[^\x00-\x7f\W]')      # any non-ASCII word character: compiles fifty times faster than the Han range
PROTECT = re.compile(r'\{[^{}\n]*\}|“[^”\n]*”|"[^"\n]*"|「[^」\n]*」|『[^』\n]*』')
TAG = re.compile(r'@[A-Za-z0-9_]+')
LATIN = re.compile(r"(?<![A-Za-z0-9_@'])[a-z][a-z'\-]*(?![A-Za-z0-9_])")
LABELS = set('TASK REFERENCES WHO PLAYS WHAT LINES WHERE EVERYONE IS MAP START MOVES LINE SET-UPS SET UPS END SHOT LIST '
             'FORMAT SOUND FRAME VIEW CAMERA LIGHT ACTION MOVE PLACE PHYSICS REFERENCE DETAIL STYLE LOCKS STATES FOCUS '
             'WEATHER FIRST BODY FIGHT FAR GOAL CAST'.split())


def lib():
    global _L
    if _L is None:
        with open(os.path.join(HERE, 'lib_zh.json'), encoding='utf-8') as f:
            _L = json.load(f)
        _compile(_L)
    return _L


def _rules():
    """The lint rules, compiled on first use (a build that never lints Chinese never compiles them)."""
    if 'rules' not in _C:
        rules = []
        for r in lib()['lint']:
            c = dict(r)
            c['re'] = None          # compiled on first use, and only when the text holds one of the rule's `pre` words
            c['ctx_re'] = None
            c['fix_re'] = None      # compiled when the rule's own pattern first finds a fault (repair)
            rules.append(c)
        _C['rules'] = rules
    return _C['rules']


def _compile(L):
    _C['latin_ok'] = set(L.get('latin_ok') or [])
    nouns = sorted(L['mw']['nouns'], key=lambda x: len(x[0]), reverse=True)
    _C['mw_nouns'] = nouns
    _C['mw_lead'] = re.compile(r'^(?:那|这|一|两|三|四|五|六|七|八|九|十|\d+)(本|副|把|张|支|盏|根|双|捆|叠|袋|罐|箱|条|件|顶|块|封|瓶|杯|串|台|辆|艘|枚|只|对|个|份|套|面|颗|片|朵|束|部|列|位|头|匹)')
    _C['mw_in'] = re.compile(r'(?:那|这|一)(本|副|把|张|支|盏|根|双|捆|叠|袋|罐|箱|条|件|顶|块|封|瓶|杯|串|台|辆|艘|枚|只|对|份|套|面|颗|片|朵|束|部)(?=[^\x00-\x7f\W])')
    _C['num_lead'] = re.compile(r'^(?:两|三|四|五|六|七|八|九|十|\d+)(?:本|副|把|张|支|盏|根|双|捆|叠|袋|罐|箱|条|件|顶|块|封|瓶|杯|串|台|辆|艘|枚|只|对|个|份|套|面|颗|片|朵|束|部)')
    # swaps: (form, to, entry) longest first; one alternation
    forms = []
    for e in L['swaps']['entries']:
        for f, t in e['forms']:
            forms.append((f, t, e))
    forms.sort(key=lambda x: len(x[0]), reverse=True)
    _C['swap_forms'] = forms
    _C['swap_re'] = re.compile('|'.join(re.escape(f) for f in dict.fromkeys(f for f, _, _ in forms))) if forms else None
    for e in L['swaps']['entries']:
        e['_ctx'] = re.compile(e['ctx_before']) if e.get('ctx_before') else None


def rules():
    return _rules()


def _live(r, t):
    """The rule's compiled pattern when the text can hold its fault (a `pre` word is in it), else None."""
    if not r.get('rx'):
        return None
    if r.get('pre') and not any(w in t for w in r['pre']):
        return None
    if r['re'] is None:
        r['re'] = re.compile(r['rx'], re.M)
        r['ctx_re'] = re.compile(r['ctx']) if r.get('ctx') else None
    return r['re']


# ---------------------------------------------------------------- masking

def mask(text, tags=False):
    """The text with every protected span blanked (same length, braces and quotes kept), so offsets stay aligned."""
    def blank(m):
        s = m.group(0)
        return s[0] + '…' * (len(s) - 2) + s[-1] if len(s) >= 2 else s
    t = PROTECT.sub(blank, text or '')
    if tags:
        t = TAG.sub(lambda m: '\x07' * len(m.group(0)), t)
    return t


def protected_spans(text, extra=()):
    """[(a, b)] of the spans no rewrite may touch: spoken lines, quotes, @tags and the extra literal strings (names,
    the bible's identity texts) where they occur."""
    sp = [(m.start(), m.end()) for m in PROTECT.finditer(text)] + [(m.start(), m.end()) for m in TAG.finditer(text)]
    for s in extra:
        if s and len(s) >= 2:
            i = text.find(s)
            while i >= 0:
                sp.append((i, i + len(s)))
                i = text.find(s, i + len(s))
    return sorted(sp)


def _inside(spans, a, b):
    return any(x < b and a < y for x, y in spans)


# ---------------------------------------------------------------- the lint

def latin_hits(text):
    t = mask(text, tags=True)
    out = []
    for m in LATIN.finditer(t):
        w = m.group(0)
        if w in _C['latin_ok'] or w.upper() in LABELS:
            continue
        # an ASCII time unit after a number ("0–0.5 s") is a label
        if w == 's' and re.search(r'\d\s*$', t[max(0, m.start() - 3):m.start()]):
            continue
        out.append(m)
    return out


def lint(text, only=None):
    """[(id, sev, start, end, snippet)] over the masked text (spoken lines and quotes never hit)."""
    lib()
    t = mask(text)
    out = []
    for r in _rules():
        if only and r['id'] not in only:
            continue
        if r.get('kind') == 'latin':
            ms = latin_hits(text)
        else:
            rx = _live(r, t)
            if rx is None or (r['ctx_re'] is not None and not r['ctx_re'].search(t)):
                continue
            ms = list(rx.finditer(t))
        for m in ms:
            a, b = m.start(), m.end()
            out.append((r['id'], r['sev'], a, b, t[max(0, a - 14):b + 14].replace('\n', ' ')))
    return out


def counts(text):
    c = collections.Counter()
    for h in lint(text):
        c[h[0]] += 1
    return c


# ---------------------------------------------------------------- the safe repairs

def repair(text, ids=None):
    """Apply every 'fix' rule outside the protected spans, until nothing changes (three passes at most).
    Returns (text, [(id, before snippet, after snippet)]). A rule runs only when its own pattern finds the fault in the
    masked text (fast on a clean prompt)."""
    lib()
    done = []
    for _ in range(3):
        changed = False
        masked = mask(text)
        for r in _rules():
            if r['sev'] != 'fix' or not r.get('fix') or (ids and r['id'] not in ids):
                continue
            rx_ = _live(r, masked)
            if rx_ is None or not rx_.search(masked):
                continue
            if r['fix_re'] is None:
                r['fix_re'] = [(re.compile(p), rep) for p, rep in r['fix']]
            for rx, rep in r['fix_re']:
                if not rx.search(masked):
                    continue
                spans = protected_spans(text)
                out, pos, hit = [], 0, False
                for m in rx.finditer(text):
                    if _inside(spans, m.start(), m.end()):
                        continue
                    new = m.expand(rep)
                    if new == m.group(0):
                        continue
                    out.append(text[pos:m.start()])
                    out.append(new)
                    a = max(0, m.start() - 8)
                    done.append((r['id'], text[a:m.end() + 8].replace('\n', ' '), (text[a:m.start()] + new + text[m.end():m.end() + 8]).replace('\n', ' ')))
                    pos = m.end()
                    hit = True
                if hit:
                    out.append(text[pos:])
                    text = ''.join(out)
                    masked = mask(text)
                    changed = True
        if not changed:
            break
    return text, done


def faults(text):
    """The ids of the 'fix' rules whose own pattern finds a fault anywhere in the text (one pass over a whole prompt, so
    repair runs on its blocks only when there is something to repair)."""
    m = mask(text)
    out = set()
    for r in _rules():
        if r['sev'] == 'fix' and r.get('fix'):
            rx = _live(r, m)
            if rx is not None and rx.search(m):
                out.add(r['id'])
    return out


# ---------------------------------------------------------------- the whole-word swaps

SENT = re.compile(r'[^。；！？\n]*[。；！？]?')


def _sound_run(text, a, b, sound):
    """True when the span touches a run of two or more sound characters (嘎吱, 噼噼啪啪)."""
    i, j = a, b
    while i > 0 and text[i - 1] in sound:
        i -= 1
    while j < len(text) and text[j] in sound:
        j += 1
    run = text[i:j]
    return sum(1 for ch in run if ch in sound) >= 2


def swap(text, protect=(), sound=''):
    """The rare-word swaps on whole words only. protect: literal strings that stay as written (names, identity
    texts). Returns (text, changed, reverted): changed = [(form, to, sentence before, sentence after)], reverted = the
    same for a sentence whose swap was undone because the ZH lint found a new fault in it."""
    lib()
    rx = _C['swap_re']
    if rx is None or not text or not HAN.search(text):
        return text, [], []
    spans = protected_spans(text, protect)
    by_form = {}
    for f, t, e in _C['swap_forms']:
        by_form.setdefault(f, []).append((t, e))
    edits = []      # (a, b, new, form)
    for m in rx.finditer(text):
        a, b = m.start(), m.end()
        if _inside(spans, a, b) or (sound and _sound_run(text, a, b, sound)):
            continue
        f = m.group(0)
        chosen = None
        for t, e in by_form[f]:
            na, nb = e.get('not_after') or '', e.get('not_before') or ''
            if na and a > 0 and text[a - 1] in na:
                continue
            if nb and b < len(text) and text[b] in nb:
                continue
            if e.get('_ctx') is not None:
                head = text[max(0, a - 12):a]
                if not e['_ctx'].search(head):
                    continue
            chosen = t
            break
        if chosen is None or chosen == f:
            continue
        # 2.2.0: the swap's own intensity adverb never stacks on one already there (牢牢攥着 -> 牢牢握着, never 牢牢紧紧握着)
        adv = re.match(r'(?:紧紧|牢牢|死死|稳稳|狠狠|使劲)', chosen)
        if adv and re.search(r'(?:紧紧|牢牢|死死|稳稳|狠狠|使劲|用力)地?$', text[max(0, a - 3):a]):
            chosen = chosen[adv.end():]
        edits.append((a, b, chosen, f))
    if not edits:
        return text, [], []
    # per sentence: apply, lint again, revert the sentence's swaps if a rule fires that did not fire before
    out, changed, reverted = [], [], []
    pos = 0
    for sm in SENT.finditer(text):
        s0, s1 = sm.start(), sm.end()
        if s0 == s1:
            continue
        out.append(text[pos:s0])        # the line breaks between sentences
        pos = s1
        mine = [e for e in edits if s0 <= e[0] < s1]
        seg = text[s0:s1]
        if not mine:
            out.append(seg)
            continue
        new, p = [], s0
        for a, b, t, f in mine:
            new.append(text[p:a])
            new.append(t)
            p = b
        new.append(text[p:s1])
        nseg = ''.join(new)
        before = collections.Counter(h[0] for h in lint(seg))
        after = collections.Counter(h[0] for h in lint(nseg))
        worse = [k for k in after if after[k] > before.get(k, 0)]
        rows = [(f, t, seg.strip(), nseg.strip()) for a, b, t, f in mine]
        if worse:
            reverted += [r + (','.join(worse),) for r in rows]
            out.append(seg)
        else:
            changed += rows
            out.append(nseg)
    return ''.join(out) + text[pos:], changed, reverted


def swap_keys():
    """Every character that a swap form names (for the bible tip: a character is listed only when it is rare)."""
    lib()
    return {ch for f, _, _ in _C['swap_forms'] for ch in f}


# ---------------------------------------------------------------- measure words, numerals, species, colours

def numeral(n):
    nums = lib()['numerals']
    if isinstance(n, int) and 0 <= n < len(nums):
        return nums[n]
    return str(n)


def head_mw(name, default=None):
    """The measure word of a thing by the head noun at the end of its name (账本 -> 本, 纸牌 -> 副)."""
    L = lib()
    nm = re.sub(r'[（(][^）)]*[）)]$', '', (name or '').strip())
    for noun, mw in _C['mw_nouns']:
        if nm.endswith(noun):
            return mw
    return default if default is not None else L['mw']['default']


def count_phrase(name, count, mw=None):
    """The counted phrase that follows 正好 for a thing: 一本, 两只, 一双 (a pair noun with an even count), or '' when the
    name already carries its own numeral and measure word (两本护照). A bible `mw` wins."""
    L = lib()
    nm = (name or '').strip()
    try:
        n = int(count)
    except (TypeError, ValueError):
        n = 1
    if _C['num_lead'].match(nm):
        return ''
    lead = _C['mw_lead'].match(nm) or _C['mw_in'].search(nm)
    if mw:
        m = mw
    elif lead:
        m = lead.group(1)
    else:
        m = head_mw(nm)
    M = L['mw']
    if lead and m in ('双', '副', '对') and not mw:
        return numeral(n // 2 if n >= 2 and n % 2 == 0 else n) + m      # the name counts pairs (那双鞋: 2 shoes = 一双)
    pair = next((p for p in sorted(M['pairs'], key=len, reverse=True) if nm.endswith(p)), None)
    if pair and not mw:
        pm = M['pair_mw'].get(pair, '双')
        if m in (pm, '双', '副', '对') or not lead:
            if n % 2 == 0:
                return numeral(n // 2) + pm
            return numeral(n) + M['one_of_pair']
    return numeral(n) + m


def species_zh(name):
    """The Chinese name of a species written in English, or None."""
    if not name:
        return None
    k = name.strip().lower()
    k = re.sub(r'^(?:a|an|the)\s+', '', k)
    S = lib()['species']['names']
    if k in S:
        return S[k]
    # the last word(s) carry the species ("old merino sheep")
    ws = k.split()
    for i in range(len(ws)):
        tail = ' '.join(ws[i:])
        if tail in S:
            return S[tail]
    return None


def animal_mw(species):
    S = lib()['species']
    sp = species or ''
    for k in sorted(S['mw'], key=len, reverse=True):
        if sp.endswith(k):
            return S['mw'][k]
    return '只'


def has_mane(species):
    return any(m in (species or '') for m in lib()['species']['mane'])


def colour_zh(text):
    """An eye colour written in English ("dark brown", "amber with a horizontal pupil") in Chinese, or None."""
    if not text:
        return None
    C = lib()['colours']
    k = text.strip().lower().rstrip('.')
    k = re.sub(r'\s+eyes?$', '', k)
    if k in C['names']:
        return C['names'][k]
    for tail, zh in sorted(C['parts'].items(), key=lambda x: len(x[0]), reverse=True):
        if k.endswith(' ' + tail):
            head = colour_zh(k[:-len(tail) - 1])
            return head + zh if head else None
    m = re.match(r'^(.*?)(?:,| and | with )\s*(.*)$', k)
    if m:
        a, b = colour_zh(m.group(1)), colour_zh(m.group(2))
        if a and b:
            return a + '，' + b
    return None


def is_latin_only(s):
    return bool(s) and not HAN.search(s) and bool(re.search(r'[A-Za-z]', s))


# ---------------------------------------------------------------- the fill-matrix self-test

SLOT_POOL = {
    'label': 'who near to toward tag target them pwho left right viewer mover holder speaker first inview list people animals names x l r '
             'near_tag who2 prev'.split(),
    'pron': 'pron obj pos poss'.split(),
    'spot': 'loc frm dest exit mark opening mirror placename stage zone'.split(),
    'where': 'where ends'.split(),
    'state': ['state'],
    'how': ['how'],
    'text': 'do by why lands leak feel face end wants want hides cause act summary task patch item then suggest'.split(),
    'colour': 'colour c'.split(),
    'num': 'a b t n k d ts te t0 t1 deg count m dur peak e shots shot nth k1 k2 s1 s2 size frac w1 w2 d0 d1 ns s'.split(),
    'side': 'side other third mass open nside side_zh lat'.split(),
}
TEMPLATE_POOL = {
    # slots the engine fills with its own composed words (g40), not with a writer's value
    'lib40.v40_int.presence.zh': {'n': ['4个人', '一个人', '7个人和1只动物'], 'list': ['@sal 、 @danny', '@moira']},
    'lib40.locks.prop.zh': {'tag': '@thing', 'holder': ['，结尾时的位置：在桌上', '']},
    'lib40.refs.prop.zh': {'name': '@thing'},
    'lib40.p402.presence.zh': {'bg': ['除了背景里的人群，', ''], 'list': ['@sal 、 @danny', '@moira']},
    'lib40.p402.presence_an.zh': {'bg': ['除了背景里的人群，', ''], 'list': ['@sal 、 @danny', '@moira']},
}
PATH_POOL = {('v40_auto', 'noun'): ['一记耳光', '一巴掌', '一拳', '一脚', '一记头槌', '一记肘击', '一记膝撞', '一推', '一记猛撞', '一击'],
             ('weather', 'noun'): ['雾', '薄雾', '雨', '落雪', '风沙', '尘土', '烟', '蒸汽', '带咸味的水雾'],
             ('v353', 'noun'): ['雾', '雨', '落雪', '带咸味的水雾']}
FIXED = {'F': '画面', 'at': '5秒，', 'atz': '5秒，', 'lb': '{', 'rb': '}', 'words': 'Page nine, Danny.', 'line': 'Page nine, Danny.',
         'lang': '英语', 'mw': '本', 'verb': '走', 'ving': '走', 'arr': '到牌桌旁', 'rel': '离 @danny 约1步', 'steps': '约2步',
         'dir': '从画面右边走向左边', 'dirw': '画面左边', 'lean': '', 'label': '冷静地讲道理', 'paren': '（用英语，很轻）',
         'items': '用英语，很轻', 'card': '@backroom', 'setup': '视点A', 'glass': '窗玻璃', 'depth': '中段', 'eyes': '深棕色',
         'voice': '低沉、缓慢', 'density': '浓重', 'spins': '正好转一圈', 'aspect': '16:9 画幅', 'cuts': '0.5秒、3秒',
         'mane': '鬃毛和', 'hardness': '硬光', 'height': '眼睛的高度', 'genre': '剧情', 'kind': '人物', 'channel': '眼神',
         'field': 'beats[2].by', 'back': '@danny', 'sees': '四分之三侧脸朝着画面', 'order': '@lou 、 @danny 、 @sal',
         'angle': '四分之三侧面', 'move': '定住不动', 'hour': '黄昏', 'sky': '黄昏的天空', 'era': '1957年', 'stock': '35毫米彩色负片',
         'look': '一部扎实的剧情片', 'cues': '呼吸又急又浅', 'ambience': '冰箱压缩机低低的嗡嗡声', 'sfx': '：纸牌拍在桌上',
         'voices': '声音： @sal ——低沉', 'lines': '共4句台词', 'last': '最后一帧', 'light': '暖白色的光', 'lm': '绿色搪瓷吊灯',
         'tonoun': '那盏灯', 'nhand': '左臂', 'vhand': '右手', 'hand': '右手', 'hands': '双手', 'peyes': '眼睛', 'prev': '@lou',
         'scale': '9厘米高', 'species': '山羊', 'part': '下巴', 'targets': '头和躯干', 'support': '双脚踩在地上', 'arrive': '落进他手里',
         'pin': '整镜钉在画面右侧三分线上', 'air_sentence': '', 'key_what': '牌桌上方的绿色搪瓷吊灯', 'key_place': '挂在桌子中央上方一米处'}


def space(t):
    """The spaces a Chinese prompt puts around an @tag (as g40.zh_space)."""
    t = re.sub(r'(?<=[^\s\(\[（“"{@])(@[A-Za-z0-9_]+)', r' \1', t)
    return re.sub(r'(@[A-Za-z0-9_]+)(?=[^\sA-Za-z0-9_\)\]）”"}])', r'\1 ', t)


def _route(path, slot, v):
    """False when the engine never fills this slot of this template with this value (it picks another template):
    a how that already says 说 takes delivery.line_how_says, never delivery.line (g40.action_text)."""
    if slot == 'how' and path.endswith(('delivery.line.zh', 'v40_int.line_plain.zh')) and re.search(r'说(?:$|[，、])', v):
        return False
    return True


def harvest(dirs):
    """Pools of real slot values (Chinese) from scene folders (spec.json / G*.json + bible.json): labels, spots, wheres,
    states, hows, beat texts, colours, things. The fill-matrix self-test reads them from tests/fixtures/zh_fill_values.json."""
    pools = {k: [] for k in ('label', 'spot', 'where', 'state', 'how', 'text', 'colour', 'thing')}

    def z(v):
        if isinstance(v, dict) and isinstance(v.get('zh'), str):
            return v['zh']
        return v if isinstance(v, str) and HAN.search(v) else None

    def add(k, v):
        v = z(v)
        if v and k == 'text':
            v = re.sub(r'^\s*\d+(?:\.\d+)?秒(?:时)?，?\s*', '', v)     # the leading second is the template's own slot
        if v and v not in pools[k] and len(v) <= 80:
            pools[k].append(v)
    for d in dirs:
        for f in sorted(os.listdir(d)):
            if not f.endswith('.json') or f.startswith('refmap'):
                continue
            j = json.load(open(os.path.join(d, f), encoding='utf-8'))
            if f == 'bible.json':
                for t, P in (j.get('people') or {}).items():
                    pools['label'].append(t) if t.startswith('@') and t not in pools['label'] else None
                    add('label', P.get('tag'))
                    add('label', P.get('name'))
                for pl in (j.get('places') or {}).values():
                    plan = pl.get('plan') or {}
                    for grp in ('spots', 'marks'):
                        for m in (plan.get(grp) or {}).values():
                            add('spot', m)
                    lt = pl.get('light') or {}
                    add('colour', (lt.get('key') or {}).get('colour'))
                    for g in lt.get('glows') or []:
                        add('thing', (g or {}).get('what') if isinstance(g, dict) else None)
                for th in (j.get('things') or {}).values():
                    if isinstance(th, dict):
                        add('thing', th.get('name'))
                        add('thing', th.get('tag'))
            else:
                for b in j.get('beats') or []:
                    if isinstance(b, dict):
                        add('how', b.get('how'))
                        for k in ('do', 'by', 'why', 'lands', 'feel', 'wants', 'end'):
                            add('text', b.get(k))
                        for ln in (b.get('say') or []) if isinstance(b.get('say'), list) else []:
                            if isinstance(ln, dict):
                                add('how', ln.get('how'))
                for k in ('want', 'hides'):
                    for v in (j.get(k) or {}).values():
                        add('text', v)
                for pv in (j.get('props') or {}).values():
                    for r in (pv.get('states') or []) if isinstance(pv, dict) else []:
                        if isinstance(r, list) and r:
                            add('state', r[0])
                            if len(r) > 3:
                                add('where', r[3])
    return pools


def zh_templates(libs):
    """Every Chinese template with a {slot} in the libraries: (path, text). Notes and detector patterns are skipped."""
    out = []
    skip = ('status', 'evidence', 'notes', 'note', 'why', 'sources', 'zh_common', 'rx', 'infer', 'checks')

    def walk(n, p):
        if isinstance(n, dict):
            for k, v in n.items():
                if k in skip or k.endswith('_status') or k.endswith('_rx'):
                    continue
                walk(v, p + [k])
        elif isinstance(n, list):
            for i, v in enumerate(n):
                walk(v, p + [str(i)])
        elif isinstance(n, str) and HAN.search(n) and '{' in n and not re.search(r'\\[bdswBDSW]|\(\?|\[\^|\\1', n):
            out.append(('.'.join(p), n))
    for name, lib_obj in libs:
        walk(lib_obj, [name])
    return out


def _dbl_ok(c):
    return all('\u4e00' <= ch <= '\u9fff' for ch in c) and c[0] not in '一的' and c[-1] != '着'


def undouble(tpl, kw):
    """the template's own Chinese words next to a slot are not said twice when the value already says
    them: a value ending with the words right after its slot, or starting with
    the words right before it ("柔和{c}" + 柔和的银灰色). Two to four characters; never a deliberate double (一X, X着)."""
    if '{' not in tpl:
        return tpl
    for k, v in kw.items():
        if not isinstance(v, str) or len(v) < 2:
            continue
        ph = '{' + k + '}'
        i = tpl.find(ph)
        while i >= 0:
            j = i + len(ph)
            for n in (4, 3, 2):
                c = tpl[j:j + n]
                if len(c) == n and v.endswith(c) and _dbl_ok(c):
                    tpl = tpl[:j] + tpl[j + n:]
                    break
            for n in (4, 3, 2):
                c = tpl[max(0, i - n):i]
                if len(c) == n and v.startswith(c) and _dbl_ok(c):
                    tpl = tpl[:i - n] + tpl[i:]
                    i -= n
                    break
            i = tpl.find(ph, i + len(ph))
    return tpl


def fill_matrix(libs, pools, per=8, space=None):
    """Fill every Chinese template `per` times with real values (each slot cycles through its pool), apply the safe
    repairs, and lint. A finding counts only when the template's own words take part in it (a fault inside one value is
    the writer's). Returns {'templates', 'fills', 'repaired', 'fails': [(path, filled, rule, snippet)]}."""
    lib()
    P = {'label': pools.get('label') or ['@sal'], 'pron': ['他', '她', '它'], 'spot': pools.get('spot') or ['牌桌旁'],
         'where': pools.get('where') or ['在桌上'], 'state': pools.get('state') or ['合着'], 'how': pools.get('how') or ['很轻'],
         'text': pools.get('text') or ['他抬起头'], 'colour': pools.get('colour') or ['暖白色'],
         'num': [1, 2, 3, 5, 7.5, 12, 30], 'side': ['左', '右'], 'thing': pools.get('thing') or ['那本账本']}
    cat = {s: c for c, ss in SLOT_POOL.items() for s in ss}
    res = {'templates': 0, 'fills': 0, 'repaired': 0, 'fails': []}
    skip_rules = {'ZL06', 'ZL07', 'ZL28', 'ZL29', 'ZL21', 'ZL24', 'ZL26'}
    for path, tpl in zh_templates(libs):
        res['templates'] += 1
        slots = re.findall(r'\{(\w+)\}', tpl)
        for i in range(per):
            cur_thing = P['thing'][(i * 11 + len(path)) % len(P['thing'])]
            spans, out, pos = [], [], 0
            chosen = {}
            for m in re.finditer(r'\{(\w+)\}', tpl):
                s = m.group(1)
                out.append(tpl[pos:m.start()])
                tp = TEMPLATE_POOL.get(path, {})
                if s in tp and tp[s] != '@thing':
                    v = str(tp[s][i % len(tp[s])])
                elif s == 'count' and any(x in tp and tp[x] == '@thing' for x in ('tag', 'name')):
                    v = count_phrase(cur_thing, 1 + i % 3)      # the engine's own count of the thing it names
                elif s in tp and tp[s] == '@thing':
                    v = cur_thing
                elif s in FIXED:
                    v = str(FIXED[s])
                else:
                    pool = PATH_POOL.get((path.split('.')[1] if '.' in path else '', s)) or P[cat.get(s, 'thing')]
                    k = (i * 7 + sum(map(ord, s)) + slots.index(s)) % len(pool)
                    v = str(pool[k])
                    for _ in range(len(pool)):
                        if _route(path, s, v):
                            break
                        k = (k + 1) % len(pool)
                        v = str(pool[k])
                a = sum(len(x) for x in out)
                out.append(v)
                spans.append((a, a + len(v)))
                chosen.setdefault(s, v)
                pos = m.end()
            out.append(tpl[pos:])
            text = ''.join(out)
            tpl_u = undouble(tpl, chosen)       # the engine's fill says the template's words once (ZL35)
            if tpl_u != tpl:
                spans, out, pos = [], [], 0
                for m in re.finditer(r'\{(\w+)\}', tpl_u):
                    out.append(tpl_u[pos:m.start()])
                    v = chosen.get(m.group(1), m.group(0))
                    a = sum(len(x) for x in out)
                    out.append(v)
                    spans.append((a, a + len(v)))
                    pos = m.end()
                out.append(tpl_u[pos:])
                text = ''.join(out)
            vals = [text[x:y] for x, y in spans]
            if space:
                text = space(text)
            res['fills'] += 1
            fixed, done = repair(text)
            if done:
                res['repaired'] += 1
            for rid, sev, a, b, snip in lint(fixed):
                if rid in skip_rules or sev == 'check':
                    continue
                seg = fixed[a:b]
                own = not any(seg.strip() in v for v in vals if v)
                if own:
                    res['fails'].append((path, fixed, rid, snip))
    return res


# ---------------------------------------------------------------- CLI

def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, paths = argv[0], argv[1:]
    if cmd == 'harvest':
        out = paths[paths.index('--out') + 1] if '--out' in paths else None
        dirs = [p for p in paths if os.path.isdir(p)]
        pools = harvest(dirs)
        js = json.dumps(pools, ensure_ascii=False, indent=1)
        open(out, 'w', encoding='utf-8').write(js + '\n') if out else print(js)
        return 0
    if cmd == 'selftest':
        pools = json.load(open(paths[0], encoding='utf-8'))
        libs = [(n, json.load(open(os.path.join(HERE, n + '.json'), encoding='utf-8'))) for n in ('lib40', 'lib_acting', 'lib_blocking')]
        r = fill_matrix(libs, pools, per=12, space=space)
        print('%d templates, %d fills, %d repaired, %d fails' % (r['templates'], r['fills'], r['repaired'], len(r['fails'])))
        for f in r['fails'][:40]:
            print('  %s %s: %s' % (f[0], f[2], f[3]))
        return 1 if r['fails'] else 0
    if cmd == 'repair':
        for p in paths:
            t, done = repair(open(p, encoding='utf-8').read())
            sys.stdout.write(t)
            for d in done:
                sys.stderr.write('%s  %s  ->  %s\n' % d)
        return 0
    tot, files, ex = collections.Counter(), collections.Counter(), {}
    for p in paths:
        seen = set()
        for rid, sev, a, b, snip in lint(open(p, encoding='utf-8').read()):
            tot[rid] += 1
            seen.add(rid)
            ex.setdefault(rid, (os.path.basename(p), snip))
        for rid in seen:
            files[rid] += 1
    for r in rules():
        line = '%s %-5s %5d hits %3d prompts  %s' % (r['id'], r['sev'], tot[r['id']], files[r['id']], r['what'])
        if r['id'] in ex:
            line += '\n      e.g. [%s] %s' % ex[r['id']]
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
