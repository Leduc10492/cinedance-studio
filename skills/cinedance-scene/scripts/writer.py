#!/usr/bin/env python3
"""The prompt writer (2.0): the planner's resolved shot plan becomes one short prompt in five parts.

  (a) one story paragraph: what happens, what is at stake, the mood and the look, the key image;
  (b) one line per reference picture: who or what it is (and the props drawn only by words);
  (c) the lines, word for word, with their speaker and second;
  (d) the shots: 2-4 sentences each in film language (the framing and the move, who does what at which second with its
      cause, the line, a sound only when it changes), the user's `do` words kept as written;
  (e) one closing line: format, the sound bed, continuity.

The whole prompt stays inside the model's reading window (about 2,000 est. tokens); when it does not, the squeeze ladder
(SQUEEZE) tightens the engine's own repetition and decoration first and the acting tasks and the place's life last, only
shortened, never the user's story words; a CHECK F-SQUEEZE names every cut, and a CHECK F-BUDGET says when it still does
not fit. F-INTENT checks that every `do`, every
line and the ending image are in the prompt. Standard library only; g40 binds itself with bind()."""
import json
import os
import re

import cd_rules as CD      # CineDance 1.2.0: style anchor, lens blocks, weak words, line timing

HERE = os.path.dirname(os.path.abspath(__file__))
G = None
AC = None
_L = None


def bind(mod):
    global G, AC
    G = mod
    AC = mod.AC


def lib():
    global _L
    if _L is None:
        with open(os.path.join(HERE, 'lib_writer.json'), encoding='utf-8') as f:
            _L = json.load(f)
        import lib_overlay
        lib_overlay.apply(_L, 'lib_writer')      # CineDance 1.2.0: the words overlay reaches the writer's strings too
    return _L


def W(_k, _lg, **kw):
    node = lib()
    for k in _k.split('.'):
        node = node[k]
    txt = node[_lg] if isinstance(node, dict) and _lg in node else node
    return G.fill(txt, **kw) if kw else txt


def _end(s):
    return re.sub(r'[\s.。;；,，:：]+$', '', (s or '').strip())


def _cap(s):
    return s[:1].upper() + s[1:] if s and s[:1].islower() else s


def _sent(s, lang):
    """a finished sentence: one full stop, a capital in English."""
    s = (s or '').strip()
    if not s:
        return ''
    if s.endswith('}'):
        return _cap(s) if lang == 'en' else s + '。'
    if lang == 'zh':
        return s if s[-1] in '。！？!?」”' else _end(s) + '。'
    s = _cap(s)
    return s if s[-1] in '.!?"\'' else _end(s) + '.'


def _join(parts, lang):
    parts = [p for p in parts if p and p.strip(' \t。．.，,；;：:、')]
    return ('' if lang == 'zh' else ' ').join(parts)


def _tx(v, sc):
    """a field in the build language (a plain string or {en, zh})."""
    if v is None:
        return ''
    if isinstance(v, (str, dict)):
        return sc.T(v) or ''
    return str(v)


def _fmt(x):
    return G.fmt_t(x)


def _clock(sc, t):
    return ('%.4f' % t).rstrip('0').rstrip('.') if sc.spec.get('quick') is True else _fmt(t)


# ---------------------------------------------------------------- the squeeze ladder (2.2.0)
# Over the reading window the writer tightens its text one step at a time, in this order, and stops at the first step
# that fits. The engine's own repetition and decoration go first; the acting tasks, the place's life, the subtext, the
# listeners' wants, `lands` and `face` (the acting and the living frame) come last and are shortened, never
# dropped whole. Every step that changed the prompt is named in a CHECK F-SQUEEZE. (key, protected, what it does)
SQUEEZE = (
    ('others_group', False, 'the other people of each frame grouped by side'),
    ('setup_repeat', False, 'a set-up seen again keeps its first words'),
    ('lightlock', False, "the closing line's light lock dropped (the story and the picture rows name the card's light)"),
    ('eyes', False, '"eyes on X" after an act dropped'),
    ('anchor', False, 'the picture rows keep the first clause of each look (the picture carries the rest)'),
    ('scale', False, 'the prop sizes dropped'),
    ('rules', False, 'the task rule and the life rule in their short form'),
    ('tense', False, 'the quicker handheld words dropped'),
    ('setup_short', False, 'every set-up keeps its first words'),
    ('others_one', False, 'the other people of a frame: the first side only'),
    ('held', False, "the near thing holding the frame's other side dropped"),
    ('voice', False, 'the voices dropped from the picture rows'),
    ('inner', True, "the tasks' unsaid thought dropped"),
    ('life_short', True, 'life keeps its near, edge and all-through lines'),
    ('listener_wants', True, "the listeners' wants dropped"),
    ('subtext', True, 'the subtext sentence dropped'),
    ('busy', True, 'one busy background person per shot'),
    ('wants', True, "an actor's want with no act dropped"),
    ('face', True, '`face` dropped'),
    ('lands', True, '`lands` dropped'),
    ('task_short', True, 'the tasks keep the want, the way of getting it and the eyes'),
    ('life_min', True, 'life keeps one line'),
    ('start', True, "shot 1's start positions dropped (other than what its words say)"),
    ('setup_drop', True, 'the set-up words dropped'),
)
SQUEEZE_KEYS = tuple(k for k, _, _ in SQUEEZE)
# 2.4.0 (the live camera): the camera and handheld words are cut last and only then (protected, at the end of the
# ladder); repeated body mechanics and the blocking positions go first. `camera_style: "plan"` or
# `squeeze_ladder: "plan"` keep the 2.3.2 ladder above.
CAMERA_STEPS = ('tense', 'setup_short', 'setup_drop')
SQUEEZE_LIVE = (
    ('mech_repeat', False, 'a body-mechanics clause said again in a later shot dropped (its first mention kept)'),
    ('blocking', False, "the blocking's start positions and per-second stops dropped (the moves and poses kept)"),
) + tuple(x for x in SQUEEZE if x[0] not in CAMERA_STEPS + ('start',)) + (
    ('tense', True, 'the quicker handheld words dropped'),
    ('setup_short', True, 'every set-up keeps its first words'),
    ('setup_drop', True, 'the set-up words dropped'),
)
MECH_RX = re.compile(r'重心|蹬地|发力|胯|双腿|双脚|脚下|身体前倾|双臂|重量|转腰|膝盖|肩膀|\bweight\b|\bhips?\b|\blegs?\b|\bfeet\b|'
                     r'\bknees?\b|\btorso\b|\bleans?\b|\bpivots?\b|\bplants?\b|\bmomentum\b|\bbalance\b|\bshoulders?\b|\barms?\b', re.I)


def ladder(sc):
    """2.4.0: the squeeze ladder of this scene: the 2.3.2 one (SQUEEZE) with `camera_style: "plan"` or
    `squeeze_ladder: "plan"`, else the camera-last one (SQUEEZE_LIVE)."""
    sp = getattr(sc, 'spec', None) or {}
    if sp.get('camera_style') == 'plan' or sp.get('squeeze_ladder') == 'plan':
        return SQUEEZE
    return SQUEEZE_LIVE


def ladder_keys(sc):
    return tuple(k for k, _, _ in ladder(sc))


def squeeze_set(n, keys=SQUEEZE_KEYS):
    """the first n steps of the ladder (0 = the full text)."""
    return frozenset(keys[:n])


def _mech_dedupe(sc, shots, lang):
    """2.4.0 squeeze step `mech_repeat`: a body-mechanics clause (weight, legs, hips, feet ...) said word for word in an
    earlier shot is dropped from the later ones; the first mention stays; a line ({...}) and a timed act stay."""
    seen = set()
    out = []
    for k, txt in enumerate(shots):
        segs = re.split(r'(?<=[；。])' if lang == 'zh' else r'(?<=[.;])(?=\s)', txt)
        keep = []
        for j, sg in enumerate(segs):
            norm = re.sub(r'[\s，,；;。.：:—]+', '', sg).lower()
            if j and norm in seen and len(norm) >= 6 and MECH_RX.search(sg) and '{' not in sg \
                    and not re.search(r'\d+(?:\.\d+)?\s*(?:s\b|秒)', sg):
                _cut(sc, 'mech_repeat', 'shot %d' % (k + 1))
                continue
            keep.append(sg)
            if j and norm:
                seen.add(norm)
        out.append(''.join(keep))
    return out


def _drop_stops(sc, b, items, lang, q):
    """2.4.0 squeeze step `blocking`: the per-second stops of the blocking moves ("..., stopping at X", "，停在X", "At 3 s
    @x stops at X") are dropped; the move itself and the pose it ends in stay."""
    if not _on(q, 'blocking'):
        return items
    out = []
    for s0 in items:
        if not s0 or s0.startswith(DUP_MARK):
            out.append(s0)
            continue
        if re.match(r'^At [\d.]+ s \S+ stops\b' if lang == 'en' else r'^[\d.]+秒时\s*\S+?\s*停在', s0):
            _cut(sc, 'blocking', 'shot %d' % (b.i + 1))
            continue
        s1 = re.sub(r', stopping [^.;]*(?=[.;])', '', s0) if lang == 'en' else re.sub(r'，停在[^。；]*(?=[。；])', '', s0)
        if s1 != s0:
            _cut(sc, 'blocking', 'shot %d' % (b.i + 1))
        out.append(s1)
    return out


def _on(q, k):
    return bool(q) and k in q


def _lc_note(sc, k, detail=''):
    """2.4.0: note a frame word or a blocking line the plain text left out (k: 'frame', 'blk', 'mech')."""
    d = sc.__dict__.setdefault('_w_lc', {})
    d.setdefault(k, [])
    if detail and detail not in d[k]:
        d[k].append(detail)


def _cut(sc, k, detail=''):
    """note that squeeze step k changed the text (detail: who or where)."""
    d = sc.__dict__.setdefault('_w_cuts', {})
    d.setdefault(k, [])
    if detail and detail not in d[k]:
        d[k].append(detail)


def _first_clause(s, lang):
    s = _end(s)
    parts = re.split(r'[，；]' if lang == 'zh' else r'[,;]\s+|\s+—\s+', s, maxsplit=1)
    return _end(parts[0]) if parts and parts[0].strip() else s


# 2.3.1: the squeeze step `anchor` cut a look at its first comma, which can sit inside a run of adjectives: "a short,
# stocky, very strong young man of about twenty, a broad square face, ..." printed "Rustam, a short, dark brown eyes".
_ANCHOR_LEAD_EN = re.compile(r'^(?:(?:a|an|the|very|quite|rather|slightly|fairly|so|too|almost|really|extremely)\s+)*', re.I)
# A clause of one word after its article is read as an adjective still waiting for its noun (the row runs on: never a
# cut mid-phrase), unless the word is a noun of a person: listed, or a compound or agent form (-man, -boy, -ist, -er ...).
_ANCHOR_NOUN_EN = set('''man woman men women boy girl person lady guy fellow figure child kid teen youth adult baby deputy granny
nanny monk nun priest chef cook thief giant dwarf knight king queen prince bride groom nurse guard cop clerk maid widow
pilot student athlete stranger'''.split())
# adjectives with an agent-like ending (-er, -or) that still wait for their noun ("a slender, pale woman", "a poor, thin man")
_ANCHOR_ADJ_ER_EN = set('''slender tender bitter clever sober eager proper silver amber copper poor minor major inner outer upper
lower former latter older younger taller shorter thinner bigger smaller'''.split())


def _anchor_noun(w):
    """2.3.1: a one-word clause of a look that is a whole phrase with its article ("a woman", "a teenager", "a fisherman",
    "a cowboy", "a doctor"); any other word is read as an adjective that runs on to its noun."""
    w = w.lower().strip('.:;')
    if w in _ANCHOR_NOUN_EN:
        return True
    if w in _ANCHOR_ADJ_ER_EN or w.endswith('less'):
        return False
    return bool(re.search(r'(?:man|men|woman|women|boy|girl|ist|ian|eer|ster|ess|er|or)$', w))


def _anchor_open(chunk):
    """2.3.1: a clause of a look that is only the modifiers of a noun still to come: in English one word after its
    article and adverbs that is not a noun of a person ("a short", "stocky", "a hulking"; "a woman", "a teenager" are
    whole); in Chinese a clause that ends on 的, 地, 和, 与, 及, 或 or 、."""
    c = chunk.strip()
    if not c:
        return True
    if re.search(r'[\u4e00-\u9fff]', c):
        return c[-1] in '的地和与及或、'
    rest = _ANCHOR_LEAD_EN.sub('', c).split()
    return not rest or (len(rest) == 1 and not _anchor_noun(rest[0]))


def _anchor_head(anc):
    """2.3.1: the look up to its first clause break that closes a whole phrase (the squeeze step `anchor`): an open
    clause (_anchor_open) runs on to the next break, so the row keeps "a short, stocky, very strong young man of about
    twenty". When no break closes a whole phrase, the whole look stays (nothing is cut; F-BUDGET if still over)."""
    parts = re.split(r'([，；,;])', anc)
    head, k = parts[0], 0
    while _anchor_open(parts[k]) and k + 2 < len(parts):
        head += parts[k + 1] + parts[k + 2]
        k += 2
    return head


# ---------------------------------------------------------------- the treatment

def treatment(sc):
    t = sc.spec.get('treatment')
    return t if isinstance(t, dict) else {}


def _light_in_story(sc):
    """Keep the previous placement for older specs and for omitted or verbatim story text."""
    delivery = sc.spec.get('delivery') or {}
    if delivery.get('story_verbatim'):
        # An approved paragraph may already include the common light source.
        light = sc.place.get('light')
        return isinstance(light, str) and bool(_end(light)) and _end(light) in delivery['story_verbatim']
    return not delivery.get('omit_story') and any(b.get('light') for b in sc.beats)


def _scene_light(sc):
    light = sc.place.get('light')
    if not isinstance(light, dict) or not light.get('key'):
        return sc.T(light) or ''
    # Reuse the native card source and palette, preserving explicit placement and shadow detail.
    summary = light_words(sc)
    key = light['key']
    for field in (key.get('place'), key.get('lands'), light.get('dark')):
        phrase = _end(sc.T(field)) if field else ''
        if phrase and phrase not in summary:
            summary += _sent(phrase, sc.lang)
    return summary


def story_paragraph(sc, beats, q=frozenset()):
    lang = sc.lang
    tr = treatment(sc)
    local = sc.spec.get('quick') is True
    # Record the actual branches of this pass, including the lock short circuit.
    used = []
    if local:
        sc.quick_story_fields = used
        sc.quick_story_suppressed = {}
        sc.quick_light_block = 'STORY' if _light_in_story(sc) else 'PICTURES'
        delivery = sc.spec.get('delivery') or {}
        if delivery.get('story_verbatim'):
            return delivery['story_verbatim']
        if delivery.get('omit_story'):
            return ''
    out = []
    intent = _tx(tr.get('intent'), sc)
    place = sc.T(sc.place.get('name')) or sc.T(sc.place.get('card')) or ''
    if intent:
        used.append('intent')
        out.append(_sent(intent, lang))
    else:
        cast = [sc.label(p) for p in sc.cast if p in sc.people]
        sep = '、' if lang == 'zh' else ', '
        out.append(W('story.fallback', lang, dur=_fmt(sc.dur), place=place, cast=sep.join(cast) or place))
    stakes = _tx(tr.get('stakes'), sc)
    if stakes:
        used.append('stakes')
        out.append(_sent(stakes, lang))
    want = sc.spec.get('want') if isinstance(sc.spec.get('want'), dict) else {}
    hides = sc.spec.get('hides') if isinstance(sc.spec.get('hides'), dict) else {}
    plays = sc.spec.get('plays') if isinstance(sc.spec.get('plays'), dict) else {}
    tasks = sc.spec.get('tasks') if isinstance(sc.spec.get('tasks'), dict) else {}
    direction = _end(_tx(sc.spec.get('direction'), sc))
    if direction:
        used.append('direction')
        out.append(_sent(direction, lang) if local else W('story.direction', lang, direction=direction))
    para = paragraph_mode(sc)
    for p in [x for x in sc.cast if x in sc.people]:
        task = tasks.get(p) if isinstance(tasks.get(p), dict) else {}
        if local:
            obstacle = _end(_tx(task.get('against'), sc))
            if obstacle and obstacle in (_end(stakes), direction):
                task = dict(task, against=None)
                sc.quick_story_suppressed[p + '.against'] = 'already stated in stakes or direction'
            if p in delivery.get('voice_only', []) and task.get('eyes'):
                task = dict(task, eyes=None)
                sc.quick_story_suppressed[p + '.eyes'] = 'voice only'
        if para:
            pg = acting_paragraph(sc, p, task, want.get(p), hides.get(p), q)
            if pg:
                used.append('acting.' + p)
                out.append(pg)
            continue
        if isinstance(tasks.get(p), dict):
            sentences = task_sentences(sc, p, task, want.get(p), hides.get(p), q)
            if sentences:
                used.append('acting.' + p)
                out.extend(sentences)
            continue
        if stakes:
            continue
        w = _end(_tx(want.get(p), sc))
        h = _end(_tx(hides.get(p), sc))
        pl = _end(_tx(plays.get(p), sc))
        if not w and not h:
            continue
        if w:
            if lang == 'zh' and not re.match(r'[想要让]', w):
                w = lib()['story']['want_zh_prefix'] + w
            s = W('story.want', lang, who=sc.label(p), want=w)
        else:
            s = sc.label(p)
        if pl:
            # the pair the person shows over what they hold back ("with composure over fear")
            if lang != 'zh' and not re.match(r'(?i)with\b', pl):
                pl = 'with ' + pl
            s += W('story.plays', lang, plays=pl)
        if h:
            s += W('story.hides', lang, hides=h)
        out.append(_sent(s, lang))
    if not local and para and (tasks or (plays and not stakes)):      # the shared line where the task lines print theirs
        if _on(q, 'rules'):
            _cut(sc, 'rules')
        out.append(W('para.rule_short' if _on(q, 'rules') else 'para.rule', lang))     # 2.3.0: method-free
    elif not local and (tasks or (plays and not stakes)):
        if _on(q, 'rules'):
            _cut(sc, 'rules')
        out.append(W('story.task_rule_short' if _on(q, 'rules') else 'story.task_rule', lang))
    life = life_paragraph(sc, q)
    if life:
        out.append(life)
    sub = _tx(tr.get('subtext'), sc)
    if sub and not _on(q, 'subtext'):
        used.append('subtext')
        out.append(_sent(sub, lang) if local else W('story.subtext', lang, subtext=_end(sub)))
    elif sub:
        _cut(sc, 'subtext')
    peak = _tx(tr.get('peak'), sc)
    if peak:
        used.append('peak')
        out.append(_sent(peak, lang) if local else W('story.peak', lang, peak=_end(peak)))
    mood = _tx(tr.get('mood'), sc)
    if mood:
        used.append('mood')
        out.append(_sent(mood, lang) if local else W('story.mood', lang, mood=_end(mood)))
    look = _tx(tr.get('look'), sc)
    if not look:
        lk = lib()['looks'].get(sc.genre) or lib()['looks']['default']
        look = lk[lang]
    if local and tr.get('look'):
        used.append('look')
        # The reusable style is distinct from how the light lands on this set.
        out.append(_sent(look, lang))
    elif not CD.style_text(sc) and not local:       # CineDance 1.2.0: the style anchor is the only home of style
        out.append(W('story.look', lang, look=_end(look)))
    if local:
        if _light_in_story(sc):
            lt = _scene_light(sc)
            if lt and _end(lt) not in ''.join(out):
                used.append('place.light')
                out.append(_sent(lt, lang))
    else:
        light = sc.place.get('light')
        has_rig = isinstance(light, dict) and light.get('key')
        lt = (_sent(sc.T(light), lang) if light and not has_rig and any(b.get('light') for b in sc.beats)
              else light_words(sc))
        if lt:
            out.append(lt)
    try:
        wb = G.weather_block(sc)
    except Exception:
        wb = ''
    if wb:
        out.append(_sent(re.sub(r'^[A-Z ]+ — ', '', wb.strip()), lang))
        try:
            if not G.weather_indoor(sc):
                out.append(_sent(G.T(G.weather_kind(sc)['cross'], lang), lang))    # outdoors it crosses the frame
        except Exception:
            pass
    key = _tx(tr.get('key_image'), sc) or _tx(sc.spec.get('end'), sc)
    if key:
        used.append('key_image' if tr.get('key_image') else 'end')
        out.append(_sent(key, lang) if local else W('story.key', lang, key=_end(key)))
    return _join(out, lang)


