#!/usr/bin/env python3
"""The blocking module.

The script computes where everyone is, so the writer never states sides or `sees` by hand.

Coordinates. A flat plan in metres seen from above: x = to the right of the card's view, y = away
from the card's camera (depth). Bearings and facings are degrees, clockwise seen from above: 0 = along +y (the card's
look), +90 = along +x (toward the right of the card's view), -90 = along -x. This is the convention of g40.py:
lib40.json light_gen.geometry.bearing ("clockwise positive, 0 = the look direction of the card camera; negative rel =
on the left of the view") with setup_rel rel = wrap180(key.az - setup.facing); a set-up's `facing` is degrees from
the card's view, so its plan facing is card_facing + facing (g40.setup_world). A point whose bearing from a camera is
right of the camera's facing (rel > 0) is on the right of that camera's frame.

Standard library only; this module never imports g40.py. Strings: lib_blocking.json (en + zh).
"""
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = None


def lib():
    global _LIB
    if _LIB is None:
        with open(os.path.join(HERE, 'lib_blocking.json'), encoding='utf-8') as f:
            _LIB = json.load(f)
        _overlay(_LIB, 'lib_blocking')      # the words overlay (lib_w402.json)
    return _LIB


def _overlay(L, name):
    import sys
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import lib_overlay
    lib_overlay.apply(L, name)


# ---------------------------------------------------------------- small geometry

def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


def bearing(v):
    return math.degrees(math.atan2(v[0], v[1]))


def unit(deg):
    r = math.radians(deg)
    return (math.sin(r), math.cos(r))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def mul(a, k):
    return (a[0] * k, a[1] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def norm(a):
    return math.hypot(a[0], a[1])


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def nrm(a):
    n = norm(a)
    return (a[0] / n, a[1] / n) if n > 1e-12 else (0.0, 1.0)


def rnd(x, k=2):
    return round(x + 0.0, k)


def _xy(v):
    if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(c, (int, float)) for c in v):
        return (float(v[0]), float(v[1]))
    return None


def hfov_for(view, aspect='16:9'):
    """Horizontal field in degrees for a lib40 view key (or a number). The view number is the field of the long side
    of the frame; in a tall frame (9:16) the long side is vertical, so the horizontal field is
    2·atan(tan(h/2)·9/16)."""
    H = lib()['hfov']
    if isinstance(view, (int, float)):
        h = float(view)
    else:
        h = float(H.get(str(view), H['default']))
    w, hh = 16.0, 9.0
    m = re.match(r'\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)', str(aspect or '16:9'))
    if m:
        w, hh = float(m.group(1)), float(m.group(2))
    if w < hh:
        h = 2 * math.degrees(math.atan(math.tan(math.radians(h / 2)) * w / hh))
    return h


def _tx(x, lang):
    if isinstance(x, dict):
        v = x.get(lang)
        if isinstance(v, str) and v:
            return v
        for k in ('en', 'zh', 'text'):
            v = x.get(k)
            if isinstance(v, str) and v:
                return v
        return ''
    return x if isinstance(x, str) else ''


def T(key_path, lang):
    """A lib string by dotted path, in lang."""
    d = lib()
    for k in key_path.split('.'):
        d = d[k]
    return d.get(lang) or d.get('en')


def undouble(tpl, kw):
    """a value that already says the Chinese words the template puts right next to its slot is not said
    twice.
    The one rule lives in zhgrammar.undouble."""
    if '{' not in tpl:
        return tpl
    zg = _ZG[0]
    if zg is None:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import zhgrammar as zg
        _ZG[0] = zg
    return zg.undouble(tpl, kw)


_ZG = [None]


def fill(s, **kw):
    s = undouble(s, kw)
    for k, v in kw.items():
        s = s.replace('{' + k + '}', '' if v is None else str(v))
    return s


def fmt_t(t):
    t = float(t)
    if abs(t - round(t)) < 0.05:
        return str(int(round(t)))
    return ('%.1f' % t).rstrip('0').rstrip('.')


# ---------------------------------------------------------------- F-OWNSIDE

_FRAMEISH = r'(?:frame|screen|picture|image|shot|lens|camera|view|card)'
_POSS = (r"(?:his|her|their|its|(?:the\s+)?(?!" + _FRAMEISH + r"\b)(?:@[A-Za-z0-9_]+|[A-Za-z][\w-]*)\s?(?:'s|’s))")
_BODY = (r'(?:hand|hands|arm|arms|shoulder|shoulders|foot|feet|leg|legs|knee|knees|eye|eyes|ear|ears|cheek|cheeks|fist|'
         r'palm|wrist|elbow|hip|thumb|finger|fingers|glove|boot|shoe|sleeve|pocket|temple|brow|eyebrow|thigh|ankle|heel|'
         r'flank|ribs|side of)')
_LOOKV = (r'(?:look|looks|looking|looked|glance|glances|glancing|glanced|turn|turns|turning|turned|lean|leans|leaning|'
          r'leaned|tilt|tilts|tilting|tilted|nod|nods|peer|peers|peering|swing|swings|swung|roll|rolls|rolled|lie|lies|'
          r'lying|lay|sleep|sleeps|sleeping|twist|twists|twisted|spin|spins|eyes|gaze|gazes|stare|stares|staring)')
RX_EN_BESIDE = re.compile(
    r"\b(beside|next to|close to|near)\s+(him|her|them|it|@[A-Za-z0-9_]+|the\s+[A-Za-z]+|[A-Z][a-z]+)\s*,?\s+"
    r"(?:on|at|to|by)\s+" + _POSS + r"\s+(?:left|right)(?:[- ]hand)?(?:[- ]side)?\b(?!\s+" + _BODY + r"\b)", re.I)
RX_EN_POSS = re.compile(
    r"\b(on|at|to|by|off|toward|towards|from)\s+(" + _POSS + r")\s+(left|right)((?:[- ]hand)?(?:[- ]side)?)\b(?![-’'])",
    re.I)
RX_EN_OF = re.compile(
    r"\b(on|to|at)\s+the\s+(left|right)(?:[- ]hand)?(?:\s+side)?\s+of\s+(him|her|them|@[A-Za-z0-9_]+|[A-Z][a-z]+)\b")
_OBJ = {'his': 'him', 'her': 'her', 'their': 'them', 'its': 'it'}


def _poss_obj(p):
    p = p.strip()
    lo = p.lower()
    if lo in _OBJ:
        return _OBJ[lo]
    return re.sub(r"\s?(?:'s|’s)$", '', p)


def _zh_rx(people):
    names = []
    for t, v in _people_names(people).items():
        if v and re.search(r'[一-鿿]', v):
            names.append(re.escape(v))
    names += [re.escape(x) for x in lib()['own_side']['zh_person_nouns']]
    names.sort(key=len, reverse=True)
    who = r'@[A-Za-z0-9_]+|他们|她们|它们|他|她|它' + (('|' + '|'.join(names)) if names else '')
    return re.compile(r'([在到于往向朝])?(' + who + r')(的)?(左|右)(手边|边|侧|面|首)(?![脸肩臂腿脚眼耳身腰胸手膝额颊])')


def _people_names(people):
    out = {}
    if isinstance(people, dict):
        for t, v in people.items():
            out[t] = v.get('name') if isinstance(v, dict) else (v if isinstance(v, str) else '')
            if isinstance(out[t], dict):
                out[t] = out[t].get('zh') or out[t].get('en') or ''
    elif isinstance(people, (list, tuple)):
        for t in people:
            if isinstance(t, str):
                out[t] = ''
    return out


def _own_side_en(text, apply_fix):
    notes = []

    def rep_beside(m):
        new = m.group(1) + ' ' + m.group(2)
        notes.append({'code': 'F-OWNSIDE', 'from': m.group(0), 'to': new})
        return new

    def rep_poss(m):
        prep, poss, tail = m.group(1), m.group(2), m.group(4) or ''
        after = text_now[m.end():m.end() + 24]
        before = text_now[max(0, m.start() - 40):m.start()]
        if re.match(r'\s+' + _BODY + r'\b', after, re.I):
            return m.group(0)                       # "on his left shoulder": anatomy
        if prep.lower() != 'at' and re.fullmatch(r'[- ]hand', tail, re.I):
            return m.group(0)                       # "a ring on his right hand", "the pad off his left hand": anatomy
        if re.search(r'\b' + _LOOKV + r'\b(?:\s+\w+){0,2}\s*$', before, re.I):
            return m.group(0)                       # a look or a turn of the body, not a position
        obj = _poss_obj(poss)
        p = prep.lower()
        new = ('toward ' if p in ('toward', 'towards') else ('from beside ' if p == 'from' else 'beside ')) + obj
        if prep[0].isupper():
            new = new[0].upper() + new[1:]
        notes.append({'code': 'F-OWNSIDE', 'from': m.group(0), 'to': new})
        return new

    def rep_of(m):
        x = m.group(3)
        if re.fullmatch(_FRAMEISH, x, re.I):
            return m.group(0)
        new = 'beside ' + x
        notes.append({'code': 'F-OWNSIDE', 'from': m.group(0), 'to': new})
        return new

    text_now = RX_EN_BESIDE.sub(rep_beside, text)
    text_now2 = RX_EN_POSS.sub(rep_poss, text_now)
    text_now = text_now2
    text_now = RX_EN_OF.sub(rep_of, text_now)
    return (text_now if apply_fix else text), notes


def _own_side_zh(text, people, apply_fix):
    notes = []
    rx = _zh_rx(people)

    def rep(m):
        prep, who = m.group(1) or '', m.group(2)
        before = text[max(0, m.start() - 2):m.start()]
        if re.search(r'[看望瞥扭转]$', before):
            return m.group(0)
        new = prep + who + ('身边' if prep in ('往', '向', '朝') else '旁边')
        notes.append({'code': 'F-OWNSIDE', 'from': m.group(0), 'to': new})
        return new
    new = rx.sub(rep, text)
    return (new if apply_fix else text), notes


def own_side_fix(text, lang, people):
    """F-OWNSIDE: rewrite own-side position words ("X's left/right", "at his right", "on her left", "beside her on her
    right"; ZH 在X的左边/右边/左手边) to a side-free place relation ("beside X"). The screen side comes from the computed
    order (WHERE, LINE), never from these words. Hand sides of anatomy and held props stay ("in his right hand", "a ring
    on her left hand", "on his left shoulder"), and so do looks and turns ("glances to his left").
    Returns (text, notes); each note {'code': 'F-OWNSIDE', 'from', 'to'}."""
    if not isinstance(text, str) or not text:
        return text, []
    if lang == 'zh' or re.search(r'[一-鿿]', text):
        t1, n1 = _own_side_zh(text, people, True)
        t2, n2 = _own_side_en(t1, True)
        return t2, n1 + n2
    return _own_side_en(text, True)


def own_side_find(text, lang='en', people=None):
    """The own-side phrases that own_side_fix would rewrite (B-OWNSIDE)."""
    _, notes = own_side_fix(text, lang, people or [])
    return [n['from'] for n in notes]


# ---------------------------------------------------------------- the module

