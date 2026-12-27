#!/usr/bin/env python3
"""Spoken-line delivery v2 and camera v2, each behind its own switch. With both switches off nothing here runs and
g40.py builds as without this module.

Switches (env, or the CLI flags `--speech v2` / `--camera v2`, which win over the env):
  SCENE_SPEECH=v2   one LINES block: the base register sentence, each line once with its delivery = one speech act (+ an
                 optional target or cause) + at most one vocal event, derived from the spec's how / by / wants / why;
                 no damping word is ever emitted (restraint stays in the face and hands); ACTION anchors the line by
                 number and seconds with no delivery words; the voice descriptor is timbre / age / accent only, printed
                 once (WHO PLAYS WHAT); a line starts >= 1.0 s after its shot's cut, its window is
                 max in half seconds, and >= 0.7 s without speech follows it; line text
                 checks are CHECK advice, the writer's words are never rewritten.
  SCENE_CAMERA=v2   one move per shot, chosen from what physically moves in the beat; 2.4.0 default: every other shot a live handheld move (`camera_style: "plan"`: the 2.3.2 moves, the rest locked); the retired micro presets
                 map to a carried move or to locked; the FORMAT regime line (the handheld line) stays as it is.

Strings: lib_r6.json. Standard library only; the g40 module binds itself here (bind) so the helpers are shared, never imported twice.
"""
import json
import math
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
_L = None
RX = {}
G = None
_SW = {'speech': None, 'camera': None}
EPS = 1e-6


# ---------------------------------------------------------------- switches and library

def bind(mod):
    global G
    G = mod


def set_switch(kind, value):
    """CLI: --speech v2 / --camera v2 (wins over the env); '' or None leaves the env in charge."""
    if value is not None and str(value).strip():
        _SW[kind] = str(value).strip().lower()


def _on(kind, env):
    v = _SW.get(kind)
    if v is None:
        v = G.r6_default(kind) if G is not None and hasattr(G, 'r6_default') else (os.environ.get(env) or '').strip().lower()
    return v == 'v2'


def speech():
    return _on('speech', 'SCENE_SPEECH')


def camera():
    return _on('camera', 'SCENE_CAMERA')


def lib():
    global _L
    if _L is None:
        if G is not None:
            G.lib()      # g40's own patterns (fill, the instants) are compiled with its library
        with open(os.path.join(HERE, 'lib_r6.json'), encoding='utf-8') as f:
            _L = json.load(f)
        import lib_overlay
        lib_overlay.apply(_L, 'lib_r6')      # the words overlay (lib_w402.json)
        _compile(_L)
    return _L


def _compile(L):
    case = {'person_to_en', 'sentence_end'}
    for k, v in L['rx'].items():
        if isinstance(v, str):
            RX[k] = re.compile(v, re.I if (k.endswith('_en') and k not in case) else 0)
        elif isinstance(v, dict):
            RX[k] = {c: re.compile(p, re.I if k.endswith('_en') else 0) for c, p in v.items()}
    C = L['camera']
    RX['ret_en'] = re.compile(C['retired_words_en'], re.I)
    RX['ret_zh'] = re.compile(C['retired_words_zh'])
    for k in ('trigger', 'fall', 'rise', 'kneel', 'sit', 'lift', 'ride', 'stand_up'):
        RX[k + '_en'] = re.compile(C[k + '_en'], re.I)
        RX[k + '_zh'] = re.compile(C[k + '_zh'])
    RX['han'] = re.compile(r'[一-鿿]')


def S(node, lg_, **kw):
    """A lib_r6 string node in language lg_, filled."""
    t = (node.get(lg_) or node.get('en') or '') if isinstance(node, dict) else (node or '')
    return G.fill(t, **kw) if kw else t


def _tx(x, lang):
    if isinstance(x, dict):
        v = x.get(lang)
        return v if isinstance(v, str) else ''
    if isinstance(x, str):
        han = bool(RX['han'].search(x))
        return x if (han == (lang == 'zh')) else ''
    return ''


def _both(x):
    """(en, zh) readings of a free-text field; a plain string goes to the language it is written in."""
    lib()
    if isinstance(x, dict):
        return (x.get('en') if isinstance(x.get('en'), str) else '') or '', (x.get('zh') if isinstance(x.get('zh'), str) else '') or ''
    if isinstance(x, str):
        return ('', x) if RX['han'].search(x) else (x, '')
    return '', ''


def half_up(x):
    return math.ceil(x * 2 - EPS) / 2.0


def half_down(x):
    return math.floor(x * 2 + EPS) / 2.0


def half_near(x):
    return math.floor(x * 2 + 0.5) / 2.0


# ---------------------------------------------------------------- speech: length and windows

def _plain_latin(w):
    """2.3.0: a transcribed word read like an English word: its diacritics dropped (mērawam -> merawam), ʿ ʾ ‘ gone."""
    w = unicodedata.normalize('NFD', w)
    return ''.join(c for c in w if not unicodedata.combining(c) and c not in 'ʿʾʼ‘')


def _syl_en(w):
    w = _plain_latin(w).lower().replace("'", '').replace('’', '')
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r'(?:[^laeiouy]es|ed|[^laeiouy]e)$', '', w)
    w = re.sub(r'^y', '', w)
    return max(1, len(re.findall(r'[aeiouy]{1,2}', w)))


def syllables(text):
    """Spoken syllables of a line: English words by the vowel-group rule, one per Han character, digits ~1.4 each."""
    n = 0
    for tok in re.findall(r"[A-Za-z\u00C0-\u024F\u1E00-\u1EFF][A-Za-z\u00C0-\u024F\u1E00-\u1EFF'’ʿʾʼ‘]*|\d+|[一-鿿]", text or ''):
        if tok.isdigit():
            n += max(1, int(round(1.4 * len(tok))))
        elif RX['han'].match(tok):
            n += 1
        else:
            n += _syl_en(tok)
    return n


def window(readings):
    """ rule 2: max(1.5 s, syllables / 3.5 + 0.5 s) in half seconds (the longer reading of the line)."""
    T_ = lib()['speech']['timing']
    s = max([syllables(r) for r in readings if r] or [0])
    return max(T_['min_window'], half_near(s / T_['syl_rate'] + T_['lag']))


def line_readings(raw):
    if isinstance(raw, dict):
        return [v for k, v in raw.items() if k in ('en', 'zh') and isinstance(v, str)]
    return [str(raw)] if raw is not None else []


def windows(b):
    """The v2 windows of a beat's lines (seconds, half-second steps)."""
    rd = b.get('_r6_lraw') or []
    out = []
    for k, (sp, line, how) in enumerate(b.lines):
        r = rd[k] if k < len(rd) and rd[k] else [line]
        out.append(window(r))
    return out


def shot_need(ws, last, tight=False):
    """The whole seconds a shot needs for its lines: 1 s of picture first, each window, 1.0 s between two lines (0.7 s
    rounded up to the half-second grid of the starts), 0.7 s after the last (2 s in the last shot unless tight)."""
    T_ = lib()['speech']['timing']
    if not ws:
        return 0
    tail = T_['tail_last'] if (last and not tight) else T_['gap']
    return int(math.ceil(T_['lead'] + sum(ws) + half_up(T_['gap']) * (len(ws) - 1) + tail - EPS))


# ---------------------------------------------------------------- speech: placing the lines in their shots

def _cut_rules():
    return G.lib()['v353']['cut']


def _events_ok(b, ts, te, first_after_opener):
    """The beat's events and acts stay inside [ts, te] with the cut margins (cut_margins' own rule)."""
    C = _cut_rules()
    head = 0.0 if first_after_opener else (b.get('_head_s') if b.get('_head_s') is not None else C['event_head'])
    # 2.4.0 (C): the parts of a density cut keep its margins
    et = b.get('_tail_s') if b.get('_tail_s') is not None else C['event_tail']
    # 2.4.2: a fight shot's key event 1.0 s before its cut (the peak 1.5 s), its look before the blow 0.3 s after it
    kt = G.cut_key_tail(b, C)
    hd = (lambda t: 0.0) if first_after_opener else (lambda t: G.cut_head(b, t, C))
    if any(t < ts + head - EPS or t > te - et + EPS for t in list(b.evs or [])):
        return False
    if any(t < ts + hd(t) - EPS or t > te - et + EPS for t in list(b.acts or [])):
        return False
    if b.key is not None and b.key > te - kt + EPS:
        return False
    if any(t > te - kt + EPS for t in G.cut_akeys(b)):
        return False
    return True


def line_syllables(b):
    """The spoken syllables of each line of a beat (the longer reading)."""
    rd = b.get('_r6_lraw') or []
    out = []
    for k, (sp, line, how) in enumerate(b.lines):
        r = rd[k] if k < len(rd) and rd[k] else [line]
        out.append(max([syllables(x) for x in r if x] or [0]))
    return out


def _tail(sc, k, n):
    T_ = lib()['speech']['timing']
    return T_['tail_last'] if k == n - 1 else T_['gap']


