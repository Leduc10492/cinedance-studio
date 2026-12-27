#!/usr/bin/env python3
"""The acting module.

Who acts toward whom, the head texts WHO PLAYS WHAT and LINES, the per-shot acting cue that replaces the
`acting.types` templates, the SHOT LIST "plays:" row, the new house line and the advice checks F-TASK ... F-RELEASE.
Strings live in `lib_acting.json` (EN master + checked ZH). Standard library only; this module never imports g40.py
and never reads lib40.json. Everything is deterministic (no randomness, input order only).

-----------------------------------------------------------------------------------------------------------------
sc_view: the small dict the integrator builds from the engine's Scene (all keys optional unless marked *)
-----------------------------------------------------------------------------------------------------------------
Free text ("text") = a str or {"en": ..., "zh": ...}; a missing language falls back to the other one (as g40.T).

sc_view = {
  "people": {                      * every person, animal or group of the clip, in bible/reference order
    "@ines": {
      "name":    "Ines",           the bible name (used only to recognise a subject that is already written)
      "pronoun": "she",            he | she | they | it   (default: it for an animal, they otherwise)
      "kind":    "person",         person | animal | group  (default person)
      "want":    text,             spec top-level want[@ines]  (the scene objective)
      "hides":   text,             spec top-level hides[@ines]
      "plays":   text,             optional tactic label, printed as "plays it to @teo <label>:" ("with patience over hurt")
      "voice":   text,             bible voice
      "eyes":    text,             bible eyes (colour words only)
      "inert":   bool              dead / unconscious / switched off: no acting, no listening
    }, ...},
  "beats": [beat, ...],            * time order; one entry per SHOT (a g40 beat is a shot; split parts share `src`)
  "lines": [line, ...]             * ledger order (time order); every spoken line and every voice-over
}

beat = {
  "i":    0,                       * the shot index, 0-based (shot number = i + 1)
  "src":  0,                       the spec beat index this shot came from (split beats share it); default i
  "ts": 3.0, "te": 6.0,            * the shot window in seconds, after the engine's timing (shift map applied)
  "type": "confront",              the engine's beat type
  "who":  "@ines" | None,          * the WRITER's who, before any g40 fallback (None when the spec gives none)
  "with": "@teo" | None,           the WRITER's with, before any g40 fallback
  "to":   "@teo" | None,           §4.1: the person the beat is played toward
  "wants", "against", "by", "why", "lands", "face", "feel", "do", "how": text | None
                                   by   = one act aimed at `to`, with its second ("at 5s slaps the ticket flat ...")
                                   face = one face channel the writer gives ("the jaw sets"); optional
                                   how  = the beat's own delivery (the engine's line form uses `delivery `)
  "leak":  text | {"who": "@teo", "en": ..., "zh": ...} | {"who": "@teo", "text": text}
                                   the timed tell of a hidden feeling; a plain text belongs to the actor
  "turn":  {"t": 16, "cause": text, "by": text},   the second the tactic changes
  "listens": {"who": "@teo", "wants": text, "by": text},   the listener's task during a partner's line
  "peak":  bool,                   this beat's `by` is the big act
  "in_frame": ["@ines", "@teo"]    optional: who the shot's frame holds (only F-LISTEN-frame reads it)
}

line = {
  "n": 1,                          * ledger number, 1-based
  "beat": 1,                       the beat index `i` that holds the line (default: the beat whose window holds `a`)
  "shot": 2,                       * the 1-based shot number that holds it
  "shots": [7, 8],                 voice-over only: every shot it plays over
  "who": "@ines" | None,           * the line's own speaker (None: the beat's actor speaks it, else a QUESTION)
  "words": "You sold my mother's ring.",   * the spoken words, never translated
  "a": 3.0, "b": 5.0,              * the line window in seconds
  "vo": False,                     voice-over: no listener, no "says", every mouth on screen closed
  "to": "@teo" | None,             optional addressee given by the writer
  "how": text | None,              the writer's own delivery (line how, else beat how)
  "how_default": text | None,      the engine's type default delivery (lib40 delivery.<type>), never used on a peak
  "lang": text | None              the spoken language, e.g. {"en": "English", "zh": "英语"} (a bare English
                                   name is mapped to Chinese from words.languages_zh)
}

resolve_roles adds to every beat: actor, target, target_src, to_absent, listeners, speakers, present, acting_type,
retyped, pron, kinds, names, inert, dup, notes; and to every line: speaker, addressee.
-----------------------------------------------------------------------------------------------------------------

API:
  resolve_roles(beats, people, present_fn, lines, notes=None) -> None
  who_plays_what(sc_view, lang) -> str           WHO PLAYS WHAT body (no header)
  lines_ledger(sc_view, lang) -> str             LINES body (no header)
  shot_cue(beat, shot_people_in_frame, size, lang) -> list[str]
  row_plays(beat, lang) -> str                   "plays: @a → @b: <by> (<why>)" [+ " · turn at t s: ..." + " · it shows at t s: ..."]
  house_line(lang) -> str
  checks(spec, beats, lang, people=None) -> list[dict]
Helpers: delivery, turn_events, first_turn, held_tear, smile_words, forbidden, channel_of, act_time,
mouth_lock.
"""
import copy
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
_L = None
RX = {}


# ---------------------------------------------------------------- library

def lib():
    global _L
    if _L is None:
        with open(os.path.join(HERE, 'lib_acting.json'), encoding='utf-8') as f:
            _L = json.load(f)
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import lib_overlay
        lib_overlay.apply(_L, 'lib_acting')      # the words overlay (lib_w402.json)
        _compile(_L)
    return _L


def _compile(L):
    for k, v in L['rx'].items():
        if k in ('status', 'evidence'):
            continue
        fl = re.I if (k.endswith('_en') and k != 'first_en') else 0
        if isinstance(v, str):
            RX[k] = re.compile(v, fl)
        elif isinstance(v, list):
            RX[k] = [re.compile(p, fl) for p in v]
        elif isinstance(v, dict):
            RX[k] = {c: re.compile(p, fl) for c, p in v.items()}
    RX['ph'] = re.compile(r'\{(\w+)\}')
    RX['han'] = re.compile(r'[一-鿿]')
    RX['zh_sp1'] = re.compile(r'(?<=[^\s\(\[（“"{@])(@[A-Za-z0-9_]+)')
    RX['zh_sp2'] = re.compile(r'(@[A-Za-z0-9_]+)(?=[^\sA-Za-z0-9_\)\]）”"}])')
    RX['word'] = re.compile(r"[A-Za-z@][\w'@-]*")


def S(path, lang):
    """The string at a dotted lib path in lang."""
    node = lib()
    for k in path.split('.'):
        node = node[k]
    return node[lang] if isinstance(node, dict) and lang in node else node


def fill(tpl, **kw):
    """One pass over {name} placeholders; values are never re-scanned (as g40.fill)."""
    return RX['ph'].sub(lambda m: str(kw[m.group(1)]) if m.group(1) in kw else m.group(0), tpl)


def _t(x, lang):
    if isinstance(x, dict):
        v = x.get(lang) or x.get('zh' if lang == 'en' else 'en') or x.get('text') or ''
        return v if isinstance(v, str) else ''
    if isinstance(x, str):
        return x
    return '' if x is None else str(x)


def _both(x):
    """(en, zh) readings of a free-text field for the detectors."""
    if not RX:
        lib()
    if isinstance(x, dict):
        en = x.get('en') or x.get('text') or ''
        zh = x.get('zh') or ''
        return (en if isinstance(en, str) else ''), (zh if isinstance(zh, str) else '')
    s = _t(x, 'en')
    return (s, '') if not RX['han'].search(s) else ('', s)


def fmt_t(x):
    """A time as a whole number when it is one, else one decimal (as g40.fmt_t)."""
    x = float(x)
    return str(int(round(x))) if abs(x - round(x)) < 1e-6 else ('%.1f' % x)


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _end(s):
    return re.sub(r'[\s.。;；,，:：]+$', '', (s or '').strip())


def _paren(s):
    s = _end(s)
    if s.startswith('(') and s.endswith(')') or s.startswith('（') and s.endswith('）'):
        s = s[1:-1].strip()
    return s


def _cap(s):
    return s[0].upper() + s[1:] if s and 'a' <= s[0] <= 'z' else s


def _zh_space(t):
    if not RX:
        lib()
    t = RX['zh_sp1'].sub(r' \1', t)
    return RX['zh_sp2'].sub(r'\1 ', t)


def _fin(s, lang):
    """A finished sentence in the build language."""
    s = s.strip()
    if lang == 'zh':
        return _zh_space(s)
    return _cap(s)


def house_line(lang):
    """the CAST / WHO PLAYS WHAT house line (no eye light, no breath, no "subtext" label)."""
    return S('house', lang)


def mouth_lock(lang):
    """the one LOCK that replaces the per-shot listener line (use one source: this or lib40 locks.mouths)."""
    return S('lock_mouths', lang)


# ---------------------------------------------------------------- pronouns and acts

def _pron_key(P):
    pr = (P or {}).get('pronoun')
    if pr in ('he', 'she', 'they', 'it'):
        return pr
    return 'it' if (P or {}).get('kind') == 'animal' else 'they'


def _pw(key, kind, lang):
    """A pronoun word: kind subj | pos | obj; ZH has one form."""
    w = lib()['words']['pron'].get(key or 'they') or lib()['words']['pron']['they']
    return w['zh'] if lang == 'zh' else w[kind]


def act_time(text):
    """The first second a text names ("at 5s", "5 s", "5秒"), or None."""
    s = text or ''
    if not RX:
        lib()
    m = RX['time_zh'].search(s) if RX['han'].search(s) else None
    if not m:
        m = RX['time_en'].search(s)
    return float(m.group(1)) if m else None


SUBJ_LEAD = re.compile(r'^\s*(?:(?:at\s+)?\d+(?:\.\d+)?\s*(?:s\b|秒时?|秒)\s*,?\s*)?')
PLACE_SUBJ_EN = re.compile(r'(?i)(?:at|in|on|by|near|behind|beside|across|outside|inside|from|under|over|around|round|along|'
                           r'past|out on|up on)\b[^;:@]{0,60}?(@\w+)')
PLACE_SUBJ_ZH = re.compile(r'[^，。；@]{1,14}[，,]\s*(@\w+)')
THING_SUBJ_EN = re.compile(r'(?i)(?:the|a|an|its|this|that|one of)\b')


def act_subject(text, actor):
    """2.3.0: the grammatical subject of an act's words: the @tag it opens on ("@jawid's eyes follow ..."), the person
    after a place phrase ("at the edge of the circle @zalmai's hands drop", "土圈边上，@zalmai 的双手垂了下来"), else the
    actor when it opens on a pronoun or a verb ("he turns the bird", "轻轻转了转鸽子"); None for a thing ("the door bangs").
    One answer for the cue's subject and for each person's paragraph."""
    t = SUBJ_LEAD.sub('', _end(text or ''), count=1)
    if not t:
        return None
    m = re.match(r'(@\w+)', t)
    if m:
        return m.group(1)
    zh = bool(re.search(r'[\u4e00-\u9fff]', t))
    m = (PLACE_SUBJ_ZH if zh else PLACE_SUBJ_EN).match(t)
    if m:
        return m.group(1)
    if not zh and THING_SUBJ_EN.match(t):
        return None
    return actor


