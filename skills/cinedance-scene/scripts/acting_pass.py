"""CineDance 1.2.1: the acting of every scene goes through cinedance-acting's builder (acting_build.py).

The spec names its acting in `acting`: a path to an acting file (beside the spec) or the object itself. The file holds
the acting only, never a second copy of the scene:

    {"tone": "quiet", "speech": "Mandarin Chinese",
     "people": {"@a": {"want", "hides", "tell", "task": {"against", "tactic", "eyes", "inner"}, "voice"}},
     "props": {...}                      (optional: the spec's own `props` are used when absent)
     "beats": [{"by", "why", "say", "turn", "leak", "face", "lands", "listens", "sfx", "react", "wants", "against",
                "pair"}, ...]}       one per scene beat, in order; {} for a beat with no acting

The build joins each acting beat to its scene beat (type, who, to, with, t, peak, key, thing, do, end, force come from
the scene), runs the builder, and puts Form A in the spec: `want`, `tasks`, `hides`, the prop states, each person's
`voice`, the acting fields and the `force` of each beat. A FIX of the builder stops the build (ERROR A-BUILD).

A spec with acting written by hand in it (`want`, `hides`, `plays`, or a beat's `by`, `say`, `leak`, `turn`...) and no
`acting` stops the build too (ERROR A-HAND): the build writes `<id>.acting.json` beside the spec from those fields (never
over an existing file) and lists what the builder still needs. SCENE_ACTING=hand in the environment skips this pass
(the engine's own regression tests only).
"""
import copy
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.normpath(os.path.join(HERE, '..', '..', 'cinedance-acting', 'scripts', 'acting_build.py'))

SKELETON = ('type', 'who', 'to', 'with', 't', 'peak', 'key', 'thing', 'do', 'end', 'force')
ACT_IN = ('by', 'why', 'say', 'turn', 'leak', 'face', 'lands', 'listens', 'sfx', 'react', 'wants', 'against', 'pair')
ACT_SPEC = ('by', 'why', 'say', 'turn', 'leak', 'face', 'lands', 'listens', 'sfx', 'react', 'wants', 'against')
TOP_IN = ('tone', 'speech', 'speech_zh', 'sound', 'note', 'people', 'props', 'title', 'direction')
HAND_TOP = ('want', 'hides', 'plays', 'tasks')
HAND_BEAT = ('by', 'why', 'say', 'turn', 'leak', 'face', 'lands', 'listens', 'react', 'wants')

_mod = None

# intent first (local patch): with `rewrite: advise` the builder's FIXes are ADVICE and the build goes on; only the
# codes below still stop it (the builder could not read the field at all). `run` leaves the advice here for build_one.
HARD_CODES = ('A-LINE', 'A-LANG')
ADVICE = []
_CJK_NEXT = '[\u3400-\u9fff，。；：、！？（）《》“”‘’]'


def _tags(spec, acting):
    tags = set()
    for src in (spec.get('cast'), spec.get('people'), (acting or {}).get('people')):
        for t in (src or []):
            if isinstance(t, str) and t.startswith('@'):
                tags.add(t)
    for b in spec.get('beats') or []:
        for k in ('who', 'to', 'with'):
            v = b.get(k) if isinstance(b, dict) else None
            if isinstance(v, str) and v.startswith('@'):
                tags.add(v)
    return sorted(tags, key=len, reverse=True)


def space_tags(node, tags):
    """an @tag written tight against Chinese text gets its space (the builder reads `@granny笑` as one long tag):
    a repair of the form only, no word changes."""
    import re
    if isinstance(node, str):
        for t in tags:
            node = re.sub(re.escape(t) + '(?=' + _CJK_NEXT + ')', t + ' ', node)
        return node
    if isinstance(node, list):
        return [space_tags(x, tags) for x in node]
    if isinstance(node, dict):
        return {k: space_tags(v, tags) for k, v in node.items()}
    return node


def builder():
    global _mod
    if _mod is None:
        spec = importlib.util.spec_from_file_location('cinedance_acting_build', BUILDER)
        _mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_mod)
    return _mod


def err(code, msg, field=None):
    return {'code': code, 'severity': 'error', 'shot': None, 'msg': msg,
            'hint': {'field': field, 'rule': code}}


def has_hand_acting(spec):
    if any(spec.get(k) for k in HAND_TOP):
        return True
    return any(isinstance(b, dict) and any(b.get(k) for k in HAND_BEAT) for b in spec.get('beats') or [])


def load_acting(spec, base):
    """(acting object, path or None, error or None)"""
    a = spec.get('acting')
    if isinstance(a, dict):
        return a, None, None
    if isinstance(a, str):
        p = a if os.path.isabs(a) else os.path.join(base, a)
        try:
            with open(p, encoding='utf-8') as fh:
                return json.load(fh), p, None
        except (OSError, ValueError) as e:
            return None, p, err('A-BUILD', 'acting: the acting file %s could not be read (%s)' % (a, e), 'acting')
    return None, None, err('A-BUILD', 'acting: a path to the acting file or the acting object', 'acting')