def _fit(sc, b, k, n, ws, ts, te, mode='pin'):
    """Line windows of shot k inside [ts, te]: each start >= the cut + 1.0 s and >= the previous end + 0.7 s (on the
    half-second grid). mode 'pin': a line with its own second (say_t, a speech verb at an instant) starts there when
    that is later; 'clamp': it starts there only as far as the room left for the rest allows (the 4.0 clamp); 'lead':
    every line as early as the rules allow. Returns (wins, overflow past te - tail, own-second moves)."""
    T_ = lib()['speech']['timing']
    lead, gap = T_['lead'], half_up(T_['gap'])
    tail = _tail(sc, k, n)
    a = ts + lead
    wins, moves = [], []
    for j, w in enumerate(ws):
        lt = b.line_t[j] if j < len(b.line_t or []) else None
        lt = float(lt) if (lt is not None and getattr(sc, 'mode', 'scene') == 'scene') else None
        st = a
        if lt is not None and mode in ('pin', 'clamp'):
            st = max(st, half_up(lt))
            if mode == 'clamp':
                rest = sum(ws[j:]) + gap * (len(ws) - 1 - j) + tail
                st = max(min(st, half_down(te - rest)), a)
        if lt is not None and abs(st - lt) > EPS:
            moves.append((lt, st))
        wins.append([st, st + w])
        a = st + w + gap
    over = (wins[-1][1] + tail - te) if wins else 0.0
    return wins, over, moves


def _squeeze(sc, k, n, wins, ws, floors, te):
    """Shorter windows (each >= its floor, tenths) from the same starts so the last ends tail before te; the later
    starts follow the shorter windows. None when even the floors do not fit."""
    T_ = lib()['speech']['timing']
    gap = half_up(T_['gap'])
    tail = _tail(sc, k, n)
    room = te - tail - wins[0][0] - gap * (len(ws) - 1)
    if sum(floors) > room + EPS:
        return None
    extra = sum(ws) - sum(floors)
    cut = sum(ws) - room
    out, a = [], wins[0][0]
    for j, (w, f) in enumerate(zip(ws, floors)):
        w2 = w - (cut * (w - f) / extra if extra > EPS else 0.0)
        w2 = max(f, math.floor(w2 * 10 + EPS) / 10.0)
        st = max(a, wins[j][0]) if j else a
        out.append([st, st + w2])
        a = st + w2 + gap
    if out[-1][1] + tail > te + EPS:
        a = wins[0][0]
        out = []
        for w2 in [max(f, math.floor((w - (cut * (w - f) / extra if extra > EPS else 0.0)) * 10 + EPS) / 10.0) for w, f in zip(ws, floors)]:
            out.append([a, a + w2])
            a += w2 + gap
        if out[-1][1] + tail > te + EPS:
            return None
    return out


def place_lines(sc, beats, mins, ws_all):
    """. Every line starts >= 1.0 s after its shot's cut, from its own second when the writer gives one,
    and >= 0.7 s without speech follows it (2 s in the last shot). A line with no room: a line at the cut + 1 s opens
    its shot earlier (the cut before moves earlier, in half seconds: never the 0.5 s opener's cut; the shot before keeps
    >= 1.5 s, its lines and its events' margins), else the cut after moves later; a line pinned to its own second takes
    the cut after first. What still has no room is squeezed: windows down to a brisk pace (syllables / 4.5 + 0.3 s),
    then the pinned line moves earlier, then windows down to 1.0 s; each squeeze is a CHECK -ROOM. Sets b.windows."""
    lib()
    T_ = lib()['speech']['timing']
    CK = lib()['checks']
    n = len(beats)
    op = 1 if (n > 1 and beats[0].get('opener_shot')) else 0
    scene = getattr(sc, 'mode', 'scene') == 'scene'
    squeezed = []      # (line n, shot k, the full window, the shortened one)

    def placed(j, ts, te):
        """The best plain placement of shot j's lines in [ts, te] (pin, then clamp): (wins, over, moves)."""
        w1 = _fit(sc, beats[j], j, n, ws_all[j], ts, te, 'pin')
        if w1[1] <= EPS:
            return w1
        w2 = _fit(sc, beats[j], j, n, ws_all[j], ts, te, 'clamp')
        return w2 if w2[1] <= EPS else w1

    def ok(j, ts, te):
        if te - ts < T_['min_shot'] - EPS or not _events_ok(beats[j], ts, te, j == op):
            return False
        return not ws_all[j] or placed(j, ts, te)[1] <= EPS

    for k, b in enumerate(beats):
        ws = ws_all[k]
        if not ws:
            b.windows = []
            continue
        n0 = sum(len(x.lines or []) for x in beats[:k])     # the ledger numbers of this shot's lines start at n0 + 1
        wins, over, moves = _fit(sc, b, k, n, ws, float(b.ts), float(b.te), 'pin')
        if over > EPS and scene and n > 1 and 'F-CUT' not in sc.keep:
            pinned = wins[0][0] > float(b.ts) + T_['lead'] + EPS
            for side in (('after', 'before') if pinned else ('before', 'after')):
                d = half_up(over)
                if side == 'before' and k > op:
                    p = beats[k - 1]
                    nts = float(b.ts) - d
                    w_, o_, _ = _fit(sc, b, k, n, ws, nts, float(b.te), 'pin')
                    if o_ <= EPS and ok(k - 1, float(p.ts), nts):
                        sc.fixes.append(('cut %d|%d' % (k, k + 1), 'S-CUT', 'cut at %s s' % G.fmt_t(b.ts),
                                         G.fill(CK['cut_moved']['en'], k1=k, k2=k + 1, c0=G.fmt_t(b.ts), c1=G.fmt_t(nts), n=n0 + 1)))
                        p.te = G.num_t(nts)
                        b.ts = G.num_t(nts)
                        if ws_all[k - 1]:
                            pw, _, _ = placed(k - 1, float(p.ts), float(p.te))
                            p.windows = [(G.num_t(x), G.num_t(y)) for x, y in pw]
                        break
                if side == 'after' and k < n - 1:
                    q = beats[k + 1]
                    nte = float(b.te) + d
                    w_, o_, _ = _fit(sc, b, k, n, ws, float(b.ts), nte, 'pin')
                    if o_ <= EPS and ok(k + 1, nte, float(q.te)):
                        sc.fixes.append(('cut %d|%d' % (k + 1, k + 2), 'S-CUT', 'cut at %s s' % G.fmt_t(b.te),
                                         G.fill(CK['cut_moved']['en'], k1=k + 1, k2=k + 2, c0=G.fmt_t(b.te), c1=G.fmt_t(nte), n=n0 + 1)))
                        b.te = G.num_t(nte)
                        q.ts = G.num_t(nte)
                        break
            wins, over, moves = _fit(sc, b, k, n, ws, float(b.ts), float(b.te), 'pin')
        if over > EPS:
            ts, te = float(b.ts), float(b.te)
            syl = line_syllables(b)
            brisk = [max(T_['squeeze_min_window'], math.ceil((s / 4.5 + 0.3) * 10 - EPS) / 10.0) for s in syl]
            floor1 = [T_['squeeze_min_window']] * len(ws)
            got, what = None, ''
            for mode, floors in (('pin', brisk), ('clamp', ws), ('clamp', brisk), ('lead', floor1)):
                w0, o0, mv0 = _fit(sc, b, k, n, ws, ts, te, mode)
                if o0 <= EPS:
                    got, moves = w0, mv0
                    break
                sq = _squeeze(sc, k, n, w0, ws, floors, te)
                if sq is not None:
                    got, moves = sq, [(lt, st) for (lt, _), (st, _) in zip(mv0, sq)] if mv0 else []
                    what = 'the windows shortened to %s s' % ', '.join(G.fmt_t(y - x) for x, y in sq)
                    break
            if got is None:
                # nothing fits: 1 s of picture first, 1.0 s windows, the tail is what is left
                a = ts + T_['lead']
                got = []
                for j in range(len(ws)):
                    got.append([a, min(a + T_['squeeze_min_window'], te)])
                    a += T_['squeeze_min_window'] + half_up(T_['gap'])
                moves = []
                what = 'the windows shortened to 1 s and the line runs to %s s' % G.fmt_t(got[-1][1])
            wins = got
            if what:
                for j, w in enumerate(ws):
                    if abs((wins[j][1] - wins[j][0]) - w) > EPS:
                        if 'runs to' in what:
                            sc.checks.append(('shot %d' % (k + 1), 'S-ROOM', G.fill(CK['room']['en'], n=n0 + j + 1, k=k + 1, ts=G.fmt_t(ts),
                                                                                     te=G.fmt_t(te), w=G.fmt_t(w), what=what)))
                        else:
                            squeezed.append((n0 + j + 1, k + 1, w, wins[j][1] - wins[j][0]))
        for j, (st, _) in enumerate(wins):
            lt = b.line_t[j] if (scene and j < len(b.line_t or [])) else None
            if lt is None or abs(st - float(lt)) <= EPS:
                continue
            lt = float(lt)
            sc.fixes.append(('shot %d line' % (b.i + 1), 'S-TIMING', 'the line at %s s' % G.fmt_t(lt),
                             '%s s, 1 s or more after its cut (%s–%s s)' % (G.fmt_t(st), G.fmt_t(b.ts), G.fmt_t(b.te))))
            sc.tmap.append((b.i, float(lt), float(st), "the line's window"))
        b.windows = [(G.num_t(x), G.num_t(y)) for x, y in wins]
    if squeezed:
        # one CHECK for the lines whose windows were shortened
        sc.checks.append(('lines ' + ', '.join(str(x[0]) for x in squeezed), 'S-ROOM', G.fill(
            CK['room_some']['en'], ns=', '.join(str(x[0]) for x in squeezed), ks=', '.join(str(x[1]) for x in squeezed),
            d0=G.fmt_t(min(x[2] - x[3] for x in squeezed)), d1=G.fmt_t(max(x[2] - x[3] for x in squeezed)))))
    return beats