def _act(text, lang, subj, force_t=None, names=(), head=True):
    """A writer's act as a clause in the build language: the leading second first ("at 5 s" / "5秒时"), then a
    subject when the act starts on its verb ("slaps ..." -> "she slaps ..."). Returns (clause, second or None).
    force_t replaces any leading second (a turn's timed `t`); head=False drops the leading second (rows that label it).
    2.2.0: an empty subj adds no subject (a reaction that opens on its cue, "at 6 s the door bangs: @teo's fork stops")."""
    s = _end(text)
    if not s:
        return '', force_t
    if lang == 'zh':
        m = RX['lead_time_zh'].match(s)
        rest = s[m.end():] if m else s
        tl = float(m.group(1)) if m else None
        # an act written only in English stays as written in a Chinese build (no "他he ...")
        if subj and rest and re.search(r'[\u4e00-\u9fff]', rest) and not (RX['subj_zh'].match(rest) or any(n and rest.startswith(n) for n in names)
                                                                  or RX['own_subject_zh'].search(rest)
                                                                  or PLACE_SUBJ_ZH.match(rest)):
            # 2.3.0: a place phrase and then another person as the subject ("土圈边上，@zalmai 的双手垂了下来") keeps it
            # an act that opens on a place phrase (在桌沿下面，…), a thing (船尾又一沉) or its own
            # possessed subject keeps it; never "她船尾又一沉" or "他在桌沿下面，他的拇指"
            rest = subj + ('的' if RX['body_zh'].match(rest) else '') + rest
        tt = force_t if force_t is not None else tl
        lead = fill(S('words.at', 'zh'), t=fmt_t(tt)) if (tt is not None and head and (m or force_t is not None)) else ''
        t_out = tt if tt is not None else act_time(s)
        return lead + rest, t_out
    s = RX['at_norm_en'].sub(lambda m: 'at %s s' % m.group(1), s)
    m = RX['lead_time_en'].match(s)
    rest = s[m.end():] if m else s
    tl = float(m.group(1)) if m else None
    if rest and subj:
        first = rest.split()[0].strip(',;:')
        # a name's possessive opens a subject too ("Ilse's hands close over the ring", never "she ilse's
        # hands …", P06)
        first_n = re.sub(r"['\u2019]s$", '', first)
        # a capitalised possessive is a subject of its own ("Tom's eyes go to the door", never "she tom's eyes")
        own_poss = first_n != first and first[:1].isupper()
        place_subj = PLACE_SUBJ_EN.match(rest)     # 2.3.0: "at the edge of the circle @zalmai's hands" (act_subject reads the same)
        if not (RX['subj_en'].match(rest) or rest.startswith('@') or first in names or first_n in names or own_poss or place_subj):
            if rest[:1].isupper() and not rest.startswith('I '):
                rest = rest[0].lower() + rest[1:]
            rest = subj + ' ' + rest
    tt = force_t if force_t is not None else tl
    lead = fill(S('words.at', 'en'), t=fmt_t(tt)) if (tt is not None and head and (m or force_t is not None)) else ''
    t_out = tt if tt is not None else act_time(s)
    return ((lead + ' ' + rest) if lead else rest).strip(), t_out


def _in_win(t, b, before=0.5, after=0.25):
    ts, te = _num(b.get('ts')), _num(b.get('te'))
    if t is None or ts is None or te is None:
        return True
    return ts - before <= t <= te + after


def _leak_of(b):
    """(owner, text-field) of the beat's leak, or (None, None)."""
    lk = b.get('leak')
    if not lk:
        return None, None
    actor = b.get('actor', b.get('who'))
    if isinstance(lk, dict) and lk.get('who'):
        txt = lk.get('text') if lk.get('text') else {k: v for k, v in lk.items() if k in ('en', 'zh')}
        return lk['who'], txt
    return actor, lk


def _gaze(b):
    """True when the writer already names the actor's gaze: in do, by, face, why, the beat's how, the turn's by, the
    actor's own leak, or the delivery of the actor's own line ("asks it to the bread")."""
    actor = b.get('actor', b.get('who'))
    vals = [b.get(k) for k in ('do', 'by', 'face', 'why', 'how')]
    tn = b.get('turn')
    if isinstance(tn, dict):
        vals.append(tn.get('by'))
    lk = b.get('leak')
    if isinstance(lk, dict) and lk.get('who'):
        if lk.get('who') == actor:
            vals.append(lk.get('text') or {k: v for k, v in lk.items() if k in ('en', 'zh')})
    elif lk:
        vals.append(lk)
    vals += [h for sp, h in (b.get('line_hows') or []) if h and (sp == actor or not sp)]
    for v in vals:
        en, zh = _both(v)
        if (en and RX['gaze_en'].search(en)) or (zh and RX['gaze_zh'].search(zh)):
            return True
    return False


def _content(text):
    stop = {'the', 'and', 'with', 'from', 'into', 'onto', 'that', 'this', 'then', 'his', 'her', 'their', 'its',
            'him', 'she', 'they', 'over', 'under', 'back', 'once', 'flat', 'half', 'just', 'still', 'only'}
    return [w.lower() for w in RX['word'].findall(text) if len(w) >= 4 and w.lower() not in stop and not w.startswith('@')]


def _drop_names(text, names):
    """text without the people's names and @tags (they differ between `do` and an act for the same person:
    "Elena" / "her", "Tomas" / "@tomas")."""
    for n in sorted((x for x in names or () if x), key=len, reverse=True):
        text = re.sub(r"\b" + re.escape(n) + r"(?:'s)?\b", ' ', text) if re.match(r'[A-Za-z]', n) else text.replace(n, ' ')
    return re.sub(r'@[A-Za-z0-9_]+(?:\s*\'s)?|the_[a-z0-9_]+', ' ', text)


def _overlap(by, do, names=()):
    """Share of the act's content words (EN) or character pairs (ZH) already in `do`. 4.0.2: a short act
    (one or two content words, fewer than four character pairs) counts as written in `do` when all of it is there
    ("takes off her coat" in "takes off her camel coat")."""
    ben, bzh = _both(by)
    den, dzh = _both(do)
    if names:
        ben, den = _drop_names(ben, names), _drop_names(den, names)
        bzh, dzh = _drop_names(bzh, names), _drop_names(dzh, names)
    if ben and den:
        cw = _content(re.sub(r'\b\d+(?:\.\d+)?\s*s\b', '', ben))
        dw = set(_content(den))
        if len(cw) >= 3:
            return sum(1 for w in cw if w in dw) / float(len(cw))
        if cw and all(w in dw for w in cw):
            return 1.0
    if bzh and dzh:
        han = ''.join(RX['han'].findall(re.sub(r'\d+(?:\.\d+)?\s*秒(?:时|的时候)?', '', bzh)))
        pairs = [han[k:k + 2] for k in range(len(han) - 1)]
        if len(pairs) >= 4:
            return sum(1 for p in pairs if p in dzh) / float(len(pairs))
        if pairs and all(p in dzh for p in pairs):
            return 1.0
    return 0.0


DUP = 0.7     # the share of an act already in `do` at which the cue does not write it again

# 2.3.1: the share of shared words alone called an act a repeat when `do` named the same things in its other clauses
# (the bird, the lane, the open hands) and never wrote the act's verb: "at 12.2s tosses the white pigeon up over the
# lane toward @aziz's open hands" was dropped as a repeat (A-DUP) and no shot showed the toss. An act is a repeat only
# when `do` also writes its head (_act_lead).
_LEAD_POSS_EN = re.compile(r"(?:@[A-Za-z0-9_]+|[A-Z][a-z]+)\s*'s\s")
_LEAD_DETS = set('the a an his her their its one both my your our each every two three this that these those some all'.split())
_LEAD_PRON = set('he she they it i we you'.split())
_LEAD_PASS = set('''with without in on at from over under across behind beside through after before into onto by for to of then
and now still just again also first even almost once'''.split())
# the words that stand before the noun of an act's own subject ("her open fingers", "his left hand", "the white pigeon")
_LEAD_MOD = set('''own open free right left bare empty other whole big small little long short old young cold warm wet dry
heavy thick thin white black grey gray red blue green brown pale dark great tiny huge broad strong weak last next same new
tired worn loose tight flat hard soft sharp single lower upper inner outer front'''.split())
_LEAD_Y_NOUNS = set('body belly lady baby boy guy puppy kitty granny nanny deputy army party family city'.split())


def _stem(w):
    """a rough English stem, the same for every form of a verb: closes, close, closing -> clos; presses, press -> press;
    carries, carried, carry -> carry; stopping, stops -> stop."""
    w = w.lower()
    if len(w) > 4 and w.endswith(('ies', 'ied')):
        return w[:-3] + 'y'
    for suf in ('ing', 'ed', 'es', 's'):
        if w.endswith(suf) and not (suf == 's' and w.endswith('ss')) and len(w) - len(suf) >= 3:
            w = w[:-len(suf)]
            if suf in ('ing', 'ed') and len(w) > 3 and w[-1] == w[-2] and w[-1] not in 'lsz':
                w = w[:-1]
            break
    return w[:-1] if len(w) > 3 and w.endswith('e') else w


def _lead_mod(w):
    """a word before the noun of a subject: a listed modifier, a possessive ("man's"), a compound ("flour-white") or an
    -ed, -ing, -y, -ish, -ful, -ous, -less form ("clenched", "shaking", "floury"; not "body", "lady")."""
    return (w in _LEAD_MOD or w.endswith("'s") or '-' in w or bool(re.search(r'(?:ed|ing|ish|ful|ous|less)$', w))
            or (len(w) > 3 and w.endswith('y') and w not in _LEAD_Y_NOUNS))


def _act_lead(by, names=()):
    """2.3.1: the verb of an act in English, the word `do` must write for the act to be a repeat; '' when none is found.
    "at 12.2s tosses the white pigeon ..." -> tosses; an act on its own subject, the word after that subject: "at 2s her
    hands slow on the dough" -> slow, "his fist sets the keys down" -> sets, "her floury hands come off" -> come,
    "@rustam's hands toss ..." -> toss; "with both hands tosses ..." -> tosses. Adverbs ("slowly") are passed over, and a
    first clause with no verb ("at 5s, with a nod, agrees") gives way to the next."""
    ben = _both(by)[0]
    if not ben:
        return ''
    body = re.sub(r'^\s*(?:at\s+)?\d+(?:\.\d+)?\s*s\b[\s,]*', '', ben.strip(), flags=re.I)
    poss = bool(_LEAD_POSS_EN.match(body))
    body = _drop_names(body, names).strip()
    for k, clause in enumerate(x for x in re.split(r'[,;:]', body) if x.strip()):
        toks = [w.lower() for w in RX['word'].findall(clause) if not w.startswith('@')]
        i, n = 0, len(toks)
        while i < n and (toks[i] in _LEAD_PASS or toks[i].endswith('ly')) and toks[i] not in _LEAD_DETS:
            i += 1
        if i < n and toks[i] in _LEAD_PRON:
            i += 1          # "he tosses": the verb follows
        elif i < n and (toks[i] in _LEAD_DETS or (poss and k == 0)):
            # an act on its own subject: past the article, the modifiers and the noun
            while i < n and toks[i] in _LEAD_DETS:
                i += 1
            while i + 1 < n and _lead_mod(toks[i]):
                i += 1
            i += 1
        while i < n and (toks[i].endswith('ly') or toks[i] in _LEAD_PASS):
            i += 1
        if i < n:
            return toks[i]
    return ''


def _writes_act(by, do, names=()):
    """2.3.1: False when `do` lacks the act's verb (_act_lead): such an act is a new act, however many of its things `do`
    names, and it prints. True when the verb is there (in any form), or when no English verb is found (the overlap alone
    decides, as before)."""
    verb = _act_lead(by, names)
    den = _both(do)[0]
    if not verb or not den:
        return True
    return _stem(verb) in {_stem(w) for w in RX['word'].findall(_drop_names(den, names).lower())}