def paragraph_mode(sc):
    """2.3.0: `acting_style: "paragraph"` (the default, `acting_style` in engine_defaults.json): each person's acting as
    one plain paragraph, no method words; `acting_style: "tasks"` keeps the task lines."""
    v = (sc.spec or {}).get('acting_style') or G.r6_default('acting_style') or 'tasks'
    return v == 'paragraph'


def _plain_want(w, lang):
    """a want in plain words: a Chinese want loses its leading 想/想要/要 (the paragraph says 一心要)."""
    w = _end(w)
    if lang == 'zh':
        w = re.sub(r'^(?:想要|想|要)', '', w)
    return w


def acting_paragraph(sc, p, t, want=None, hides=None, q=frozenset()):
    """2.3.0: one plain prose paragraph for a person, from the same fields as the task lines: what they need right now
    and what stands in the way (and what they keep hidden), how they go about it and how it moves through the clip
    (their beats' own wants in order), where their eyes go and the thought under it, and the turn named plainly."""
    lang = sc.lang
    who = sc.label(p)
    P = lib()['para']
    short = _on(q, 'task_short')
    raw = [b for b in (sc.spec.get('beats') or []) if isinstance(b, dict)]
    w = _plain_want(_tx(t.get('wants') or want, sc), lang)
    out = []
    if w:
        if sc.spec.get('quick') is True and lang == 'zh' and re.search(r'[A-Za-z0-9]$', who):
            who += ' '
        ag = _end(_tx(t.get('against'), sc))
        if sc.spec.get('quick') is True and lang == 'zh':
            s = who + '想' + w
            if ag and not short:
                s += ('，' if ag.startswith(('可是', '可惜', '但', '偏偏', '却')) else '，难处在于') + ag
        else:
            s = W('para.need_to' if (lang == 'zh' or re.match(r'(?i)to\b', w)) else 'para.need', lang, who=who, wants=w)
            if ag and not short:
                s += W('para.against', lang, against=ag)
        pl = _end(_tx(((sc.spec.get('plays') or {}) if isinstance(sc.spec.get('plays'), dict) else {}).get(p), sc))
        if pl and not t:
            # the pair the person shows over what they hold back ("with composure over shame"), as the story prints it
            if lang != 'zh' and not re.match(r'(?i)with\b', pl):
                pl = 'with ' + pl
            s += W('story.plays', lang, plays=pl)
        h = _end(_tx(t.get('hides') or hides, sc))
        if h and not short:
            s += W('para.hides', lang, pron=_subj(sc, p), hides=h)
        if (ag or h) and short:
            _cut(sc, 'task_short', who)
        out.append(_sent(s, lang))
    tc = _end(_tx(t.get('tactic'), sc))
    if tc:
        out.append(W('para.how', lang, how=_cap(tc) if lang == 'en' else tc))
    steps = []
    # a fight's acts are its choreography, timed in the shots already: its paragraphs recap only the wants
    fight = bool(sc.spec.get('fight')) or any(isinstance(b, dict) and b.get('type') == 'hit' for b in raw)
    untime = lambda x: re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?)\s*,?\s*', '', _end(x))
    for b in raw:
        # each beat gives this person one step: their own want in it (the beat's, or the listener's), else an act whose
        # grammatical subject is this person (AC.act_subject: "@jawid's eyes follow the bird" is @jawid's, wherever it
        # is written); an act about someone else belongs to that someone else's paragraph
        ls = b.get('listens') if isinstance(b.get('listens'), dict) else None
        x = ''
        if b.get('who') == p and b.get('wants'):
            x = _plain_want(_tx(b.get('wants'), sc), lang)
        elif ls and ls.get('who') == p and ls.get('wants'):
            x = _plain_want(_tx(ls.get('wants'), sc), lang)
        if not x and not fight:
            for src, actor in ((b, b.get('who')), (ls, (ls or {}).get('who'))):
                if src and src.get('by') and AC.act_subject(_tx(src.get('by'), sc), actor) == p:
                    x = untime(_tx(src.get('by'), sc))
                    break
        if x and x != w and x not in steps:
            steps.append(x)
    if sc.spec.get('quick') is True:
        steps = []  # keep each timed beat in SHOTS, the playable strategy here
    if len(steps) >= 2 and not short:
        parts = [W('para.first', lang, x=steps[0])] + [W('para.then', lang, x=x) for x in steps[1:-1]] + \
            [W('para.last', lang, x=steps[-1])]
        out.append(W('para.moves', lang, list=('，' if lang == 'zh' else ', ').join(parts)))
    elif len(steps) >= 2:
        _cut(sc, 'task_short', who)
    ey = _end(_tx(t.get('eyes'), sc))
    if ey:
        pos = sc.pron(p, 'pos')
        out.append(W('para.eyes', lang, Pos=_cap(pos), pos=who, eyes=ey))
    inn = _end(_tx(t.get('inner'), sc))
    if inn and not _on(q, 'inner'):
        out.append(W('para.inner', lang, inner=inn))
    elif inn:
        _cut(sc, 'inner', who)
    # the turn, named plainly: the person's own turn, else their tell, else their peak act
    tn = None
    for b in raw:
        if b.get('who') == p and isinstance(b.get('turn'), dict) and _tx(b['turn'].get('by'), sc):
            tv = b['turn']
            by = re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?)\s*,?\s*', '', _end(_tx(tv.get('by'), sc)))
            cause = _end(_tx(tv.get('cause'), sc))
            tt = tv.get('t')
            if isinstance(tt, (int, float)):
                tn = W('para.turn' if cause else 'para.turn_nocause', lang, t=_fmt(float(tt)), cause=cause, by=by)
            break
    if tn is None:
        for b in raw:
            lk = b.get('leak')
            lw = lk.get('who') if isinstance(lk, dict) else None
            if lk and (lw == p or (not lw and b.get('who') == p)):
                txt = _end(_tx({k_: v_ for k_, v_ in lk.items() if k_ in ('en', 'zh')} if isinstance(lk, dict) else lk, sc))
                m = re.match(r'^\s*(?:at\s+)?(\d+(?:\.\d+)?)\s*(?:s\b|秒时?)\s*,?\s*', txt)
                if m and txt:
                    tn = W('para.turn_leak', lang, t=_fmt(float(m.group(1))), leak=txt[m.end():])
                break
    if tn and sc.spec.get('quick') is not True:
        out.append(tn)
    return _join([_sent(x, lang) for x in out], lang) if out else ''


def task_sentences(sc, p, t, want=None, hides=None, q=frozenset()):
    """2.1.0: a person's acting task (wants, what stands in the way, the way of getting it, what stays hidden, a job for
    the eyes, one unsaid thought) in place of a feeling label. 2.2.0: over the reading window the unsaid thought goes
    first (squeeze `inner`), then what stands in the way and what stays hidden (`task_short`); the want, the way of
    getting it and the eyes always print."""
    lang = sc.lang
    who = sc.label(p)
    out = []
    short = _on(q, 'task_short')
    w = _end(_tx(t.get('wants') or want, sc))
    tc = _end(_tx(t.get('tactic'), sc))
    if w or tc:
        if w:
            if lang == 'zh' and not re.match(r'[想要让]', w):
                w = lib()['story']['want_zh_prefix'] + w
            s = W('story.task_want', lang, who=who, wants=w)
        else:
            s = W('story.task_tactic_alone', lang, who=who, tactic=tc)     # a task with no want keeps its tactic
        ag = _end(_tx(t.get('against'), sc))
        if ag and not short:
            s += W('story.task_against', lang, against=ag)
        elif ag:
            _cut(sc, 'task_short', who)
        if tc and w:
            s += W('story.task_tactic', lang, who=who, tactic=tc)
        h = _end(_tx(t.get('hides') or hides, sc))
        if h and not short:
            s += W('story.task_hides', lang, who=who, hides=h)
        elif h:
            _cut(sc, 'task_short', who)
        out.append(_sent(s, lang))
    ey = _end(_tx(t.get('eyes'), sc))
    if ey:
        out.append(W('story.task_eyes', lang, who=who, eyes=ey))
    inn = _end(_tx(t.get('inner'), sc))
    if inn and not _on(q, 'inner'):
        out.append(W('story.task_inner', lang, who=who, inner=inn))
    elif inn:
        _cut(sc, 'inner', who)
    return out


def life_paragraph(sc, q=frozenset()):
    """2.1.0: the place's own life around the scene: 2-4 background mini-scenes placed by distance, each with its own
    task, out of step with the story and with each other. 2.2.0: over the reading window life keeps its near, edge and
    all-through lines (squeeze `life_short`), then one line (`life_min`, the nearest); it never goes whole."""
    lang = sc.lang
    life = [x for x in (sc.spec.get('life') or []) if isinstance(x, dict) and x.get('who') and x.get('does')]
    if not life:
        return ''
    L = lib()['story']
    if _on(q, 'life_short') or _on(q, 'life_min'):
        keep = [x for x in life if (x.get('where') or 'mid') in ('near', 'edge', 'all')] or life[:1]
        if _on(q, 'life_min'):
            rank = {'near': 0, 'edge': 1, 'all': 2, 'mid': 3, 'far': 4}
            keep = sorted(keep, key=lambda x: rank.get(x.get('where') or 'mid', 3))[:1]
        for x in life:
            if x not in keep:
                _cut(sc, 'life_min' if _on(q, 'life_min') and (x.get('where') or 'mid') in ('near', 'edge', 'all') else 'life_short',
                     _end(_tx(x.get('who'), sc)))
        life = [x for x in life if x in keep]
    items = []
    for x in life:
        where = L['life_where'].get(x.get('where') or 'mid', L['life_where']['mid'])[lang]
        it = W('story.life_item', lang, where=where, who=_tx(x.get('who'), sc), does=_tx(x.get('does'), sc).rstrip('.。'))
        if x.get('talks'):
            it += W('story.life_talk', lang)
        items.append(it)
    sep = '；' if lang == 'zh' else '; '
    s = W('story.life_head', lang) + sep.join(items) + ('。' if lang == 'zh' else '.')
    s += ('' if lang == 'zh' else ' ') + W('story.life_rule_short' if _on(q, 'rules') else 'story.life_rule', lang)
    if sc.spec.get('life_dense'):
        s += ('' if lang == 'zh' else ' ') + W('story.life_dense', lang)
    return s


def light_words(sc):
    """the card's light, once: its key source and colour (the prompt never rewrites the card's light), the palette."""
    lang = sc.lang
    try:
        P = G.place_look(sc)
    except Exception:
        P = {}
    key, colour = '', ''
    try:
        if sc.newlight:
            LT = G.card_light(sc)
            st = G.lib()['light_gen']['sources'][LT['key']['type']]
            key = G._tx(LT['key'].get('what'), lang) or G._tx(st['name'], lang)
            colour = G._tx(LT['key'].get('colour'), lang) or G._tx(st['colour'], lang)
    except Exception:
        key, colour = '', ''
    key = key or (P.get('key') if isinstance(P, dict) else '') or ''
    card = sc.place.get('card')
    out = ''
    if key:
        if colour:
            out = W('story.light' if card else 'story.light_nocard', lang, card=card or '', key=_end(key), colour=_end(colour))
        else:
            out = W('story.light' if card else 'story.light_nocard', lang, card=card or '', key=_end(key), colour='').replace(
                '，。', '。').replace(', .', '.').replace('，）', '）')
            out = re.sub(r'[，,]\s*([。.])', r'\1', out)
    LTd = sc.place.get('light') if isinstance(sc.place.get('light'), dict) else {}
    pal = sc.T(LTd.get('palette')) or sc.T(sc.place.get('palette'))
    if pal:
        out += W('story.palette', lang, palette=_end(pal))
    return out


# ---------------------------------------------------------------- the references