# ---------------------------------------------------------------- speech: the delivery of one line

def _split(text, lang):
    return [x.strip() for x in re.split(RX['sep_' + lang], text or '') if x and x.strip()]


def _strip_damp(seg, lang):
    """(the segment without its damping words, [the damping words found])."""
    rx = RX['damp_' + lang]
    found = [m.group(0).strip() for m in rx.finditer(seg) if m.group(0).strip()]
    rest = rx.sub(' ', seg)
    if lang == 'en':
        rest = re.sub(r'\s+', ' ', rest).strip(' ,;-')
        for _ in range(3):
            rest = re.sub(r'^(?:and|but|yet|then|almost|very|a little|a bit|too|so|quite|now)\b\s*', '', rest, flags=re.I).strip(' ,;-')
            rest = re.sub(r'\s*\b(?:and|but|yet|now)$', '', rest, flags=re.I).strip(' ,;-')
    else:
        rest = re.sub(r'\s+', '', rest)
        for _ in range(3):
            rest = re.sub(r'^[而又却、，地的着很这回]+|[而又却、，地的很]+$', '', rest)
    return rest, found


def _manner_of(seg, lang):
    """The writer's live manner words in a segment (at most two), as written."""
    ms = [m.group(0) for m in RX['manner_' + lang].finditer(seg)]
    if not ms:
        return ''
    if lang == 'en':
        if len(seg.split()) <= 6 and not RX['cause_en'].search(seg):
            return seg
        return ' and '.join(ms[:2])
    ms = ms[:2]
    return ms[0] if (len(ms) == 1 or len(ms[0]) > 2 or len(ms[1]) > 2) else (ms[0] + '又' + ms[1])


def _classify(text, lang):
    """One reading of `how` -> {'act', 'events': [(key, src)], 'manner': [..], 'causes': [..], 'dirs': [..], 'both',
    'damp': [..]}."""
    out = {'act': None, 'events': [], 'manner': [], 'causes': [], 'dirs': [], 'both': False, 'damp': [], 'persons': []}
    if not text:
        return out
    if RX['both_' + lang].search(text):
        out['both'] = True
    for seg in _split(text, lang):
        rest, found = _strip_damp(seg, lang)
        out['damp'] += found
        if not rest:
            continue
        if RX['person_to_' + lang].search(rest):
            out['persons'].append(rest)
            continue
        if lang == 'zh' and RX['both_zh'].search(rest) and len(rest) <= 8:
            continue
        hit = False
        probe = RX['damp_' + lang].sub(' ', seg)     # the damping words out, the connectors kept ("then nothing")
        if out['act'] is None:
            for key in lib()['speech']['act_order'] + ['tells']:
                if RX['acts_' + lang][key].search(probe):
                    out['act'] = key
                    hit = True
                    break
        for key in lib()['speech']['event_order']:
            m = RX['events_' + lang][key].search(probe)
            if m:
                src = m.groupdict().get('src') if m.groupdict() else None
                out['events'].append((key, src))
                hit = True
        if hit:
            mn = _manner_of(rest, lang) if lang == 'zh' else ' and '.join(m.group(0) for m in list(RX['manner_en'].finditer(rest))[:2])
            if mn:
                out['manner'].append(mn)
            continue
        if RX['cause_' + lang].search(rest) or (lang == 'zh' and re.match(r'^对(?!他|她|大家|着)[一-鿿]{1,6}说$', rest)):
            if RX['dir_' + lang].search(rest) or (lang == 'zh' and re.match(r'^对(?!他|她|大家|着)[一-鿿]{1,6}说$', rest)):
                out['dirs'].append(rest)
            else:
                out['causes'].append(rest)
            continue
        mn = _manner_of(rest, lang)
        if mn:
            out['manner'].append(mn)
    return out


def _zh_adv(m):
    """A ZH manner word as an adverb before the act: 干巴巴的 -> 干巴巴地; 唱腔 -> 用唱腔."""
    if RX['manner_noun_zh'].search(m):
        return '用' + m
    if m.endswith('地'):
        return m
    if m.endswith('的'):
        return m[:-1] + '地'
    return m + '地'


def _by_source(sc, ln, vb, lang):
    """The beat's `by` as a source of the line's delivery when it is the speaker's own act within the line's seconds:
    ('speech', act, text) for a speech verb ("at 5s she asks it to the road, not to him": the rest is read like a `how`),
    ('cause', None, clause) for any other act ("at 24s he folds his hands on the open ledger" -> "while he folds his
    hands on the open ledger" / "说的时候把双手交叠放在摊开的账本上"), else None."""
    RXL = lib()['rx']
    sp = ln.get('speaker') or ln.get('who')
    if not vb or not sp or vb.get('actor') != sp or not vb.get('by'):
        return None
    txt = _tx(vb['by'], lang)
    if not txt:
        return None
    t = G.AC.act_time(' '.join(_both(vb['by'])))
    a, b = ln.get('a'), ln.get('b')
    if t is None or a is None or b is None or not (float(a) - 1.0 - EPS <= t <= float(b) + EPS):
        return None
    s = RX['by_time_' + lang].sub('', txt.strip(), 1)
    s = RX['by_subj_' + lang].sub('', s, 1).strip()
    if not s:
        return None
    if lang == 'en':
        m = RX['by_speech_en'].match(s)
        if m:
            return ('speech', RXL['by_verb_act'].get(m.group(1).lower()), m.group(2))
        fc = re.split(r'[,;]|\s+and\s+', s, 1)[0]
        fc, _ = _strip_damp(fc, 'en')
        if not fc or len(fc.split()) > 10:
            return None
        pr = sc.P(sp).get('pronoun') or 'they'
        return ('cause', None, G.fill(RXL['while_en'], clause='%s %s' % (pr, fc)))
    fc = re.split(r'[，；,;]', s, 1)[0]
    if fc.startswith('边说边'):
        return ('cause', None, fc) if len(fc) <= 18 else None
    m = RX['by_speech_zh'].search(fc)
    if m:
        return ('speech', RXL['by_verb_act'].get(m.group(0)), s)
    fc, _ = _strip_damp(fc, 'zh')
    if not fc or len(fc) > 16:
        return None
    return ('cause', None, G.fill(RXL['while_zh'], clause=fc))