class Blocking:
    """Positions, moves, presence, the line, eligibility, sees, order, thirds, marks in view, angle feasibility, the
    opener, the end state, the WHERE texts and the B-lint for one generation."""

    def __init__(self, place, people, groups, spec_blocking, prev_end, beats, dur, lang, sides,
                 aspect='16:9', cut_in=None, pronouns=None, names=None, poses=None, held_fn=None, prev_words=None):
        L = lib()
        self.G = L['geometry']
        # the posture of each person by second ({tag: [(t, 'sits'|'stands'|...)]}), the props each one holds
        # (held_fn(tag, t, lang) -> words), and the previous generation's END items word for word ({tag: words})
        self.poses = {k: sorted(v) for k, v in (poses or {}).items() if isinstance(v, list)}
        self.held_fn = held_fn
        self.prev_words = prev_words if isinstance(prev_words, dict) else {}
        self.synth = {}
        self.lang = 'zh' if lang == 'zh' else 'en'
        self.aspect = aspect or '16:9'
        self.place = place if isinstance(place, dict) else {}
        self.pronouns = pronouns or {}
        self.names = names or {}
        self.findings = []
        self.word_notes = []
        self._memo = {}
        self._built = False
        plan = self.place.get('plan') if isinstance(self.place.get('plan'), dict) else {}
        self.plan_in = plan
        self.card_cam = _xy(plan.get('card_cam')) or (0.0, 0.0)
        self.card_facing = float(plan.get('card_facing', 0) or 0)
        self._load_marks(plan.get('marks') or {})
        self._load_spots(plan.get('spots') or {})
        self.auto = not (self.marks or self.spots)
        # "at the camera's own spot" is judged from each set-up's own position, with a
        # distance that scales with the place: min(camera_spot_m, 0.2 x the plan's extent), so a car (~2.5-3 m) uses
        # ~0.5-0.6 m and a room of 7.5 m or more keeps 1.5 m
        pts = [q for m in self.marks.values() for q in m['samples']] + [s_['xy'] for s_ in self.spots.values()]
        if pts:
            xs = [q[0] for q in pts] + [self.card_cam[0]]
            ys = [q[1] for q in pts] + [self.card_cam[1]]
            self.extent = max(max(xs) - min(xs), max(ys) - min(ys))
            self.cam_spot = min(self.G['camera_spot_m'], 0.2 * self.extent)
        else:
            self.extent = None
            self.cam_spot = self.G['camera_spot_m']
        self.people = list(dict.fromkeys(p for p in (people or []) if isinstance(p, str)))
        self.groups = {k: int(v or 1) for k, v in (groups or {}).items() if isinstance(k, str)}
        self.tags = list(dict.fromkeys(self.people + list(self.groups)))
        self.sb = spec_blocking if isinstance(spec_blocking, dict) else {}
        self.sides = self._norm_sides(sides)
        cr0 = self.sb.get('cross')
        self._cross_idx = set(x for x in (cr0 if isinstance(cr0, list) else []) if isinstance(x, int) and not isinstance(x, bool))
        self.beats = [self._nb(b, j) for j, b in enumerate(beats or [])]
        self.beats.sort(key=lambda b: (b['ts'], b['i']))
        self.dur = float(dur or 0) or max([b['te'] for b in self.beats] + [1.0])
        pe = prev_end if isinstance(prev_end, dict) else None
        if pe and isinstance(pe.get('blocking'), dict):
            pe = pe['blocking']
        self.prev_end = pe
        self.cut_in = (self.prev_end is None) if cut_in is None else bool(cut_in)
        self.opener_on = self.sb.get('opener', True) is not False
        # `opener: {"setup": X}` forces the opener's set-up (the card's own viewpoint otherwise)
        self.opener_force = (self.sb.get('opener') or {}).get('setup') if isinstance(self.sb.get('opener'), dict) else None
        self.opener_pref = (self.sb.get('opener') or {}).get('pref') if isinstance(self.sb.get('opener'), dict) else None
        self.hfov_default = hfov_for(L['hfov']['default'], self.aspect)
        self.speakers = [b['who'] for b in self.beats if b['speaks'] and b['who']]
        self._starts()
        self._timeline()
        self._built = True
        self.main = self._main_pair()
        self._setups()
        self._synth_setups()
        self._choose_side()
        self._check_crosses()
        self._spec_checks()

    # ------------------------------------------------------------ inputs

    def _load_marks(self, marks):
        self.marks = {}
        for k, m in marks.items():
            if not isinstance(m, dict):
                continue
            d = {'key': k, 'en': _tx(m.get('en') or m, 'en') or k.replace('_', ' '), 'zh': m.get('zh') or '',
                 'exit': bool(m.get('exit')), 'opening': bool(m.get('opening') or m.get('exit')),
                 'low': bool(m.get('low')), 'r': float(m.get('r', self.G['point_r']))}
            if _xy(m.get('at')):
                d['kind'], d['pts'] = 'point', [_xy(m['at'])]
                d['c'] = d['pts'][0]
            elif isinstance(m.get('line'), list) and len(m['line']) == 2 and all(_xy(p) for p in m['line']):
                a, b = _xy(m['line'][0]), _xy(m['line'][1])
                d['kind'], d['pts'], d['c'] = 'line', [a, b], lerp(a, b, 0.5)
            elif isinstance(m.get('box'), list) and len(m['box']) == 2 and all(_xy(p) for p in m['box']):
                a, b = _xy(m['box'][0]), _xy(m['box'][1])
                lo, hi = (min(a[0], b[0]), min(a[1], b[1])), (max(a[0], b[0]), max(a[1], b[1]))
                d['kind'], d['pts'], d['c'] = 'box', [lo, hi], lerp(lo, hi, 0.5)
            else:
                self.findings.append(self._f('B-PLAN', 'check', None, 'mark %s has no at, line or box; it is ignored' % k,
                                             {'mark': k}))
                continue
            d['samples'] = self._samples(d)
            for lg in ('en', 'zh'):
                if d[lg]:
                    d[lg], n = own_side_fix(d[lg], lg, [])
                    self.word_notes += n
            self.marks[k] = d

    def _samples(self, m):
        if m['kind'] == 'point':
            return [m['c']]
        if m['kind'] == 'line':
            a, b = m['pts']
            n = max(2, int(dist(a, b) / 0.25) + 1)
            return [lerp(a, b, i / (n - 1.0)) for i in range(n)]
        lo, hi = m['pts']
        pts = [m['c']]
        corners = [lo, (hi[0], lo[1]), hi, (lo[0], hi[1])]
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            n = max(2, int(dist(a, b) / 0.25) + 1)
            pts += [lerp(a, b, j / (n - 1.0)) for j in range(n - 1)]
        return pts

    def _load_spots(self, spots):
        self.spots = {}
        for k, s in spots.items():
            if not isinstance(s, dict) or not _xy(s.get('at')):
                continue
            d = {'key': k, 'xy': _xy(s['at']), 'en': _tx(s.get('en') or s, 'en') or k.replace('_', ' '),
                 'zh': s.get('zh') or '', 'hide': s.get('hide'), 'exit': bool(s.get('exit'))}
            for lg in ('en', 'zh'):
                if d[lg]:
                    d[lg], n = own_side_fix(d[lg], lg, [])
                    self.word_notes += n
            self.spots[k] = d

    def _norm_sides(self, sides):
        out = []
        items = sides if isinstance(sides, (list, tuple)) else ([sides] if sides else [])
        if isinstance(sides, tuple) and len(sides) == 2 and all(isinstance(x, str) and x.startswith('@') for x in sides):
            items = [sides]
        for s in items:
            if isinstance(s, (list, tuple)) and len(s) == 2:
                out.append((s[0], s[1]))
            elif isinstance(s, str):
                m = re.match(r'\s*(@\w+)\s+left of\s+(@\w+)', s)
                if m:
                    out.append((m.group(1), m.group(2)))
        return out

    def _nb(self, b, j=0):
        """A beat or a shot, normalised: i, ts, te, who, partner, thing, type, cross, do, speaks."""
        if isinstance(b, dict) and b.get('_nb'):
            return b
        d = b if isinstance(b, dict) else {}
        ts = float(d.get('ts', 0) or 0)
        te = float(d.get('te', ts) if d.get('te') is not None else ts)
        if te < ts:
            te = ts
        who = d.get('who') if isinstance(d.get('who'), str) else None
        partner = None
        for k in ('to', 'with'):
            v = d.get(k)
            if isinstance(v, str) and v != who and (v.startswith('@') or v in (getattr(self, 'tags', None) or ())):
                partner = v         # a group tag without '@' ("the_line") is a partner too
                break
        i = d.get('i', j)
        i = i if isinstance(i, int) else j
        say = d.get('say') or d.get('lines')
        typ = d.get('type') if isinstance(d.get('type'), str) else ''
        # spec `cross` lists beat indices; a shot carries its beat index in `beat`
        bi = d.get('beat') if 'setup' in d else i
        return {'_nb': True, 'i': i, 'ts': ts, 'te': te, 'who': who, 'partner': partner,
                'thing': d.get('thing') if isinstance(d.get('thing'), str) else None, 'type': typ,
                'cross': bool(d.get('cross')) or (isinstance(bi, int) and bi in self._cross_idx),
                'cross_motive': bool(d.get('cross_motive')),
                'do': d.get('do'), 'speaks': bool(say or d.get('speaks') or typ == 'talk'),
                'speak_t': d.get('speak_t') if isinstance(d.get('speak_t'), dict) else None}

    def _f(self, code, sev, shot, msg, hint=None):
        h = dict(hint or {})
        if 'field' not in h:
            # every finding names the field to change (B-GHOST printed "(field: -)")
            fld = None
            if isinstance(h.get('turn'), int):
                fld = 'blocking.turns[%d]' % h['turn']
            elif isinstance(h.get('move'), int):
                fld = 'blocking.moves[%d]' % h['move']
            elif isinstance(h.get('beat'), int):
                fld = 'beats[%d]' % h['beat']
            elif isinstance(h.get('mark'), str):
                fld = 'plan.marks.%s' % h['mark']
            elif code == 'B-GHOST' and isinstance(h.get('who'), str):
                fld = 'blocking.start.%s / blocking.moves (bring %s into the place first) or the beat\'s who / to' % (h['who'], h['who'])
            elif code == 'B-GHOST':
                fld = 'blocking.start / blocking.moves'
            if fld:
                h['field'] = fld
        return {'code': code, 'severity': sev, 'shot': shot, 'msg': msg, 'hint': h}

    # ------------------------------------------------------------ plan lookups

    def _near_pt(self, m, q):
        if m['kind'] == 'point':
            return m['c']
        if m['kind'] == 'line':
            a, b = m['pts']
            e = sub(b, a)
            ee = dot(e, e)
            u = 0.0 if ee < 1e-12 else max(0.0, min(1.0, dot(sub(q, a), e) / ee))
            return lerp(a, b, u)
        lo, hi = m['pts']
        return (max(lo[0], min(hi[0], q[0])), max(lo[1], min(hi[1], q[1])))

    def _mark_dist(self, m, q):
        return dist(self._near_pt(m, q), q)

    def _key_xy(self, key, t=0.0, ref=None):
        if _xy(key):
            return _xy(key)
        if not isinstance(key, str):
            return None
        if key in self.spots:
            return self.spots[key]['xy']
        if key in self.marks:
            m = self.marks[key]
            return self._near_pt(m, ref) if ref is not None else m['c']
        if key.startswith('@') and key in self.tags:
            st = self.at(key, t) if self._built else self.start.get(key)
            return st['xy'] if st and st.get('present') else None
        return None

    def _stand_at(self, key, ref):
        """Where a person stands when sent to a mark or a spot (from `ref`)."""
        if key in self.spots:
            return self.spots[key]['xy'], key
        if key in self.marks:
            m = self.marks[key]
            if m['kind'] == 'point':
                return m['c'], None
            p = self._near_pt(m, ref)
            v = sub(ref, p)
            if norm(v) > self.G['beside_m']:
                p = add(p, mul(nrm(v), self.G['beside_m']))
            return p, None
        return None, None

    # ------------------------------------------------------------ start positions

    def _starts(self):
        spec = self.sb.get('start') if isinstance(self.sb.get('start'), dict) else {}
        self.start = {}
        self._face_raw = {}
        need = []
        for tag in self.tags:
            s = spec.get(tag)
            pe = (self.prev_end or {}).get(tag) if self.prev_end else None
            if isinstance(s, (dict, str)):
                st = self._state_from_spec(tag, s)
                if st is None:
                    need.append(tag)
                    continue
                if isinstance(pe, dict):
                    self._join_check(tag, st, pe)
            elif isinstance(pe, dict):
                pres = bool(pe.get('present', True))
                st = {'xy': _xy(pe.get('xy')) if pres else None, 'faces': pe.get('faces') if pres else None,
                      'present': pres, 'spot': pe.get('spot') if pres else None,
                      'beyond': pe.get('beyond') if not pres else None, 'src': 'prev'}
                if pres and st['xy'] is None:
                    need.append(tag)
                    continue
            else:
                need.append(tag)
                continue
            self.start[tag] = st
        self.auto_tags = list(need)
        if need:
            self._auto_place(need)
        for tag in self.tags:
            st = self.start[tag]
            if st['present'] and st['faces'] is None:
                raw = self._face_raw.get(tag)
                f = self._face_toward(st['xy'], raw, 0.0) if raw is not None else None
                if f is None:
                    if raw is not None:
                        self.findings.append(self._f('B-PLAN', 'check', None, '%s faces "%s": unknown; the default facing is used'
                                                     % (tag, raw), {'who': tag}))
                    f = self._default_facing(tag)
                st['faces'] = rnd(wrap180(f), 1)
            elif st['present']:
                st['faces'] = rnd(wrap180(float(st['faces'])), 1)

    def _state_from_spec(self, tag, s):
        if isinstance(s, str):
            s = {'at': s}
        at = s.get('at')
        if at == 'off':
            b = s.get('beyond')
            if b and b not in self.marks:
                self.findings.append(self._f('B-PLAN', 'check', None, '%s is off beyond "%s", which is not a mark of the plan'
                                             % (tag, b), {'who': tag}))
            return {'xy': None, 'faces': None, 'present': False, 'spot': None, 'beyond': b, 'src': 'spec'}
        xy, spot = None, None
        if _xy(at):
            xy = _xy(at)
        elif isinstance(at, str) and at in self.spots:
            xy, spot = self.spots[at]['xy'], at
        elif isinstance(at, str) and at in self.marks:
            xy, _ = self._stand_at(at, self.card_cam)
        if xy is None:
            if at is not None:
                self.findings.append(self._f('B-PLAN', 'error', None, '%s starts at "%s", which is not a spot or mark of the plan'
                                             % (tag, at), {'who': tag, 'field': 'blocking.start'}))
            return None
        f = s.get('faces')
        if isinstance(f, (int, float)):
            f = wrap180(self.card_facing + float(f))
            self._face_raw[tag] = None
            return {'xy': xy, 'faces': f, 'present': True, 'spot': spot, 'beyond': None, 'src': 'spec'}
        self._face_raw[tag] = f
        return {'xy': xy, 'faces': None, 'present': True, 'spot': spot, 'beyond': None, 'src': 'spec'}

    def _join_check(self, tag, st, pe):
        pres = bool(pe.get('present', True))
        if pres != st['present']:
            self.findings.append(self._f('B-TELEPORT', 'error', None,
                                         '%s ends the previous generation %s but starts this one %s' %
                                         (tag, 'present' if pres else 'gone', 'present' if st['present'] else 'off'),
                                         {'who': tag, 'field': 'blocking.start', 'prev': pe}))
            return
        if pres and _xy(pe.get('xy')) and st['xy'] and dist(_xy(pe['xy']), st['xy']) > self.G['teleport_m']:
            self.findings.append(self._f('B-TELEPORT', 'error', None,
                                         '%s starts %.1f m away from where the previous generation ended (%s)' %
                                         (tag, dist(_xy(pe['xy']), st['xy']), pe.get('spot') or list(pe['xy'])),
                                         {'who': tag, 'field': 'blocking.start', 'prev': pe}))

    def _auto_place(self, need):
        """: the people without a start stand on a line across the depth, y = 5 m, 1.5 m apart, centred on
        x = 0 of the card's view, in `sides` order, else cast order."""
        order = [t for t in self.tags if t in need]
        for a, b in self.sides:
            if a in order and b in order and order.index(a) > order.index(b):
                order.remove(a)
                order.insert(order.index(b), a)
        n = len(order)
        y = self.G['auto_y']
        gap = self.G['auto_gap']
        taken = [st['xy'] for st in self.start.values() if st.get('present') and st.get('xy')]
        for tries in range(6):
            pts = []
            for i in range(n):
                lx = (i - (n - 1) / 2.0) * gap
                f = unit(self.card_facing)
                r = unit(self.card_facing + 90)
                pts.append(add(self.card_cam, add(mul(r, lx), mul(f, y))))
            if all(dist(p, q) >= 0.6 for p in pts for q in taken):
                break
            y += gap
        self.auto_order = order
        for i, tag in enumerate(order):
            self.start[tag] = {'xy': (rnd(pts[i][0], 3), rnd(pts[i][1], 3)), 'faces': None, 'present': True, 'spot': None,
                               'beyond': None, 'src': 'auto'}

    def _default_facing(self, tag):
        """: toward the beat's partner, else (as a partner) toward the one who plays to them, else toward the
        beat's thing; auto-placed people face each other in pairs (the outer one inward); else 45° off the card camera's
        direction, turned toward the right of the card's view (a single person: a three-quarter to the card)."""
        xy = self.start[tag]['xy']
        for b in self.beats:
            p = b['partner']
            if b['who'] == tag and p in self.start and self.start[p]['present']:
                return self._cheat(tag, bearing(sub(self.start[p]['xy'], xy)))
        for b in self.beats:
            w = b['who']
            if b['partner'] == tag and w in self.start and self.start[w]['present'] and w != tag:
                return self._cheat(tag, bearing(sub(self.start[w]['xy'], xy)))
        for b in self.beats:
            if b['who'] == tag and b['thing']:
                p = self._key_xy(b['thing'], 0.0, xy)
                if p and dist(p, xy) > 0.2:
                    return bearing(sub(p, xy))
        order = getattr(self, 'auto_order', [])
        if tag in order and len(order) >= 2:
            i = order.index(tag)
            j = i + 1 if (i % 2 == 0 and i + 1 < len(order)) else i - 1
            return self._cheat(tag, bearing(sub(self.start[order[j]]['xy'], xy)))
        return bearing(sub(self.card_cam, xy)) - 45.0

    def _cheat(self, tag, f):
        """An auto-placed person who faces a partner opens up `auto_cheat_deg` toward the card camera (the stage
        "cheat to camera"), so the side set-ups see both faces; people with a written start are never turned."""
        if tag not in getattr(self, 'auto_tags', []):
            return f
        to_cam = wrap180(bearing(sub(self.card_cam, self.start[tag]['xy'])) - f)
        c = min(self.G['auto_cheat_deg'], abs(to_cam))
        return f + (c if to_cam > 0 else -c)

    def _face_toward(self, xy, spec, t):
        if spec is None or xy is None:
            return None
        if isinstance(spec, (int, float)):
            return wrap180(self.card_facing + float(spec))
        if _xy(spec):
            return bearing(sub(_xy(spec), xy))
        if isinstance(spec, str):
            if spec.startswith('@'):
                # the target person where they are at that second (the timeline built so far holds every
                # earlier move, the moves being added in time order), never their start position
                st = self.at(spec, t) if spec in self.start else None
                if st and st.get('present') and st.get('xy'):
                    return bearing(sub(st['xy'], xy))
                return None
            if spec in ('camera', 'card', 'lens'):
                return bearing(sub(self.card_cam, xy))
            p = self._key_xy(spec, t, xy)
            if p and dist(p, xy) > 0.05:
                return bearing(sub(p, xy))
        return None

    # ------------------------------------------------------------ timeline

    def _timeline(self):
        self.kf = {t: [] for t in self.tags}
        self.moves = []
        ev = []
        for j, m in enumerate(self.sb.get('moves') or []):
            if isinstance(m, dict):
                t0 = m.get('t0')
                if t0 is None and isinstance(m.get('beat'), int):
                    bb = [b for b in self.beats if b['i'] == m['beat']]
                    t0 = bb[0]['ts'] if bb else 0
                ev.append((float(t0 or 0), 0, j, 'move', m))
        for j, tn in enumerate(self.sb.get('turns') or []):
            if isinstance(tn, dict):
                ev.append((float(tn.get('t', 0) or 0), 1, j, 'turn', tn))
        ev.sort(key=lambda e: (e[0], e[1], e[2]))
        for t0, _, j, kind, m in ev:
            if kind == 'move':
                self._add_move(j, t0, m)
            else:
                self._add_turn(j, t0, m)

    def _add_turn(self, j, t, tn):
        who = tn.get('who')
        if who not in self.tags:
            self.findings.append(self._f('B-PLAN', 'error', None, 'turn %d: unknown person %s' % (j + 1, who), {'turn': j}))
            return
        st = self.at(who, t)
        if not st['present']:
            self.findings.append(self._f('B-GHOST', 'error', None, 'turn %d: %s turns at %s s but is not in the place' %
                                         (j + 1, who, fmt_t(t)), {'who': who, 'turn': j}))
            return
        f = self._face_toward(st['xy'], tn.get('faces'), t)
        if f is None:
            self.findings.append(self._f('B-PLAN', 'check', None, 'turn %d: %s faces "%s": unknown' %
                                         (j + 1, who, tn.get('faces')), {'turn': j}))
            return
        self.kf[who].append({'kind': 'turn', 't0': t, 't1': t, 'f1': rnd(wrap180(f), 1), 'raw': tn})
        self._memo.clear()

    def _add_move(self, j, t0, m):
        G = self.G
        who = m.get('who')
        if who not in self.tags:
            self.findings.append(self._f('B-PLAN', 'error', None, 'move %d: unknown person %s' % (j + 1, who), {'move': j}))
            return
        last = self.kf[who][-1]['t1'] if self.kf[who] else None
        if last is not None and t0 < last - 1e-6:
            self.findings.append(self._f('B-MOVE', 'check', None, 'move %d of %s starts at %s s, before the previous one ends '
                                         '(%s s); it starts at %s s' % (j + 1, who, fmt_t(t0), fmt_t(last), fmt_t(last)),
                                         {'move': j}))
            t0 = last
        cur = self.at(who, t0)
        enter = m.get('enter')
        if enter and cur['present']:
            self.findings.append(self._f('B-MOVE', 'check', None, 'move %d: %s enters through %s but is already in the place'
                                         % (j + 1, who, enter), {'move': j}))
            enter = None
        if not enter and not cur['present']:
            if cur.get('beyond'):
                enter = cur['beyond']
                self.findings.append(self._f('B-MOVE', 'note', None, 'move %d: %s is off; the move enters through %s' %
                                             (j + 1, who, enter), {'move': j}))
            else:
                self.findings.append(self._f('B-GHOST', 'error', None, 'move %d: %s moves at %s s but is not in the place' %
                                             (j + 1, who, fmt_t(t0)), {'who': who, 'move': j, 'field': 'blocking.moves'}))
                return
        to = m.get('to')
        ref = cur['xy'] if cur['present'] else self._key_xy(enter, t0)
        if ref is None:
            self.findings.append(self._f('B-PLAN', 'error', None, 'move %d: entry "%s" is not in the plan' % (j + 1, enter),
                                         {'move': j}))
            return
        p1, spot1, mark1 = None, None, None
        if isinstance(to, str) and to.startswith('@'):
            o = self.at(to, t0)
            if o['present']:
                v = sub(ref, o['xy'])
                p1 = add(o['xy'], mul(nrm(v), min(G['to_person_m'], norm(v))))
            else:
                self.findings.append(self._f('B-GHOST', 'error', None, 'move %d: %s walks to %s, who is not in the place' %
                                             (j + 1, who, to), {'move': j}))
                return
        elif m.get('exit') and isinstance(to, str) and to in self.marks:
            p1, mark1 = self._near_pt(self.marks[to], ref), to
        elif _xy(to):
            p1 = _xy(to)
        elif isinstance(to, str):
            p1, spot1 = self._stand_at(to, ref)
            mark1 = to if to in self.marks else None
        if p1 is None:
            self.findings.append(self._f('B-PLAN', 'error', None, 'move %d: target "%s" is not a spot or mark of the plan' %
                                         (j + 1, to), {'move': j, 'field': 'blocking.moves'}))
            return
        if enter:
            e = self.marks.get(enter) if isinstance(enter, str) else None
            p_e = self._near_pt(e, p1) if e else (self._key_xy(enter, t0) or ref)
            v = sub(p1, p_e)
            p0 = add(p_e, mul(nrm(v), min(G['enter_nudge_m'], norm(v) / 2.0)))
        else:
            p0 = cur['xy']
            fr = m.get('from')
            if fr is not None:
                fx = self._key_xy(fr, t0, p0)
                if fx is not None and dist(fx, p0) > G['teleport_m']:
                    self.findings.append(self._f('B-TELEPORT', 'error', None,
                                                 'move %d: %s moves from %s but is %.1f m from there at %s s' %
                                                 (j + 1, who, fr, dist(fx, p0), fmt_t(t0)),
                                                 {'who': who, 'move': j, 'field': 'blocking.moves'}))
        d = dist(p0, p1)
        t1 = m.get('t1')
        if t1 is None or float(t1) <= t0:
            if t1 is not None:
                self.findings.append(self._f('B-MOVE', 'check', None, 'move %d ends before it starts' % (j + 1), {'move': j}))
            t1 = t0 + max(1.0, d / G['walk_default_mps'])
        t1 = float(t1)
        how = m.get('how')
        how_en = _tx(how, 'en') if how else ''
        # 2.2.0: a run only when running is the move itself ("runs to the door", "dashing low", "at a sprint"), never a run
        # word elsewhere in the words ("past the run of windows", "the rain running down the glass"); 冲着 is "toward"
        run = bool(re.match(r'\s*(?:\w+ly\s+|then\s+)?(?:run|runs|running|sprint|sprints|sprinting|dash|dashes|dashing|races?|'
                            r'racing|bolts?|bolting)\b', how_en, re.I) or
                   re.search(r'\b(?:at|in) a (?:run|sprint|dash)\b|\bbreaks? into a run\b', how_en, re.I)) or \
            bool(isinstance(how, dict) and re.search(r'跑|奔|冲(?!着)', how.get('zh') or ''))
        sp = d / max(1e-6, t1 - t0)
        lim = G['run_mps'] if run else G['walk_mps']
        if sp > lim:
            self.findings.append(self._f('B-FAST', 'check', None, 'move %d: %s covers %.1f m in %s s (%.1f m/s, above %.0f m/s)'
                                         % (j + 1, who, d, fmt_t(t1 - t0), sp, lim), {'move': j}))
        ft = bearing(sub(p1, p0)) if d > 0.05 else (cur['faces'] or 0.0)
        exit_ = bool(m.get('exit'))
        # 2.2.0: a spot with `exit: true` is a way out as a mark is (an add_spot made at the edge of the plan, a stair foot)
        if exit_ and not ((mark1 and self.marks[mark1]['exit']) or (spot1 and self.spots.get(spot1, {}).get('exit'))):
            self.findings.append(self._f('B-PLAN', 'check', None, 'move %d: %s exits by %s, which is not marked as a way out: '
                                         'the person leaves there all the same (gone from %s s); to say it is a way out, give '
                                         'that %s `"exit": true` in the plan' % (j + 1, who, to, fmt_t(t1),
                                                                                 'spot' if spot1 else 'mark'), {'move': j}))
        f1 = None
        if not exit_:
            # the facing on arrival, toward where the target is when the move ends
            f1 = self._face_toward(p1, m.get('faces'), t1) if m.get('faces') is not None else None
            if f1 is None:
                best = None
                for o in self.tags:
                    if o == who or o in self.groups:
                        continue
                    so = self.at(o, t1)
                    if so['present'] and dist(so['xy'], p1) <= G['meet_m']:
                        dd = dist(so['xy'], p1)
                        if best is None or dd < best[0]:
                            best = (dd, o, so['xy'])
                f1 = bearing(sub(best[2], p1)) if best else ft
        k = {'kind': 'move', 't0': t0, 't1': t1, 'p0': p0, 'p1': p1, 'ft': rnd(wrap180(ft), 1),
             'f1': rnd(wrap180(f1 if f1 is not None else ft), 1), 'exit': exit_, 'enter': bool(enter),
             'who': who, 'enter_mark': enter if isinstance(enter, str) else None, 'run': run,
             'spot1': spot1, 'mark1': mark1, 'exit_mark': (to if isinstance(to, str) else None) if exit_ else None,
             'raw': m, 'j': j}
        self.kf[who].append(k)
        self._memo.clear()
        self.moves.append({'j': j, 'who': who, 't0': t0, 't1': t1, 'p0': p0, 'p1': p1, 'dist': d,
                           'steps': max(1, int(round(d / G['step_m']))), 'enter': enter, 'exit': exit_,
                           'to': to, 'spot1': spot1, 'mark1': mark1, 'how': how, 'run': run,
                           'from_state': cur})

    def at(self, tag, t):
        """{'xy': (x, y) | None, 'faces': deg | None, 'present': bool, 'spot': key | None, 'moving': bool, 'beyond'}.
        An entering person is present from the move's t0; a leaving person is gone from its t1."""
        key = (tag, round(float(t), 4))
        if self._built and key in self._memo:
            return dict(self._memo[key])
        st = self.start.get(tag)
        if st is None:
            return {'xy': None, 'faces': None, 'present': False, 'spot': None, 'moving': False, 'beyond': None}
        xy, f, pres, spot, beyond = st['xy'], st['faces'], st['present'], st['spot'], st.get('beyond')
        moving = False
        t = float(t)
        for k in getattr(self, 'kf', {}).get(tag, []):     # no timeline yet while the starts are read
            if t < k['t0']:
                break
            if k['kind'] == 'turn':
                f = k['f1']
                continue
            if t < k['t1']:
                u = (t - k['t0']) / max(1e-9, k['t1'] - k['t0'])
                xy, f, pres, spot, beyond, moving = lerp(k['p0'], k['p1'], u), k['ft'], True, None, None, True
                break
            if k['exit']:
                xy, f, pres, spot, beyond = None, None, False, None, k['exit_mark']
            else:
                xy, f, pres, spot, beyond = k['p1'], k['f1'], True, k['spot1'], None
        if pres and spot is None and xy is not None:
            for sk, s in self.spots.items():
                if dist(s['xy'], xy) <= self.G['spot_snap_m']:
                    spot = sk
                    break
        out = {'xy': (rnd(xy[0], 3), rnd(xy[1], 3)) if (pres and xy) else None, 'faces': f if pres else None,
               'present': bool(pres), 'spot': spot if pres else None, 'moving': moving, 'beyond': beyond if not pres else None}
        if self._built:
            self._memo[key] = dict(out)
        return out

    def _changes(self, tag):
        out = []
        for k in self.kf.get(tag, []):
            if k['kind'] == 'move':
                if k['enter']:
                    out.append(k['t0'])
                if k['exit']:
                    out.append(k['t1'])
        return out

    def _present_in(self, tag, t0, t1):
        if self.at(tag, t0)['present']:
            return True
        return any(t0 < c < t1 and self.at(tag, c)['present'] for c in self._changes(tag))

    def present(self, t0, t1):
        """Tags present at any time in [t0, t1)."""
        return [t for t in self.tags if self._present_in(t, float(t0), float(t1))]

    def count(self, t0, t1):
        """People present in [t0, t1), a group counted by its members; 4.0.2 (P): an animal is never a person."""
        return sum(self.groups.get(t, 1) for t in self.present(t0, t1)
                   if (self.names.get(t) or {}).get('kind') != 'animal')

    def _first_present(self, tag, t0, t1):
        if self.at(tag, t0)['present']:
            return t0
        for c in sorted(self._changes(tag)):
            if t0 < c < t1 and self.at(tag, c)['present']:
                return c + 0.01
        return None

    # ------------------------------------------------------------ the line

    def _main_pair(self):
        """The first beat that holds two people, sampled when both are there and neither is mid-move.:
        when that beat only holds one of them mid-entrance, the pair is sampled at the first later moment both stand
        still (a move's end, a later beat), never on the entrance path."""
        for b in self.beats:
            if b['who'] and b['partner'] and b['who'] in self.tags and b['partner'] in self.tags:
                w, p = b['who'], b['partner']
                both = [t for t in self._samples_t(b) if self.at(w, t)['present'] and self.at(p, t)['present']]
                still = [t for t in both if not self.at(w, t)['moving'] and not self.at(p, t)['moving']]
                if still:
                    # the pair's line is read where they hold it longest (the positions both keep over the
                    # most beat samples), not where they happen to stand at the first second
                    alls = [t for bb in self.beats for t in self._samples_t(bb)
                            if self.at(w, t)['present'] and self.at(p, t)['present']
                            and not self.at(w, t)['moving'] and not self.at(p, t)['moving']]
                    groups = {}
                    for t in alls:
                        key = tuple(round(c, 1) for c in self.at(w, t)['xy'] + self.at(p, t)['xy'])
                        groups.setdefault(key, []).append(t)
                    best = max(groups.values(), key=lambda ts: (len(ts), -ts[0])) if groups else still
                    return (w, p, best[0])
                if both:
                    cand = [k['t1'] + 0.01 for x in (w, p) for k in self.kf.get(x, []) if k['kind'] == 'move']
                    cand += [t for bb in self.beats for t in self._samples_t(bb)]
                    for t in sorted(c for c in cand if c >= both[0] and c <= self.dur):
                        sa, sb = self.at(w, t), self.at(p, t)
                        if sa['present'] and sb['present'] and not sa['moving'] and not sb['moving']:
                            return (w, p, t)
                    return (w, p, both[0])
        times = sorted(set([0.0] + [c for t in self.tags for c in self._changes(t)]))
        for t in times:
            pres = [x for x in self.tags if x not in self.groups and self.at(x, t + 1e-3)['present']]
            if len(pres) >= 2:
                return (pres[0], pres[1], t + 1e-3)
        return None

    def _samples_t(self, b):
        ts, te = b['ts'], b['te']
        if te - ts < 0.02:
            return [ts]
        return [ts, (ts + te) / 2.0, te - 0.01]

    def _card_rel(self, p, a, b):
        """+1 when p is on the card camera's side of the line a-b, -1 on the far side, 0 on the line. When the card
        camera itself stands on the line, the reference is a point 1 m to the left of the card's camera."""
        d = sub(b, a)
        Ln = norm(d)
        if Ln < 0.2:
            return 0
        s = cross(d, sub(p, a)) / Ln
        if abs(s) < 0.05:
            return 0
        ref = self.card_cam
        sr = cross(d, sub(ref, a)) / Ln
        if abs(sr) < 0.3:
            ref = add(self.card_cam, unit(self.card_facing - 90))
            sr = cross(d, sub(ref, a)) / Ln
            if abs(sr) < 1e-6:
                sr = 1.0
        return 1 if (s > 0) == (sr > 0) else -1

    def line(self, beat):
        """((x, y), (x, y)): the line of action of the beat at its middle: who to partner; one person: the walk, else the
        gaze to the beat's thing, else the facing (2 m)."""
        b = self._nb(beat)
        t = (b['ts'] + b['te']) / 2.0
        if not b['who']:
            return None
        a = self.at(b['who'], t)
        if not a['present']:
            return None
        p = self._pair_at(b, t)
        if p:
            return (a['xy'], self.at(p[1], t)['xy'])
        for k in self.kf.get(b['who'], []):
            if k['kind'] == 'move' and k['t0'] <= t < k['t1']:
                return (a['xy'], add(a['xy'], mul(unit(k['ft']), 2.0)))
        if b['thing']:
            q = self._key_xy(b['thing'], t, a['xy'])
            if q and dist(q, a['xy']) > 0.2:
                return (a['xy'], q)
        return (a['xy'], add(a['xy'], mul(unit(a['faces']), 2.0)))

    def _pair_at(self, b, t):
        w = b['who']
        if not w or w not in self.tags or not self.at(w, t)['present']:
            return None
        p = b['partner']
        if p and p in self.tags and self.at(p, t)['present']:
            return (w, p)
        others = [o for o in self.tags if o != w and o not in self.groups and self.at(o, t)['present']]
        if len(others) == 1:
            return (w, others[0])
        if len(others) >= 2:
            me = self.at(w, t)['xy']
            others.sort(key=lambda o: (dist(self.at(o, t)['xy'], me), self.tags.index(o)))
            return (w, others[0])
        return None

    def camera_side(self):
        """+1: every view stays on the card camera's side of the line; -1: on the far side. Kept for the clip; it changes
        only after a `cross` beat (camera_side_at)."""
        return self.side0

    def camera_side_at(self, t):
        s = self.side0
        off = self.__dict__.get('_cross_off') or set()
        for b in self.beats:
            if b['cross'] and t >= b['te'] and b['i'] not in off:
                s = -s
        return s

    def _check_crosses(self):
        """: a cross beat flips the camera side only when some set-up stands on the far side for a beat after
        it; else the camera stays on its side and a CHECK B-CROSS says why."""
        self._cross_off = set()
        for cb in [b for b in self.beats if b['cross']]:
            later = [b for b in self.beats if b['ts'] >= cb['te'] - 1e-6]
            if not later:
                continue
            ok = any(self.eligible(b, k)[0] for b in later for k in self.setup_keys)
            if not ok:
                self._cross_off.add(cb['i'])
                self.findings.append(self._f('B-CROSS', 'check', None, 'beat %d crosses the line, but no set-up stands on '
                                             'the far side for the beats after it; the camera stays on its side '
                                             '(add a set-up across the line to cross)' % (cb['i'] + 1),
                                             {'beat': cb['i'], 'field': 'blocking.cross'}))

    def side_for(self, pr, t):
        """: the camera side for the line of pair pr at t. The main pair keeps the clip's side; a new pair (a third
        person who walks up to one of them) takes the side of its own line that holds more set-ups (the card's side on
        a tie), read once over every beat that holds that pair, flipped by the same cross beats as the main line."""
        if not self.main or set(pr) == {self.main[0], self.main[1]}:
            return self.camera_side_at(t)
        key = tuple(sorted(pr))
        memo = self.__dict__.setdefault('_pair_side', {})
        if key not in memo:
            cnt = {1: 0, -1: 0}
            for b in self.beats:
                for tt in self._samples_t(b):
                    sa, sb = self.at(key[0], tt), self.at(key[1], tt)
                    if not (sa['present'] and sb['present']) or sa['moving'] or sb['moving']:
                        continue
                    for k in self.base_keys:
                        c = self._card_rel(self.setups[k]['at'], sa['xy'], sb['xy'])
                        if c:
                            cnt[c] += 1
            memo[key] = 1 if cnt[1] >= cnt[-1] else -1
        return memo[key] * (self.camera_side_at(t) * self.side0)

    def _in_cross(self, t):
        return any(b['cross'] and b['ts'] <= t < b['te'] for b in self.beats)

    def _wish_side(self, l, r, t):
        """The card-relative side from which @l is left of @r (a camera on the right of the line l→r)."""
        pl, pr = self.at(l, t)['xy'], self.at(r, t)['xy']
        d = sub(pr, pl)
        ref = self.card_cam
        sr = cross(d, sub(ref, pl))
        if abs(sr) / max(1e-9, norm(d)) < 0.3:
            ref = add(self.card_cam, unit(self.card_facing - 90))
            sr = cross(d, sub(ref, pl))
        return 1 if sr < 0 else -1

    def _sees_face_ok(self, k, tag, t, classes=('front', 'three_quarter')):
        su = self.setups[k]
        st = self.at(tag, t)
        if not st['present']:
            return False
        if abs(self._rel(su, st['xy'])) > self.hfov_default / 2.0 + self.G['bearing_slack']:
            return False
        return self.sees(k, tag, t) in classes

    def _side_serves(self, side, l, r, t):
        need = [x for x in (l, r) if x in self.speakers] or [l, r]
        a, b = self.at(l, t)['xy'], self.at(r, t)['xy']
        for who in need:
            if not any(self._card_rel(self.setups[k]['at'], a, b) == side and self._sees_face_ok(k, who, t)
                       for k in self.base_keys):
                return False, who
        return True, None

    def _side_mark(self, side, a, b):
        """A mark wholly on that side of the line a-b, the farthest from the line (for the LINE words)."""
        best = None
        d = sub(b, a)
        Ln = norm(d)
        if Ln < 0.2:
            return None
        for k, m in self.marks.items():
            ss = [self._card_rel(p, a, b) for p in m['samples']]
            if not ss or any(s != side for s in ss):
                continue
            dd = abs(cross(d, sub(m['c'], a))) / Ln
            if best is None or dd > best[0] + 1e-6:
                best = (dd, k)
        return best[1] if best else None

    def _choose_side(self):
        self.side0, self.side_why = 1, 'card'
        mp = self.main
        if not mp:
            self.side_why = 'one person'
            return
        a, b, t = mp
        pa, pb = self.at(a, t)['xy'], self.at(b, t)['xy']
        ls = self.sb.get('line_side')
        if ls:
            xy = self._key_xy(ls, t)
            s = self._card_rel(xy, pa, pb) if xy else 0
            if s:
                self.side0, self.side_why = s, 'line_side'
                return
            self.findings.append(self._f('B-PLAN', 'check', None, 'line_side "%s" is not a mark off the line of %s and %s'
                                         % (ls, a, b), {'field': 'blocking.line_side'}))
        for l, r in self.sides:
            if l not in self.tags or r not in self.tags:
                continue
            tt = None
            for x in [t] + [bb['ts'] for bb in self.beats] + [0.0]:
                if self.at(l, x)['present'] and self.at(r, x)['present']:
                    tt = x
                    break
            if tt is None:
                continue
            want = self._wish_side(l, r, tt)
            if want == 1:
                self.side0, self.side_why = 1, 'sides'
                return
            ok, miss = self._side_serves(-1, l, r, tt)
            if ok:
                self.side0, self.side_why = -1, 'sides'
                return
            pl, pr = self.at(l, tt)['xy'], self.at(r, tt)['xy']
            mk = self._side_mark(-1, pl, pr)
            where = ('the side of the line where %s is' % self._name(mk, 'en')) if mk else 'the far side of the line'
            self.findings.append(self._f(
                'B-SIDES', 'note', None,
                'the sides wish "%s left of %s" needs a set-up on %s that sees %s\'s face; none in the bible. '
                'Built with %s on the left of the frame.' % (l, r, where, miss, r),
                {'field': 'sides', 'side': -1, 'needs': miss}))
            break
        cnt = {1: 0, -1: 0}
        need = [x for x in (a, b) if x in self.speakers] or [a, b]
        for k in self.base_keys:
            s = self._card_rel(self.setups[k]['at'], pa, pb)
            if s:
                cnt[s] += sum(1 for w in need if self._sees_face_ok(k, w, t))
        # never a side on which no set-up is eligible for any beat; the faces count decides
        # between two sides that both hold set-ups, then the beats served, then the card camera's side
        el = {s: self._side_eligible(s) for s in (1, -1)}
        # the camera side is the card's side whenever the plan allows: some set-up there
        # is eligible and sees the face of each speaker of the pair (the wides keep the card's left-to-right order)
        if el[1][0] and self._side_serves(1, a, b, t)[0]:
            self.side0, self.side_why = 1, 'card'
            return
        if not el[1][0] and not el[-1][0]:
            self.side0, self.side_why = 1, 'card'
            self.findings.append(self._f('B-NOSETUP', 'question', None,
                                         'no set-up of the plan is eligible on either side of the line of %s and %s; built '
                                         'from the card\'s side; add a set-up on one side' % (a, b),
                                         {'field': 'place.setups', 'pair': [a, b]}))
            return
        for s in (1, -1):
            if not el[-s][0]:
                self.side0, self.side_why = s, 'eligible'
                return
        key = {s: (cnt[s], el[s][1], 1 if s == 1 else 0) for s in (1, -1)}
        if key[-1] > key[1]:
            self.side0, self.side_why = -1, 'faces' if cnt[-1] > cnt[1] else 'eligible'
        else:
            self.side0, self.side_why = 1, 'card' if key[1][:2] == key[-1][:2] else 'faces'

    def _side_eligible(self, s):
        """(set-ups eligible for some beat, beats with an eligible set-up) with the camera on side `s` of the line."""
        keep = self.side0
        self.side0 = s
        try:
            used, served = set(), 0
            for b in self.beats:
                ok = [k for k in self.base_keys if self.eligible(b, k)[0]]
                used.update(ok)
                served += 1 if ok else 0
            return len(used), served
        finally:
            self.side0 = keep

    # ------------------------------------------------------------ set-ups

    def _stage_centre(self):
        pts = [st['xy'] for t, st in self.start.items() if st['present'] and st['xy'] and t not in self.groups]
        if not pts:
            pts = [mv['p1'] for mv in self.moves if not mv['exit']]
        if not pts:
            pts = [m['c'] for m in self.marks.values()] + [s['xy'] for s in self.spots.values()]
        if not pts:
            return add(self.card_cam, mul(unit(self.card_facing), self.G['auto_y']))
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def _setups(self):
        su = self.place.get('setups')
        centre = self._stage_centre()
        self.stage_centre = centre
        out = {}
        if isinstance(su, dict) and su:
            for k, s in su.items():
                s = s if isinstance(s, dict) else {'en': str(s)}
                fw = wrap180(self.card_facing + float(s.get('facing', 0) or 0))
                at, derived = _xy(s.get('at')), False
                if at is None:
                    derived = True
                    at = self.card_cam if s.get('card') else sub(centre, mul(unit(fw), self.G['auto_setup_dist']))
                d = {'key': k, 'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(fw, 2), 'card': bool(s.get('card')),
                     'derived': derived, 'auto': False, 'high': bool(s.get('high')), 'low': bool(s.get('low')),
                     'en': _tx(s.get('en') or s.get('text') or '', 'en'), 'zh': s.get('zh') or ''}
                # 3.5.6 words of what stands behind a face seen from here
                bw = s.get('landmark') or s.get('behind')
                d['behind_en'] = _tx(bw, 'en') if bw else ''
                d['behind_zh'] = (bw.get('zh') if isinstance(bw, dict) else '') or ''
                for lg in ('en', 'zh'):
                    if d[lg]:
                        d[lg], n = own_side_fix(d[lg], lg, [])
                        self.word_notes += n
                out[k] = d
        else:
            out = self._auto_setups(centre)
        self.setups = out
        self.setup_keys = list(out)
        self.base_keys = list(out)      # the plan's own set-ups (the synthesized wide set-ups are wide-only)

    def _auto_setups(self, centre):
        """, a place with no set-ups: A = the card camera; B = over the left person's shoulder; C = over
        the right person's shoulder; D = a side view at 60° from the camera side (the ±60° that sees more faces)."""
        W = lib()['auto_setup']
        out = {}
        out['A'] = {'key': 'A', 'at': self.card_cam, 'facing': rnd(self.card_facing, 2), 'card': True, 'derived': False,
                    'auto': True, 'high': False, 'low': False, 'en': W['A']['en'], 'zh': W['A']['zh']}
        t0 = 0.0
        pres = [t for t in self.tags if t not in self.groups and self.start[t]['present']]
        if not pres:
            pres = [t for t in self.tags if t not in self.groups and self._first_present(t, 0.0, self.dur) is not None]
            t0 = min([self._first_present(t, 0.0, self.dur) for t in pres] or [0.0])
        pos = {p: self.at(p, max(t0, self._first_present(p, 0.0, self.dur) or 0.0))['xy'] for p in pres}
        pres = [p for p in pres if pos.get(p)]
        pres.sort(key=lambda p: (wrap180(bearing(sub(pos[p], self.card_cam)) - self.card_facing), self.tags.index(p)))
        want = self._wanted_side(pres, pos)

        def ots(L, L2, k):
            pL, pR = pos[L], pos[L2]
            away = nrm(sub(pL, pR))
            n = (-away[1], away[0])
            if self._card_rel(add(pL, n), pL, pR) != want:
                n = (-n[0], -n[1])
            at = add(pL, add(mul(away, 1.0), mul(n, 0.5)))
            return {'key': k, 'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(bearing(sub(pR, at)), 2), 'card': False,
                    'derived': False, 'auto': True, 'high': False, 'low': False,
                    'en': fill(W['ots']['en'], a=L, b=L2), 'zh': fill(W['ots']['zh'], a=L, b=L2)}
        if len(pres) >= 2:
            out['B'] = ots(pres[0], pres[1], 'B')
            out['C'] = ots(pres[-1], pres[-2], 'C')
        elif len(pres) == 1:
            p = pres[0]
            P = pos[p]
            fp = self.start[p]['faces'] if self.start[p]['present'] else 0.0
            cands = []
            for sg in (1, -1):
                at = add(P, mul(unit(fp + 30 * sg), 3.0))
                f = bearing(sub(P, at))
                cands.append((abs(wrap180(f - self.card_facing)), sg, at, f))
            cands.sort()
            _, _, at, f = cands[0]
            out['B'] = {'key': 'B', 'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(f, 2), 'card': False,
                        'derived': False, 'auto': True, 'high': False, 'low': False,
                        'en': fill(W['front']['en'], a=p), 'zh': fill(W['front']['zh'], a=p)}
            line = (P, add(P, unit(fp)))
            best = None
            for sg in (1, -1):
                at = add(P, mul(unit(fp + 90 * sg), 3.5))
                s = self._card_rel(at, line[0], line[1])
                key = (0 if s == 1 else 1, sg)
                if best is None or key < best[0]:
                    best = (key, at)
            at = best[1]
            out['C'] = {'key': 'C', 'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(bearing(sub(P, at)), 2),
                        'card': False, 'derived': False, 'auto': True, 'high': False, 'low': False,
                        'en': fill(W['side_one']['en'], a=p), 'zh': fill(W['side_one']['zh'], a=p)}
        lst_en = ' and '.join(pres) if pres else 'the place'
        lst_zh = '和'.join(pres) if pres else '场景'
        best = None
        for sg in (-1, 1):
            fw = wrap180(self.card_facing + 60 * sg)
            at = sub(centre, mul(unit(fw), self.G['auto_setup_dist']))
            d = {'key': 'D', 'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(fw, 2), 'card': False, 'derived': False,
                 'auto': True, 'high': False, 'low': False, 'en': fill(W['side']['en'], list=lst_en),
                 'zh': fill(W['side']['zh'], list=lst_zh)}
            sc = 0
            if len(pres) >= 2:
                if self._card_rel(d['at'], pos[pres[0]], pos[pres[1]]) == want:
                    sc += 4
            elif len(pres) == 1:
                P = pos[pres[0]]
                if self._card_rel(d['at'], P, add(P, unit(self.start[pres[0]]['faces'] or 0))) == 1:
                    sc += 4
            need = [x for x in pres if x in self.speakers] or pres
            for w in need:
                st = self.at(w, max(t0, self._first_present(w, 0.0, self.dur) or 0.0))
                ang = abs(wrap180(bearing(sub(d['at'], st['xy'])) - (st['faces'] or 0)))
                if ang <= lib()['sees_deg']['three_quarter']:
                    sc += 1
            key = (-sc, 0 if sg == -1 else 1)
            if best is None or key < best[0]:
                best = (key, d)
        out['D'] = best[1]
        return out

    def _wanted_side(self, pres, pos):
        ls = self.sb.get('line_side')
        if len(pres) < 2:
            return 1
        a, b = pos[pres[0]], pos[pres[1]]
        if ls:
            xy = self._key_xy(ls)
            s = self._card_rel(xy, a, b) if xy else 0
            if s:
                return s
        for l, r in self.sides:
            if l in pos and r in pos:
                pl, pr = pos[l], pos[r]
                sr = cross(sub(pr, pl), sub(self.card_cam, pl))
                if abs(sr) / max(1e-9, dist(pl, pr)) < 0.3:
                    sr = cross(sub(pr, pl), sub(add(self.card_cam, unit(self.card_facing - 90)), pl))
                return 1 if sr < 0 else -1
        return 1

    # ------------------------------------------------------------ 4.0.3: the card's viewpoint and the wide rule

    def _free_key(self, base):
        k, n = base, 2
        while k in self.setups:
            k, n = '%s%d' % (base, n), n + 1
        return k

    def opener_key(self):
        """1.3.0: the opener's set-up is never the card's viewpoint (the card is a reference, never a frame): the plan's
        own set-up on the camera side whose view is farthest from the card's azimuth (the far three-quarter), else the
        high wide W built from the people's first positions (`opener: {"pref": "W"}` puts W first); the card's own only
        when the place has no other."""
        ws = [k for k in self.setup_keys if self.synth.get(k) == 'wide']
        ck = self.card_key()
        others = [k for k in self.base_keys if k != ck and not self.setups[k].get('card')]
        if self.opener_pref == 'W' and ws:
            return ws[0]
        if not others:
            return ws[0] if ws else ck
        cf = self.card_facing
        xy0 = [st['xy'] for st in (self.start or {}).values() if isinstance(st, dict) and st.get('xy') and st.get('present')]
        clear = [k for k in others if all(dist(self.setups[k]['at'], q) >= 1.5 for q in xy0)]
        if not clear:
            return ws[0] if ws else ck
        others = clear

        def off(k):
            return abs(wrap180(float(self.setups[k].get('facing') or 0) - cf))
        wide = [k for k in others if 25.0 <= off(k) <= 100.0] or others
        return max(wide, key=lambda k: (dist(self.setups[k]['at'], self.card_cam), -off(k)))

    def card_key(self):
        """the set-up at the card's own viewpoint: the bible's `card` set-up, else the one synthesized there."""
        for k in self.setup_keys:
            if self.setups[k]['card']:
                return k
        return None

    def _plan_box(self):
        pts = [q for m in self.marks.values() for q in m['samples']] + [s['xy'] for s in self.spots.values()]
        pts += [self.card_cam] + [self.setups[k]['at'] for k in self.base_keys]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def _present_xy(self, t):
        """{tag: xy} of the people in the place at t (a hidden person placed at their spot too)."""
        out = {}
        for p in self.tags:
            st = self.at(p, t)
            if st['present'] and st['xy']:
                out[p] = st['xy']
        return out

    def _card_order_of(self, tags, xy):
        return [x[2] for x in sorted((round(wrap180(bearing(sub(xy[p], self.card_cam)) - self.card_facing), 6),
                                      self.tags.index(p), p) for p in tags)]

    def _order_su(self, su, tags, xy):
        items = []
        for p in tags:
            rel = wrap180(bearing(sub(xy[p], su['at'])) - su['facing'])
            items.append((round(rel, 6), self.tags.index(p), p, rel))
        items.sort()
        return [x[2] for x in items], [x[3] for x in items]

    def _synth_setups(self):
        """the opener's set-up is the card's own viewpoint (a place with no `card` set-up
        gets one there, 'K'); the wides of the film come from a high set-up the plan builds by the wide rule: on the card's
        side of the main line, every pair in the card's left-to-right order, 30-50 degrees off the card's azimuth around
        the people's centroid, 0.6-1.0 of the card's distance, 4-6 m up looking down 20-35 degrees (p403 widetest V2, the
        only variant that passed: card_copy 3.00, sides 1.00). 'W' from the people's first positions, 'W2' where they stand
        later when that is more than resynth_m away. Synthesized set-ups are wide-only."""
        V = lib()['v403']
        if not self.card_key():
            k = self._free_key('K')
            w = V['words']['setup_card']
            self.setups[k] = {'key': k, 'at': self.card_cam, 'facing': rnd(self.card_facing, 2), 'card': True,
                              'derived': False, 'auto': True, 'high': False, 'low': False, 'en': w['en'], 'zh': w['zh'],
                              'behind_en': '', 'behind_zh': '', 'synth': 'card'}
            self.setup_keys.append(k)
            self.synth[k] = 'card'
        if not self.tags:
            return
        times = sorted(set([0.0] + [(b['ts'] + b['te']) / 2.0 for b in self.beats] + [self.dur]))
        cents = []
        for t in times:
            xy = self._present_xy(t)
            if not xy:
                continue
            pts = list(xy.values())
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            if not cents or all(dist(c, c0) > V['wide']['resynth_m'] for c0, _ in cents):
                cents.append((c, t))
        made = []
        for c, t in cents:
            if len(made) >= V['wide']['max_synth']:
                break
            su = self._make_wide(c, t)
            if su and all(dist(su['at'], m_['at']) > 1.0 for m_ in made):
                made.append(su)
                k = self._free_key('W')
                su['key'] = k
                self.setups[k] = su
                self.setup_keys.append(k)
                self.synth[k] = 'wide'

    def ceiling(self):
        """(interior, the ceiling's height in metres or None). An interior is a place with
        `exterior: false` (or `interior: true`, or a ceiling and no `exterior: true`); the height is `ceiling_m` (the place
        or its plan), else the metres the ceiling's own words give ("a low beamed ceiling about 2.6 m up", 约2.6米)."""
        pl = self.place
        interior = pl.get('exterior') is False or pl.get('interior') is True or \
            (bool(pl.get('ceiling')) and pl.get('exterior') is not True)
        c = pl.get('ceiling_m', self.plan_in.get('ceiling_m'))
        if not isinstance(c, (int, float)) or isinstance(c, bool):
            c = None
            words = pl.get('ceiling')
            txt = ' '.join(v for v in ((words.get('en'), words.get('zh')) if isinstance(words, dict) else (words,))
                           if isinstance(v, str))
            m = re.search(r'(\d+(?:\.\d+)?)\s*(?:m\b|metres?\b|meters?\b|米)', txt)
            if m:
                c = float(m.group(1))
        return interior, (float(c) if c else None)

    def _make_wide(self, c, t):
        V = lib()['v403']
        W = V['wide']
        dc = dist(self.card_cam, c)
        if dc < W['min_card_dist']:
            return None
        xy = self._present_xy(t)
        tags = [p for p in self.tags if p in xy and not self.hide_mark(p, t)]
        if not tags:
            return None
        card_o = self._card_order_of(tags, xy)
        azc = bearing(sub(self.card_cam, c))
        box = None
        if not self.auto:
            x0, y0, x1, y1 = self._plan_box()
            m = W['box_margin']
            box = (x0 - m, y0 - m, x1 + m, y1 + m)
        pa = pb = None
        if self.main and self.main[0] in xy and self.main[1] in xy:
            pa, pb = xy[self.main[0]], xy[self.main[1]]
        span = hfov_for('84', self.aspect) / 2.0 - 3.0
        lo, hi = W['high_m']
        interior, ceil = self.ceiling()
        mode = 'high'
        if interior:
            # indoors the high set-up stays under the ceiling (0.3 m below it); under about 2.4 m,
            # or with no height known, it is the room's corner at standing-eye height + 0.5 m
            if ceil and ceil >= W['ceiling_min']:
                mode, hi = 'ceiling', min(hi, ceil - W['ceiling_gap'])
                lo = min(lo, hi)
            else:
                mode, lo, hi = 'corner', W['corner_m'], W['corner_m']
        for a in sorted([W['az_min'] + 2.5 * i for i in range(int((W['az_max'] - W['az_min']) / 2.5) + 1)],
                        key=lambda x: (abs(x - 40.0), x)):
            cands = []
            for sg in (1, -1):
                for fac in (W['dist_synth'], 0.7, 0.9, W['dist_min'], W['dist_max']):
                    d = fac * dc
                    at = add(c, mul(unit(azc + sg * a), d))
                    if box and not (box[0] <= at[0] <= box[2] and box[1] <= at[1] <= box[3]):
                        continue
                    su = {'at': at, 'facing': bearing(sub(c, at))}
                    if pa is not None and self._card_rel(at, pa, pb) == -1:
                        continue
                    o, rels = self._order_su(su, tags, xy)
                    if o != card_o or max(abs(r) for r in rels) > span:
                        continue
                    h = min(hi, max(lo, W['aim_m'] + d * math.tan(math.radians(27.0))))
                    tilt = math.degrees(math.atan((h - W['aim_m']) / max(0.1, d)))
                    if mode == 'high' and not (W['tilt'][0] <= tilt <= W['tilt'][1]):
                        continue
                    near = min(((self._mark_dist(m_, at), k_) for k_, m_ in self.marks.items()), default=(1e9, None))
                    cands.append(((0 if near[0] <= W['near_m'] else 1), round(near[0], 3), -sg, fac, at, su['facing'], h,
                                  tilt, near))
                    break
            if cands:
                cands.sort(key=lambda x: x[:3])
                _, _, _, fac, at, fw, h, tilt, near = cands[0]
                return self._wide_su(at, fw, h, tilt, near, c, t, mode)
        return None

    def _wide_su(self, at, fw, h, tilt, near, c, t, mode='high'):
        V = lib()['v403']
        W = V['wide']
        Wd = V['words']
        out = {'at': (rnd(at[0], 3), rnd(at[1], 3)), 'facing': rnd(fw, 2), 'card': False, 'derived': False, 'auto': True,
               'high': True, 'low': False, 'behind_en': '', 'behind_zh': '', 'synth': 'wide',
               'h': int(round(h)) if mode == 'high' else round(h, 1), 'tilt': max(1, int(round(tilt))), 't': t, 'c': c,
               'mode': mode}
        tgt = min(((self._mark_dist(m_, c), k_) for k_, m_ in self.marks.items()), default=(1e9, None))
        for lg in ('en', 'zh'):
            if near[1] is not None and near[0] <= W['near_m']:
                nw = fill(Wd['high_near_mark'][lg], name=self._name(near[1], lg))
            else:
                lat, dep = self._lat_depth(at)
                if lat in ('at_cam', 'behind'):
                    lat, dep = 'ahead', 'near'
                L_ = lib()['words']
                nw = fill(Wd['high_near_free'][lg], lat=L_['lat_' + lat][lg], depth=L_['depth_' + dep][lg])
            if tgt[1] is not None and tgt[0] <= 4.0:
                tw = self._name(tgt[1], lg)
            else:
                ppl = [p for p in self.tags if self.at(p, t)['present']]
                tw = (lib()['words']['and'][lg]).join(ppl) if ppl else lib()['words']['the_place'][lg]
            key = {'high': 'setup_high', 'ceiling': 'setup_ceiling', 'corner': 'setup_corner'}[mode]
            out[lg] = fill(Wd[key][lg], near=nw, h=('%g' % out['h']), tilt=out['tilt'], target=tw)
        return out

    def wide_ok(self, setup_key, beat, first=False, view=None):
        """(ok, [reasons]) for a wide of this beat from this set-up: the card's side of the
        main line, every pair present in the card's left-to-right order, 30-50 degrees off the card's azimuth around the
        people's centroid, 0.6-1.0 of the card's distance, never a far long-lens view, and the first wide of the
        generation high with its metres in the set-up's words. Read at the start, the middle and the end of the shot."""
        W = lib()['v403']['wide']
        su = self.setups.get(setup_key)
        if not su:
            return False, ['no set-up']
        b = self._nb(beat)
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        why = []
        for t in sorted(set([ts + 0.01, (ts + te) / 2.0, te - 0.01])):
            xy = self._present_xy(t)
            tags = [p for p in self.tags if p in xy and not self.hide_mark(p, t)]
            if not tags:
                continue
            pts = [xy[p] for p in tags]
            c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            dc = dist(self.card_cam, c)
            if dc < 0.5:
                why.append('the people stand at the card\'s viewpoint')
                continue
            az = abs(wrap180(bearing(sub(su['at'], c)) - bearing(sub(self.card_cam, c))))
            if az < W['az_floor']:
                why.append('%d deg off the card (the card picture)' % int(round(az)))
            elif not (W['az_min'] - 0.5 <= az <= W['az_max'] + 0.5):
                why.append('%d deg off the card (30-50)' % int(round(az)))
            r = dist(su['at'], c) / dc
            if not (W['dist_min'] - 0.02 <= r <= W['dist_max'] + 0.02):
                why.append('%.2f of the card\'s distance (0.6-1.0)' % r)
            if self.main and self.main[0] in xy and self.main[1] in xy:
                s = self._card_rel(su['at'], xy[self.main[0]], xy[self.main[1]])
                if s == -1 or (s and s != self.camera_side_at(t)):
                    why.append('the far side of the line of %s and %s' % (self.main[0], self.main[1]))
            o, rels = self._order_su(su, tags, xy)
            if any(abs(x) >= 90 for x in rels):
                why.append('someone behind the lens')
            elif o != self._card_order_of(tags, xy):
                why.append('the order %s, the card has %s' % (' '.join(o), ' '.join(self._card_order_of(tags, xy))))
        if view in W['long_views']:
            why.append('a long-lens view')
        if first and not (su.get('high') and re.search(r'\d', (su.get('en') or '') + (su.get('zh') or ''))):
            why.append('the first wide is not high (4-6 m, the metres in its words)')
        return (not why), list(dict.fromkeys(why))

    # ------------------------------------------------------------ what a set-up sees

    def _rel(self, su, xy):
        return wrap180(bearing(sub(xy, su['at'])) - su['facing'])

    def _right(self, su):
        return unit(su['facing'] + 90)

    def sees(self, setup_key, tag, t):
        """'front' | 'three_quarter' | 'profile' | 'back' | 'absent': the angle between the person's facing and the
        person→camera direction: <=30 front, <=60 three-quarter, <=120 profile, else back."""
        st = self.at(tag, t)
        if not st['present']:
            return 'absent'
        su = self.setups.get(setup_key)
        if not su:
            return 'absent'
        v = sub(su['at'], st['xy'])
        if norm(v) < 0.05:
            return 'front'
        ang = abs(wrap180(bearing(v) - (st['faces'] or 0.0)))
        S = lib()['sees_deg']
        if ang <= S['front']:
            return 'front'
        if ang <= S['three_quarter']:
            return 'three_quarter'
        if ang <= S['profile']:
            return 'profile'
        return 'back'

    def sees_deg(self, setup_key, tag, t):
        st = self.at(tag, t)
        su = self.setups.get(setup_key)
        if not st['present'] or not su:
            return None
        return rnd(abs(wrap180(bearing(sub(su['at'], st['xy'])) - (st['faces'] or 0.0))), 1)

    def order(self, setup_key, tags, t):
        """Left to right on screen: by the bearing from the set-up, relative to its facing (the perspective order, the
        sign of the cross product seen from the camera; it does not depend on pan). People behind the camera (|rel| >= 90)
        are not on screen and are left out."""
        su = self.setups.get(setup_key)
        if not su:
            return []
        items = []
        seen = []
        for i, tag in enumerate(tags or []):
            if tag in seen:
                continue
            seen.append(tag)
            st = self.at(tag, t)
            if not st['present']:
                continue
            rel = self._rel(su, st['xy'])
            if abs(rel) >= 90:
                continue
            items.append((round(rel, 6), round(dist(st['xy'], su['at']), 6), i, tag))
        items.sort()
        return [x[3] for x in items]

    def third(self, setup_key, tag, t, partner=None):
        """'left' | 'right'. With others on screen the third follows the order (a partner first, else the leftmost /
        rightmost of the people in front of the camera), so singles agree with the two-shot; alone (or in the middle) the
        lead room: the third away from the way the person faces on screen."""
        su = self.setups.get(setup_key)
        st = self.at(tag, t)
        if not su or not st['present']:
            return None
        rel = self._rel(su, st['xy'])
        if partner and partner != tag and partner in self.tags:
            sp = self.at(partner, t)
            if sp['present']:
                rp = self._rel(su, sp['xy'])
                if abs(rp) < 90 and abs(rp - rel) > 1e-6:
                    return 'left' if rel < rp else 'right'
        people = [x for x in self.tags if x not in self.groups]
        o = self.order(setup_key, people, t)
        if tag in o and len(o) >= 2:
            if o[0] == tag:
                return 'left'
            if o[-1] == tag:
                return 'right'
        s = dot(unit(st['faces'] or 0.0), self._right(su))
        if abs(s) >= 0.2:
            return 'left' if s > 0 else 'right'
        return 'left' if rel <= 0 else 'right'

    def hand_side(self, setup_key, tag, hand, t):
        """Where the person's own 'left'/'right' hand shows on screen from this set-up: 'left' | 'right', or 'near' /
        'far' when the person is in profile (for the F-OWNSIDE hand rule: "the hand nearer @x")."""
        su = self.setups.get(setup_key)
        st = self.at(tag, t)
        if not su or not st['present'] or hand not in ('left', 'right'):
            return None
        own_r = unit((st['faces'] or 0.0) + 90)
        if hand == 'left':
            own_r = (-own_r[0], -own_r[1])
        s = dot(own_r, self._right(su))
        if abs(s) >= 0.35:
            return 'right' if s > 0 else 'left'
        return 'near' if dot(own_r, sub(su['at'], st['xy'])) > 0 else 'far'

    def hand_check(self, setup_key, tag, hand, t, toward, one_arm=False):
        """F-OWNSIDE hand rule: a written hand side ("in his right hand") stays when the person is one-armed or when
        that hand shows on the screen side of `toward` (the person or thing it reaches to); else (False, words) with
        words = "the hand nearer @x" in the build language."""
        if one_arm or hand not in ('left', 'right'):
            return True, None
        su = self.setups.get(setup_key)
        st = self.at(tag, t)
        if not su or not st['present']:
            return True, None
        txy = self._key_xy(toward, t, st['xy']) if toward else None
        if txy is None:
            return True, None
        own_r = unit((st['faces'] or 0.0) + 90)
        if hand == 'left':
            own_r = (-own_r[0], -own_r[1])
        hs = dot(own_r, self._right(su))
        ts = self._rel(su, txy) - self._rel(su, st['xy'])
        if abs(hs) < 0.15 or abs(ts) < 1e-6 or (hs > 0) == (ts > 0):
            return True, None
        return False, fill(self._w('hand_nearer'), x=toward if toward.startswith('@') else self._name(toward))

    def _screen_side(self, rel, hfov):
        x = math.tan(math.radians(rel)) / math.tan(math.radians(max(1.0, hfov) / 2.0))
        if x < -1.0 / 3:
            return 'left'
        if x > 1.0 / 3:
            return 'right'
        return 'centre'

    def marks_in_view(self, setup_key, hfov, centre=0.0):
        """[(mark_key, 'left'|'centre'|'right')] left to right: a mark is named in view only when its middle (point,
        the middle of a line, the centre of a box) lies inside the field; a mark whose middle is within 1.5 m of the
        set-up is at the camera's own spot and never named."""
        su = self.setups.get(setup_key)
        if not su:
            return []
        hf = float(hfov or self.hfov_default)
        res = []
        for k, m in self.marks.items():
            c = m['c']
            dd = dist(c, su['at'])
            if dd < self.cam_spot:
                continue
            rel = self._rel(su, c)
            if abs(rel - centre) > hf / 2.0 or abs(rel) >= 90:      # read from the re-aimed axis
                continue
            res.append((round(rel, 6), round(dd, 6), k, self._screen_side(rel - centre, hf)))
        res.sort()
        return [(x[2], x[3]) for x in res]

    def _mark_visible(self, k, setup_key, hfov, slack=5.0):
        """'ok' | 'camera' (at the camera's spot) | 'behind' (behind the lens) | 'out' (outside the field): lenient,
        any sample of the mark counts (for B-VIEW)."""
        su = self.setups[setup_key]
        m = self.marks[k]
        hf = float(hfov or self.hfov_default)
        if m['kind'] == 'point' and dist(m['c'], su['at']) < self.cam_spot:
            return 'camera'
        far = [p for p in m['samples'] if dist(p, su['at']) >= self.cam_spot]
        if not far:
            return 'camera'
        rels = [self._rel(su, p) for p in far]
        if all(abs(r) >= 90 for r in rels):
            return 'behind'
        if any(abs(r) <= hf / 2.0 + slack for r in rels):
            return 'ok'
        return 'out'

    def _ray_hit(self, m, O, d, smin):
        if m['kind'] == 'point':
            v = sub(m['c'], O)
            s = dot(v, d)
            if s < smin:
                return None
            return s if abs(cross(d, v)) <= m['r'] else None
        if m['kind'] == 'line':
            a, b = m['pts']
            e = sub(b, a)
            den = cross(d, e)
            if abs(den) < 1e-9:
                return None
            w = sub(a, O)
            s = cross(w, e) / den
            u = cross(w, d) / den
            return s if (0 <= u <= 1 and s >= smin) else None
        lo, hi = m['pts']
        tmin, tmax = -1e18, 1e18
        for ax in (0, 1):
            if abs(d[ax]) < 1e-12:
                if not (lo[ax] <= O[ax] <= hi[ax]):
                    return None
                continue
            t1 = (lo[ax] - O[ax]) / d[ax]
            t2 = (hi[ax] - O[ax]) / d[ax]
            tmin, tmax = max(tmin, min(t1, t2)), min(tmax, max(t1, t2))
        if tmax < max(tmin, smin):
            return None
        return max(tmin, smin)

    def behind(self, setup_key, tag, t, hfov):
        """The mark behind the face from this set-up: the first mark the camera→face ray meets beyond the face (low
        marks such as a table last); else the mark nearest the ray in angle, beyond the face, within min(12°, hfov/4)."""
        su = self.setups.get(setup_key)
        st = self.at(tag, t)
        if not su or not st['present']:
            return None
        hf = float(hfov or self.hfov_default)
        O, P = su['at'], st['xy']
        D = dist(O, P)
        if D < 0.05 or abs(self._rel(su, P)) > hf / 2.0 + 2.0:
            return None
        d = nrm(sub(P, O))
        cands = []
        for k, m in self.marks.items():
            if m['kind'] == 'point' and dist(m['c'], O) < self.cam_spot:
                continue
            s = self._ray_hit(m, O, d, D + 0.3)
            if s is not None:
                cands.append((1 if m['low'] else 0, round(s, 6), k))
        if cands:
            cands.sort()
            return cands[0][2]
        tol = min(self.G['behind_tol_deg'], hf / 4.0)
        b0 = bearing(d)
        for k, m in self.marks.items():
            for q in m['samples']:
                dq = dist(q, O)
                if dq <= D + 0.5 or dq < self.cam_spot:
                    continue
                a = abs(wrap180(bearing(sub(q, O)) - b0))
                if a <= tol:
                    cands.append((1 if m['low'] else 0, round(a, 6), round(dq, 6), k))
        if cands:
            cands.sort()
            return cands[0][-1]
        return None

    # ------------------------------------------------------------ eligibility and angles

    def _entering(self, tag, t):
        """True while tag walks in or out of the place (the line is not set until both stand in it)."""
        for k in self.kf.get(tag, []):
            if k['kind'] == 'move' and (k.get('enter') or k.get('exit')) and k['t0'] <= t < k['t1']:
                return True
        return False

    def _side_ok(self, b, setup_key, main=True):
        su = self.setups[setup_key]
        for t in self._samples_t(b):
            pr = self._pair_at(b, t)
            if not pr:
                continue
            if self._entering(pr[0], t) or self._entering(pr[1], t):
                continue        # no line while one of the pair walks in or out
            if self.at(pr[0], t)['moving'] != self.at(pr[1], t)['moving']:
                continue        # one walks past the other: the line turns with the walk (two walking together keep it)
            pa, pb = self.at(pr[0], t)['xy'], self.at(pr[1], t)['xy']
            s = self._card_rel(su['at'], pa, pb)
            if s and s != self.side_for(pr, t) and not (b['cross'] or self._in_cross(t)):
                return False, pr, t
        # every shot stays on the camera side of the MAIN pair's line while both
        # stand in the place, a shot about another pair included, whenever some set-up of the plan can do both
        if main and self.main and self._main_line_feasible(b):
            bad = self._main_side_bad(b, su)
            if bad:
                return False, (self.main[0], self.main[1]), bad
        return True, None, None

    def _main_side_bad(self, b, su):
        """the second at which this set-up stands across the main pair's line (both in the place and still), or None."""
        a, c = self.main[0], self.main[1]
        if b['cross']:
            return None
        for t in self._samples_t(b):
            sa, sc_ = self.at(a, t), self.at(c, t)
            if not (sa['present'] and sc_['present']) or self._entering(a, t) or self._entering(c, t):
                continue
            if sa['moving'] != sc_['moving'] or self._in_cross(t):
                continue
            s = self._card_rel(su['at'], sa['xy'], sc_['xy'])
            if s and s != self.camera_side_at(t):
                return t
        return None

    def _main_line_feasible(self, b):
        """some plan set-up keeps both the beat's own line and the main line (else the beat keeps its own only)."""
        key = ('mlf', b['i'], b['ts'], b['te'], b['who'], b['partner'], self.side0, tuple(sorted(self.__dict__.get('_cross_off') or ())))
        memo = self.__dict__.setdefault('_mlf', {})
        if key not in memo:
            ok = False
            for k in self.base_keys:
                su = self.setups[k]
                if self._side_ok(b, k, main=False)[0] and self._main_side_bad(b, su) is None:
                    w = b['who']
                    if w and w in self.tags:
                        st = self.at(w, self._mid_present(w, b))
                        if st['present'] and abs(self._rel(su, st['xy'])) > self.hfov_default / 2.0 + self.G['bearing_slack']:
                            continue
                    ok = True
                    break
            memo[key] = ok
        return memo[key]

    def eligible(self, beat, setup_key, hfov=None):
        """(ok, reason): a set-up across the line of a beat that holds two people is out unless the beat is a `cross`
        beat; the subject's bearing must lie within ±(hfov/2 + 20°) of the set-up's facing."""
        b = self._nb(beat)
        su = self.setups.get(setup_key)
        if not su:
            return False, 'no set-up %s' % setup_key
        w = b['who']
        if w and w in self.tags and not self._present_in(w, b['ts'], max(b['te'], b['ts'] + 0.01)):
            return False, '%s is not in the place during %s-%s s' % (w, fmt_t(b['ts']), fmt_t(b['te']))
        ok, pr, t = self._side_ok(b, setup_key)
        if not ok:
            return False, 'set-up %s stands across the line of %s and %s (at %s s)' % (setup_key, pr[0], pr[1], fmt_t(t))
        if w and w in self.tags:
            t = self.where_t(w, b)      # the shot's one sample second
            st = self.at(w, t)
            if st['present']:
                if dist(st['xy'], su['at']) < 0.6:
                    return False, 'set-up %s stands where %s stands' % (setup_key, w)
                hf = float(hfov or self.hfov_default)
                rel = self._rel(su, st['xy'])
                if abs(rel) > hf / 2.0 + self.G['bearing_slack']:
                    return False, '%s is %d° off the look of set-up %s' % (w, int(round(rel)), setup_key)
        return True, 'ok'

    def _mid_present(self, tag, b):
        tm = (b['ts'] + b['te']) / 2.0
        if self.at(tag, tm)['present']:
            return tm
        for t in self._samples_t(b):
            if self.at(tag, t)['present']:
                return t
        fp = self._first_present(tag, b['ts'], max(b['te'], b['ts'] + 0.01))
        return fp if fp is not None else tm

    def _partner_in_frame(self, b, setup_key, w, p, hfov=None):
        """the angle's partner lies inside the frame aimed at the subject on its third, each read at the
        second WHERE reads them (the same test as frame_modes)."""
        su = self.setups[setup_key]
        hf = float(hfov or self.hfov_default)
        tw, tp = self.where_t(w, b), self.where_t(p, b)
        sp = self.at(p, tp)
        if not sp['present']:
            return False
        centre = self.frame_centre(setup_key, w, tw, p, hf)[0]
        return self._in_field(su, sp['xy'], centre, hf)

    def angle_ok(self, beat, setup_key, angle_key, partner=None, t=None, hfov=None):
        """(ok, reason). ots / along_arm: the partner between the camera and the subject, within 25° of the line of
        sight; depth_two: >= 1.5 m apart in depth; profile: computed sees == profile; frame_in_frame: an opening mark on
        the line of sight (or framing the subject); face classes: the subject seen front, three-quarter or in profile.
        4.0.2: over the shoulder and two in depth also need the partner inside the frame (the field read
        as WHERE reads it), the shoulder clearly nearer than the face (at most presence.ots_near_ratio of its distance),
        and the near person of a two in depth nearer than the subject by presence.depth_near_m."""
        b = self._nb(beat)
        su = self.setups.get(setup_key)
        if not su:
            return False, 'no set-up %s' % setup_key
        rule = lib()['angle_rules'].get(angle_key)
        if not rule:
            return True, 'no rule'
        w = b['who']
        p = partner if partner else b['partner']
        if t is None:
            t = self.where_t(w, b) if w else (b['ts'] + b['te']) / 2.0     # the shot's one sample second
        if not w or w not in self.tags:
            return True, 'no subject'
        sw = self.at(w, t)
        if not sw['present']:
            return False, '%s is not in the place' % w
        sees = self.sees(setup_key, w, t)
        if rule in ('over', 'depth', 'two_profile', 'partner'):
            if not p or p not in self.tags:
                return False, '%s needs a partner' % angle_key
            sp = self.at(p, t)
            if not sp['present']:
                return False, '%s: %s is not in the place' % (angle_key, p)
        PR = lib()['presence']
        if rule == 'over':
            O = su['at']
            ds, dp = dist(O, sw['xy']), dist(O, sp['xy'])
            a = abs(wrap180(bearing(sub(sp['xy'], O)) - bearing(sub(sw['xy'], O))))
            if dp >= ds - 0.3:
                return False, '%s from %s: %s is not between the camera and %s' % (angle_key, setup_key, p, w)
            if dp > PR['ots_near_ratio'] * ds:
                return False, '%s from %s: %s (%.1f m) is not clearly nearer than %s (%.1f m)' % (angle_key, setup_key, p, dp, w, ds)
            if not self._partner_in_frame(b, setup_key, w, p, hfov):
                return False, '%s from %s: %s falls outside the frame' % (angle_key, setup_key, p)
            if a > self.G['ots_deg']:
                return False, '%s from %s: %s is %d° off the line of sight to %s (max %d°)' % (
                    angle_key, setup_key, p, int(round(a)), w, self.G['ots_deg'])
            if a < self.G['ots_min_deg']:
                return False, '%s from %s: %s stands right on the line of sight and hides %s' % (angle_key, setup_key, p, w)
            if sees not in ('front', 'three_quarter', 'profile'):
                return False, '%s from %s sees %s from behind' % (angle_key, setup_key, w)
            if self.sees(setup_key, p, t) == 'front':
                # the near person faces the lens (a driver seen from the dashboard): there is no shoulder to look over,
                # and the model turns it into a shot from behind them
                return False, '%s from %s: %s faces the camera, no shoulder to look over' % (angle_key, setup_key, p)
            return True, 'ok'
        if rule == 'depth':
            f = unit(su['facing'])
            dd = abs(dot(sub(sw['xy'], su['at']), f) - dot(sub(sp['xy'], su['at']), f))
            if dd < self.G['depth_two_m']:
                return False, 'depth_two from %s: %s and %s are %.1f m apart in depth (min %.1f)' % (
                    setup_key, w, p, dd, self.G['depth_two_m'])
            O = su['at']
            if dist(O, sp['xy']) > min(dist(O, sw['xy']) - PR['depth_near_m'], PR['depth_near_ratio'] * dist(O, sw['xy'])):
                return False, 'depth_two from %s: the near person %s is not clearly nearer than %s (%.1f m nearer, at most %.2f of the distance)' % (
                    setup_key, p, w, PR['depth_near_m'], PR['depth_near_ratio'])
            if not self._partner_in_frame(b, setup_key, w, p, hfov):
                return False, 'depth_two from %s: %s falls outside the frame' % (setup_key, p)
            return True, 'ok'
        if rule == 'profile':
            return (sees == 'profile'), ('ok' if sees == 'profile' else 'profile from %s: %s is seen %s' % (setup_key, w, sees))
        if rule == 'two_profile':
            s2 = self.sees(setup_key, p, t)
            ok = sees == 'profile' and s2 == 'profile'
            if ok and not self._partner_in_frame(b, setup_key, w, p, hfov):
                return False, 'two_profile from %s: %s falls outside the frame' % (setup_key, p)     # 4.0.2 (P)
            return ok, 'ok' if ok else 'two_profile from %s: %s %s, %s %s' % (setup_key, w, sees, p, s2)
        if rule == 'face':
            ok = sees in ('front', 'three_quarter', 'profile')
            return ok, 'ok' if ok else '%s from %s: %s is seen from behind' % (angle_key, setup_key, w)
        if rule == 'back':
            ok = sees in ('back', 'profile')
            return ok, 'ok' if ok else '%s from %s: %s faces the camera' % (angle_key, setup_key, w)
        if rule == 'partner':
            return True, 'ok'
        if rule == 'opening':
            opens = [m for m in self.marks.values() if m['opening']]
            if not opens:
                if self.auto:
                    return True, 'not checked: no plan'
                return False, 'frame_in_frame: the plan has no opening'
            O, P = su['at'], sw['xy']
            D = dist(O, P)
            d = nrm(sub(P, O))
            hf = self.hfov_default
            for m in opens:
                s = self._ray_hit(dict(m, r=max(m['r'], 0.6)), O, d, 0.5)
                if s is not None and s < D - 0.3:
                    return True, 'ok'
                if self._mark_dist(m, P) <= 1.2 and abs(self._rel(su, self._near_pt(m, P))) <= hf / 2.0:
                    return True, 'ok'
            return False, 'frame_in_frame from %s: no opening on the line of sight to %s' % (setup_key, w)
        return True, 'ok'

    # ------------------------------------------------------------ opener and end

    def hide_mark(self, tag, t):
        """the mark a person hides behind at t, from the spot's own words ("behind the stack of
        tyres", 轮胎垛后面); None when the person is not at such a spot."""
        st = self.at(tag, t)
        if not st['present'] or not st['xy']:
            return None
        sp = st['spot']
        if not sp or sp not in self.spots:
            for k, s_ in self.spots.items():
                if dist(s_['xy'], st['xy']) <= self.G['spot_snap_m']:
                    sp = k
                    break
        if not sp or sp not in self.spots:
            return None
        return self._spot_hide(sp)

    def _spot_hide(self, sp):
        """the mark a person at spot sp hides behind, only when the spot says so with `hide` (true: the mark its words
        put the person behind; or the mark's key); "behind the bar" alone is a place, never a hiding spot."""
        s_ = self.spots.get(sp) or {}
        hd = s_.get('hide')
        if not hd:
            return None
        if isinstance(hd, str) and hd in self.marks:
            return hd
        en = (s_.get('en') or '').strip()
        zh = (s_.get('zh') or '').strip()
        mk = None
        m = re.match(r'(?i)(?:crouch(?:ed|ing)?\s+|hid(?:den|ing)\s+|tucked\s+)?behind\s+(.+)$', en)
        if m:
            mk = self._match_place(m.group(1))
            if mk not in self.marks:
                # a spot's name can win the match ("the long steel table" names table_left too): the marks alone
                low = m.group(1).lower()
                hit = sorted((-len(self._core(mm['en'])), k) for k, mm in self.marks.items()
                             if len(self._core(mm['en'])) >= 3 and self._core(mm['en']) in low)
                mk = hit[0][1] if hit else mk
        if mk not in self.marks and zh:
            m = re.match(r'(?:蹲在|躲在|藏在|在)?(.+?)(?:后面|后头|背后)', zh)
            if m:
                mk = self._match_place_zh(m.group(1))
        if mk not in self.marks and sp.startswith('behind_'):
            k2 = sp[len('behind_'):]
            mk = k2 if k2 in self.marks else self._match_place(k2.replace('_', ' '))
        return mk if mk in self.marks else None

    def opener(self, beats=None):
        """the opener of every generation is a service shot cut away in the edit: 1.5 s from
        the card's own viewpoint (or the set-up `opener: {"setup": X}` forces), everyone at their own spot with their
        posture and held props, a person who comes in during the first seconds at their entry mark, already inside the
        frame edge and moving; never empty. {'setup', 'size': 'wide', 'who': [left→right], 'spots', 'hidden': {tag: mark},
        'enter': {tag: mark}, 'view', 'move': 'breath', 'sees', 'ok', 'reason', 't1', 'dist'}. None only when switched off
        or the place has no set-up."""
        if not self.opener_on or not self.tags:
            return None
        V = lib()['v403']['opener']
        t1 = min(V['dur'], self.dur)
        pres = [p for p in self.present(0.0, t1)]     # a group present at the start is in the opener too
        tp = {p: self._first_present(p, 0.0, t1) or 0.0 for p in pres}
        hid = {p: self.hide_mark(p, tp[p]) for p in pres}
        hid = {p: m for p, m in hid.items() if m}
        # people who come in during the first seconds stand at their entry mark, mid-stride; with nobody in the place the
        # first ones to come in do, whenever they come
        ent = {}
        moves_in = sorted([(k['t0'], self.tags.index(p), p, k) for p in self.tags if p not in pres
                           for k in self.kf.get(p, []) if k['kind'] == 'move' and k['enter']][:64])
        for t0, _, p, k in moves_in:
            if p not in ent and (t0 <= max(t1, V['enter_window']) + 1e-6 or (not pres and not ent) or
                                 (not pres and ent and abs(t0 - min(x['t0'] for x in ent.values())) <= 1.0)):
                ent[p] = k
        k = self.opener_force if self.opener_force in self.setups else self.opener_key()
        if k is None:
            k = self.setup_keys[0] if self.setup_keys else None
        if k is None:
            return {'setup': None, 'size': 'wide', 'who': pres, 'spots': {}, 'hidden': hid, 'enter': {}, 'view': None,
                    'move': 'breath', 'sees': {}, 'ok': False, 'reason': 'the place has no set-up', 't1': t1, 'dist': None}
        su = self.setups[k]
        xy = {p: self.at(p, tp[p])['xy'] for p in pres if p not in hid}
        for p, m in hid.items():
            mk = self.marks[m]
            xy[p] = min(mk['samples'], key=lambda q: abs(self._rel(su, q)))
        for p, kf in ent.items():
            xy[p] = kf['p0']
        rels = {p: self._rel(su, q) for p, q in xy.items() if q is not None}
        view = None
        for v in V['views']:
            if not rels or max(abs(r) for r in rels.values()) <= hfov_for(v, self.aspect) / 2.0 - 3.0:
                view = v
                break
        view = view or V['views'][-1]
        seen = {p: self.sees(k, p, tp[p]) for p in pres}
        who = sorted(rels, key=lambda p: (round(rels[p], 6), self.tags.index(p)))
        who += [p for p in list(pres) + list(ent) if p not in who]
        pts = [q for q in xy.values() if q is not None]
        dd = None
        if pts:
            c = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
            dd = dist(su['at'], c)
        outv = [p for p, r in rels.items() if abs(r) > hfov_for(view, self.aspect) / 2.0 + self.G['bearing_slack']]
        ok = not outv
        why = 'the card\'s own viewpoint' if su['card'] else 'the set-up the spec forces'
        if outv:
            why = '%s outside the widest view of set-up %s' % (', '.join(outv), k)
        return {'setup': k, 'size': 'wide', 'who': who, 'spots': {p: self.at(p, tp[p])['spot'] for p in pres},
                'hidden': hid, 'enter': {p: kf.get('enter_mark') for p, kf in ent.items()}, 'view': view, 'move': 'breath',
                'sees': seen, 'ok': ok, 'reason': why, 't1': t1, 'dist': dd}

    # ------------------------------------------------------------ 4.0.3: posture, held props, the state items

    _POSE_RX_EN = re.compile(r'\b(?:sit|sits|sitting|seated|crouch(?:es|ing)?|squat(?:s|ting)?|kneel(?:s|ing)?|lies|lying|'
                             r'lean(?:s|ing)?|stand(?:s|ing)?|perched|slumped)\b', re.I)
    _POSE_RX_ZH = re.compile(r'坐|蹲|跪|躺|靠在|站在|站着|趴')

    def pose(self, tag, t):
        """the posture of tag at t ('sits' | 'stands' | 'crouches' | 'kneels' | 'lies' | 'leans'), or None while the
        person walks or is not in the place. 2.3.0: a move that starts and ends in the same posture other than standing
        is a seated (kneeling, lying) slide: the person keeps that posture all through it."""
        st = self.at(tag, t)
        if not st['present']:
            return None
        if st['moving']:
            k = self._move_at(tag, t)
            if k is None:
                return None
            return self.slide_pose(tag, k)
        return self._still_pose(tag, t)

    def _move_at(self, tag, t):
        for k in self.kf.get(tag, []):
            if k['kind'] == 'move' and k['t0'] <= t + 1e-9 < k['t1']:
                return k
        return None

    def slide_pose(self, tag, k):
        """the posture a move keeps from start to end ('sits' for a chair edged closer), or None for a walk (the person
        stands before it or ends it in another posture)."""
        if k.get('enter') or k.get('exit'):
            return None
        before = self.pose(tag, k['t0'] - 1e-3) if k['t0'] > 1e-3 else self._still_pose(tag, 0.0)
        after = self._still_pose(tag, k['t1'] + 1e-3)
        if any(k['t0'] - 1e-3 <= t0 < k['t1'] - 1e-3 and key != before for t0, key in self.poses.get(tag, [])):
            return None     # they get up (or sit) inside the move: a walk between two seats
        if before and before == after and before != 'stands':
            return before
        return None

    def move_slide(self, mv):
        """the posture a blocking move (an item of self.moves) keeps all through, or None for a walk."""
        for k in self.kf.get(mv.get('who'), []):
            if k['kind'] == 'move' and abs(k['t0'] - float(mv['t0'])) < 1e-6:
                return self.slide_pose(mv['who'], k)
        return None

    def move_settles(self, mv):
        """the posture a move ends in when it is a change (stands -> sits), else None (a slide, a walk that ends on
        its feet, an exit)."""
        if mv.get('exit') or self.move_slide(mv):
            return None
        after = self.pose(mv['who'], float(mv.get('t1') or mv['t0']) + 0.05)
        return after if after and after != 'stands' else None

    def move_falls(self, mv, contacts=()):
        """2.3.0: a posture change by a fall or a throw: the move's words fall ("going down flat on his back", 仰面倒下),
        or the mover is thrown or struck down by a contact (contacts: [(second, receiver)]) at its start."""
        if not self.move_settles(mv):
            return False
        F = lib()['v403'].get('pose_fall') or {}
        how = mv.get('how')
        texts = [how.get('en') or '', how.get('zh') or ''] if isinstance(how, dict) else [how or '']
        if any(re.search(F.get('fall_en') or '(?!)', x, re.I) or re.search(F.get('fall_zh') or '(?!)', x) for x in texts if x):
            return True
        t0, t1 = float(mv['t0']), float(mv.get('t1') or mv['t0'])
        return any(who == mv['who'] and t0 - 1.0 <= float(t) <= t1 + 0.1 for t, who in contacts or ())

    def fall_words(self, mv, lang=None):
        """the words of a fall into the posture the move ends in ("falls flat on his back there", 仰面倒在那里)."""
        key = self.move_settles(mv)
        w = (lib()['v403'].get('pose_fall') or {}).get(key or '')
        if not isinstance(w, dict):
            return ''
        return fill(w[lang or self.lang], pos=self.pronouns_pos(mv['who']))

    def pronouns_pos(self, tag):
        pr = (self.pronouns or {}).get(tag) or 'they'
        return {'he': 'his', 'she': 'her', 'it': 'its'}.get(pr, 'their')

    def pose_word(self, tag, t):
        """2.3.0: one posture at every second: 'walks' while a move is a walk, else the posture (None when absent)."""
        st = self.at(tag, t)
        if not st['present']:
            return None
        return self.pose(tag, t) or 'walks'

    def _still_pose(self, tag, t):
        cur = None
        for t0, key in self.poses.get(tag, []):
            if t0 <= t + 1e-6:
                cur = key
        # a move that ends after the last posture leaves the person standing
        for k in self.kf.get(tag, []):
            if k['kind'] == 'move' and k['t1'] <= t + 1e-6 and not any(t0 >= k['t1'] - 1e-6 and t0 <= t + 1e-6
                                                                        for t0, _ in self.poses.get(tag, [])):
                cur = None
        return cur or 'stands'

    def _pose_word(self, tag, key, lang=None):
        lang = lang or self.lang
        V = lib()['v403']
        tbl = V['poses_pl'] if tag in self.groups else V['poses']
        return (tbl.get(key) or tbl['stands'])[lang]

    def _held(self, tag, t, lang=None):
        if not self.held_fn:
            return ''
        try:
            h = self.held_fn(tag, t, lang or self.lang)
        except Exception:
            h = ''
        return fill(lib()['v403']['words']['held'][lang or self.lang], held=h) if h else ''

    def _posed_loc(self, tag, loc, t, force_pose=False):
        """The place words with the posture: EN "sits on the stone block …", ZH 坐在…; a place that already says a
        posture keeps its own words; standing is said only when force_pose (START, END, the opener)."""
        key = self.pose(tag, t)
        if not key or (key == 'stands' and not force_pose) or not loc:
            return None
        if (self._POSE_RX_ZH if self.lang == 'zh' else self._POSE_RX_EN).search(loc):
            return None
        return self._pose_word(tag, key)

    def _beyond_words(self, tag, mk, t):
        """the mark the camera ray meets beyond a person, said for their facing: behind them when it
        lies at their back, ahead of them when they face it (a back to the camera), deep in the frame when the facing is
        across (the analysis: 10 of 10 "behind him" about a man whose back faced the camera were wrong)."""
        st = self.at(tag, t)
        q = self._near_pt(self.marks[mk], st['xy'])
        a = abs(wrap180(bearing(sub(q, st['xy'])) - (st['faces'] or 0.0)))
        W3 = lib()['v403']['words']
        if a >= 120:
            return fill(self._w('wh_behind'), mark=self._name(mk), pron=self._pron(tag))
        key = 'wh_ahead' if a <= 60 else 'wh_deep'
        return fill(W3[key][self.lang], mark=self._name(mk), pron=self._pron(tag))

    def _pose_into(self, tag, loc, t):
        """WHERE's place words with a posture other than standing ("sits on the stone block …", 坐在…)."""
        if not loc:
            return loc
        bare = re.sub(r'^在', '', loc) if self.lang == 'zh' else loc
        pw = self._posed_loc(tag, bare, t)
        if not pw:
            return loc
        if self.lang == 'zh':
            if loc.startswith('在'):
                return pw + loc[1:]
            if '在' in loc:
                return loc.replace('在', pw, 1)
            return pw.replace('在', '着') + '，' + loc
        return pw + ' ' + loc

    def state_item(self, tag, t, face=True):
        """one person as START, END and the opener say them: the posture and the place, the facing, the props in
        hand ("@maid sits on the stone block across the fire, facing @teo"). One builder, so a continuation's opener
        and START equal the previous END word for word."""
        st = self.at(tag, t)
        if not st['present']:
            return ''
        loc = self._loc(st['xy'], st['spot'])
        fw = self._face_words(tag, t)
        if not loc:
            # the auto plan has no place words: the side of the card's view (as START and END of an auto plan say it)
            lat = self._lat_depth(st['xy'])[0]
            pos = self._w('lat_' + (lat if lat in ('left', 'right', 'ahead') else 'ahead'))
            key = self.pose(tag, t)
            if key and key != 'stands':
                pz = self._pose_word(tag, key)
                pos = (pz.replace('在', '') + '在' + pos) if self.lang == 'zh' else pos
                if self.lang == 'zh':
                    return fill(self._w('auto_item'), tag=tag, pos=pos, face=fw).replace('在' + pz.replace('在', '') + '在', pz, 1) + self._held(tag, t)
                return fill(lib()['v403']['words']['pose_present']['en'], tag=tag, pose=pz, loc=pos, face=fw) + self._held(tag, t)
            return fill(self._w('auto_item'), tag=tag, pos=pos, face=fw) + self._held(tag, t)
        pw = self._posed_loc(tag, loc, t, force_pose=True)
        if pw:
            item = fill(lib()['v403']['words']['pose_present'][self.lang], tag=tag, pose=pw, loc=loc, face=fw)
        else:
            item = fill(self._w('end_present'), tag=tag, loc=loc, face=fw)
        return item + self._held(tag, t)

    def opener_items(self, op=None):
        """the opener's ACTION items, left to right: everyone present as END says them (a continuation: the
        previous generation's END words), a person coming in at their entry mark."""
        op = op or self.opener()
        if not op:
            return []
        t = 0.0
        out = []
        for p in op['who']:
            if p in (op.get('enter') or {}):
                mk = op['enter'][p]
                out.append(fill(lib()['v403']['words']['open_enter'][self.lang], tag=p,
                                mark=self._name(mk) if mk else self._w('the_place')))
                continue
            st = self.at(p, t)
            if not st['present']:
                continue
            w = self.prev_words.get(p)
            pe = (self.prev_end or {}).get(p) if self.prev_end else None
            if w and isinstance(pe, dict) and pe.get('xy') and st['xy'] and dist(_xy(pe['xy']), st['xy']) <= self.G['teleport_m']:
                out.append(w)
            else:
                out.append(self.state_item(p, t))
        return [x for x in out if x]

    def end_items(self):
        """{tag: words} of END (the next generation's opener reads them word for word)."""
        return {p: self.state_item(p, self.dur) for p in self.tags if self.at(p, self.dur)['present']}

    def end_state(self):
        """{tag: {'xy', 'faces', 'present', 'spot', 'beyond'}} at the last second; the next generation's prev_end."""
        out = {}
        for tag in self.tags:
            st = self.at(tag, self.dur)
            out[tag] = {'xy': [st['xy'][0], st['xy'][1]] if st['xy'] else None, 'faces': st['faces'],
                        'present': st['present'], 'spot': st['spot'], 'beyond': st['beyond']}
        return out

    def plan_dict(self):
        """The plan used (auto or given), for resolved.json `plan`."""
        return {'auto': self.auto, 'card_cam': list(self.card_cam), 'card_facing': self.card_facing,
                'marks': {k: {'kind': m['kind'], 'pts': [list(p) for p in m['pts']], 'en': m['en'], 'zh': m['zh'],
                              'exit': m['exit'], 'low': m['low']} for k, m in self.marks.items()},
                'spots': {k: {'at': list(s['xy']), 'en': s['en'], 'zh': s['zh']} for k, s in self.spots.items()},
                'setups': {k: {'at': list(s['at']), 'facing': s['facing'], 'card': s['card'], 'derived': s['derived'],
                               'auto': s['auto'], 'en': s['en'], 'zh': s['zh']} for k, s in self.setups.items()},
                'start': {t: {'xy': list(s['xy']) if s['xy'] else None, 'faces': s['faces'], 'present': s['present'],
                              'spot': s['spot'], 'beyond': s.get('beyond'), 'src': s['src']} for t, s in self.start.items()},
                'camera_side': self.side0, 'camera_side_why': self.side_why}

    def shot_fields(self, shot, hfov=None):
        """The resolved.json v2 blocking fields of one shot: present, sees, order, third, marks_in_view, behind."""
        b = self._nb(shot)
        k = shot.get('setup')
        hf = hfov or self.hfov_default
        tm = (b['ts'] + b['te']) / 2.0
        pres = self.present(b['ts'], max(b['te'], b['ts'] + 0.01))
        return {'present': pres, 'count': self.count(b['ts'], max(b['te'], b['ts'] + 0.01)),
                'sees': {p: self.sees(k, p, self.where_t(p, b)) for p in pres},     # one sample second
                'order': self.order(k, pres, tm),
                'third': self.third(k, b['who'], self.where_t(b['who'], b), b['partner']) if b['who'] in pres else None,
                'marks_in_view': [list(x) for x in self.marks_in_view(k, hf)],
                'behind': {p: self.behind(k, p, self.where_t(p, b), hf) for p in pres}}

    # ------------------------------------------------------------ words

    def _w(self, key):
        d = lib()['words'][key]
        return d[self.lang] if self.lang in d else d['en']

    def _name(self, key, lang=None):
        lang = lang or self.lang
        if not isinstance(key, str):
            return ''
        m = self.marks.get(key)
        if m:
            return (m['zh'] or m['en']) if lang == 'zh' else m['en']
        s = self.spots.get(key)
        if s:
            return (s['zh'] or s['en']) if lang == 'zh' else s['en']
        return key or ''

    def _lat_depth(self, p):
        rel = wrap180(bearing(sub(p, self.card_cam)) - self.card_facing)
        dd = dist(p, self.card_cam)
        if dd < self.cam_spot:
            return 'at_cam', None
        if abs(rel) > 90:
            return 'behind', None
        lat = 'left' if rel < -self.G['lat_deg'] else ('right' if rel > self.G['lat_deg'] else 'ahead')
        return lat, self._depth_cls(p)

    def _depth_max(self):
        if not hasattr(self, '_dmax'):
            f = unit(self.card_facing)
            ds = [dot(sub(q, self.card_cam), f) for m in self.marks.values() for q in m['samples']]
            ds += [dot(sub(s['xy'], self.card_cam), f) for s in self.spots.values()]
            self._dmax = max(ds + [1.0])
        return self._dmax

    def _depth_cls(self, p):
        d = dot(sub(p, self.card_cam), unit(self.card_facing)) / self._depth_max()
        return 'near' if d < 1 / 3.0 else ('mid' if d < 2 / 3.0 else 'far')

    def _loc(self, xy, spot, form='at'):
        """Place words for a position: a spot's own words, else beside the nearest mark, else open-floor words.
        form 'at' = a locative ("at the middle of the table"), 'noun' = for "from/to …"."""
        zh = self.lang == 'zh'
        if xy is not None and not spot:
            for k, s in self.spots.items():
                if dist(s['xy'], xy) <= self.G['spot_snap_m']:
                    spot = k
                    break
        if spot and spot in self.spots:
            w = self._name(spot)
            if zh:
                return re.sub(r'^在', '', w)
            first = w.split(' ', 1)[0].lower()
            preps = lib()['own_side']['en_preps']
            if first not in preps:
                w = 'at ' + w
                first = 'at'
            if form == 'noun':
                if first in ('at', 'on', 'in', 'by'):
                    return w.split(' ', 1)[1]
                return 'the spot ' + w
            return w
        if xy is None or self.auto:
            return ''          # the auto plan has no place words: WHERE uses relations and the set-up's own words
        best = None
        for k, m in self.marks.items():
            d = self._mark_dist(m, xy)
            if d <= self.G['near_mark_m'] and (best is None or (m['low'], d) < (best[0], best[1])):
                best = (m['low'], d, k)
        if best:
            nm = self._name(best[2])
            if best[1] <= 0.6 and self.marks[best[2]]['kind'] == 'point':
                return fill(self._w('loc_at'), name=nm) if form == 'at' or zh else nm
            return fill(self._w('loc_beside'), name=nm) if form == 'at' or zh else fill(self._w('noun_beside'), name=nm)
        lat, dep = self._lat_depth(xy)
        if lat in ('at_cam', 'behind'):
            return self._w('loc_near_cam')
        return fill(self._w('loc_free'), lat=self._w('lat_' + lat), depth=self._w('depth_' + dep))

    def _face_words(self, tag, t):
        st = self.at(tag, t)
        if not st['present']:
            return ''
        xy, f = st['xy'], st['faces'] or 0.0
        best = None
        for o in self.tags:
            if o == tag:
                continue
            so = self.at(o, t)
            if so['present'] and dist(so['xy'], xy) <= 8.0:
                a = abs(wrap180(bearing(sub(so['xy'], xy)) - f))
                if a <= 25 and (best is None or a < best[0]):
                    best = (a, o)
        if best:
            return best[1]
        # a person facing the card's viewpoint faces it (or the near end), never a mark that the
        # facing ray happens to graze on the way ("faces": "camera" read as "facing the red velvet pillars")
        if abs(wrap180(bearing(sub(self.card_cam, xy)) - f)) <= 30:
            return self._w('face_card')
        d = unit(f)
        hits = []
        for k, m in self.marks.items():
            if self._mark_dist(m, xy) < 0.3 and m['kind'] != 'line':
                continue
            s = self._ray_hit(m, xy, d, 0.3)
            if s is not None:
                hits.append((1 if m['low'] else 0, round(s, 6), k))
        if not hits:
            for k, m in self.marks.items():
                if dist(m['c'], xy) < 1.0:
                    continue
                a = abs(wrap180(bearing(sub(m['c'], xy)) - f))
                if a <= 20:
                    hits.append((1 if m['low'] else 0, round(a, 6), k))
        if hits:
            hits.sort()
            return self._name(hits[0][2])
        a = abs(wrap180(bearing(sub(self.card_cam, xy)) - f))
        if a <= 30:
            return self._w('face_card')
        rel = wrap180(f - self.card_facing)
        ar = abs(rel)
        side = 'right' if rel > 0 else 'left'
        if ar <= 22.5:
            return self._w('dir_far')
        if ar <= 67.5:
            return self._w('dir_far_' + side)
        if ar <= 112.5:
            return self._w('dir_' + side)
        if ar <= 157.5:
            return self._w('dir_near_' + side)
        return self._w('dir_near')

    def _join(self, items, sep_key='sep'):
        return self._w(sep_key).join(x for x in items if x)

    def _pron(self, tag):
        p = self.pronouns.get(tag)
        return lib()['pronoun_obj'].get(p, tag) if p else tag

    def setup_words(self, setup_key):
        """The set-up in place words: its own text (EN with a leading "from"), else built from the nearest mark and the
        mark it looks toward."""
        su = self.setups.get(setup_key)
        if not su:
            return ''
        zh = self.lang == 'zh'
        own = su['zh'] if zh else su['en']
        if zh and not own:
            own = ''
        if own:
            if zh:
                if re.match(lib()['setup_zh_verb_rx'], own):
                    return '视点' + own       # the view's position is 视点, 镜头 is a shot
                return '视点在' + own
            return own if re.match(r'(?i)\s*from\b', own) else 'from ' + own
        O = su['at']
        near = None
        for k, m in self.marks.items():
            d = self._mark_dist(m, O)
            if d <= self.G['setup_near_m'] and (near is None or d < near[0]):
                near = (d, k)
        tgt = None
        d = unit(su['facing'])
        hits = []
        for k, m in self.marks.items():
            if near and k == near[1]:
                continue
            s = self._ray_hit(dict(m, r=max(m['r'], 1.0)), O, d, 2.0)
            if s is not None:
                hits.append((1 if m['low'] else 0, round(s, 6), k))
        if not hits:
            for k, m in self.marks.items():
                if near and k == near[1]:
                    continue
                a = abs(self._rel(su, m['c']))
                if a <= 30 and dist(m['c'], O) >= 2.0:
                    hits.append((1 if m['low'] else 0, round(a, 6), k))
        if hits:
            hits.sort()
            tgt = self._name(hits[0][2])
        else:
            pres = [p for p in self.tags if self.start[p]['present']]
            tgt = (self._w('and')).join(pres) if pres else self._w('the_place')
        if near:
            return fill(self._w('setup_gen'), near=self._name(near[1]), target=tgt)
        lat, dep = self._lat_depth(O)
        if lat in ('at_cam', 'behind'):
            return fill(self._w('setup_gen_cam'), target=tgt)
        return fill(self._w('setup_gen_free'), lat=self._w('lat_' + lat), depth=self._w('depth_' + dep), target=tgt)

    def _map_text(self):
        items = []
        for k, m in self.marks.items():
            c = m['c']
            lat, dep = self._lat_depth(c)
            rel = wrap180(bearing(sub(c, self.card_cam)) - self.card_facing)
            nm = self._name(k)
            if lat == 'at_cam':
                txt = fill(self._w('map_at_cam'), name=nm)
                rel = -999
            elif lat == 'behind':
                txt = fill(self._w('map_behind'), name=nm)
                rel = -998
            elif m['kind'] == 'point':
                txt = fill(self._w('map_point'), name=nm, lat=self._w('lat_' + lat), depth=self._w('depth_' + dep))
            else:
                ends = m['pts'] if m['kind'] == 'line' else [m['pts'][0], m['pts'][1]]
                d0, d1 = sorted([self._depth_cls(p) for p in ends], key=['near', 'mid', 'far'].index)
                along = m['kind'] == 'line' and abs(dot(nrm(sub(m['pts'][1], m['pts'][0])), unit(self.card_facing))) > 0.7
                if m['kind'] == 'line' and not along:
                    # a line across the place names the stretch it covers, left to right (four places
                    # read the same, "横在场景的最远处")
                    lats = [self._lat_depth(q)[0] for q in m['pts']]
                    lats = sorted({x for x in lats if x in ('left', 'ahead', 'right')}, key=['left', 'ahead', 'right'].index)
                    if len(lats) == 2:
                        txt = fill(self._w('map_across_span'), name=nm, depth=self._w('depth_' + dep),
                                   l0=self._w('span_' + lats[0]), l1=self._w('span_' + lats[1]))
                    elif len(lats) == 1:
                        txt = fill(self._w('map_point'), name=nm, lat=self._w('lat_' + lats[0]), depth=self._w('depth_' + dep))
                    else:
                        txt = fill(self._w('map_across'), name=nm, depth=self._w('depth_' + dep))
                elif d0 == d1:
                    txt = fill(self._w('map_point'), name=nm, lat=self._w('lat_' + lat), depth=self._w('depth_' + dep))
                else:
                    txt = fill(self._w('map_range'), name=nm, lat=self._w('lat_' + lat), d0=self._w('from_' + d0),
                               d1=self._w('from_' + d1))
            items.append((round(rel, 6), round(dist(c, self.card_cam), 6), txt, nm, k))
        # places that still read alike are told apart by depth: each later one stands behind the one
        # before it (the plan's distance along the card's look)
        same = {}
        for it in items:
            same.setdefault(it[2].replace(it[3], '\x00', 1), []).append(it)
        extra = {}
        f = unit(self.card_facing)
        for grp in same.values():
            if len(grp) < 2:
                continue
            grp = sorted(grp, key=lambda it: dot(sub(self.marks[it[4]]['c'], self.card_cam), f))
            for a_, b_ in zip(grp, grp[1:]):
                extra[b_[4]] = fill(self._w('map_behind_of'), other=a_[3])
        items = [(it[0], it[1], it[2] + extra.get(it[4], '')) for it in items]
        items.sort()
        return fill(self._w('map'), list=self._join([x[2] for x in items]))

    def _card_order(self, t):
        """Present people left to right as the card's camera sees them, then the absent ones (cast order)."""
        pres = []
        for i, tag in enumerate(self.tags):
            st = self.at(tag, t)
            if st['present']:
                pres.append((round(wrap180(bearing(sub(st['xy'], self.card_cam)) - self.card_facing), 6), i, tag))
        pres.sort()
        return [x[2] for x in pres] + [x for x in self.tags if not self.at(x, t)['present']]

    def _start_text(self):
        if self.auto:
            return self._auto_people_text(0.0, 'start_auto')
        items = []
        for tag in self._card_order(0.0):
            st = self.at(tag, 0.0)
            if st['present']:
                # the one state item (posture, place, facing, props), the previous END's own words for a person who
                # starts where the previous generation left them
                w = self.prev_words.get(tag)
                pe = (self.prev_end or {}).get(tag) if self.prev_end else None
                if w and isinstance(pe, dict) and pe.get('xy') and dist(_xy(pe['xy']), st['xy']) <= self.G['teleport_m']:
                    items.append(w)
                else:
                    items.append(self.state_item(tag, 0.0))
            # START lists who is in the place at 0 s; a later entrance is an event of MOVES and
            # LOCKS, never "not in the place yet" beside an attached picture
        return fill(self._w('start'), list=self._join(items or [self._w('wh_nobody')]))

    def _auto_people_text(self, t, key):
        pres = [p for p in self.tags if self.at(p, t)['present']]
        absent = [p for p in self.tags if p not in pres]
        vc = self._virtual_cam(pres, t) if pres else None
        o = self._order_from(vc, pres, t) if vc else pres
        items = []
        for i, p in enumerate(o):
            if len(o) == 1:
                lat = self._lat_depth(self.at(p, t)['xy'])[0]
                pos = self._w('lat_' + (lat if lat in ('left', 'right', 'ahead') else 'ahead'))
            elif i == 0:
                pos = self._w('lat_left')
            elif i == len(o) - 1:
                pos = self._w('lat_right')
            else:
                pos = fill(self._w('between'), l=o[i - 1], r=o[i + 1])
            items.append(fill(self._w('auto_item'), tag=p, pos=pos, face=self._face_words(p, t)))
        for p in absent:
            # only a person who has gone out is named (where they went); nobody is named absent
            st = self.at(p, t)
            if st['beyond'] and t > 0:
                items.append(fill(self._w('end_gone'), tag=p, exit=self._name(st['beyond'])))
        if not items:
            items = [self._w('wh_nobody')]
        gaps = []
        for i in range(len(o) - 1):
            gaps.append(dist(self.at(o[i], t)['xy'], self.at(o[i + 1], t)['xy']))
        steps = max(1, int(round((sum(gaps) / len(gaps)) / self.G['step_m']))) if gaps else 0
        tpl = self._w(key + ('_gap' if gaps else ''))
        return fill(tpl, list=self._join(items), n=steps, t=fmt_t(t))

    def _virtual_cam(self, pres, t):
        """A camera on the clip's camera side of the main line, 5 m from the middle of the people, looking at them."""
        pts = [self.at(p, t)['xy'] for p in pres if self.at(p, t)['present']]
        if not pts:
            return None
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        if self.main:
            a, b, mt = self.main
            pa, pb = self.at(a, mt)['xy'], self.at(b, mt)['xy']
            if self.at(a, t)['present'] and self.at(b, t)['present']:
                pa, pb = self.at(a, t)['xy'], self.at(b, t)['xy']
            d = nrm(sub(pb, pa))
            n = (-d[1], d[0])
            if self._card_rel(add(lerp(pa, pb, 0.5), n), pa, pb) != self.camera_side_at(t):
                n = (-n[0], -n[1])
            at = add(c, mul(n, 5.0))
        else:
            at = self.card_cam
        return {'at': at, 'facing': bearing(sub(c, at))}

    def _order_from(self, cam, tags, t):
        items = []
        for i, tag in enumerate(tags):
            st = self.at(tag, t)
            if st['present']:
                items.append((round(wrap180(bearing(sub(st['xy'], cam['at'])) - cam['facing']), 6), i, tag))
        items.sort()
        return [x[2] for x in items]

    def _order_words(self, o):
        if len(o) == 2:
            return fill(self._w('order_two'), a=o[0], b=o[1])
        return fill(self._w('order_many'), list=self._w('list_sep').join(o))

    def _line_text(self):
        if not self.main:
            return ''
        a, b, t = self.main
        pa, pb = self.at(a, t)['xy'], self.at(b, t)['xy']
        side = self.side0
        pres = [p for p in self.tags if p not in self.groups and self.at(p, t)['present']]
        vc = self._virtual_cam(pres, t)
        # LINE states the order of its own pair only (a third person's place is not on that line,
        # and every shot's WHERE gives it)
        o = self._order_from(vc, [a, b], t)
        mk = self._side_mark(side, pa, pb)
        if mk:
            s = fill(self._w('line_mark'), a=a, b=b, mark=self._name(mk), order=self._order_words(o))
        else:
            s = fill(self._w('line_card' if side == 1 else 'line_far'), a=a, b=b, order=self._order_words(o))
        for bb in self.beats:
            if bb['cross']:
                t2 = bb['te']
                pres2 = [p for p in self.tags if p not in self.groups and self.at(p, t2)['present']]
                if len(pres2) >= 2:
                    o2 = self._order_from(self._virtual_cam(pres2, t2), [x for x in (a, b) if x in pres2] or pres2, t2)
                    s += fill(self._w('line_cross'), t=fmt_t(bb['ts']), order=self._order_words(o2))
        ex = sorted(set(getattr(self, 'line_except', None) or []))
        if ex:
            # the shots whose set-up looks from the other side of the main line (a shot about
            # another pair keeps its own side) are named, so the sentence holds for every shot it covers
            s += fill(self._w('line_except_one' if len(ex) == 1 else 'line_except'), k=ex[0],
                      list=self._w('list_sep').join(str(x) for x in ex))
        return s

    def screen_thirds(self, setup_key, tags, beat, hf=None):
        """the thirds of a frame with no single subject (the opener): split by the screen position
        at each person's sample second, so the thirds keep the left-to-right order. {tag: 'left'|'right'}; {} for fewer than two.
        With hf (the opener's WHERE): each person's true third as the card's frame holds them ('centre' allowed), so the
        words never put someone on a third the plan contradicts."""
        su = self.setups.get(setup_key)
        if not su:
            return {}
        b = self._nb(beat)
        rels = {}
        for p in tags:
            t = self.where_t(p, b)
            st = self.at(p, t)
            if st['present'] and st['xy'] and abs(self._rel(su, st['xy'])) < 90 and not self.hide_mark(p, t):
                rels[p] = self._rel(su, st['xy'])
        if hf:
            h = float(hf) / 2.0
            return {p: ('left' if r / h < -1.0 / 3 else ('right' if r / h > 1.0 / 3 else 'centre')) for p, r in rels.items()}
        if len(rels) < 2:
            return {}
        mid = (min(rels.values()) + max(rels.values())) / 2.0
        return {p: ('left' if r <= mid else 'right') for p, r in rels.items()}

    def line_claim(self, t):
        """(left, right) of the main pair at second t as the LINE sentence states it (its first
        order, then the order after each cross it names), or None."""
        if not self.main:
            return None
        a, b, t0 = self.main
        pres = [p for p in self.tags if p not in self.groups and self.at(p, t0)['present']]
        cl = self._order_from(self._virtual_cam(pres, t0), [a, b], t0)      # as _line_text writes it
        for bb in self.beats:
            if bb['cross'] and bb['ts'] <= t + 1e-6:      # the sentence says "At <ts> s the view crosses …; after that"
                t2 = bb['te']
                pres2 = [p for p in self.tags if p not in self.groups and self.at(p, t2)['present']]
                if len(pres2) >= 2 and self.at(a, t2)['present'] and self.at(b, t2)['present']:
                    cl = self._order_from(self._virtual_cam(pres2, t2), [a, b], t2)
        return tuple(cl) if len(cl) == 2 else None

    def line_inverted(self, setup_key, beat, hfov=None):
        """True when this set-up shows the main pair of the LINE sentence in the other order: both
        are in the frame (frame_modes, the one presence source, read at the shot's one sample second where_t)."""
        su = self.setups.get(setup_key)
        if not su or not self.main:
            return False
        b = self._nb(beat)
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        a, c, _ = self.main
        pres = self.present(ts, te)
        if a not in pres or c not in pres:
            return False
        # who the frame holds comes from the one presence source (frame_modes, read at where_t)
        modes = self.frame_modes(b, setup_key, hfov)
        rel = {}
        for x in (a, c):
            if modes.get(x) not in ('subject', 'sharp', 'soft'):
                return False
            rel[x] = self._rel(su, self.at(x, self.where_t(x, b))['xy'])
        cl = self.line_claim((ts + te) / 2.0)
        if not cl or abs(rel[a] - rel[c]) < 1.0:
            return False
        got = (a, c) if rel[a] < rel[c] else (c, a)
        return got != cl

    def _how_words(self, mv):
        how = mv['how']
        zh = self.lang == 'zh'
        n = mv['steps']
        if zh:
            h = how.get('zh') if isinstance(how, dict) else (how if isinstance(how, str) and re.search(r'[一-鿿]', how) else '')
            return fill(self._w('steps'), n=n) + (('，' + h) if h else '')
        h = _tx(how, 'en') if how else ''
        h = h.strip()
        if h and re.search(r'\bsteps?\s*$', h, re.I):
            return fill(self._w('steps_how'), n=n, how=re.sub(r'\s*\bsteps?\s*$', '', h, flags=re.I))
        return fill(self._w('steps'), n=n) + ((', ' + h) if h else '')

    def _stop_rel(self, who, p1, t):
        best = None
        for o in self.tags:
            if o == who or o in self.groups:
                continue
            so = self.at(o, t)
            if so['present'] and dist(so['xy'], p1) <= self.G['meet_m']:
                d = dist(so['xy'], p1)
                if best is None or d < best[0]:
                    best = (d, o, so['xy'])
        if not best:
            return self._w('stop_there')
        mk = self._between_mark(p1, best[2])
        if mk:
            return fill(self._w('stop_across'), mark=self._name(mk), who=best[1])
        return fill(self._w('stop_steps'), n=max(1, int(round(best[0] / self.G['step_m']))), who=best[1])

    def _between_mark(self, a, b):
        d = sub(b, a)
        Ln = norm(d)
        if Ln < 0.3:
            return None
        u = nrm(d)
        for k, m in self.marks.items():
            if m['kind'] == 'point':
                continue
            s = self._ray_hit(m, a, u, 0.0)
            if s is not None and s < Ln:
                return k
        return None

    def _move_sentence(self, mv):
        """the move's sentence; a move that ends in a posture other than standing (`pose` on the move, "sits") says it at
        its arrival ("…, and stops about 1 step from @carla at 3.9 s; at 3.9 s she sits down there")."""
        s = self._move_sentence0(mv)
        if mv.get('exit') or self._chained(mv) or not s:
            return s
        sl = self.move_slide(mv)
        if sl:
            # 2.3.0: a seated (kneeling, lying) slide keeps its posture: no settle verb
            still = (lib()['v403'].get('pose_still') or {}).get(sl)
            end = '。' if self.lang == 'zh' else '.'
            return (s.rstrip('.。') + ('，' if self.lang == 'zh' else ', ') + still[self.lang] + end) if still else s
        key = self.move_settles(mv)
        act = (lib()['v403'].get('pose_arrive') or {}).get(key or '')
        if act and self.move_falls(mv, getattr(self, 'contacts', ())):
            act = {self.lang: self.fall_words(mv)}      # 2.3.0: thrown or falling, never "lies down there"
        if not act:
            return s
        end = '。' if self.lang == 'zh' else '.'
        return fill(lib()['v403']['words']['pose_arrive_line'][self.lang], text=s.rstrip('.。'), b=fmt_t(mv['t1']), who=mv['who'],
                    spron=self._subj_pron(mv['who']), act=act[self.lang]).rstrip('.。') + end

    def _move_sentence0(self, mv):
        who, t0, t1 = mv['who'], mv['t0'], mv['t1']
        fs = mv['from_state']
        if mv['enter']:
            frm = self._name(mv['enter'])
        else:
            frm = self._loc(fs['xy'], fs['spot'], 'noun')
            if self.lang == 'en' and ',' in frm:
                frm += ','
        W3 = lib()['v403']['words']
        if mv['exit'] and self._is_door(mv['to']):
            # an exit through a door is the act of the door, never "from the door to the door"
            door = self._name(mv['to'])
            near = self._mark_dist(self.marks[mv['to']], fs['xy']) <= 1.5 if fs.get('xy') else True
            return fill(W3['exit_door_here' if near else 'exit_door_walk'][self.lang], a=fmt_t(t0), b=fmt_t(t1), who=who,
                        frm=frm, door=door, pron=self._pron(who), verb=self._w('verb_run') if mv['run'] else self._w('verb_walk'))
        if mv['enter'] and self._is_door(mv['enter']) and not mv['exit'] and \
                self._mark_dist(self.marks[mv['enter']], mv['p1']) <= 1.2:
            how = self._how_words(mv)
            return fill(W3['enter_door_stay'][self.lang], a=fmt_t(t0), b=fmt_t(t1), who=who, door=self._name(mv['enter']),
                        how=how)
        # a leg of a chain (the same person's next move starts where this one ends) is no stop; a run through a
        # door leaves it swinging (only a walk-in pulls the door shut behind)
        on = self._chained(mv)
        if mv['enter'] and self._is_door(mv['enter']) and not mv['exit']:
            if mv['mark1'] and not mv['spot1'] and self.marks[mv['mark1']]['kind'] == 'point':
                to_ = self._name(mv['mark1'])
            else:
                to_ = self._loc(mv['p1'], mv['spot1'], 'noun')
            key = ('enter_door_run' if mv['run'] else 'enter_door') + ('_on' if on else '')
            return fill(W3[key][self.lang], a=fmt_t(t0), b=fmt_t(t1), who=who, door=self._name(mv['enter']),
                        pron=self._pron(who), verb=self._w('verb_run') if mv['run'] else self._w('verb_walk'), to=to_,
                        steps=self._how_words(mv), rel='' if on else self._stop_rel(who, mv['p1'], t1),
                        spron=self._subj_pron(who))
        if mv['exit']:
            ex = self._name(mv['to']) if isinstance(mv['to'], str) else self._loc(mv['p1'], None, 'noun')
            back = [m2 for m2 in self.moves if m2['who'] == who and m2['enter'] and m2['t0'] >= t1 - 1e-6]
            if back:
                # an exit with a later re-entry is an interval, never "in no shot" from the exit on
                m2 = min(back, key=lambda m_: m_['t0'])
                return fill(lib()['presence']['move_exit_back'][self.lang], a=fmt_t(t0), b=fmt_t(t1), c=fmt_t(m2['t0']), who=who,
                            frm=frm, to=ex, pron=self._subj_pron(who), verb=self._w('verb_run') if mv['run'] else self._w('verb_walk'))
            return fill(self._w('move_exit'), a=fmt_t(t0), b=fmt_t(t1), who=who, frm=frm, to=ex,
                        pron=self._subj_pron(who), verb=self._w('verb_run') if mv['run'] else self._w('verb_walk'))
        if mv['mark1'] and not mv['spot1'] and self.marks[mv['mark1']]['kind'] == 'point':
            to = self._name(mv['mark1'])
        else:
            to = self._loc(mv['p1'], mv['spot1'], 'noun')
        verb = self._w('verb_run') if mv['run'] else self._w('verb_walk')
        key = 'move_enter' if mv['enter'] else 'move'
        if on:
            return fill(W3[key + '_on'][self.lang], a=fmt_t(t0), b=fmt_t(t1), who=who, frm=frm, to=to,
                        steps=self._how_words(mv), verb=verb, spron=self._subj_pron(who))
        return fill(self._w(key), a=fmt_t(t0), b=fmt_t(t1), who=who, frm=frm, to=to, steps=self._how_words(mv),
                    rel=self._stop_rel(who, mv['p1'], t1), verb=verb)

    def _chained(self, mv):
        """True when the same person's next move starts where this one ends (within 0.3 s): a leg of a chase
        or of a walk with turns, printed with no stop (a real stop is the chain's last leg, or a pause before the next)."""
        if mv.get('exit'):
            return False
        for m2 in self.moves:
            if m2 is not mv and m2['who'] == mv['who'] and -0.05 <= m2['t0'] - mv['t1'] <= 0.3:
                return True
        return False

    _DOOR_EN = re.compile(r'\b(?:door|doors|gate|hatch|trapdoor)\b(?!way)', re.I)

    def _is_door(self, key):
        """a mark that is a door one opens (a door, a gate, a hatch; never a doorway or an arch)."""
        m = self.marks.get(key) if isinstance(key, str) else None
        if not m:
            return False
        if self._DOOR_EN.search(m['en'] or ''):
            return True
        z = m.get('zh') or ''
        return bool(re.search(r'门(?!口|道|洞|廊|框)', z)) and not re.search(r'doorway|arch|opening', m['en'] or '', re.I)

    # ------------------------------------------------------------ screen direction

    OPP = {'away': 'toward', 'toward': 'away', 'ltr': 'rtl', 'rtl': 'ltr'}

    def _move_kf(self, tag, ts, te):
        """The move keyframe of tag that overlaps [ts, te) the most (a walk, a run, an entrance, an exit), or None."""
        best = None
        for k in self.kf.get(tag, []):
            if k['kind'] != 'move' or dist(k['p0'], k['p1']) < 0.3:
                continue
            ov = min(te, k['t1']) - max(ts, k['t0'])
            if ov <= 1e-6:
                continue
            if best is None or ov > best[0] + 1e-9:
                best = (ov, k)
        return best[1] if best else None

    def dir_of(self, setup_key, k):
        """(class, deg) of a move keyframe seen from a set-up: deg = the bearing of the motion against the set-up's
        facing (clockwise +); |deg| <= 45: 'away' from the lens, >= 135: 'toward' it, else across the frame, 'ltr' (left
        to right) for deg > 0, 'rtl' for deg < 0."""
        su = self.setups.get(setup_key)
        d = wrap180(bearing(sub(k['p1'], k['p0'])) - su['facing'])
        ad = abs(d)
        if ad <= 45:
            c = 'away'
        elif ad >= 135:
            c = 'toward'
        else:
            c = 'ltr' if d > 0 else 'rtl'
        return c, rnd(d, 1)

    def _seen_moving(self, setup_key, tag, k, ts, te):
        """True when the set-up has tag in front of the lens at some second of the move inside [ts, te)."""
        su = self.setups.get(setup_key)
        a, b = max(ts, k['t0']), min(te, k['t1'])
        if b <= a:
            return False
        for u in (0.0, 0.25, 0.5, 0.75, 0.99):
            st = self.at(tag, a + u * (b - a))
            if st['present'] and st['xy'] and dist(st['xy'], su['at']) > 0.6 and abs(self._rel(su, st['xy'])) < 75:
                return True
        return False

    def motion(self, setup_key, tag, ts, te):
        """how tag moves in [ts, te) seen from this set-up, or None when tag does not move in it or the
        set-up never has them in front of the lens: {'dir', 'deg', 'lean', 'kind' (enter|exit|move), 'cont_in' (the
        move started before ts), 'cont_out' (it ends after te), 'xy0' (where tag is at the shot's first second), 'kf'}."""
        su = self.setups.get(setup_key)
        if not su:
            return None
        k = self._move_kf(tag, ts, te)
        if not k or not self._seen_moving(setup_key, tag, k, ts, te):
            return None
        c, d = self.dir_of(setup_key, k)
        lean = None
        if c in ('away', 'toward'):
            sx = math.sin(math.radians(d))
            lean = 'right' if sx > 0.34 else ('left' if sx < -0.34 else None)
        kind = 'enter' if (k['enter'] and k['t0'] >= ts - 1e-6) else ('exit' if (k['exit'] and k['t1'] <= te + 1e-6) else 'move')
        a = self.at(tag, max(ts, k['t0']) + 1e-4)
        return {'dir': c, 'deg': d, 'lean': lean, 'kind': kind, 'cont_in': k['t0'] < ts - 0.05,
                'cont_out': k['t1'] > te + 0.05, 'xy0': a['xy'], 'kf': k}

    def dir_pref(self, k):
        """The screen direction most set-ups give a move keyframe (each set-up that has the person in front of the lens
        during the move counts once): the direction a cut can keep. None on a tie."""
        cnt = {}
        for key in self.base_keys:
            if self._seen_moving(key, k['who'], k, k['t0'], k['t1']):
                c = self.dir_of(key, k)[0]
                cnt[c] = cnt.get(c, 0) + 1
        if not cnt:
            return None
        best = sorted(cnt.items(), key=lambda x: (-x[1], x[0]))
        if len(best) > 1 and best[0][1] == best[1][1]:
            return None
        return best[0][0]

    def reversals(self, setup_key, ts, te, prev_setup=None, pts=None, pte=None):
        """the moves seen in [ts, te) from setup_key whose screen direction is the opposite of the one
        they had in the previous shot (prev_setup over [pts, pte)), or, with no previous shot of that move, of the
        direction most set-ups give it. [(tag, kind 'prev'|'pref', this dir, the other dir)]."""
        out = []
        for tag in self.tags:
            mo = self.motion(setup_key, tag, ts, te)
            if not mo:
                continue
            k = mo['kf']
            other, why = None, None
            if prev_setup and pts is not None and k['t0'] < pts + (pte - pts) and k['t1'] > pts:
                pm = self.motion(prev_setup, tag, pts, pte)
                if pm and pm['kf'] is k:
                    other, why = pm['dir'], 'prev'
            if other is None and (mo['cont_in'] or mo['cont_out']):
                other, why = self.dir_pref(k), 'pref'
            if other and self.OPP.get(mo['dir']) == other:
                out.append((tag, why, mo['dir'], other))
        return out

    def emergence(self, tag, ts, te):
        """the emergence of tag that starts in [ts, te): a person who comes in through an exit mark
        ('enter') or steps out from a hiding spot ('hidden'): {'mark', 'kind', 't', 'kf'}; else None."""
        for k in self.kf.get(tag, []):
            if k['kind'] != 'move' or not (ts - 1e-6 <= k['t0'] < te - 1e-6):
                continue
            if k['enter']:
                mk = k.get('enter_mark')
                if mk in self.marks:
                    return {'mark': mk, 'kind': 'enter', 't': k['t0'], 'kf': k}
                continue
            sp = None
            for key, s_ in self.spots.items():
                if dist(s_['xy'], k['p0']) <= self.G['spot_snap_m']:
                    sp = key
                    break
            hm = self._spot_hide(sp) if sp else None
            if hm:
                return {'mark': hm, 'kind': 'hidden', 't': k['t0'], 'kf': k}
        return None

    def emergences(self, ts, te):
        return [(tag, e) for tag in self.tags for e in [self.emergence(tag, ts, te)] if e]

    def shows_source(self, setup_key, em, hfov):
        """the set-up shows where an emergence comes from: the mark in its marks in view, or an exit at
        the set-up's own spot (the person comes in past the lens)."""
        su = self.setups.get(setup_key)
        if not su:
            return False
        if any(k == em['mark'] for k, _ in self.marks_in_view(setup_key, hfov)):
            return True
        if em['kind'] == 'enter' and dist(self.marks[em['mark']]['c'], su['at']) < self.cam_spot + 0.5:
            return 'lens'
        return False

    def _verb_ing(self, k):
        return self._w('ving_run' if k.get('run') else 'ving_walk')

    def _poss(self, tag):
        return lib()['pronoun_poss'].get(self.pronouns.get(tag) or 'they', 'their') if self.lang == 'en' else ''

    def dir_words(self, tag, mo, bare=False):
        """The screen direction in words: "running away from the lens, his back to the frame" / 背对镜头跑远. bare=True
      : away / toward without the view ("running away from the lens"), for a shot whose sample second
        sees the person otherwise."""
        k = mo['kf']
        verb = self._verb_ing(k)
        key = 'dir_' + mo['dir'] + ('_bare' if bare and mo['dir'] in ('away', 'toward') else '')
        return fill(self._w(key), ving=verb, poss=self._poss(tag), who=tag,
                    lean=self._w('lean_' + mo['lean']) if mo['lean'] else '')

    @staticmethod
    def view_clash(dir_cls, sees, named=None):
        """True when the view the direction words carry (away: the back, toward: the face to the
        frame) is not the view the shot shows at its one sample second (sees: a three-quarter view is not "face to the
        frame"), or not the view the frame's angle names (named: 'face' | 'side' | 'back')."""
        tail = {'away': 'back', 'toward': 'front'}.get(dir_cls)
        if not tail:
            return False
        if sees in ('front', 'three_quarter', 'profile', 'back') and sees != tail:
            return True
        return bool(named) and named != {'front': 'face'}.get(tail, tail)

    def _dest(self, k):
        if k['exit']:
            d = self._name(k['exit_mark']) if k.get('exit_mark') else self._loc(k['p1'], None, 'noun')
        elif k.get('mark1') and not k.get('spot1') and self.marks[k['mark1']]['kind'] == 'point':
            d = self._name(k['mark1'])
        else:
            # a spot as a destination: its own words, cut at the first comma, without a leading posture verb
            # ("crouching on the truck side of the fire" -> "the spot on the truck side of the fire")
            d = self._loc(k['p1'], k.get('spot1'), 'at')
            d = re.split(r',\s|，', d)[0] if d else d
            if self.lang == 'zh':
                return re.sub(r'^(?:蹲在|坐在|站在|躺在|跪在|靠在|在)', '', d)
            d = re.sub(r'^(?:[a-z]+ing)\s+(?=(?:at|on|in|by|under|behind|beside|near|against|between|across|outside|inside)\b)', '', d)
            m_ = re.match(r'(?:at|in|on|by) (?=the\b)', d)
            if m_:
                return d[m_.end():]       # "in the torn gap in the fence" -> "the torn gap in the fence"
            if re.match(r'(?:on|in|by|under|behind|beside|near|against|between|across|outside|inside)\b', d):
                return 'the spot ' + d
            return d
        return re.split(r',\s|，', d)[0] if d else d

    def _arr(self, k):
        return fill(self._w('arr_out' if k['exit'] else 'arr_reach'), dest=self._dest(k))

    def shot_motion_lines(self, ts, te, setup_key, prev=None):
        """per shot, for each person who moves in it: the screen direction from this set-up (kept
        from the shot before, or turned round and said so), where the person is when the shot opens mid-move, and that
        the person is still moving at the cut when the move ends after it. prev = (setup, ts, te) of the shot before."""
        out = []
        for tag in self.tags:
            mo = self.motion(setup_key, tag, ts, te)
            k = self._move_kf(tag, ts, te)
            if not k:
                continue
            ving = self._verb_ing(k)
            subj = self._subj_pron(tag) if self.lang == 'en' else tag
            if mo:
                dw = self.dir_words(tag, mo)
                pm = None
                if prev and prev[0] in self.setups:
                    pm = self.motion(prev[0], tag, prev[1], prev[2])
                    if pm and pm['kf'] is not k:
                        pm = None
                if pm and self.OPP.get(pm['dir']) == mo['dir']:
                    out.append(fill(self._w('mv_rev'), who=tag, subj=subj, prev=self.dir_words(tag, pm), dirw=dw,
                                    dest=self._dest(k)))
                elif pm and pm['dir'] == mo['dir']:
                    out.append(fill(self._w('mv_here_same'), who=tag, dirw=dw, dest=self._dest(k)))
                else:
                    out.append(fill(self._w('mv_here'), who=tag, dirw=dw, dest=self._dest(k)))
            if k['t0'] < ts - 0.05 and k['t1'] > ts + 0.05:
                st = self.at(tag, ts + 1e-4)
                if st['present'] and st['xy']:
                    loc = self._loc(st['xy'], None) or self._w('loc_on_way')
                    out.append(fill(self._w('mv_mid'), ts=fmt_t(ts), who=tag, subj=subj, loc=loc, ving=ving, arr=self._arr(k),
                                    t1=fmt_t(k['t1'])))
            if k['t1'] > te + 0.05 and k['t0'] < te - 0.05:
                if mo and mo['dir'] in ('ltr', 'rtl'):
                    # the rest of the path after the cut in screen words (the direction it keeps)
                    out.append(fill(lib()['v403']['words']['mv_cut_dir'][self.lang], who=tag, subj=subj, ving=ving,
                                    arr=self._arr(k), t1=fmt_t(k['t1']), dirw=self._w('rdir_' + mo['dir'])))
                else:
                    out.append(fill(self._w('mv_cut'), who=tag, subj=subj, ving=ving, arr=self._arr(k), t1=fmt_t(k['t1'])))
        return out

    def _subj_pron(self, tag):
        p = self.pronouns.get(tag)
        return lib()['pronoun_subj'].get(p, tag) if p else tag

    def _turn_sentence(self, who, k):
        t = k['t0']
        raw = k.get('raw') or {}
        if raw.get('_reason') in ('speak', 'hear') and raw.get('_with'):
            # a turn the engine adds so two people who speak to each other face each other, with its reason
            s = fill(lib()['v403']['words']['turn_' + raw['_reason']][self.lang], t=fmt_t(t), who=who, face=raw['_with'])
        else:
            s = fill(self._w('turn'), t=fmt_t(t), who=who, face=self._face_words(who, t + 0.001))
        # every turn sentence closes, or the next one's seconds glue onto a tag
        # ("@chief19 .5–20.5秒")
        s = s.rstrip()
        if s and s[-1] not in '.。!！?？':
            s += '。' if self.lang == 'zh' else '.'
        return s

    def _events(self):
        ev = []
        for mv in self.moves:
            ev.append((mv['t0'], 0, mv['j'], 'move', mv))
        for tag in self.tags:
            for k in self.kf[tag]:
                if k['kind'] == 'turn':
                    ev.append((k['t0'], 1, self.tags.index(tag), 'turn', (tag, k)))
        ev.sort(key=lambda e: (e[0], e[1], e[2]))
        return ev

    def move_lines(self, t0, t1, setup_key=None, prev=None):
        """MOVE lines for the moves and turns that happen in [t0, t1), each with its seconds and both ends; with the
        shot's set-up each moving person's screen direction from it, where they are when the shot
        opens mid-move and that they are still moving at the cut."""
        out = []
        for ts, _, _, kind, x in self._events():
            if kind == 'move':
                if x['t0'] < t1 and x['t1'] > t0:
                    out.append(self._w('move_label') + self._move_sentence(x))
            elif t0 <= ts < t1:
                out.append(self._w('move_label') + self._turn_sentence(x[0], x[1]))
        if setup_key in self.setups:
            extra = self.shot_motion_lines(t0, t1, setup_key, prev)
            if extra:
                out.append(self._w('move_label') + self._w('sent_sep').join(extra))
        return out

    def _moves_text(self):
        items = []
        for ts, _, _, kind, x in self._events():
            items.append(self._move_sentence(x) if kind == 'move' else self._turn_sentence(x[0], x[1]))
        if not items:
            return ''
        return fill(self._w('moves'), list=self._w('sent_sep').join(items))

    def _setups_text(self, used=None):
        keys = [k for k in self.setup_keys if (used is None or k in used)]
        items = [fill(self._w('setup_item'), k=k, words=self.setup_words(k)) for k in keys]
        return fill(self._w('setups'), list=self._join(items)) if items else ''

    def _end_text(self):
        t = self.dur
        if self.auto:
            return self._auto_people_text(t, 'end_auto')
        items = []
        for tag in self._card_order(t):
            st = self.at(tag, t)
            if st['present']:
                items.append(self.state_item(tag, t))      # posture, place, facing, props
            elif st['beyond']:
                items.append(fill(self._w('end_gone'), tag=tag, exit=self._name(st['beyond'])))
            # END names who is there and who has gone out where; nobody is named absent
        return fill(self._w('end'), t=fmt_t(t), list=self._join(items or [self._w('wh_nobody')]))

    def head_text(self, used=None):
        """The body of WHERE EVERYONE IS: MAP (marks left→right from the card camera, depth words), START (spot +
        facing), MOVES (seconds, entries, exits, turns), LINE, SET-UPS (place words; `used` = the set-ups the shots use),
        END."""
        lines = []
        if self.marks:
            lines.append(self._map_text())
        if not self.tags:
            st = self._setups_text(used)
            return '\n'.join(lines + ([st] if st else []))
        lines.append(self._start_text())
        mv = self._moves_text()
        if mv:
            lines.append(mv)
        ln = self._line_text()
        if ln:
            lines.append(ln)
        st = self._setups_text(used)
        if st:
            lines.append(st)
        lines.append(self._end_text())
        return '\n'.join(lines)

    def head_block(self, used=None):
        return self._w('head_title') + '\n' + self.head_text(used)

    def lock_lines(self):
        """LOCKS presence lines: who comes in when, who is gone from when. 4.0.2: an exit followed by a
        later entrance of the same person is one interval ("from 3 s to 15 s @victor is outside, beyond the green door; at
        15 s he comes back in"), never "in no shot" from the exit on."""
        out = []
        back = set()
        for j, mv in enumerate(self.moves):
            if mv['enter'] and j not in back:
                out.append(fill(self._w('lock_enter'), t=fmt_t(mv['t0']), who=mv['who'], exit=self._name(mv['enter'])))
            if mv['exit']:
                ex = self._name(mv['to']) if isinstance(mv['to'], str) else self._loc(mv['p1'], None, 'noun')
                nxt = [(k, m2) for k, m2 in enumerate(self.moves) if m2['who'] == mv['who'] and m2['enter'] and m2['t0'] >= mv['t1'] - 1e-6]
                if nxt:
                    k, m2 = min(nxt, key=lambda x: x[1]['t0'])
                    back.add(k)
                    P = lib()['presence']['lock_away']
                    out.append(fill(P[self.lang], a=fmt_t(mv['t1']), b=fmt_t(m2['t0']), who=mv['who'], exit=ex,
                                    entry=self._name(m2['enter'])))
                else:
                    out.append(fill(self._w('lock_exit'), t=fmt_t(mv['t1']), who=mv['who'], exit=ex))
        return out

    def _sees_words(self, s):
        return self._w('sees_' + s) if s in ('front', 'three_quarter', 'profile', 'back') else ''

    def _third_words(self, side):
        if side == 'centre':
            return self._w('third_centre')
        return fill(self._w('third'), side=self._w('side_' + side)) if side in ('left', 'right') else ''

    def _person_motion(self, tag, ts, te):
        a, b = self.at(tag, ts), self.at(tag, max(ts, te - 0.01))
        for k in self.kf.get(tag, []):
            if k['kind'] != 'move':
                continue
            if k['enter'] and ts <= k['t0'] < te:
                return 'enter', k
            if k['exit'] and ts < k['t1'] <= te + 1e-6:
                return 'exit', k
        if a['present'] and b['present'] and dist(a['xy'], b['xy']) > 0.3:
            # of two moves in one shot, the one still going at the cut is the one WHERE describes
            ks = [k for k in self.kf.get(tag, []) if k['kind'] == 'move' and k['t0'] < te and k['t1'] > ts]
            if ks:
                return 'move', max(ks, key=lambda k: k['t1'])
        return 'still', None

    def where_t(self, tag, beat):
        """The one second a shot reads a person at: WHERE, the angle and its feasibility, the sees,
        the third and the placement, the mark behind the face, the hand side and who is in the frame all read it, so
        they describe one picture. A person who moves in the shot is read in the longest part of it: the stand before
        the walk (its middle), the walk (its middle), or the stand after it (the end of the shot, where the move leaves
        them; a tie goes to it). A person who stands still is read at the middle. A speaker of the shot is read at the middle of their line (`speak_t`, the second B-SPEAKER and the
        set-up choice read). 4.0.1 read every mover at the cut and every exit at its first second: "walking away from the
        lens, his back to the frame, on the right third, face to the frame" in one item."""
        b = self._nb(beat)
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        sp = (b.get('speak_t') or {}).get(tag)
        if isinstance(sp, (int, float)) and ts - 1e-6 <= sp <= te + 1e-6 and self.at(tag, sp)['present']:
            return float(sp)        # a speaker is read while they speak (the second the speaker checks read)
        t = self._where_t0(tag, b, ts, te)
        # a turn inside the shot (0.5 s or more before its cut) changes the facing the shot is about: the set-up, the
        # angle and the sees read the face after it (a reveal shot before the turn was a back of the head)
        tt = [k['t0'] for k in self.kf.get(tag, []) if k['kind'] == 'turn' and ts + 0.05 < k['t0'] < te - 0.5]
        if tt and t < max(tt) and self.at(tag, max(tt) + 0.05)['present']:
            return max(tt) + 0.05
        return t

    def _where_t0(self, tag, b, ts, te):
        kind, k = self._person_motion(tag, ts, te)
        if kind == 'still' or not k:
            return self._mid_present(tag, b)
        a, e = max(ts, k['t0']), min(te, k['t1'])
        parts = []
        if kind != 'enter' and a - ts > 0.05:
            parts.append((a - ts, 0, (ts + a) / 2.0))           # the stand before the walk
        if e - a > 0.05:
            parts.append((e - a, 1, (a + e) / 2.0))             # the walk
        if kind != 'exit' and te - e > 0.05:
            parts.append((te - e, 2, te - 0.01))                # the stand after it (where the move leaves them)
        if kind in ('enter', 'move') and k['t1'] > te - 0.05:
            parts.append((e - a, 2, te - 0.01))                 # on the way at the cut: the cut, as 4.0.1
        for _, _, t in sorted(parts, key=lambda x: (-x[0], -x[1])):
            if self.at(tag, t)['present']:
                return t
        return te - 0.01 if kind in ('enter', 'move') else ts + 0.005

    def _body_ext(self, su, xy):
        """the half-width in degrees a body subtends from the set-up (its shoulders, presence.body_half_m)."""
        d = max(dist(su['at'], xy), 0.3)
        return math.degrees(math.atan(lib()['presence']['body_half_m'] / d))

    def _in_field(self, su, xy, centre, hf):
        """a body is in the frame when the nearer edge of its shoulders lies inside the field around centre
        (and it stands in front of the lens)."""
        rel = self._rel(su, xy)
        return abs(rel) < 90 and abs(rel - centre) - self._body_ext(su, xy) <= hf / 2.0

    def frame_centre(self, setup_key, subj, t, partner=None, hfov=None, third=None):
        """the bearing the frame is aimed at: a sixth of the field off the subject toward its open side (the
        subject on its third); the set-up's own look when there is no subject."""
        su = self.setups.get(setup_key)
        hf = float(hfov or self.hfov_default)
        if not su or not subj or subj not in self.tags:
            return 0.0, None
        st = self.at(subj, t)
        if not st['present']:
            return 0.0, None
        rel_s = self._rel(su, st['xy'])
        th = third if third in ('left', 'right') else self.third(setup_key, subj, t, partner)     # 2.3.0: the shot's own third
        return rel_s + (hf / 6.0 if th == 'left' else -hf / 6.0), rel_s

    def frame_modes(self, beat, setup_key, hfov=None, sharp_soft=None):
        """the one answer to "who is in this frame". {tag: 'subject' | 'sharp' | 'soft' | 'out' |
        'hidden'} for everyone present in the shot's window, each read at the second WHERE reads them (where_t), with the
        frame aimed at the subject on its third. sharp_soft: the wish per person (the angle class and the size); anyone
        whose body lies outside the field is 'out' whatever the wish. WHERE, the angle's partner, held_by, the acting
        cues, the light accent, LOCKS and the SHOT LIST all read this."""
        b = self._nb(beat)
        su = self.setups.get(setup_key)
        if not su:
            return {}
        hf = float(hfov or self.hfov_default)
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        ss = sharp_soft or {}
        pres = list(self.present(ts, te))
        subj = b['who'] if b['who'] in pres else None
        centre = 0.0
        if subj:
            centre = self.frame_centre(setup_key, subj, self.where_t(subj, b), b['partner'], hf, b.get('third'))[0]
        out = {}
        for p in pres:
            t = self.where_t(p, b)
            st = self.at(p, t)
            if not st['present']:
                continue
            if self._person_motion(p, ts, te)[0] == 'still' and self.hide_mark(p, t):
                out[p] = 'hidden'
                continue
            if p == subj:
                out[p] = 'subject'
                continue
            infield = self._in_field(su, st['xy'], centre, hf)
            mode = ss.get(p) or ('sharp' if not subj else ('soft' if infield else 'out'))
            if mode != 'out' and not infield:
                mode = 'out'
            if mode == 'out' and self.near_fore(su, st['xy'], centre, hf):
                mode = 'soft'       # a person close to the lens is a soft foreground shape, never out of frame
            out[p] = mode
        return out

    # ------------------------------------------------------------ 2.3.0: the frame from geometry

    def _aspect_wh(self):
        m = re.match(r'\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)', str(self.aspect or '16:9'))
        return (float(m.group(1)), float(m.group(2))) if m else (16.0, 9.0)

    def natural_third(self, setup_key, tag, t, lens_hfov):
        """the third the set-up's own picture gives the person: camera at the set-up, looking along its facing with
        the shot's lens; 'left' / 'right' when they fall in its outer thirds, None in its middle third (either works),
        or when they are behind the lens."""
        su = self.setups.get(setup_key)
        st = self.at(tag, t)
        if not su or not st['present']:
            return None
        rel = self._rel(su, st['xy'])
        if abs(rel) >= 89.0:
            return None
        F = lib()['framegeo']
        nx = math.tan(math.radians(rel)) / max(1e-6, math.tan(math.radians(float(lens_hfov) / 2.0)))
        if abs(nx) <= F['free_third_nx']:
            return None
        return 'left' if nx < 0 else 'right'

    def frame_geo(self, beat, setup_key, size, third, lens_hfov=None):
        """the shot's own frame (the ring-blocking projection): the camera at the set-up at the eye height of the
        subject's posture (lower or higher on a low or high set-up), level, turned so the subject sits on `third`, its
        field the size's frame at the subject's distance (never wider than the lens). Every present person is projected:
        {'aim', 'hh', 'subj', 'people': {tag: {'nx', 'ny', 'depth', 'in', 'side', 'third', 'pose'}}, 'order' (left to
        right, in frame), 'depth' (nearest first, in frame)}. Words only leave this function, never its numbers."""
        b = self._nb(beat)
        su = self.setups.get(setup_key)
        if not su:
            return None
        F = lib()['framegeo']
        lens = float(lens_hfov or self.hfov_default)
        aw, ah = self._aspect_wh()
        ratio = aw / ah
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        pres = [p for p in self.present(ts, te) if p not in self.groups]
        subj = b['who'] if b['who'] in pres else None
        hh = lens / 2.0
        rel_s, eye, s_eye, s_d = 0.0, F['cam_eye_m']['stands'], None, None
        if subj:
            ss = self.at(subj, self.where_t(subj, b))
            if ss['present'] and ss['xy']:
                rel_s = self._rel(su, ss['xy'])
                d = max(0.3, dist(su['at'], ss['xy']))
                fh = (F['frame_h_m'] or {}).get(size or 'medium')
                if fh:
                    hh = min(hh, math.degrees(math.atan(fh * ratio / 2.0 / d)))
                hh = max(F['min_hh_deg'], hh)
                eye = F['cam_eye_m'].get(self.pose_word(subj, self.where_t(subj, b)) or 'stands', F['cam_eye_m']['stands'])
                s_eye, s_d = eye, d
        if su.get('low'):
            eye = F['low_cam_m']
        elif su.get('high'):
            eye = F['high_cam_m']
        # the camera tilts to the face it frames (level at the face's own height; down from a high set-up, up from a low)
        pitch = math.atan2(s_eye - eye, s_d) if s_d else 0.0
        s = {'left': -1.0, 'right': 1.0}.get(third, 0.0)
        delta = math.degrees(math.atan(math.tan(math.radians(hh)) / 3.0))
        aim = rel_s - s * delta if subj else 0.0
        th_ = math.tan(math.radians(hh))
        tv_ = th_ / ratio
        out = {'aim': aim, 'hh': hh, 'subj': subj, 'people': {}, 'order': [], 'depth': []}
        s_depth = s_d * math.cos(math.radians(rel_s - aim)) if s_d else None
        s_lat = s_d * math.sin(math.radians(rel_s - aim)) if s_d else None
        do = b.get('do')
        named = set(re.findall(r'@[A-Za-z0-9_]+', ' '.join(str(v) for v in do.values()) if isinstance(do, dict) else str(do or '')))
        def proj(p, t):
            st = self.at(p, t)
            if not st['present'] or not st['xy']:
                return None
            rel = self._rel(su, st['xy'])
            da = wrap180(rel - aim)
            d = max(0.05, dist(su['at'], st['xy']))
            if abs(rel) >= 90 or abs(da) >= 89:
                return {'nx': None, 'ny': None, 'depth': None, 'in': False, 'side': None, 'third': None, 'pose': None}
            depth = d * math.cos(math.radians(da))
            nx = math.tan(math.radians(da)) / th_
            ext = math.atan(lib()['presence']['body_half_m'] / d) / math.radians(hh)
            pw = self.pose_word(p, t) or 'stands'
            top = F['head_top_m'].get(pw, F['head_top_m']['stands'])
            ny0 = math.tan(math.atan2(0.0 - eye, max(0.05, depth)) - pitch) / tv_
            ny1 = math.tan(math.atan2(top - eye, max(0.05, depth)) - pitch) / tv_
            tw = 'left' if nx < -1.0 / 3 else ('right' if nx > 1.0 / 3 else 'centre')
            # the model draws a wider field than the nominal size (the pilot renders): in frame within `widen` times the
            # half-width, or anywhere inside the lens's field when the person stands in the depth band the frame looks
            # into (the roof, the table, the ring the face is at), or when the shot's own action names them
            wide = (abs(nx) - ext <= F.get('widen', 1.0)) and ny1 >= -F.get('widen', 1.0) and ny0 <= F.get('widen', 1.0)
            lat = abs(math.tan(math.radians(da)) * depth - (s_lat or 0.0))
            band = s_d is not None and abs(depth - (s_depth or s_d)) <= max(F.get('band_m', 0.0), F.get('band_frac', 0.0) * (s_depth or s_d)) \
                and abs(da) <= lens / 2.0 + F.get('band_slack_deg', 0.0) and lat <= F.get('band_lat_m', 99.0)
            acts = F.get('acts', True) and p in named and abs(da) <= lens / 2.0 + F.get('band_slack_deg', 0.0)
            return {'nx': nx, 'ny': (ny0 + ny1) / 2.0, 'depth': depth, 'in': bool(wide or band or acts),
                    'side': 'left' if nx < 0 else 'right', 'third': tw, 'pose': pw}
        for p in pres:
            t = self.where_t(p, b)
            # read where WHERE reads them; a person inside the frame at any other second of the shot (the start, the
            # middle, the end) is in it too, at that place
            cands = [x for x in [proj(p, t)] + [proj(p, u) for u in (ts + 0.05, (ts + te) / 2.0, te - 0.05)] if x]
            if not cands:
                continue
            v = cands[0] if cands[0]['in'] else next((x for x in cands if x['in']), cands[0])
            if p == subj:
                v = dict(cands[0], **{'in': True})
            out['people'][p] = v
        ins = [(v['nx'], p) for p, v in out['people'].items() if v['in']]
        out['order'] = [p for _, p in sorted(ins)]
        out['depth'] = [p for _, p in sorted((out['people'][p]['depth'], p) for _, p in ins)]
        return out

    def near_fore(self, su, xy, centre, hf):
        """a person within 3 m of the lens and inside the field plus 10 degrees (the re-aimed frame or
        the set-up's own look): the model draws them large in the foreground."""
        rel = self._rel(su, xy)
        if abs(rel) >= 90 or dist(su['at'], xy) >= lib()['v403']['near_fore_m']:
            return False
        return abs(rel - centre) <= hf / 2.0 + 10.0 or abs(rel) <= hf / 2.0 + 10.0

    def where_clause(self, beat, setup_key, size, hfov, sharp_soft=None, row=0):
        """WHERE: the set-up in place words, then each present person left to right in place words with the third,
        the sees words and the mark behind the face (the subject), or soft at / out beyond an edge (the others), then
        the marks this set-up really sees. Nothing behind the lens is named.: row=1 is the SHOT LIST form (no
        place words, no set-up words, no marks in view beyond the subject's background); row=2 the compact label form."""
        b = self._nb(beat)
        su = self.setups.get(setup_key)
        if not su:
            return ''
        hf = float(hfov or self.hfov_default)
        ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
        ss = sharp_soft or {}
        zh = self.lang == 'zh'
        pres = [p for p in self.present(ts, te)]
        subj = b['who'] if b['who'] in pres else None
        items, named = [], set()
        tm = (ts + te) / 2.0
        evals = {}
        motions = {}
        for p in pres:
            kind, k = self._person_motion(p, ts, te)
            motions[p] = (kind, k)
            evals[p] = self.where_t(p, b)       # the second every other field of the shot reads
        on = self.order(setup_key, pres, tm)
        rest = [p for p in pres if p not in on]
        mono = self.screen_thirds(setup_key, pres, b, hf=hf) if not subj else {}     # the opener: true thirds, as the card holds them
        seq = ([subj] if subj else []) + [p for p in on + rest if p != subj]
        modes = self.frame_modes(beat, setup_key, hf, ss)      # the one presence source
        # the frame is aimed at the subject on its third, so the field and the screen side of everyone else are
        # read from the subject's place in the frame (a partner left of the subject on screen is at the left edge, even
        # when both stand right of the set-up's own look)
        centre, rel_s = 0.0, None
        if subj:
            ss_ = self.at(subj, evals[subj])
            if ss_['present']:
                rel_s = self._rel(su, ss_['xy'])
                th_s = self.third(setup_key, subj, evals[subj], b['partner'])
                centre = rel_s + (hf / 6.0 if th_s == 'left' else -hf / 6.0)
        for p in seq:
            t = evals[p]
            st = self.at(p, t)
            kind, k = motions[p]
            # a mover's screen direction from this set-up; a move that ends after the shot
            # is on its way at the cut (never "stopping" at its end); an emergence names where it comes from
            mo = self.motion(setup_key, p, ts, te) if kind in ('enter', 'exit', 'move') else None
            # the view is said once, at the shot's one sample second; direction words whose view
            # differs from it (or from the view the frame's angle names) lose their view
            s_at = self.sees(setup_key, p, t)
            vnamed = b.get('view_named') if p == subj else None
            clash = bool(mo) and (bool(vnamed) or self.view_clash(mo['dir'], s_at))
            dw = self.dir_words(p, mo, bare=clash) if mo else ''
            em = self.emergence(p, ts, te) if kind in ('enter', 'move') else None
            go = bool(k) and kind in ('enter', 'move') and k['t1'] > te + 0.05
            if kind == 'enter':
                ex = self._name(k.get('enter_mark') or k['raw'].get('enter') or '')
                shown = self.shows_source(setup_key, em, hf) if em else False
                if shown == 'lens':
                    frm = fill(self._w('wh_from_lens'), exit=ex)
                elif shown:
                    frm = fill(self._w('wh_from_side'), exit=ex, side=self._w('scrn_' + (self._mark_side(em['mark'], setup_key, hf) or 'centre')))
                else:
                    frm = fill(self._w('wh_from'), exit=ex)
                loc = fill(self._w('wh_enter_go' if go else 'wh_enter_dir'), frm=frm, to=self._loc(k['p1'], k['spot1']),
                           tonoun=self._dest(k), dir=dw, t1=fmt_t(k['t1']))
            elif kind == 'exit':
                loc = fill(self._w('wh_exit_dir'), frm=self._loc(st['xy'], st['spot'], 'noun'),
                           exit=self._name(k['exit_mark']) if k['exit_mark'] else self._loc(k['p1'], None, 'noun'), dir=dw)
            elif kind == 'move':
                p0 = self.at(p, max(ts, k['t0']))
                if em and em['kind'] == 'hidden':
                    shown = self.shows_source(setup_key, em, hf)
                    frm = fill(self._w('wh_emerge_side' if shown else 'wh_emerge'), mark=self._name(em['mark']),
                               side=self._w('scrn_' + (self._mark_side(em['mark'], setup_key, hf) or 'centre')))
                else:
                    frm = fill(self._w('wh_from_place'), frm=self._loc(p0['xy'], p0['spot'], 'noun'))
                loc = fill(self._w('wh_move_go' if go else 'wh_move_dir'), frm=frm, to=self._loc(k['p1'], k['spot1']),
                           tonoun=self._dest(k), dir=dw, t1=fmt_t(k['t1']))
            else:
                loc = self._loc(st['xy'], st['spot'])
                if zh and loc:
                    loc = '在' + loc
                loc = self._pose_into(p, loc, t)      # a seated, crouching, lying person says so in every WHERE
            if row:
                loc = self._w('row_' + kind) if kind in ('enter', 'exit', 'move') else ''
                if loc and mo:
                    loc = fill(self._w('row_' + kind + '_dir'), dir=self._w('rdir_' + mo['dir']))
            if not st['present']:
                continue
            hm = self.hide_mark(p, t) if kind == 'still' else None
            if hm:
                # a person at a hiding spot is placed by the mark they hide behind, on its side of
                # the frame (never a face to the frame)
                if row:
                    items.append(p + ('' if zh else ' ') + self._w('row_hidden'))
                    continue
                named.add(hm)
                items.append(fill(self._w('wh_hidden'), tag=p, mark=self._name(hm),
                                  side=self._w('scr_' + (self._mark_side(hm, setup_key, hf) or 'centre'))))
                continue
            rel = self._rel(su, st['xy'])
            if row == 2 and p == subj and b.get('centre_row'):
                items.append(fill(b['centre_row'], tag=p, loc=loc))     # centred on the user's request
                continue
            if row == 2:
                mode = modes.get(p) or 'out'
                side = 'left' if rel < (rel_s if rel_s is not None else 0.0) else 'right'
                th = mono.get(p) or self.third(setup_key, p, t, b['partner'] if p == subj else None)
                items.append(fill(self._w('row_c_' + mode), tag=p, loc=loc,
                                  side=self._w('side_' + (th if mode in ('subject', 'sharp') and th in ('left', 'right') else side))))
                continue
            # a mover still on the way at the cut has their face or back already in the direction words; 4.0.2
            # so has any mover whose direction words keep their view, and the frame's subject when its angle names
            # the view (FRAME says it: "from behind …", "three-quarter …", "in profile …")
            tail = bool(mo) and mo['dir'] in ('away', 'toward') and not clash
            sees_w = (lambda x: '') if (tail or vnamed) else self._sees_words
            if p == subj:
                if size == 'insert':
                    items.append(fill(self._w('wh_insert'), tag=p, loc=loc))
                    continue
                th = b.get('centre') or self._third_words(self.third(setup_key, p, t, b['partner']))   # centred on request
                bh = self.behind(setup_key, p, t, hf)
                bht = ''
                if bh:
                    named.add(bh)
                    bht = self._beyond_words(p, bh, t)
                elif not self.marks and (su.get('behind_zh') if zh else su.get('behind_en')):
                    # no plan marks: the set-up's own 3.5.6 words of what stands behind a face seen from here
                    bht = fill(self._w('wh_behind'), mark=su['behind_zh'] if zh else su['behind_en'], pron=self._pron(p))
                items.append(fill(self._w('wh_subject'), tag=p, loc=loc, third=th,
                                  sees=sees_w(self.sees(setup_key, p, t)), behind=bht))
                if self.lang == 'zh':
                    items[-1] = re.sub(r'[，\s]+$', '', items[-1])      # 4.0.2
                continue
            mode = modes.get(p) or 'out'
            if subj and kind == 'still' and not row:
                ssub = self.at(subj, evals[subj])
                if ssub['present']:
                    mk = self._between_mark(st['xy'], ssub['xy'])
                    loc = fill(self._w('rel_across'), mark=self._name(mk), who=subj) if mk else \
                        fill(self._w('rel_steps'), n=max(1, int(round(dist(st['xy'], ssub['xy']) / self.G['step_m']))),
                             who=subj)
                    loc = self._pose_into(p, loc, t)
            side = 'left' if rel < (rel_s if rel_s is not None else 0.0) else 'right'
            if mode == 'sharp':
                bh = self.behind(setup_key, p, t, hf)
                bht = ''
                if bh and bh not in named:
                    named.add(bh)
                    bht = self._beyond_words(p, bh, t)
                # beside a subject, a sharp person's third is their screen side of the subject; 4.0.2: with
                # no subject (the opener) the thirds keep the screen order (screen_thirds)
                items.append(fill(self._w('wh_sharp'), tag=p, loc=loc,
                                  third=self._third_words(mono.get(p) or (side if subj and rel_s is not None else
                                                                          self.third(setup_key, p, t))),
                                  sees=sees_w(self.sees(setup_key, p, t)), behind=bht))
                if self.lang == 'zh':
                    items[-1] = re.sub(r'[，\s]+$', '', items[-1])      # no "，；" when sees and behind are empty
            elif mode == 'soft' and dist(st['xy'], su['at']) < lib()['v403']['near_fore_m'] and \
                    not self._in_field(su, st['xy'], centre, hf):
                # close to the lens, at the edge of the re-aimed frame: a soft foreground shape on their side
                items.append(fill(lib()['v403']['words']['wh_fore'][self.lang], tag=p, loc=loc, side=self._w('side_' + side)))
            elif mode == 'soft':
                items.append(fill(self._w('wh_soft'), tag=p, loc=loc, side=self._w('side_' + side)))
            elif abs(rel) >= 90:
                items.append(fill(self._w('wh_out_plain'), tag=p, loc=loc))
            else:
                items.append(fill(self._w('wh_out'), tag=p, loc=loc, side=self._w('side_' + side)))
        if b.get('opener'):
            # who comes in during the first seconds stands at their entry mark, inside the frame
            # edge and moving; the opener is never empty
            op = self.opener() or {}
            for p, mk in (op.get('enter') or {}).items():
                kf = next((k_ for k_ in self.kf.get(p, []) if k_['kind'] == 'move' and k_['enter']), None)
                side = 'left' if kf and self._rel(su, kf['p0']) < 0 else 'right'
                if row:
                    items.append(fill(lib()['v403']['words']['row_enter'][self.lang], tag=p))
                else:
                    items.append(fill(lib()['v403']['words']['wh_enter_edge'][self.lang], tag=p,
                                      mark=self._name(mk) if mk else self._w('the_place'), side=self._w('side_' + side)))
        if not pres and not items:
            items.append(self._w('wh_nobody'))      # an opener before anyone has come in
        if row:
            sep = self._w('row_c_sep') if row == 2 else self._w('wh_sep')
            return self._tidy(fill(self._w('where_row'), items=sep.join(x for x in items if x)))
        nmax = lib()['where_marks'].get(size, 1)
        ref = self.at(subj, evals[subj])['xy'] if subj else None
        for k, side in self.marks_in_view(setup_key, hf, centre):
            if nmax <= 0:
                break
            if k in named:
                continue
            nm = self._name(k)
            if side in ('left', 'right'):
                items.append(fill(self._w('wh_mark_side'), mark=nm, side=self._w('side_' + side)))
            elif ref is not None and dist(self.marks[k]['c'], su['at']) < dist(ref, su['at']):
                items.append(fill(self._w('wh_mark_fore'), mark=nm))
            else:
                items.append(fill(self._w('wh_mark_deep'), mark=nm))
            named.add(k)
            nmax -= 1
        body = self._w('wh_sep').join(x for x in items if x)
        out = fill(self._w('where'), setup=self.setup_words(setup_key), items=body)
        return self._tidy(out)

    def out_of_frame(self, setup_key, subj, tags, t, hfov, partner=None):
        """which of tags fall outside the frame when it is aimed at subj on its third (as WHERE places
        them): the frame's centre sits a sixth of the field off the subject, toward the open side."""
        su = self.setups.get(setup_key)
        if not su:
            return list(tags)
        hf = float(hfov or self.hfov_default)
        centre = 0.0
        if subj in self.tags and self.at(subj, t)['present']:
            rel_s = self._rel(su, self.at(subj, t)['xy'])
            th = self.third(setup_key, subj, t, partner)
            centre = rel_s + (hf / 6.0 if th == 'left' else -hf / 6.0)
        out = []
        for x in tags:
            st = self.at(x, t)
            if not st['present'] or not st['xy']:
                continue
            rel = self._rel(su, st['xy'])
            if abs(rel - centre) > hf / 2.0 or abs(rel) >= 90:
                out.append(x)
        return out

    def _mark_side(self, mk, setup_key, hfov):
        """'left' | 'centre' | 'right': where a mark shows on screen from this set-up (its nearest sample in the field),
        None when no part of it is in the field."""
        su = self.setups.get(setup_key)
        m = self.marks.get(mk)
        if not su or not m:
            return None
        hf = float(hfov or self.hfov_default)
        rels = [self._rel(su, q) for q in m['samples'] if dist(q, su['at']) >= self.cam_spot]
        rels = [r for r in rels if abs(r) <= hf / 2.0 + 2.0]
        if not rels:
            return None
        rels.sort()
        return self._screen_side(rels[len(rels) // 2], hf)

    def _tidy(self, s):
        """Empty slots leave no stray punctuation (", ," / " ," / "，，")."""
        if self.lang == 'zh':
            s = re.sub(r'，\s*，', '，', s)
            s = re.sub(r'(——|；)，', r'\1', s)
            s = re.sub(r'，\s*([；。])', r'\1', s)       # an empty last slot before the item's end
            return s
        s = re.sub(r'\s+,', ',', s)
        s = re.sub(r',\s*,', ',', s)
        s = re.sub(r'(— |; ),\s*', r'\1', s)
        s = re.sub(r',\s*([;.])', r'\1', s)            # an empty last slot before the item's end
        return re.sub(r'  +', ' ', s)

    # ------------------------------------------------------------ text checks (B-TEXT, F-OWNSIDE)

    def own_side_fix(self, text, field='text'):
        t, notes = own_side_fix(text, self.lang, self.names or self.tags)
        for n in notes:
            n['field'] = field
        return t, notes

    def _core(self, name):
        """A place name as a phrase to look for: lower case, no leading preposition or article, up to its first comma."""
        c = (name or '').lower().split(',')[0]
        c = re.sub(r"^(?:at|in|on)\s+", '', c.strip())
        c = re.sub(r"^(?:the|a|an)\s+", '', c)
        return re.sub(r"\s+", ' ', c).strip()

    def scene_spots(self):
        """2.2.0: the spots this scene's own blocking uses (start, moves, turns), out of every spot the shared plan of the
        place holds (other scenes' spots too)."""
        out = set()
        for st in (getattr(self, 'start', None) or {}).values():
            if isinstance(st, dict) and st.get('spot'):
                out.add(st['spot'])
        for mv in getattr(self, 'moves', None) or []:
            for k in (mv.get('spot1'), mv.get('to') if isinstance(mv.get('to'), str) else None):
                if k in self.spots:
                    out.add(k)
        for x in (getattr(self, 'sb', None) or {}).get('turns') or []:
            if isinstance(x, dict) and isinstance(x.get('faces'), str) and x['faces'] in self.spots:
                out.add(x['faces'])
        return out

    def _place_sources(self, scene_only):
        spots = self.spots
        if scene_only:
            own = self.scene_spots()
            spots = {k: v for k, v in self.spots.items() if k in own}
        return (('mark', self.marks), ('spot', spots))

    def _match_place(self, words, scene_only=False, loose=True):
        """A mark or spot named by a phrase, longest match first: a whole name found in the phrase wins, the longest
        one; else the entity with the most of its own content words in the phrase (a spot over a mark on a tie).
        2.2.0: a person's @tag in the phrase names no place ("toward @teo" is no spot teo_corner); scene_only keeps the
        spots of this scene's own blocking; loose=False matches a spot only by its whole name."""
        L = lib()['own_side']
        stop = set(L['stop_words'])
        words = re.sub(r"@[A-Za-z0-9_]+(?:['\u2019]s)?", ' ', words or '')
        low = ' ' + re.sub(r"\s+", ' ', words.lower()) + ' '
        full = []
        for kind, src in self._place_sources(scene_only):
            for k, m in src.items():
                for nm in (m['en'], k.replace('_', ' ')):
                    core = self._core(nm)
                    if len(core) >= 3 and re.search(r'(?<![a-z])' + re.escape(core) + r'(?![a-z])', low):
                        full.append((-len(core), 0 if kind == 'spot' else 1, k))
        if full:
            full.sort()
            return full[0][2]
        ws = [w for w in re.findall(r"[a-z]+", words.lower())][:8]
        ws = [w for w in ws if w not in stop]
        if not ws:
            return None
        best = []
        for kind, src in self._place_sources(scene_only):
            if kind == 'spot' and not loose:
                continue
            for k, m in src.items():
                vocab = set(k.lower().split('_')) | set(w for w in re.findall(r'[a-z]+', m['en'].lower()) if w not in stop)
                hit = [w for w in dict.fromkeys(ws) if w in vocab]
                if not hit or (len(hit) < 2 and len(ws) > 1):
                    continue        # one shared word ("seat") is not a match
                lead = 1 if ws[0] in vocab else 0
                best.append((-len(hit), -lead, 0 if kind == 'spot' else 1, k))
        if not best:
            return None
        best.sort()
        if len(best) > 1 and best[0][:3] == best[1][:3]:
            return None
        if len(best) > 1 and best[0][0] == -1 and best[0][:2] == best[1][:2]:
            return None     # 2.0.2: one word shared by a spot and a mark ("the market") names neither
        return best[0][3]

    def _match_place_zh(self, words, scene_only=False, loose=True):
        """Chinese: the longest name found at the head of the phrase wins (a spot over a mark on a tie); 2.2.0: @tags
        name no place, scene_only and loose as _match_place."""
        best = []
        words = re.sub(r'@[A-Za-z0-9_]+', ' ', words or '')
        for kind, src in self._place_sources(scene_only):
            for k, m in src.items():
                z = re.sub(r'^在', '', m.get('zh') or '')
                core = re.sub(r'^(一排|一张|一扇|长长的|亮着粉色霓虹的)', '', z)
                # the two-character tail only for a short name (门口), never a long spot phrase
                if core and (words.startswith(core) or core in words[:max(8, len(core) + 2)] or
                             (2 <= len(core) <= 3 and core[-2:] in words[:8])):
                    full = core in words
                    if kind == 'spot' and not loose and not full:
                        continue
                    best.append((0 if full else 1, -len(core), 0 if kind == 'spot' else 1, k))
        best.sort()
        return best[0][3] if best else None

    def _pron_subjects(self, text, b):
        """the text with each clause-opening subject pronoun (she / he / they) written as the person it
        names: the beat's own person when the pronoun fits them, else the one person present whose pronoun it is."""
        if not isinstance(text, str) or not b or not b.get('who'):
            return None

        def rep(m):
            pr = m.group(2).lower()
            cand = [t for t in self.tags if (self.pronouns.get(t) or 'they') == pr]
            who = b['who'] if (self.pronouns.get(b['who']) or 'they') == pr else (cand[0] if len(cand) == 1 else None)
            return m.group(1) + who if who else m.group(0)
        new = re.sub(r'(^\s*|[.;,]\s*|\b(?:and|then)\s+)(she|he|they)\b', rep, text, flags=re.I)
        return new if new != text else None

    # 2.3.2: a destination ends where a phrase that only places it begins ("the family down the corridor", "the shoppers
    # by the flower stall", "the aisle at a shopper's pace", "the aisle, away from the stall"): only its head is matched
    _DEST_CUT = re.compile(r"\s+(?:by|near|beside|next to|past|along|down|up|across|away from|at|in front of|behind|among|"
                           r"between|from|with|toward|towards|under|over|on|in)\s+", re.I)
    # 2.3.2: "steps" after a word that is not its subject is the noun ("the stone steps", "the quay steps"), never the verb
    _STEP_NOUN = re.compile(r"(?:^|\s)(?!(?:then|and|now|slowly|quickly|back|also|just|finally|first|again)\b)"
                            r"(?![a-z]+ly\b)([a-z']+)\s+$", re.I)

    def _dest_head(self, dest):
        h = self._DEST_CUT.split(dest or '', 1)[0]
        return h if h.strip() else (dest or '')

    def _step_noun(self, text, m):
        """2.3.2: the verb matched is "step(s)" and the word before it is not its subject (an @tag or a pronoun) nor an
        adverb: "kneels by the stone steps down to the water" names the steps, it moves nobody."""
        if m.group(2).lower() not in ('step', 'steps'):
            return False
        pre = text[m.start(1):m.start(2)]
        if not pre[len(m.group(1)):].strip():
            return False            # "@x steps …": the subject itself
        w = self._STEP_NOUN.search(pre)
        return bool(w) and w.group(1).lower() not in ('he', 'she', 'they', 'it', 'who')

    def _text_moves(self, text, b):
        """Moves read from a `do` text: [(who, place_key, prep, by a pronoun subject, the destination's words)].
        2.3.2: only the destination's head is matched (_dest_head); "steps" as a noun reads no move (_step_noun)."""
        out = []
        if not isinstance(text, str):
            return out
        rx = re.compile(lib()['own_side']['move_rx_en'], re.I)
        for m in rx.finditer(text):
            who = m.group(1)
            if who not in self.tags or self._step_noun(text, m):
                continue
            dest = self._dest_head(m.group('dest'))
            k = self._match_place(dest)
            if k:
                out.append((who, k, (m.group('prep') or '').lower(), False, dest))
        t2 = self._pron_subjects(text, b) if not re.search(r'[一-鿿]', text) else None
        if t2:
            seen = {(x[0], x[1]) for x in out}
            for m in rx.finditer(t2):
                who = m.group(1)
                if who not in self.tags or self._step_noun(t2, m):
                    continue
                dest = self._dest_head(m.group('dest'))
                k = self._match_place(dest)
                if k and (who, k) not in seen:
                    seen.add((who, k))
                    out.append((who, k, (m.group('prep') or '').lower(), True, dest))
        rz = re.compile(lib()['own_side']['move_rx_zh'])
        for m in rz.finditer(text):
            who = m.group(1)
            if who not in self.tags:
                continue
            k = self._match_place_zh(m.group(3))
            if k:
                out.append((who, k, {'走向': 'toward', '跑向': 'toward', '冲向': 'toward', '穿过': 'through', '走进': 'into',
                                     '走出': 'out of'}.get(m.group(2), 'to'), False, m.group(3)))
        return out

    def _step_count(self, text):
        if not isinstance(text, str):
            return None
        nums = lib()['own_side']['numbers']
        m = re.search(r'\b(\d+|' + '|'.join(nums) + r')\s+(?:[a-z]+\s+){0,2}?steps?\b', text, re.I)
        if m:
            v = m.group(1).lower()
            return int(v) if v.isdigit() else nums.index(v) + 1
        m = re.search(r'(\d+|[一二两三四五六七八九十]+)步', text)
        if m:
            v = m.group(1)
            if v.isdigit():
                return int(v)
            zh = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
            if len(v) == 1:
                return zh.get(v)
            if v[0] == '十':
                return 10 + zh.get(v[1], 0)
            if len(v) >= 2 and v[1] == '十':
                return zh.get(v[0], 1) * 10 + (zh.get(v[2], 0) if len(v) > 2 else 0)
        return None

    def check_text(self, text, field='text', beat=None):
        """B-OWNSIDE and B-TEXT findings for one spec text (`do`, `end`, `goal`)."""
        out = []
        if isinstance(text, dict):
            texts = [v for v in (text.get('en'), text.get('zh')) if isinstance(v, str)]
        else:
            texts = [text] if isinstance(text, str) else []
        b = self._nb(beat) if beat is not None else None
        for tx in texts:
            lg = 'zh' if re.search(r'[一-鿿]', tx) else 'en'
            _, notes = own_side_fix(tx, lg, self.names or self.tags)
            for n in notes:
                out.append(self._f('F-OWNSIDE', 'note', None, '%s: own-side wording "%s" is rewritten to "%s" (run '
                                   'own_side_fix on this field before rendering)' % (field, n['from'], n['to']),
                                   {'field': field, 'from': n['from'], 'to': n['to']}))
            for item in self._text_moves(tx, b):
                who, k, prep, by_pron, dest = item
                toward = prep.startswith('toward')
                passing = prep in ('through', 'out through', 'into', 'out of')
                mvs = [mv for mv in self.moves if mv['who'] == who and
                       (b is None or (mv['t0'] < b['te'] + 1.0 and mv['t1'] > b['ts'] - 1.0))]
                if mvs and k in self.spots and k not in self.scene_spots():
                    # 2.3.2: a spot this scene's blocking never uses ("toward the open desert" matched an unused spot
                    # "heading for the open desert"): the words are read against this scene's own places, else nothing
                    k = (self._match_place_zh if lg == 'zh' else self._match_place)(dest, scene_only=True)
                    if not k:
                        continue
                if not mvs and k in self.spots and k not in self.scene_spots():
                    continue        # 2.2.0: never propose a spot of another scene of the shared plan
                if not mvs:
                    out.append(self._f('B-PROPOSE', 'note', None, '%s: "%s" reads as a move of %s to %s; no move in '
                                       'blocking.moves (proposed: {"who": "%s", "to": "%s"%s})' %
                                       (field, tx[:60], who, k, who, k,
                                        (', "t0": %s, "t1": %s' % (fmt_t(b['ts']), fmt_t(b['te']))) if b else ''),
                                       {'field': field, 'propose': {'who': who, 'to': k}}))
                    continue
                kxy = self.marks[k] if k in self.marks else None
                ok = False
                if passing and b is not None and k in self.spots and prep != 'into':
                    # 2.0.2: "runs through the market" from the spot the person stands on is a passage, not a move to it
                    st0 = self.at(who, b['ts'])
                    if st0.get('present') and dist(self.spots[k]['xy'], st0['xy']) <= 1.0:
                        ok = True
                elif passing and b is not None and kxy and prep != 'into':
                    # 2.3.2: the same for a thing of the place the person starts the beat by ("drifts through the
                    # shoppers by the flower stall"): a start position, not a move to it
                    st0 = self.at(who, b['ts'])
                    if st0.get('present') and self._mark_dist(kxy, st0['xy']) <= 1.5:
                        ok = True
                for mv in ([] if ok else mvs):
                    tgt = mv['p1']
                    if (kxy and self._mark_dist(kxy, tgt) <= 1.5) or (k in self.spots and dist(self.spots[k]['xy'], tgt) <= 1.0) \
                            or (mv['exit'] and mv['to'] == k) or (passing and mv.get('enter') == k) \
                            or (prep == 'out of' and kxy and self._mark_dist(kxy, mv['p0']) <= 2.0):
                        ok = True       # "comes in through the corridor door" names the entry mark
                    elif toward:
                        # "walks back toward the end door" is a direction, not an arrival
                        kp = self._key_xy(k, mv['t1'], tgt)
                        if kp and dist(kp, tgt) < dist(kp, mv['p0']) - 0.3:
                            ok = True
                if not ok:
                    # a pronoun subject ("she walks to the dryers") is read too; it is a CHECK, the @tag
                    # form stays an error (DECISIONS #19)
                    out.append(self._f('B-TEXT', 'check' if by_pron else 'error', None,
                                       '%s sends %s to %s, but blocking.moves sends %s to %s%s' %
                                       (field, who, k, who, ', '.join(str(mv['to']) for mv in mvs),
                                        ' (the subject is a pronoun, read as %s)' % who if by_pron else ''),
                                       {'field': field, 'who': who, 'text_to': k}))
        return out

    # ------------------------------------------------------------ lint

    def _spec_checks(self):
        G = self.G
        out = []
        # two people closer than 0.4 m
        times = sorted(set([0.0, self.dur] + [x for mv in self.moves for x in (mv['t0'], mv['t1'])] +
                           [i * 0.5 for i in range(int(self.dur / 0.5) + 1)]))
        flagged = set()
        ppl = [p for p in self.tags if p not in self.groups]
        for t in times:
            for i in range(len(ppl)):
                for j in range(i + 1, len(ppl)):
                    a, b = self.at(ppl[i], t), self.at(ppl[j], t)
                    if a['present'] and b['present'] and dist(a['xy'], b['xy']) < G['close_m'] and (ppl[i], ppl[j]) not in flagged:
                        flagged.add((ppl[i], ppl[j]))
                        out.append(self._f('B-CLOSE', 'check', None, '%s and %s stand %.2f m apart at %s s' %
                                           (ppl[i], ppl[j], dist(a['xy'], b['xy']), fmt_t(t)), {'who': [ppl[i], ppl[j]]}))
        for b in self.beats:
            do = b['do']
            texts = [v for v in ((do.get('en'), do.get('zh')) if isinstance(do, dict) else (do,)) if isinstance(v, str)]
            for tx in texts:
                n = self._step_count(tx)
                if n is None:
                    continue
                mvs = [mv for mv in self.moves if mv['who'] == b['who'] and mv['t0'] < b['te'] + 1.0 and mv['t1'] > b['ts'] - 1.0]
                for mv in mvs:
                    real = mv['dist'] / G['step_m']
                    if abs(n - real) >= max(2.0, 0.35 * real):
                        out.append(self._f('B-STEPS', 'check', None, 'beat %d: "%d steps" in do, but the move of %s is '
                                           '%.1f m, about %d steps' % (b['i'] + 1, n, mv['who'], mv['dist'], int(round(real))),
                                           {'beat': b['i'], 'steps': int(round(real))}))
            if do is not None:
                out += self.check_text(do, 'beat %d do' % (b['i'] + 1), b)
            # 2.4.2: a fight's peak, fall, throw or hit on the place carries its own cross (g40 cross_motivated)
            if b['cross'] and not b.get('cross_motive') and not any(mv['t0'] < b['te'] and mv['t1'] > b['ts'] for mv in self.moves):
                out.append(self._f('B-CROSS', 'check', None, 'beat %d crosses the line with no move through a threshold '
                                   'or a visible arc of the camera' % (b['i'] + 1), {'beat': b['i']}))
        # B-NOSETUP: a speaker no camera-side set-up sees
        for b in self.beats:
            if not (b['speaks'] and b['who'] in self.tags):
                continue
            t = self._mid_present(b['who'], b)
            if not self.at(b['who'], t)['present']:
                out.append(self._f('B-GHOST', 'error', None, 'beat %d: %s speaks but is not in the place' %
                                   (b['i'] + 1, b['who']), {'beat': b['i']}))
                continue
            if not any(self.eligible(b, k)[0] and self.sees(k, b['who'], t) in ('front', 'three_quarter')
                       for k in self.base_keys):
                out.append(self._f('B-NOSETUP', 'question', None, 'beat %d: no set-up on the camera side sees %s\'s face '
                                   'while %s speaks; add a set-up or a turn' % (b['i'] + 1, b['who'], b['who']),
                                   {'beat': b['i'], 'who': b['who']}))
        for n in self.word_notes:
            out.append(self._f('F-OWNSIDE', 'note', None, 'plan words: "%s" -> "%s"' % (n['from'], n['to']), n))
        self.findings += out

    def _shot_text(self, sh):
        parts = []
        bl = sh.get('blocks')
        if isinstance(bl, dict):
            for k, v in bl.items():
                if isinstance(v, str):
                    parts.append((k, v))
        elif isinstance(bl, list):
            for kv in bl:
                if isinstance(kv, (list, tuple)) and len(kv) == 2 and isinstance(kv[1], str):
                    parts.append((kv[0], kv[1]))
        if isinstance(sh.get('text'), str):
            parts.append(('TEXT', sh['text']))
        df = sh.get('do_final')
        if isinstance(df, dict):
            for v in df.values():
                if isinstance(v, str):
                    parts.append(('ACTION', v))
        elif isinstance(df, str):
            parts.append(('ACTION', df))
        return parts

    def _named_marks(self, sh):
        """Mark keys a shot names in FRAME / VIEW / LIGHT / CAMERA / held_by (its set-up's own words removed; a mark
        explicitly placed out of view, "behind the camera" / "beyond the right edge", is fine)."""
        su = self.setups.get(sh.get('setup')) or {}
        names = set(x for x in (sh.get('named_marks') or []) if x in self.marks)
        own = [x for x in (su.get('en'), su.get('zh'), self.setup_words(sh.get('setup'))) if x]
        texts = [v for k, v in self._shot_text(sh) if k in ('FRAME', 'VIEW', 'LIGHT', 'CAMERA')]
        if isinstance(sh.get('held_by'), str):
            texts.append(sh['held_by'])
        okrx = re.compile(lib()['own_side']['out_of_view_rx'], re.I)
        for tx in texts:
            for o in own:
                tx = tx.replace(o, ' ')
            for k, m in self.marks.items():
                for nm in (m['en'], m['zh']):
                    if not nm or len(nm) < 3:
                        continue
                    # a whole name ("the corridor door" is not inside "the corridor doorway")
                    pat = re.escape(nm) + (r'(?![A-Za-z])' if re.match(r'[A-Za-z]', nm[-1:]) else '')
                    for mm in re.finditer(pat, tx):
                        if okrx.match(tx[mm.end():mm.end() + 40]) or okrx.match(tx[mm.end():mm.end() + 40].lstrip(' ,，')):
                            continue
                        names.add(k)
        return names

    def _dest_names(self, k):
        out = []
        for key in (k.get('spot1'), k.get('mark1'), k.get('exit_mark')):
            for src in (self.spots, self.marks):
                if key in src:
                    for lg in ('en', 'zh'):
                        nm = src[key].get(lg) or ''
                        nm = self._core(nm) if lg == 'en' else re.sub(r'^(?:蹲在|坐在|站在|在)', '', re.split(r'，', nm)[0])
                        if nm and len(nm) >= 2:
                            out.append(nm)
        return sorted(set(out), key=len, reverse=True)

    def _midmove(self, sh, si, ts, te):
        """B-MIDMOVE: a WHERE (the engine's words: an error) or an ACTION (the writer's do: a CHECK) that puts a person
        who is still moving at the cut at the end of that move, with no word of the second it ends."""
        L = lib()['midmove']
        out = []
        where = sh.get('where') if isinstance(sh.get('where'), str) else ''
        action = ''
        for k_, v in self._shot_text(sh):
            if k_ == 'ACTION':
                action += ' ' + v
        for tag in self.tags:
            for k in self.kf.get(tag, []):
                if k['kind'] != 'move' or not (k['t0'] < te - 0.05 and k['t1'] > te + 0.05):
                    continue
                names = self._dest_names(k)
                if not names:
                    continue
                t1w = fmt_t(k['t1'])
                for fld, text, sev in (('WHERE', where, 'error'), ('ACTION', action, 'check')):
                    for cl in re.split(r'[;；。]|\.(?:\s|$)', text or ''):
                        if tag not in cl:
                            continue
                        cl2 = cl[cl.index(tag):]
                        hit = False
                        for n in names:
                            if re.search(L['arrive_en'] + r'(?:\s+[a-z]+){0,3}?\s+(?:the\s+)?' + re.escape(n), cl2, re.I) or \
                                    re.search('(?:' + L['arrive_zh'] + ')' + re.escape(n), cl2):
                                hit = True
                        if not hit:
                            continue
                        if re.search(re.escape(t1w) + r'\s?(?:s\b|秒)', cl2) or re.search(L['go_en'], cl2, re.I) or re.search(L['go_zh'], cl2):
                            continue
                        out.append(self._f('B-MIDMOVE', sev, si, 'shot %d %s: %s is placed at the end of the move (%s) '
                                           'before %s s, while still moving at the cut (%s s)' %
                                           (si + 1, fld, tag, names[0], t1w, fmt_t(te)),
                                           {'who': tag, 'field': 'beat do' if fld == 'ACTION' else 'engine: WHERE',
                                            'block': fld, 't1': k['t1']}))
                        break
        return out

    def lint(self, shots):
        """B-codes for the spec and the resolved shots. Each finding {'code', 'severity': 'error' |
        'question' | 'check' | 'note', 'shot': i | None, 'msg', 'hint'}."""
        out = [dict(f) for f in self.findings]
        rules = lib()['angle_rules']
        hide = set(lib()['hiding_moves'])
        hide_angles = set(lib()['hiding_angles'])
        for n, sh in enumerate(shots or []):
            b = self._nb(sh, n)
            si = sh.get('i', n)
            k = sh.get('setup')
            if k not in self.setups:
                out.append(self._f('B-PLAN', 'error', si, 'shot %d: no set-up %s' % (si + 1, k), {}))
                continue
            ts, te = b['ts'], max(b['te'], b['ts'] + 0.01)
            hf = hfov_for(sh.get('view'), self.aspect) if sh.get('view') else self.hfov_default
            pres = self.present(ts, te)
            w, p = b['who'], b['partner']
            ang = sh.get('angle')
            rule = rules.get(ang)
            # B-GHOST
            op_ent = (self.opener() or {}).get('enter') or {} if (n == 0 and ang == 'opener') else {}
            if w and w in self.tags and w not in pres and w not in op_ent:
                out.append(self._f('B-GHOST', 'error', si, 'shot %d: %s is not in the place during %s-%s s' %
                                   (si + 1, w, fmt_t(ts), fmt_t(te)), {'who': w}))
                continue
            if p and p in self.tags and p not in pres and p not in op_ent:
                out.append(self._f('B-GHOST', 'error', si, 'shot %d: %s plays to / shoulders %s, who is not in the place' %
                                   (si + 1, w, p), {'who': p}))
            for key in ('present', 'listeners', 'speakers'):
                for x in sh.get(key) or []:
                    if x in self.tags and x not in pres and x not in op_ent:
                        out.append(self._f('B-GHOST', 'error', si, 'shot %d: %s lists %s, who is not in the place' %
                                           (si + 1, key, x), {'who': x}))
            gz = sh.get('gaze') or {}
            for x, g in gz.items():
                if isinstance(g, str) and g in self.tags and g not in pres:
                    out.append(self._f('B-GHOST', 'error', si, 'shot %d: %s looks at %s, who is not in the place' %
                                       (si + 1, x, g), {'who': g}))
            if isinstance(sh.get('count'), int) and sh['count'] != self.count(ts, te):
                out.append(self._f('B-GHOST', 'error', si, 'shot %d: the count says %d, %d are in the place' %
                                   (si + 1, sh['count'], self.count(ts, te)), {}))
            # B-SIDE
            ok, pr, t = self._side_ok(b, k) if ang != 'opener' else (True, None, None)
            if not ok:
                # a point of view looks through the viewer's own eyes: its side is the viewer's, a CHECK only (2.0: with no
                # service opener a last POV insert could find no set-up on the camera side)
                # 2.0.2: when no set-up of the place keeps the camera side for the whole shot (the line of the pair turns
                # as one of them walks round the other), no re-solve can fix it: a CHECK naming the fields to change
                none_ok = not any(self._side_ok(b, kk)[0] for kk in self.setup_keys if kk in self.setups)
                if ang == 'pov' or none_ok:
                    msg = ('shot %d: set-up %s stands across the line of %s and %s, with no cross' % (si + 1, k, pr[0], pr[1]))
                    if none_ok:
                        msg += ('; no set-up of the place keeps the camera side for the whole shot (the line turns as they move, '
                                'at %s s): add %d (the 0-based index of beat %d) to blocking.cross, or a set-up on the other side '
                                'in the place\'s setups, or move a start spot in blocking.start' % (fmt_t(t), si, si + 1))
                    out.append(self._f('B-SIDE', 'check', si, msg, {'field': 'blocking.cross' if none_ok else 'beats[%d].force.setup' % si}))
                else:
                    out.append(self._f('B-SIDE', 'error', si, 'shot %d: set-up %s stands across the line of %s and %s, with '
                                       'no cross' % (si + 1, k, pr[0], pr[1]), {'exclude_setup': k,
                                                                                 'field': 'beats[%d].force.setup / blocking.cross' % si}))
            tm = (ts + te) / 2.0
            if isinstance(sh.get('order'), list):
                o_sh = [x for x in sh['order'] if x in self.tags]
                o_me = self.order(k, o_sh, tm)
                o_sh = [x for x in o_sh if x in o_me]
                if o_sh != o_me:
                    out.append(self._f('B-SIDE', 'error', si, 'shot %d: the shot says %s left to right; from set-up %s it '
                                       'is %s' % (si + 1, ' '.join(o_sh), k, ' '.join(o_me)), {'order': o_me}))
            if w and sh.get('third') in ('left', 'right') and ang != 'opener':
                tw = (self.screen_thirds(k, pres, b).get(w) if ang == 'opener' else None) or \
                    self.third(k, w, self.where_t(w, b), p)     # the second WHERE reads; 4.0.2: the opener's order
                if tw and tw != sh['third'] and sh.get('geo_third') != sh['third']:     # 2.3.0: B-THIRD's own third holds
                    out.append(self._f('B-SIDE', 'error', si, 'shot %d: %s on the %s third; the order from %s puts %s on the %s'
                                       % (si + 1, w, sh['third'], k, w, tw), {'third': tw}))
            # field (M24: a subject who walks in or across is judged at every sample it is present, not only
            # at the middle of the shot, when it may be passing the lens)
            if w and w in self.tags and ang != 'opener':     # the opener has no subject of its own
                rels = [self._rel(self.setups[k], self.at(w, t)['xy']) for t in [self._mid_present(w, b)] + self._samples_t(b)
                        if self.at(w, t)['present']]
                rel = min(rels, key=abs) if rels else 0.0
                if abs(rel) > hf / 2.0 + self.G['bearing_slack'] and ang not in ('pov',):
                    out.append(self._f('B-ANGLE', 'error', si, 'shot %d: %s is %d° off the look of set-up %s' %
                                       (si + 1, w, int(round(rel)), k), {'exclude_setup': k}))
            # B-SEES (a reflection sees the face in the mirror)
            if w and rule in ('face', 'over') and ang not in ('pov', 'opener', 'reflection'):
                s = self.sees(k, w, self.where_t(w, b))     # the second the angle was chosen at
                if s == 'back':
                    sev = 'note' if sh.get('sees_override') else 'error'
                    out.append(self._f('B-SEES', sev, si, 'shot %d: %s on %s from set-up %s, which sees %s from behind' %
                                       (si + 1, ang, w, k, w), {'exclude_setup': k, 'angle': ang}))
            # B-ANGLE
            if rule and rule not in ('face',):
                okA, why = self.angle_ok(b, k, ang)
                if not okA:
                    out.append(self._f('B-ANGLE', 'error', si, 'shot %d: %s' % (si + 1, why), {'exclude_angle': ang,
                                                                                             'setup': k}))
            # B-VIEW
            for mk in sorted(self._named_marks(sh)):
                v = self._mark_visible(mk, k, hf)
                if v != 'ok':
                    why = {'camera': 'at the camera\'s own spot', 'behind': 'behind the lens',
                           'out': 'outside the field'}[v]
                    out.append(self._f('B-VIEW', 'error', si, 'shot %d: names %s, which is %s of set-up %s' %
                                       (si + 1, self.marks[mk]['en'], why, k), {'drop_mark': mk, 'setup': k}))
            # B-OWNSIDE
            for fld, tx in self._shot_text(sh):
                for ph in own_side_find(tx, 'zh' if re.search(r'[一-鿿]', tx) else 'en', self.names or self.tags):
                    out.append(self._f('B-OWNSIDE', 'error', si, 'shot %d %s: own-side wording "%s"' % (si + 1, fld, ph),
                                       {'field': fld, 'phrase': ph}))
            # B-TELEPORT (a shot that puts someone at another spot)
            for x, spk in (sh.get('spots') or {}).items():
                if x in self.tags and spk:
                    st = self.at(x, self._mid_present(x, b))
                    sxy = self._key_xy(spk, tm, st['xy'])
                    if st['present'] and sxy and dist(sxy, st['xy']) > 1.0 and not st['moving']:
                        out.append(self._f('B-TELEPORT', 'error', si, 'shot %d: %s at %s, but the plan has %s at %s' %
                                           (si + 1, x, spk, x, st['spot'] or [rnd(c, 1) for c in st['xy']]), {'who': x}))
            # B-OPENER: shot 1 of every generation is the 1.5 s service shot from the card's own
            # viewpoint (or the forced set-up), every person present named in its WHERE, each with the posture and props
            # of the state items in its ACTION (a continuation: the previous END word for word), a person coming in at
            # their entry mark, and no word that stills the take
            if n == 0 and self.opener_on:
                op = self.opener()
                su0 = self.setups.get(op.get('setup')) if op else None
                for x in (op or {}).get('who') or []:
                    st0 = self.at(x, b['ts'] + 0.01) if su0 and x not in self.groups else None
                    if st0 and st0['present'] and st0['xy'] and x not in (op.get('enter') or {}):
                        d0 = dist(st0['xy'], su0['at'])
                        if d0 <= 0.8 or abs(self._rel(su0, st0['xy'])) >= 90:
                            # the card's picture was taken from (or in front of) this person's spot: the opener copies
                            # the card and has no room for them there, so the model seats them elsewhere
                            out.append(self._f('B-OPENER', 'check', si, 'shot 1 (the opener): %s starts %s m from the viewpoint of set-up %s%s, '
                                               'so the opener, which copies the card picture, will put %s out of place: make the card '
                                               'from a viewpoint off every spot (in a vehicle, from the footwell or an open door, '
                                               'across both rows), or move the start spot' % (
                                                   x, ('%.1f' % d0), op['setup'], ' (behind it)' if d0 > 0.8 else '', x), {'who': x}))
                if op and op.get('setup'):
                    hard = []
                    if sh.get('size') != 'wide':
                        hard.append('size %s, not wide' % sh.get('size'))
                    if abs((b['te'] - b['ts']) - op['t1']) > 0.01:
                        hard.append('%s s long, not %s s' % (fmt_t(b['te'] - b['ts']), fmt_t(op['t1'])))
                    if k != op['setup']:
                        hard.append('set-up %s, not %s (%s)' % (k, op['setup'], op['reason']))
                    wh = sh.get('where')
                    if isinstance(wh, str):
                        for x in [q for q in op['who'] if q not in self.groups]:
                            lab = (self.names.get(x) or {}).get('label') if isinstance(self.names.get(x), dict) else None
                            if not re.search(re.escape(x) + r'(?![A-Za-z0-9_])', wh) and not (lab and lab in wh):
                                hard.append('%s is not named in its WHERE' % x)     # or by its printed label
                    act = ' '.join(v for f_, v in self._shot_text(sh) if f_ == 'ACTION')
                    if act:
                        for x in op['who']:
                            if x in self.groups and x not in act:
                                continue
                            if x not in act:
                                hard.append('its ACTION does not name %s' % x)
                                continue
                            key = self.pose(x, 0.0)
                            if key and key != 'stands' and x not in op.get('enter', {}) and \
                                    self._pose_word(x, key) not in act and not (self._POSE_RX_ZH if self.lang == 'zh' else self._POSE_RX_EN).search(act):
                                hard.append('its ACTION lacks the posture of %s (%s)' % (x, key))
                    allt = ' '.join(v for f_, v in self._shot_text(sh) if f_ in ('ACTION', 'FRAME', 'TEXT'))
                    mm = re.search(lib()['v403']['still_rx'], allt, re.I)
                    if mm:
                        hard.append('"%s" stills the take' % mm.group(0))
                    if sh.get('move') in hide or ang in hide_angles:
                        hard.append('a hiding move (%s)' % (sh.get('move') if sh.get('move') in hide else ang))
                    if hard:
                        out.append(self._f('B-OPENER', 'error', si, 'shot 1 (the opener): %s; use set-up %s, a %s s wide, '
                                           'the camera breathing' % ('; '.join(hard), op['setup'], fmt_t(op['t1'])),
                                           {'setup': op['setup'], 'size': 'wide', 'view': op['view'], 'move': 'breath'}))
            # B-MIDMOVE: a person still on the way at the cut is never placed at the move's end in this shot
            for f_ in self._midmove(sh, si, ts, te):
                out.append(f_)
            # CHECK: a medium or wider shot with no mark in view
            if self.marks and sh.get('size') in ('medium', 'full', 'wide') and not self.marks_in_view(k, hf):
                out.append(self._f('B-NOMARK', 'check', si, 'shot %d: no mark of the plan in view from set-up %s' %
                                   (si + 1, k), {}))
        # B-DIR, a move shown left to right in one shot and right to left in another
        for tg in self.tags:
            for kf in self.kf.get(tg, []):
                if kf['kind'] != 'move' or dist(kf['p0'], kf['p1']) < 0.3:
                    continue
                seen_d = []
                for n, sh in enumerate(shots or []):
                    k_ = sh.get('setup')
                    if k_ not in self.setups or sh.get('angle') in ('pov', 'insert', 'opener'):
                        continue
                    b_ = self._nb(sh, n)
                    mo = self.motion(k_, tg, b_['ts'], max(b_['te'], b_['ts'] + 0.01))
                    if mo and mo['kf'] is kf and mo['dir'] in ('ltr', 'rtl'):
                        if seen_d and seen_d[0][1] != mo['dir']:
                            out.append(self._f('B-DIR', 'error', sh.get('i', n), 'shot %d: %s moves %s here and %s in shot %d '
                                               '(one move, one screen direction)' % (sh.get('i', n) + 1, tg, mo['dir'],
                                                                                     seen_d[0][1], seen_d[0][0] + 1),
                                               {'exclude_setup': k_}))
                        seen_d.append((sh.get('i', n), mo['dir']))
        # B-SAME, a move written from a place to the same place
        for mv in self.moves:
            if mv['exit'] or mv['enter'] or mv['dist'] > 1.0:
                continue
            frm = self._loc(mv['from_state']['xy'], mv['from_state']['spot'], 'noun')
            to_ = self._loc(mv['p1'], mv['spot1'], 'noun')
            if frm and frm == to_:
                out.append(self._f('B-SAME', 'check', None, 'move %d of %s goes from %s to the same place' %
                                   (mv['j'] + 1, mv['who'], frm), {'move': mv['j']}))
        seen, res = set(), []
        for f in out:
            key = (f['code'], f['shot'], f['msg'])
            if key not in seen:
                seen.add(key)
                res.append(f)
        return res


__all__ = ['Blocking', 'own_side_fix', 'own_side_find', 'hfov_for', 'wrap180', 'bearing', 'lib']