def compose(spec, acting):
    """the builder's compact spec: the scene's beats with the acting file's fields joined to them"""
    beats = spec.get('beats') or []
    abeats = acting.get('beats')
    if not isinstance(abeats, list) or len(abeats) != len(beats):
        return None, err('A-BUILD', 'acting.beats: one entry per scene beat, in order ({} for a beat with no acting); '
                         'the spec has %d beats, the acting file %s' % (len(beats), len(abeats) if isinstance(abeats, list) else 'none'),
                         'acting.beats')
    out = []
    for i, (b, ab) in enumerate(zip(beats, abeats)):
        ab = ab or {}
        own = [k for k in ab if k in SKELETON]
        if own:
            return None, err('A-BUILD', 'acting.beats[%d]: %s belong(s) to the scene spec\'s beat, not the acting file'
                             % (i, ', '.join(own)), 'acting.beats[%d]' % i)
        cb = {k: copy.deepcopy(b[k]) for k in SKELETON if k in b and b[k] is not None}
        cb.update(copy.deepcopy(ab))
        out.append(cb)
    c = {k: copy.deepcopy(acting[k]) for k in TOP_IN if k in acting}
    if 'props' not in c and spec.get('props'):
        c['props'] = copy.deepcopy(spec['props'])
    c['id'] = spec.get('id') or 'scene'
    c['beats'] = out
    if spec.get('quick') is True:
        c['quick'] = True
    return c, None


def merge(spec, fa):
    s = copy.deepcopy(spec)
    for k in HAND_TOP:
        s.pop(k, None)
    for k in ('want', 'tasks', 'hides'):
        if fa.get(k):
            s[k] = fa[k]
    if fa.get('props'):
        props = s.setdefault('props', {})
        for key, v in fa['props'].items():
            props[key] = dict(props.get(key) or {}, **v)
    for tag, rec in (fa.get('people') or {}).items():
        if isinstance(rec, dict) and rec.get('voice') is not None and isinstance(s.get('people'), dict) and tag in s['people']:
            s['people'][tag] = dict(s['people'][tag], voice=rec['voice'])
    for b, fb in zip(s.get('beats') or [], fa.get('beats') or []):
        for k in ACT_SPEC:
            b.pop(k, None)
        for k, v in fb.items():
            if k in ACT_SPEC or k == 'force' or (s.get('quick') is True and k == 'sfx'):
                b[k] = v
    s.pop('acting', None)
    return s


def stub_from_hand(spec):
    """the acting file the hand-written fields would make: the person records and each beat's acting fields"""
    people = {}
    for k in ('want', 'hides'):
        for tag, v in (spec.get(k) or {}).items():
            people.setdefault(tag, {})[k] = v
    for tag in people:
        people[tag]['task'] = {'against': '', 'tactic': '', 'eyes': '', 'inner': ''}
    beats = []
    for b in spec.get('beats') or []:
        beats.append({k: copy.deepcopy(b[k]) for k in ACT_IN if isinstance(b, dict) and b.get(k) is not None})
    st = {'people': people, 'beats': beats}
    if spec.get('plays'):
        st['_plays_was'] = spec['plays']     # a feeling pair: a note for the writer, never printed
    return st


def run_builder(compact, lang, mode='fix'):
    m = builder()
    m.NOTES[:] = []
    try:
        fa, _fb, fixes = m.build(compact, 'zh' if lang == 'zh' else 'en')
    except m.SpecError as e:
        return None, [err('A-BUILD', 'acting: %s' % e, 'acting')], []
    if mode == 'advise':
        # intent first: a rule about words, sizes, counts or seconds is advice; the acting is built as written
        soft = [f for f in fixes if f[0] not in HARD_CODES]
        fixes = [f for f in fixes if f[0] in HARD_CODES]
        for code, where, msg in soft:
            row = ('acting ' + where, code, msg, '')
            if row not in ADVICE:
                ADVICE.append(row)
    errs = [err('A-BUILD', 'FIX %s %s: %s' % (code, where, msg), where) for code, where, msg in fixes]
    notes = ['NOTE %s %s: %s' % n for n in m.NOTES]
    return (m.form_a_out(fa) if not errs else None), errs, notes