def delivery(sc, ln, b, lang, vb=None):
    """The v2 delivery of one ledger line: {'items': str (the parenthesis body without the language), 'act', 'event',
    'damp': [the writer's damping words dropped], 'both': bool}. One speech act (+ target / cause) + at most one vocal
    event; never a damping word; never an emotion the writer did not write."""
    SP = lib()['speech']
    how = ln.get('how')
    en, zh = _both(how)
    given = bool((en or zh).strip())
    cl = {'en': _classify(en, 'en'), 'zh': _classify(zh, 'zh')}
    me = cl[lang] if (en if lang == 'en' else zh) else cl['zh' if lang == 'en' else 'en']
    own_lang = lang if (en if lang == 'en' else zh) else ('zh' if lang == 'en' else 'en')
    act = cl['en']['act'] or cl['zh']['act']
    evs = cl['en']['events'] + cl['zh']['events']
    ev = None
    for key in SP['event_order']:
        hits = [e for e in evs if e[0] == key]
        if hits:
            src = next((s for k_, s in cl[lang]['events'] if k_ == key and s), None) or next((s for k_, s in hits if s), None)
            ev = (key, src)
            break
    words = (ln.get('words') or '').strip()
    typ = getattr(b, 'type', None) or 'default'
    # the beat's `by` (the speaker's own act at the line's seconds) when `how` gives no target or cause of its own
    by_src = _by_source(sc, ln, vb, lang) if not (me['causes'] or me['dirs']) or own_lang != lang else None
    if by_src and by_src[0] == 'speech':
        cb = _classify(by_src[2], lang)
        act = act or by_src[1]
        if own_lang != lang:
            me, own_lang = dict(cb, manner=cb['manner']), lang
        else:
            me = dict(me, causes=me['causes'] + cb['causes'], dirs=me['dirs'] + cb['dirs'], manner=me['manner'] or cb['manner'])
        if ev is None:
            for key in SP['event_order']:
                hits = [e for e in cb['events'] if e[0] == key]
                if hits:
                    ev = hits[0]
                    break
        given = True
    elif by_src and by_src[0] == 'cause':
        if own_lang != lang:
            me, own_lang = dict(me, manner=[], causes=[], dirs=[]), lang
        me = dict(me, causes=list(me['causes']) + [by_src[2]])
    # the speaker's own beat `wants`, when nothing above names the act
    if act is None and vb is not None and vb.get('actor') == (ln.get('speaker') or ln.get('who')) and vb.get('wants'):
        wen, wzh = _both(vb.get('wants'))

        def pos_hit(rx, s, neg):
            m = rx.search(s or '')
            return bool(m) and not RX[neg].search(s[:m.start()])     # "without begging", 不求人: no act
        for key, rx in RX['wants_acts_en'].items():
            if pos_hit(rx, wen, 'wants_neg_en') or pos_hit(RX['wants_acts_zh'][key], wzh, 'wants_neg_zh'):
                act = key
                break
    td = SP['type_default'].get(typ) or SP['type_default']['default']
    extra_cause = None
    if not given:
        if td[1]:
            if td[1] == 'dry':
                me = dict(me, manner=[S(SP['type_words']['dry'], lang)])
                own_lang = lang
            else:
                extra_cause = S(SP['type_words'][td[1]], lang)
        if td[2] and ev is None:
            ev = (td[2], None)
    if act is None:
        act = 'asks' if words.rstrip().endswith('?') else td[0]
    both = cl['en']['both'] or cl['zh']['both']
    to = ln.get('addressee') if 'addressee' in ln else ln.get('to')
    obj = 'them'
    if to and not both:
        obj = SP['obj'].get(sc.P(to).get('pronoun') or 'they', 'them')
    sp = ln.get('speaker') or ln.get('who')
    self_ = SP['self'].get(sc.P(sp).get('pronoun') or 'they', 'themselves') if sp else 'themselves'
    manner = [m for m in (me['manner'] if own_lang == lang else [])][:2]
    causes = list(me['causes'] if own_lang == lang else [])
    dirs = list(me['dirs'] if own_lang == lang else [])
    if extra_cause:
        causes.append(extra_cause)
    sep = S(SP['item_sep'], lang)
    if lang == 'en':
        if act in ('tells', 'asks', 'answers') and dirs:
            phrase = S(SP['acts'][{'tells': 'says_dir', 'asks': 'asks_dir', 'answers': 'answers_dir'}[act]], 'en', dir=dirs[0])
            rest_c = dirs[1:] + causes
        else:
            phrase = S(SP['acts'][act], 'en', obj=obj, self=self_)
            rest_c = dirs + causes
        mtxt = ' and '.join(manner[:2]) if manner else ''
        parts = [phrase] + ([mtxt] if mtxt else []) + rest_c[:2]
        body = sep.join(p for p in parts if p)
    else:
        adv = _zh_adv(manner[0]) if manner else ''
        said = [c for c in causes if re.search(r'说(?:出来|出口|了)?$', c)]
        if act in ('tells', 'asks', 'answers') and dirs:
            d0 = dirs[0] if re.search(r'(?:说|问|回答|喊)(?:出来|出口|了)?$', dirs[0]) else \
                S(SP['acts'][{'tells': 'says_dir', 'asks': 'asks_dir', 'answers': 'answers_dir'}[act]], 'zh', dir=dirs[0])
            phrase = adv + d0
            rest_c = dirs[1:] + causes
        elif act == 'tells' and said:
            phrase = adv + said[0]
            rest_c = dirs + [c for c in causes if c is not said[0]]
        else:
            phrase = adv + S(SP['acts'][act], 'zh', obj='', self='')
            rest_c = dirs + causes
        body = sep.join(p for p in [phrase] + rest_c[:2] if p)
    evt = ''
    if ev:
        key, src = ev
        if key == 'noise':
            if lang == 'en':
                srcw = src if (src and not RX['han'].search(src)) else 'the place'
                evt = S(SP['events']['noise'], 'en', src=('the ' + srcw) if not srcw.startswith('the ') else srcw)
            else:
                srcw = src if (src and RX['han'].search(src)) else '周围'
                evt = S(SP['events']['noise'], 'zh', src=srcw)
        else:
            evt = S(SP['events'][key], lang)
    if evt:
        body += S(SP['event_sep'], lang) + evt
    damp = cl['en']['damp'] if lang == 'en' else cl['zh']['damp']
    return {'items': body, 'act': act, 'event': ev[0] if ev else None, 'damp': damp, 'both': both, 'given': given,
            'how': (en if lang == 'en' else zh) or en or zh}


def _to_text(sc, ln, beat_av, both, lang):
    SP = lib()['speech']
    sp = ln.get('speaker') or ln.get('who')
    to = ln.get('addressee') if 'addressee' in ln else ln.get('to')
    tos = [to] if to and to != sp else []
    if both and beat_av is not None:
        # "to both of them": the addressee and the other person of the exchange (the latest earlier speaker present),
        # else the next person present
        pres = [p for p in beat_av.get('present') or [] if p != sp and p in sc.people and not sc.is_animal(p)
                and p not in (beat_av.get('inert') or [])]
        before = [x.get('speaker') or x.get('who') for x in (sc.av or {}).get('lines') or [] if x['n'] < ln['n']]
        for p in list(reversed(before)) + pres:
            if len(tos) >= 2:
                break
            if p and p in pres and p not in tos:
                tos.append(p)
    if not tos:
        return ''
    return S(SP['row_to'], lang, to=S(SP['to_and'], lang).join(sc.label(x) for x in tos))


def _variety(sc, lang):
    """The base register's language: American English unless a speaker's voice names an accent of its own."""
    SP = lib()['speech']
    av = sc.av or {}
    langs = [x.get('lang') or {} for x in av.get('lines') or []]
    names = [(l.get('en') if isinstance(l, dict) else l) or 'English' for l in langs]
    main = max(set(names), key=names.count) if names else 'English'
    if main != 'English':
        zh = G.lib()['delivery']['languages'].get(main, main)
        return S(SP['variety_lang'], lang, lang=main if lang == 'en' else zh), main
    accents = False
    for x in av.get('lines') or []:
        sp = x.get('speaker') or x.get('who')
        en, zh = _both(sc.P(sp).get('voice')) if sp else ('', '')
        if re.search(r'accent|drawl|burr|lilt|brogue|vowels|\bEnglish\b|British|Irish|Scottish|Welsh|Received', en) or \
                re.search(r'口音|腔|英音|英国英语|伦敦英语|爱尔兰英语', zh):
            accents = True
            break
    return S(SP['variety_accents' if accents else 'variety_us'], lang), main


def lines_block(sc, lang):
    """LINES — the base register sentence, then one row per line (each line once, with its delivery)."""
    SP = lib()['speech']
    av = sc.av
    var, main = _variety(sc, lang)
    rows = [S(SP['title'], lang, variety=var)]
    bmap = {d.get('i'): d for d in av['beats']}
    sc.r6_deliveries = {}
    for ln in av['lines']:
        b = sc.beats[ln['beat']] if isinstance(ln.get('beat'), int) and ln['beat'] < len(sc.beats) else None
        d = delivery(sc, ln, b, lang, bmap.get(ln.get('beat')))
        sc.r6_deliveries[ln['n']] = d
        items = d['items']
        lg = (ln.get('lang') or {}).get('en') if isinstance(ln.get('lang'), dict) else None
        lgw = (ln.get('lang') or {}).get(lang) if isinstance(ln.get('lang'), dict) else None
        if lang == 'zh':
            items = S(SP['in_lang'], 'zh', lang=lgw or '英语') + S(SP['item_sep'], 'zh') + items
        elif lg and lg != main:
            items = S(SP['in_lang'], 'en', lang=lg) + S(SP['item_sep'], 'en') + items
        sp = ln.get('speaker') or ln.get('who') or '?'
        if ln.get('vo'):
            shots = ln.get('shots') or [ln.get('shot')]
            sw = G.AC._shots_word(shots, lang)
            txt = S(SP['row_vo'], lang, n=ln['n'], shots=sw, a=G.fmt_t(ln['a']), b=G.fmt_t(ln['b']), who=ln.get('label') or sc.label(sp),
                    items=items, words=ln['words'], lb='{', rb='}')
        else:
            to = _to_text(sc, ln, bmap.get(ln.get('beat')), d['both'], lang)
            txt = S(SP['row'], lang, n=ln['n'], k=ln.get('shot'), a=G.fmt_t(ln['a']), b=G.fmt_t(ln['b']), who=ln.get('label') or sc.label(sp),
                    to=to, items=items, words=ln['words'], lb='{', rb='}')
        rows.append(G.zh_space(txt) if lang == 'zh' else txt)
    return '\n'.join(rows)


def anchor(sc, b, k, sp, line, a, e, vo):
    """ACTION: the line anchored by number and seconds, no delivery words."""
    SP = lib()['speech']
    vl = (getattr(sc, 'av_line', None) or {}).get((b.i, k))
    n = vl['n'] if vl else k + 1
    key = 'anchor_vo' if vo else 'anchor'
    who = G.speaker_label(sc, sp) if hasattr(G, 'speaker_label') else sc.label(sp)     # ACTION and LINES alike
    return S(SP[key], sc.lang, a=a, b=e, who=who, n=n, line=line, lb='{', rb='}')


# ---------------------------------------------------------------- speech: the voice descriptor