def references(sc, beats, attach, q=frozenset()):
    lang = sc.lang
    R = lib()['refs']
    local = sc.spec.get('quick') is True
    rows = [W('titles.refs', lang) if not local or attach else '人物、场地与物件' if sc.cast else '场地与物件']
    people = [p for p in G.ref_order(sc, beats)]
    state = sc.spec.get('state') or {}
    costume = sc.spec.get('costume') or {}
    speakers = set()
    for b in beats:
        for ln in (b.get('_w') or {}).get('lines') or []:
            speakers.add(ln.get('sp'))
    by_tag = {}
    for p in people:
        P = sc.P(p)
        st, cs = state.get(p), costume.get(p)
        if st and st in (P.get('states') or {}):
            S = P['states'][st]
            by_tag[S.get('sheet') or (p + '_' + st)] = (p, 'state', sc.T(S.get('text') or st))
        elif cs and cs in (P.get('costumes') or {}):
            C = P['costumes'][cs]
            by_tag[C.get('sheet') or (p + '_' + cs)] = (p, 'state', sc.T(C.get('text') or cs))
        else:
            by_tag.setdefault(P.get('sheet') or p, (p, 'identity', ''))
    done_people = set()
    for tag, role, what in attach:
        if role in ('identity', 'state', 'wardrobe') and tag in by_tag:
            p, kind, stx = by_tag[tag]
            done_people.add(p)
            P = sc.P(p)
            nm = sc.name(p)
            anc = ''
            try:
                anc = G.ref_anchor(sc, p) or ''
            except Exception:
                anc = sc.T(P.get('anchor')) or ''
            anc = _end(anc)
            if _on(q, 'anchor') and anc:
                a2 = _anchor_head(anc)      # 2.3.1: the first whole phrase, never "a short" of "a short, stocky, ..."
                if a2 != anc:
                    _cut(sc, 'anchor', tag)
                anc = a2
            eyes = ''
            if P.get('eyes') and not sc.is_animal(p):
                ev = G.eyes_text(sc, p) if lang == 'zh' else G.canon(P.get('eyes'))
                ev = _end(ev or '')
                if ev and not re.search(r'eye|眼', ev):
                    eyes = W('refs.eyes', lang, eyes=ev)
            voice = ''
            if p in speakers and P.get('voice'):
                vv = _end(sc.T(P.get('voice')))
                if vv and not _on(q, 'voice'):
                    voice = W('refs.voice', lang, voice=vv)
                elif vv:
                    _cut(sc, 'voice', tag)
            many = G.people_count(sc, p)[0] if hasattr(G, 'people_count') else 1
            if kind == 'state' and lang == 'zh' and not re.search(r'[\u4e00-\u9fff]', stx or ''):
                kind = 'identity'       # a state or costume key written only in English: the person's own line
            if kind == 'state':
                rows.append(W('refs.state', lang, tag=tag, name=nm, state=_end(stx),
                              anchor=W('refs.state_anchor', lang, anchor=anc) if anc else '', voice=voice))
            elif many and many > 1:
                rows.append(W('refs.count', lang, tag=tag, count=many, name=nm,
                              anchor=(('，' if lang == 'zh' else ', ') + anc) if anc else ''))
            elif anc:
                rows.append(W('refs.person', lang, tag=tag, name=nm, anchor=anc, eyes=eyes, voice=voice))
            else:
                rows.append(W('refs.person_noanchor', lang, tag=tag, name=nm, eyes=eyes, voice=voice))
        elif role == 'prop':
            names = [sc.T((sc.things.get(k) or {}).get('name') or k) for k in sorted(sc.props)
                     if (sc.things.get(k) or {}).get('sheet') == tag]
            rows.append(W('refs.prop', lang, tag=tag, name=('、' if lang == 'zh' else ', ').join(n for n in names if n) or tag))
        elif role == 'place':
            shared = [sc.label(k) for k in sorted(sc.props) if (sc.things.get(k) or {}).get('sheet') == tag]
            sh = W('refs.shared', lang, things=('、' if lang == 'zh' else ', ').join(shared)) if shared else ''
            rows.append(W('refs.place', lang, tag=tag, name=sc.T(sc.place.get('name')) or tag, shared=sh))
        elif local and role == 'voice':
            rows.append(_sent(tag + ' ' + what, lang))
        elif role in ('look', 'motion'):
            rows.append(_sent(tag + ' ' + what, lang) if local and what and what != role else W('refs.' + role, lang, tag=tag))
        else:
            rows.append('%s%s%s' % (tag, '：' if lang == 'zh' else ': ', what))
    # people drawn by words only (a group, a stranger with a design), then the props drawn by words only
    for p in people:
        if p in done_people:
            continue
        P = sc.P(p)
        d = _end(sc.T(P.get('design') or P.get('anchor')))
        if d:
            rows.append(W('refs.design', lang, name=sc.label(p) if not p.startswith('@') else sc.name(p), design=d))
            if local and p in speakers and P.get('voice'):
                rows[-1] += _sent('声线　' + sc.T(P['voice']), lang)
    if local and sc.place.get('map'):
        site = _sent(sc.T(sc.place['map']), lang)
        light = None if _light_in_story(sc) else sc.place.get('light')
        if isinstance(light, dict) and light.get('key'):
            key = light['key']
            facts = [sc.T(key.get(k)) for k in ('what', 'colour', 'lands')]
            facts.append(sc.T(light.get('dark')))
            light = '，'.join(_end(v) for v in facts if v)
        rows.append(site + (_sent(sc.T(light), lang) if light else ''))
    for key in sorted(set(sc.props) | (set(sc.things) if local else set())):
        th = sc.things.get(key) or {}
        if th.get('sheet') or not th.get('design'):
            continue
        pv = sc.props.get(key)
        scale = (pv.get('scale') if isinstance(pv, dict) else None) or th.get('scale')
        d = _end(sc.T(th['design']))
        if scale and not _on(q, 'scale'):
            d += ('，' if lang == 'zh' else ', ') + _end(sc.T(scale))
        elif scale:
            _cut(sc, 'scale', sc.label(key))
        try:
            st0, wh0 = G.prop_state(sc, key, 0.01), G.prop_place(sc, key, 0.01)
        except Exception:
            st0, wh0 = '', ''
        if wh0 and re.search(r'\bworn\b|戴着|戴在|穿着|穿在', '%s %s' % (st0, wh0)):
            d += ('，' if lang == 'zh' else ', ') + _end(wh0)      # worn from the first frame
        rows.append(W('refs.design', lang, name=sc.label(key), design=d))
    return '\n'.join(rows)


# ---------------------------------------------------------------- the lines

def line_lang_word(sc, lg):
    lang = sc.lang
    D = G.lib()['delivery']
    if not lg:
        return ''
    if lang == 'en':
        return '' if lg.lower() == 'english' else lg
    return D['languages'].get(lg, lg)


def own_lang(sc, lg):
    """True when the line is in the prompt's own language (no language word needed)."""
    if not lg:
        return True
    if sc.lang == 'en':
        return lg.lower() == 'english'
    return lg in ('Chinese', 'Mandarin', '中文', '普通话', '汉语')


LATIN_LINE = re.compile(r"^[\x00-\x7F -ɏʰ-˿Ḁ-ỿ‘-‟–-…]*$")


def latin_line(s):
    """2.3.0: a line written in Latin letters (a transcription: "Sobh ba qatar mērawam."), diacritics and ʿ ʾ allowed."""
    return bool(s) and bool(re.search(r'[A-Za-z]', s)) and bool(LATIN_LINE.match(s))


def accent_words(sc, tag):
    """the person's optional `accent` in the build language ("Kabul" -> 喀布尔 from the lib table, or {en, zh});
    a Chinese build with no Chinese for it prints it as written, with a CHECK F-LANG."""
    a = (sc.P(tag) or {}).get('accent') if tag in sc.people else None
    if not a:
        return ''
    if isinstance(a, dict):
        t = a.get(sc.lang) or a.get('en') or a.get('zh') or ''
        if sc.lang == 'zh' and not re.search(r'[一-鿿]', t or ''):
            t = lib()['lang_line']['accents'].get((a.get('en') or '').strip(), t)
    else:
        t = str(a).strip()
        if sc.lang == 'zh' and not re.search(r'[一-鿿]', t):
            t = lib()['lang_line']['accents'].get(t, t)
    t = re.sub(r'(?i)\s+accent$|口音$', '', _end(t))
    if sc.lang == 'zh' and t and not re.search(r'[一-鿿]', t):
        ck = ('people.%s.accent' % tag, 'F-LANG', 'no Chinese for the accent "%s": give it as {"en": ..., "zh": ...}; '
              'it is printed as written' % t)
        if ck not in sc.checks:
            sc.checks.append(ck)
    return t


def lang_line(sc, beats):
    """2.3.0: ONE line when a line of the clip is in a language other than the prompt's own and English, written in
    Latin letters: every spoken word is in that language (with the speaker's accent), exactly the lines below, spoken as
    spelled. Never a pronunciation guide: the line itself is the only spelling."""
    lang = sc.lang
    seen = []
    for b in beats:
        for ln in (b.get('_w') or {}).get('lines') or []:
            lg = ln.get('lang')
            if not lg or own_lang(sc, lg) or lg.lower() == 'english' or not latin_line(ln.get('line') or ''):
                continue
            it = (ln['sp'], lg, accent_words(sc, ln['sp']))
            if it not in seen:
                seen.append(it)
    if not seen:
        return ''
    LL = lib()['lang_line']
    groups = list(dict.fromkeys((lg, ac) for _, lg, ac in seen))
    if len(groups) == 1:
        lg, ac = groups[0]
        return W('lang_line.one', lang, lang=line_lang_word(sc, lg) or lg, accent=W('lang_line.accent', lang, accent=ac) if ac else '')
    items = [W('lang_line.item', lang, who=G.speaker_label(sc, sp), lang=line_lang_word(sc, lg) or lg,
               accent=W('lang_line.item_accent', lang, accent=ac) if ac else '') for sp, lg, ac in seen]
    return W('lang_line.many', lang, items=LL['sep'][lang].join(items))


def lines_part(sc, beats):
    lang = sc.lang
    rows = []
    local = sc.spec.get('quick') is True
    previous = 0
    for b in beats:
        for j, ln in enumerate((b.get('_w') or {}).get('lines') or []):
            timing = b['say'][j] if local else {}
            lg = timing.get('lang') or ln.get('lang')
            lw = '' if own_lang(sc, lg) else line_lang_word(sc, lg)
            lgs = W('ledger_lang', lang, lang=lw) if lw else ''
            key = 'ledger_vo' if ln.get('vo') else 'ledger'
            span = _clock(sc, ln['a'])
            who = G.speaker_label(sc, ln['sp'])
            if local:
                group = timing.get('group', 1)
                if previous and group != previous:
                    rows.append('')
                previous = group
                span += '–' + _clock(sc, ln['e'])
                if timing.get('to'):
                    who += ' 对 ' + sc.label(timing['to'])
            rows.append(W(key, lang, a=span, who=who, lang=lgs, lb='{', rb='}', line=ln['line']))
    if not rows:
        return ''
    ll = lang_line(sc, beats)
    cdx = CD.lines_extra(sc)        # CineDance 1.2.0: the clean voice and the one-second quiet
    title = '台词按原文各说一次，画内说话者的口型与起收音同步。' if local else W('titles.lines', lang)
    return (ll + '\n' if ll else '') + title + '\n' + '\n'.join(rows) + ('\n' + cdx if cdx else '')


def zh_delivery(how, lgs):
    """2.0.2: a Chinese delivery as one natural sentence: the acts first (手扶着门框), then the language word with the
    colour and the speech act (用英语疲惫地说), then the vocal shape (最后一个词往下落). A delivery with no speech verb takes
    说 on its colour (疲惫地 -> 疲惫地说), or a bare 说 between the acts and the shape; a clause with an act in 着 before its
    colour (前倾着身子尖锐地问) gives the act its own clause."""
    sp = re.compile(lib()['speech_rx']['zh'])
    shape = re.compile(lib().get('zh_shape_rx') or '(?!)')
    cls = [c.strip() for c in re.split(r'[，,]', how) if c.strip()]
    si = next((i for i, c in enumerate(cls) if sp.search(c)), None)
    if si is None:
        ci = next((i for i, c in enumerate(cls) if c.endswith('地')), None)     # an adverb carries 说 (一字一顿地说)
        if ci is not None:
            cls[ci] = cls[ci] + '说'
            si = ci
    if si is None:
        acts = [c for c in cls if not shape.search(c)]
        shapes = [c for c in cls if shape.search(c)]
        speech = lgs + '说'
        after = shapes
    else:
        acts = [c for c in cls[:si] if not shape.search(c)]
        moved = [c for c in cls[:si] if shape.search(c)]
        speech = cls[si]
        z = speech.find('着')
        d = speech.find('地', z + 1) if z > 0 else -1
        st = d - 2
        if d - 4 > z and (speech[d - 4] == speech[d - 2] or (speech[d - 4] == speech[d - 3] and speech[d - 2] == speech[d - 1])):
            st = d - 4      # a four-character adverb (一字一顿地, 慢慢吞吞地)
        if d > 0 and st > z and not sp.search(speech[:st]) and sp.search(speech[st:]):
            acts.append(speech[:st])
            speech = speech[st:]
        speech = lgs + speech
        after = moved + cls[si + 1:]
    return '，'.join(acts + [speech] + after)


def line_sentence(sc, b, ln):
    lang = sc.lang
    lw = '' if own_lang(sc, ln.get('lang')) else line_lang_word(sc, ln.get('lang'))
    who = G.speaker_label(sc, ln['sp'])
    if sc.spec.get('quick') is True:
        how = _end(ln.get('how') or '')
        return _sent('%s秒，%s%s%s，%s秒收音' % (_clock(sc, ln['a']), who,
                     '画外音' if ln.get('vo') else ' ', how, _clock(sc, ln['e'])), lang)
    if ln.get('vo'):
        lgs = W('line_lang_vo', lang, lang=lw) if lw else ''
        return W('line_vo', lang, a=_fmt(ln['a']), who=who, lang=lgs, lb='{', rb='}', line=ln['line'])
    lgs = W('line_lang', lang, lang=lw) if lw else ''
    how = _end(ln.get('how') or '')
    if lang == 'zh' and how:
        # 2.0.2: the language word goes before the speech act, never glued onto an act ("用英语手扶着门框"), and no 说
        # after a vocal shape ("最后一个词往下落说")
        how = zh_delivery(how, lgs)
        return W('line', lang, a=_fmt(ln['a']), who=who, how=how, lang='', lb='{', rb='}', line=ln['line'])
    if how and not re.search(lib()['speech_rx'][lang], how):
        if lang == 'zh':
            how = how + ('说' if re.search(r'[，,]', how) or how.endswith('地') else '地说')
        else:
            how = W('speech_add', lang, how=how)
    if how:
        return W('line', lang, a=_fmt(ln['a']), who=who, how=how, lang=lgs, lb='{', rb='}', line=ln['line'])
    return W('line_plain', lang, a=_fmt(ln['a']), who=who, lang=lgs, lb='{', rb='}', line=ln['line'])


# ---------------------------------------------------------------- one shot

def _subj(sc, tag):
    """the subject pronoun of a person in the build language (he, she, they, it / 他, 她)."""
    if sc.lang == 'zh':
        return sc.pron(tag, 'pos')
    pr = sc.P(tag).get('pronoun')
    return pr if pr in ('he', 'she', 'they', 'it') else 'they'


def _A(b):
    L = G.lib()
    return dict(L['angles'], **L['angles_forced']).get(b.angle) or {}


def _side_word(side, lang):
    S = lib()['sides']
    return S[side][lang] if side in S else ''