def _dup_of(item, b):
    """True when a timed item (turn, leak, lands) repeats an act the shot's own `do` already
    writes; the act is then printed once, in do, at do's second. 2.3.2: as for `by` since 2.3.1, only when `do` also
    writes the act's verb (_writes_act): an act whose things `do` names in other clauses is a new act and prints."""
    names = b.get('names') or ()
    return bool(b.get('do')) and _overlap(item, b.get('do'), names) >= DUP and _writes_act(item, b.get('do'), names)


def _residue(text, b, lang):
    """an act whose first clauses `do` already writes ("at 17 s she throws him the towel and benches
    him" after do's "at 17s she throws him the towel"): the leading second and the clauses do does not write ("at 17 s
    benches him"); None when no clause is in do; '' when every clause is."""
    do = b.get('do')
    if not text or not do:
        return None
    m = RX['lead_time_' + lang].match(text)
    head, body = (text[:m.end()], text[m.end():]) if m else ('', text)
    if lang == 'zh':
        parts = [x for x in re.split(r'[，；]', body) if x.strip()]
    else:
        parts = [x for x in re.split(r',\s+|;\s+|\s+and\s+(?=[a-z])|\s+then\s+(?=[a-z])', body) if x.strip()]
    if len(parts) < 2:
        return None
    keep = [x for x in parts if _overlap(x, do, b.get('names') or ()) < DUP or
            (lang == 'en' and not _writes_act(head + x, do, b.get('names') or ()))]     # 2.3.2: do lacks its verb
    if len(keep) == len(parts):
        return None
    if not keep:
        return ''
    # a kept clause must stand alone as an act: a verb ("benches him", "keeps his eyes on her"), or a subject and its verb;
    # a modifier ("not to the road", 而不是对着他) leaves the act whole
    for x in keep:
        x = x.strip()
        if lang == 'zh':
            if re.match(r'(?:而|不是|并不|但|只是|因为|好像|像|对着|朝着|向着|往|直到|一直到)', x):
                return None
        elif not (re.match(r'(?:[a-z]+(?:s|es)|is|has|does|goes)\b', x) and not re.match(r'(?:his|hers|its|this|less|unless|as|was|ss)\b', x)) \
                and not re.match(r"(?:he|she|they|it|@\w+(?:'s)?)\s+[a-z]+", x):
            return None
    return (head + ('，' if lang == 'zh' else ', ').join(x.strip() for x in keep)).strip()


def channel_of(text):
    """The listener channel a text uses (eyes, touch, hands_stop, breath, weight, chin): the earliest match wins."""
    lib()
    en, zh = _both(text)
    best = None
    for src, key in ((en, 'channel_en'), (zh, 'channel_zh')):
        if not src:
            continue
        for ch in lib()['channels']['order']:
            m = RX[key][ch].search(src)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), ch)
        if best:
            return best[1]
    return None


def smile_words(text):
    """Every smile, grin, laugh or smirk word in a text (EN and ZH)."""
    lib()
    s = text if isinstance(text, str) else ' '.join(_both(text))
    return [m.group(0) for m in RX['smile_en'].finditer(s)] + [m.group(0) for m in RX['smile_zh'].finditer(s)]


def smile_only(text):
    """2.3.2 (21.11, the higgsfield-acting-director-skill rule): the smile words, which render as grins in any field
    (smile, grin, smirk, mugging; 微笑, 笑容, 咧嘴, 笑意 …); a laugh word is not one of them."""
    lib()
    s = text if isinstance(text, str) else ' '.join(x for x in _both(text) if x)
    return [m.group(0) for m in RX['smile_word_en'].finditer(s or '')] + \
        [m.group(0) for m in RX['smile_word_zh'].finditer(s or '')]


def laugh_only(text):
    """2.3.2 (21.11): the laugh words (laugh, chuckle, giggle; 笑 outside a smile word), allowed only in the laugh beat."""
    lib()
    s = text if isinstance(text, str) else ' '.join(x for x in _both(text) if x)
    s = s or ''
    return [m.group(0) for m in RX['laugh_en'].finditer(s)] + \
        [m.group(0) for m in RX['laugh_zh'].finditer(RX['smile_word_zh'].sub(' ', s))]


def forbidden(text):
    """Eye-light, catchlight, visible-breath, teeth, hands-at-the-sides, last-look and wet-eye words in a text."""
    lib()
    s = text or ''
    return [m.group(0) for m in RX['forbidden_en'].finditer(s)] + [m.group(0) for m in RX['forbidden_zh'].finditer(s)]


def held_act(lang, pron='they', t=None, target=None):
    """The timed act that plays a held-back tear: "at 18 s she presses the back of her wrist under one eye,
    once, and looks back at @teo"."""
    back = fill(S('held.back_to', lang), target=target) if target else S('held.back_none', lang)
    tpl = S('held.act_t' if t is not None else 'held.act', lang)
    act = fill(tpl, t=fmt_t(t) if t is not None else '', pron=_pw(pron, 'subj', lang), pos=_pw(pron, 'pos', lang), back=back)
    return _zh_space(act) if lang == 'zh' else act


def held_tear(text, lang, pron='they', t=None, target=None):
    """F-HELD replacement: a held-back or negated tear phrase becomes one timed act.
    Returns (new_text, found, act). The act alone is the suggestion for the writer."""
    lib()
    s = text or ''
    pats = RX['held_zh'] if lang == 'zh' else RX['held_en']
    m = None
    for rx in pats:
        m = rx.search(s)
        if m:
            break
    if not m:
        return s, False, ''
    act = held_act(lang, pron, t, target)
    # the subject just before the phrase belongs to the act ("she holds back tears" -> "at 18 s she presses ...")
    rx = r'(?:\b(?:he|she|they|it)\b|@\w+)\s*$' if lang != 'zh' else r'(?:他们|她们|他|她|它|@\w+\s*)$'
    ms = re.search(rx, s[:m.start()], re.I)
    if not ms and lang != 'zh':
        # "she fights tears she does not let fall": the verb that holds the tear back goes with it
        ms = re.search(r'(?:\b(?:he|she|they|it)\b|@\w+)\s+(?:\w+ly\s+)?(?:fights?|fighting|holds?|holding|blinks?|blinking|'
                       r'swallows?|swallowing|keeps?|keeping|chokes?|choking|forces?|forcing|pushes?|pushing|'
                       r'battles?|battling|struggles?\s+(?:with|against)|struggling\s+(?:with|against))(?:\s+(?:back|down))?\s*$',
                       s[:m.start()], re.I)
    a = ms.start() if ms else m.start()
    return s[:a] + act + s[m.end():], True, act


# ---------------------------------------------------------------- roles

def _note(kind, code, shot, fpath, msg_key, **kw):
    return {'kind': kind, 'code': code, 'shot': shot, 'field': fpath,
            'msg': fill(S('notes.' + msg_key, 'en'), shot=shot, **kw), 'msg_zh': fill(S('notes.' + msg_key, 'zh'), shot=shot, **kw)}


def _lines_of(beats, lines):
    """{beat i: [line, ...]} from the clip's lines (by `beat`, else by the window that holds the line's start)."""
    out = {}
    for ln in lines or []:
        bi = ln.get('beat')
        if bi is None:
            a = _num(ln.get('a'))
            for b in beats:
                if a is not None and _num(b.get('ts')) is not None and b['ts'] <= a < b['te']:
                    bi = b['i']
                    break
        out.setdefault(bi, []).append(ln)
    return out


def resolve_roles(beats, people, present_fn=None, lines=None, notes=None):
    """actor, target (+ target_src, to_absent), listeners, speakers, present, acting_type, pron,
    names, kinds, inert, dup, notes; per line: speaker, addressee. No cast-order fallback anywhere.
    present_fn -> the tags present at any time in [t0, t1] (Blocking.present); None = everyone.
    notes: an optional list that collects every NOTE and QUESTION (they are also in each beat's `notes`)."""
    L = lib()
    people = people or {}
    order = list(people)
    inert_all = {p for p, P in people.items() if (P or {}).get('inert')}
    kinds = {p: (P or {}).get('kind') or 'person' for p, P in people.items()}
    pron = {p: _pron_key(P) for p, P in people.items()}
    names = sorted({_t((P or {}).get('name'), lg) for P in people.values() for lg in ('en', 'zh')} - {''})
    by_beat = _lines_of(beats, lines)
    said = []      # (beat i, speaker) of every spoken (non-V.O.) line so far
    for idx, b in enumerate(beats):
        b.setdefault('i', idx)
        shot = b['i'] + 1
        src = b.get('src', b['i'])
        msgs = []
        lns = by_beat.get(b['i'], [])
        b['lines_in'] = lns
        if present_fn is not None and _num(b.get('ts')) is not None:
            got = set(present_fn(b['ts'], b['te']) or [])
            present = [p for p in order if p in got]
        else:
            present = list(order)
        inert = sorted(inert_all | set(b.get('inert') or []))
        live = [p for p in present if p not in inert]
        # 1. the actor: the beat's own who; the only speaker of the beat with a NOTE; the only person present; else a QUESTION
        actor = b.get('who')
        spk = list(dict.fromkeys(ln.get('who') for ln in lns if ln.get('who') and not ln.get('vo')))
        if not actor:
            if len(spk) == 1:
                actor = spk[0]
                msgs.append(_note('NOTE', 'A-WHO', shot, 'beats[%d].who' % src, 'n_actor_speaker', tag=actor))
            elif len(live) == 1:
                actor = live[0]
            elif len(live) >= 2:
                actor = None
                msgs.append(_note('QUESTION', 'A-WHO', shot, 'beats[%d].who' % src, 'q_who', n=len(live), list=', '.join(live)))
        # lines: the speaker is the line's own who, else the beat's actor, else a QUESTION
        for ln in lns:
            ln['speaker'] = ln.get('who') or actor
            if not ln['speaker']:
                msgs.append(_note('QUESTION', 'A-LINE', shot, 'beats[%d].say' % src, 'q_line', n=ln.get('n', '?'),
                                  words=_end(ln.get('words', ''))[:60]))
        speakers = list(dict.fromkeys(ln['speaker'] for ln in lns if ln['speaker'] and not ln.get('vo')))
        # 3. a listen beat whose actor speaks is played as talk
        ty = b.get('type')
        if ty == 'listen' and actor and actor in speakers:
            b['acting_type'] = 'talk'
            b['retyped'] = ['listen', 'talk']
            msgs.append(_note('NOTE', 'A-RETYPE', shot, 'beats[%d].type' % src, 'n_retype', tag=actor))
        else:
            b['acting_type'] = ty
        # 2. the target: to, with, the addressee of the beat's line, the previous line's speaker; only present people
        prev = None
        for bi, sp in reversed(said):
            if sp != actor:
                prev = sp
                break
        cands = [('to', b.get('to')), ('with', b.get('with'))]
        # the person the blocking turns the actor to at the beat's key time comes before the line
        # speakers and the previous line
        if b.get('turn_to'):
            cands.append(('turn', b.get('turn_to')))
        for ln in lns:
            if ln.get('vo') or not ln['speaker']:
                continue
            if ln['speaker'] == actor and ln.get('to'):
                cands.append(('line', ln['to']))
            elif ln['speaker'] != actor:
                cands.append(('line', ln['speaker']))
        cands.append(('previous line', prev))
        target, tsrc, absent = None, None, []
        for key, c in cands:
            if not c or c == actor:
                continue
            if c not in people or c not in present:
                if key in ('to', 'with'):
                    absent.append([key, c])
                continue
            target, tsrc = c, key
            break
        b['actor'], b['target'], b['target_src'], b['to_absent'] = actor, target, tsrc, absent
        # line addressees
        for ln in lns:
            if ln.get('vo') or not ln['speaker']:
                ln['addressee'] = None
                continue
            sp = ln['speaker']
            a = ln.get('to') if (ln.get('to') in present and ln.get('to') != sp) else None
            if not a and sp == actor:
                a = target
            if not a and actor and actor != sp and actor in present:
                a = actor
            if not a:
                a = next((x for _, x in reversed(said) if x != sp and x in present), None)
            ln['addressee'] = a
        # 4. listeners: only during a partner's line, never a speaker, never inert, never absent
        ents = []
        li = b.get('listens') if isinstance(b.get('listens'), dict) else {}
        lw = li.get('who') or (target if li else None)
        partner_lines = [ln for ln in lns if not ln.get('vo') and ln['speaker']]
        if lw and lw not in speakers and lw in present and lw not in inert:
            ln0 = next((ln for ln in partner_lines if ln['speaker'] != lw), None)
            if ln0:
                ents.append({'who': lw, 'speaker': ln0['speaker'], 'line': ln0.get('n'), 'a': ln0.get('a'), 'b': ln0.get('b'),
                             'by': li.get('by'), 'wants': li.get('wants'), 'auto': not li.get('by'), 'channel': None})
        for ln in partner_lines:
            x = ln['addressee']
            if (not x or x in speakers or x in inert or x not in present or kinds.get(x) in ('animal', 'group')
                    or any(e['who'] == x for e in ents)):
                continue
            if x == actor and _t(b.get('by'), 'en'):
                continue      # the actor's own act covers the actor
            ents.append({'who': x, 'speaker': ln['speaker'], 'line': ln.get('n'), 'a': ln.get('a'), 'b': ln.get('b'),
                         'by': None, 'wants': None, 'auto': True, 'channel': None})
        b['listeners'] = ents
        b['speakers'] = speakers
        b['present'] = present
        b['inert'] = inert
        b['pron'] = dict(pron)
        b['kinds'] = dict(kinds)
        b['names'] = names
        b['dup'] = bool(_t(b.get('by'), 'en')) and _overlap(b.get('by'), b.get('do'), names) >= DUP and \
            _writes_act(b.get('by'), b.get('do'), names)     # 2.3.1: a repeat writes the act's verb too
        if b['dup']:
            msgs.append(_note('NOTE', 'A-DUP', shot, 'beats[%d].by' % src, 'n_dup'))
        b['notes'] = msgs
        for ln in lns:
            if not ln.get('vo') and ln['speaker']:
                said.append((b['i'], ln['speaker']))
    # the listener channels: only a listener with a task of its own has one
    C = L['channels']
    chs = C['order']
    ptr = 0
    last = {}
    for b in beats:
        allowed = C['moving_order'] if b.get('acting_type', b.get('type')) in C['moving_types'] else chs
        for e in b.get('listeners', []):
            if e['auto']:
                continue        # a listener with no task gets no stock channel (nothing is printed for them)
            e['channel'] = channel_of(e['by'])
            last[e['who']] = e['channel']
    own_events(beats)
    if notes is not None:
        for b in beats:
            notes.extend(b.get('notes', []))