def _voice_one(text, lang, age):
    if not text:
        return ''
    keep = []
    for seg in _split(text, lang):
        if lang == 'en':
            s2 = RX['voice_drop_en'].sub(' ', seg)
            if not RX['voice_keep_en'].search(s2):
                continue
            s2 = RX['voice_damp_en'].sub(' ', s2)
            s2 = re.sub(r'\s+', ' ', s2).strip(' ,;-')
            for _ in range(3):
                s2 = re.sub(r'^(?:and|but|with|a|an)\s+(?=and\b|but\b|,)', '', s2).strip()
                s2 = re.sub(r'\b(?:and|but)\s*$', '', s2).strip(' ,')
                s2 = re.sub(r'^(?:and|but)\s+', '', s2).strip()
                s2 = re.sub(r'\b(an?)\s+(?:and\s+)+', r'\1 ', s2)
                s2 = re.sub(r'\b(an?)\s+,', r'\1', s2)
            s2 = re.sub(r'\ba (?=[aeiou])', 'an ', re.sub(r'\ban (?=[^aeiou\W])', 'a ', s2))
            if not s2 or RX['voice_generic_en'].match(s2) or not RX['voice_keep_en'].search(s2):
                continue
            keep.append(s2)
        else:
            if not RX['voice_keep_zh'].search(seg):
                continue
            s2 = RX['voice_damp_zh'].sub('', seg)
            s2 = re.sub(r'^[而又、，地的着]+|[而又、，地的着]+$', '', s2)
            if not s2 or not RX['voice_keep_zh'].search(s2):
                continue
            keep.append(s2)
    out = (', ' if lang == 'en' else '，').join(keep)
    if age and out:
        if lang == 'zh' and not RX['age_given_zh'].search(out):
            out = age + '，' + out
        elif lang == 'en' and not RX['age_given_en'].search(out):
            out = out + ', ' + S(lib()['voice']['age_en'], 'en', age=age)
    return out


def _age(P, lang):
    for f in ('anchor', 'ref'):
        en, zh = _both(P.get(f))
        if lang == 'zh' and zh:
            m = RX['age_zh'].search(zh)
            if m:
                return m.group('age')
        if lang == 'en' and en:
            m = RX['age_en'].search(en)
            if m:
                return m.group('age')
    return ''


def voice(sc, tag):
    """{'en', 'zh'}: the bible voice kept to timbre, age and accent (no volume, pace or never-raised words)."""
    P = sc.P(tag)
    v = P.get('voice')
    if not v:
        return v
    en, zh = _both(v)
    out = {}
    PA = G.state_person(sc, tag) if hasattr(G, 'state_person') else P     # the state's age, not the base one
    if en:
        out['en'] = _voice_one(en, 'en', _age(PA, 'en'))
    if zh:
        out['zh'] = _voice_one(zh, 'zh', _age(PA, 'zh'))
    if not any(out.values()):
        return None
    return out


# ---------------------------------------------------------------- speech: advice

def speech_checks(sc):
    """CHECK advice only: line text (> 8 words, "…", two or more sentences, a mid-line dash), the writer's damping
    words in `how`, and a voice descriptor that carries volume or pace. Grouped by code past three."""
    if not getattr(sc, 'av', None):
        return
    CK = lib()['checks']
    out = []
    for ln in sc.av['lines']:
        w = (ln.get('words') or '').strip()
        n = ln['n']
        nw = len(re.findall(r"[A-Za-z0-9][\w'’-]*", w)) if not RX['han'].search(w) else len(RX['han'].findall(w)) // 2
        if nw > 8:
            out.append(('line %d' % n, 'S-LONG', G.fill(CK['long']['en'], n=n, w=nw)))
        if RX['ellipsis'].search(w):
            out.append(('line %d' % n, 'S-ELLIPSIS', G.fill(CK['ellipsis']['en'], n=n)))
        k = len(RX['sentence_end'].findall(w)) + 1
        if k >= 2:
            out.append(('line %d' % n, 'S-SENTENCES', G.fill(CK['sentences']['en'], n=n, k=k)))
        if RX['dash_mid'].search(w.rstrip('—- ')):
            out.append(('line %d' % n, 'S-DASH', G.fill(CK['dash']['en'], n=n)))
        bb = sc.beats[ln['beat']] if isinstance(ln.get('beat'), int) and ln['beat'] < len(sc.beats) else None
        vb = sc.av['beats'][ln['beat']] if isinstance(ln.get('beat'), int) and ln['beat'] < len(sc.av['beats']) else None
        d = delivery(sc, ln, bb, sc.lang, vb)
        if d and d['damp']:
            out.append(('line %d' % n, 'S-DAMP', G.fill(CK['damp']['en'], n=n, how=d['how'], words=', '.join('"%s"' % x for x in d['damp']),
                                                         got=d['items'])))
    seen = set()
    for ln in sc.av['lines']:
        sp = ln.get('speaker') or ln.get('who')
        if not sp or sp in seen:
            continue
        seen.add(sp)
        v = sc.P(sp).get('voice')
        if not v:
            continue
        got = voice(sc, sp) or {}
        src = G.T(v, sc.lang)
        new = got.get(sc.lang) or ''
        if src and new != src:
            out.append(('%s voice' % sp, 'S-VOICE', G.fill(CK['voice']['en'], who=sp, voice=src, got=new)))
    # 2.2.0: a damping word in the bible voice of someone in the scene who has no line here is flagged too (the bible is
    # fixed once, before a clip where they speak prints it)
    for p in list(getattr(sc, 'cast', []) or []) + list(getattr(sc, 'extras', []) or []):
        if p in seen or not sc.P(p).get('voice'):
            continue
        seen.add(p)
        got = voice(sc, p) or {}
        src = G.T(sc.P(p).get('voice'), sc.lang)
        new = got.get(sc.lang) or ''
        if src and new != src:
            out.append(('bible %s voice' % p, 'S-VOICE', G.fill(CK['voice']['en'], who=p, voice=src, got=new)))
    by = {}
    for x in out:
        by.setdefault(x[1], []).append(x)
    for code, xs in by.items():
        if len(xs) > 3:
            sc.checks.append((', '.join(x[0] for x in xs), code, '%s (and %d more like it)' % (xs[0][2], len(xs) - 1)))
        else:
            sc.checks.extend(xs)


# ---------------------------------------------------------------- camera v2: choosing one move per shot

FACE_CLASSES = ('face', 'shoulder', 'profile', 'low', 'through', 'depth', 'two')
RANK = {'follow': 0, 'carry': 1, 'pull': 2, 'push': 3, 'pass': 4}


def _travel(sc, tag, ts, te):
    """(steps travelled by tag inside [ts, te], the move that overlaps most)."""
    blk = sc.blk
    if not blk:
        return 0.0, None
    step = float(blk.G.get('step_m') or lib()['camera']['step_m'])
    tot, best = 0.0, None
    for m in blk.moves:
        if m['who'] != tag:
            continue
        if hasattr(blk, 'move_slide') and blk.move_slide(m):
            continue        # 2.3.0: a chair edged closer, still seated, is no walk to follow
        a, e = max(ts, m['t0']), min(te, m['t1'])
        if e <= a:
            continue
        frac = (e - a) / max(EPS, m['t1'] - m['t0'])
        tot += m['dist'] * frac
        if best is None or (e - a) > best[0]:
            best = (e - a, m)
    return tot / step, (best[1] if best else None)


def _subj_clause(sc, b, fc, subj):
    """Is the first clause of a timed event the framed subject's own act?"""
    tags = re.findall(r'@[A-Za-z0-9_]+', fc)
    if tags:
        return tags[0] == subj
    return b.who == subj


def _carry(sc, b, subj, A):
    lib()
    ts, te = float(b.ts), float(b.te)
    if sc.regime == 'handheld' and 'hit' in b.needs and b['with']:
        t = float(G.contact_t(b))
        recv = G.contact_on(b)
        attacker = b['with'] if recv == b.who else b.who
        if ts + 0.3 <= t <= te - 0.3 and subj in (attacker, recv) and recv in sc.people and attacker in sc.people:
            return {'kind': 'carry', 'move': 'swing', 'carrier': 'blow', 'who': attacker, 'near': recv, 't': t, 'subj': subj}
    pj = b.get('throw')
    if sc.regime == 'handheld' and isinstance(pj, dict):
        t = float(pj.get('t0', ts + 1))
        if ts + 0.3 <= t <= te - 0.3 and pj.get('to'):
            th = sc.label(pj.get('thing')) if pj.get('thing') in sc.things else (sc.T(pj.get('thing')) or '')
            if th:
                return {'kind': 'carry', 'move': 'swing', 'carrier': 'thing', 'thing': th, 'who': pj.get('from') or b.who,
                        'near': pj.get('to'), 't': t, 'subj': subj, 'motion': 'throw'}
    for text, lg in ((b.do_c or '', 'en'), (b.do_z or '', 'zh')):
        if not text or (lg == 'en' and RX['han'].search(text)):
            continue
        for t, body in G.timed_clauses(text):
            if not (ts + 0.3 <= t <= te - 0.3):
                continue
            fc = G.first_clause(body)
            if not _subj_clause(sc, b, fc, subj):
                continue
            if RX['rise_' + lg].search(fc):
                if RX['lift_' + lg].search(fc) and b.thing:
                    return {'kind': 'carry', 'move': 'rise', 'carrier': 'thing', 'thing': b.thing, 'who': subj, 't': t,
                            'subj': subj, 'motion': 'lifts'}
                # a lift with no thing to carry ("her hand rises to the knot of her hair") and a
                # rise of someone the blocking already has on their feet are no stand-up: no "@della stands up" move
                if not RX[('stand_up_' + lg)].search(fc):
                    continue
                blk = getattr(sc, 'blk', None)
                if blk is not None and hasattr(blk, 'pose') and subj in getattr(blk, 'tags', []):
                    try:
                        before = blk.pose(subj, max(0.0, t - 0.3))
                    except Exception:
                        before = None
                    if before == 'stands':
                        continue
                return {'kind': 'carry', 'move': 'rise', 'carrier': 'body', 'who': subj, 't': t, 'subj': subj, 'motion': 'stands'}
            if RX['fall_' + lg].search(fc):
                mo = 'kneels' if RX['kneel_' + lg].search(fc) else ('sits' if RX['sit_' + lg].search(fc) else 'falls')
                return {'kind': 'carry', 'move': 'drop', 'carrier': 'body', 'who': subj, 't': t, 'subj': subj, 'motion': mo}
    return None