def framing(sc, b, form, q=frozenset()):
    lang = sc.lang
    A = _A(b)
    cls = A.get('class')
    fw = b.get('fwho') or b.who
    fn = b.get('fnear') if b.get('fwho') else b['with']
    who = sc.label(fw) if fw else (b.thing or sc.T(sc.place.get('name')) or '')
    hands = False
    if (cls == 'insert' or b.size == 'insert' or b.angle == 'top_down') and cls != 'pov':
        if fw in sc.people and not sc.is_animal(fw) and (b.type == 'detail' or not b.thing) \
                and not (b.thing and getattr(b, 'free_insert', False)):
            # CineDance 1.2: a thing no one holds (free insert) is the thing alone, never hands invented for it
            # 2.2.0: a detail of a person is their hands at work (with the thing they work), never the person as an
            # object or the prop alone
            thing_w = _thing_words(sc, b.thing) if b.thing else ''
            who = W('hands_thing' if thing_w else 'hands_only', lang, who=sc.label(fw), thing=thing_w)
            hands = True
        elif b.thing:
            who = b.thing
    near = sc.label(fn) if fn else ''
    akey = b.angle if b.angle in lib()['angles'] else ('insert' if cls == 'insert' else 'three_quarter')
    if akey in ('ots', 'two_profile', 'depth_two') and not near:
        akey = 'three_quarter'
    angle = W('angles.' + akey, lang, who=who, near=near)
    size = W('sizes.' + (b.size if b.size in lib()['sizes'] else 'medium'), lang)
    if b.size == 'close' and lang == 'zh' and G.close_word_mode(getattr(sc, 'spec', None)) == 'texie':
        size = W('sizes.close_texie', lang)     # 2.4.3: 特写 for close (the fight skill's spec)
    # where the view stands
    where = ''
    drop_su = _on(q, 'setup_drop')
    if sc.blk and b.setup in (sc.blk.setups or {}) and not drop_su:
        su = sc.blk.setups[b.setup]
        own = (su.get('zh') if lang == 'zh' else su.get('en')) or ''
        if own:
            where = re.sub(r'^\s*(?:from|在)\s*', '', own, flags=re.I).strip()
            where = re.sub(r'^by\b', 'beside', where)
            m_h = re.match(r'(低低地|高高地)在(.*)$', where)
            if m_h:
                where = ('低处，' if m_h.group(1).startswith('低') else '高处，') + m_h.group(2)
    if not where and not drop_su:
        try:
            where = G.setup_text(sc, b.setup) or ''
            where = re.sub(r'^\s*(?:在)', '', where)
        except Exception:
            where = ''
    if drop_su and b.setup:
        _cut(sc, 'setup_drop', 'shot %d' % (b.i + 1))
    seen_su = sc.__dict__.setdefault('_w_setups_seen', set())
    if where:
        again = b.setup in seen_su
        if _on(q, 'setup_short') or (again and _on(q, 'setup_repeat')):
            w2 = _first_clause(where, lang)
            if w2 != where:
                _cut(sc, 'setup_repeat' if (again and _on(q, 'setup_repeat')) else 'setup_short', 'shot %d' % (b.i + 1))
                where = w2
    seen_su.add(b.setup)
    view = W('view', lang, where=where) if where else ''
    if lang == 'zh' and re.match(r'(?:越过|顺着|隔着|沿着|穿过|贴着|从)', where):
        view = where        # the set-up's words already open on their own preposition
    view_bare = view
    hb = getattr(b, 'boost_h', None) or b.get('boost_h')
    fh = (b.get('force') or {}).get('height')
    if not hb and fh in ('knee', 'hip', 'above'):
        hb = 'high' if fh == 'above' else 'low'     # 2.0.2: a forced height prints in both languages ("shot 2 lower")
    if hb in ('low', 'high') and akey not in ('low_under', 'high_down', 'top_down'):
        hw = W('height.' + hb, lang)
        view = (view + ('，' if lang == 'zh' else ', ') + hw) if view else hw
        view_bare = view
    # 2.2.0: no set-up words (squeezed out) leaves the view empty; the angle is printed once, by the shot's own form
    # the face on its third, the other side held
    # 2.4.0: by default no frame geometry is printed (no third, no side, no held side): the plan keeps it (set-ups,
    # B-THIRD); `force.third: "centre"` (the user's request) keeps its centre words; `frame_words: "full"` = 2.3.2
    plain = not frame_full(sc)
    side = ''
    pron_zh = _subj(sc, fw) if fw in sc.people else ''
    if b.centre:
        side = W('side_centre', lang)
    elif plain:
        side = ''
    elif b.third in ('left', 'right') and fw in sc.people and cls not in ('insert', 'wide', 'pov') and not hands:
        back = akey in lib()['back_angles'] or cls == 'back'
        if back:
            side = W('side_back', lang, side=_side_word(b.third, lang), pron=pron_zh, subj=_subj(sc, fw))
        else:
            side = W('side', lang, side=_side_word(b.third, lang), pron=pron_zh, pos=sc.pron(fw, 'pos'))
    held = ''
    hb_ = b.held_by if isinstance(b.held_by, str) and not plain else ''
    held_person = None
    sharp_plain = []        # 2.4.0: the sharp others, named without a side only when the shot's words leave them out
    if hb_ and not b.centre and _on(q, 'held'):
        _cut(sc, 'held', 'shot %d' % (b.i + 1))
    elif hb_ and not b.centre:
        m = re.match(r'\s*(@[A-Za-z0-9_]+)', hb_)
        if m and m.group(1) == fw:
            pass        # the subject's own soft shoulder (a reflection): the frame words say it already
        elif m:
            held_person = m.group(1)
            held = W('held_person', lang, held=held_person)
        else:
            held = W('held_thing', lang, held=_end(hb_))
    # the other people the frame holds, and their side
    others = []
    rows = []       # (who, mode word, side or '') of the plain ones, for grouping
    try:
        modes = G.shot_modes(sc, b, A) or {}
    except Exception:
        modes = {}
    for p, md in modes.items():
        if md == 'hidden' and p != fw and p in sc.people:
            try:
                hm = sc.blk.hide_mark(p, (float(b.ts) + float(b.te)) / 2.0)
                hm = sc.blk._name(hm) if hm else ''
            except Exception:
                hm = ''
            others.append(W('other_hidden', lang, who=sc.label(p), mark=hm) if hm else W('other_hidden_plain', lang, who=sc.label(p)))
            continue
        if p == fw or md not in ('sharp', 'soft') or p == held_person:
            continue
        if akey in ('ots', 'two_profile', 'depth_two') and p == fn:
            continue
        if md == 'soft' and G.geo_in(sc, b, p) is False:
            continue        # 2.3.0: only the people the shot's own frame holds are soft at its sides
        if plain:
            if md == 'sharp':
                sharp_plain.append(p)
            continue        # 2.4.0: no "sharp on the left" / "soft on the right"
        sd = G.geo_side(sc, b, p)
        mw = W('modes.' + md, lang)
        lab = sc.label(p)
        rows.append((lab, mw, sd if sd in ('left', 'right') else ''))
    if rows and _on(q, 'others_group'):
        groups = []
        for lab, mw, sd in rows:
            g = next((x for x in groups if x[1] == mw and x[2] == sd), None)
            if g:
                g[0].append(lab)
            else:
                groups.append(([lab], mw, sd))
        if len(groups) < len(rows):
            _cut(sc, 'others_group', 'shot %d' % (b.i + 1))
        rows = [(_and_list(labs, lang), mw, sd) for labs, mw, sd in groups]
    for lab, mw, sd in rows:
        if sd:
            others.append(W('other', lang, who=lab, mode=mw, side=_side_word(sd, lang)))
        else:
            others.append(W('other_nosides', lang, who=lab, mode=mw))
    if _on(q, 'others_one') and len(others) > 1:
        _cut(sc, 'others_one', 'shot %d' % (b.i + 1))
        others = others[:1]
    move = move_words(sc, b, q)
    if held and hb_ and not held_person and _end(hb_) and _end(hb_) in move:
        held = ''       # the near thing the view slides past already holds that side
    if _tense(sc, b) and sc.regime == 'handheld' and (getattr(b, 'cam2', None) or b.get('cam2')) \
            and ((getattr(b, 'cam2', None) or b.get('cam2') or {}).get('var') != 'held'):     # 2.4.0: the slow drift-in stays slow
        if _on(q, 'tense'):
            _cut(sc, 'tense', 'shot %d' % (b.i + 1))
        else:
            move += W('moves.tense', lang)
    if plain and sharp_plain:
        # 2.4.0: a sharp person the shot's own words (do, lines, the acting) never name is still in it, without a side
        w_ = b.get('_w') or {}
        vb_ = w_.get('vb') or {}
        said = (b.get('do_final') or sc.T(b.get('do')) or '') + ' ' + ' '.join(
            [str(x.get('sp') or '') for x in w_.get('lines') or []] +
            [str(vb_.get(k) or '') for k in ('actor', 'who', 'target', 'to', 'with')] +
            [str(e.get('who') or '') for e in vb_.get('listeners') or [] if isinstance(e, dict)])
        miss = [sc.label(p) for p in sharp_plain if p not in said and sc.label(p).strip() not in said]
        if miss:
            others.append(W('other_plain', lang, who=_and_list(miss, lang)))
    rest = side + held + ''.join(others)
    hd = W('shot_head', lang, n=b.i + 1, a=_clock(sc, b.ts), b=_clock(sc, b.te))
    if sc.spec.get('quick') is True and b.get('composition'):
        # Retain the resolved shot size. Authored framing supersedes synthetic room/set-up descriptions.
        return hd + '　' + size + '，' + _sent(b['composition'], lang)
    f = form % 3
    if lang == 'zh':
        if f == 0:
            txt = hd + '：' + '，'.join(x for x in (view, size, angle) if x) + rest + '；' + move + '。'
        elif f == 1:
            txt = hd + '，切到' + angle + '：' + '，'.join(x for x in (size, view) if x) + rest + '；' + move + '。'
        else:
            txt = hd + '：' + move + '——' + '，'.join(x for x in (size, angle, view) if x) + rest + '。'
    else:
        if f == 0:
            txt = hd + '. ' + ((_cap(view) + ', ' + size) if view else _cap(size)) + ' ' + angle + rest + '; ' + move + '.'
        elif f == 1:
            txt = hd + ': cut to ' + size + ' ' + angle + ((', seen ' + view) if view else '') + rest + '; ' + move + '.'
        else:
            txt = hd + '. ' + _cap(move) + ': ' + size + ' ' + angle + ((', ' + view) if view else '') + rest + '.'
    txt = txt.replace('，，', '，').replace(', ,', ',').replace('，；', '；').replace('，。', '。').replace('：，', '：')
    return txt


def _and_list(xs, lang):
    """"A, B and C" / "A、B和C"."""
    xs = [x for x in xs if x]
    if len(xs) <= 1:
        return ''.join(xs)
    if lang == 'zh':
        return '、'.join(xs[:-1]) + '和' + xs[-1]
    return ', '.join(xs[:-1]) + ' and ' + xs[-1]


def _thing_words(sc, thing):
    """a beat's `thing` as words (a key of `things`, or the words themselves)."""
    if not thing:
        return ''
    if isinstance(thing, str) and thing in sc.things:
        return sc.label(thing)
    return _end(sc.T(thing) if isinstance(thing, (dict, str)) else str(thing))


def _tense(sc, b):
    try:
        return bool(G.R6.camera() and G.R6._is_tense(b, sc.beats))
    except Exception:
        return False


def poetic(sc):
    """2.3.0: `camera_style: "poetic_handheld"`: every shot handheld and breathing, drifting toward light, hands and
    faces, the sharpness wandering between a face and the near things; a held reaction drifts instead of locking."""
    return (sc.spec or {}).get('camera_style') == 'poetic_handheld'


def frame_full(sc):
    """2.4.0: `frame_words: "full"` restores the 2.3.2 prompt text of the frame and the blocking: the face's third and
    the other side, the stops, the posture changes and the turns at their seconds, the body mechanics in every hit shot,
    the sun ahead in the classic LIGHT line. Absent (the default): none of these words are printed; the plan keeps the
    geometry and the spots."""
    return G.frame_words_mode(getattr(sc, 'spec', None)) == 'full'


def _no_second(s, lang):
    """2.4.0: a blocking move as a plain act: its leading second dropped ("At 8.3 s @x ..." -> "@x ...")."""
    if lang == 'zh':
        return re.sub(r'^\s*\d+(?:\.\d+)?\s*秒(?:时)?\s*[，,]?\s*', '', s)
    return re.sub(r'^\s*(?:At|at)\s+\d+(?:\.\d+)?\s*s\b\s*,?\s*', '', s)


def poetic_move(sc, b, base, kind, q=frozenset()):
    """the poetic form of a shot's move: the motivated move itself (`base`), then where the breathing frame drifts
    (the hands when the beat's act is made with them, else by turns the faces and the light) and, with a near thing in
    front, the sharpness wandering from the face to it and back."""
    lang = sc.lang
    P = lib()['poetic']
    fw = b.get('fwho') or b.who
    who = sc.label(fw) if fw else ''
    # 2.4.1 (`insert_move` "hands", the default): an insert or a top-down detail drifts down to the hands and the thing
    # they work, a point of view breathes with the act; never "drifts in on {who}'s face" (it put a face into a shot of
    # hands). "face" keeps the 2.3.0-2.4.0 words.
    ins = G.insert_class(b) if G.insert_move_mode(getattr(sc, 'spec', None)) != 'face' else None
    if ins == 'mirror':
        ins = None
    if ins and (kind in ('locked', 'hold') or not base):
        if ins == 'pov':
            out = W('poetic.held_pov', lang)
        else:
            # as framing() frames it: a person's detail is their hands at work (a detail beat, or no thing named),
            # else the thing itself
            th = _thing_words(sc, b.thing_key or b.thing) if (b.thing_key or b.thing) else ''
            if fw in sc.people and not sc.is_animal(fw) and (b.type == 'detail' or not b.thing) \
                    and not (b.thing and getattr(b, 'free_insert', False)):
                out = W('poetic.held_hands', lang)
            else:
                out = W('poetic.held_thing', lang, thing=th) if th else W('poetic.held_pov', lang)
        return out
    hands_held = None
    if kind in ('locked', 'hold') or not base:
        # 2.4.2 (`insert_move` "hands"): an unmoved shot whose own act inside its seconds is a hand or prop act (no line,
        # no face act) drifts down to the hands (close over the thing when the act names it), never in on a face
        if who and G.insert_move_mode(getattr(sc, 'spec', None)) == 'hands':
            hands_held = G.shot_hand_act(sc, b)
        if hands_held:
            th = G.act_thing(sc, b, hands_held)
            out = W('poetic.held_hands_thing', lang, thing=th) if th else W('poetic.held_hands', lang)
        else:
            out = W('poetic.held', lang, who=who) if who else _end(P['toward']['light'][lang].lstrip('，, '))
    else:
        try:
            hands = bool(G.key_hand_act(sc, b)) or b.type == 'detail'
        except Exception:
            hands = b.type == 'detail'
        if ins:
            hands = True
        to = 'hands' if hands else ('faces', 'light')[b.i % 2]
        out = base + P['toward'][to][lang]
    fg = _end(b.fg if isinstance(b.fg, str) else '')
    if fg and who and not ins and not hands_held and not _on(q, 'tense') and fg not in out:
        out += W('poetic.sharp', lang, who=who, fg=fg)
    return out


def move_words(sc, b, q=frozenset()):
    lang = sc.lang
    c = getattr(b, 'cam2', None) or b.get('cam2')
    if b.move_text:
        return _end(sc.T(b.move_text) if isinstance(b.move_text, (dict, str)) else str(b.move_text))
    if poetic(sc):
        kind = (c or {}).get('kind') or 'locked'
        base = '' if kind in ('locked', 'hold') else _move_words0(sc, b, c)
        return poetic_move(sc, b, base, kind, q)
    return _move_words0(sc, b, c)


def _move_words0(sc, b, c):
    lang = sc.lang
    fr = lambda k: W('frames.' + (k if k in lib()['frames'] else 'close'), lang)
    if not c:
        return W('moves.locked', lang)
    k = c.get('kind')
    who = sc.label(c.get('who') or c.get('subj') or b.who) if (c.get('who') or c.get('subj') or b.who) else ''
    if k == 'hold':
        return W('moves.hold', lang, who=who)
    if k == 'live':
        # 2.4.0 (camera_style absent / "live_handheld"): a shot with no motivated move is handheld and alive
        v = c.get('var') if c.get('var') in ('hands', 'thing', 'pov', 'wide', 'high', 'held', 'face') else 'face'
        th = c.get('thing') if isinstance(c.get('thing'), str) else ''
        th = _end(sc.label(th) if th in sc.things else th) or _thing_words(sc, b.thing_key or b.thing)
        if v == 'thing' and not th:
            v = 'wide'
        if v in ('hands', 'pov', 'held', 'face') and not who:
            v = 'wide'
        return W('moves.live_' + v, lang, who=who, thing=th)
    if k == 'push':
        v = c.get('var2')
        fg = _end(b.fg if isinstance(b.fg, str) else '')
        if v == 'descend':
            return W('moves.descend', lang, who=who)
        if v == 'pull_solo':
            return W('moves.pull_solo', lang)
        if v == 'track_fg' and fg:
            return W('moves.track_fg', lang, fg=fg, f1=fr(c.get('f1')))
        if v == 'arc':
            return W('moves.arc', lang, f1=fr(c.get('f1')))
        return W('moves.push', lang, f1=fr(c.get('f1')))
    if k == 'pull':
        return W('moves.pull', lang, other=sc.label(c.get('other')) or '')
    if k == 'follow':
        v = c.get('var') if c.get('var') in ('behind', 'lead', 'along', 'turn') else 'along'
        return W('moves.follow_' + v, lang, who=who, t0=_fmt(c.get('t0', b.ts)))
    if k == 'carry':
        m = c.get('move') if c.get('move') in ('rise', 'drop', 'swing') else 'rise'
        if c.get('carrier') == 'blow' and G.wrestle_mode(sc):
            car = W('moves.throw', lang)        # 2.3.0: wrestling: the view drops with the throw, never "the blow"
            m = 'drop'
        elif c.get('carrier') == 'blow':
            car = W('moves.blow', lang)
            if m == 'swing' and G.blow_swing_mode(getattr(sc, 'spec', None)) == 'after':
                # 2.4.3: the swing follows the blow 0.2 s after it lands: the contact frame stays sharp
                # (the carry never sits later than 0.3 s before the cut, so the shifted swing always fits before it)
                t_ = round(float(c.get('t', b.ts)) + G.BLOW_SWING_AFTER, 2)
                if t_ <= float(b.te) - 0.1 + 1e-6:
                    return W('moves.swing_after', lang, t=_fmt(t_), carrier=car)
        elif c.get('carrier') == 'thing':
            car = c.get('thing') if isinstance(c.get('thing'), str) else who
            if car in sc.things:
                car = sc.label(car)
        else:
            car = who
        return W('moves.' + m, lang, t=_fmt(c.get('t', b.ts)), carrier=car)
    if k == 'pass':
        fg = _end(c.get('fg') if isinstance(c.get('fg'), str) else (b.fg or ''))
        return W('moves.pass', lang, fg=fg) if fg else W('moves.locked', lang)
    return W('moves.locked', lang)


REACT_RX = re.compile(r'that stop is the whole reaction|这一停就是全部反应')
DUP_MARK = '\x01'      # a cause for an act `do` already tells: (second, actor, cause, the stand-alone sentence)


def _merge_dups(parts, dups, lang):
    """each cause of an act `do` already tells joins the clause that tells it (the actor's clause at its second, else
    the actor's first clause; a clause is the actor's when it names them, or opens on a pronoun right after them):
    "at 5s @ines ties the sack shut — he must stay"; else the stand-alone sentence."""
    out = list(parts)
    for d in dups:
        t_s, who, tail, fb = d.lstrip(DUP_MARK).split('\x02', 3)
        t = float(t_s) if t_s.strip() else None
        who, tail = who.strip(), tail.strip()
        spots, last = [], None          # (sentence index, clause index, clause) of the actor's clauses, in order
        for i, x in enumerate(out):
            if '{' in x:
                continue
            cls = re.split(r'(?<=[;；])\s*', x)
            for j, c in enumerate(cls):
                tags = re.findall(r'@[A-Za-z0-9_]+', c)
                body = re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒(?:时)?)\s*,?\s*', '', c, flags=re.I)
                if (who and who in c) or (not tags and last == who and re.match(r'(?i)(?:he|she|they|his|her|their)\b|他|她', body)):
                    spots.append((i, j, c))
                if tags:
                    last = tags[-1]
        pick = next((x for x in spots if t is not None and _says_second(x[2], t)), None) or (spots[0] if spots else None)
        if pick and tail:
            i, j, c = pick
            cls = re.split(r'(?<=[;；])\s*', out[i])
            core = re.sub(r'[\s.。;；]+$', '', cls[j])
            end = cls[j][len(core):]
            if lang == 'zh':
                add = '——' + tail.lstrip('—；; ')
            else:
                add = (' ' + tail) if tail.startswith('—') else ('; ' + tail.lstrip('; '))
            cls[j] = core + add + end
            out[i] = (' ' if lang == 'en' else '').join(cls) if lang == 'en' else ''.join(cls)
        elif fb:
            out.append(_sent(fb, lang))
    return out


def _react_cued(text):
    """2.2.0: a reaction from higgsfield-acting-director-skill's `react` that opens on its cue ("at 6s the door bangs: @teo's fork stops
    ...; that stop is the whole reaction"): the cue prints as written, so no subject goes before it."""
    t = text or ''
    if not REACT_RX.search(t):
        return False
    head = re.split(r'[;；]', t, maxsplit=1)[0]
    return ':' in head or '：' in head


def _subj_for(text, who_label):
    return '' if _react_cued(text) else who_label