def _item_time(b, item):
    if item == 'turn':
        tn = b.get('turn') if isinstance(b.get('turn'), dict) else {}
        t = _num(tn.get('t'))
        return t if t is not None else act_time(' '.join(_both(tn.get('by'))))
    if item == 'leak':
        return act_time(' '.join(_both(_leak_of(b)[1])))
    return act_time(' '.join(_both(b.get(item))))


def _has_item(b, item):
    if item == 'turn':
        return isinstance(b.get('turn'), dict) and bool(''.join(_both(b['turn'].get('by'))))
    if item == 'leak':
        return bool(''.join(_both(_leak_of(b)[1])))
    return bool(''.join(_both(b.get(item))))


def own_events(beats):
    """Which shot prints each timed item (by, turn, leak, lands) of a spec beat that the engine split into several
    shots (same `src`): the shot whose window [ts, te) holds its second, else the nearest within 0.5 s before / 0.25 s
    after, else none (the act is outside the beat: F-TASK-window); an untimed item goes to the first shot.
    Sets b['own'] = {item: bool}. resolve_roles calls it; call it again after the integrator moves a second."""
    groups = {}
    for b in beats:
        groups.setdefault(b.get('src', b.get('i')), []).append(b)
    for parts in groups.values():
        for b in parts:
            b['own'] = {}
        for item in ('by', 'turn', 'leak', 'lands'):
            # the part that carries the item (the 0.5 s opener carved out of a beat carries none of them, and
            # the shot after it then printed its act with no owner, at a second outside it)
            holder = next((b for b in parts if _has_item(b, item)), None)
            if holder is None:
                continue
            t = _item_time(holder, item)
            owner = holder if t is None else None
            if owner is None:
                owner = next((b for b in parts if _num(b.get('ts')) is not None and b['ts'] <= t < b['te']), None)
            if owner is None:
                near = [(min(abs(t - b['ts']), abs(t - b['te'])), k, b) for k, b in enumerate(parts) if _in_win(t, b)]
                owner = min(near)[2] if near else None
            for b in parts:
                b['own'][item] = b is owner


def _owns(b, item, t, before=0.5, after=0.25):
    own = b.get('own')
    if isinstance(own, dict) and item in own:
        return own[item]
    return _in_win(t, b, before, after)


def delivery(beat, line, lang):
    """The delivery words of a line: its own `how`; on a peak only that; else the engine's type default."""
    how = _end(_t(line.get('how'), lang))
    if how:
        return how
    if beat and beat.get('peak'):
        return ''
    return _end(_t(line.get('how_default'), lang))


def turn_events(beats):
    """every `turn` as a timed event for the integrator (cut margin 1.5 s, F-PEAK verb-first, sc.turn), once per
    spec beat (the shot that owns it). [{'beat', 'shot', 'who', 't', 'cause', 'by', 'first'}] in time order; t may be
    None (CHECK F-TASK-turn). After moving a second, write it to beat['turn']['t'] and call own_events(beats)."""
    out = []
    seen = set()
    for b in beats:
        tn = b.get('turn')
        src = b.get('src', b.get('i'))
        if not isinstance(tn, dict) or src in seen:
            continue
        seen.add(src)
        parts = [x for x in beats if x.get('src', x.get('i')) == src]
        owner = next((x for x in parts if (x.get('own') or {}).get('turn')), parts[0])
        t = _num(tn.get('t'))
        if t is None:
            t = act_time(' '.join(_both(tn.get('by'))))
        out.append({'beat': owner.get('i'), 'shot': (owner.get('i') or 0) + 1, 'who': owner.get('actor', owner.get('who')),
                    't': t, 'cause': tn.get('cause'), 'by': tn.get('by'), 'first': not out})
    return out


def first_turn(beats):
    """The beat index for the solver's camera turn (sc.turn): the first beat with a `turn`, else None."""
    for b in beats:
        if isinstance(b.get('turn'), dict):
            return b.get('i')
    return None


# ---------------------------------------------------------------- head texts

def _ensure(sc_view):
    beats = sc_view.get('beats') or []
    if beats and all('actor' in b for b in beats):
        return beats, sc_view.get('lines') or []
    v = copy.deepcopy(sc_view)
    resolve_roles(v.get('beats') or [], v.get('people') or {}, None, v.get('lines') or [])
    return v.get('beats') or [], v.get('lines') or []


def _strip_want(w, lang):
    if lang == 'zh':
        return re.sub(r'^(?:想要|想|要)', '', w)
    return re.sub(r'^wants?\s+', '', w, flags=re.I)


def who_plays_what(sc_view, lang):
    """WHO PLAYS WHAT body, one line per person (EN example):
    @ines wants ...; she hides ...; it shows once: at 17 s ... She plays it to @teo: at 5 s she slaps ... Her turn:
    at 16 s she steps in ... (when he says "Friday"). Voice: .... Eyes: dark brown."""
    people = sc_view.get('people') or {}
    beats, lines = _ensure(sc_view)
    seen = set()
    for b in beats:
        seen.update(b.get('present') or [])
        seen.update(x for x in (b.get('actor'), b.get('target')) if x)
    for ln in lines:
        if ln.get('speaker') or ln.get('who'):
            seen.add(ln.get('speaker') or ln.get('who'))
    names = sorted({_t((P or {}).get('name'), lg) for P in people.values() for lg in ('en', 'zh')} - {''})
    end = '。' if lang == 'zh' else '.'
    sp = '' if lang == 'zh' else ' '
    rows = []
    for p, P in people.items():
        P = P or {}
        if P.get('inert') or p not in seen:
            continue
        pk = _pron_key(P)
        subj = _pw(pk, 'subj', lang)
        want = _strip_want(_end(_t(P.get('want'), lang)), lang)
        hides = _end(_t(P.get('hides'), lang))
        mine = [b for b in beats if b.get('actor') == p]
        task = next((b for b in mine if _t(b.get('by'), lang) and b.get('target')), None) or \
            next((b for b in mine if _t(b.get('by'), lang)), None)
        turns, tsrc = [], set()
        for b in mine:
            if isinstance(b.get('turn'), dict) and _t(b['turn'].get('by'), lang) and b.get('src', b.get('i')) not in tsrc:
                tsrc.add(b.get('src', b.get('i')))
                turns.append(b)
        leak_txt = ''
        if hides:
            for b in beats:
                w, lk = _leak_of(b)
                if w == p and _t(lk, lang):
                    act, _ = _act(_t(lk, lang), lang, subj, names=names)
                    leak_txt = fill(S('who.leak', lang), leak=act)
                    break
        parts = []
        intro = False
        if want and hides:
            parts.append(fill(S('who.want_hides', lang), who=p, want=want, pron=subj, hides=hides) + leak_txt + end)
        elif want:
            parts.append(fill(S('who.want', lang), who=p, want=want) + end)
        elif hides:
            parts.append(fill(S('who.hides', lang), who=p, hides=hides) + leak_txt + end)
        intro = bool(parts)
        if task:
            act, _ = _act(_t(task.get('by'), lang), lang, subj, names=names)
            Pron = (_cap(subj) if lang == 'en' else subj) if intro else p
            label = _end(_t(P.get('plays'), lang))
            to = task.get('target')
            key = 'who.plays_label' if (label and to) else ('who.plays' if to else 'who.plays_noto')
            parts.append(fill(S(key, lang), Pron=Pron, pron=Pron, to=to or '', label=label, act=act))
            intro = True
        if turns:
            items = []
            for b in turns:
                tn = b['turn']
                act, _ = _act(_t(tn.get('by'), lang), lang, subj, force_t=_num(tn.get('t')), names=names)
                cause = _paren(_t(tn.get('cause'), lang))
                items.append(fill(S('who.turn_item', lang), act=act, cause=cause) if cause else act)
            if lang == 'zh':
                Pos = subj if intro else p
            else:
                Pos = _cap(_pw(pk, 'pos', 'en')) if intro else p + " 's"
            parts.append(fill(S('who.turns' if len(items) > 1 else 'who.turn', lang), Pos=Pos, pron=Pos,
                              items=S('who.item_sep', lang).join(items)))
            intro = True
        tail = []
        voice = _end(_t(P.get('voice'), lang))
        if voice:
            tail.append(fill(S('who.voice', lang), voice=voice))
        eyes = _end(_t(P.get('eyes'), lang))
        if eyes:
            tail.append(fill(S('who.eyes', lang), eyes=eyes))
        if not parts and not tail:
            continue
        txt = sp.join(parts + tail)
        if not intro:
            txt = p + ' — ' + txt
        rows.append(_fin(txt, lang))
    return '\n'.join(rows)