def _candidate_base(sc, b, A):
    C = lib()['camera']
    cls = A.get('class')
    if cls in ('pov', 'insert', 'mirror', 'wide') or b.size in ('insert', 'wide'):
        return None
    subj = b.get('fwho') or b.who
    if not subj or subj not in sc.people:
        return None
    ts, te = float(b.ts), float(b.te)
    d = te - ts
    # 1. the subject travels two steps or more (walks, runs, rides) inside the shot: follow / lead / track at their pace
    if sc.blk and subj in sc.blk.tags and b.setup in sc.blk.setups:
        steps, mv = _travel(sc, subj, ts, te)
        if mv is not None and (steps >= C['min_follow_steps'] or (mv.get('run') and steps >= 1.0)):
            mo = sc.blk.motion(b.setup, subj, ts, te)
            if mo:
                var = 'behind' if mo['dir'] == 'away' else ('lead' if mo['dir'] == 'toward' else 'along')
                if cls == 'high':
                    var = 'turn'      # a set-up high above the people follows by turning with them, never by walking
                how_en, how_zh = _both(mv.get('how'))
                pace = 'run' if mv.get('run') else ('ride' if (RX['ride_en'].search(how_en) or RX['ride_zh'].search(how_zh)) else 'walk')
                return {'kind': 'follow', 'var': var, 'who': subj, 't0': max(ts, mv['t0']), 't1': mv['t1'], 'pace': pace,
                        'stops': mv['t1'] < te - 0.3 and not mv.get('exit'), 'set_off': mv['t0'] > ts + 0.3, 'subj': subj,
                        'steps': round(steps, 1)}
    elif not sc.blk and ('walk' in b.needs or 'run' in b.needs) and b.who == subj:
        return {'kind': 'follow', 'var': 'along', 'who': subj, 't0': ts, 't1': te, 'pace': 'run' if 'run' in b.needs else 'walk',
                'stops': False, 'set_off': False, 'subj': subj}
    # 2. a big body or object motion at a known second: rise / drop / swing with it
    c = _carry(sc, b, subj, A)
    if c:
        if sc.regime == 'smooth' and c['move'] == 'swing':
            c = None
        else:
            return c
    if cls not in FACE_CLASSES or d < C['min_push_shot'] - EPS:
        return None
    if sc.blk and subj in sc.blk.tags and _travel(sc, subj, ts, te)[0] >= 0.5:
        return None
    # 3. a reveal: a slow pull-back until the partner is in the frame too
    frame = G.frame_present(sc, b, A) or []
    other = b['with'] if (b['with'] and b['with'] in frame and b['with'] != subj and b['with'] in sc.people) else None
    if b.type == 'reveal' and other and b.size in ('chest', 'medium', 'full'):
        tg = C['tighter'].get(b.size)
        if tg:
            return {'kind': 'pull', 'who': subj, 'other': other, 'f0': tg, 'f1': b.size, 'subj': subj}
    # 4. a still face held 3 s or more: a slow push-in from the first frame, one size tighter
    if b.size in ('medium', 'chest', 'close'):
        return {'kind': 'push', 'who': subj, 'f0': b.size, 'f1': C['tighter'][b.size], 'subj': subj,
                'line': bool(b.lines)}
    return None


def _is_tense(b, beats=None):
    """boost: a tense beat (a confrontation, a reveal, a blow, a chase, an intimate beat, the turn, the peak, or the
    beat that leads into the peak) carries the breathing, drifting handheld words."""
    BS = lib()['camera']['boost']
    if (b.type in BS['tense_types']) or bool(b.get('peak')) or bool(b.get('turn')):
        return True
    nxt = [x for x in (beats or []) if x.i == b.i + 1]
    return bool(nxt and nxt[0].get('peak'))


def _candidate(sc, b, A):
    """boost: every shot but the opener, an insert, a mirror or a point of view carries a visible move that changes
    the framing at least one size step; the base choice (follow, carry, reveal pull, push) first, else a push-in, an
    arcing push, a push past the foreground, a descending push from a wide, or a pull-back from the face."""
    c = _candidate_base(sc, b, A)
    if c is not None:
        return c
    C = lib()['camera']
    cls = A.get('class')
    if cls in ('pov', 'insert') or b.size == 'insert':
        return None
    subj = b.get('fwho') or b.who
    if not subj or subj not in sc.people:
        return None
    if b.size == 'wide' or cls == 'wide':
        return {'kind': 'push', 'who': subj, 'f0': 'wide', 'f1': 'full', 'subj': subj, 'line': bool(b.lines), 'var2': 'descend'}
    if b.size == 'tight':
        return {'kind': 'push', 'who': subj, 'f0': 'tight', 'f1': 'close', 'subj': subj, 'line': bool(b.lines), 'var2': 'pull_solo'}
    if b.size in C['tighter']:
        return {'kind': 'push', 'who': subj, 'f0': b.size, 'f1': C['tighter'][b.size], 'subj': subj, 'line': bool(b.lines)}
    return None


def _opener_pass(sc, b):
    if sc.regime == 'static' or not b.fg:
        return None
    return {'kind': 'pass', 'fg': b.fg, 'opener': True}


def camera_style(sc):
    """2.4.0: the spec's `camera_style`: absent or "live_handheld" (the default) = every shot handheld and alive;
    "plan" = the 2.3.2 planned moves (the budget, the rest locked); "poetic_handheld" = the 2.3.0 poetic camera."""
    v = (getattr(sc, 'spec', None) or {}).get('camera_style')
    return v if v in ('plan', 'poetic_handheld') else 'live_handheld'


def live(sc):
    """2.4.0: the live handheld default runs in the handheld regime only (`regime: "static"` / "smooth" keep theirs)."""
    return camera_style(sc) == 'live_handheld' and getattr(sc, 'regime', 'handheld') == 'handheld'


def _live_fill(sc, b, A):
    """2.4.0 live_handheld: the handheld move of a shot with no motivated move (an insert, a point of view, a wide,
    a high or top-down set-up, the opener, a face shot with nothing that carries a move): never a still frame; the
    drift goes to the hands or the faces (never toward the light), the sharpness stays on the act."""
    cls = A.get('class')
    subj = b.get('fwho') or b.who
    who = subj if (subj in sc.people and b.angle != 'opener') else None    # the opener frames everyone
    if b.angle == 'opener':
        var = 'wide'
    elif cls == 'pov':
        var = 'pov'
    elif cls == 'insert' or b.size == 'insert':
        var = 'hands' if (who and not (b.thing and G.insert_holder(sc, b) is None)) else 'thing'   # CineDance 1.2: an unheld thing
    elif cls == 'wide' or b.size == 'wide':
        var = 'wide'
    elif cls == 'high':
        var = 'high'
    else:
        var = 'face' if who else 'wide'
        # 2.4.2 (`insert_move` "hands"): a shot whose own act inside its seconds is a hand or prop act (no line, no face
        # act) chases the hands, never "breathing close on" a face
        if var == 'face' and G.insert_move_mode(getattr(sc, 'spec', None)) == 'hands' and G.shot_hand_act(sc, b):
            var = 'hands'
    c = {'kind': 'live', 'var': var, 'who': who, 'f0': b.size or 'wide'}
    if var == 'thing':
        c['thing'] = sc.label(b.thing_key) if b.thing_key else (b.thing if isinstance(b.thing, str) else '')
    return c