def cue_items(sc, b, q=frozenset()):
    """the acting of one shot as sentences (the actor's act with its cause, the turn, the leak, what lands, the
    listeners), each opening on its second when it has one. The same choices as the acting module's cue: only what the
    frame holds, only what `do` does not already write."""
    lang = sc.lang
    w = b.get('_w') or {}
    vb = w.get('vb')
    if not vb or w.get('pov'):
        return []
    frame = AC._frame_map(w.get('frame') or {})
    actor = vb.get('actor', vb.get('who'))
    target = vb.get('target', vb.get('to') or vb.get('with'))
    names = vb.get('names') or []
    inert = set(vb.get('inert') or [])
    sclass = AC._size_class(b.size)
    out, events, lis = [], [], []

    def lab(t):
        return sc.label(t) if t else ''
    if actor and actor in frame and actor not in inert:
        sees = frame.get(actor)
        facey = sclass == 'face' and sees != 'back'
        why = AC._paren(AC._t(vb.get('why'), lang))
        why = re.sub(r'^(?:because|since|因为)\s*', '', why)
        why_s = W('cue.why', lang, why=why) if why else ''
        face = AC._end(AC._t(vb.get('face'), lang))
        face_s = W('cue.face', lang, face=face) if (face and facey and not _on(q, 'face')) else ''
        if face and facey and _on(q, 'face'):
            _cut(sc, 'face', 'shot %d' % (b.i + 1))
        eyes_ok = target and facey and not AC._gaze(vb)
        eyes_s = W('cue.eyes', lang, to=lab(target)) if (eyes_ok and not _on(q, 'eyes')) else ''
        if eyes_ok and _on(q, 'eyes'):
            _cut(sc, 'eyes', 'shot %d' % (b.i + 1))
        by = AC._t(vb.get('by'), lang)
        printed = False
        if by:
            act, t = AC._act(by, lang, _subj_for(by, lab(actor)), names=names)
            if AC._owns(vb, 'by', t):
                elsewhere = 'by' in (vb.get('elsewhere') or ())
                rest = None if (vb.get('dup') or elsewhere) else AC._residue(by, vb, lang)
                do_t = AC._t(vb.get('do'), lang) if vb.get('do') else ''
                # 2.3.1: an act at do's second is do's own act only when do writes its verb too ("at 5s raises the
                # white pigeon to his cheek" beside do's "at 5s @rustam backs away ..., the white pigeon held close");
                # read on the spec's own fields (English when given), so both languages decide alike
                same_t = t is not None and _says_second(do_t, t) and AC._overlap(by, vb.get('do'), names) >= 0.4 and \
                    AC._writes_act(vb.get('by'), vb.get('do'), names)
                if vb.get('dup') or elsewhere or rest == '' or same_t:
                    if why_s or face_s:
                        key = 'cue.actor_dup' if target else 'cue.actor_dup_noto'
                        line = W(key, lang, who=lab(actor), to=lab(target), why=why_s, face=face_s, eyes=eyes_s)
                        # 2.2.0: the cause joins the sentence of `do` that tells the act (shot_text); the generic
                        # "@x aims it at @y" stays only when no such sentence is found
                        line = DUP_MARK + '%s\x02%s\x02%s\x02%s' % ('' if t is None else t, lab(actor), why_s + face_s + eyes_s, line)
                    else:
                        line = ''
                else:
                    if rest:
                        act, _ = AC._act(rest, lang, _subj_for(by, lab(actor)), names=names)
                    body_ = re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?)\s*,?\s*', '', act)
                    if lab(actor) not in act and re.search(r'@\w+', act) and \
                            not re.match(r'(?i)(?:he|she|they|it|his|her|their)\b|他|她|它', body_):
                        eyes_s = ''     # 2.3.0: an act with its own subject (another person) carries no gaze of the actor
                    line = W('cue.actor', lang, act=act, why=why_s, face=face_s, eyes=eyes_s)
                    spoken = [float(x['a']) for x in (b.get('_w') or {}).get('lines') or [] if x.get('sp') == actor]
                    if t is not None and any(abs(t - a) <= 0.6 for a in spoken) and re.search(lib()['speech_act'][lang], act):
                        line = ''   # the act is the line itself: the line's own delivery plays it
                if line:
                    if t is not None:
                        events.append((t, 0, line))
                    else:
                        out.append(line)
                printed = True
        if not printed:
            wants = AC._strip_want(AC._end(AC._t(vb.get('wants'), lang)), lang)
            if wants and not _on(q, 'wants'):
                if paragraph_mode(sc):
                    out.append(W('para.cue_wants', lang, who=lab(actor), wants=_plain_want(wants, lang)))   # 2.3.0
                else:
                    out.append(W('cue.wants', lang, who=lab(actor), wants=wants))
            elif wants:
                _cut(sc, 'wants', 'shot %d' % (b.i + 1))
        tn = vb.get('turn')
        if isinstance(tn, dict) and AC._t(tn.get('by'), lang):
            t0 = AC._num(tn.get('t'))
            act, t = AC._act(AC._t(tn.get('by'), lang), lang, lab(actor), force_t=t0, names=names)
            if t is not None and AC._owns(vb, 'turn', t, 0.0, 0.0) and 'turn' not in (vb.get('elsewhere') or ()):
                cause = AC._paren(AC._t(tn.get('cause'), lang))
                rest = AC._residue(AC._t(tn.get('by'), lang), vb, lang)
                if rest:
                    act, _ = AC._act(rest, lang, lab(actor), force_t=t0, names=names)
                spoken = [float(x['a']) for x in (b.get('_w') or {}).get('lines') or [] if x.get('sp') == actor]
                said = any(abs(t - a) <= 0.6 for a in spoken) and re.search(lib()['speech_act'][lang], act)
                if AC._dup_of(tn.get('by'), vb) or rest == '' or said:
                    if cause:
                        events.append((t, 1, W('cue.turn_dup', lang, who=lab(actor), cause=cause)))
                else:
                    events.append((t, 1, W('cue.turn' if cause else 'cue.turn_nocause', lang, act=act, cause=cause)))
    wl, lk = AC._leak_of(vb)
    if wl and wl in frame and wl not in inert and AC._t(lk, lang):
        act, t = AC._act(AC._t(lk, lang), lang, _subj_for(AC._t(lk, lang), lab(wl)), names=names)
        rest = AC._residue(AC._t(lk, lang), vb, lang)
        if rest:
            act, _ = AC._act(rest, lang, _subj_for(AC._t(lk, lang), lab(wl)), names=names)
        if AC._owns(vb, 'leak', t, 0.0, 0.0) and not AC._dup_of(lk, vb) and rest != '' and 'leak' not in (vb.get('elsewhere') or ()):
            events.append((t, 2, W('cue.leak', lang, act=act)))
    lands = AC._t(vb.get('lands'), lang)
    if lands and target and target in frame and target not in inert and _on(q, 'lands'):
        _cut(sc, 'lands', 'shot %d' % (b.i + 1))
    elif lands and target and target in frame and target not in inert:
        act, t = AC._act(lands, lang, lab(target), names=names)
        rest = AC._residue(lands, vb, lang)
        if rest:
            act, _ = AC._act(rest, lang, lab(target), names=names)
        if AC._owns(vb, 'lands', t, 0.0, 0.0) and not AC._dup_of(vb.get('lands'), vb) and rest != '' and \
                'lands' not in (vb.get('elsewhere') or ()):
            events.append((t, 3, W('cue.lands', lang, to=lab(target), lands=act)))
    for e in vb.get('listeners') or []:
        x = e['who']
        if x not in frame or x in inert or x in (vb.get('speakers') or []) or e.get('auto'):
            continue
        act, _ = AC._act(AC._t(e['by'], lang), lang, _subj(sc, x) if x in sc.people else '', names=names)
        act = act.strip()
        wants = AC._end(AC._t(e.get('wants'), lang))
        if wants and paragraph_mode(sc):
            wants = _plain_want(wants, lang)        # 2.3.0: no 想 in the paragraph mode
        if wants and _on(q, 'listener_wants'):
            _cut(sc, 'listener_wants', '%s in shot %d' % (lab(x), b.i + 1))
        lis.append(W('cue.listener', lang, who=lab(x), act=act,
                     wants=W('cue.listener_wants', lang, wants=wants) if (wants and not _on(q, 'listener_wants')) else ''))
    if sc.spec.get('quick') is True:
        # The classic acting formatter rounds to tenths. Keep the exact time on the resolved acting cue.
        events = [(t, i, txt.replace(G.fmt_t(t) + '秒', _clock(sc, t) + '秒', 1) if t is not None else txt)
                  for t, i, txt in events]
    res = out + [txt for _, _, txt in sorted(events, key=lambda x: (1e9 if x[0] is None else x[0], x[1]))] + lis
    return [AC._fin(s, lang) for s in res if s and s.strip()]


def _says_second(text, t):
    """the text names this second ("1.2s", "1.2 s", "1.2秒")."""
    if t is None:
        return False
    for f in {G.fmt_t(t), '%.1f' % float(t)}:
        if re.search(r'(?<![\d.])' + re.escape(f) + r'\s*(?:s\b|秒)', text or ''):
            return True
    return False


def _near_second(text, t0, t1, slack=1.0):
    """the text names a second within `slack` of the window [t0, t1]."""
    for m in re.finditer(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:s\b|秒)', text or ''):
        x = float(m.group(1))
        if t0 - slack <= x <= t1 + slack:
            return True
    return False


def _arrive_pose(sc, blk, mv):
    """the posture a move ends in, as words ("sits down there"), or '': 2.3.0 only when the posture changes (a seated
    slide of the chair keeps sitting: no settle verb)."""
    if mv.get('exit'):
        return ''
    try:
        pk = blk.move_settles(mv)
    except Exception:
        return ''
    act = (G.BK.lib()['v403'].get('pose_arrive') or {}).get(pk or '') if pk and pk != 'stands' else None
    return _end(act[sc.lang]) if act else ''


def _contacts(sc):
    """[(second, receiver)] of the clip's contacts (a throw or a blow that can put someone down)."""
    out = []
    for b in sc.beats or []:
        if isinstance(b.get('contact'), dict):
            try:
                out.append((float(G.contact_t(b)), G.contact_on(b)))
            except Exception:
                pass
    return out


def _fall_pose(sc, blk, mv):
    """2.3.0: a move into lying, kneeling or sitting that is a fall or a throw ("going down flat on his back", or a
    contact puts the mover down): its words fall or land ("falls flat on his back there", 仰面倒在那里), '' otherwise."""
    try:
        if not blk.move_falls(mv, _contacts(sc)):
            return ''
        return _end(blk.fall_words(mv, sc.lang))
    except Exception:
        return ''


def _do_settles(sc, mv, do, lead=None):
    """2.3.0: `do` already says the mover settles into the posture this move ends in ("@sloane pulls out the chair,
    sits down and edges it closer", 坐下): the move's settle line is not said again."""
    try:
        key = sc.blk.move_settles(mv)
    except Exception:
        key = None
    if not key or not do:
        return False
    zh = bool(re.search(r'[一-鿿]', do))
    carry = lead if lead in sc.people else None
    rx = G.POSE_ZH if zh else G.POSE_EN
    present = list(sc.people)
    for cl in re.split(r'[;；。:：]|[.,，](?:\s|$)|\band then\b|\bthen\b', do):
        m0 = re.match(r'\s*(?:(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?)\s*,?\s*)?(@[A-Za-z0-9_]+)', cl)
        if m0 and m0.group(1) in sc.people:
            carry = m0.group(1)     # a clause that opens on a person is theirs, and so are the clauses after it
        for m in rx.finditer(cl):
            if G.pose_not_own(cl, m, zh) or not G.pose_is_change(m, zh):
                continue
            owner = G.verb_subject(sc, cl, m, present, carry)
            if owner is None and zh and m0 and m0.group(1) in sc.people:
                owner = m0.group(1)     # an object between ("拉开 @adaeze 身旁的椅子坐下") leaves the clause's own person
            if owner is None and not zh and G.opens_on_verb(cl):
                owner = carry           # "@teo crosses to the table, pulls out a stool and sits down"
            if owner != mv['who']:
                continue
            if G.POSE_KEYS[next(i for i, g in enumerate(m.groups()) if g)] == key:
                return True
    return False


def _slide_words(sc, mv):
    """2.3.0: the words a seated (kneeling, lying) slide ends on ("still seated"), or '' for a walk."""
    try:
        sl = sc.blk.move_slide(mv)
    except Exception:
        sl = None
    still = (G.BK.lib()['v403'].get('pose_still') or {}).get(sl or '')
    return still[sc.lang] if still else ''


# 2.2.0: a move's own verb. The engine says "walks" only when the move's words carry no verb of their own: a how that
# opens on a verb keeps it ("dashes low along the catwalk"), a participle becomes the verb ("shuffling on his knees" ->
# "shuffles on his knees", "pulling out the chair and sitting down" -> "pulls out the chair and sits down"), a passive
# stays passive ("driven back into the rail" -> "is driven back into the rail"), steps are taken ("one step out" ->
# "takes one step out"), "up" gets up ("up on her feet" -> "gets up on her feet").
MOVE_VERBS = set(
    'walks runs dashes steps strides crosses climbs crawls shuffles limps hobbles staggers stumbles sits kneels crouches lies '
    'rises stands gets backs edges eases slides slips drifts wanders hurries rushes races sprints darts lunges leaps jumps '
    'rolls drops sinks settles leans turns spins twists swings ducks dives hops trots jogs marches paces creeps tiptoes sidles '
    'squeezes pushes pulls drags carries follows leads goes comes heads moves returns retreats advances approaches circles '
    'rounds falls collapses scrambles totters sways glides floats wades trudges plods stomps storms sweeps threads weaves '
    'bolts flees charges presses shoulders elbows clambers vaults swerves veers inches'.split())
ING_NOUNS = {'nothing', 'something', 'anything', 'everything', 'evening', 'morning', 'ceiling', 'building', 'railing', 'landing',
             'ring', 'king', 'thing', 'string', 'wing', 'spring', 'swing', 'sling', 'clothing', 'bedding', 'wedding', 'pudding',
             'stocking', 'during', 'awning', 'sibling', 'shilling', 'farthing', 'lightning', 'herring', 'seating'}
IRREG_PP = {'driven', 'thrown', 'flung', 'swept', 'blown', 'borne', 'caught', 'held', 'led', 'taken', 'shaken', 'struck',
            'beaten', 'spun', 'bent', 'thrust', 'swung', 'slung'}
IRREG_ING = {'lying': 'lies', 'dying': 'dies', 'tying': 'ties', 'being': 'is', 'going': 'goes', 'doing': 'does', 'having': 'has',
             'using': 'uses', 'seeing': 'sees', 'fleeing': 'flees', 'kneeling': 'kneels', 'freeing': 'frees'}


def _third(base):
    """the third person of a base verb (push -> pushes, carry -> carries, sit -> sits)."""
    if re.search(r'(?:s|sh|ch|x|z|o)$', base):
        return base + 'es'
    if re.search(r'[^aeiou]y$', base):
        return base[:-1] + 'ies'
    return base + 's'


ING_E = {'escap', 'retir', 'explod', 'invit', 'decid', 'collid', 'provid', 'relat', 'creat', 'separat', 'rotat', 'hesitat',
         'vibrat', 'accelerat', 'navigat', 'gyrat', 'circulat', 'complet', 'compet', 'imitat', 'operat', 'migrat', 'lung',
         'plung', 'spong', 'chang', 'arrang', 'rang', 'challeng', 'scaveng', 'aveng', 'reveng', 'loung'}


def _ing_base(w):
    """the base of an -ing word (sitting -> sit, shuffling -> shuffle, sliding -> slide, carrying -> carry)."""
    st = w[:-3]
    if len(st) >= 3 and st[-1] == st[-2] and st[-1] in 'bdgmnprt':
        return st[:-1]
    if st in ING_E or re.search(r'[^aeioulrw]l$', st) or (re.search(r'(?:[^aeiou]c|dg|rg|v|z|[aeiou]s|[^aeious]s)$', st)
                                                         and not st.endswith('ss')):
        return st + 'e'
    if len(re.findall(r'[aeiouy]+', st)) == 1 and re.search(r'(?:^|[^aeiou])[aiou][bcdgkmnprstvz]$', st):
        return st + 'e'     # one syllable: slid -> slide, shak -> shake; never visit -> visite
    return st


def _ed_base(w):
    st = w[:-2]
    if st.endswith('i'):
        return st[:-1] + 'y'
    if len(st) >= 3 and st[-1] == st[-2] and st[-1] in 'bdgmnprt':
        return st[:-1]
    if re.search(r'(?:dg|v|z|[^aeioulr]l|[aeiou]s|[^aeiou]c)$', st) and not st.endswith('ss'):
        return st + 'e'
    return st