def _lang_word(x, lang):
    lg = _t(x, lang).strip()
    if not lg:
        return ''
    W = lib()['words']
    if lg in W['own_lang'][lang]:
        return ''
    if lang == 'zh':
        lg = W['languages_zh'].get(lg, lg)
        if lg in W['own_lang']['zh']:
            return ''
    return lg


def _shots_word(ks, lang):
    ks = sorted({int(k) for k in ks if k})
    if not ks:
        return ''
    if len(ks) == 1:
        return fill(S('lines.shot_one', lang), k=ks[0])
    if ks == list(range(ks[0], ks[-1] + 1)):
        return fill(S('lines.shot_span', lang), k1=ks[0], k2=ks[-1])
    return fill(S('lines.shot_list', lang), list=S('lines.list_sep', lang).join(str(k) for k in ks))


ZH_SAYS = re.compile(r'说|对[^，。；]{0,12}(?:讲|喊|问|开口)|冲着')


def lines_ledger(sc_view, lang):
    """LINES body: one row per line, the words last.
    2 · shot 3 · from 4.5 s · @ines (low and hard, to @teo): {You sold my mother's ring.}
    5 · over shots 6–7 · from 21 s · @ines, voice-over, every mouth on screen closed: {...}"""
    beats, lines = _ensure(sc_view)
    bmap = {b.get('i'): b for b in beats}
    rows = []
    for k, ln in enumerate(lines):
        n = ln.get('n', k + 1)
        sp = ln.get('label') or ln.get('speaker') or ln.get('who') or '?'     # the engine's printed speaker
        b = bmap.get(ln.get('beat'))
        if b is None:
            for bb in beats:
                if _num(ln.get('a')) is not None and _num(bb.get('ts')) is not None and bb['ts'] <= ln['a'] < bb['te']:
                    b = bb
                    break
        a = fmt_t(ln.get('a', 0))
        words = (ln.get('words') or '').strip()
        how = delivery(b, ln, lang)
        if ln.get('vo'):
            shots = ln.get('shots') or [ln.get('shot') or ((b or {}).get('i', 0) + 1)]
            txt = fill(S('lines.vo', lang), n=n, shots=_shots_word(shots, lang), a=a, who=sp,
                       how=fill(S('lines.vo_how', lang), how=how) if how else '', words=words, lb='{', rb='}')
        else:
            items = []
            lg = _lang_word(ln.get('lang'), lang)
            if lg:
                items.append(fill(S('lines.in_lang', lang), lang=lg))
            if how:
                items.append(how)
            to = ln.get('addressee') if 'addressee' in ln else ln.get('to')
            # a how that already names the speech or the addressee (对他们两个人说, 对着门说) keeps
            # the only addressee; never "对他们两个人说，对 @teresa 说"
            if to and to != sp and not (lang == 'zh' and how and ZH_SAYS.search(how)):
                items.append(fill(S('lines.to', lang), to=to))
            paren = fill(S('lines.paren', lang), items=S('lines.item_sep', lang).join(items)) if items else ''
            k_shot = ln.get('shot') or ((b or {}).get('i', 0) + 1)
            txt = fill(S('lines.line', lang), n=n, k=k_shot, a=a, who=sp, paren=paren, words=words, lb='{', rb='}')
        rows.append(_zh_space(txt) if lang == 'zh' else txt)
    return '\n'.join(rows)


# ---------------------------------------------------------------- the per-shot cue

def _frame_map(x):
    """{tag: sees or None}; a person Blocking.sees calls 'absent' is not in the frame."""
    if isinstance(x, dict):
        return {k: v for k, v in x.items() if v != 'absent'}
    return {k: None for k in (x or [])}


def _size_class(size):
    SZ = lib()['sizes']
    if size in SZ['far']:
        return 'far'
    if size in SZ['insert']:
        return 'insert'
    return 'face'


def shot_cue(beat, shot_people_in_frame, size, lang):
    """The acting sentences of one shot, in order: the actor's task (act, cause, one face channel, the eyes on the
    target only if do/by name no other gaze), the timed turn, leak and lands that fall in the shot, then the listener
    tasks. shot_people_in_frame: tags the frame holds (presence + appears_in), or {tag: sees} from Blocking.sees.
    Nothing for an absent person; no listener words for a speaker; no generic peak, breath, blink or eye sentence."""
    b = beat
    frame = _frame_map(shot_people_in_frame)
    actor = b.get('actor', b.get('who'))
    target = b.get('target', b.get('to') or b.get('with'))
    pron = b.get('pron') or {}
    names = b.get('names') or []
    inert = set(b.get('inert') or [])
    sc = _size_class(size)
    peak = bool(b.get('peak'))
    out, events, lis = [], [], []
    seq = [0]

    def ev(t, txt):
        seq[0] += 1
        events.append((t if t is not None else 1e9, seq[0], txt))
    # the actor's own act is the first sentence only when it carries no second; a timed act is sorted with the turn,
    # the leak and lands, so a tell at 6 s prints before the act at 7 s

    def subj_of(tag):
        return _pw(pron.get(tag), 'subj', lang)

    if actor and actor in frame and actor not in inert:
        sees = frame.get(actor)
        facey = sc == 'face' and sees != 'back'
        subj = subj_of(actor)
        why = _paren(_t(b.get('why'), lang))
        why_s = fill(S('cue.why', lang), why=why) if why else ''
        face = _end(_t(b.get('face'), lang))
        face_s = fill(S('cue.face', lang), face=face) if (face and facey) else ''     # a held face prints on the peak too
        eyes_s = fill(S('cue.eyes', lang), to=target) if (target and facey and not _gaze(b)) else ''
        by = _t(b.get('by'), lang)
        printed = False
        if by:
            act, t = _act(by, lang, subj, names=names)
            if _owns(b, 'by', t):
                elsewhere = 'by' in (b.get('elsewhere') or ())     # the act is in another shot's do
                rest = None if (b.get('dup') or elsewhere) else _residue(by, b, lang)
                if b.get('dup') or elsewhere or rest == '':
                    key = 'cue.actor_dup' if target else 'cue.actor_dup_noto'
                else:
                    if rest:
                        act, _ = _act(rest, lang, subj, names=names)    # only what do does not write
                    key = 'cue.actor' if target else 'cue.actor_noto'
                line = fill(S(key, lang), who=actor, to=target or '', act=act, why=why_s, face=face_s, eyes=eyes_s)
                if t is not None:
                    events.append((t, 0, line))     # in time order with the turn, the leak and lands
                else:
                    out.append(line)
                printed = True
        if not printed:
            wants = _strip_want(_end(_t(b.get('wants'), lang)), lang)
            if wants:
                key = 'cue.actor_wants' if target else 'cue.actor_wants_noto'
                out.append(fill(S(key, lang), who=actor, to=target or '', pron=subj, wants=wants))
            feel = _end(_t(b.get('feel'), lang))
            # the label only without an act, never on a peak, never a smile word (21.11: the acting skill's rule),
            # a laugh word only in the laugh beat
            tn_ = b.get('turn') if isinstance(b.get('turn'), dict) else {}
            laugh_task = any(laugh_only(x) for x in (b.get('by'), b.get('leak'), tn_.get('by')) if x)
            if feel and not by and not peak and not smile_only(feel) and (laugh_task or not laugh_only(feel)):
                out.append(fill(S('cue.feel', lang), who=actor, feel=feel))
        tn = b.get('turn')
        if isinstance(tn, dict) and _t(tn.get('by'), lang):
            t0 = _num(tn.get('t'))
            act, t = _act(_t(tn.get('by'), lang), lang, actor, force_t=t0, names=names)
            if t is not None and _owns(b, 'turn', t, 0.0, 0.0) and 'turn' not in (b.get('elsewhere') or ()):
                cause = _paren(_t(tn.get('cause'), lang))
                rest = _residue(_t(tn.get('by'), lang), b, lang)
                if rest:
                    act, _ = _act(rest, lang, actor, force_t=t0, names=names)  # only what do does not write
                if _dup_of(tn.get('by'), b) or rest == '':
                    # do already plays the turn; the cue adds only its cause
                    if cause:
                        ev(t, fill(S('cue.turn_dup', lang), pos=_pw(pron.get(actor), 'pos', lang),
                                   pron=_pw(pron.get(actor), 'subj', lang), cause=cause))
                else:
                    ev(t, fill(S('cue.turn' if cause else 'cue.turn_nocause', lang), act=act, cause=cause))
    # the leak of whoever owns it, when its second falls in the shot and the frame holds that person
    w, lk = _leak_of(b)
    if w and w in frame and w not in inert and _t(lk, lang):
        act, t = _act(_t(lk, lang), lang, w, names=names)
        rest = _residue(_t(lk, lang), b, lang)
        if rest:
            act, _ = _act(rest, lang, w, names=names)                   # only what do does not write
        if _owns(b, 'leak', t, 0.0, 0.0) and not _dup_of(lk, b) and rest != '' and 'leak' not in (b.get('elsewhere') or ()):
            ev(t, fill(S('cue.leak', lang), act=act))
    # the visible result in the target, when the frame holds the target
    landed = set()
    lands = _t(b.get('lands'), lang)
    if lands and target and target in frame and target not in inert:
        act, t = _act(lands, lang, subj_of(target), names=names)
        rest = _residue(lands, b, lang)
        if rest:
            act, _ = _act(rest, lang, subj_of(target), names=names)    # only what do does not write
        if _owns(b, 'lands', t, 0.0, 0.0):
            if not _dup_of(b.get('lands'), b) and rest != '' and 'lands' not in (b.get('elsewhere') or ()):
                ev(t, fill(S('cue.lands', lang), to=target, lands=act))
            landed.add(target)
    # listeners: only a listener the frame holds during a partner's line
    for e in b.get('listeners') or []:
        x = e['who']
        if x not in frame or x in inert or x in (b.get('speakers') or []):
            continue
        if e['auto']:
            continue        # a listener with no `listens` of its own: no stock act is written for them
        act, _ = _act(_t(e['by'], lang), lang, subj_of(x), names=names)
        wants = _end(_t(e.get('wants'), lang))
        lis.append(fill(S('cue.listener', lang), who=x, act=act, speaker=e['speaker'],
                        wants=fill(S('cue.listener_wants', lang), wants=wants) if wants else ''))
    res = out + [txt for _, _, txt in sorted(events)] + lis
    return [_fin(s, lang) for s in res if s]


def row_key_act(beat, lang, words=9):
    """The compact SHOT LIST row's key act: who does what, at what second ("at 5 s she takes the bottle and clinks it"),
    the shot's own `by` (else its turn) cut at its first comma and to about `words` words; '' when the shot owns none."""
    b = beat
    actor = b.get('actor', b.get('who'))
    if not actor:
        return ''
    pron = b.get('pron') or {}
    names = b.get('names') or []
    subj = _pw(pron.get(actor), 'subj', lang)
    away = set(b.get('elsewhere') or ())
    act = ''
    by = _t(b.get('by'), lang)
    if by:
        a, t = _act(by, lang, subj, names=names)
        if _owns(b, 'by', t) and 'by' not in away:
            act = a
    tn = b.get('turn')
    if not act and isinstance(tn, dict) and _t(tn.get('by'), lang):
        t0 = _num(tn.get('t'))
        a, t = _act(_t(tn.get('by'), lang), lang, subj, force_t=t0, names=names)
        if t is not None and _owns(b, 'turn', t, 0.0, 0.0) and 'turn' not in away:
            act = a
    if not act:
        return ''
    if RX['han'].search(act):
        act = re.split(r'[，；（(]', act)[0]
        return act[:words * 2 + 6]
    act = re.split(r'[,;(]', act)[0].strip()
    ws = act.split()
    if len(ws) > words + 3:
        ws = ws[:words + 3]
        while len(ws) > 4 and ws[-1].lower() in ('and', 'his', 'her', 'their', 'its', 'the', 'a', 'an', 'of', 'to', 'with', 'on',
                                                    'in', 'at', 'into', 'onto', 'from', 'over', 'then', 'as', 'while'):
            ws.pop()
    return ' '.join(ws)