def camera_plan(sc, beats):
    """: one move per shot from what physically moves in the beat (2.3.2, `plan`: the shots with none locked); the
    opener's 0.5 s may carry a lateral pass (outside the budget). Sets b.cam2 (None = locked).
    2.4.0 (`camera_style` absent / "live_handheld"): no budget, every motivated move kept, every other shot a live
    handheld move (_live_fill); a still frame only on request (`force.still` / `force.move: "locked"`), more than one
    is CHECK C-STILL. `camera_style: "plan"` is the 2.3.2 plan above."""
    if not camera() or getattr(sc, 'mode', 'scene') != 'scene':
        return
    C = lib()['camera']
    L = G.lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    CK = lib()['checks']
    lv = live(sc)
    stills = []
    cands = []
    for b in beats:
        b.cam2 = None
        if b.move_text:
            b.cam2 = {'kind': 'text'}
            continue
        A = ANG.get(b.angle) or {}
        if b.angle == 'opener':
            b.cam2 = _opener_pass(sc, b)
            if lv and b.cam2 is None:
                if (b.force or {}).get('still') or (b.force or {}).get('move') == 'locked':
                    stills.append(b)        # 2.4.0: a still opener only on request
                else:
                    b.cam2 = _live_fill(sc, b, A)      # 2.4.0: the opener is handheld too
            continue
        fm = (b.force or {}).get('move')
        if (b.force or {}).get('still') or fm == 'locked':
            stills.append(b)
            continue        # `force.still: true` / `force.move: "locked"` is a locked camera in v2 (no CHECK)
        BS = C['boost']
        subj0 = b.get('fwho') or b.who
        # 2.4.1 (`insert_move` "hands", the default): an insert, a top-down detail, a point of view or a mirror is never
        # the held reaction (its "drifts in on the face" put a face into a shot of hands); "face" keeps the 2.4.0 rule
        ins = G.insert_move_mode(getattr(sc, 'spec', None)) != 'face' and G.insert_class(b)
        if (not fm and not ins and b.type in BS['hold_types'] and not b.lines and not b.get('peak') and subj0 in sc.people
                and b.size in ('chest', 'close', 'tight') and not any(getattr(x, 'cam2', None) and (x.cam2.get('kind') == 'hold' or x.cam2.get('var') == 'held') for x in beats)):
            if lv:
                # 2.4.2 (`insert_move` "hands"): a listening or holding shot whose own act is a hand or prop act chases
                # the hands, never "drifting slowly in on X's face"
                hv = 'hands' if (G.insert_move_mode(getattr(sc, 'spec', None)) == 'hands' and G.shot_hand_act(sc, b)) else 'held'
                b.cam2 = {'kind': 'live', 'var': hv, 'who': subj0, 'f0': b.size, 'subj': subj0}
                continue    # 2.4.0: the held reaction drifts slowly in on the face, it never locks
            b.cam2 = {'kind': 'hold', 'who': subj0, 'f0': b.size, 'subj': subj0}
            continue        # boost: a held reaction is the one locked shot, and it says why
        if sc.regime == 'static' and not (isinstance(fm, str) and fm):
            continue
        c = _candidate(sc, b, A)
        if isinstance(fm, str) and fm:
            want = C['preset_map'].get(fm, 'locked')
            got = c if (c and (c['kind'] == want or (want == 'carry' and c['kind'] == 'carry'))) else None
            if want == 'pass' and b.fg:
                got = {'kind': 'pass', 'fg': b.fg}
            if want == 'push' and c and c['kind'] == 'push':
                got = c
            if lv and got is None:
                got = _live_fill(sc, b, A)     # 2.4.0: a preset this shot cannot carry is handheld, not locked
            b.cam2 = got
            if fm in C['retired'] or fm not in C['preset_map']:
                sc.checks.append(('shot %d' % (b.i + 1), 'C-PRESET', G.fill(CK['preset']['en'], k=b.i + 1, m=fm,
                                                                            got=(got or {}).get('kind', 'locked'))))
            elif not got or got['kind'] != want:
                # an honoured value whose move this shot cannot carry is said so (not "retired")
                sc.checks.append(('shot %d' % (b.i + 1), 'C-PRESET', G.fill(CK['preset_nogo']['en'], k=b.i + 1, m=fm,
                                                                            want=want, got=(got or {}).get('kind', 'locked'))))
            continue
        if c:
            cands.append((RANK[c['kind']], b, c))
    budget = max(1, int(round(C['budget_per_30'] * float(sc.dur) / 30.0)))
    if lv:
        budget = len(beats) + 1     # 2.4.0: no budget, every motivated move is kept
    used = sum(1 for b in beats if b.cam2 and b.cam2.get('kind') not in ('pass',) and not (b.cam2.get('opener')))
    # follows by the distance travelled, pushes on a speaking face first, then the longer shot, then shot order
    cands.sort(key=lambda x: (x[0], -float(x[2].get('steps') or 0), -int(bool(x[2].get('line'))),
                              -(float(x[1].te) - float(x[1].ts)), x[1].i))
    for rank, b, c in cands:
        if used >= budget:
            break
        b.cam2 = c
        used += 1
    if lv:
        sid = set(id(x) for x in stills)
        for b in beats:
            if b.cam2 is None and id(b) not in sid:
                b.cam2 = _live_fill(sc, b, ANG.get(b.angle) or {})
        if len(stills) > 1:
            ks = ', '.join(str(x.i + 1) for x in sorted(stills, key=lambda x: x.i))
            sc.checks.append(('shots %s' % ks, 'C-STILL', G.fill(CK['still_many']['en'], ks=ks, n=len(stills))))
    _boost_vary(sc, beats)
    _boost_height(sc, beats)


def _boost_vary(sc, beats):
    """boost: neighbouring pushes never repeat one another: straight, arcing, past the foreground (about every other
    shot that has a near thing), in shot order."""
    cyc = 0
    prev = None
    for b in sorted(beats, key=lambda x: x.i):
        c = getattr(b, 'cam2', None)
        if not c or c.get('kind') != 'push' or c.get('var2'):
            prev = c.get('var2') if c else None
            continue
        opts = ['track_fg', 'arc', 'push'] if b.fg else ['arc', 'push']
        v = opts[cyc % len(opts)]
        if v == prev:
            v = opts[(cyc + 1) % len(opts)]
        cyc += 1
        if v != 'push':
            c['var2'] = v
        prev = v


def _boost_height(sc, beats):
    """boost: one shot per scene off eye level for status: the peak (else the turn, else the longest face shot),
    looking up at a subject on their feet (status, a decision), or down on one who sits, kneels or lies."""
    L = G.lib()
    ANG = dict(L['angles'], **L['angles_forced'])
    face = [b for b in beats if b.angle != 'opener' and (ANG.get(b.angle) or {}).get('class') in FACE_CLASSES
            and b.size in ('full', 'medium', 'chest', 'close') and (b.get('fwho') or b.who) in sc.people]
    if not face or any((ANG.get(b.angle) or {}).get('class') == 'low' or b.angle in ('low_under',) for b in beats):
        return
    pick = next((b for b in face if b.get('peak')), None) or next((b for b in face if b.get('turn')), None) \
        or max(face, key=lambda x: float(x.te) - float(x.ts))
    subj = pick.get('fwho') or pick.who
    mode = 'low'
    if sc.blk and subj in sc.blk.tags:
        mid = (float(pick.ts) + float(pick.te)) / 2.0
        try:
            ps = sc.blk.pose(subj, mid)
            po = sc.blk.pose(pick['with'], mid) if pick['with'] in sc.blk.tags else None
        except Exception:
            ps = po = None
        if ps in ('sits', 'kneels', 'lies', 'crouches'):
            mode = 'high'     # one who sits, kneels or lies is seen from above (smaller, exposed)
    pick.boost_h = mode


def boost_height_text(sc, b, base):
    """the CAMERA height words of the status shot: low below the subject's waist tilted up, or high above the head
    looking down (no metres, so a car or a low room never gets an impossible height)."""
    BS = lib()['camera']['boost']
    subj = b.get('fwho') or b.who
    pos = sc.pron(subj, 'pos') if sc.lang == 'en' else ''
    return S(BS[b.boost_h], sc.lang, who=sc.label(subj), pos=pos)    # replaces the eye-level metres


# ---------------------------------------------------------------- camera v2: the CAMERA sentence and the label

def _frame_word(size, lang):
    F = lib()['camera']['frames']
    return S(F.get(size) or F['chest'], lang)


def camera_text(sc, b, who):
    """The move part of the CAMERA line (after "from {set-up}, {height}: ")."""
    C = lib()['camera']
    lang = sc.lang
    c = getattr(b, 'cam2', None)

    def pos(tag):
        return sc.pron(tag, 'pos') if lang == 'en' else sc.pron(tag, 'pos') + '的'
    if not c:
        subj = who or (sc.label(b.thing_key) if b.thing_key else (b.thing or S(C['place_whole'], lang)))
        if b.angle == 'opener':
            subj = S(C['place_whole'], lang)      # the opener frames everyone at their spot, not one person
        return S(C['locked'][sc.regime], lang, who=subj)
    out = _camera_text_base(sc, b, who, c, C, lang, pos)
    if _is_tense(b, sc.beats) and c.get('kind') != 'hold' and c.get('var') != 'held' and sc.regime != 'static':
        out = out + S(C['boost']['tense'], lang)
    return out