def move_predicate(how, run):
    """(verb, rest) for an English move sentence: the verb the move's own words give, else walks / runs; rest is the
    how that follows the verb; verb '' when the how opens on its own verb."""
    h = (how or '').strip()
    plain = W('verbs.' + ('run' if run else 'walk'), 'en')
    if not h:
        return plain, ''
    words = h.split()
    first = words[0].lower().strip(',;:')
    if first in MOVE_VERBS:
        return '', h                                      # "dashes low along the catwalk"
    if first in IRREG_ING:
        return IRREG_ING[first], ' '.join(words[1:])
    if first.endswith('ing') and len(first) > 4 and first not in ING_NOUNS:
        rest = ' '.join(words[1:])
        # a second participle joined by "and" turns too ("... and sitting down" -> "... and sits down")
        rest = re.sub(r'\b(and|then)\s+([a-z]{3,}ing)\b', lambda m: m.group(0) if m.group(2) in ING_NOUNS else
                      m.group(1) + ' ' + (IRREG_ING.get(m.group(2)) or _third(_ing_base(m.group(2)))), rest)
        return _third(_ing_base(first)), rest
    nxt = words[1].lower().strip(',;:') if len(words) > 1 else ''
    particle = nxt in ('back', 'off', 'down', 'up', 'over', 'along', 'out', 'away', 'into', 'onto', 'against', 'by', 'across',
                       'through', 'toward', 'towards', 'aside', 'forward', 'round', 'around', 'from', 'to', 'in', 'clear', 'free')
    if (re.fullmatch(r'[a-z]{3,}ed', first) and particle) or (first in IRREG_PP and (particle or not nxt)):
        if re.fullmatch(r'[a-z]+ed', first) and re.search(r'\band\s+[a-z]+ed\b', h):
            # a past tense told as a story ("turned round and walked off") -> the present
            rest = re.sub(r'\b(and|then)\s+([a-z]+ed)\b', lambda x: x.group(1) + ' ' + _third(_ed_base(x.group(2))), ' '.join(words[1:]))
            return _third(_ed_base(first)), rest
        return 'is', h                                    # "driven back by her shoulder" -> "is driven back ..."
    if re.match(r'(?i)(?:a|one|two|three|four|five|half a|the last \w+|the first \w+|(?:a|one) (?:long|low|short|quick|small|big|'
                r'careful|single))\s+(?:steps?|paces?|strides?)\b', h):
        return 'takes', h                                 # "one step out into her path" -> "takes one step out ..."
    if re.match(r'(?i)up\b', h) and re.search(r'\b(?:feet|knees|off|from)\b', h):
        return 'gets', h                                  # "up on her feet and over to the rail"
    if re.match(r'(?i)at a (?:trot|jog|run|sprint|dash|walk|stroll|crawl)\b', h):
        return 'goes', h
    return plain, h


# 2.2.0: a move is folded into `do` only when a clause of `do` tells this person moving there (their own motion verb
# with the move's words, its second or its end spot), or carries most of the move's own words; a clause that only names
# the person at a nearby second ("at 2.8 s @teo checks his watch") no longer hides the move.
MOVE_SELF_RX = {
    'en': re.compile(r"\b(?:walks?|steps?|crosses|cross|goes|comes|moves?|backs away|retreats?|runs?|strides?|wanders?|"
                     r"circles?|heads? (?:to|for|back|out|in)|leaves?|enters?|hurr(?:y|ies)|climbs?|crawls?|dives?|dash(?:es)?|"
                     r"lunges?|rush(?:es)?|staggers?|stumbles?|shuffles?|slides?|makes (?:her|his|their) way|threads?|edges?|"
                     r"drifts?|sidles?|trots?|jogs?|marches|paces|creeps?|darts?|follows?|limps?|hobbles?|sprints?|races?|"
                     r"backs?|returns?|approaches)\b", re.I),
    'zh': re.compile(r'走|挪|退|绕|穿过|进来|出来|进去|出去|下来|上去|跑|迈|跨|踱|离开|过去|过来|回到|靠近|爬|钻|冲(?!着)|扑|经过'),
}


def _clauses(do, lang):
    return [c for c in re.split(r'[;；。]|(?<=[a-z])\.\s', do or '') if c.strip()]


def _mover_clauses(sc, mv, do, lang, lead=None):
    """the clauses of `do` that are the mover's: they name them, or, naming nobody, open on their pronoun right after
    them ("@yara stands still; at 8s she steps down ...") or, before anyone is named, after the beat's own person (lead)."""
    lab = sc.label(mv['who'])
    pr = _subj(sc, mv['who']) if mv['who'] in sc.people else ''
    out, last = [], (sc.label(lead) if lead else None)
    for cl in _clauses(do, lang):
        tags = re.findall(r'@[A-Za-z0-9_]+', cl)
        body = re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒(?:时)?)\s*,?\s*', '', cl.strip(), flags=re.I)
        if lab in cl or (not tags and last == lab and pr and re.match(r'(?i)%s\b' % re.escape(pr) if lang == 'en' else re.escape(pr), body)):
            out.append((cl, body))
        if tags:
            last = tags[-1]
    return out


def _move_folded(sc, mv, do, how_t, to, lang, lead=None):
    """True when `do` already tells this move (see MOVE_SELF_RX above). A clause is the mover's when it names them or,
    naming nobody, opens on their pronoun right after them ("@yara stands still; at 8s she steps down ...")."""
    lab = sc.label(mv['who'])
    t0, t1 = float(mv['t0']), float(mv.get('t1') or mv['t0'])
    door = ''
    try:
        door = sc.blk._name(mv['enter']) if mv.get('enter') in sc.blk.marks else ''
    except Exception:
        door = ''
    P = sc.P(mv['who']) if mv['who'] in sc.people else {}
    name = _end(sc.T(P.get('name'))) if P.get('name') else ''
    words_ = [w for w in re.findall(r'[A-Za-z]{3,}|[一-鿿]{2,}', name) if w.lower() not in ('the', 'and')]
    named = lab in (do or '') or any(re.search(r'(?i)\b' + re.escape(w) + r'\b' if w.isascii() else re.escape(w), do or '')
                                     for w in words_)
    for cl, body in _mover_clauses(sc, mv, do, lang, lead):
        after = cl.split(lab, 1)[1] if lab in cl else body
        near = after[:40] if lang == 'en' else after[:26]
        mot = MOVE_SELF_RX[lang].search(near)
        ov = _move_overlap(how_t, cl, lang)
        if ov >= 0.6:
            return True
        if not mot:
            continue
        secs = [float(x) for x in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:s\b|秒)', cl)]
        if ov >= 0.25 or any(t0 - 1.0 <= x <= t1 + 1.0 for x in secs) or \
                (to and AC._overlap(to, cl, ()) >= 0.5) or (door and AC._overlap(door, cl, ()) >= 0.5):
            return True
    # the move's own words are mostly in `do` and `do` names the mover (by @tag or by name)
    return bool(how_t and named and _move_overlap(how_t, do, lang) >= 0.5)


def _move_overlap(how_t, text, lang):
    """the share of a move's own words in a text; a how of one content word ("with his jacket") proves nothing."""
    if not how_t:
        return 0.0
    if lang == 'en' and len(AC._content(how_t)) < 2:
        return 0.0
    return AC._overlap(how_t, text, ())


def _stop_words(to, lang):
    """(to, to_s): a spot's words as the place a move stops at ("at the pass", "by the door", "at the front of the oven");
    words that are no place ("running out toward the water", "with her head between the seats") give no stop."""
    if lang != 'en' or not to:
        return to, to
    if re.match(r'(?:[a-z]+ing|with|while|as)\b', to):
        return '', ''
    if re.match(r'(?:front|back|top|bottom|edge|end|side|foot|head|middle|corner|rim|mouth) of\b', to):
        to = 'the ' + to
    if re.match(r'(?:at|by|in|on|near|beside|behind|under|across|inside|outside|to|out|off|over|along|against|between|among|'
                r'before|past|up|down|round|around|into|onto|just|right|halfway|half|one|two|three|a step|a pace|level)\b', to):
        return to, to
    return to, 'at ' + to


def _folded_items(sc, blk, mv, do, to, lead=None):
    """a move `do` already tells keeps what `do` does not: the posture it ends in, else the spot it ends at."""
    lang = sc.lang
    t1 = float(mv.get('t1') or mv['t0'])
    who = sc.label(mv['who'])
    mine = ' '.join(cl for cl, _ in _mover_clauses(sc, mv, do, lang, lead)) or (do or '')
    named = bool(to) and (AC._overlap(to, mine, ()) >= 0.5 or _end(to) in (do or ''))
    if _slide_words(sc, mv):
        return []           # 2.3.0: `do` tells a seated slide of the chair; nobody stops or sits down again
    pa = _arrive_pose(sc, blk, mv)
    if pa and _do_settles(sc, mv, do, lead):
        return []           # 2.3.0: `do` already says they sit down
    if pa and _fall_pose(sc, blk, mv):
        pa = _fall_pose(sc, blk, mv)        # 2.3.0: thrown or falling: "falls flat on his back there", 仰面倒在那里
    if pa:
        t2, t2_s = _stop_words(to, lang)
        if t2 and not named:
            pa = re.sub(r'\bthere\b', t2_s, pa) if lang == 'en' else pa.replace('那里', t2)
        return [W('pose_only', lang, t=_fmt(t1), who=who, act=pa)]
    if mv.get('exit'):
        return []
    try:
        before = blk.pose(mv['who'], max(0.0, float(mv['t0']) - 0.05))
        after = blk.pose(mv['who'], t1 + 0.05)
    except Exception:
        before = after = None
    up_said = re.search(r"\b(?:up off|gets? up|stands? up|rises|on (?:her|his|their) feet|to (?:her|his|their) feet)\b|站起|起身", do or '')
    if after in (None, 'stands') and before not in (None, 'stands') and not up_said:
        # getting up opens the move
        return [W('pose_only', lang, t=_fmt(float(mv['t0'])), who=who, act=W('pose_up', lang, pos=sc.pron(mv['who'], 'pos')))]
    to, to_s = _stop_words(to, lang)
    chain = any(m is not mv and m['who'] == mv['who'] and abs(float(m['t0']) - t1) <= 0.3 for m in getattr(blk, 'moves', []) or [])
    stop_said = any(re.search(r'\bstop(?:s|ping)?\b|\bcomes? to rest\b|\bsteps? back to\b|停在|停下|站定', cl) for cl, _ in _mover_clauses(sc, mv, do, lang, lead))
    if to and not named and not chain and not stop_said:
        return [W('end_spot', lang, t=_fmt(t1), who=who, to=to_s if lang == 'en' else to)]
    return []


def move_items(sc, b, do):
    """the blocking moves and turns that start in this shot and that `do` does not already tell, as sentences."""
    lang = sc.lang
    blk = sc.blk
    out = []
    if not blk:
        return out
    plain = not frame_full(sc)      # 2.4.0: no stop spots, no posture or turn at a second
    pmap = sc.__dict__.setdefault('_w_plain_moves', {})
    ts, te = float(b.ts), float(b.te)
    for mv in getattr(blk, 'moves', []) or []:
        t0 = float(mv['t0'])
        if not (ts - 0.01 <= t0 < te - 0.01) or mv['who'] not in sc.people:
            continue
        how = mv.get('how')
        how_t = (how.get(lang) if isinstance(how, dict) else (how if isinstance(how, str) else '')) or ''
        if lang == 'zh' and how_t and not re.search(r'[一-鿿]', how_t):
            how_t = ''
        who = sc.label(mv['who'])
        try:
            if mv.get('exit'):
                to = blk._name(mv['to']) if isinstance(mv.get('to'), str) else blk._loc(mv['p1'], None, 'noun')
            elif mv.get('mark1') and not mv.get('spot1') and blk.marks[mv['mark1']]['kind'] == 'point':
                to = blk._name(mv['mark1'])
            else:
                to = blk._loc(mv['p1'], mv.get('spot1'), 'noun')
        except Exception:
            to = ''
        to = _end(to)
        if _move_folded(sc, mv, do, how_t, to, lang, b.who):
            if plain:
                _lc_note(sc, 'blk', 'shot %d' % (b.i + 1))
                continue    # 2.4.0: `do` tells the move; its stop, posture and second stay in the plan
            out.extend(_folded_items(sc, blk, mv, do, to, b.who))
            continue        # `do` already walks them: their posture or end spot stays
        verb = W('verbs.' + ('run' if mv.get('run') else 'walk'), lang)
        if lang == 'en' and how_t and not mv.get('enter'):
            verb, how_t = move_predicate(how_t, mv.get('run'))
        if how_t and re.search(r'stop|停', how_t):
            to = ''         # the how already says where they stop
        to, to_s = _stop_words(to, lang)
        how_c = _end(how_t)
        if plain and not mv.get('exit'):
            if not how_c and not mv.get('enter'):
                _lc_note(sc, 'blk', 'shot %d' % (b.i + 1))
                continue    # 2.4.0: a move with no motive of its own: the spot is the plan's, not the prompt's
            if to:
                _lc_note(sc, 'blk', 'shot %d' % (b.i + 1))
            to, to_s = '', ''   # 2.4.0: the act stays, the stop spot goes
        plain_v = W('verbs.' + ('run' if mv.get('run') else 'walk'), lang)
        if mv.get('exit'):
            # 2.2.0: out "through" an opening (a door, a hatch, a gate); any other way out (a spot at the edge, a stair
            # foot) is left "by"; a how that already names the way out is not said twice
            opening = re.search(r'\b(?:doors?|doorway|gate|hatch|arch(?:way)?|exit|curtain|opening|flap|chute|gap|tunnel|passage)\b'
                                r'|门|舱口|闸|出口|帘|通道', to or '')
            if lang == 'en' and how_c and to and AC._overlap(to, how_c, ()) >= 0.5:
                to = ''
            if lang == 'en' and how_c and verb != plain_v:
                # the how carries its own verb: it leads, the way out follows ("At 5 s @x is dragged off, out through ...")
                s = W('move_exit_own' if opening or not to else 'move_exit_own_by', lang, t0=_fmt(t0), who=who,
                      pred=_end(' '.join(x for x in (verb, how_c) if x)), to=to)
            elif lang == 'en' and to and not opening:
                s = W('move_exit_by', lang, t0=_fmt(t0), who=who, verb=verb, to=to, how=(' ' + how_c) if how_c else '')
            else:
                s = W('move_exit', lang, t0=_fmt(t0), who=who, verb=verb, to=to,
                      how=((', ' + how_c) if (how_c and lang == 'en') else ((how_c + '，') if how_c else '')))
            if not to:
                s = re.sub(r',? out through \.$|，?从离开。$', '.' if lang == 'en' else '，离开。', s)
        elif mv.get('enter'):
            door = blk._name(mv['enter']) if mv['enter'] in blk.marks else ''
            s = W('move_enter' if how_c else 'move_enter_nohow', lang, t0=_fmt(t0), who=who, how=how_c, to=to_s if lang == 'en' else to,
                  door=door)
        elif _slide_words(sc, mv):
            # 2.3.0: a seated slide: the chair moves with the person on it; no stop, no settle verb
            still = _slide_words(sc, mv)
            if how_c:
                pred = _end(' '.join(x for x in (verb, how_c) if x)) if lang == 'en' else how_c
                said = re.search(r'\b(?:seated|still|on (?:his|her|their) (?:knees|back|side))\b|坐着|跪着|躺着|蹲着', how_c)
                s = W('move_slide', lang, t0=_fmt(t0), who=who, pred=pred, still='' if said else still)
            else:
                s = W('move_slide_nohow', lang, t0=_fmt(t0), who=who, to=to_s if lang == 'en' else to, still=still)
            s = s.replace(', .', '.').replace('，。', '。')
        elif how_c:
            if lang == 'en' and not verb:
                s = W('move_own', lang, t0=_fmt(t0), who=who, how=how_c, to=to_s)
            else:
                s = W('move', lang, t0=_fmt(t0), who=who, verb=verb, how=how_c, to=to_s if lang == 'en' else to)
            pred = ' '.join(x for x in (verb, how_c) if x)
            if lang == 'en' and float(mv.get('dist') or 0) < 0.6 and \
                    re.match(r'(?:sits|kneels|crouches|lies|rises|stands|gets up|leans|settles|sinks|drops|is)\b', pred):
                s = re.sub(r', stopping [^.]*\.$', '.', s)        # a posture change on the spot: nowhere to stop
        else:
            s = W('move_nohow', lang, t0=_fmt(t0), who=who, verb=verb, to=to)
        if not to:
            s = re.sub(r'[,，]\s*(?:stopping|停在)\s*[.。]$', '。' if lang == 'zh' else '.', s)
        try:
            pk = blk.move_settles(mv) if not mv.get('exit') else None
        except Exception:
            pk = None
        act = (G.BK.lib()['v403'].get('pose_arrive') or {}).get(pk or '') if pk and pk != 'stands' else None
        if act and _do_settles(sc, mv, do, b.who):
            act = None      # 2.3.0: `do` already says they sit down
        if act and plain:
            _lc_note(sc, 'blk', 'shot %d' % (b.i + 1))
            act = None      # 2.4.0: no posture at a second
        if act and _fall_pose(sc, blk, mv):
            fw = G.BK.lib()['v403'].get('pose_fall') or {}
            said = re.search(fw.get('fall_en') or '(?!)', how_c or '', re.I) or re.search(fw.get('fall_zh') or '(?!)', how_c or '')
            act = None if said else {lang: _fall_pose(sc, blk, mv)}     # 2.3.0: a fall the how already says is said once
            if said:
                s = s.replace(', stopping ', ' ').replace('，停在', '，倒在')      # a fall ends where it lands, never "stopping"
        if act:
            s = _end(s) + W('arrive_pose', lang, t=_fmt(float(mv.get('t1') or t0)), act=_end(act[lang]), pron=_subj(sc, mv['who']))
        if plain:
            if mv.get('enter'):
                s = re.sub(r'\s+to\s*\.$', '.', s) if lang == 'en' else s.replace('，走到。', '。')
            pmap[_sent(s, lang)] = _sent(_no_second(s, lang), lang)     # printed without its second, in its time order
        out.append(s)
    for tag in blk.tags:
        for k in blk.kf.get(tag, []):
            if k['kind'] != 'turn' or not (ts - 0.01 <= k['t0'] < te - 0.01) or tag not in sc.people:
                continue
            if plain:
                _lc_note(sc, 'blk', 'shot %d' % (b.i + 1))
                continue    # 2.4.0: no turn at a second (the acting's own `turn` prints as before)
            if _says_second(do, k['t0']) or (_near_second(do, k['t0'], k['t0']) and sc.label(tag) in do):
                continue
            try:
                fw = blk._face_words(tag, k['t0'] + 0.05)
            except Exception:
                fw = ''
            fw = re.sub(r'^(?:facing|faces|面向|朝向|朝着)\s*', '', (fw or '').strip())
            if re.search(r'场景|画面|\bthe place\b|\bof the frame\b|\bdegrees?\b|度', fw):
                fw = ''     # a facing in plan words only (the right of the place): the do and the frame carry it
            raw = k.get('raw') if isinstance(k.get('raw'), dict) else {}
            numeric = isinstance(raw.get('faces'), (int, float)) and not isinstance(raw.get('faces'), bool)
            if fw and numeric and not fw.startswith('@') and _gaze_named(sc, b, tag, do):
                fw = ''     # 2.2.0: a facing in degrees names no landmark against the look the acting gives
            if fw:
                out.append(W('turn_b', lang, t=_fmt(k['t0']), who=sc.label(tag), face=_end(fw)))
    return out