def row_plays(beat, lang):
    """The SHOT LIST row segment: "plays: @a → @b: <by> (<why>)", then " · turn at t s: ..." and
    " · it shows at t s: ..." when the beat has them. '' when the beat has no task."""
    b = beat
    actor = b.get('actor', b.get('who'))
    target = b.get('target', b.get('to') or b.get('with'))
    if not actor:
        return ''
    pron = b.get('pron') or {}
    names = b.get('names') or []
    subj = _pw(pron.get(actor), 'subj', lang)
    segs = []
    by = _t(b.get('by'), lang)
    why = _paren(_t(b.get('why'), lang))
    why_s = fill(S('cue.why', lang), why=why) if why else ''
    act, t = _act(by, lang, subj, names=names) if by else ('', None)
    away = set(b.get('elsewhere') or ())      # acts another shot's do writes at their second
    timed = []
    if by and _owns(b, 'by', t) and 'by' not in away:
        seg = fill(S('row.plays' if target else 'row.plays_noto', lang), who=actor, to=target or '', act=act, why=why_s)
        if t is not None:
            timed.append((t, -1, seg))      # every timed item of the row in time order
        else:
            segs.append(seg)
    else:
        wants = _strip_want(_end(_t(b.get('wants'), lang)), lang)
        if wants and target:
            segs.append(fill(S('row.plays_wants', lang), who=actor, to=target, pron=subj, wants=wants))
    tn = b.get('turn')
    if isinstance(tn, dict) and _t(tn.get('by'), lang):
        t0 = _num(tn.get('t'))
        opened = bool(segs) or any(k == -1 and tt <= (t0 if t0 is not None else 1e9) for tt, k, _ in timed)
        act, t = _act(_t(tn.get('by'), lang), lang, subj if opened else actor, force_t=t0, names=names, head=False)
        cause = _paren(_t(tn.get('cause'), lang))
        item = fill(S('who.turn_item', lang), act=act, cause=cause) if cause else act
        if t is not None and _owns(b, 'turn', t, 0.0, 0.0) and 'turn' not in away:
            timed.append((t, 0, fill(S('row.turn', lang), t=fmt_t(t), item=item)))
    w, lk = _leak_of(b)
    if w and _t(lk, lang):
        act, t = _act(_t(lk, lang), lang, w, names=names, head=False)
        if _owns(b, 'leak', t, 0.0, 0.0) and 'leak' not in away:
            if t is not None:
                timed.append((t, 1, fill(S('row.leak', lang), t=fmt_t(t), act=act)))
            else:
                timed.append((1e9, 1, fill(S('row.leak_untimed', lang), act=act)))
    segs += [x for _, _, x in sorted(timed)]
    txt = S('row.sep', lang).join(segs)
    return _zh_space(txt) if lang == 'zh' else txt


# ---------------------------------------------------------------- checks

_TEXT_KEYS = ('do', 'by', 'why', 'wants', 'against', 'leak', 'lands', 'face', 'feel', 'how')


def _fields(b):
    """(key, en, zh) for every free-text field of a beat, turn and listens included."""
    out = []
    for k in _TEXT_KEYS:
        v = b.get(k)
        if k == 'leak' and isinstance(v, dict) and v.get('who'):
            v = v.get('text') if v.get('text') else {x: y for x, y in v.items() if x in ('en', 'zh')}
        if v:
            en, zh = _both(v)
            out.append((k, en, zh))
    tn = b.get('turn')
    if isinstance(tn, dict):
        for k in ('by', 'cause'):
            if tn.get(k):
                en, zh = _both(tn[k])
                out.append(('turn.' + k, en, zh))
    li = b.get('listens')
    if isinstance(li, dict):
        for k in ('by', 'wants'):
            if li.get(k):
                en, zh = _both(li[k])
                out.append(('listens.' + k, en, zh))
    return out


def _near(text, rx_a, rx_b, words=4):
    """Pairs (a, b) of matches of rx_a and rx_b at most `words` words apart (EN)."""
    hits = []
    A = list(rx_a.finditer(text))
    if not A:
        return hits
    for mb in rx_b.finditer(text):
        for ma in A:
            lo, hi = sorted((ma.end(), mb.start())) if ma.start() <= mb.start() else sorted((mb.end(), ma.start()))
            if len(re.findall(r'\S+', text[lo:hi])) <= words:
                hits.append((ma.group(0), mb.group(0)))
                break
    return hits


def _near_zh(text, rx_a, rx_b, chars=6):
    hits = []
    A = list(rx_a.finditer(text))
    for mb in rx_b.finditer(text):
        for ma in A:
            gap = mb.start() - ma.end() if ma.start() <= mb.start() else ma.start() - mb.end()
            if gap <= chars:
                hits.append((ma.group(0), mb.group(0)))
                break
    return hits


_LIGHT_COLOUR_EN = re.compile(r"\blight(?:er)?(?=[\s-]+(?:hazel|grey|gray|blue|brown|green|amber|olive|honey|tan|beige|"
                              r"golden|gold|copper|chestnut|auburn|blond|blonde|ash|pink|violet|teal|turquoise|aqua|sandy|"
                              r"walnut|coffee|caramel|silver|slate|steel|sea|sky|jade)\b)", re.I)


def _colour_words(en):
    """'light' as a colour shade ("light hazel", "light grey-blue") is a colour, not a light: masked before the scan."""
    return _LIGHT_COLOUR_EN.sub('pale', en or '')


def _iris_hits(en, zh):
    """A light word near an eye word inside one clause (EN within 6 words, ZH within 10 characters; 目光/眼光 = gaze);
    a colour shade ("light hazel eyes") is a colour, never a light."""
    en = _colour_words(en)
    hits = []
    for cl in re.split(r'[.;:]', en or ''):
        hits += ['%s … %s' % h for h in _near(cl, RX['iris_en'], RX['light_en'], 6)]
    for cl in re.split(r'[。；：;]', RX['iris_skip_zh'].sub('　', zh or '')):
        hits += ['%s…%s' % h for h in _near_zh(cl, RX['iris_zh'], RX['light_zh'], 10)]
    return hits


def _scar_hits(en, zh):
    hits = []
    for cl in re.split(r'[.;]', en or ''):
        if RX['scar_en'].search(cl) and not (RX['age_en'].search(cl) and RX['size_en'].search(cl)):
            hits.append(cl.strip())
    for cl in re.split(r'[。；;]', zh or ''):
        if RX['scar_zh'].search(cl) and not (RX['age_zh'].search(cl) and RX['size_zh'].search(cl)):
            hits.append(cl.strip())
    return hits


def _unquote(s):
    return RX['quote_strip'].sub(' ', s or '')


def _walk(x, path, out, skip=('say', 'line', 'words', 'id', 'bible', 'cast', 'sides', 'lang', 'aspect', 'genre',
                              'register', 'place', 'props', 'beats', 'people', 'sheet')):
    if isinstance(x, dict):
        if set(x) <= {'en', 'zh', 'status', 'evidence'} and ('en' in x or 'zh' in x):
            en, zh = _both(x)
            out.append((path, en, zh))
            return
        for k, v in x.items():
            if k in skip:
                continue
            _walk(v, '%s.%s' % (path, k) if path else k, out, skip)
    elif isinstance(x, list):
        for j, v in enumerate(x):
            _walk(v, '%s[%d]' % (path, j), out, skip)
    elif isinstance(x, str) and x.strip():
        en, zh = _both(x)
        out.append((path, en, zh))


def _find(code, lang, shot, fpath, msg_key, suggest='', **kw):
    msg = fill(S('checks.' + msg_key, lang), shot=shot if shot is not None else '-', suggest=suggest, **kw)
    return {'code': code, 'severity': 'check', 'shot': shot, 'field': fpath, 'msg': msg,
            'hint': {'field': fpath, 'suggest': suggest}}