def run(spec, base, lang, mode='fix'):
    """(spec for the engine, errors, notes). Errors stop the build. mode 'advise' (the spec's `rewrite`): the builder's
    rules are advice (ADVICE), and acting written by hand in the spec is printed as written."""
    del ADVICE[:]
    if os.environ.get('SCENE_ACTING', '').lower() == 'hand':
        return spec, [], []
    if spec.get('acting') == 'hand':
        s2 = dict(spec)
        s2.pop('acting', None)
        return s2, [], ['NOTE A-HAND spec: "acting": "hand": the acting fields of the spec print as written']
    if spec.get('acting') is None:
        if not has_hand_acting(spec):
            return spec, [], []
        if mode == 'advise':
            # the hand-written fields print as written; the builder reads a copy and its findings are advice
            st = stub_from_hand(spec)
            clean = {k: v for k, v in st.items() if not k.startswith('_')}
            clean['people'] = {t: {k: v for k, v in r.items() if k != 'task'} for t, r in clean['people'].items()}
            try:
                compact, e = compose(spec, space_tags(clean, _tags(spec, clean)))
                if compact and not e:
                    HARD_KEEP = list(ADVICE)
                    m = builder()
                    m.NOTES[:] = []
                    _fa, _fb, fixes = m.build(compact, 'zh' if lang == 'zh' else 'en')
                    for code, where, msg in fixes:
                        row = ('acting ' + where, code, msg, '')
                        if row not in ADVICE:
                            ADVICE.append(row)
            except Exception:
                pass
            return spec, [], ['NOTE A-HAND spec: the acting is written by hand in the spec and prints as written '
                              '(rewrite: advise); cinedance-acting\'s builder read a copy, its findings are ADVICE']
        st = stub_from_hand(spec)
        name = '%s.acting.json' % (spec.get('id') or 'scene')
        p = os.path.join(base, name)
        wrote = False
        if not os.path.exists(p):
            try:
                with open(p, 'w', encoding='utf-8') as fh:
                    json.dump(st, fh, ensure_ascii=False, indent=1)
                    fh.write('\n')
                wrote = True
            except OSError:
                pass
        clean = {k: v for k, v in st.items() if not k.startswith('_')}
        clean['people'] = {t: {k: v for k, v in r.items() if k != 'task'} for t, r in clean['people'].items()}
        compact, e = compose(spec, clean)
        errs = [err('A-HAND', 'the acting is written by hand in the spec and has not been through cinedance-acting\'s '
                    'builder; %s %s: fill it (the tasks first), give the spec "acting": "%s" and take want, hides, plays '
                    'and the beats\' acting fields out of the spec' % ('wrote' if wrote else 'see', name, name), 'acting')]
        if compact and not e:
            fa, more, _n = run_builder(compact, lang)
            errs += more
        return spec, errs, []
    acting, path, e = load_acting(spec, base)
    if e:
        return spec, [e], []
    hand = [k for k in HAND_TOP if spec.get(k)]
    hand += ['beats[%d].%s' % (i, k) for i, b in enumerate(spec.get('beats') or []) if isinstance(b, dict)
             for k in ACT_SPEC if b.get(k)]
    if hand:
        return spec, [err('A-BUILD', 'the spec has "acting" and hand-written %s too: the acting lives in the acting '
                          'file only; take them out of the spec' % ', '.join(hand), hand[0])], []
    if mode == 'advise':
        acting = space_tags(acting, _tags(spec, acting))
    compact, e = compose(spec, acting)
    if e:
        return spec, [e], []
    fa, errs, notes = run_builder(compact, lang, mode)
    if errs:
        return spec, errs, notes
    scene = merge(spec, fa)
    if spec.get('quick') is True:
        scene['_quick_form_a'] = fa
        if any(b.get('exchange') for b in spec['beats']):
            try:
                merge_exchanges(scene, fa, notes)
            except ValueError as exc:
                return spec, [err('K-BUILD', str(exc), 'exchange')], notes
    return scene, [], notes


def merge_exchanges(scene, fa, notes):
    '''Only on contact shots. Feed the very same Form A to fight_build, in the same shot order.'''
    path = os.path.normpath(os.path.join(HERE, '..', '..', 'cinedance-fight', 'scripts', 'fight_build.py'))
    loader = importlib.util.spec_from_file_location('cd_fight', path)
    fight = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(fight)
    fight.QUICK_TIMES = True  # private module, never shared with ordinary builds
    cards = []
    for i, b in enumerate(scene['beats']):
        card = copy.deepcopy(b.get('exchange') or {})
        if card:
            card.update(attacker=b['who'], receiver=b['to'])
        card.update(acting=i, t=b['t'])
        cards.append(card)
    fighters = {c[k] for c in cards if 'attacker' in c for k in ('attacker', 'receiver')}
    people = {p: scene['people'][p] for p in scene['cast'] if p in fighters}
    request = dict(id=scene['id'], dur=scene['dur'], cast=list(people), people=people, seconds='all',
                   exchanges=cards, stunt=scene.get('fight') == 'stunt', rewrite='advise')
    try:
        result, errors, notices = fight.build(request, acting=fa)
    except fight.SpecError as exc:
        raise ValueError(str(exc)) from exc
    if errors or len(result['beats']) != len(cards):
        raise ValueError('fight_build: %s' % (errors[:3] or 'shot count changed'))
    for b, fb in zip(scene['beats'], result['beats']):
        if not b.get('exchange'):
            continue
        if fb.get('say', []) != b.get('say', []) or fb.get('t') != b['t']:
            raise ValueError('fight_build changed speech or duration')
        force = dict(fb.get('force') or {}, **(b.get('force') or {}))
        b.update(fb, force=force)
    scene['_quick_fight'] = result
    scene.setdefault('fight', result.get('fight') or 'live')
    notes.extend(map(str, notices))