def _gaze_named(sc, b, tag, do):
    """the shot's words give this person a look: in `do` (their own clauses) or in the acting of the beat when they act."""
    rx = re.compile(r"\b(?:eyes?|looks?|looking|gaze|glances?|stares?|watch(?:es|ing)?)\b|目光|眼睛|看着|看向|盯着|望着", re.I)
    if any(rx.search(cl) for cl, _ in _mover_clauses(sc, {'who': tag}, do, sc.lang, b.who)):
        return True
    vb = (b.get('_w') or {}).get('vb') or {}
    if vb.get('actor', vb.get('who')) == tag:
        return any(rx.search(AC._t(vb.get(k), sc.lang) or '') for k in ('by', 'face', 'why'))
    return False


def start_items(sc, beats, do):
    """shot 1: where everyone the first shot's words do not name already stands."""
    blk = sc.blk
    if not blk:
        return ''
    items = []
    for tag in blk.tags:
        if tag not in sc.people:
            continue
        st = blk.at(tag, 0.0)
        if not st['present']:
            continue
        try:
            posed = blk.pose(tag, 0.0) not in (None, 'stands')
        except Exception:
            posed = False
        # 2.3.0: a person the first shot moves keeps their start (where they walk from, on their feet)
        moves_first = bool(beats) and any(m['who'] == tag and float(m['t0']) < float(beats[0].te) and not m.get('enter')
                                          for m in getattr(blk, 'moves', []) or [])
        if sc.label(tag) in (do or '') and not posed and not moves_first:
            continue
        it = blk.state_item(tag, 0.0)
        if it:
            items.append(_end(it))
    if not items:
        return ''
    return W('start', sc.lang, items=('；' if sc.lang == 'zh' else '; ').join(items))


def shot_text(sc, b, beats, q=frozenset()):
    lang = sc.lang
    w = b.get('_w') or {}
    form = (b.i + (1 if b.i and b.i % 3 == 0 else 0)) % 3
    head = framing(sc, b, form, q)
    do = _end(b.get('do_final') or sc.T(b.get('do')) or '')
    parts = []
    lens = CD.lens_sentence(sc, b)      # CineDance 1.2.0: the field-of-view block (never squeezed)
    if lens:
        parts.append(lens)
    local = sc.spec.get('quick') is True
    if b.get('light'):
        parts.append(_sent(b['light'], lang))
    if b.i == 0 and not (local and b.get('composition')):
        st = start_items(sc, beats, do)
        if st and not (_on(q, 'start') or _on(q, 'blocking')):
            parts.append(st)
        elif st:
            _cut(sc, 'blocking' if _on(q, 'blocking') else 'start', 'shot 1')
    cues = cue_items(sc, b, q)
    mdo = do
    if not frame_full(sc):
        # 2.4.0: a blocking move the acting of this shot already tells (its `lands`, `turn`, `leak`) is not said again
        sep_ = '；' if lang == 'zh' else '; '
        extra = [_end(x) for x in cues if x and not x.startswith(DUP_MARK)]
        if extra:
            mdo = sep_.join(([do] if do else []) + extra)
    timed = cues + _drop_stops(sc, b, move_items(sc, b, mdo), lang, q) + \
        [line_sentence(sc, b, ln) for ln in w.get('lines') or []]
    if local:
        # A standalone visible beat can be a hand, a shoulder, or a pause.
        # Classic cues only print face as a modifier of a close-up with a by.
        face = _end(sc.T(b.get('face')) or '')
        if face and face not in do and not any(face in x for x in timed):
            timed.append(face)
        for ln in b.get('say') or []:
            if ln.get('listen'):
                at, reaction = ln['listen']
                timed.append('%s秒，%s %s' % (_clock(sc, at), sc.label(ln['to']), reaction))
    dups = [x for x in timed if x and x.startswith(DUP_MARK)]
    timed = [_sent(x, lang) for x in timed if x and not x.startswith(DUP_MARK)]
    first_line = min([float(ln['a']) for ln in w.get('lines') or []] or [1e9])
    order = []
    for j, x in enumerate(timed):
        t = AC.act_time(x)
        order.append(((t if t is not None else first_line + 0.01), j, x))
    timed = [x for _, _, x in sorted(order)]
    if do:
        body = [_sent(x, lang) for x in G.interleave_do(do, timed, lang)] if timed else [_sent(do, lang)]
        # interleave_do keeps the do first unless a do event falls after a cue's second; the lines stay in time order
        if dups and len(body) == 1 and not timed:
            body = [_sent(x, lang) for x in re.split(r'(?<=[;；])\s*', _end(do)) if x.strip(' ;；')]
        parts += _merge_dups(body, dups, lang)
    else:
        parts += _merge_dups(timed, dups, lang)
    pmap = getattr(sc, '_w_plain_moves', None)
    if pmap:
        # 2.4.0: blocking acts in their time order, without their seconds; the order in words ("then", 然后; "at the
        # same time", 同时 for a second move at the same second as the move before it)
        prev_key = None
        for j, x in enumerate(list(parts)):
            if x not in pmap:
                prev_key = None
                continue
            txt = pmap[x]
            if j > 0:
                same = prev_key is not None and AC.act_time(prev_key) is not None and \
                    abs((AC.act_time(x) or 0.0) - AC.act_time(prev_key)) < 0.3
                txt = W('v240_order.same' if same else 'v240_order.then', lang, x=txt)
            parts[j] = txt
            prev_key = x
    if local and b.get('exchange'):
        # fight_build has already named the move and target. Keep its force and result once.
        contact = b.get('contact') or {}
        for k in ('cause', 'end'):
            phrase = _end(sc.T(contact.get(k)) or '')
            if phrase and phrase not in do:
                parts.append(_sent(phrase, lang))
    else:
        parts += [_sent(x, lang) for x in w.get('phys') or []]
        parts += [_sent(x, lang) for x in (w.get('pre') or []) + (w.get('post') or [])]
    busy = w.get('busy') or []
    if _on(q, 'busy') and len(busy) > 1:
        _cut(sc, 'busy', 'shot %d' % (b.i + 1))
        busy = busy[:1]
    parts += [_sent(x, lang) for x in busy]
    body_l = []
    for x in w.get('body') or []:
        m = re.search(r'@[A-Za-z0-9_]+', x)
        k = 'body:' + (m.group(0) if m else x[:20])
        if k in sc._w_far_seen and not (m and sc.one_armed(m.group(0))):
            continue        # a body note once; a missing limb in every shot that holds its owner
        sc._w_far_seen.add(k)
        body_l.append(x)
    far = []
    seen_far = sc.__dict__.setdefault('_w_far_seen', set())
    for x in w.get('far') or []:
        m = re.search(r'@[A-Za-z0-9_]+', x)
        k = m.group(0) if m else x[:20]
        if k in seen_far:
            continue
        seen_far.add(k)
        far.append(x)
    parts += [_sent(x, lang) for x in body_l + far]
    sfx = sc.T(b.get('sfx')) if b.get('sfx') else ''
    if sfx:
        parts.append(W('sfx', lang, sfx=_end(sfx)))
    if b.get('peak') and not local:
        parts.append(W('peak', lang))
    if local and b.get('cut_on'):
        parts.append(_sent(b['cut_on'], lang))
    if local and b.i == len(beats) - 1:
        end_at = sc.spec.get('end_at', sc.dur)
        parts.append(_sent(('%s秒，' % _clock(sc, end_at) if end_at < sc.dur else '') + sc.T(sc.spec['end']), lang))
    elif w.get('end'):
        parts.append(W('last', lang, end=_end(w['end'])))
    body = _join(parts, lang)
    return head + ('' if lang == 'zh' else ' ') + body


# ---------------------------------------------------------------- the closing line

def closing(sc, beats, q=frozenset()):
    lang = sc.lang
    cuts = [b.ts for b in beats[1:]]
    sep = '、' if lang == 'zh' else ', '
    cw = W('cuts', lang, list=sep.join(_clock(sc, x) for x in cuts)) if cuts else W('cuts_one', lang)
    bed = ''
    try:
        bed = _end(G.place_ambience(sc) or '')
    except Exception:
        bed = ''
    bed = bed or _end(sc.T(sc.place.get('sound'))) or W('bed_default', lang)
    card = sc.place.get('card')
    reg = (lib()['regimes'].get(sc.regime) or lib()['regimes']['handheld'])[lang]
    if poetic(sc):
        reg = W('poetic.regime', lang)      # 2.3.0: the poetic handheld camera, all through
    L = G.lib()
    if sc.regime == 'handheld' and 'fight' in (getattr(sc, 'doses', None) or []):
        reg = _end(G.T(G.stunt_pick(sc, 'dose', L['doses']['fight']), lang))     # the fight camera (the stunt one on request)
    music = ''
    A = L['audio']['played']
    on, lst = G.played_music(sc, beats, lang)
    if on:
        music = G.fill(A[lang] if lang in A else A['en'], list=G.fill(A['list_' + lang], list=lst) if lst else '')
    else:
        on, lst = G.recorded_music(sc, beats, lang)
        if on:
            music = G.fill(G.T(A['recorded'], lang), list=G.fill(A['list_' + lang], list=lst) if lst else '')
    key = 'close_music' if music else 'close'
    changes = any(G.costume_off(sc, p, sc.T(sc.P(p).get('costume'))) for p in sc.cast if p in sc.people) \
        if hasattr(G, 'costume_off') else False
    lock = W('lightlock', lang, card=card) if card else ''
    if lock and _on(q, 'lightlock') and card in (light_words(sc) or ''):
        _cut(sc, 'lightlock')
        lock = ''       # the story's light line and the card's picture row already name it
    txt = W(key, lang, aspect=sc.aspect, dur=_fmt(sc.dur), n=len(beats), cuts=cw, regime=reg, bed=bed, music=_end(music),
            lightlock=lock, change=W('costume_change', lang) if changes else '')
    phys = physics_words(sc, beats)
    if sc.spec.get('quick') is True:
        lock = sc.T(sc.spec.get('continuity')) or ''
        sound = '全程静音' if sc.spec.get('silent') else sc.T(sc.spec.get('sound'))
        base = '%s，%s秒，%d个镜头，%s' % (sc.aspect, _clock(sc, sc.dur), len(beats), cw)
        return _join([_sent(x, lang) for x in (base, lock, sound) if x], lang)
    # 2.0.2: the subtitle line is positive ("the lines live only in the sound"); a wordless clip keeps the clean frame only
    subs = W('nosubs', lang)
    if not any((b.get('_w') or {}).get('lines') for b in beats):
        txt = txt.replace(subs, W('nosubs_wordless', lang))
        subs = W('nosubs_wordless', lang)
    return txt.replace(subs, (phys + ('' if lang == 'zh' else ' ') if phys else '') + subs)


def physics_words(sc, beats):
    """the physics the action needs (a grip, a struggle, blows and their law, a run, a float, animals, a prop's weight,
    the cold), from the engine's own physics lines; the everyday base line and the walk line stay out."""
    lang = sc.lang
    try:
        txt = G.physics_block(sc, beats)
    except Exception:
        return ''
    L = G.lib()
    for k in ('base', 'walk'):
        b = G.T(L['physics'].get(k), lang) if L['physics'].get(k) else ''
        if b:
            txt = txt.replace(b, '')
    PH = G.lib()['v40_auto']['physics']
    for k in ('base_nobody', 'base_float'):
        b = G.T(PH.get(k), lang) if PH.get(k) else ''
        if b:
            txt = txt.replace(b, '')
    return txt.strip()


# ---------------------------------------------------------------- the prompt

def compose(sc, attach, q=frozenset()):
    beats = sc.beats
    sc._w_far_seen = set()
    sc._w_cuts = {}
    sc._w_setups_seen = set()
    sc._w_plain_moves = {}
    sc._w_lc = {}
    CD.lens_reset(sc)
    lang = sc.lang
    blocks = [('STORY', story_paragraph(sc, beats, q)), ('PICTURES', references(sc, beats, attach, q))]
    lp = lines_part(sc, beats)
    if lp:
        blocks.append(('LINES', lp))
    shots = [shot_text(sc, b, beats, q) for b in beats]
    if _on(q, 'mech_repeat'):
        shots = _mech_dedupe(sc, shots, lang)
    blocks.append(('SHOTS', W('titles.shots', lang) + '\n' + '\n'.join(shots)))
    blocks.append(('CLOSE', closing(sc, beats, q)))
    return blocks


def finish(sc, blocks):
    """the engine's own text passes (tags, device words, Chinese spacing and grammar, English grammar)."""
    if sc.spec.get('quick') is True:
        # Preserve punctuation and quoted text through Chinese normalization.
        delivery = sc.spec.get('delivery') or {}
        exact = {'LINES'}
        if delivery.get('story_verbatim'):
            exact.add('STORY')
        # Protect literal controls and attachment tags from word/spacing repairs.
        keep = {s: s for s in list(delivery.get('keep', [])) + list(sc.spec.get('elements', []))}
        keep.update({p: sc.label(p) for p in sc.cast if sc.P(p).get('sheet')})
        working = [(k, v) for k, v in blocks if k not in exact]
        restore = {}
        if keep:
            mask = {word: '@CDLocked%d_' % i for i, word in enumerate(sorted(keep, key=len, reverse=True))}
            while any(token in s for token in mask.values() for _, s in working):
                mask = {k: v + '_' for k, v in mask.items()}
            restore = {token: keep[word] for word, token in mask.items()}
            pattern = re.compile('|'.join(re.escape(w) + (r'(?![\w-])' if w.startswith('@') else '') for w in mask), re.ASCII)
            working = [(k, pattern.sub(lambda m: mask[m.group()], v)) for k, v in working]
        clean = dict(G.finish_blocks(sc, working))
        for key in clean:
            for token, word in restore.items():
                clean[key] = clean[key].replace(token, word)
        return [(k, v if k in exact else clean[k]) for k, v in blocks if not (k == 'STORY' and delivery.get('omit_story'))]
    try:
        return G.finish_blocks(sc, blocks)
    except Exception:
        return blocks


def write(sc, attach):
    """(text, blocks): the five-part prompt at the first step of the squeeze ladder (SQUEEZE) that fits the budget.
    2.2.0: one step at a time, the engine's own repetition and decoration first, the acting and the life last and only
    shortened; what each step changed is kept for the CHECK F-SQUEEZE."""
    budget = CD.budget(sc, int(lib().get('budget', 2000)))     # CineDance 1.2.1: the window is not a hard 2000
    best = None
    tried = []
    keys = ladder_keys(sc)      # 2.4.0: the camera-last ladder (the 2.3.2 one with "plan")
    for n in range(len(keys) + 1):
        if n and best and not _step_can_cut(sc, keys[n - 1], best[4]):
            continue        # a step with nothing to cut in this prompt: the text would not change
        blocks = finish(sc, compose(sc, attach, squeeze_set(n, keys)))
        sb = CD.style_block(sc)     # CineDance 1.2.0: the style anchor first, verbatim (after the engine's text passes)
        if sb:
            blocks = [('STYLE', sb)] + blocks
        text = '\n\n'.join(t for k, t in blocks) + '\n'
        tok = G.est_tokens(text)
        tried.append((n, int(round(tok))))
        best = (text, blocks, n, tok, dict(sc._w_cuts))
        if budget is None or tok <= budget:
            break
    sc.writer_info = {'level': best[2], 'tokens': int(round(best[3])), 'budget': budget, 'tried': tried,
                      'full': tried[0][1], 'cuts': best[4]}
    for f in plain_findings(sc, best[0], best[1]):
        if f not in sc.checks:
            sc.checks.append(f)
    return best[0], best[1]


# ---------------------------------------------------------------- 2.4.0: the plain text checks