def checks(spec, beats, lang='en', people=None):
    """§4.7 advice: F-TASK, F-TO, F-LISTEN, F-STACK, F-WETEYE, F-IRIS, F-SCAR, F-HIDE, F-SMILE, F-RELEASE.
    beats: the sc_view beats after resolve_roles; spec: the raw spec (top-level want/hides/goal/end are scanned);
    people: optional sc_view people (bible ref, eyes, costume, anatomy scanned for F-IRIS and F-SCAR).
    Each finding: {'code', 'severity': 'check', 'shot', 'field', 'msg' (in lang), 'hint': {'field', 'suggest'}}."""
    lib()
    spec = spec or {}
    people = people or {}
    out = []
    sep = '、' if lang == 'zh' else ', '
    windows = {}
    for b in beats:
        windows.setdefault(b.get('src', b.get('i')), []).append(b)
    hides = {}
    for p, v in (spec.get('hides') or {}).items():
        hides[p] = (v, 'hides.%s' % p)
    for p, P in people.items():
        if (P or {}).get('hides') and p not in hides:
            hides[p] = (P['hides'], 'hides.%s' % p)
    leak_owners = set()
    listen_seq = {}
    scanned = set()
    for b in beats:
        i = b.get('i', 0)
        shot = i + 1
        src = b.get('src', i)
        F = lambda k: 'beats[%d].%s' % (src, k)
        actor = b.get('actor', b.get('who'))
        target = b.get('target')
        present = b.get('present') or []
        inert = set(b.get('inert') or [])
        live = [p for p in present if p not in inert and (b.get('in_frame') is None or p in b['in_frame'])]
        speakers = b.get('speakers') or []
        by_en, by_zh = _both(b.get('by'))
        has_by = bool(by_en or by_zh)
        has_wants = bool(''.join(_both(b.get('wants'))))
        w, lk = _leak_of(b)
        if w and ''.join(_both(lk)):
            leak_owners.add(w)
        first = src not in scanned          # a split beat's text is checked once, on its first shot
        scanned.add(src)
        fields = _fields(b) if first else []
        # F-TASK
        opener = bool(b.get('opener'))     # the 1.5 s opener is a service shot (everyone at their marks), no task
        # 2.0.2: an establishing shot, a blow and a chase play the action itself: no task toward a partner asked
        action = bool({b.get('type'), b.get('acting_type')} & {'establish', 'hit', 'chase'})
        # 2.4.2: a spectacle shot of a fight (a fall, a crash, a splash, a hit on the place; the engine's spectacle_shot)
        # plays the event itself: no task toward a partner asked
        action = action or bool(b.get('spectacle'))
        if actor and actor not in inert and len(live) >= 2 and not has_by and not has_wants and not opener and not action:
            out.append(_find('F-TASK', lang, shot, F('by'), 'F-TASK', who=actor, n=len(live)))
        if has_by and first:
            t = act_time(by_en) if by_en else act_time(by_zh)
            if t is None:
                out.append(_find('F-TASK', lang, shot, F('by'), 'F-TASK-time', words=_end(by_en or by_zh)[:80],
                                 a=fmt_t(b.get('ts', 0)), b=fmt_t(b.get('te', 0))))
            elif not any(_owns(x, 'by', t) for x in windows.get(src, [b])):
                out.append(_find('F-TASK', lang, shot, F('by'), 'F-TASK-window', t=fmt_t(t),
                                 a=fmt_t(b.get('ts', 0)), b=fmt_t(b.get('te', 0))))
        if first:
            parts = windows.get(src, [b])
            for item in ('turn', 'leak', 'lands'):
                if not _has_item(b, item):
                    continue
                t = _item_time(b, item)
                if t is not None and not any(_owns(x, item, t, 0.0, 0.0) for x in parts):
                    out.append(_find('F-TASK', lang, shot, F(item + ('.t' if item == 'turn' else '')), 'F-TASK-item', key=item,
                                     t=fmt_t(t), a=fmt_t(parts[0].get('ts', 0)), b=fmt_t(parts[-1].get('te', 0))))
        for k, en, zh in fields:
            if k in ('do', 'feel', 'how', 'face', 'against'):
                continue
            m = RX['first_en'].search(_unquote(en)) if en else None
            mz = RX['first_zh'].search(_unquote(zh)) if zh else None
            if m or mz:
                out.append(_find('F-TASK', lang, shot, F(k), 'F-TASK-person', key=k, words=_end(en or zh)[:80]))
        tn = b.get('turn')
        if first and isinstance(tn, dict) and _num(tn.get('t')) is None and act_time(' '.join(_both(tn.get('by')))) is None:
            out.append(_find('F-TASK', lang, shot, F('turn.t'), 'F-TASK-turn'))
        # F-TO
        # 2.2.0: a beat played alone or with a crowd asks no tagged partner
        if actor and actor not in inert and len(live) >= 2 and not target and not opener and \
                not ({b.get('type'), b.get('acting_type')} & {'alone', 'crowd'}):
            out.append(_find('F-TO', lang, shot, F('to'), 'F-TO', who=actor, list=sep.join(live)))
        for key, tag in ([] if opener else (b.get('to_absent') or [])):
            out.append(_find('F-TO', lang, shot, F(key), 'F-TO-absent', key=key, tag=tag, target=target or '-',
                             a=fmt_t(b.get('ts', 0)), b=fmt_t(b.get('te', 0))))
        # F-LISTEN
        li = b.get('listens') if isinstance(b.get('listens'), dict) else {}
        lw = li.get('who')
        if lw:
            if lw in speakers:
                out.append(_find('F-LISTEN', lang, shot, F('listens.who'), 'F-LISTEN-speaker', tag=lw))
            elif lw not in present:
                out.append(_find('F-LISTEN', lang, shot, F('listens.who'), 'F-LISTEN-present', tag=lw,
                                 a=fmt_t(b.get('ts', 0)), b=fmt_t(b.get('te', 0))))
            elif b.get('in_frame') is not None and lw not in b['in_frame']:
                out.append(_find('F-LISTEN', lang, shot, F('listens.who'), 'F-LISTEN-frame', tag=lw))
        if b.get('acting_type', b.get('type')) == 'listen' and actor and not b.get('by'):
            # a listen beat with its own act in `by` is not told to add one
            partner = [ln for ln in (b.get('lines_in') or []) if not ln.get('vo') and (ln.get('speaker') or ln.get('who')) != actor]
            if not partner:
                out.append(_find('F-LISTEN', lang, shot, F('type'), 'F-LISTEN-noline', who=actor))
        for e in b.get('listeners') or []:
            listen_seq.setdefault(e['who'], []).append((shot, e))
        # F-STACK
        if b.get('peak'):
            ken = [k for k, en, zh in fields if k in ('do', 'by', 'how', 'feel', 'face', 'leak', 'turn.by')]
            txt_en = ' | '.join(en for k, en, zh in fields if k in ken)
            txt_zh = ' | '.join(zh for k, en, zh in fields if k in ken)
            for ln in b.get('lines_in') or []:
                en, zh = _both(ln.get('how'))
                txt_en += ' | ' + en
                txt_zh += ' | ' + zh
            me = [m.group(0) for m in RX['intensity_en'].finditer(txt_en)]
            mz = [m.group(0) for m in RX['intensity_zh'].finditer(txt_zh)]
            hit = me if len(me) >= len(mz) else mz
            if len(hit) >= 4:     # boost: the peak may stack eyes, mouth or jaw, breath and voice; four or more is a pile-up
                out.append(_find('F-STACK', lang, shot, F('by'), 'F-STACK', n=len(hit), words=sep.join(hit)))
        # F-WETEYE
        asks = False
        for k in ('by', 'leak'):
            for k2, en, zh in fields:
                if k2 != k:
                    continue
                if (en and RX['tear_ask_en'].search(en) and not any(r.search(en) for r in RX['held_en'])
                        and not RX['neg_en'].search(en)) or \
                        (zh and RX['tear_ask_zh'].search(zh) and not any(r.search(zh) for r in RX['held_zh'])):
                    asks = True
        if not asks:
            for k, en, zh in fields:
                held = next((m.group(0) for r in RX['held_en'] for m in [r.search(en or '')] if m), None) or \
                    next((m.group(0) for r in RX['held_zh'] for m in [r.search(zh or '')] if m), None)
                if held:
                    t = act_time(en or zh)
                    if t is None:
                        t = _num(b.get('ts'))
                    pk = (b.get('pron') or {}).get(actor) or 'they'
                    act = held_act(lang, pk, t, target)
                    out.append(_find('F-WETEYE', lang, shot, F(k), 'F-WETEYE-held', key=k, words=held, suggest=act))
                    continue
                hits = ['%s %s' % h for h in _near(en, RX['wet_en'], RX['eye_en'], 3)] if en else []
                hits += [m.group(0) for m in RX['tear_en'].finditer(en or '')]
                hits += [m.group(0) for m in RX['wet_zh'].finditer(zh or '')] + [m.group(0) for m in RX['tear_zh'].finditer(zh or '')]
                if hits:
                    out.append(_find('F-WETEYE', lang, shot, F(k), 'F-WETEYE', key=k, words=sep.join(dict.fromkeys(hits))))
        # F-IRIS and F-SCAR on the beat's own fields
        for k, en, zh in fields:
            ih = _iris_hits(en, zh)
            if ih:
                out.append(_find('F-IRIS', lang, shot, F(k), 'F-IRIS', field=F(k), words=sep.join(ih)))
            sh = _scar_hits(en, zh)
            if sh:
                out.append(_find('F-SCAR', lang, shot, F(k), 'F-SCAR', field=F(k), words=sh[0][:80]))
        # F-HIDE: hiding phrases in the actor's own fields
        if actor:
            for k, en, zh in fields:
                if k not in ('do', 'feel', 'by', 'wants', 'against'):
                    continue
                m = RX['hide_en'].search(en or '') or RX['hide_zh'].search(zh or '')
                if m and actor not in hides:
                    hides[actor] = ({'en': _end(en), 'zh': _end(zh)}, F(k))
        # F-SMILE (21.11, one rule with higgsfield-acting-director-skill): a smile word (smile, grin, smirk) in any
        # printed field, the act too; a laugh word only in the laugh beat (a laugh in `by`, `leak` or `turn.by`)
        laugh_beat = any(laugh_only(en) + laugh_only(zh) for k, en, zh in fields if k in ('by', 'leak', 'turn.by'))
        for k, en, zh in fields:
            if k == 'against':
                continue                      # read by the checks, never printed
            sw = smile_only(en) + smile_only(zh)
            if sw:
                out.append(_find('F-SMILE', lang, shot, F(k), 'F-SMILE', key=k, words=sep.join(dict.fromkeys(sw))))
                continue
            lw = [] if laugh_beat else laugh_only(en) + laugh_only(zh)
            if lw:
                out.append(_find('F-SMILE', lang, shot, F(k), 'F-SMILE-laugh', key=k, words=sep.join(dict.fromkeys(lw))))
        for k, en, zh in fields:
            if k != 'do':
                continue
            after = False
            # 21.11: a laugh after the line (a smile word is F-SMILE wherever it stands)
            for src_txt, sp_rx in ((en, RX['speech_en']), (zh, RX['speech_zh'])):
                ms = sp_rx.search(src_txt or '')
                if ms and laugh_only(src_txt[ms.end():]):
                    after = True
            if after:
                lend = max([_num(ln.get('b')) or 0 for ln in (b.get('lines_in') or [])] or [_num(b.get('te')) or 0])
                out.append(_find('F-SMILE', lang, shot, F('do'), 'F-SMILE-after', b=fmt_t(lend)))
        # F-RELEASE
        en_all = ' ; '.join(en for k, en, zh in fields if k in ('do', 'by', 'face', 'leak') and en)
        zh_all = '；'.join(zh for k, en, zh in fields if k in ('do', 'by', 'face', 'leak') and zh)
        rel = None
        me = RX['effort_en'].search(en_all)
        if me:
            for mr in RX['release_en'].finditer(en_all, me.end()):
                if _near(en_all[max(0, mr.start() - 60):mr.end() + 60], RX['release_en'], RX['mouth_en'], 4):
                    rel = (me.group(0), mr.group(0))
                    break
        mz = RX['effort_zh'].search(zh_all)
        if not rel and mz:
            for mr in RX['release_zh'].finditer(zh_all, mz.end()):
                if _near_zh(zh_all[max(0, mr.start() - 8):mr.end() + 8], RX['release_zh'], RX['mouth_zh'], 6):
                    rel = (mz.group(0), mr.group(0))
                    break
        if rel:
            out.append(_find('F-RELEASE', lang, shot, F('by'), 'F-RELEASE', w1=rel[0], w2=rel[1]))
    # F-LISTEN: the same listener through the same channel twice in a row (the writer's own tasks)
    names = S('channels.names', lang)
    for tag, seq in listen_seq.items():
        for (s1, e1), (s2, e2) in zip(seq, seq[1:]):
            if not e1['auto'] and not e2['auto'] and e1.get('channel') and e1.get('channel') == e2.get('channel'):
                out.append(_find('F-LISTEN', lang, s2, 'beats[%d].listens.by' % (s2 - 1), 'F-LISTEN-repeat',
                                 s1=s1, s2=s2, tag=tag, channel=e1['channel'].replace('_', ' '), names=names))
    # F-HIDE: hiding with no leak anywhere in the clip
    for p, (what, field) in hides.items():
        if p in leak_owners:
            continue
        out.append(_find('F-HIDE', lang, None, field, 'F-HIDE', tag=p, what=_end(_t(what, lang))[:80]))
    # F-IRIS and F-SCAR over the rest of the spec and the bible people
    rest = []
    _walk({k: v for k, v in spec.items() if k not in ('beats',)}, '', rest)
    for p, P in people.items():
        for k in ('ref', 'eyes', 'costume', 'anatomy', 'anatomy_far', 'behaviour'):
            if (P or {}).get(k):
                en, zh = _both(P[k])
                rest.append(('people.%s.%s' % (p, k), en, zh))
    for path, en, zh in rest:
        ih = _iris_hits(en, zh)
        if path.endswith('.eyes'):
            # the bible `eyes` field is about the eyes already: any light word in it counts
            ih = [m.group(0) for m in RX['light_en'].finditer(_colour_words(en))] + [m.group(0) for m in RX['light_zh'].finditer(zh or '')]
        if ih:
            out.append(_find('F-IRIS', lang, None, path, 'F-IRIS', field=path, words=sep.join(ih)))
        sh = _scar_hits(en, zh)
        if sh:
            out.append(_find('F-SCAR', lang, None, path, 'F-SCAR', field=path, words=sh[0][:80]))
    return out