def _camera_text_base(sc, b, who, c, C, lang, pos):
    BS = C['boost']
    k = c['kind']
    if k == 'hold':
        return S(BS['hold'], lang, who=sc.label(c['who']), f0=_frame_word(c['f0'], lang), pos=pos(c['who']))
    if k == 'live':
        # 2.4.0: the live handheld move of a shot with no motivated move
        v = c.get('var') if c.get('var') in C['live'] else 'face'
        wt = c.get('who')
        w = sc.label(wt) if wt else (who or S(C['place_whole'], lang))
        if b.angle == 'opener' or (v == 'wide' and not wt):
            w = S(C['place_whole'], lang)
        return S(C['live'][v], lang, who=w, f0=_frame_word(c.get('f0') or b.size, lang), pos=pos(wt) if wt else '',
                 thing=c.get('thing') or who or '')
    if k == 'push' and c.get('var2'):
        v = c['var2']
        w = sc.label(c['who'])
        side = (b.third or 'left') if v == 'track_fg' else ('right' if (b.third or 'left') == 'left' else 'left')
        side = 'right' if (v == 'track_fg' and (b.third or 'left') == 'left') else ('left' if v == 'track_fg' else side)
        obj = sc.pron(c['who'], 'obj') if lang == 'en' else ''
        return S(BS[v], lang, who=w, f0=_frame_word(c['f0'], lang), f1=_frame_word(c['f1'], lang), pos=pos(c['who']),
                 fg=b.fg or '', side=S(BS['sides'][side], lang), obj=obj)
    if k == 'push':
        w = sc.label(c['who'])
        return S(C['push'], lang, who=w, f0=_frame_word(c['f0'], lang), f1=_frame_word(c['f1'], lang), pos=pos(c['who']))
    if k == 'pull':
        return S(C['pull'], lang, who=sc.label(c['who']), other=sc.label(c['other']), f0=_frame_word(c['f0'], lang),
                 f1=_frame_word(c['f1'], lang))
    if k == 'pass':
        return S(C['pass_empty' if not (b.get('order') or []) else 'pass'], lang, fg=c['fg'], place=S(C['place_whole'], lang))
    if k == 'follow':
        w = sc.label(c['who'])
        pr = (sc.P(c['who']).get('pronoun') or 'they') if lang == 'en' else ''
        obj = sc.pron(c['who'], 'obj') if lang == 'en' else ''
        f = _frame_word(b.size, lang)
        if c['set_off']:
            t0 = c['t0']
            evs = [float(x) for x in (b.evs or [])] + [float(x) for w_ in (b.windows or []) for x in w_]
            named = any(abs(t0 - x) <= 0.25 for x in evs)
            when = S(C['when_set_off_t' if named else 'when_set_off'], lang, who=w, t=G.fmt_t(t0))
        else:
            when = S(C['when_first'], lang)
        pace = S(C['pace_' + c['pace']], lang, who=w)
        path = S(C['follow_paths'][c['var']], lang, who=w, pos=pos(c['who']), obj=obj)
        stop = S(C['stop_stops' if c['stops'] else ('stop_running' if c['pace'] == 'run' else 'stop_moving')], lang, pron=pr)
        arrive = S(C['arrive_stops' if c['stops'] else 'arrive_moving'], lang)
        return S(C['follow_turn' if c['var'] == 'turn' else 'follow'], lang, move=S(C['follow_moves'][c['var']], lang), who=w,
                 when=when, f0=f, f1=f, path=path, pace=pace, stop=stop, arrive=arrive, obj=obj, pos=pos(c['who']))
    if k == 'carry':
        mv = c['move']
        w = sc.label(c['subj'])
        near = sc.label(c.get('near')) if c.get('near') else ''
        thing = c.get('thing') or ''
        carrier = S(C['carriers'][c['carrier']], lang, who=sc.label(c['who']), thing=thing)
        motion_key = c.get('motion') or ('blow' if c['carrier'] == 'blow' else 'stands')
        motion = S(C['motions'][motion_key], lang, who=sc.label(c['who']), thing=thing, near=near)
        f0 = _frame_word(b.size, lang)
        f1 = _frame_word(lib()['camera']['wider'].get(b.size, b.size) if mv == 'drop' else b.size, lang)
        end = S(C['ends']['lift' if (mv == 'rise' and c['carrier'] == 'thing') else mv], lang, who=w, f0=f0, f1=f1,
                near=near or w, thing=thing)
        return S(C['carry'], lang, move=S(C['carry_moves'][mv], lang), carrier=carrier, t=G.fmt_t(c['t']), who=w, f0=f0,
                 verb=S(C['carry_verbs'][mv], lang), motion=motion, end=end)
    return S(C['locked'][sc.regime], lang, who=who or S(C['place_whole'], lang))


def camera_label(sc, b, lang=None):
    """The SHOT LIST move label: the standard term first, then the framing change."""
    LB = lib()['camera']['labels']
    lang = lang or sc.lang
    c = getattr(b, 'cam2', None)
    if not c:
        return S(LB['locked'], lang)
    k = c['kind']
    if k == 'text':
        return S(LB['text'], lang)
    if k == 'hold':
        return S(LB['hold'], lang)
    if k == 'live':
        v = c.get('var') if c.get('var') in LB['live'] else 'face'
        return S(LB['live'][v], lang, f0=_frame_word(c.get('f0') or b.size, lang))
    if k == 'push' and c.get('var2'):
        return S(LB[c['var2']], lang, f0=_frame_word(c['f0'], lang), f1=_frame_word(c['f1'], lang))
    if k in ('push', 'pull'):
        return S(LB[k], lang, f0=_frame_word(c['f0'], lang), f1=_frame_word(c['f1'], lang))
    if k == 'follow':
        return S(LB['follow'], lang, who=sc.label(c['who']), f0=_frame_word(b.size, lang))
    if k == 'pass':
        return S(LB['pass'], lang, f0=_frame_word(b.size if b.size else 'wide', lang))
    if k == 'carry':
        C = lib()['camera']
        carrier = S(C['carriers'][c['carrier']], lang, who=sc.label(c['who']), thing=c.get('thing') or '')
        return S(LB[c['move']], lang, carrier=carrier, f0=_frame_word(b.size, lang))
    return S(LB['locked'], lang)


def move_key(b):
    c = getattr(b, 'cam2', None)
    if not c:
        return 'v2_locked'
    if c['kind'] == 'carry':
        return 'v2_' + c['move']
    if c['kind'] == 'follow':
        return 'v2_follow_' + c['var']
    if c['kind'] == 'live':
        return 'v2_live_' + str(c.get('var') or 'face')
    return 'v2_' + c['kind']


# ---------------------------------------------------------------- lint advice (CHECK, never an error)

def lint_findings(sc, text, R):
    """ lint list and the §A.5 timing checks over the built prompt, as 'check' findings: a move with no carrier
    on a shot under 3 s, two moves in one shot, a retired preset word, a move triggered by a sound or a line, an orbit,
    a crane with no carrier; a line starting less than 1.0 s after its cut or followed by less than 0.7 s."""
    out = []
    CK = lib()['checks']
    lang = sc.lang
    if camera():
        for b in sc.beats:
            m = re.search(r'(?:^|\n)SHOT %d \([^\n]*\n(.*?)(?=\n\nSHOT \d+ \(|\n\n[A-Z]{4,}|\Z)' % (b.i + 1), text, re.S)
            seg = m.group(1) if m else ''
            cm = re.search(r'(?m)^CAMERA — (.*)$', seg)
            cam = cm.group(1) if cm else ''
            if not cam:
                continue
            # the move part only (the set-up's own place words come first: "from ..., at eye height: <move>")
            cam = cam.split(': ', 1)[1] if (lang == 'en' and ': ' in cam) else (cam.split('：', 2)[-1] if lang == 'zh' else cam)
            hit = RX['ret_' + lang].search(cam)
            if hit:
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1,
                            'msg': G.fill(CK['cam_retired']['en'], k=b.i + 1, what=hit.group(0)), 'hint': {}})
            trg = RX['trigger_' + lang].search(cam)
            if trg and (b.cam2 or {}).get('kind') not in (None,):
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1,
                            'msg': G.fill(CK['cam_trigger']['en'], k=b.i + 1, what=trg.group(0)), 'hint': {}})
            if re.search(r'\borbit|circles\b|绕着.{0,6}转', cam):
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1, 'msg': G.fill(CK['cam_orbit']['en'], k=b.i + 1), 'hint': {}})
            kinds = re.findall(r'\bthe frame (?:moves|draws back|slides|rises|drops|swings|turns|pans|tilts|cranes|circles)\b' if lang == 'en'
                               else r'画面(?:以很慢的匀速|跟在|在\S{0,12}?(?:前面|身侧)|跟着|随着)', cam)
            if len(kinds) > 1:
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1,
                            'msg': G.fill(CK['cam_two']['en'], k=b.i + 1, what=', '.join(sorted(set(kinds)))), 'hint': {}})
            c = getattr(b, 'cam2', None) or {}
            # 2.4.2: in a fight shot a blow, a grab or a hit on the place carries the push (G.fight_carrier): no C-CAM
            if c.get('kind') == 'push' and float(b.te) - float(b.ts) < 3.0 - EPS and not G.fight_carrier(sc, b):
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1,
                            'msg': G.fill(CK['cam_short']['en'], k=b.i + 1, move='push-in', d=G.fmt_t(float(b.te) - float(b.ts))), 'hint': {}})
            if c.get('kind') == 'text' and re.search(r'\bcrane|\brises?\b|升起|上升', cam) and not re.search(r'\bwith\b|随着', cam):
                out.append({'code': 'C-CAM', 'severity': 'check', 'shot': b.i + 1, 'msg': G.fill(CK['cam_crane']['en'], k=b.i + 1), 'hint': {}})
    if speech():
        T_ = lib()['speech']['timing']
        n = len(sc.beats)
        for b in sc.beats:
            ws = list(b.windows or [])
            for j, (a, e) in enumerate(ws):
                if float(a) < float(b.ts) + T_['lead'] - EPS:
                    out.append({'code': 'S-TIMING', 'severity': 'check', 'shot': b.i + 1,
                                'msg': 'shot %d: a line starts at %s s, less than 1.0 s after its cut at %s s ' %
                                (b.i + 1, G.fmt_t(a), G.fmt_t(b.ts)), 'hint': {}})
                nxt = float(ws[j + 1][0]) if j + 1 < len(ws) else float(b.te)
                if nxt - float(e) < T_['gap'] - EPS:
                    out.append({'code': 'S-TIMING', 'severity': 'check', 'shot': b.i + 1,
                                'msg': 'shot %d: %s s without speech after the line ending at %s s (0.7 s wanted)' %
                                (b.i + 1, G.fmt_t(nxt - float(e)), G.fmt_t(e)), 'hint': {}})
    return out