PLAIN_RX = {
    'frame': {
        'zh': r'画面[左右](?:三分之一|边|侧)|[左右]三分之一处|占住另一侧|虚在另一侧|(?:清楚|虚着)地?在画面[左右]',
        'en': r'\b(?:left|right) third\b|\bon the (?:left|right)(?: side)? of the frame\b|\b(?:sharp|soft) on the (?:left|right)\b'
              r'|\bfilling the other side\b|\bsoft on the other side\b'},
    'blk': {
        'zh': r'\d+(?:\.\d+)?秒(?:时)?[，,]?\s*@\w+\s*[^。；{}@]{0,24}?(?:停在|站定在|转身面向)',
        'en': r'\b[Aa]t \d+(?:\.\d+)?\s?s\b,?\s*@\w+[^.;{}@]{0,48}?\b(?:stops (?:at|by|in|on|beside|near|before)|stopping (?:at|by|in|on|beside|near)|'
              r'turns to face)\b'},
    'mech': {
        'zh': r'顺着力|跌撞|踩稳|重心|胯|肩膀转|双臂摆动|蹬出去|手臂拖在后面|靠摩擦停住',
        'en': r'(?i)\bwith the (?:force|blow)\b|\bstumble|\bplant(?:s|ed)? again\b|\bhips\b|\bshoulders turn\b|\barms pump\b|'
              r'\bpushes off\b|\barms trailing\b|\bstop on friction\b'},
    'sun': {
        'zh': r'逆光|日轮|星芒|镜头光斑|眩光|太阳(?:低低地)?(?:挂|在)画面|迎着(?:太阳|阳光)|对着太阳|阳光直射镜头|太阳的?光晕',
        'en': r'(?i)\bback-?lit\b|\bbacklight\w*|\bcontre-?jour\b|\blens flares?\b|\bsun ?(?:disc|disk|flare)\b|\bstarburst\b|'
              r'\b(?:into|against) the sun\b|\bsun (?:low |high )?in (?:the )?frame\b'},
}


def plain_findings(sc, text, blocks):
    """2.4.0 CHECKs on the written prompt (the lines masked), only without `frame_words: "full"`; the engine prints none
    of these by default, so each one comes from the spec's own words:
    F-FRAME3  a face third or a frame side ("on the left third", 画面左边);
    F-BLOCKSEC a person placed by a second ("at 6 s @x stops at the ladder", 6秒时 @x 停在…);
    F-MECH    the same body-mechanics clause in two shots, or in a shot and the closing line;
    F-SUN     a sun in frame or a backlit, against-the-sun look (逆光, lens flare)."""
    if frame_full(sc):
        return []
    lang = sc.lang
    out = []
    masked = re.sub(r'\{[^{}]*\}', ' ', text or '')
    adv = lib()['v240_check']
    for code, k in (('F-FRAME3', 'frame'), ('F-BLOCKSEC', 'blk'), ('F-SUN', 'sun')):
        m = re.search(PLAIN_RX[k][lang], masked)
        if m:
            out.append(('prompt', code, adv[k]['en'] % m.group(0)))
    shots = dict(blocks or []).get('SHOTS') or ''
    close = dict(blocks or []).get('CLOSE') or ''
    units = [ln for ln in shots.split('\n')[1:] if ln.strip()] + ([close] if close else [])
    seen = {}
    rxm = re.compile(PLAIN_RX['mech'][lang])
    for j, u in enumerate(units):
        u = re.sub(r'\{[^{}]*\}', ' ', u)
        for cl in re.split(r'[；。;：:]|\.(?:\s|$)', u):
            cl = cl.strip(' ，,')
            long_ = len(cl) >= 12 if lang == 'zh' else len(cl.split()) >= 7
            if long_ and rxm.search(cl):
                key = re.sub(r'@\w+', '@', cl)
                seen.setdefault(key, [])
                if j not in seen[key]:
                    seen[key].append(j)
    for key, js in seen.items():
        if len(js) > 1:
            where = ', '.join('the closing line' if j == len(units) - 1 and close else 'shot %d' % (j + 1) for j in js)
            out.append(('prompt', 'F-MECH', adv['mech']['en'] % (key[:60], where)))
            break
    return out


def _step_can_cut(sc, k, cuts_so_far):
    """False when step k surely changes nothing (a quick test that saves a compose); True when it may."""
    sp = sc.spec
    if k in ('inner', 'task_short'):
        return bool(sp.get('tasks'))
    if k in ('life_short', 'life_min'):
        return len([x for x in (sp.get('life') or []) if isinstance(x, dict)]) > 1
    if k == 'subtext':
        return bool(treatment(sc).get('subtext'))
    if k == 'rules':
        return bool(sp.get('tasks') or sp.get('plays') or sp.get('life'))
    return True


def squeeze_findings(sc):
    """CHECK F-SQUEEZE: the prompt was over the reading window and the writer tightened it; names every step that
    changed the text and where (shots, people, life lines). The acting and the life are named apart: they were
    shortened, never dropped whole."""
    wi = getattr(sc, 'writer_info', None) or {}
    cuts = wi.get('cuts') or {}
    if not cuts:
        return []
    lad = ladder(sc)
    keys = tuple(k for k, _, _ in lad)
    what = {k: (prot, words) for k, prot, words in lad}
    cam = [] if lad is SQUEEZE else \
        ['%s%s' % (what[k][1], '') for k in keys if k in cuts and k in CAMERA_STEPS]      # 2.4.0: named apart

    def where(xs, k=''):
        shots = [x[5:] for x in xs if re.fullmatch(r'shot \d+', x)]
        rest = [x for x in xs if not re.fullmatch(r'shot \d+', x)]
        out = []
        if shots:
            out.append(('shot ' if len(shots) == 1 else 'shots ') + ', '.join(shots))
        out += rest
        pre = 'dropped: ' if k in ('life_short', 'life_min') else ''
        return (' (%s%s)' % (pre, '; '.join(out))) if out else ''
    plain = ['%s%s' % (what[k][1], where(cuts[k], k)) for k in keys if k in cuts and not what[k][0]]
    prot = ['%s%s' % (what[k][1], where(cuts[k], k)) for k in keys if k in cuts and what[k][0]
            and not (cam and k in CAMERA_STEPS)]
    if cam:
        cam = ['%s%s' % (what[k][1], where(cuts[k], k)) for k in keys if k in cuts and k in CAMERA_STEPS]
    msg = 'the full prompt runs about %d est. tokens, over the %d the model reads closely; the writer tightened it to about ' \
          '%d: %s' % (wi.get('full', 0), wi.get('budget', 2000), wi.get('tokens', 0), '; '.join(plain) or 'nothing of its own')
    if prot:
        msg += '. The acting and the life were shortened, never dropped whole: %s. To keep them whole, split the clip into ' \
               'two generations (continues) or give fewer beats or shorter set-up words; else name it in the delivery ' \
               'note' % '; '.join(prot)
    else:
        msg += '. No story, acting or life word was cut: leave it'
    if cam:
        msg += '. The camera words were cut last, after everything else: %s. To keep them, split the clip into two ' \
               'generations (continues) or give fewer beats' % '; '.join(cam)
    return [('prompt', 'F-SQUEEZE', msg)]


# ---------------------------------------------------------------- checks of the written prompt

def _units_zh(text):
    t = re.sub(r'@[A-Za-z0-9_]+|\{[^{}]*\}|\d+(?:\.\d+)?\s*秒(?:时|的时候)?', ' ', text or '')
    han = re.findall(r'[一-鿿]+', t)
    out = []
    for run in han:
        out += [run[k:k + 2] for k in range(len(run) - 1)]
    return out


def _units_en(text):
    t = re.sub(r'@[A-Za-z0-9_]+|\{[^{}]*\}|\b\d+(?:\.\d+)?\s*s\b', ' ', text or '')
    stop = set(lib()['stop_en'])
    return [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", t) if w.lower() not in stop]


def _has_en(word, low):
    stem = word[:-1] if (len(word) > 4 and word.endswith('s')) else word
    return re.search(r'\b' + re.escape(stem), low) is not None


def intent_findings(sc, text):
    """CHECK F-INTENT: the user's story words are in the prompt: every beat's `do` (its key nouns and verbs), every
    line word for word, the ending image."""
    lang = sc.lang
    out = []
    raw = [x for x in (sc.spec.get('beats') or []) if isinstance(x, dict)]
    low = text.lower()

    def miss_of(v):
        tx = sc.T(v) if isinstance(v, (dict, str)) else ''
        if not tx:
            return None
        if lang == 'zh' and re.search(r'[一-鿿]', tx):
            for f, t in getattr(sc, 'zh_swaps', None) or ():
                tx = tx.replace(f, t)       # 2.0.2: the engine's own word swaps are not missing words
            u = _units_zh(tx)
            if not u:
                return None
            gone = [x for x in u if x not in text]
            return gone if len(gone) > 0.12 * len(u) else []
        u = _units_en(tx)
        gone = [x for x in dict.fromkeys(u) if not _has_en(x, low)]
        return gone
    for i, r in enumerate(raw):
        if sc.mode != 'scene' or not r.get('do') or (isinstance(r.get('do'), str) and r['do'] == 'brief'):
            continue
        gone = miss_of(r.get('do'))
        if gone:
            out.append(('beats[%d].do' % i, 'F-INTENT', 'beat %d: words of `do` are missing from the prompt (%s); the '
                        'writer prints `do` as written: an engine rewrite took them (see NOTES) or the beat was merged'
                        % (i + 1, ', '.join(gone[:8]))))
    for b in sc.beats:
        for ln in (b.get('_w') or {}).get('lines') or []:
            if '{%s}' % ln['line'] not in text:
                out.append(('shot %d' % (b.i + 1), 'F-INTENT', 'the line "%s" is not in the prompt word for word' % ln['line']))
    end = sc.spec.get('end')
    if end:
        gone = miss_of(end)
        if gone:
            out.append(('end', 'F-INTENT', 'the ending image is missing words (%s)' % ', '.join(gone[:8])))
    return out


def form_findings(sc, text, blocks):
    """CHECK F-FORM: the five parts are there, each line once in the lines part and once in its shot, no face
    centred unless asked, no old block labels."""
    out = []
    names = [k for k, _ in blocks]
    need = ['STORY', 'PICTURES', 'SHOTS', 'CLOSE'] + (['LINES'] if any((b.get('_w') or {}).get('lines') for b in sc.beats) else [])
    local = sc.spec.get('quick') is True
    if local and (sc.spec.get('delivery') or {}).get('omit_story'):
        need.remove('STORY')
    for k in need:
        if k not in names:
            out.append(('prompt', 'F-FORM', 'the part %s is missing' % k))
    same = {}
    for b in sc.beats:
        for ln in (b.get('_w') or {}).get('lines') or []:
            same[ln['line']] = same.get(ln['line'], 0) + 1
    for b in sc.beats:
        for ln in (b.get('_w') or {}).get('lines') or []:
            n = text.count('{%s}' % ln['line'])
            if local:
                if n != same[ln['line']] or dict(blocks).get('LINES', '').count('{%s}' % ln['line']) != n:
                    out.append(('shot %d' % (b.i + 1), 'F-FORM', 'expected the exact utterance in LINES only'))
            elif n != 2 * same[ln['line']]:
                out.append(('shot %d' % (b.i + 1), 'F-FORM', 'the line "%s" is printed %d times (once in the lines, once in its shot)'
                            % (ln['line'], n)))
    rx = re.compile(lib()['centre_rx'][sc.lang], re.I)
    if not any(b.centre for b in sc.beats):
        probe = re.sub(r'\{[^{}]*\}', ' ', text)
        m = rx.search(probe)
        if m:
            out.append(('prompt', 'F-FORM', 'a centre word ("%s") in a clip with no centred shot asked' % m.group(0)))
    old = re.search(r'(?m)^(?:WHERE EVERYONE IS|SHOT LIST|WHO PLAYS WHAT|LOCKS|FRAME —|VIEW —|CAMERA —|LIGHT —|SOUND —|ACTION —)', text)
    if old:
        out.append(('prompt', 'F-FORM', 'an old block label (%s) in the prompt' % old.group(0)))
    return out


def drawable_findings(sc, text):
    """CHECK L37 on the written prompt: a device, crew or production noun outside the lines and the @tags (a thing of the
    scene's own world, a pawn shop's cameras, passes)."""
    out = []
    try:
        LN = G.LN
        masked = re.sub(r'\{[^{}]*\}|@[A-Za-z0-9_]+', lambda m: ' ' * len(m.group(0)), text)
        dieg = {w.lower() for w in (G.diegetic_words(sc) or ())}
        seen = set()
        for key in ('L37_device', 'L37_prod'):
            for m in LN.rx(key, sc.lang).finditer(masked):
                w = m.group(0)
                if w.lower() in dieg or w.lower() in seen:
                    continue
                if w.lower().startswith('lens') and re.search(r'glasses|spectacles|goggles|eyewear|眼镜', masked[max(0, m.start() - 60):m.end() + 30], re.I):
                    continue
                if w.lower().startswith('crane') and G.LN.bird_crane(masked[max(0, m.start() - 30):m.start()], masked[m.end():m.end() + 30]):
                    continue        # 2.2.0: the gold crane inlay is a bird, never the film's crane
                seen.add(w.lower())
                out.append(('prompt', 'L37', 'a device, crew or production noun ("%s") in the prompt: the model draws it; write what the '
                            'frame shows instead (the spec field that holds it prints as written)' % w))
    except Exception:
        return out
    return out


def acting_findings(sc, text):
    """2.1.0 checks on the written prompt (the lines masked):
    F-LITERAL a literal face or a feeling label (eyes widen, gasps, shocked): write the stop, the task, the one channel;
    B-UNISON  people reacting together (every head turns, in unison): stagger them;
    F-LIFE    a crowded place with no `life` mini-scenes."""
    out = []
    masked = re.sub(r'\{[^{}]*\}', ' ', text)
    R = lib().get('acting_rx') or {}
    lg = 'zh' if sc.lang == 'zh' else 'en'
    for code, key, msg in (
            ('F-LITERAL', 'literal', 'a literal face or a feeling label ("%s"): write the stop instead: what the person was doing, '
             'where the hands stop, the one thing that moves (the eyes go to the sound), a beat, then the next decision; or '
             'give the person a task (`tasks`) that carries the feeling'),
            ('B-UNISON', 'unison', 'people react together ("%s"): stagger it: the nearest one stops first, the next a beat later, '
             'one keeps working; out of step, never mirrored')):
        rx = (R.get(key) or {}).get(lg)
        if not rx:
            continue
        hits = sorted({m.group(0) for m in re.finditer(rx, masked, re.I)})
        if hits:
            out.append(('prompt', code, msg % '", "'.join(hits[:4])))
    crowded = bool(sc.place.get('crowd')) or any(b.type == 'crowd' for b in sc.beats) or bool(sc.spec.get('extras')) \
        or bool(sc.spec.get('far'))
    if crowded and not sc.spec.get('life'):
        out.append(('life', 'F-LIFE', 'a peopled place with no `life`: give 2-4 background mini-scenes placed by distance '
                    '({"where": "near|mid|far|all|edge", "who": ..., "does": ...}), each with its own task, so the world runs on '
                    'its own around the scene'))
    return out + against_findings(sc)


# 2.3.1 CHECK F-AGAINST: the English acting prints a task's `against` in the slot "with {against} in the way", a slot
# for a noun phrase; a sentence there printed "with the sun is going down and the old man is worried in the way".
# A sentence: a form of be, have or do, a modal, a pronoun subject, or a verb that takes "to" / "-ing" after it.
AGAINST_CLAUSE_EN = re.compile(
    r"(?<![\w-])(?:is|are|was|were|isn't|aren't|wasn't|weren't|has|have|had|hasn't|haven't|(?<!the )does|doesn't|did|"
    r"didn't|don't|can't|cannot|could|couldn't|won't|would|wouldn't|must|should|shall)(?![\w-])"
    r"|^(?:he|she|they|it|i|we|you)(?:'[a-z]+)?\s+\w"
    r"|\b(?:want|need|trie|refuse|decide|seem|expect|mean|wish|hope|begin|start|plan)s\s+to\b"
    r"|\b(?:enjoy|keep|refuse|avoid|trie|begin|start|insist|love|hate|like)s\s+\w+ing\b", re.I)
# a relative clause belongs to its noun ("the brother who has never forgiven him", "the fear that he could lose her")
AGAINST_REL_EN = re.compile(r"\s(?:who|whom|whose|which|that)\s", re.I)


def against_findings(sc):
    """2.3.1 CHECK F-AGAINST, English builds: a task's `against` written as a sentence. The Chinese slot (可挡在中间的是…)
    takes both forms."""
    if sc.lang == 'zh':
        return []
    tasks = sc.spec.get('tasks') if isinstance(sc.spec.get('tasks'), dict) else {}
    bad = []
    for p, t in tasks.items():
        ag = _end(_tx(t.get('against'), sc)) if isinstance(t, dict) else ''
        if ag and AGAINST_CLAUSE_EN.search(AGAINST_REL_EN.split(ag, 1)[0]):
            bad.append('%s "%s"' % (p, ag))
    if not bad:
        return []
    return [('tasks', 'F-AGAINST', '`against` prints as "with … in the way", so it is the thing in the way as a noun phrase '
             '("the setting sun and the old man\'s worry"), never a sentence; rewrite: %s' % '; '.join(bad))]


def budget_findings(sc):
    wi = getattr(sc, 'writer_info', None) or {}
    bud = wi.get('budget')
    if wi and bud is not None and wi.get('tokens', 0) > bud:
        return [('prompt', 'F-BUDGET', 'the prompt is about %d est. tokens, over the %d the model reads closely, at the '
                 'tightest wording; split the clip into two generations (continues) or give fewer beats'
                 % (wi['tokens'], bud))]
    return []