# ---------------------------------------------------------------- the act classifier (2.2.0)
# One rule with higgsfield-acting-director-skill (its acting_build.act_kind, word for word): what a hand verb acts on decides the kind
# of a key act. A face act ('her mouth lifts', 'she lifts her chin') plays chest-up or close; a hand or prop act
# ('his shuffling hand stops', 'she tilts the box') plays at medium, the size that shows the hand and the face together.
HAND_ACT = re.compile(r'\b(?:sets?|lifts?|holds?|takes?|pulls?|brings?|drinks?|pours?|hands?|straightens?|reaches|lays?|grips?|'
                      r'opens?|shuts?|drops?|unwraps?|puts?|slides?|wipes?|buttons?|'
                      r'drives?|throws?|toss(?:es)?|hurls?|pats?|snatch(?:es)?|grabs?|draws?|punch(?:es)?|slaps?|shoves?|'
                      r'strikes?|hits?|stabs?|swings?|rips?|tears?|stamps?|taps?|cups?|strokes?|squeezes?|touch(?:es)?|'
                      # 1.9.0: the hands working a prop (one list with the scene writer's, so both skills size a peak alike)
                      r'push(?:es)?|tilts?|tips?|raises?|lowers?|offers?|pass(?:es)?|gives?|tucks?|folds?|unfolds?|ties?|unties?|'
                      r'press(?:es)?|rubs?|scratch(?:es)?|signs?|writes?|counts?|deals?|loads?|lights?|hangs?|places?|rests?|'
                      r'shakes?|smooths?|adjusts?|fastens?|zips?|wraps?|peels?|cuts?|slices?|stirs?|kneads?|scoops?|empties|'
                      r'fills?|turns?|flips?|twists?|catch(?:es)?|clutch(?:es)?|cradles?|brush(?:es)?|dusts?|polish(?:es)?|'
                      r'unlocks?|locks?|rings?|thumbs?|flicks?|snaps?|clicks?|rolls?|unrolls?|knocks?|raps?|points?|waves?|'
                      r'beckons?|gestures?)\b', re.I)

# the act classifier (1.7.1): what a verb of HAND_ACT acts on decides the kind of event
FACE_OBJ = re.compile(r"^(?:eyes?|eyelids?|lids?|lashes|brows?|eyebrows?|chin|head|face|cheeks?|mouth|lips?|jaw|gaze|look|"
                      r"forehead|nose|breath|teeth|ears?)$")
BODY_OBJ = re.compile(r'^(?:back|spine|shoulders?|knees?|legs?|feet|body|weight|chest|neck|hips?|elbows?|arms?|self|himself|herself|'
                      r'themselves|itself)$')
HAND_PART = re.compile(r'^(?:hands?|fingers?|fists?|palms?|thumbs?|knuckles)$')
TOUCH_VERB = re.compile(r'^(?:pats?|grips?|grabs?|snatch(?:es)?|strokes?|slaps?|punch(?:es)?|squeezes?|cups?|touch(?:es)?|hits?|strikes?|'
                        r'shoves?|stabs?)$')
DETS = {'the', 'a', 'an', 'her', 'his', 'their', 'its', 'my', 'your', 'our', 'one', 'both', 'two', 'three', 'this', 'that',
        'these', 'those', 'some', 'each', 'every', 'another', 'other', "other's"}
OBJ_PRON = {'it', 'them', 'him', 'her', 'something'}
PARTICLES = {'up', 'down', 'off', 'out', 'back', 'away', 'aside', 'over', 'open', 'shut', 'round', 'around', 'free', 'loose',
             'apart'}
STOPS = {'to', 'on', 'onto', 'into', 'in', 'at', 'from', 'off', 'over', 'across', 'against', 'under', 'toward', 'towards',
         'with', 'for', 'of', 'through', 'beside', 'behind', 'by', 'out', 'up', 'down', 'back', 'away', 'and', 'or', 'then',
         'while', 'as', 'before', 'after', 'until', 'once', 'twice', 'again', 'there', 'here', 'together', 'between', 'past',
         'along', 'around', 'round', 'above', 'below', 'near', 'inside', 'outside', 'onto', 'upon', 'within', 'so', 'but',
         'aside', 'open', 'shut', 'apart', 'free', 'loose'}
SUBJ = {'', 'he', 'she', 'they', 'it', 'who', 'and', 'then', ',', ';', ':', '(', 'i', 'we', 'you', 'also', 'still', 'just'}
HAND_ADJ = {'own', 'open', 'free', 'right', 'left', 'bare', 'empty', 'shaking', 'other'}
NOUNISH = {'tears', 'tear', 'hands', 'hand', 'drops', 'drop', 'stamps', 'stamp', 'taps', 'tap', 'hits', 'hit', 'swings',
           'swing', 'draws', 'draw', 'strikes', 'strike', 'rips', 'rip', 'pats', 'pat', 'slaps', 'slap', 'punches', 'punch'}


def act_kind(text):
    """'hand' when a hand works a thing or touches someone; 'face' when the act moves a face or head part ("lifts her
    chin", "lays her cheek against", "her eyes close and open"); 'body' for the body alone ("slides out from under the
    bike", "pulls again, harder"); None for a thing that moves by itself ("her bag slides off her lap") (1.7.1)."""
    text = text or ''
    if 'that stop is the whole reaction' in text and ':' in text.split(';')[0]:
        text = text.split(';')[0].split(':', 1)[1]      # a reaction: what stops, never its cue (1.9.0)
    toks = re.findall(r"@\w+(?:'s)?|[a-z]+(?:'[a-z]+)?|[,;:.()]", text.lower())
    kinds = set()
    for h, w in enumerate(toks):
        # a hand that acts ("her right hand clamps", "his hands go flat", 1.9.0: "his shuffling hand stops", "her lamp
        # hand stops", up to two words between the owner and the hand) or that is worked ("folds her hands")
        mods = 0
        while mods < 2 and h - mods - 1 >= 1 and re.fullmatch(r'[a-z]+', toks[h - mods - 1]) and \
                toks[h - mods - 1] not in DETS and toks[h - mods - 1] not in STOPS and toks[h - mods - 1] not in SUBJ and \
                (toks[h - mods - 2] in DETS or toks[h - mods - 2].endswith("'s") or toks[h - mods - 2] in HAND_ADJ or
                 re.fullmatch(r'[a-z]+(?:ing|ed)', toks[h - mods - 2])):
            mods += 1
        if HAND_PART.fullmatch(w) and h - mods and (toks[h - mods - 1] in DETS or toks[h - mods - 1].endswith("'s") or
                                                    toks[h - mods - 1] in HAND_ADJ):
            g = h - mods - 1
            while g >= 0 and (toks[g] in DETS or toks[g].endswith("'s") or toks[g] in HAND_ADJ):
                g -= 1
            before = toks[g] if g >= 0 else ''
            after = toks[h + 1] if h + 1 < len(toks) else ''
            if (before and before not in STOPS and before not in SUBJ and not before.startswith('@')) or \
                    (before in SUBJ and after and after not in STOPS and after not in ',;:.()' and after not in DETS):
                return 'hand'
    for i, w in enumerate(toks):
        if not HAND_ACT.fullmatch(w):
            continue
        prev = toks[i - 1] if i else ''
        if prev in DETS or prev.endswith("'s"):
            continue                                    # a noun ("both hands", "her tears"), not a verb
        if w in ('reaches', 'knocks', 'knock', 'raps', 'rap', 'points', 'point', 'waves', 'wave', 'beckons', 'beckon', 'gestures',
                 'gesture'):
            return 'hand'
        person = prev in SUBJ or prev.startswith('@') or re.fullmatch(r'\w+ly', prev) is not None
        j = i + 1
        while j < len(toks) and re.fullmatch(r'\w+ly', toks[j]) and toks[j] not in ('only',):
            j += 1                                      # "draws slowly the knife"
        parts = 0
        while person and j + 1 < len(toks) and toks[j] in PARTICLES and (toks[j + 1] in DETS or toks[j + 1] in OBJ_PRON
                                                                        or toks[j + 1].startswith('@')):
            j += 1                                      # "pulls off the wrap", "tears up the letter"
            parts += 1
        nxt = toks[j] if j < len(toks) else ''
        bare = w in NOUNISH and not (nxt in DETS or nxt in OBJ_PRON or nxt.startswith('@'))   # "tears run", "her eyes drop"
        if nxt in OBJ_PRON and not bare:
            if nxt == 'her' and j + 1 < len(toks) and re.fullmatch(r"[a-z]+", toks[j + 1]) and (
                    toks[j + 1] not in STOPS or BODY_OBJ.fullmatch(toks[j + 1]) or FACE_OBJ.fullmatch(toks[j + 1])):
                pass                                    # "her" + a noun: a possessive, read the noun below
            else:
                return 'hand'                           # "puts it down", "pats him"
        if bare or not nxt or nxt in STOPS or nxt in ',;:.()' or (nxt in PARTICLES and not parts):
            # no object: the subject moves by itself; who or what is it?
            k = i - 1
            while k >= 0 and (re.fullmatch(r'\w+ly', toks[k]) or toks[k] in ('then', 'once', 'twice', 'still', 'just')):
                k -= 1
            sub = toks[k] if k >= 0 else ''
            if HAND_PART.fullmatch(sub):
                return 'hand'                           # "her hand slides under the table"
            if FACE_OBJ.fullmatch(sub):
                kinds.add('face')                       # "her chin lifts", "his eyes drop"
            elif sub in SUBJ - {'and', ',', ';', ':', '('} or sub.startswith('@'):
                kinds.add('body')                       # "he slides out from under the bike", "he pulls again"
            elif sub in ('and', ','):
                # the subject of an earlier verb carries on ("her eyes close once, slowly, and open on him")
                while k >= 0 and toks[k] not in (';', '.', ':'):
                    x = toks[k]
                    if FACE_OBJ.fullmatch(x):
                        kinds.add('face')
                        break
                    if x in ('he', 'she', 'they', 'i', 'we', 'you') or x.startswith('@'):
                        kinds.add('body')
                        break
                    k -= 1
            continue                                    # else a thing that moves ("her bag slides off her lap")
        # an object: skip the determiners and read up to three words to the first stop
        obj = []
        while j < len(toks) and (toks[j] in DETS or toks[j].endswith("'s") or toks[j].startswith('@')):
            j += 1
        while j < len(toks) and len(obj) < 3 and toks[j] not in ',;:.()' and (
                (toks[j] not in STOPS and toks[j] not in PARTICLES) or (not obj and (BODY_OBJ.fullmatch(toks[j]) or FACE_OBJ.fullmatch(toks[j])))):
            if toks[j] == 'face' and obj and j + 1 < len(toks) and toks[j + 1] in ('down', 'up'):
                break                                   # "puts the phone face down"
            obj.append(toks[j])
            j += 1
        if any(FACE_OBJ.fullmatch(x) for x in obj):
            if TOUCH_VERB.fullmatch(w) and not any(x in ('breath', 'gaze', 'look', 'eyes', 'eye') for x in obj):
                return 'hand'                           # "cups her face", "slaps his cheek"
            kinds.add('face')
            continue
        if any(BODY_OBJ.fullmatch(x) for x in obj) and not TOUCH_VERB.fullmatch(w) and not any(HAND_PART.fullmatch(x) for x in obj):
            kinds.add('body')                           # "straightens her back", "pulls her knees up"
            continue
        return 'hand'
    return 'face' if 'face' in kinds else ('body' if 'body' in kinds else None)
